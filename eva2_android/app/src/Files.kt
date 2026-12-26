package eva2.app

import android.content.Context
import android.net.Uri
import android.system.ErrnoException
import android.system.OsConstants
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.channels.FileChannel
import java.util.zip.CRC32
import java.util.zip.DataFormatException
import java.util.zip.Inflater
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * The saves, as the PSP and the browser version keep them; the ZIP files of both can be exchanged. Everything here waits for
 * the disk, but for [any]. Beside the saves are ".new" and ".old" while native/save_files.cpp changes one.
 */
object Saves {
    // An import takes this much at most, as in the browser version. The game's 18 places, all of them full, have 14 MB.
    private const val MOST_FILES = 5000
    private const val MOST_BYTES = 64 shl 20

    fun memoryStick(context: Context) = File(context.filesDir, "ms0").apply { mkdirs() }
    fun folder(context: Context) = File(memoryStick(context), "PSP/SAVEDATA").apply { mkdirs() }

    /** The files of all saves, by the names of their folders */
    private fun all(root: File) = root.listFiles().orEmpty().filter { it.isDirectory && !it.name.startsWith('.') }.sorted()
        .associate { save -> save.name to save.listFiles().orEmpty().filter { it.isFile && taken(it.name) }.sorted() }.filterValues { it.isNotEmpty() }
    // Earlier versions left files with ".new" when they were cut off.
    private fun taken(name: String) = !name.startsWith('.') && !name.endsWith(".new")
    fun any(context: Context) = all(folder(context)).isNotEmpty()

    private inline fun <T> held(root: File, work: () -> T): T {
        Engine.holdSaves(root.path, true)
        try { return work() } finally { Engine.holdSaves(root.path, false) }
    }

    /** The number of saves in the ZIP file. Without any, what is at [to] stays as it is. */
    @Synchronized
    fun export(context: Context, to: Uri): Int {
        val root = folder(context)
        val zip = File(context.cacheDir, "export.zip")
        try {
            val saves = held(root) {
                all(root).also { if (it.isNotEmpty()) pack(it, zip) }.size
            }
            if (saves == 0) return 0
            val out = context.contentResolver.openOutputStream(to, "wt") ?: throw IOException(t("The file cannot be written."))
            out.use { zip.inputStream().use { from -> from.copyTo(it) } }
            return saves
        } finally {
            zip.delete()
        }
    }
    private fun pack(saves: Map<String, List<File>>, zip: File) = ZipOutputStream(zip.outputStream().buffered()).use {
        for ((save, files) in saves) for (file in files) {
            it.putNextEntry(ZipEntry("$save/${file.name}"))
            file.inputStream().use { from -> from.copyTo(it) }
            it.closeEntry()
        }
    }

    /** The number of saves taken from the ZIP file. Either all of them get in place or none. */
    @Synchronized
    fun import(context: Context, from: Uri): Int {
        val place = File(context.cacheDir, "import").apply { deleteRecursively(); mkdirs() }
        try {
            val zip = File(place, "all.zip")
            val saves = File(place, "saves")
            val input = context.contentResolver.openInputStream(from) ?: throw IOException(t("The file cannot be opened."))
            if (!input.use { zip.outputStream().use { to -> copy(it, to, MOST_BYTES) } }) throw tooLarge()
            unpack(zip, saves)
            val count = saves.list().orEmpty().size
            when (if (count == 0) 0 else Engine.takeSaves(folder(context).path, saves.path)) {
                0 -> return count
                1 -> throw IOException(t("The phone has no room left."))
                else -> throw IOException(t("The save could not be written."))
            }
        } catch (e: IOException) {
            throw if ((e.cause as? ErrnoException)?.errno == OsConstants.ENOSPC) IOException(t("The phone has no room left."), e) else e
        } finally {
            place.deleteRecursively()
        }
    }

    /** Whether that was all of it: at most [most] bytes are copied. */
    fun copy(from: InputStream, to: OutputStream, most: Int): Boolean {
        val piece = ByteArray(1 shl 16)
        var left = most
        while (true) {
            val size = from.read(piece)
            if (size < 0) return true
            if (size > left) return false
            to.write(piece, 0, size)
            left -= size
        }
    }

    private fun tooLarge() = IOException(t("The ZIP file is too large."))
    private fun check(right: Boolean) { if (!right) throw IOException(t("The ZIP file is damaged.")) }

