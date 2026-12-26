package eva2.app

import android.content.Context
import android.net.Uri
import android.system.ErrnoException
import android.system.OsConstants
import java.io.File
import java.io.IOException
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/** The saves, as the PSP and the browser version keep them; the ZIP files of both can be exchanged. */
object Saves {
    fun memoryStick(context: Context) = File(context.filesDir, "ms0").apply { mkdirs() }
    fun folder(context: Context) = File(memoryStick(context), "PSP/SAVEDATA").apply { mkdirs() }

    fun export(context: Context, to: Uri): Int {
        val root = folder(context)
        val files = root.walkTopDown().filter { it.isFile && it.extension != "new" }.toList()
        val out = context.contentResolver.openOutputStream(to, "wt") ?: throw IOException("The file cannot be written.")
        ZipOutputStream(out.buffered()).use { zip ->
            for (file in files) {
                zip.putNextEntry(ZipEntry(file.relativeTo(root).path))
                file.inputStream().use { it.copyTo(zip) }
                zip.closeEntry()
            }
        }
        return files.map { it.parent }.distinct().size
    }

    /** The number of saves taken from the ZIP file */
    fun import(context: Context, from: Uri): Int {
        val found = HashSet<String>()
        val input = context.contentResolver.openInputStream(from) ?: throw IOException("The file cannot be opened.")
        ZipInputStream(input.buffered()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                if (entry.isDirectory) continue
                var parts = entry.name.replace('\\', '/').split('/').filter { it.isNotEmpty() }
                val at = parts.indexOfLast { it.equals("SAVEDATA", ignoreCase = true) }
                if (at >= 0) parts = parts.drop(at + 1)
                if (parts.size != 2 || parts.any { it == ".." || it == "." }) continue
                val save = File(folder(context), parts[0]).apply { mkdirs() }
                val beside = File(save, parts[1] + ".new")
                try {
                    beside.outputStream().use { zip.copyTo(it) }
                    if (!beside.renameTo(File(save, parts[1]))) throw IOException("The save could not be written.")
                } catch (e: IOException) {
                    beside.delete()
                    save.delete() // only if it is empty
                    throw if ((e.cause as? ErrnoException)?.errno == OsConstants.ENOSPC) IOException("The phone has no room left.", e) else e
                }
                found += parts[0]
            }
        }
        return found.size
    }

    /** Whether the save is gone */
    fun delete(memoryStick: File, name: String): Boolean {
        if (name.isBlank() || '/' in name || name == "." || name == "..") return false
        return File(memoryStick, "PSP/SAVEDATA/$name").deleteRecursively()
    }
}
