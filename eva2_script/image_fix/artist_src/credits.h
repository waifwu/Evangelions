struct Credit{int x,r;string name;};
using Row=vector<Credit>;
map<int,vector<Row>> staff={
{2341,{
 {{9,248,"Neon Genesis Evangelion 2"}},
 {{9,139,"GAINAX"}},
 {{9,96,"Hideaki Anno"},{149,236,"Motomu Kiyokawa"}},
 {{9,89,"Shinji Ikari"},{139,227,"Megumi Ogata"}},
 {{9,87,"Rei Ayanami"},{139,248,"Megumi Hayashibara"}},
 {{6,169,"Asuka Langley Soryu"}}}},
{2342,{
 {{36,122,"Yuko Miyamura"},{149,207,"Yui Ikari"}},
 {{9,107,"Misato Katsuragi"},{160,247,"Kotono Mitsuishi"}},
 {{9,109,"Gendo Ikari"},{160,247,"Fumihiko Tachiki"}},
 {{9,128,"Kozo Fuyutsuki"}},
 {{9,128,"Ryoji Kaji"},{180,244,"Tomokazu Seki"}},
 {{9,128,"Kensuke Aida"}}}},
{2343,{
 {{9,128,"Kensuke's Dad"},{180,222,"Mugihito"}},
 {{9,109,"Toji Suzuhara"},{160,247,"Koichi Yamadera"}},
 {{9,109,"Hikari Horaki"},{160,247,"Junko Iwao"}},
 {{9,89,"Maya Ibuki"},{141,227,"Miki Nagasawa"}},
 {{9,109,"Toji's Little Sister"},{160,247,"Tetsuya Iwanaga"}},
 {{9,109,"Ritsuko Akagi"},{160,225,"Akira Ishida"}}}},
{2344,{
 {{9,109,"Shigeru Aoba"},{160,247,"Takehito Koyasu"}},
 {{9,109,"Makoto Hyuga"},{160,246,"Hiro Yuki"}},
 {{9,89,"Kaworu Nagisa"},{141,247,"Yuriko Yamaguchi"}},
 {{8,146,"Keel Lorenz"}},
 {{9,109,"Shiro Tokita"},{160,247,"Hochu Otsuka"}},
 {{9,109,"Naoko Akagi"},{160,247,"Mika Doi"}}}},
{2345,{
 {{9,93,"Intelligence Agent"},{145,230,"Takashi Nagasako"}},
 {{9,51,"Shop Clerk"},{105,192,"Koichi Nagano"}},
 {{9,148,"Male Operator"}},
 {{36,122,"Tokuyoshi Kawashima"}},
 {{9,148,"Female Operator"}},
 {{36,122,"Reiko Takagi"}}}},
{2346,{
 {{9,96,"Shin Unozawa"},{122,186,"Yo Tsukagoshi"}},
 {{9,117,"Tetsuya Sasaki"},{144,231,"Takashi Shoji"}},
 {{9,96,"Tomoaki Imanishi"},{122,209,"Hirotaka Watanabe"}},
 {{9,96,"Hirofumi Inagaki"},{122,186,"Tsuyoshi Sue"}},
 {{9,96,"Yoshihiro Okamoto"},{122,209,"Yuri Shibamura"}},
 {{9,187,"Alfa System"}}}},
{2347,{
 {{9,96,"Makoto Tsukino"},{122,186,"Takeshi Sakurai"}},
 {{9,96,"Katsuya Kira"},{122,209,"Hiroshi Iwata"}},
 {{9,96,"Mami Sakurai"},{122,164,"Susumu Chou"}},
 {{9,96,"Hiroshi Hasegawa"},{122,186,"Osamu Tagawa"}},
 {{9,96,"Hiroyuki Hayashibara"},{122,209,"Masatoshi Fukazawa"}},
 {{9,96,"Kazuhisa Miyazaki"},{122,209,"Akiyoshi Kano"}}}},
{2348,{
 {{9,96,"Tatsuya Nagata"},{122,209,"Kenichi Koga"}},
 {{109,195,"Kazutaka Katoku"}},
 {{9,96,"Tomoyoshi Takasaki"},{122,209,"Tomoya Ohara"}},
 {{9,96,"Fumiko Saruwatari"},{122,186,"Megumi Ueno"}},
 {{9,96,"Rika Kawamoto"},{122,209,"Yuki Azuma"}},
 {{9,96,"Emi Akaboshi"},{122,209,"Yukinori Yamauchi"}}}},
{2349,{
 {{9,117,"Akiko Koyama"},{144,209,"Takeharu Shima"}},
 {{9,162,"Ryuichi Saito"}},
 {{9,96,"Shigeaki Suetsugu"},{122,186,"Takeshi Yoshida"}},
 {{9,96,"Youichi Shimamura"},{122,209,"Takuya Yasuda"}},
 {{9,161,"Charatex"}},
 {{9,141,"These Days"}}}},
{2350,{
 {{9,96,"Hideyuki Tanaka"},{122,209,"Tadashi Jinbo"}},
 {{9,96,"Katsuaki Sagawa"},{122,186,"Megumi Toyama"}},
 {{9,187,"Studio D.O.A."}},
 {{9,187,"Audio Tanaka"}},
 {{9,96,"Katsunori Kubo"},{122,186,"Go Kurosawa"}},
 {{9,96,"Yoko Yatsuzuka"},{122,209,"Yoshimi Sawada"}}}},
{2351,{
 {{9,96,"Fuyuki Nishizawa"},{122,209,"Rio Nakata"}},
 {{9,74,"Minoru Tanaka"},{100,187,"Masaki Hoshiai"}},
 {{9,173,"Bandai Co., Ltd."}},
 {{9,51,"Original Work"},{78,162,"Cast"}},
 {{9,96,"Staff"},{121,208,"Production Coordination"}},
 {{9,227,"Chief Producer"}}}},
{2352,{
 {{9,51,"Planning"}},
 {{9,139,"Programmer"},{165,208,"Development"}},
 {{9,139,"Graphics"},{165,208,"Specs"}},
 {{9,95,"Sound"},{121,208,"Debugging"}},
 {{9,139,"Scenario Supervision"},{165,208,"Production"}},
 {{9,183,"Title Design"}}}},
{2353,{
 {{9,139,"Recording Staff"},{165,208,"Recording"}},
 {{9,96,"Sound Director"},{121,186,"General Supervision"}},
 {{9,205,"Casting Assistance"}},
 {{9,139,"Recording Studio"},{165,208,"Sales"}},
 {{9,96,"Sound Production"},{121,164,"Public Relations"}},
 {{9,74,"Ken Matsumoto"}}}},
{2354,{
 {{8,448,"Entertainment Software Publishing"}},
 {{324,416,"TV Tokyo"}},
 {},{{9,286,"Executive Producer"}},
 {{9,293,"Producer & General Director"}}, {}}},
{2356,{
 {{9,205,"Special Thanks"}},
 {{9,96,"Yoshitaka Goto"},{122,186,"Satoshi Ohno"}}}}
};
void credits(){
 ofstream log("credits.tsv");log<<"PNG\tRow\tLeft\tRight (exclusive)\tEnglish\n";
 for(auto& [id,rows]:staff){
 Im a(id);
 for(int i=0;i<rows.size();i++)for(auto [x,r,s]:rows[i]){
 log<<id<<"\t"<<i+1<<"\t"<<x<<"\t"<<r<<"\t"<<s<<"\n";
 int mid=20+i*40,w=r-x;
 bool heading=(id==2351&&i>=3)||id==2352||(id==2353&&i<5)||(id==2354&&i>=3)||(id==2356&&!i);
 string font=(id==2341&&i<2)||(id==2354&&i<2)?serif:narrow;
 
 vector<string> lines{s};
 if(w<s.size()*5.1&&s.find(" ")!=string::npos){
 int at=s.find(' ');lines={s.substr(0,at),s.substr(at+1)};}
 if(lines.size()==2)font=narrow;
 int pad=(id<=2345&&x>125)?5:7;
 int start=x-pad,stop=r+pad;
 if(id==2341&&x==149)start=146;
 if(id==2341&&x==139)start=137;
 if(id==2342&&x==36||id==2345&&x==36)start=33;
 a.rect(start,mid-20,stop,mid+20,a(0,a.h-1));
 for(int k=0;k<lines.size();k++){
 auto m=type(lines[k],font);
 double h=lines.size()==2?10:clamp(2.0*w*m.h/m.w,14.,20.);
 double W=min(double(w),h*m.w/m.h*1.19);
 Run q(m,x+(w-W)*.5,mid-h*.5+(lines.size()==2?k*12-6:0),W,h);
 auto glow=q.m.blur(3.4);
 a.area(start,mid-19,stop,mid+19,[&](int X,int Y,C& p){
 double v=q.m.get(X-q.l,Y-q.t),g=min(1.,glow.get(X-q.l,Y-q.t)*2.3);
 if(v==0&&g<.001)return;
 if(v<.001&&p.a>238)return;
 C halo(21-21*g,65-20*g,253,227*g);
 if(halo.a>p.a)p=halo;
 if(v>0)p=mix(C(0x032dfb,227),C(0xffffff),min(1.,v*1.17));});
 }
 }
 a.finish(id);}
}
