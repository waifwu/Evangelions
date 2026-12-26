// Compact 3-by-5 lettering for labels smaller than a normal font's cap height.
Mask microFont(string s){
 static map<char,string> glyph={
 {'A',"25755"},{'B',"65656"},{'C',"34443"},{'D',"65556"},{'E',"74647"},{'F',"74644"},{'G',"34553"},{'H',"55755"},{'I',"72227"},{'J',"11152"},{'K',"55655"},{'L',"44447"},{'M',"57755"},{'N',"57775"},{'O',"25552"},{'P',"65644"},{'Q',"25573"},{'R',"65655"},{'S',"34216"},{'T',"72222"},{'U',"55557"},{'V',"55552"},{'W',"55775"},{'X',"55255"},{'Y',"55222"},{'Z',"71247"},{'1',"26227"},{' ',"00000"},{'+',"02720"},{'-',"00700"}};
 Mask m(4*s.size()-1,5);
 for(int i=0;i<s.size();i++)for(int y=0;y<5;y++)for(int x=0;x<3;x++)m.at(i*4+x,y)=((glyph.at(s[i])[y]-48)>>(2-x))&1;
 return m;}
Mask turn(Mask m,int turns){
 for(int k=0;k<turns;k++){Mask b(m.h,m.w);
 for(int j=0;j<m.h;j++)for(int i=0;i<m.w;i++)b.at(m.h-1-j,i)=m.get(i,j);
 m=b;}return m;}
void tiny(Im& a,string s,int x,int y,C c,int rot=0){
 auto m=turn(microFont(s),rot);Run(m,x,y,m.w,m.h).put(a,c);}
