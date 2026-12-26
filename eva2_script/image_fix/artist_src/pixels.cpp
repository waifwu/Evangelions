#include "texture.h"
int main(int argc,char**argv){
 for(int i=1;i<argc;i++){
 Im a(argv[i]);for(auto c:a.d){putchar(c.r);putchar(c.g);putchar(c.b);putchar(c.a);}
 }
}
