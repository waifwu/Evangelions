// Ink cuts are taken from the two English transfer sheets, in source pixels.
Mask ink(int line){
 int cut[]={0,82,156,232,320,431,527,650,772,860,997,1138,1254};
 int t=cut[line],b=cut[line+1];
 if(line==2)b=234;if(line==3)t=225;
 if(line==4)b=464;if(line==5)b=542;if(line==7)b=791;
 Mask m=transfer("ink",t,b);
 for(int j=0;j<m.h;j++)for(int x=0;x<m.w;x++){
 int y=t+j;
 if((line==1&&y>143&&((x>510&&x<670)||x>775))||(line==2&&y>=226&&x<800)||(line==3&& (x<500||x>755))||
 (line==4&&y>=430&&x>280&&x<859)||(line==5&&((x<350||x>880||(y<458&&x>650))||(y>=524&&(x<520||x>610))))||
 (line==6&&x>520&&x<610&&y<543)||(line==7&&y>=766&&(x<350||x>960||x>510))||
 (line==8&&((y<791&&x>350&&x<960)||x<230||x>1040)))m.at(x,j)=0;}
 return m.trim();
}
Mask sign(int i){int y[]={0,260,492,807,1020,1254};return transfer("signs",y[i],y[i+1]).trim();}
void hands(){
 Im a(1358);
 a.clear(260,107,279,115);a.clear(364,92,379,100);a.clean(70,0,488,256,[](int x,int y,C p){return (p.b>p.r-1&&p.b>p.g+1)||(y>=93&&y<=115&&x>233&&x<377);},5);
 auto letter=[&](int i,int x,int y,int w,int h){
 Run q(ink(i),x,y,w,h,-.132,.12);
 q.put(a,0x2f3273,2.7,1.35);q.put(a,0x414774,.62,1.35);};
 letter(0,80,30,280,32);letter(1,88,103,389,31);letter(2,99,173,290,32);letter(3,115,250,110,33);a.clear(266,107,274,113);a.clear(369,94,374,98);a.finish(1358);
 a=Im(1218);
 a.area(85,24,423,238,[](int x,int y,C& p){
 if((x<105&&y<46&&x+y<132)||(x>396&&y<40&&x-y>376)||(y>217&&(x<105||x>404)))return;
 double g=191+sin(.035*x+.008*y)*1.4+cos(.19*y)*.55;
 p=C(g,g+5,g+3,255);});
 auto party=[&](int i,int x,int y,int w,int h){
 Run q(ink(i),x,y,w,h,-.018);q.put(a,0xfafaf1,.9,.8,1,1,1);q.put(a,0x030303,.38,1.1);};
 party(4,92,39,327,58);party(5,153,100,221,59);party(6,109,166,291,65);a.clear(310,90,318,96);a.finish(1218);
 for(int n:{1418,2714,2718}){
 a=Im(n);bool big=n==1418;
 if(big)a.clean(199,74,335,176,[](int x,int y,C p){return p.g<180&&p.r<195&&p.b>p.g-4&&abs(x-264)<min(71.,123-.38*y);},2);
 else a.clean(63,80,124,115,[](int x,int y,C p){return p.g<166;},1);
 auto heart=[&](int i,double x,double y,double w,double h){
 Run q(ink(i),x,y,w,h,-.02);
 q.put(a,0x372239,big?2.8:.6,.46);q.put(a,big?0x2c212b:0x503943,big?.55:.26);};
 if(big){heart(10,194,85,135,34);heart(11,211,133,99,32);}
 else{heart(10,64,84,57,10);heart(11,71,100,41,11);}
 a.finish(n);}
 for(int n:{1419,2677}){
 a=Im(n);bool big=n==1419;
 if(big)a.clean(91,0,405,216,[](int x,int y,C p){
 double v=y+.131*(x-110);
 return x>90+.134*y&&x<396+.102*y&&v<215&&v>22&&p.g<211&&p.r<208&&abs(p.r-p.g)<33;},2);
 else a.clean(4,5,59,49,[](int x,int y,C p){return p.g<190&&abs(p.r-p.g)<40;},1);
 if(big){a.clear(94,44,102,59);a.clear(103,114,110,122);}
 auto warning=[&](int i,double x,double y,double w,double h){
 Run q(ink(i),x,y,w,h,big?-.131:0,big?.135:0);
 q.put(a,0x342f27,big?2.5:.55,.4);q.put(a,0x444338,big?.62:.16,1.1);};
 if(big){warning(7,99,51,287,49);warning(8,116,106,272,47);warning(9,135,159,240,48);}
 else{warning(7,5,7,53,11);warning(8,6,21,51,10);warning(9,8,34,47,11);}
 a.finish(n);}
 a=Im(2255);
 a.clean(311,177,454,308,[](int x,int y,C p){return p.r<57;},3,320);
 Run(sign(2),315,205,136,96,-.19,.1).put(a,0x100707,2.3,.75);a.finish(2255);
 a=Im(2268);
 a.clean(48,31,258,210,[](int x,int y,C p){return p.r>221&&p.g>206&&p.b<153;},2,230);
 Run(sign(2),49,57,199,134,.19,-.05).put(a,0xffe57a,.65);a.finish(2268);
}
void roster(){
 Im a(2625);
 C dark(0x584e35);
 a.clear(57,0,161,18);
 Run(sign(3),54,2,107,15,-.005).put(a,dark,.48,1.25);
 string days[]={"Mon","Tue","Wed","Thu","Fri","Sat","Sun"};
 string jobs[]={"Breakfast","Dinner","Trash","Bath","Laundry"};
 int xx[]={29,54,79,104,128,152,176,200},yy[]={19,36,52,70,90,110,131};
 string cells[]={"SSSMSSA","SASSMAS","SMSASSS","SSMSASM","SASMSSS"};
 for(int j=0;j<6;j++)for(int i=-1;i<7;i++){
 if(i<0&&!j)continue;
 int l=i<0?0:xx[i]+1,r=xx[i+1]-1,t=yy[j]+1,b=yy[j+1]-1;
 char k=i>=0&&j?cells[j-1][i]:' ';
 if(k=='M'||k=='A'){
 a.rect(l,t,r,b,0xf6ebcd);
 int cx=(l+r)/2,cy=(t+b)/2;
 a.area(l,t,r,b,[&](int x,int y,C& p){
 double u=(x-cx)/7.,v=(y-cy)/((b-t)*.46);
 double d=k=='A'?hypot(u,v):hypot(u,v+.4*sqrt(abs(u)))-.15*abs(u);
 if(k=='M')d=hypot(u,v-.26+.87*abs(u))-.035*abs(u);
 double dist=abs(d-.92);
 p=mix(p,dark,.84-dist*6.2);
 });
 int x=(l+r)/2,y=(t+b)/2;
 
 label(a,string(1,k),x-3,y-3,6,6,dark,sans);continue;}
 a.rect(l,t,r,b,((i+j)&1)?0xf7edcf:0xf6ebcd);
 if(i==-1)label(a,jobs[j-1],1,t+3,25,9,dark,pen,0,0,.37,1.25);
 else if(!j)label(a,days[i],l+2,t+3,r-l-4,9,dark,pen,0,0,.38,1.2);
 else Run(sign(4),l+1,t+3,r-l-2,9,-.03*((i+j)%3-1)).put(a,dark,.32,1.34);
 }
 a.finish(2625);
}
