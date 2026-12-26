#!/usr/bin/env python3
"""Keeps a disc's contents as ordinary files and puts the image back together.

usage: vdisc.py extract <disc image> <folder> [--share <folder>]
                                                take everything out of the image
       vdisc.py verify <folder>                 check the folder still makes the same image
       vdisc.py iso <folder> <disc image>       write the image out again

The folder holds the disc's files under files/, the sectors that belong to no
file (volume descriptors, directories) under gaps/, and layout.txt, which says
where each piece sits in the image. serve.py serves such a folder as the same
image, byte for byte, so the page plays from it and the image is not needed.
Runs of zeros (padding files, the slack after each file) are not stored.

--share names a folder extracted from another edition of the same disc: a file
that is the same in both is cloned from it (cp -c) rather than written again,
which on APFS takes no room of its own.
"""

import bisect
import hashlib
import os
import subprocess
import sys

CHUNK = 1 << 22
LAYOUT = 'layout.txt'


class VirtualDisc:
    """A disc image read out of the pieces layout.txt lists; the rest is zeros."""

    def __init__(self, folder, layout=LAYOUT):
        self.folder = os.path.abspath(folder)
        self.size = 0
        self.md5 = ''
        self.pieces = []
        with open(os.path.join(self.folder, layout)) as f:
            for line in f:
                parts = line.rstrip('\n').split(' ', 3)
                if parts[0] == 'size':
                    self.size = int(parts[1])
                elif parts[0] == 'md5':
                    self.md5 = parts[1]
                elif parts[0] == 'data':
                    self.pieces.append((int(parts[1]), int(parts[2]), parts[3]))
        self.pieces.sort()
        self.starts = [piece[0] for piece in self.pieces]

    def path(self, name):
        full = os.path.normpath(os.path.join(self.folder, name))
        if not full.startswith(self.folder + os.sep):
            raise ValueError('layout.txt names a file outside its folder: ' + name)
        return full

    def read(self, offset, size):
        """Yields the image's bytes from offset on, size of them at most."""
        end = min(offset + size, self.size)
        at = max(bisect.bisect_right(self.starts, offset) - 1, 0)
        while offset < end:
            while at < len(self.pieces) and self.pieces[at][0] + self.pieces[at][1] <= offset:
                at += 1
            if at < len(self.pieces) and self.pieces[at][0] <= offset:
                start, length, name = self.pieces[at]
                left = min(end, start + length) - offset
                with open(self.path(name), 'rb') as f:
                    f.seek(offset - start)
                    while left:
                        chunk = f.read(min(left, CHUNK))
                        if not chunk:
                            raise OSError(name + ' is shorter than layout.txt says')
                        yield chunk
                        offset += len(chunk)
                        left -= len(chunk)
            else:
                stop = min(end, self.pieces[at][0]) if at < len(self.pieces) else end
                while offset < stop:
                    count = min(stop - offset, CHUNK)
                    yield bytes(count)
                    offset += count

    def digest(self):
        md5 = hashlib.md5()
        for chunk in self.read(0, self.size):
            md5.update(chunk)
        return md5.hexdigest()

    def missing(self):
        """The pieces that are not on disk at their full size."""
        return [name for _, length, name in self.pieces
                if not os.path.isfile(self.path(name)) or os.path.getsize(self.path(name)) < length]


def all_zero(source, offset, size):
    source.seek(offset)
    while size:
        chunk = source.read(min(size, CHUNK))
        if chunk.count(0) != len(chunk):
            return False
        size -= len(chunk)
    return True


