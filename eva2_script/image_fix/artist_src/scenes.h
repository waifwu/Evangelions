void documents(){
 Im a(1059);
 a.clean(82,0,389,142,[](int x,int y,C p){return y+.374*(x-96)<145&&p.r<77;},2);
 a.clean(112,62,402,217,[](int x,int y,C p){return y+.374*(x-96)>164&&p.r<91&&p.r<p.g+23&&y+.374*(x-120)<237;},1);
 auto plan=[&](string s,int x,int y,int w,int h){
 Run q(type(s,serif),x,y,w,h,-.374,.286);
 q.put(a,0x08040b,2.5,.32);q.put(a,0x050408,.48,1.08);};
 plan("OPERATION PLAN",91,74,274,60);
 plan("EP2-Type Salvage Procedure Outline",118,172,269,23);
 plan("(incl. LP3-Type Complement Procedure)",154,197,191,18);
 a.finish(1059);
 for(int id:{1148,1371}){
 a=Im(id);Im orig=a;bool sep=id==1371;
 // Work in paper coordinates, retaining the impressions of the hanko.
 auto mask=[](int x,int y,C p){
 double v=y-.39*(x-171),u=x+.4*(y-60);
 return (v<4&&u>206&&u<436)||(v>=12&&v<49&&u>151&&u<415)||
 (v>=49&&v<201&&u>145&&u<273)||(v>=201&&v<224&&u>151&&u<309)||(v>235&&u>124&&u<255);};
 a.clean(55,0,436,256,mask,0,400);
 Im stamps(1148);
 a.area(195,84,315,256,[&](int x,int y,C& p){
 C c=stamps(x,y);double alpha=clamp((c.r-c.g)/28.,0.,1.);
 if(c.r>c.g+3)p=mix(p,orig(x,y),alpha);});
 auto text=[&](string s,int x,int y,int w,int h,double blur=1.3){
 Run q(type(s,serif),x,y,w,h,.39,-.4);
 q.put(a,sep?0x3b1800:0x202023,blur,sep?.95:.82);};
 text("CONTRACT",246,-19,176,24,1.55);
 text("Uni Production Co., Ltd. (\"A\") and Cobalt Sky",182,21,223,10,.94);
 text("(the five members below)",177,36,132,10,.95);
 string names[]={"Teruo Kato","Tadamitsu Otsubo","Yoji Uozumi","Mikio Shimaki","Kazuki Anan"};
 for(int i=0;i<5;i++)text(names[i],172-i*13,54+i*32,99+(i==1?12:0),17,1.11);
 text("enter into an exclusive contract as follows.",111,207,159,10,.89);
 a.finish(id);}
 a=Im(1278);a.clean(110,12,406,40,[](int,int,C p){return p.r<216;},1);
 label(a,"J.A. COMPLETION UNVEILING CEREMONY",109,15,301,22,0x25211e,serif,0,0,.45,1.14);
 // The small flower cards repeat at either edge of the shot.
 for(int x:{7,94,412,491}){
 bool ja=x==7||x==412;
 a.area(x-1,181,x+24,240,[&](int X,int Y,C& p){p=mix(0xe1d9d0,0xfffcf8,.5+.47*sin((X-x)*.12));});
 if(x+29<512){a.rect(x+24,179,x+30,236,0xefe9e1);Run(turn(type("CONGRATULATIONS",narrow),1),x+25,181,4,43).put(a,0x453a2c,.34,.68);}label(a,"CONGRATS",x+1,184,21,7,0xab4022,narrow);
 if(ja)label(a,"J.A.",x+3,201,17,15,0x393632,serif,0,0,.41);
 else{label(a,"ON YOUR",x+2,197,20,7,0x393632,narrow);
 label(a,"SUCCESS",x+1,211,21,8,0x393632,narrow);}
 }
 a.finish(1278);
}
void ads(){
 Im a(1221);
 C blue=a(35,142),dog=a(239,86);
 a.rect(82,121,446,216,blue);
 a.rect(90,229,181,255,blue);
 a.area(178,94,338,122,[&](int x,int y,C& p){if(y>=96||p.g>150)p=x>209+(y-94)*.05&&x<314+(y-94)*.12?dog:blue;});
 a.rect(319,197,417,217,blue);a.rect(210,119,331,123,blue);a.area(210,115,327,123,[&](int x,int y,C& p){p=y<119&&x<316?dog:blue;});
 Run q(sign(0),66,126,379,64);q.put(a,0x19272a,1.6,.95,4,5,1);q.put(a,0xc4302b,.52);
 Run head(sign(1),175,97,163,21);head.put(a,0xfff9ef,1.2,1.6,0,0,2);head.put(a,0x38393a,.51);
 label(a,"Toll-free",96,234,80,14,0x394852,sans,0,0,.4);
 a.finish(1221);
 a=Im(1223);a.clear(181,141,260,151);
 Run(sign(0),181,142,78,8).put(a,0x775333,.74,.58);a.finish(1223);
}
void plates(){
 Im a(2568);
 a.clean(201,56,431,116,[](int,int,C p){return p.g<60;},1);
 Run q(type("AYANAMI",serif,5),198,63,240,45);
 q.put(a,0x849178,1.3,.68,1,2);q.put(a,0x05110c,1.5,.7,-1,-1);q.put(a,0x041006,.68);
 a.finish(2568);
 a=Im(2577);a.clean(106,40,399,154,[](int,int,C p){return p.g<130;},1);
 label(a,"KATSURAGI",91,61,325,71,0x061204,serif,0,0,.31,1.05);a.finish(2577);
 for(int id:{2573,2574,2575,3115}){
 a=Im(id);
 a.clean(197,23,312,49,[](int x,int y,C p){double v=y+.081*(x-198);return v>33&&v<47;},0);
 C c=id==2573?0x99ac93:id==2574?0x751a00:id==2575?0x061c3b:0x211d12;
 label(a,"TOKYO-3 LOOP LINE 7",200,36,110,9,c,narrow,-.081,.063,.2,id==2573?.83:1);
 a.finish(id);}
}
void monitors(){
 Im a(1336);
 // Keep the small Side-B suffixes already painted on the right.
 a.clean(194,84,276,123,[](int x,int y,C p){return (y>102||x<248)&&p.r>152&&p.g>152;},1);
 a.clean(327,74,450,122,[](int x,int y,C p){return p.b>157&&p.g>197&&x<445&&(y>=97||x<411);},0);
 a.clear(440,156,512,185);
 Im initial=a;
 a.area(105,91,190,123,[&](int x,int y,C& p){if(x<175+(y-91)*.23&&x>103+(y-91)*.19)p=initial(x-6,y-38);});
 a.area(329,96,453,123,[&](int x,int y,C& p){if(x<449&&y<122)p=mix(a(x,94),a(x,123),.03*(y-96));});
 auto t=[&](string s,int x,int y,int w,int h){
 Run r(type(s,narrow),x,y,w,h,-.02,.16);
 r.put(a,0x392d40,1,.82,0,1,1);r.put(a,0xfffdf5,.48,1.16);};
 t("23rd Warning Group",106,94,63,10);
 t("Optical Obs. Side-B",109,108,74,12);
 t("23rd Warning Group",196,87,74,13);
 t("Optical Observatory 11",199,106,74,15);
 t("23rd Warning Group",328,80,86,16);
 t("Optical Observatory 12",331,100,111,19);
 t("Kojiri Pass SS",439,160,69,20);
 a.finish(1336);
}
