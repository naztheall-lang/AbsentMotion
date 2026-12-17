"""Run the distance and coordinate checks against a patched source tree.

Usage: python3 check_live_filters.py source
Requires a C++20 compiler. These deterministic host checks complement the GPU pixel tests.
"""
import argparse
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
source = (args.source / "shared/cpp/effects.cpp").read_text()


def check(name, code):
    with TemporaryDirectory() as tmp:
        test = Path(tmp) / (name + ".cpp")
        test.write_text(code)
        exe = Path(tmp) / name
        subprocess.run(["g++", "-std=c++20", "-O2", str(test), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


header=r'''
#include <cmath>
#include <algorithm>
#include <array>
#include <random>
#include <cassert>
#include <iostream>
using namespace std;
using half=float;
struct half4 {float r,g,b,a; half4(float x=0,float y=0,float z=0,float w=0):r(x),g(y),b(z),a(w){}};
struct float2 {float x,y;float2(float u=0,float v=0):x(u),y(v){} float2 operator+(float2 other) const{return {x+other.x,y+other.y};} float2 operator-(float2 other)const{return {x-other.x,y-other.y};}};
int calls;
array<half4,49> dataIn;
struct shader{half4 eval(float2 p) const{++calls;return dataIn.at(24+int(p.x+p.y));}}image;
float n;
'''
for name in ['GlowRows','LiveRows','GlowColumns','LiveColumns']:
 body=re.search(r'const char\* const k'+name+r' = R"\((.*?)\)";',source,re.S).group(1)
 header+=re.sub('uniform .*?;','',body).replace('half4 main(', 'half4 '+name+'(')
header+='''
int main(){
    mt19937 rng(7258);
    uniform_real_distribution<float> unit(0,1);
    long old=0,now=0,checks=0;
    for(int i=0;i<200000;i++){
        n=i%3? 1+unit(rng)*23 : 24;
        for(auto& px:dataIn){
            float alpha=i%10==0 ? 1 : i%10==1 ? 0 : i%10==2 ? 0.5f : unit(rng);
            px={unit(rng)*alpha,0,0,alpha};
        }
        calls=0; auto a=GlowRows({}); auto b=GlowColumns({}); old+=calls;
        calls=0; auto c=LiveRows({}); auto d=LiveColumns({}); now+=calls;
        if(a.r!=c.r || b.r!=d.r) return 1;
        checks+=2;
    }
    cout<<checks<<" matched distances, "<<old<<" reference evaluations, "<<now<<" center-first evaluations"<<endl;
}
'''
check("glow", header)

block=source[source.index('            if (boundSamples && sampleWindow.isFinite()'):source.index('            f = inputs.size() == 1 ? SkImageFilters::RuntimeShader(b, radius',source.index('            if (boundSamples && sampleWindow.isFinite()'))]
h=r'''
#include <algorithm>
#include <iostream>
#include <random>
#include <cmath>
#include <string>
struct SkRect{
 float x,y,w,h;
 float left() const {return x;} float right() const {return x+w;}
 float top() const {return y;} float bottom() const {return y+h;}
 float width()const{return w;} float height()const{return h;}
 bool isFinite()const{return true;}bool isEmpty()const{return w<=0||h<=0;}
 SkRect makeOutset(float a,float b)const{return {x-a,y-b,w+2*a,h+2*b};}
};
struct Effect{std::string id; float scale,ox,oy,cx,cy,strength,reach,style;};
float Value(const Effect&e, int,const char* name,int axis,int,float def){
 const std::string k(name);
 if(k=="angle")return 0;
 if(k=="scale")return e.scale;
 if(k=="center")return axis? e.cy:e.cx;
 if(k=="offset")return axis?e.oy:e.ox;
 if(k=="strength")return e.strength;
 if(k=="reach")return e.reach;
 if(k=="style")return e.style;
 return def;
}
struct Frame{int width, height;};
float radiusFor(SkRect area,SkRect sampleWindow, Frame scene, Effect e,float tPixel) {
 int defaults=0, t=0;
 float radius=1e9f;
 bool boundSamples=true;
'''+block+r'''
 return radius;
}
int main(){
 std::mt19937 mer(721);
 std::uniform_real_distribution<float> un(0,1);
 auto roll=[&](float a,float b){return a+un(mer)*(b-a);};
 const char* kinds[]={"absent.rgbsplit","absent.circularripple","absent.rastertransform","absent.rays"};
 size_t checked=0;
 for (int k=0;k<4;k++) for(int trial=0;trial<25000;trial++){
  Frame f{(int)roll(128,4096),(int)roll(128,4096)};
  SkRect a{roll(-2000,2000),roll(-2000,2000),roll(1,4096),roll(1,4096)};
  SkRect w{roll(-2000,2000),roll(-2000,2000),roll(1,4096),roll(1,4096)};
  Effect e{kinds[k],roll(-.1,3.0),roll(-1500,1500),roll(-1500,1500),roll(-10,10),roll(-10,10),roll(-1,1),roll(0,3),float(trial%2)};
  float r=radiusFor(a,w,f,e,roll(.05,32));
  for(int j=0;j<12;j++){
   float x=j<4?(j%2?w.left():w.right()):roll(w.left(),w.right());
   float y=j<4?(j<2?w.top():w.bottom()):roll(w.top(),w.bottom());
   float u=x,v=y,t=roll(-3.15,3.15);
   if(k==0){u+=cos(t)*a.w*e.strength/8;v+=sin(t)*a.h*e.strength/8;}
   if(k==1){float s=(e.reach>.5?float(std::min(f.width,f.height)):std::min(a.w,a.h))*.5f*e.strength;
            u+=cos(t)*s;v+=sin(t)*s;}
   if(k==2){u=a.w/2+(u-a.w/2-e.ox)/std::max(e.scale,.01f);
            v=a.h/2+(v-a.h/2-e.oy)/std::max(e.scale,.01f);}
   if(k==3){float q=(j<4?1.f:un(mer))*e.reach/(e.reach+(e.style<.5?1.f:.1f));
            u+=(a.w*(e.style<.5f?e.cx:std::clamp(e.cx,-8.f,9.f))-x)*q;v+=(a.h*(e.style<.5f?e.cy:std::clamp(e.cy,-8.f,9.f))-y)*q;}
   if(e.style>.5f&&k!=3){u=std::clamp(u,-a.x+.5f,-a.x+f.width-.5f); v=std::clamp(v,-a.y+.5f,-a.y+f.height-.5f);}
   if(k==2){u=floorf(u)+.5f;v=floorf(v)+.5f;}
   if(std::abs(u-x)>r || std::abs(v-y)>r){std::cout<<k<<" FAIL "<<r<<" "<<u-x<<" "<<v-y<<std::endl;return 1;}
   checked++;
  }
 }
 std::cout<<checked<<" shader coordinates checked"<<std::endl;
}
'''
check("radius", h)
