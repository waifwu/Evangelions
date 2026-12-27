"""Holes and steps in recordings of raw.mjs: python3 holes.py <name>...   A hole: both sides exactly 0 for 8 samples or more, between samples that sound."""
import array, sys
for n in sys.argv[1:]:
    a = array.array('h', open(n + '.s16', 'rb').read()); L, R = a[0::2], a[1::2]; N = len(L); holes = []; i = 0
    while i < N:
        if L[i] == 0 and R[i] == 0:
            j = i
            while j < N and L[j] == 0 and R[j] == 0: j += 1
            if j - i >= 8 and i > 0 and j < N: holes.append((i, j - i, max(abs(L[i-1]), abs(R[i-1])), max(abs(L[j]), abs(R[j]))))
            i = j
        else: i += 1
    hard = [h for h in holes if max(h[2], h[3]) > 100]; peak = max(map(abs, a), default=0)
    print(f"{n.split('/')[-1]:12} {N/44100:5.1f} s, loudest {peak}, holes {len(holes)}, with a hard edge {len(hard)} = {len(hard)/max(N/44100,1):.1f} a second, together {sum(h[1] for h in hard)/44.1:.0f} ms; lengths in ms {sorted({round(h[1]/44.1,1) for h in hard})[:14]}; first at s {[round(h[0]/44100,2) for h in hard[:8]]}")
