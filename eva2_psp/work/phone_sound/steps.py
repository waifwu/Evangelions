import array, sys
# Sudden bends: second difference far above what the 20 ms around it have
for n in sys.argv[1:]:
    a = array.array('h', open(n + '.s16', 'rb').read())[0::2]; d = [abs(a[i+1] - 2*a[i] + a[i-1]) for i in range(1, len(a)-1)]; W = 882; hits = []
    for w in range(0, len(d) - W, W):
        s = sorted(d[w:w+W]); ref = s[int(W*0.95)]; top = s[-1]
        if top > 8 * max(ref, 60): hits.append((round((w + d[w:w+W].index(top))/44100, 2), top, ref))
    print(f"{n.split('/')[-1]:8} {len(a)/44100:.1f} s: {len(hits)} sudden bends ({len(hits)/(len(a)/44100):.1f} a second)", hits[:5])
