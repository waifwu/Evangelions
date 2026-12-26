#!/usr/bin/env python3
"""Bring the translators' wording for interface terms in line with the finished game's menus.

usage: align_terms.py [--write]     (run from the eva2_psp folder; without --write it only lists)

Each rule is (pattern in the Japanese, pattern in the English, replacement).  A change is kept only if
the answer still passes tools/check_translation.py; the others are listed for a hand fix.
"""
import glob, json, os, re, sys
sys.path.insert(0, 'tools')
import check_translation

RULES = [
    ('事務技能', r'\b(?:[Aa]dmin|[Cc]lerical|[Oo]ffice)(?:istrative)? skill', 'Desk skill'),
    ('事務技能', r'\bAdmin (Training|Drill)', r'Desk \1'),
    ('情報技能', r'\b(?:[Ii]nformation|[Ii]nfo) skill', 'Intel skill'),
    ('白兵技能', r'\b(?:[Cc]lose[- ])?[Cc]ombat skill', 'Melee skill'),
    ('参謀技能', r'\b[Ss]trategy skill', 'Tactics skill'),
    ('参謀技能', r'\bTactic (Training|Drill)', r'Tactics \1'),
    ('開発技能', r'\b[Dd]evelopment skill', 'R&D skill'),
    ('オペレート技能', r'\bOperator (Training|skill)', r'Operation \1'),
    ('オペレート技能', r'\boperation skill', 'Operation skill'),
    ('諜報技能', r'\b(?:[Ee]spionage|[Ii]ntelligence|[Ii]ntel) skill', 'Spy skill'),
    ('シンクロ技能', r'\bsync skill', 'Sync skill'),
    ('最深度情報', r'\bDeepest Info\b', 'Top Secret'),
    ('ΑΤフィールド|ＡＴフィールド', r'\bAT Field', 'A.T. Field'),
    ('Σ機関', r'\bSigma Engine', 'S2 Engine'),
    ('特殊偽造ＩＤを偽造', r'Forged a special forged ID', 'Made a Forged ID'),
    ('特殊偽造ＩＤ', r'\ba special forged ID', 'a Forged ID'),
    ('葛城さん', r'\bMs\. Katsuragi', 'Katsuragi-san'),
    ('○ボタン', r'\b(?:the )?(?:O|Circle) button', 'the ○ button'),
    ('△ボタン', r'\b(?:the )?Triangle button', 'the △ button'),
    ('×ボタン', r'\b(?:the )?(?:X|Cross) button', 'the × button'),
    ('□ボタン', r'\b(?:the )?Square button', 'the □ button'),
    ('体調の水分|水分を回復|水分が|水分、', r'(?<!quench )\bthirst\b', 'hydration'),
    ('体調の眠気|眠気を回復', r'\bsleepiness\b', 'sleep need'),
    ('非公開情報', r'\bsecret info\b(?<!top secret info)', 'classified info'),
    ('事務', r'\bAdmin\b', 'Desk'),
    ('所持していると', r'^When held', 'While held'),
]

# answers the rules cannot fit into the room the program gives them
BY_HAND = {
    'p11308': 'Use to restore hunger, hydration and sleep.',
    'p11309': 'Hunger, hydration,\nsleep restored!',
    'p11995': 'Tactics Drill',
    # seen in the game: the tutorial list showed "Life Part" beside the page title "The Daily Life Phase"
    'p12217': 'Daily Life',
    'p12218': 'Battle',
    # the status screen's skill column, and the skill names that go before "training done"
    'p13580': '       Desk %02d\n      Intel %02d\n      Melee %02d\n%s  %02d\n',
    'p13581': '       Desk %02d\n      Intel %02d\n      Melee %02d\n',
    'p13064': 'Operation',
    'p13065': 'Spy',
    'p13066': 'Desk',
    'p13067': 'Intel',
    'p13068': 'Melee',
    'p12741': 'did Intel training',
}

def main():
    write = '--write' in sys.argv
    src = {}
    for f in glob.glob('work/tr/in/*.jsonl'):
        for l in open(f, encoding='utf-8'):
            r = json.loads(l)
            if 'id' in r:
                src[r['id']] = r
    done = failed = 0
    for f in sorted(glob.glob('work/tr/out/*.jsonl')):
        rows, changed = [], False
        for l in open(f, encoding='utf-8'):
            if not l.strip():
                continue
            r = json.loads(l)
            item, en = src.get(r['id']), r['en']
            new = en
            if item:
                for jp, pat, rep in RULES:
                    if re.search(jp, item['jp']):
                        new = re.sub(pat, rep, new)
                new = re.sub(r'(?m)^the ([○△×□])', r'The \1', new)
                new = BY_HAND.get(r['id'], new)
            if new != en:
                bad = check_translation.check(item, new)
                if bad:
                    failed += 1
                    print('HAND', r['id'], item.get('max_bytes', ''), repr(item['jp']), '\n     now ', repr(en), '\n     want', repr(new), '\n     ', bad)
                else:
                    done += 1
                    print('ok  ', r['id'], repr(en[:90]), '->', repr(new[:90]))
                    r['en'] = new
                    changed = True
            rows.append(r)
        if changed and write:
            with open(f, 'w', encoding='utf-8') as o:
                for r in rows:
                    o.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(done, 'changed' if write else 'would change', '|', failed, 'need a hand fix')

main()
