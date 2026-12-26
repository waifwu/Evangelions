#include <png.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <vector>
#include <set>
#include <map>
#include <array>
#include <string>
#include <cmath>
#include <algorithm>
#include <iostream>
#include <filesystem>
#include <fstream>
using namespace std;
struct C {
 double r,g,b,a;
 C(int hex=0,double A=255):r((hex>>16)&255),g((hex>>8)&255),b(hex&255),a(A){}
 C(double R,double G,double B,double A):r(R),g(G),b(B),a(A){}
 C operator+(C x)const{return {r+x.r,g+x.g,b+x.b,a+x.a};}
 C operator*(double t)const{return {r*t,g*t,b*t,a*t};}
 int lum()const{return (r+g+b)/3;}
 double diff(C x)const{return pow(r-x.r,2)+pow(g-x.g,2)+pow(b-x.b,2)+4*pow(a-x.a,2);}
 unsigned pack()const{auto u=[](double x){return (unsigned)clamp(round(x),0.,255.);};return u(a)<<24|u(r)<<16|u(g)<<8|u(b);}
};
C mix(C p,C q,double t){t=clamp(t,0.,1.);return p*(1-t)+q*t;}
string source="../../image_check/for_artist/", out="../artist_en/";
struct Im {
 int w,h;
 vector<C> d;
 Im(int W,int H,C c=0):w(W),h(H),d(w*h,c){}
 Im(string path){
 png_image p{};p.version=PNG_IMAGE_VERSION;
 if(!png_image_begin_read_from_file(&p,path.c_str()))throw runtime_error(path);
 p.format=PNG_FORMAT_RGBA;w=p.width;h=p.height;
 vector<unsigned char> b(w*h*4);
 if(!png_image_finish_read(&p,nullptr,b.data(),0,nullptr))throw runtime_error(path);
 for(int i=0;i<b.size();i+=4)d.emplace_back(b[i],b[i+1],b[i+2],b[i+3]);
 }
 Im(int n):Im(source+to_string(n)+".png"){}
 void save(string path)const{
 png_image p{};p.version=PNG_IMAGE_VERSION;p.width=w;p.height=h;p.format=PNG_FORMAT_RGBA;
 vector<unsigned char> b;
 for(auto c:d){auto v=c.pack();for(int s:{16,8,0,24})b.push_back(v>>s);}
 if(!png_image_write_to_file(&p,path.c_str(),0,b.data(),0,nullptr))throw runtime_error(path);
 }
 C& operator()(int x,int y){return d[clamp(x,0,w-1)+w*clamp(y,0,h-1)];}
 template<class F>void area(int l,int t,int r,int b,F fn){
 for(int y=max(0,t);y<min(b,h);y++)for(int x=max(0,l);x<min(r,w);x++)fn(x,y,(*this)(x,y));}
 void rect(int l,int t,int r,int b,C c){area(l,t,r,b,[&](int,int,C& p){p=c;});}
 // Fill the selected ink by interpolating from the surrounding texture.
 template<class F>void clean(int l,int t,int r,int b,F ink,int grow=0,int iterations=120){
 vector<char> m(w*h);vector<int> v;
 area(l,t,r,b,[&](int x,int y,C& p){if(ink(x,y,p))area(x-grow,y-grow,x+grow+1,y+grow+1,[&](int a,int b,C&){if(!m[a+b*w]){m[a+b*w]=1;v.push_back(a+b*w);}});});
 for(int i:v){int x=i%w,y=i/w;C sum(0,0);int n=0;
 for(int step:{-1,1,-w,w})for(int j=i+step;j>=0&&j<w*h&&(abs(step)>1||j/w==y);j+=step)if(!m[j]){sum=sum+d[j];n++;break;}
 if(n)d[i]=sum*(1./n);}
 for(int a=0;a<iterations;a++)for(int i:v){
 int x=i%w,y=i/w;
 auto q=((*this)(x-1,y)+(*this)(x+1,y)+(*this)(x,y-1)+(*this)(x,y+1))*.25;
 d[i]=mix(d[i],q,1.);}
 }
 void clear(int l,int t,int r,int b){clean(l,t,r,b,[](int,int,C){return true;});}
 void finish(int id){
 Im old(id);set<unsigned> seen;vector<C> colors;
 for(C p:old.d)if(seen.insert(p.pack()).second)colors.push_back(p);
 int n=0;
 for(int i=0;i<d.size();i++){
 C &p=d[i];if(p.pack()==old.d[i].pack())continue;
 double best=1e9;C match;
 for(auto c:colors){if(id==1278 && c.a!=old.d[i].a)continue;double z=p.diff(c);if(z<best)best=z,match=c;}
 if(colors.size()<=256)p=match;
 n+=p.pack()!=old.d[i].pack();
 }
 if(!n||w!=old.w||h!=old.h)throw runtime_error("invalid "+to_string(id));
 save(out+to_string(id)+".png");cout<<id<<" "<<n<<" changed\n";
 }
};
const string serif="Times New Roman Bold", sans="Arial Bold", narrow="Arial Narrow Bold", heavy="Arial Black", pen="Bradley Hand Bold";
struct Mask{
 int w,h;
 vector<float>d;
 Mask(int w,int h):w(w),h(h),d(w*h){}
 float& at(int x,int y){return d[x+y*w];}
 float get(int x,int y)const{return x<0||y<0||x>=w||y>=h?0:d[x+y*w];}
 Mask crop(int l,int t,int r,int b)const{Mask a(r-l,b-t);for(int y=t;y<b;y++)for(int x=l;x<r;x++)a.at(x-l,y-t)=get(x,y);return a;}
 Mask trim(){int l=w,t=h,r=0,b=0;for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(get(x,y)>.08){l=min(l,x);t=min(t,y);r=max(r,x+1);b=max(b,y+1);}return crop(l,t,r,b);}
 Mask blur(double s)const{
 if(s<=.1)return *this;
 int r=ceil(3*s);Mask a(w,h),b(w,h);vector<float> k;double sum=0;
 for(int j=-r;j<=r;j++){k.push_back(exp(-.5*j*j/(s*s)));sum+=k.back();}
 for(auto &v:k)v/=sum;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int j=-r;j<=r;j++)a.at(x,y)+=k[j+r]*get(x+j,y);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int j=-r;j<=r;j++)b.at(x,y)+=k[j+r]*a.get(x,y+j);
 return b;}
 Mask expand(int n)const{Mask a(w,h);for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int j=-n;j<=n;j++)for(int i=-n;i<=n;i++)if(i*i+j*j<=n*n+1)a.at(x,y)=max(a.get(x,y),get(x+i,y+j));return a;}
};
Mask type(string s,string font=serif,int space=0){
 static FT_Library lib;if(!lib)FT_Init_FreeType(&lib);static map<string,FT_Face> fonts;
 auto &f=fonts[font];if(!f&&FT_New_Face(lib,("/System/Library/Fonts/Supplemental/"+font+".ttf").c_str(),0,&f))throw runtime_error(font);
 FT_Set_Pixel_Sizes(f,0,80);Mask a(120*s.size()+50,160);int x=14;
 for(unsigned char c:s){FT_Load_Char(f,c,FT_LOAD_RENDER);auto g=f->glyph;auto &b=g->bitmap;
 for(int j=0;j<b.rows;j++)for(int i=0;i<b.width;i++){
 int X=x+g->bitmap_left+i,Y=110-g->bitmap_top+j;if(X>=0&&X<a.w&&Y>=0&&Y<a.h)a.at(X,Y)=max(a.get(X,Y),b.buffer[j*b.pitch+i]/255.f);}
 x+=(g->advance.x>>6)+space;}
 return a.trim();
}
Mask transfer(string file,int t,int b){
 Im a(file+".png");Mask m(a.w,b-t);
 a.area(0,t,a.w,b,[&](int x,int y,C p){m.at(x,y-t)=clamp((248-p.r)/240.,0.,1.);});return m;
}
// Map a glyph run onto the two axes of its source surface.
struct Run{
 int l,t;Mask m;
 Run(const Mask &src,double x,double y,double w,double h,double slope=0,double shear=0,int margin=10):
 l(floor(x+min({0.,h*shear,w})-margin)),t(floor(y+min({0.,w*slope,h})-margin)),
 m(int(abs(w)+abs(h*shear))+margin*2+3,int(abs(h)+abs(w*slope))+margin*2+3){
 double det=1-shear*slope;
 for(int j=0;j<m.h;j++)for(int i=0;i<m.w;i++){
 double X=i+l-x,Y=j+t-y,u=(X-shear*Y)/det/w,v=(Y-slope*X)/det/h;
 if(u< -3/abs(w)||u>1+3/abs(w)||v< -3/abs(h)||v>1+3/abs(h))continue;
 int k=clamp(int(max(src.w/abs(w),src.h/abs(h))),5,14);double value=0;
 for(int b=0;b<k;b++)for(int a=0;a<k;a++){
 double dx=(a+.5)/k,dy=(b+.5)/k;
 value+=src.get(floor((u+(dx-shear*dy)/det/w)*src.w),floor((v+(dy-slope*dx)/det/h)*src.h));}
 m.at(i,j)=value/(k*k);}
 }
 void put(Im& a,C color,double blur=0,double opacity=1,int dx=0,int dy=0,int grow=0)const{
 Mask q=(grow?m.expand(grow):m).blur(blur);
 int X=l+dx,Y=t+dy;
 a.area(X,Y,X+q.w,Y+q.h,[&](int x,int y,C& p){p=mix(p,color,q.get(x-X,y-Y)*opacity);});
 }
};
void label(Im& a,string s,double x,double y,double w,double h,C c,string font=serif,double slope=0,double shear=0,double blur=0,double opacity=1){
 Run(type(s,font),x,y,w,h,slope,shear).put(a,c,blur,opacity);}
