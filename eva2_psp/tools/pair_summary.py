"""Counts from build/report/picture_pairs.csv, per PSP folder:  python3 -I pair_summary.py [csv]"""
import collections, csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'build', 'report', 'picture_pairs.csv'))))
pow2 = lambda n: n & (n - 1) == 0
folders = sorted(set(r['psp_key'].split('/')[0] for r in rows))
print('%-8s %6s | %6s %7s %-22s | %6s %6s %6s | %6s %6s' % ('folder', 'all', 'finer', 'similar', 'typical scale x*y', 'equal', 'coarse', 'mixed', 'differ', 'none'))
for f in folders + ['ALL']:
    R = [r for r in rows if f == 'ALL' or r['psp_key'].split('/')[0] == f]
    alike = [r for r in R if r['verdict'] in ('same', 'similar')]
    c = collections.Counter(r['resolution'] for r in alike)
    finer = [r for r in alike if r['resolution'] == 'ps2 finer']
    scales = collections.Counter(('%.2f' % float(r['scale_x']), '%.2f' % float(r['scale_y'])) for r in finer)
    typical = ', '.join('%sx%s (%d)' % (k[0], k[1], n) for k, n in scales.most_common(2))
    print('%-8s %6d | %6d %7d %-22s | %6d %6d %6d | %6d %6d' % (
        f, len(R), len(finer), sum(r['verdict'] == 'similar' for r in finer), typical, c['about equal'], c['ps2 coarser'], c['mixed'],
        sum(r['verdict'] == 'different' for r in R), sum(r['verdict'] == 'no partner' for r in R)))
print()
print('finer = same or similar picture, PS2 has clearly more pixels over the part shown; similar = how many of those are only "similar"')
alike = [r for r in rows if r['verdict'] in ('same', 'similar')]
finer = [r for r in alike if r['resolution'] == 'ps2 finer']
print('found by:', dict(collections.Counter(r['found_by'] for r in rows)))
print('verdicts:', dict(collections.Counter(r['verdict'] for r in rows)))
print('only alike when both are laid over black:', sum(r['alpha'] == 'over black' for r in alike))
print('PSP shows only a part of the PS2 picture (same or similar):', sum(r['ps2_rect'] != '0 0 %s %s' % (r['ps2_w'], r['ps2_h']) for r in alike))
print('among the finer ones:')
print('   bits PSP -> PS2:', dict(collections.Counter((r['psp_bits'], r['ps2_bits']) for r in finer)))
print('   PS2 picture has more colours than the PSP variant can hold:', sum(int(r['ps2_colours']) > (16 if r['psp_bits'] == '4' else 256) for r in finer if r['psp_bits'] != '32'))
print('   PS2 picture larger than 512 in a direction:', sum(max(int(r['ps2_w']), int(r['ps2_h'])) > 512 for r in finer))
print('   PS2 size not a power of two both ways:', sum(not (pow2(int(r['ps2_w'])) and pow2(int(r['ps2_h']))) for r in finer),
      ' PSP size not a power of two both ways:', sum(not (pow2(int(r['psp_w'])) and pow2(int(r['psp_h']))) for r in finer))
print('   PSP picture has a table of parts (rectangles in pixels):', sum(int(r['psp_parts']) > 0 for r in finer))
print('   size pairs:', collections.Counter('%sx%s <- %sx%s' % (r['psp_w'], r['psp_h'], r['ps2_w'], r['ps2_h']) for r in finer).most_common(14))
print('PSP sizes not a power of two both ways, per folder:', dict(collections.Counter(r['psp_key'].split('/')[0] for r in rows if not (pow2(int(r['psp_w'])) and pow2(int(r['psp_h']))))))
print('largest PSP picture:', max((int(r['psp_w']) * int(r['psp_h']), r['psp_w'], r['psp_h'], r['psp_key']) for r in rows)[1:])

print()
print('how much finer (PS2 pixels per PSP pixel over the part shown, area), same or similar pairs:')
bins = ((3.5, 99, '3.5 and more'), (1.9, 3.5, '1.9 to 3.5'), (1.2, 1.9, '1.2 to 1.9'), (1 / 1.2, 1.2, 'about equal'), (0, 1 / 1.2, 'coarser'))
for f in folders:
    R = [r for r in alike if r['psp_key'].split('/')[0] == f]
    area = [float(r['scale_x']) * float(r['scale_y']) for r in R]
    print('   %-8s' % f, ', '.join('%s: %d' % (name, sum(lo <= a < hi for a in area)) for lo, hi, name in bins))
print()
print('runner-up (another PS2 picture of the same name that is not a copy of the one chosen):')
close = [r for r in alike if r['runner_up'] and float(r['similarity']) - float(r['runner_up']) < 0.01]
print('   pairs with one:', sum(bool(r['runner_up']) for r in alike), ' within 0.01 of the winner:', len(close),
      dict(collections.Counter(r['psp_key'].split('/')[0] for r in close)))
print()
print('the part shown, commonest fits per size pair (same pairs only; the spread shows how exact the fit is):')
by = collections.defaultdict(collections.Counter)
for r in rows:
    if r['verdict'] == 'same' and max(int(r['psp_w']), int(r['psp_h'])) >= 200:
        by['%sx%s <- %sx%s' % (r['psp_w'], r['psp_h'], r['ps2_w'], r['ps2_h'])]['ps2 %s = psp %s' % (r['ps2_rect'], r['psp_rect'])] += 1
for k, c in sorted(by.items(), key=lambda kv: -sum(kv[1].values()))[:8]:
    print('   %-24s %5d pairs, %4d different fits; commonest: %s' % (k, sum(c.values()), len(c), '; '.join('%s (%d)' % x for x in c.most_common(3))))