void rooms(){
 for(int n:{2632,2695,2710}){
 Im a(n);a.clear(236,167,255,176);a.clear(236,179,255,189);
 tiny(a,"CHIBA",236,169,0x795424);tiny(a,"PEARS",236,181,0x405412);a.finish(n);}
 Im a(2633);a.clear(115,178,151,190);
 label(a,"CHIBA PEARS",115,180,35,8,0x191406,narrow);
 a.clear(79,151,95,166);a.clear(79,185,95,199);a.rect(98,155,107,163,a(103,165));
 tiny(a,"TOP",83,186,0x291000,3);label(a,"A+",98,156,9,6,0x1b0700,sans);
 Run(turn(type("GRADE",narrow),3),83,151,7,14).put(a,0x2b1000);a.finish(2633);
 a=Im(2635);
 auto box=[&](string s,int x,int y,int w,int h,int c,int rot=0){
 a.clear(x,y,x+w,y+h);
 Run(turn(type(s,narrow),rot),x+1,y+1,w-2,h-2).put(a,c,0,1.18);};
 box("A+",184,4,11,10,0x702707);
 box("CHIBA SHIPPERS",183,21,59,10,0x493816);
 box("CO-OP FRUIT CENTER",192,32,45,8,0x25370a);
 box("ODAWARA FISH CAKE",180,50,65,16,0x201200);
 a.rect(192,74,243,90,a(209,73));tiny(a,"YAMANASHI",199,75,0x392845);
 tiny(a,"GRAPES",205,83,0x392845);
 a.rect(194,94,223,107,a(194,105));tiny(a,"MISHIMA",195,95,0x160804);tiny(a,"FOODS",199,101,0x160804);
 a.rect(192,118,243,133,a(205,116));tiny(a,"YAMANASHI",199,119,0x140900);
 tiny(a,"GRAPES",205,127,0x140900);
 a.rect(139,174,156,188,0x652c19);label(a,"MIKAN",140,175,15,5,0xb58d50,narrow);
 tiny(a,"WINE",140,183,0xb58d50);
 box("CHIBA",192,202,10,19,0x260e02,3);
 box("PEARS",181,202,10,19,0x1b1602,3);
 box("COFFEE",243,231,7,19,0xffecd1,3);
 box("GRADE",217,231,8,16,0x3e1707,3);
 a.finish(2635);
 a=Im(2641);
 box("TOP",213,2,14,13,0x321200);
 box("GRADE",240,2,14,13,0x351500);
 a.rect(242,21,251,30,0x92620b);label(a,"A+",243,22,8,7,0x270800,sans);
 box("EHIME",149,24,23,11,0x54200b);
 box("UNSHU CITRUS",173,37,35,12,0x471603);
 box("FRUIT CENTER",172,50,37,9,0x122000);
 box("SHIRASAGI",232,87,23,11,0x0c0c01);
 box("TSUGARU",193,127,23,11,0x090702);
 box("APPLE PARK",193,138,23,7,0x090702);
 box("WAKAYAMA",193,174,29,9,0x0a0702);box("IYOKAN",193,183,29,9,0x0a0702);
 for(int n:{2641,2647}){
 if(n==2647)a=Im(n);
 int x=n==2641?150:169,y=n==2641?83:15;
 if(n==2647){a.clear(168,14,181,27);a.clear(213,14,224,27);}
 else{a.clear(x,y,x+12,y+14);a.clear(x+44,y,x+59,y+14);}
 a.rect(x+16,y+3-((n==2647)?6:0),x+43,y+11-((n==2647)?6:0),a(x+14,y+6));
 if(n==2647)tiny(a,"NAGANO",160,6,0x1d0700);else tiny(a,"NAGANO",151,67,0x1d0700);
 tiny(a,"APPLES",x+18,y+(n==2647?-3:4),0x590400);
 if(n==2647){a.clear(172,46,226,56);tiny(a,"YAMANEKO TRANS",172,48,0x150703);}
 a.finish(n);}
 for(int n:{2646,2711,2638}){
 a=Im(n);
 if(n==2638){
 a.clear(111,80,124,103);Run(turn(type("MATH",sans),1),112,81,10,21).put(a,0x373425);
 a.rect(112,104,117,114,0x33375a);tiny(a,"Y1",112,105,0xd6d3bc,1);}
 else{
 a.clear(76,134,106,150);label(a,"MATH",77,136,28,12,0x45442c,narrow);
 a.rect(106,144,116,150,0x355588);tiny(a,"Y1",107,144,0xd4d1bc);
 a.clear(132,177,146,192);tiny(a,"MAP",134,182,0x716b4d);
 if(n==2646){box("SOCIAL STUDIES",221,43,33,7,0x605e5c);
 box("JR HIGH",221,91,33,7,0x605e5c);}}
 a.finish(n);}
 a=Im(2851);box("SALE",15,9,41,11,0x624516);box("SALE",18,81,21,24,0xbe2415,1);
 box("SALE",52,9,8,29,0x1a3e56,3);a.finish(2851);
 for(int n:{2820,2830}){
 a=Im(n);
 box("MAIN PANEL",6,25,35,9,0xa1b1a6);
 box("MAIN A",14,74,22,8,0x9cafaa);
 box("SUB PANEL",6,108,35,9,0x97a89f);
 box("SUB A",14,155,22,8,0x9cafaa);a.finish(n);}
 a=Im(2856);
 C bg=a(3,201),fg(0x5f655f);
 a.rect(0,151,9,198,bg);a.rect(9,151,18,198,bg);
 Run(turn(type("TIMETABLE",narrow),3),1,155,7,40).put(a,fg);
 string day="MTWTF";int at[]={193,184,175,166,156};a.rect(19,153,78,197,bg);for(int y:{161,170,179,188})a.rect(19,y,78,y+1,fg);for(int x:{28,38,48,58,68})a.rect(x,153,x+1,197,fg);
 string subject[][5]={{"M","J","M","SC","J"},{"J","PE","SS","M","AR"},{"SC","M","SS","M","SS"},{"AR","SS","J","PE","MU"},{"EN","EN","EN","J","PE"},{"SS","HE","CL"," ","EN"}};
 for(int j=0;j<5;j++){
 tiny(a,day.substr(j,1),11,at[j]-1,fg,3);
 for(int i=0;i<6;i++){
 int x=23+10*i,y=at[j];
 string s=subject[i][j];if(s==" ")continue;auto m=turn(microFont(s),3);Run(m,x-2,y-(s.size()==1?1:3),5,m.h).put(a,fg);
 }}
 a.finish(2856);
}