def copy_out(source, offset, size, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    source.seek(offset)
    with open(target, 'wb') as out:
        while size:
            chunk = source.read(min(size, CHUNK))
            if not chunk:
                sys.exit('the image ends inside ' + target)
            out.write(chunk)
            size -= len(chunk)


def same_bytes(source, offset, size, path):
    if not os.path.isfile(path) or os.path.getsize(path) != size:
        return False
    source.seek(offset)
    with open(path, 'rb') as other:
        while size:
            chunk = source.read(min(size, CHUNK))
            if not chunk or chunk != other.read(len(chunk)):
                return False
            size -= len(chunk)
    return True


def extract(image_path, folder, share=None):
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import disc
    image = disc.Image(image_path)
    files = sorted((sector * disc.SECTOR, size, path) for path, _, sector, size in image.files())
    for path in (entry[2] for entry in files):
        if any(part in ('', '.', '..') for part in path.split('/')) or '\\' in path or '\0' in path:
            sys.exit('the image holds a file name this cannot store: %r' % path)
    os.makedirs(folder, exist_ok=True)
    if os.path.exists(os.path.join(folder, LAYOUT)):
        sys.exit(folder + ' already holds an extracted disc; remove it first to extract again')

    print('reading %s (%.2f GB)' % (image_path, image.size / 1e9), flush=True)
    md5 = hashlib.md5()
    image.file.seek(0)
    while True:
        chunk = image.file.read(CHUNK)
        if not chunk:
            break
        md5.update(chunk)

    lines = ['# A disc image as ordinary files: scripts/vdisc.py made this and reads it.',
             '# data <offset in the image> <bytes> <file holding them>; everything else is zeros.',
             'size %d' % image.size, 'md5 %s' % md5.hexdigest()]
    stored = cloned = 0

    def gap(offset, size):
        nonlocal stored
        if size <= 0 or all_zero(image.file, offset, size):
            return
        name = 'gaps/%012d.bin' % offset
        copy_out(image.file, offset, size, os.path.join(folder, name))
        lines.append('data %d %d %s' % (offset, size, name))
        stored += size

    end = 0
    for offset, size, path in files:
        if offset < end:
            sys.exit('two files share sectors in this image (%s); it cannot be laid out as files' % path)
        gap(end, offset - end)
        end = offset + size
        if size == 0:
            continue
        if all_zero(image.file, offset, size):
            lines.append('# zeros %d %d %s' % (offset, size, path))
            continue
        if size >= 64 << 20:
            print('  %s (%.0f MB)' % (path, size / 1e6), flush=True)
        target = os.path.join(folder, 'files', path)
        twin = os.path.join(share, 'files', path) if share else None
        if twin and same_bytes(image.file, offset, size, twin):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target):
                os.remove(target)
            if subprocess.run(['cp', '-c', twin, target], capture_output=True).returncode == 0:
                cloned += size
            else:
                copy_out(image.file, offset, size, target)
        else:
            copy_out(image.file, offset, size, target)
        lines.append('data %d %d files/%s' % (offset, size, path))
        stored += size
    gap(end, image.size - end)

    # layout.txt appears only once the folder is proven to make the same image,
    # so a folder left by an interrupted run is never taken for a whole one
    part = LAYOUT + '.part'
    with open(os.path.join(folder, part), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print('checking that the folder makes the same image', flush=True)
    made = VirtualDisc(folder, part)
    if made.digest() != made.md5:
        sys.exit('the folder does not reproduce the image; %s is left unfinished' % folder)
    os.replace(os.path.join(folder, part), os.path.join(folder, LAYOUT))
    print('%d files, %.2f GB stored, %.0f MB of zeros left out; md5 %s matches the image'
          % (len(files), stored / 1e9, (image.size - stored) / 1e6, made.md5))
    if share:
        print('%.2f GB of that is cloned from %s' % (cloned / 1e9, share))


def verify(folder):
    made = VirtualDisc(folder)
    missing = made.missing()
    if missing:
        sys.exit('%d pieces are missing or cut short, the first is %s' % (len(missing), missing[0]))
    digest = made.digest()
    if digest != made.md5:
        sys.exit('the folder makes a different image: md5 %s, layout.txt says %s' % (digest, made.md5))
    print('%s makes the image exactly: %d bytes, md5 %s' % (folder, made.size, digest))


def to_iso(folder, target):
    made = VirtualDisc(folder)
    if os.path.exists(target):
        sys.exit(target + ' already exists')
    md5 = hashlib.md5()
    part = target + '.part'
    with open(part, 'wb') as out:
        for chunk in made.read(0, made.size):
            out.write(chunk)
            md5.update(chunk)
    if md5.hexdigest() != made.md5:
        os.remove(part)
        sys.exit('the folder makes a different image than layout.txt records; nothing was written')
    os.replace(part, target)
    print('wrote %s: %d bytes, md5 %s' % (target, made.size, made.md5))


def main():
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == 'extract':
        extract(args[1], args[2])
    elif len(args) == 5 and args[0] == 'extract' and args[3] == '--share':
        extract(args[1], args[2], args[4])
    elif len(args) == 2 and args[0] == 'verify':
        verify(args[1])
    elif len(args) == 3 and args[0] == 'iso':
        to_iso(args[1], args[2])
    else:
        sys.exit(__doc__.strip())


if __name__ == '__main__':
    main()
