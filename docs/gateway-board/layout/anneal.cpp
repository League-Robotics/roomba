// Moves the loose parts to cut crossings and track length. usage: anneal in.txt out.txt seed seconds
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <random>
#include <chrono>
#include <algorithm>
using namespace std;
struct Pt{double x,y;}; struct Pad{int net;double x,y,w,h;}; struct Part{int side,mov;double x,y;int rot;double b[4];vector<Pad> p;};
vector<Part> P; int NN; vector<double> wl,cw; double X0,Y0,X1,Y1; struct Ob{double a,b,c,d;int side;}; vector<Ob> ob;
void rot(double&x,double&y,int r){for(int i=0;i<r;i++){double t=x;x=y;y=-t;}}
struct Box{double a,b,c,d;}; Box bbox(const Part&p){double x1=p.b[0],y1=p.b[1],x2=p.b[2],y2=p.b[3];rot(x1,y1,p.rot);rot(x2,y2,p.rot);return{p.x+min(x1,x2),p.y+min(y1,y2),p.x+max(x1,x2),p.y+max(y1,y2)};}
double ov(const Box&p,const Box&q,double m){double w=min(p.c,q.c)-max(p.a,q.a)+m,h=min(p.d,q.d)-max(p.b,q.b)+m;return w>0&&h>0?0.5+w*h:0;}
struct AP{int net,part;double x,y,hw,hh;}; struct E{int net;double x1,y1,x2,y2;int a,b;};
double cr(double ax,double ay,double bx,double by){return ax*by-ay*bx;}
struct Te{int a,pa,b,pb;double free;};vector<Te> te;int ncross; double lastov;
double cost(double M){static vector<AP> A;static vector<vector<int>> by;A.clear();by.assign(NN,{});static vector<Box> B;B.clear();double o=0;
 for(size_t i=0;i<P.size();i++){auto&p=P[i];B.push_back(bbox(p));auto&b=B.back();if(p.mov)o+=10*(max(0.,X0+.3-b.a)+max(0.,Y0+.3-b.b)+max(0.,b.c-X1+.3)+max(0.,b.d-Y1+.3));
  for(auto&q:p.p){double x=q.x,y=q.y;rot(x,y,p.rot);double w=q.w,h=q.h;if(p.rot&1)swap(w,h);if(q.net>=0)by[q.net].push_back(A.size());A.push_back({q.net,(int)i,p.x+x,p.y+y,w/2,h/2});}}
 for(size_t i=0;i<P.size();i++)for(size_t j=i+1;j<P.size();j++)if((P[i].mov||P[j].mov)&&P[i].side==P[j].side)o+=ov(B[i],B[j],P[i].side?M:0);
 for(auto&a:A)if(P[a.part].side==0){Box q{a.x-a.hw,a.y-a.hh,a.x+a.hw,a.y+a.hh};for(size_t j=0;j<P.size();j++)if((int)j!=a.part&&(P[j].mov||P[a.part].mov)){if(P[j].side==1)o+=ov(q,B[j],.5);}
   if(P[a.part].mov)for(auto&c:A)if(c.part!=a.part&&P[c.part].side==0)o+=ov(q,Box{c.x-c.hw,c.y-c.hh,c.x+c.hw,c.y+c.hh},.6);}
 for(size_t i=0;i<P.size();i++)if(P[i].mov)for(auto&q:ob)if(q.side<0||q.side==P[i].side)o+=ov(B[i],Box{q.a,q.b,q.c,q.d},.2);
 static vector<E> e;e.clear();double L=0;
 for(int n=0;n<NN;n++){auto&v=by[n];int m=v.size();if(m<2)continue;static vector<double> d;static vector<int> f;d.assign(m,1e9);f.assign(m,0);d[0]=0;vector<char> in(m,0);
  for(int k=0;k<m;k++){int b=-1;for(int i=0;i<m;i++)if(!in[i]&&(b<0||d[i]<d[b]))b=i;in[b]=1;if(k){auto&p=A[v[b]],&q=A[v[f[b]]];if(p.part!=q.part||1){e.push_back({n,p.x,p.y,q.x,q.y,v[b],v[f[b]]});L+=d[b]*wl[n];}}
   for(int i=0;i<m;i++)if(!in[i]){double t=hypot(A[v[i]].x-A[v[b]].x,A[v[i]].y-A[v[b]].y);if(t<d[i]){d[i]=t;f[i]=b;}}}}
 double C=0;ncross=0;
 for(size_t i=0;i<e.size();i++){auto&p=e[i];for(size_t j=i+1;j<e.size();j++){auto&q=e[j];if(p.net==q.net)continue;
   double a=cr(p.x2-p.x1,p.y2-p.y1,q.x1-p.x1,q.y1-p.y1),b=cr(p.x2-p.x1,p.y2-p.y1,q.x2-p.x1,q.y2-p.y1);if((a>0)==(b>0))continue;
   double c=cr(q.x2-q.x1,q.y2-q.y1,p.x1-q.x1,p.y1-q.y1),d=cr(q.x2-q.x1,q.y2-q.y1,p.x2-q.x1,p.y2-q.y1);if((c>0)==(d>0))continue;C+=min(cw[p.net],cw[q.net]);ncross++;}
  double dx=p.x2-p.x1,dy=p.y2-p.y1,LL=dx*dx+dy*dy;if(LL<.01)continue;
  for(auto&a:A)if(a.net!=p.net){double t=((a.x-p.x1)*dx+(a.y-p.y1)*dy)/LL;if(t<=0||t>=1)continue;double D=hypot(p.x1+t*dx-a.x,p.y1+t*dy-a.y);if(D<.9)C+=.35*cw[p.net];}}
 for(auto&t:te){auto&a=P[t.a],&b=P[t.b];double x=a.p[t.pa].x,y=a.p[t.pa].y,u=b.p[t.pb].x,w=b.p[t.pb].y;rot(x,y,a.rot);rot(u,w,b.rot);double q=hypot(a.x+x-b.x-u,a.y+y-b.y-w);L+=6*max(0.,q-t.free);}
 lastov=o;return L+C+25*o;}
