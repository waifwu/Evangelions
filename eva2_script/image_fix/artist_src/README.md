# English picture set

[Compare all 70 pairs](../artist_review.html) · [English PNGs](../artist_en/) · [Unpacked game textures](../artist_bin/) · [Placement list](placed.csv)

The scope follows [the artist list](../../image_check/for_artist/LIST.md). The original PNGs, the live game data, and the separate 120-picture batch are untouched. Keep these game assets private.

## Checks

The [per-picture results](validation.tsv) record dimensions, pixel changes, alpha changes, placements, and palette counts. Every PNG uses its own source palette. Only the two logos and the fifteen credit sheets change the alpha channel, where the lettering itself is transparent or glowing. Every exported texture decoded back to exactly the supplied English pixels. A separate test build with the project's archive writer placed all 80 copies in 34 files at their existing lengths. The build recompressed four other members losslessly. This was an archive test, with no gameplay or animated credit-roll test.

## Review notes

- [Credit positions and English readings](credits.tsv) give the 140 translated pieces in sheet order. The game assembles names and roles from different rows. The entries use the original locations, with condensed lettering and two lines for some long names. The advance, vertical crop and legibility of the smallest names should be checked in motion.
- The credits use the project transcription plus the name references below. These are supporting credits from multiple titles. A complete official English staff list for this release was unavailable. Particularly tentative readings include Akiyoshi Kano, Megumi Toyama, Charatex and These Days.
- The contract names in 1148 and 1371 and the monitor captions in 1336 follow the draft readings. The smallest monitor repeats the generic observatory label because its number is indistinct. The flower-stand cards in 1278 use short congratulations. The scrawl in 2255 and 2268 is interpreted as Kaji. The original logo treatment is retained around the new NEON GENESIS heading.
- The room sheets use abbreviations and a few inferred words where the type was indistinct. These include the small produce labels, class subjects, book covers and sale flyer. The timetable uses English initials. Small lettering can blur at game scale.
- The darkest collage captions were compared with the large Japanese cards. The matches for 170, 171 and 172 include cards 1493, 1450 and 1586 respectively. The English text follows [the caption catalog](../../image_check/pairs.csv).

## Rebuilding locally

The two lettering sheets were made with the built-in image generator using [these prompts](prompts.txt). The C++ utility applies the lettering, perspective, effects and palette constraints at native texture sizes. It uses macOS supplemental fonts, FreeType, libpng and pkg-config. Run from this folder. The rebuild replaces just the outputs for this batch.

```sh
mkdir -p ../artist_en
work=$(mktemp -d)
clang++ -O2 -std=c++17 $(pkg-config --cflags freetype2 libpng) build.cpp -o "$work/build" $(pkg-config --libs freetype2 libpng)
"$work/build"
clang++ -O2 -std=c++17 $(pkg-config --cflags freetype2 libpng) pixels.cpp -o "$work/pixels" $(pkg-config --libs freetype2 libpng)
python3 -B pack.py "$work/pixels"
python3 -B ../put_pictures.py build ../artist_bin ../../../eva2_recomp/ps2-web-recomp/games/eva2/data-english "$work/check"
```

The last command makes a test build in a fresh temporary directory. For a combined patch, use both sets of unpacked .bin files in the same build, since different pictures can share an archive.

## Name references

The following links document individual spellings and alternate credits consulted during transcription.

- [塚越洋](https://www.mobygames.com/person/528601/yo-tsukagoshi/)
- [佐々木哲哉](https://www.mobygames.com/person/55589/tetsuya-sasaki/)
- [今西智明](https://www.mobygames.com/person/83877/tomoaki-imanishi/credits/)
- [渡辺浩孝](https://www.mobygames.com/person/158498/hirotaka-watanabe/)
- [稲垣浩文](https://www.mobygames.com/person/83878/hirofumi-inagaki/)
- [須江剛](https://www.mobygames.com/game/40569/dragon-drive-d-masters-shot/credits/gamecube/)
- [岡本吉弘](https://www.mobygames.com/person/253182/yoshihiro-okamoto/)
- [櫻井剛](https://www.mobygames.com/game/63167/tales-of-the-heroes-twin-brave/credits/psp/)
- [吉良勝弥](https://www.mobygames.com/person/458971/katsuya-kira/)
- [岩田裕司](https://www.mobygames.com/game/263879/gunparade-march/credits/playstation/?autoplatform=true)
- [櫻井真実](https://www.mobygames.com/game/67585/tales-of-the-world-radiant-mythology/credits/psp/)
- [長亨](https://www.mobygames.com/game/163091/over-my-remain/credits/psp/)
- [長谷川浩](https://www.mobygames.com/person/204985/hiroshi-hasegawa/)
- [田川修](https://www.mobygames.com/game/34421/castle-of-shikigami-iii/)
- [林原裕之](https://www.mobygames.com/person/406104/hiroyuki-hayashibara/)
- [深澤正俊](https://www.mobygames.com/person/539777/masatoshi-fukazawa/)
- [高崎知良](https://www.mobygames.com/game/59227/abarenbo-princess/credits/ps2/)
- [川元利華](https://www.mobygames.com/person/239110/rika-kawamoto/)
- [東有紀](https://www.mobygames.com/person/82640/yuki-azuma/)
- [赤星衣美](https://www.mobygames.com/game/21312/mobile-light-force-2/)
- [吉田猛](https://www.mobygames.com/person/395687/takeshi-yoshida/)
- [島村陽一](https://www.mobygames.com/person/319859/youichi-shimamura/)
- [安田拓也](https://www.mobygames.com/person/456589/takuya-yasuda/)
- [神保直史](https://www.mobygames.com/person/139268/tadashi-jinbo/)
- [久保勝範](https://www.mobygames.com/person/242389/katsunori-kubo/)
- [黒沢豪](https://www.mobygames.com/game/252235/samurai-deeper-kyo/credits/playstation/)
- [八束洋子](https://www.mobygames.com/game/143625/rahxephon-sokyu-gensokyoku/credits/ps2/)
- [澤田悦己](https://www.mobygames.com/person/147959/yoshimi-sawada/credits/)
- [西澤冬樹](https://www.mobygames.com/person/283142/fuyuki-nishizawa/credits/)
- [中田理生](https://www.mobygames.com/person/300215/rio-nakata/)
- [田中穣](https://www.mobygames.com/person/129596/minoru-tanaka/)
- [星合真樹](https://www.mobygames.com/person/330738/masaki-hoshiai/)
- [後藤能孝](https://www.mobygames.com/game/141999/dai-2-ji-super-robot-taisen-z-saisei-hen/credits/psp/)
- [大野聡](https://www.mobygames.com/game/61665/sd-gundam-g-generation-advance/credits/gameboy-advance/)
- [芝村裕吏](https://www.mobygames.com/person/539413/yuri-shibamura/)
- [鵜之澤伸](https://www.mobygames.com/person/83875/shin-unozawa/)
- [田中英行](https://www.mobygames.com/person/513099/hideyuki-tanaka/)
- [松本健](https://www.mobygames.com/game/111347/tora-tora-tora/credits/playstation/)
- [末次誉亮](https://www.mobygames.com/person/319858/homare/)
- [佐川勝昭](https://acgwiki.tw/people-88647)
- [可徳和隆](https://www.mobygames.com/person/246638/kazutaka-katoku/)
- [東海林隆](https://www.mobygames.com/person/474046/takashi-shoji/)
