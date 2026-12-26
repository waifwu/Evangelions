// Run with Node from eva2_psp. Import the English lettering from the edited
// frames into the original 8-bit textures, preserving all other texels.
// Coordinates follow the 480x272 PSP image. Only the named areas are imported.
import {execFileSync} from 'node:child_process';
import {readdirSync, readFileSync, writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';

const dir = 'build/event_pictures';
const rect = (x,y,r,b) => [[x,y],[r,y],[r,b],[x,b]];
const station = [
  [[67,21],[152,23],[235,36],[276,47],[276,73],[246,66],[138,51],[67,40]],
  rect(54,115,156,129)
];
const areas = {
  1: [rect(226,82,341,131)],
  2: [rect(232,81,349,131)],
  6: station, 7: station, 8: station,
  12: [[[46,91],[122,36],[196,49],[420,102],[480,124],[480,239],[339,236],[317,263],[61,154]]],
  15: [
    [[130,189],[226,148],[256,157],[359,126],[375,166],[152,252]],
    [[403,235],[480,200],[480,264],[415,264]]
  ],
  21: [
    [[43,8],[170,8],[159,30],[163,46],[192,60],[192,85],[177,92],[193,105],[198,162],[57,161]],
    [[291,8],[480,8],[480,163],[423,159],[375,139],[364,106],[325,78]]
  ],
  23: [[[250,70],[324,67],[418,43],[454,107],[453,149],[291,179],[238,151],[250,130]]],
  27: [[[74,8],[480,8],[480,264],[125,264]]]
};

function inside(x,y,poly) {
  let hit=false;
  for (let i=0,j=poly.length-1;i<poly.length;j=i++) {
    const [x1,y1]=poly[j], [x2,y2]=poly[i];
    if ((y1>y)!==(y2>y) && x < x1+(y-y1)*(x2-x1)/(y2-y1)) hit=!hit;
  }
  return hit;
}

function importFrame(number) {
  const key=String(number).padStart(2,'0');
  const file=readdirSync(dir).find(f=>f.startsWith('0'+key+'_')&&f.endsWith('.jp.hpt'));
  assert(file);
  const data=readFileSync(dir+'/'+file);
  const w=480,h=272, offset=64, pal=offset+w*h+16;
  assert.equal(data.toString('ascii',0,4),'HGPT');
  assert.equal(data.readUInt16LE(4),16);
  assert.equal(data.readUInt16LE(18),0x13);
  assert.equal(data.readUInt16LE(20),w);
  assert.equal(data.readUInt16LE(22),h);
  assert.equal(data.length,pal+1024);
  for (let c=0;c<256;c++) assert.equal(data[pal+4*c+3],128);
  // The two register passes have complementary date glyphs. Import the
  // handwritten 3 from the first pass to retain the original date 6/9/30.
  const filter=number===27
    ? ['-i',dir+'/art/register-first.png','-filter_complex',
       '[1:v]format=rgb24,crop=29:41:1407:288[d];[0:v][d]overlay=1498:258:format=rgb,scale=480:272:flags=lanczos']
    : ['-vf','scale=480:272:flags=lanczos'];
  const rgb=execFileSync('ffmpeg',['-v','error','-i',dir+'/art/'+key+'.png',
    ...filter,'-pix_fmt','rgb24','-frames:v','1','-f','rawvideo','-']);
  assert.equal(rgb.length,w*h*3);
  let changed=0;
  for(let y=8;y<264;y++) for(let x=0;x<w;x++) {
    if(!areas[number].some(poly=>inside(x+0.5,y+0.5,poly))) continue;
    // The game uses 16x8 tiles. Keep the original palette, including its PSP alpha.
    const address=offset+(y>>3)*w*8+(x>>4)*128+(y&7)*16+(x&15);
    const i=(y*w+x)*3;
    let best=Infinity, idx=0;
    for (let c=0;c<256;c++) {
      const k=pal+c*4;
      const r=rgb[i]-data[k],g=rgb[i+1]-data[k+1],b=rgb[i+2]-data[k+2];
      const dist=3*r*r+4*g*g+2*b*b;
      if (dist<best) {best=dist;idx=c;}
    }
    if (data[address]!==idx) {data[address]=idx;changed++;}
  }
  assert(changed>0);
  writeFileSync(dir+'/'+file.replace('.jp.', '.en.'),data);
  console.log(key,changed,'changed texels');
}
const selected=process.argv.slice(2);
for(const key of selected.length?selected:Object.keys(areas)) importFrame(Number(key));
