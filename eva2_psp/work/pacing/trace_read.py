# Reads traces of trace.mjs: which of the game's pictures reached the screen.
# For every picture the display was given: how many new pictures of the canvas had come in since the one before
# (1 each is even; 0 is a picture shown twice, 2 one that nobody saw), and how long after the display's beat
# the canvas's pictures came in, the game's own and the ones between apart.
# python3 -I trace_read.py <trace.json> ...
import json, statistics as st, sys
for name in sys.argv[1:]:
    came, drawn, beats = [], [], []
    for e in json.load(open(name)):
        if e['name'] != 'Graphics.Pipeline' or e.get('ph') != 'X': continue
        a = e['args'].get('chrome_graphics_pipeline', {})
        step, sink = a.get('step'), (a.get('frame_sink_id') or {}).get('frame_sink_id', 0)
        if step == 'STEP_RECEIVE_COMPOSITOR_FRAME' and sink > 1 << 30: came.append(e['ts'] / 1000)
        elif step == 'STEP_SURFACE_AGGREGATION': drawn.append(e['ts'] / 1000)
        elif step == 'STEP_ISSUE_BEGIN_FRAME': beats.append(e['ts'] / 1000)
    came.sort(); drawn.sort(); beats.sort()
    # Beats of one refresh are issued to several clients at once: the first of each.
    first = [b for i, b in enumerate(beats) if i == 0 or b - beats[i - 1] > 5]
    new, k = [], 0
    for d in drawn:
        n = 0
        while k < len(came) and came[k] <= d: n += 1; k += 1
        new.append(n)
    new = new[2:-2]
    phase, j = [], 0
    for c in came:
        while j + 1 < len(first) and first[j + 1] <= c: j += 1
        if first and first[j] <= c: phase.append(c - first[j])
    draw_phase, j = [], 0
    for d in drawn:
        while j + 1 < len(first) and first[j + 1] <= d: j += 1
        if first and first[j] <= d: draw_phase.append(d - first[j])
    gaps = [b - a for a, b in zip(came, came[1:])]
    seconds = (drawn[-1] - drawn[0]) / 1000
    print(f"{name.split('/')[-1]}: {seconds:.1f} s, {len(first) / max((first[-1] - first[0]) / 1000, 1e-9):.1f} beats a second, {len(drawn)} drawn, {len(came)} pictures came")
    print(f"  drawn with 0/1/2+ new pictures: {new.count(0)}/{new.count(1)}/{sum(n > 1 for n in new)}")
    print('  ' + ''.join(str(min(n, 9)) for n in new[:180]))
    for i in (0, 1):
        p = phase[i::2]
        if p: print(f"  every second picture ({'odd' if i else 'even'}): came {st.mean(p):.1f} ms after the beat ({min(p):.1f} to {max(p):.1f}, spread {st.pstdev(p):.1f})")
    print(f"  the display's picture was put together {st.mean(draw_phase):.1f} ms after the beat ({min(draw_phase):.1f} to {max(draw_phase):.1f})")
    print(f"  time between pictures coming in: {min(gaps):.1f} to {max(gaps):.1f} ms, spread {st.pstdev(gaps):.1f}")
