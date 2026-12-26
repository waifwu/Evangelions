void tiles(){
 for(int n:{169,170,171,172}){
 Im a(n);
 auto card=[&](int x,int y,vector<string>s,int width,int height,int color){
 int w=min(width,512-max(x,0));int cx=x<0?25:x+40;
 a.rect(max(0,x),y+2,x+80,y+38,0x050505);
 int row=y+20-(s.size()*(height+2)-2)/2;
 for(auto t:s){
 int W=min(w,int(height*t.size()*.91));
 Run q(type(t,narrow),cx-W/2,row,W,height);
 q.put(a,color,.85,.21);q.put(a,color,.25,1.2);
 row+=height+2;}
 };
 if(n==169){
 card(296,84,{"ANGEL","ANNIHILATED"},61,9,0x9e3a0e);
 card(136,204,{"OPERATION","COMPLETE"},59,12,0xffb447);
 card(376,244,{"PILOT CONFIRMED","DEAD"},69,9,0xf48a24);
 card(-24,364,{"STALEMATE"},49,10,0x421212);
 a.clear(0,183,33,203);label(a,"HOPE",1,187,33,12,0xed8823,narrow);
 
 auto copy=[&](int x,int y,int w,int h,int number,int sx,int sy,int sw,int sh){
 Im localized(out+to_string(number)+".png");
 a.area(x,y,x+w,y+h,[&](int X,int Y,C& p){
 double L=0;for(int i=0;i<5;i++)for(int j=0;j<5;j++)L+=localized(sx+sw*(X-x+(i+.5)/5)/w,sy+sh*(Y-y+(j+.5)/5)/h).lum()/6375.;
 p=mix(0x330704,0xffb747,L);});};
 copy(0,248,42,33,1218,90,30,328,208);
 copy(216,84,80,40,1059,80,7,339,215);
 }
 if(n==170){
 card(216,44,{"ENGAGED WITH NO","ENEMY DATA, CLOSE","COMBAT AVOIDED"},73,7,0x0a124a);
 card(376,84,{"ENGAGED AT THE","DEFENSE LINE BY THE","INTERCEPT SYSTEM"},73,7,0x10398a);
 card(-24,124,{"ANGEL ATTACKED","THE CITY"},49,8,0x2188cc);
 card(136,204,{"MAGI RETURNS","NO ANSWER"},70,10,0x45bcfc);
 card(296,324,{"UNIT-01 ANNIHILATED","THE TARGET"},72,8,0x22529b);
 }
 if(n==171){
 card(56,84,{"OPERATION","COMPLETE"},56,11,0x10772a);
 card(376,44,{"ANGEL","ANNIHILATED"},62,8,0x0b340f);
 card(216,164,{"\"EMERGENCY","SUMMONS\""},65,11,0x73d496);
 card(296,284,{"OPERATION","EXECUTED"},58,9,0x57c562);
 card(56,364,{"EVANGELION","ACTIVATED"},61,8,0x062507);
 a.area(480,165,512,195,[](int x,int y,C& p){double v=y-.39*(x-485);if(v>=166&&v<183&&x+.2*(y-165)>484)p=0x081206;});
 label(a,"DENIED",487,168,26,11,0x2e8e36,serif,.39,-.21,.28);
 }
 if(n==172){
 card(296,44,{"IMAGINARY SPACE","THE SEA OF DIRAC"},59,8,0x220c35);
 card(-24,84,{"SANDALPHON"},50,15,0x8a539e);
 card(136,124,{"ANGEL SELF-REPAIR","AND AMPLIFICATION","CONFIRMED"},72,8,0xb278cc);
 card(376,164,{"STALEMATE"},61,12,0xcf98ed);
 card(216,204,{"ATTACK"},65,22,0xefcdff);
 card(56,324,{"SHAMSHEL"},66,16,0x703788);
 card(376,324,{"ANGEL ATTACKED","THE CITY"},66,8,0x753889);
 }
 a.finish(n);}
}
void logos(){
 for(int n:{2333,2465}){
 Im a(n);bool big=n==2465;
 int end=big?46:21;
 a.area(big?150:68,0,big?310:143,end,[](int,int,C& p){if(p.b>p.r*.48||p.r<75)p=C(0,0);});
 // Continue the two gold strokes behind the original white-outlined heading.
 if(big){
 a.area(182,4,204,46,[](int x,int y,C& p){
 if(x>=186-.18*(y-25)&&x<=201-.055*(y-25)&&y>=5+abs(x-192)*.6)p=C(0xffef00);});
 a.area(238,36,251,46,[](int x,int y,C& p){if(x>239&&x<=244+(y-36)*.4)p=0xffed00;});}
 else{
 a.area(84,4,94,21,[](int x,int y,C& p){if(x>=86&&x<92)p=0xffe600;});}
 Run q(type("NEON GENESIS",serif),big?136:62,big?12:6,big?185:85,big?30:13);
 q.put(a,0x000000,0,1,0,0,big?2:1);
 q.put(a,0xffffff,0,1,0,0,big?1:0);
 if(big)q.put(a,0x020202);
 a.finish(n);}
}
