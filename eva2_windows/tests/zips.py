#!/usr/bin/env python3
"""Makes the ZIP files that tests/parts.cpp imports, good ones and bad ones: zips.py <empty or missing folder>

list.txt says for each what the import has to answer: "1" for one save, "0" for none, or the words of the error.
"""
import io, os, struct, sys, zipfile

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
wanted = []
SAVE = {'ULJS00061_USR0000/PARAM.SFO': b'sfo' * 1600, 'ULJS00061_USR0000/SECURE.BIN': bytes(range(256)) * 2000, 'ULJS00061_USR0000/ICON0.PNG': os.urandom(20000)}
DAMAGED, NAME, BIG = 'This is not a ZIP file, or it is damaged.', 'It has a file name that is not allowed: ', 'The ZIP file is too large.'


def put(name, data, says='1'):
    with open(os.path.join(out, name + '.zip'), 'wb') as f:
        f.write(data)
    wanted.append(f'{name}\t{says}')


def make(files, method=zipfile.ZIP_DEFLATED, stream=False, comment=b''):
    class Pipe(io.RawIOBase):  # cannot go back, so sums and sizes come after the files
        def __init__(self): self.b = bytearray()
        def writable(self): return True
        def write(self, d): self.b += d; return len(d)
    f = Pipe() if stream else io.BytesIO()
    with zipfile.ZipFile(f, 'w', method) as z:
        z.comment = comment
        for name, data in files.items():
            info = zipfile.ZipInfo(name, (2026, 12, 1, 1, 2, 4))
            info.compress_type = method
            z.writestr(info, data)
    return bytes(f.b) if stream else f.getvalue()


def change(data, at, new):
    return data[:at] + new + data[at + len(new):]


# Good ones: as this app and the browser version write them, Java, PowerShell of Windows 10, and the Finder
good, stored = make(SAVE), make(SAVE, zipfile.ZIP_STORED)
put('deflated', good)
put('stored', stored)
put('stream', make(SAVE, stream=True))
put('comment', make(SAVE, comment=b'hello'))
put('in_folders', make({'my stick/PSP/SAVEDATA/' + k: v for k, v in SAVE.items()}))
put('small_letters', make({'psp/savedata/' + k: v for k, v in SAVE.items()}))
put('powershell', make({k.replace('/', '\\'): v for k, v in SAVE.items()}))
put('powershell_folders', make({('PSP/SAVEDATA/' + k).replace('/', '\\'): v for k, v in SAVE.items()}))
folder = 'ULJS00061_USR0000/'
put('finder', make({folder: b'', **SAVE, folder + '.DS_Store': b'x' * 6148, '__MACOSX/': b'', '__MACOSX/' + folder: b'', '__MACOSX/' + folder + '._PARAM.SFO': b'mac', '__MACOSX/._ULJS00061_USR0000': b'mac'}))
put('finder_savedata', make({**{'SAVEDATA/' + k: v for k, v in SAVE.items()}, '__MACOSX/SAVEDATA/' + folder + '._PARAM.SFO': b'mac'}))
put('cut_off', make({**SAVE, folder + 'SECURE.BIN.new': b'x', '.new/ULJS00061_USR0001/A': b'x'}))
put('almost_devices', make({**SAVE, folder + 'COMET': b'x', folder + 'COM10': b'x', folder + 'CONSOLE.TXT': b'x', folder + 'セーブ.BIN': b'x'}))
put('elsewhere', make({**SAVE, 'a/b/CON': b'x', 'a/b/what?': b'x', 'readme.txt': b'hi'}))
# Nothing in them
put('no_files', make({}), '0')
put('other_files', make({'readme.txt': b'hi'}), '0')
# Damaged ones
put('not_a_zip', b'hello' * 100, DAMAGED)
put('empty_file', b'', DAMAGED)
end = good.rindex(b'PK\5\6')
central = struct.unpack('<I', good[end + 16:end + 20])[0]
for at in (4 + 56, 5000, 6000, 20000):
    put(f'bit_{at}', change(good, at, bytes([good[at] ^ 1])), DAMAGED)