int main(int c,char**v){FILE*f=fopen(v[1],"r");double M;int n,m;fscanf(f,"%lf%lf%lf%lf%lf%d",&X0,&Y0,&X1,&Y1,&M,&NN);wl.resize(NN);cw.resize(NN);for(int i=0;i<NN;i++)fscanf(f,"%lf%lf",&wl[i],&cw[i]);
 fscanf(f,"%d",&n);P.resize(n);for(auto&p:P){fscanf(f,"%d%d%lf%lf%d%lf%lf%lf%lf%d",&p.side,&p.mov,&p.x,&p.y,&p.rot,p.b,p.b+1,p.b+2,p.b+3,&m);p.p.resize(m);for(auto&q:p.p)fscanf(f,"%d%lf%lf%lf%lf",&q.net,&q.x,&q.y,&q.w,&q.h);p.rot=0;}
 fscanf(f,"%d",&n);ob.resize(n);for(auto&o:ob)fscanf(f,"%lf%lf%lf%lf%d",&o.a,&o.b,&o.c,&o.d,&o.side);
 fscanf(f,"%d",&n);te.resize(n);for(auto&t:te)fscanf(f,"%d%d%d%d%lf",&t.a,&t.pa,&t.b,&t.pb,&t.free);fclose(f);
 mt19937 r(atoi(v[3]));auto U=[&]{return uniform_real_distribution<>(0,1)(r);};vector<int> mv;for(size_t i=0;i<P.size();i++)if(P[i].mov)mv.push_back(i);
 double S=atof(v[4]),T0=atof(v[5]);auto t0=chrono::steady_clock::now();double cur=cost(M),st=cur,best=1e18;auto B=P;double T=60,fr=0;int s0=ncross;
 for(long k=0;;k++){if(k%64==0){fr=chrono::duration<double>(chrono::steady_clock::now()-t0).count()/S;if(fr>1)break;T=T0*pow(.16/T0,fr);}
  int i=mv[r()%mv.size()],j=-1;Part a=P[i],b;double u=U(),R=12*(1-fr)*min(1.,T0/20)+.3;
  if(u<.6){P[i].x+=(U()-.5)*2*R;P[i].y+=(U()-.5)*2*R;if(U()<.3)P[i].rot=r()%4;}else if(u<.8)P[i].rot=r()%4;else{j=mv[r()%mv.size()];if(P[j].side!=P[i].side||j==i)continue;b=P[j];swap(P[i].x,P[j].x);swap(P[i].y,P[j].y);}
  double q=cost(M);if(q<=cur||U()<exp((cur-q)/T)){cur=q;if(q<best&&lastov<.01){best=q;B=P;}}else{P[i]=a;if(j>=0)P[j]=b;}}
 P=B;double q=cost(M);fprintf(stderr,"seed %s: cost %.0f -> %.0f, crossings %d -> %d, overlap %.2f\n",v[3],st,q,s0,ncross,lastov);
 f=fopen(v[2],"w");fprintf(f,"%.1f\n",q);for(auto&p:P)fprintf(f,"%.3f %.3f %d\n",p.x,p.y,p.rot);}
