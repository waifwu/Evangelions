#!/usr/bin/env python3
"""Take the sound track out of a PS2 .PSS movie and write it as a .wav file.

usage: pss_audio.py <movie.pss> <out.wav>

The sound is in private stream 1 of the MPEG program stream: each packet's data starts with a
4-byte stream tag, and the joined data is 'SShd' (format, sample rate, channels, interleave),
'SSbd' (byte count) and then 16-bit samples, one block of each channel after the other.
"""
import struct, sys, wave
src, out = sys.argv[1:3]
b = open(src, 'rb').read()
data = bytearray()
i = 0
while True:
    i = b.find(b'\x00\x00\x01', i)
    if i < 0 or i + 9 > len(b):
        break
    sid = b[i + 3]
    if sid == 0xBA:                       # pack header: fixed 14 bytes plus stuffing
        i += 14 + (b[i + 13] & 7)
    elif sid == 0xBD:
        n = struct.unpack_from('>H', b, i + 4)[0]
        head = 9 + b[i + 8]               # PES header with its optional fields
        data += b[i + head + 4:i + 6 + n] # skip the 4-byte stream tag
        i += 6 + n
    elif sid >= 0xBB:
        i += 6 + struct.unpack_from('>H', b, i + 4)[0]
    else:
        i += 4
h = data.find(b'SShd')
size, fmt, rate, ch, inter = struct.unpack_from('<5I', data, h + 4)
d = data.find(b'SSbd', h)
count = struct.unpack_from('<I', data, d + 4)[0]
pcm = bytes(data[d + 8:d + 8 + count])
if fmt != 1:
    sys.exit(f'sound format {fmt} is not 16-bit PCM; not handled')
frames = bytearray()
block = inter * ch
for a in range(0, len(pcm) - block + 1, block):
    chans = [pcm[a + c * inter:a + (c + 1) * inter] for c in range(ch)]
    for k in range(0, inter, 2):
        for c in chans:
            frames += c[k:k + 2]
w = wave.open(out, 'wb'); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(rate); w.writeframes(bytes(frames)); w.close()
print(f'{rate} Hz, {ch} channels, {len(frames) / (2 * ch * rate):.2f} s; {count} bytes declared, {len(pcm)} found')