put('stored_bit', change(stored, 3000, bytes([stored[3000] ^ 4])), DAMAGED)
put('cut', good[:len(good) // 2], DAMAGED)
put('cut_middle', good[:3000] + good[3100:], DAMAGED)
both = lambda first, second, new: change(change(good, central + first, new), second, new)
put('sum_in_list', change(good, central + 16, b'\1\2\3\4'), DAMAGED)
put('sum_in_both', both(16, 14, b'\1\2\3\4'), DAMAGED)
put('size_small', both(24, 22, struct.pack('<I', 100)), DAMAGED)
put('size_large', both(24, 22, struct.pack('<I', 9000)), DAMAGED)
put('size_differs', change(good, 22, struct.pack('<I', 100)), DAMAGED)
put('name_differs', change(good, 30, b'X'), DAMAGED)
put('method_differs', change(good, 8, b'\0\0'), DAMAGED)
put('header_outside', change(good, central + 42, struct.pack('<I', 0x7FFFFFFF)), DAMAGED)
put('header_far_outside', change(good, central + 42, struct.pack('<I', 0xFFFFFFFF)), DAMAGED)
put('data_outside', both(20, 18, struct.pack('<I', 0x7FFFFFFF)), DAMAGED)
put('list_outside', change(good, end + 16, struct.pack('<I', 0x7FFFFFF0)), DAMAGED)
put('list_short', change(good, end + 12, struct.pack('<I', 5)), DAMAGED)
put('count_more', change(good, end + 8, struct.pack('<HH', 9, 9)), DAMAGED)
put('count_less', change(good, end + 8, struct.pack('<HH', 1, 1)), DAMAGED)
put('second_bad', change(good, good.index(b'SECURE.BIN') + 100, b'\xff\xff\xff'), DAMAGED)
# What it does not take
put('encrypted', both(8, 6, b'\1\0'), 'ULJS00061_USR0000/PARAM.SFO uses an unsupported compression method.')
put('lzma', make(SAVE, zipfile.ZIP_LZMA), 'ULJS00061_USR0000/PARAM.SFO uses an unsupported compression method.')
for i, bad in enumerate(['../SLOT/A', 'SAVEDATA/../A', 'SAVEDATA/SLOT/..', 'SAVEDATA/./A', '/SAVEDATA/SLOT/A', 'SLOT//A', 'SAVEDATA/SLOT/..\\..\\A', '\\SLOT\\A', 'C:\\SLOT\\A', 'C:SLOT/A',
                         'SLOT/A\tB', '..\\SLOT/A', '//', './SLOT/A', 'SLOT/A:B', 'SLOT/CON', 'SLOT/con.txt', 'SLOT/NUL .txt', 'COM1/A', 'SLOT/lpt9.x', 'SLOT/A.', 'SLOT/A ', 'SLOT./A', 'SLOT/A?', 'SLOT/A*', 'SLOT/A<B', 'SLOT/A|B', 'SLOT/A"B', 'SLOT/COM¹']):
    put(f'name_{i}', make({**SAVE, bad: b'x'}), NAME + bad)
put('bomb', make({'SLOT/A': bytes(200 << 20)}), BIG)
liar = make({'SLOT/A': bytes(50 << 20)})
liar_central = struct.unpack('<I', liar[-6:-2])[0]
put('bomb_liar', change(change(liar, liar_central + 24, struct.pack('<I', 10)), 22, struct.pack('<I', 10)), DAMAGED)
put('many', make({f'SLOT/{i}': b'' for i in range(6000)}, zipfile.ZIP_STORED), BIG)
put('large_file', make({'SLOT/A': os.urandom(1 << 20) * 65}, zipfile.ZIP_STORED), BIG)
put('two_large', make({'SLOT/A': bytes(40 << 20), 'SLOT/B': bytes(40 << 20)}), BIG)
with open(os.path.join(out, 'list.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(wanted) + '\n')
print(len(wanted), 'files')
