#!/usr/bin/env python3
"""List answers whose English lacks the agreed word for a term in the Japanese. usage: terms.py [batch prefix]"""
import collections, glob, json, re, sys
TERMS = [
    ('Σ機関|Ｓ２機関', r'S2 Engine'), ('兵装ビル', r'[Ww]eapons? [Bb]uilding|[Aa]rmament [Bb]uilding'), ('武器庫ビル', r'[Aa]rmory'),
    ('初号機', r'Unit-01|Eva-01|Unit 01'), ('弐号機', r'Unit-02|Eva-02'), ('零号機', r'Unit-00|Eva-00'), ('参号機', r'Unit-03|Eva-03'),
    ('四号機', r'Unit-04|Eva-04'), ('使徒', r'Angel'), ('ΑΤフィールド|ＡＴフィールド', r'A\.T\. Field'), ('ネルフ', r'NERV'), ('ゼーレ', r'SEELE'),
    ('マギ', r'MAGI'), ('第３新東京市|第三新東京市', r'Tokyo-3'), ('ジオフロント', r'Geofront'), ('セントラルドグマ', r'Central Dogma'),
    ('ターミナルドグマ', r'Terminal Dogma'), ('発令所', r'[Cc]ommand [Cc]enter'), ('ケイジ', r'[Cc]age'), ('エントリープラグ', r'[Ee]ntry [Pp]lug'),
    ('ダミープラグ', r'[Dd]ummy [Pp]lug'), ('シンクロ率', r'[Ss]ync'), ('アンビリカルケーブル', r'[Uu]mbilical'), ('プログナイフ|プログレッシブナイフ', r'Prog(ressive)? Knife'),
    ('パレットライフル', r'Pallet Rifle'), ('ポジトロンライフル', r'Positron Rifle'), ('ロンギヌスの槍', r'Spear of Longinus|Longinus'), ('パターン青', r'Pattern Blue'),
    ('人類補完計画', r'Human Instrumentality'), ('リリン', r'Lilin'), ('リリス', r'Lilith'), ('アダム', r'Adam'), ('戦自|戦略自衛隊', r'JSSDF'),
    ('国連軍', r'UN |U\.N\.'), ('セカンドインパクト', r'Second Impact'), ('サードインパクト', r'Third Impact'), ('ヘイフリック', r'Hayflick'), ('インパルス', r'[Ii]mpulse'),
    ('委員長', r'Class Rep|[Cc]hairman|[Cc]ommittee'), ('碇司令', r'Commander'), ('副司令', r'Sub-commander'), ('赤木博士', r'Dr\. Akagi'),
    ('葛城三佐', r'Major'), ('葛城一尉', r'Captain|Capt'), ('ペンペン', r'Pen Pen'), ('量産機', r'Mass Production|MP Eva|Mass-Production'), ('松代', r'Matsushiro'),
    ('チルドレン', r'Child'), ('トウジ', r'Toji'), ('ケンスケ', r'Kensuke'), ('カヲル', r'Kaworu'), ('加持', r'Kaji'), ('冬月', r'Fuyutsuki'), ('リツコ', r'Ritsuko'),
    ('ミサト', r'Misato'), ('アスカ', r'Asuka'), ('シンジ', r'Shinji'), ('綾波|レイ(?!ン|ヤ|ア|ル)', r'Ayanami|Rei'), ('ヒカリ', r'Hikari'), ('マヤ', r'Maya'), ('日向', r'Hyuga'), ('青葉', r'Aoba'),
]
pre = sys.argv[1] if len(sys.argv) > 1 else ''
src, out = {}, {}
for f in glob.glob(f'work/tr/in/{pre}*.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if 'id' in r: src[r['id']] = r
for f in glob.glob(f'work/tr/out/{pre}*.jsonl'):
    for l in open(f):
        if l.strip():
            r = json.loads(l); out[r['id']] = r['en']
miss = collections.defaultdict(list)
for k, en in out.items():
    if k not in src: continue
    for jp, pat in TERMS:
        if re.search(jp, src[k]['jp']) and not re.search(pat, en):
            miss[jp].append(k)
for jp, ks in sorted(miss.items(), key=lambda kv: -len(kv[1])):
    print(jp, len(ks))
    for k in ks[:4]:
        print('   ', k, src[k]['jp'].strip().replace('\n', '/')[:70], '=>', out[k].strip().replace('\n', '/')[:90])
print(len(out), 'answers read')
