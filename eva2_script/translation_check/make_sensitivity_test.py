#!/usr/bin/env python3
"""Measure how well a reviewer catches small errors, not just lines that are wholly wrong.

usage: make_sensitivity_test.py <folder holding batches/>
Copies three batches into sensitivity/ with one-word errors written into the English of rows
that are otherwise fine (a wrong number, a dropped "not", a swapped name), and records them in
sensitivity/planted.json. A reviewer then reads the copies with the usual brief; the share of
these it reports is the measure. Nothing here touches the real script.
"""
import json, os, re, sys

OUT = sys.argv[1]
PLANT = {
    '001_story': [
        ('S002-0029', "It's still going to take time.", "It won't take much longer."),          # まだ、かかるわよ
        ('S002-0031', 'By evening.', 'By morning.'),                                            # 夕方には
        ('S002-0049', 'without any training.', 'after a little training.'),                     # 訓練ナシで
        ('S002-0091', 'defeat it with Unit-02!', 'defeat it with Unit-01!'),                    # 弐号機で
        ('S004-0015', 'the Fifth Child.', 'the Fourth Child.'),                                 # フィフス
        ('S004-0033', 'candidate without going↵through', 'candidate after going↵through'),      # 通さず
        ('S005-0014', "It's been 15 years.", "It's been 50 years."),                            # １５年ぶり
        ('S005-0043', 'I lost my father', 'I lost my mother'),                                  # 父を亡くし
        ('S005-0058', 'Unless we defeat', 'Even if we defeat'),                                 # 倒さぬ限り
        ('S006-0018', 'for studying Japanese.', 'for studying German.'),                        # 日本語の勉強
        ('A002-0020', 'The Angel destroyed the Eva parts', 'The Angel captured the Eva parts'), # 破壊
        ('A002-0028', 'It will likely head here next.', 'It will likely head elsewhere next.'), # 次はここに
        ('A002-0049', 'Close-quarters combat', 'Long-range combat'),                            # 接近戦
        ('A002-0055', "It's not that we have no↵options...", 'We are out of↵options...'),       # ないわけではない
        ('A002-0063', "outside the target's range?", "inside the target's range?"),             # レンジ外
    ],
    '050_conversation': [
        ('IM0105-0358', 'Useful when', 'Useless when'),                                         # 役に立つ
        ('IM0105-0373', "really don't want to do anything.", 'really want to get things done.'),
        ('IM0105-0380', 'friendship, it', 'romance, it'),                                       # 友情
        ('IM0105-0393', 'you should have it.', "you shouldn't have it."),                       # 持っておくべき
        ('IM0105-0385', 'pick it up like this.', 'throw it away like this.'),                   # 手に取る
        ('IM0109-0012', 'Strange person.', 'Kind person.'),                                     # おかしな人
        ('IM0113-0003', 'Do you like me?', 'Do you hate me?'),                                  # 好きですか
        ('IM0116-0052', "Why won't you accept me!?", "Why won't you leave me!?"),               # 受け入れて
        ('IM0116-0056', "Don't look at me like that!!", 'Look at me like that!!'),              # 見るなよ
        ('IM0116-0059', 'Pen Pen cried angrily.', 'Pen Pen cried happily.'),                    # 怒ったように
        ('IM0117-0002', 'Asuka bit her lip.', 'Asuka bit her nail.'),                           # 唇を噛んだ
    ],
    '027_database': [
        ('DB-02-5', 'who had↵ties to SEELE', 'who had↵no ties to SEELE'),                       # 繋がりがある
        ('DB-03-5', 'reunite with the dead Yui', 'avenge the dead Yui'),                        # 再会する
        ('DB-00-6', '1st and 2nd branch in America↵and a 3rd branch in Germany', '1st and 2nd branch in Germany↵and a 3rd branch in America'),
        ('DB-02-15', 'a giant and singular nature', 'a tiny and singular nature'),              # 巨大で単一
        ('DB-03-21', 'loses its AT Field', 'gains its AT Field'),                               # 失う
    ],
}
os.makedirs(os.path.join(OUT, 'sensitivity'), exist_ok=True)
record = {}
for batch, plants in PLANT.items():
    lines = open(os.path.join(OUT, 'batches', batch + '.txt'), encoding='utf-8').read().split('\n')
    at = {re.match(r'\[([^\]]+)\]', l).group(1): n for n, l in enumerate(lines) if l.startswith('[')}
    for i, old, new in plants:
        n = at[i] + 2
        assert lines[n].startswith('EN: ') and lines[n].count(old) == 1, (batch, i, old, lines[n][:200])
        lines[n] = lines[n].replace(old, new)
    open(os.path.join(OUT, 'sensitivity', batch + '.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
    record[batch] = [{'id': i, 'was': old, 'now': new} for i, old, new in plants]
json.dump(record, open(os.path.join(OUT, 'sensitivity', 'planted.json'), 'w'), ensure_ascii=False, indent=1)
print({b: len(v) for b, v in record.items()})