    /**
     * Unpacks the saves of a ZIP file as save/file. They take the place of others, so everything in there is checked, as
     * readZip() of the browser version's shell.html does: that both headers of a file say the same, that all is where they
     * say, its size and its sum.
     */
    private fun unpack(file: File, to: File) {
        val zip = RandomAccessFile(file, "r").use { it.channel.map(FileChannel.MapMode.READ_ONLY, 0, it.length()) }.order(ByteOrder.LITTLE_ENDIAN)
        val length = zip.capacity().toLong()
        fun two(at: Long): Int { check(at + 2 <= length); return zip.getShort(at.toInt()).toInt() and 0xFFFF }
        fun four(at: Long): Long { check(at + 4 <= length); return zip.getInt(at.toInt()).toLong() and 0xFFFFFFFF }
        val end = (length - 22 downTo maxOf(0, length - 22 - 0xFFFF)).firstOrNull { four(it) == 0x06054B50L && it + 22 + two(it + 20) <= length }
            ?: throw IOException(t("This is not a ZIP file."))
        val count = two(end + 10)
        val list = four(end + 16)
        val listEnd = list + four(end + 12)
        if (count > MOST_FILES) throw tooLarge()
        check(listEnd <= end && two(end + 8) == count)
        var at = list
        var whole = 0L
        repeat(count) {
            check(at + 46 <= listEnd && four(at) == 0x02014B50L)
            val method = two(at + 10)
            val sum = four(at + 16)
            val packed = four(at + 20)
            val size = four(at + 24)
            val local = four(at + 42)
            val name = ByteArray(two(at + 28))
            val own = ByteArray(name.size)
            var start = local + 30 + name.size
            val locked = two(at + 8) and 1 != 0
            check(start <= list && four(local) == 0x04034B50L && two(local + 8) == method && two(local + 26) == name.size && at + 46 + name.size <= listEnd)
            zip.copy(at + 46, name, name.size)
            zip.copy(local + 30, own, own.size)
            // With this flag sum and sizes were not known yet when the first header was written.
            check(name.contentEquals(own) && (two(local + 6) and 8 != 0 || (four(local + 14) == sum && four(local + 18) == packed && four(local + 22) == size)))
            at += 46L + name.size + two(at + 30) + two(at + 32)
            start += two(local + 28)
            check(at <= listEnd && start + packed <= list)

            val called = String(name)
            var parts = called.replace('\\', '/').split('/')
            val isFolder = parts.size > 1 && parts.last().isEmpty()
            if (isFolder) parts = parts.dropLast(1)
            if (Regex("^[A-Za-z]:").containsMatchIn(called) || called.any(Char::isISOControl) || parts.any { it.isEmpty() || it == "." || it == ".." })
                throw IOException(t("The ZIP file has a file name that is not allowed: {0}", called))
            // What the Mac notes about the files goes into this folder and under names with a dot in front.
            if (isFolder || "__MACOSX" in parts || !taken(parts.last())) return@repeat
            if (locked || (method != 0 && method != 8)) throw IOException(t("The ZIP file is packed in a way that this app cannot read."))
            whole += size
            if (whole > MOST_BYTES) throw tooLarge()
            val path = parts.drop(parts.indexOfLast { it.equals("SAVEDATA", ignoreCase = true) } + 1)
            val out = if (path.size == 2 && !path[0].startsWith('.')) File(to, path[0]).apply { mkdirs() }.let { File(it, path[1]).outputStream() } else null
            out.use { check(unpack(zip, start, packed, method == 8, size, sum, it)) }
        }
        check(at == listEnd)
    }
    private fun ByteBuffer.copy(from: Long, to: ByteArray, size: Int) { position(from.toInt()); get(to, 0, size) }

    /** Whether one file is as its headers say. No more than [size] is unpacked, whatever is in there. */
    private fun unpack(zip: ByteBuffer, start: Long, packed: Long, deflated: Boolean, size: Long, sum: Long, to: OutputStream?): Boolean {
        val input = ByteArray(1 shl 16)
        val output = ByteArray(1 shl 16)
        val found = CRC32()
        var read = 0L
        var made = 0L
        fun next() = minOf(input.size.toLong(), packed - read).toInt().also { zip.copy(start + read, input, it); read += it }
        fun give(from: ByteArray, count: Int): Boolean {
            made += count
            if (made > size) return false
            found.update(from, 0, count)
            to?.write(from, 0, count)
            return true
        }
        if (!deflated) while (read < packed) { if (!give(input, next())) return false }
        else {
            val inflater = Inflater(true)
            try {
                while (!inflater.finished()) {
                    if (inflater.needsInput()) inflater.setInput(input, 0, next())
                    val count = inflater.inflate(output)
                    if (count == 0 && !inflater.finished() && (read == packed || !inflater.needsInput())) return false
                    if (!give(output, count)) return false
                }
                if (inflater.bytesRead != packed) return false
            } catch (e: DataFormatException) {
                return false
            } finally {
                inflater.end()
            }
        }
        return made == size && found.value == sum
    }

    /** Whether the save is gone */
    fun delete(memoryStick: File, name: String): Boolean {
        if (name.isBlank() || '/' in name || name.startsWith('.')) return false // never the folder of all saves
        return Engine.deleteSave(File(memoryStick, "PSP/SAVEDATA").path, name)
    }
}
