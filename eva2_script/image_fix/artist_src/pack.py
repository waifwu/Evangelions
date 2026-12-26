"""Validate finished PNGs and serialize them using the project's HGPT encoder."""
from pathlib import Path
import subprocess,sys
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import lib

original=here.parent.parent/'image_check'/'for_artist'
localized=here.parent/'artist_en'
dest=here.parent/'artist_bin'
dest.mkdir(exist_ok=True)
ids=sorted(int(f.stem) for f in original.glob('*.png'))
assert len(ids)==70 and set(ids)=={int(f.stem) for f in localized.glob('*.png')}
read=lambda f:subprocess.check_output([sys.argv[1],str(f)])
with (here/'validation.tsv').open('w') as log:
 print('ID','Size','Changed pixels','Alpha changes','Places','Colors',sep='\t',file=log)
 for n in ids:
  name=f'{n}.png'
  old=read(original/name)
  now=read(localized/name)
  p=lib.picture(n)
  assert (original/name).read_bytes()[16:26]==(localized/name).read_bytes()[16:26],n
  assert p.rgba==old and old!=now,(n,'source differs')
  changed=sum(old[i:i+4]!=now[i:i+4] for i in range(0,len(old),4))
  alpha=sum(x!=y for x,y in zip(old[3::4],now[3::4]))
  colors=len(set(zip(now[::4],now[1::4],now[2::4],now[3::4])))
  print(n,f'{p.w}x{p.h}',changed,alpha,len(lib.places(n)),colors,sep='\t',file=log)
  if alpha and not (2341<=n<=2356 or n in (2333,2465)):print('check alpha',n,alpha)
  b=p.redrawn(now)
  assert len(b)==len(p.u) and lib.hgpt.decode(b)['rgba']==now,(n,p.note)
  (dest/f'{n}.bin').write_bytes(b)
print(len(ids),'textures round-tripped exactly')
