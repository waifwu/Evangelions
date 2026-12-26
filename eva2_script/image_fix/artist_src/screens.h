void magi(){
 Im a(1352);
 a.area(157,7,388,195,[&](int x,int y,C& p){
 double u=(x-186+.21*(y-3))/1.0819,v=y-3-.39*u;
 if(u<4||v<4||u>192||v>112)return;
 p=C(58+9*cos((u-100)/75)+4*sin(v/34),0,0,255);});
 Run no(type("DENIED",serif),197,29,166,75,.39,-.21);
 no.put(a,0xff0000,5,.47);no.put(a,0xff0000,.85,1.1);a.finish(1352);
 for(int n:{1353,1405,1395,1271}){
 a=Im(n);bool tiny=n==1271,yes=n==1353||n==1405;
 if(!tiny){
 a.area(397,0,512,75,[](int x,int y,C& p){
 double k=y-.265*(x-397);
 if(k<40&&k> -14&&p.r>p.g*.5)p=0;});
 Run title(type("RESOLUTION",serif),402,5,107,29,.265);
 title.put(a,0xff9c00,2,.78);title.put(a,0xffc80b,.48,1.15);
 }
 int x0=tiny?421:438,y0=tiny?14:107;
 a.area(x0,y0,x0+(tiny?80:77),y0+58,[&](int x,int y,C& p){
 double v=y-y0-.251*(x-x0);if(v>=1&&v<34)p=0;});
 Run verdict(type(yes?"APPROVED":"REJECTED",serif),x0+3,y0+6,tiny?74:69,23,.251);
 C col=yes?0x97e79d:tiny?0xff1700:0xc22c0f;
 if(!tiny)verdict.put(a,col,1.5,.52);
 verdict.put(a,col,tiny?.15:.46,1.1);
 a.finish(n);}
 for(int n:{1396,1397,1398,1400,1402}){
 a=Im(n);
 a.area(456,0,512,75,[](int x,int y,C& p){if(y<57+.27*(x-445)&&p.r>p.g*.6)p=0;});
 Run title(type("RESOLUTION",serif),457,-4,218,56,.265);
 title.put(a,0xff9c00,2.7,.68);title.put(a,0xffd42a,.5,1.08);a.finish(n);}
}
void grid(){
 Im a(1626),g=a;
 // Sample the unobstructed grid from its periodic neighbours.
 auto gridAt=[&](int x,int y){
 int xx=x;while(xx>=171)xx-=151;
 int yy=y;if(y<100)xx+=0;
 return clamp((g(xx,yy).g-7)/101.,0.,1.);};
 a.rect(134,141,380,250,0x070707);
 Run hope(type("HOPE","Arial Rounded Bold"),150,154,215,76);
 hope.put(a,0xc5713d,4,.65);hope.put(a,0xb87749,1.6,.97);
 a.area(134,141,380,250,[&](int x,int y,C& p){
 
 double noise=sin(x*653.32+y*23.78+cos(x*y*23.21)*5);
 if(p.r>20)p=p*(1+.075*noise),p.a=255;
 double k=gridAt(x,y);
 p=mix(p,0xf8f5ee,.395*k);});
 a.finish(1626);
 a=Im(1633);
 for(int y0:{-17,232}){
 a.area(193,y0,313,y0+29,[&](int x,int y,C& p){
 double z=sin(x*653.32+y*23.78+cos(x*y*23.21)*5)*6-abs(x-256)*.069;
 p=C(133+z,88+z,59+z,255);});
 Run(type("WARNING",sans),196,y0+1,114,25).put(a,0x100a06,.25);
 a.area(193,y0,313,y0+29,[&](int x,int y,C& p){
 int Y=y<45?y+155:y;
 double k=gridAt(x,Y);
 p=mix(p,0xf5ebe5,.39*k);});}
 a.finish(1633);
}
