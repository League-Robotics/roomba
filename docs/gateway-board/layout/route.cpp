// Router for two single-sided boards joined by pin headers. Negotiated rip-up and reroute on a 0.1 mm grid.
// usage: route in.txt out.txt seed maxiter.   Written by route.py.
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <array>
#include <vector>
#include <queue>
#include <random>
#include <algorithm>
#include <chrono>
using namespace std;
typedef unsigned short u16;
int W,H,N; double G,ox,oy,CLR; int NC; double wid[4];        // class NC-1 is the pin pad
vector<u16> padc[4],occ[4]; vector<float> hist; vector<int> site;   // site: pin cost, -1 = no
struct Pad{int net,l; vector<double> x,y; double bx0,by0,bx1,by1; vector<int> inner;};
struct Net{int cls; vector<vector<int>> groups; vector<int> fixedv;};   // group: pad ids to join
vector<Pad> pads; vector<Net> nets;
inline int id(int l,int i,int j){return (l*H+j)*W+i;}
double pdist(const Pad&p,double x,double y){bool in=false;double d=1e9;int n=p.x.size();
 for(int a=0,b=n-1;a<n;b=a++){double x1=p.x[a],y1=p.y[a],x2=p.x[b],y2=p.y[b];
  if((y1>y)!=(y2>y)&&x<(x2-x1)*(y-y1)/(y2-y1)+x1)in=!in;
  double dx=x2-x1,dy=y2-y1,L=dx*dx+dy*dy,t=L>0?((x-x1)*dx+(y-y1)*dy)/L:0;t=max(0.,min(1.,t));d=min(d,hypot(x-x1-t*dx,y-y1-t*dy));}
 return in?-d:d;}
template<class F>void nearpad(const Pad&p,double r,F f){
 int i0=max(0,(int)floor((p.bx0-r-ox)/G)),i1=min(W-1,(int)ceil((p.bx1+r-ox)/G)),j0=max(0,(int)floor((p.by0-r-oy)/G)),j1=min(H-1,(int)ceil((p.by1+r-oy)/G));
 for(int j=j0;j<=j1;j++)for(int i=i0;i<=i1;i++)f(i,j,pdist(p,ox+i*G,oy+j*G));}
struct Seg{int cell,c;}; struct Route{vector<vector<int>> paths; vector<vector<char>> cls; vector<int> vias; vector<int> st[4]; bool ok=false;};
vector<Route> R; vector<int> mark; int stampn=0;
void disk(int cell,double r,vector<int>&out){int l=cell/(W*H),k=cell%(W*H),ci=k%W,cj=k/W,q=(int)ceil(r/G);
 for(int dj=-q;dj<=q;dj++){int j=cj+dj;if(j<0||j>=H)continue;for(int di=-q;di<=q;di++){int i=ci+di;if(i<0||i>=W)continue;
  if((di*di+dj*dj)*G*G<r*r-1e-9){int n=id(l,i,j);if(mark[n]!=stampn){mark[n]=stampn;out.push_back(n);}}}}}
void stamp(Route&r){for(int d=0;d<NC;d++){stampn++;r.st[d].clear();
  for(size_t p=0;p<r.paths.size();p++)for(size_t k=0;k<r.paths[p].size();k++)disk(r.paths[p][k],(wid[(int)r.cls[p][k]]+wid[d])/2+CLR,r.st[d]);
  for(int v:r.vias)for(int l=0;l<2;l++)disk(v%(W*H)+l*W*H,(wid[NC-1]+wid[d])/2+CLR,r.st[d]);}}
void apply(Route&r,int s){for(int d=0;d<NC;d++)for(int c:r.st[d])occ[d][c]+=s;}
double pres=1; double pen[4][4];
struct BQ{vector<vector<int>> b;size_t at=0,n=0;BQ():b(400000){}
 void clear(){if(n)for(size_t i=at;i<b.size()&&n;i++){n-=b[i].size();b[i].clear();}at=0;n=0;}
 void push(float f,int c){size_t k=min(b.size()-1,(size_t)(f*2));if(k<at)k=at;b[k].push_back(c);n++;}
 int pop(){while(b[at].empty())at++;int c=b[at].back();b[at].pop_back();n--;return c;}};
vector<float> dist; vector<int> prv; vector<char> pc; vector<int> seen; int runid=0; vector<int> tgt; 
bool cellcost(int n,int k,double&best,int&bc){best=1e18;for(int c=k;c>=0;c--){if(padc[c][n])continue;double v=pen[k][c]+pres*occ[c][n]+(occ[c][n]?hist[n]:hist[n]*0.3);if(v<best){best=v;bc=c;}}return best<1e17;}
void route(int ni){Net&n=nets[ni];Route r;r.ok=true;
 // own pads don't block
 vector<pair<int,int>> undo; 
 for(auto&p:pads)if(p.net==ni)for(int c=0;c<NC;c++){double rr=wid[c]/2+CLR;nearpad(p,rr,[&](int i,int j,double d){if(d<rr-1e-6){padc[c][id(p.l,i,j)]--;}});}
 for(auto&g:n.groups){ vector<int> tree; vector<char> done(g.size(),0); done[0]=1; for(int c:pads[g[0]].inner)tree.push_back(c);
  int left=g.size()-1; for(size_t a=0;a<g.size();a++)for(int c:pads[g[a]].inner)tgt[c]=a+1;
  // pads that already share a pin: fixed pins on both boards are one node
  auto absorb=[&](int a){done[a]=1;left--;for(int c:pads[g[a]].inner)tree.push_back(c);};
  auto twin=[&](){bool ch=true;while(ch){ch=false;for(size_t a=0;a<g.size();a++)if(done[a])for(size_t b=0;b<g.size();b++)if(!done[b]&&pads[g[a]].l!=pads[g[b]].l&&fabs(pads[g[a]].bx0-pads[g[b]].bx0)<1e-3&&fabs(pads[g[a]].by0-pads[g[b]].by0)<1e-3){absorb(b);ch=true;}}};
  twin();
  while(left>0){ runid++; static BQ q;static vector<int> shut;if(shut.empty())shut.assign(N,0);q.clear();
   for(int c:tree){dist[c]=0;prv[c]=-1;seen[c]=runid;}
   int hit=-1; vector<array<int,4>> bx; for(size_t a=0;a<g.size();a++)if(!done[a]){array<int,4> b={99999,-1,99999,-1};for(int c:pads[g[a]].inner){int k=c%(W*H);b[0]=min(b[0],k%W);b[1]=max(b[1],k%W);b[2]=min(b[2],k/W);b[3]=max(b[3],k/W);}bx.push_back(b);}
   if(bx.size()>8)bx.clear();
   auto h=[&](int u)->float{if(bx.empty())return 0;int k=u%(W*H),i=k%W,j=k/W;float m=1e9;for(auto&b:bx){int dx=max(0,max(b[0]-i,i-b[1])),dy=max(0,max(b[2]-j,j-b[3]));m=min(m,max(dx,dy)+0.41421356f*min(dx,dy));}return m;};
   for(int c:tree)q.push(h(c),c);
   while(q.n){int u=q.pop();if(shut[u]==runid)continue;shut[u]=runid;float d=dist[u]; if(tgt[u]&&!done[tgt[u]-1]){hit=u;break;}
    int l=u/(W*H),k=u%(W*H),i=k%W,j=k/W;
    int pd=prv[u]>=0&&abs(u-prv[u])<=W+1?u-prv[u]:0;
    for(int dj=-1;dj<=1;dj++)for(int di=-1;di<=1;di++){if(!di&&!dj)continue;int a=i+di,b=j+dj;if(a<0||b<0||a>=W||b>=H)continue;int v=id(l,a,b);double cc;int c;if(!cellcost(v,n.cls,cc,c))continue;
     float nd=d+(di&&dj?1.41421356f:1.f)*cc+(pd&&pd!=dj*W+di?10.f:0.f); if(seen[v]!=runid||nd<dist[v]-1e-6){seen[v]=runid;dist[v]=nd;prv[v]=u;shut[v]=0;q.push(nd+h(v),v);}}
    if(site[k]>=0){int v=(1-l)*W*H+k;int c=NC-1;if(!padc[c][u]&&!padc[c][v]){float nd=d+site[k]/G+pres*3*(occ[c][u]+occ[c][v])+hist[u]+hist[v];
      if(seen[v]!=runid||nd<dist[v]-1e-6){seen[v]=runid;dist[v]=nd;prv[v]=u;shut[v]=0;q.push(nd+h(v),v);}}}
   }
   if(hit<0){r.ok=false; // give up on one pad, keep going
     for(size_t a=0;a<g.size();a++)if(!done[a]){done[a]=1;left--;break;} continue;}
   vector<int> path;vector<char> cl; 
   auto flush=[&](){if(path.size()>1){r.paths.push_back(path);r.cls.push_back(cl);}path.clear();cl.clear();};
   for(int u=hit;u>=0;u=prv[u]){double cc;int c=0;if(!cellcost(u,n.cls,cc,c))c=0; if(path.size()&&path.back()/(W*H)!=u/(W*H)){r.vias.push_back(u%(W*H));flush();} path.push_back(u);cl.push_back(c);tree.push_back(u);}
   flush();
   absorb(tgt[hit]-1);twin();
  }
  for(int p:g)for(int c:pads[p].inner)tgt[c]=0;
 }
 for(auto&p:pads)if(p.net==ni)for(int c=0;c<NC;c++){double rr=wid[c]/2+CLR;nearpad(p,rr,[&](int i,int j,double d){if(d<rr-1e-6){padc[c][id(p.l,i,j)]++;}});}
 stamp(r);R[ni]=r;}
int conflicts(int ni,bool addh){Route&r=R[ni];int n=0;for(size_t p=0;p<r.paths.size();p++)for(size_t k=0;k<r.paths[p].size();k++){int c=r.paths[p][k];if(occ[(int)r.cls[p][k]][c]>1){n++;if(addh)hist[c]+=2.0;}}
 for(int v:r.vias)for(int l=0;l<2;l++)if(occ[NC-1][v+l*W*H]>1){n++;if(addh)hist[v+l*W*H]+=20;}return n;}
int main(int ac,char**av){FILE*f=fopen(av[1],"r");int seed=atoi(av[3]),maxit=atoi(av[4]);mt19937 rng(seed);
 double x1,y1,edge;int np,nn,nh,ns;if(fscanf(f,"%lf%lf%lf%lf%lf%lf%lf",&G,&ox,&oy,&x1,&y1,&CLR,&edge)!=7)return 1;W=lround((x1-ox)/G)+1;H=lround((y1-oy)/G)+1;N=W*H*2;
 fscanf(f,"%d",&NC);for(int i=0;i<NC;i++)fscanf(f,"%lf",&wid[i]);
 for(int c=0;c<NC;c++){padc[c].assign(N,0);occ[c].assign(N,0);}hist.assign(N,0);site.assign(W*H,-1);mark.assign(N,0);dist.assign(N,0);prv.assign(N,-1);seen.assign(N,0);tgt.assign(N,0);
 for(int c=0;c<NC;c++)for(int j=0;j<H;j++)for(int i=0;i<W;i++){double d=min(min(i,W-1-i),min(j,H-1-j))*G;if(d<edge+wid[c]/2-1e-6){padc[c][id(0,i,j)]+=50;padc[c][id(1,i,j)]+=50;}}
 fscanf(f,"%d",&nn);nets.resize(nn);for(auto&n:nets)fscanf(f,"%d",&n.cls);
 fscanf(f,"%d",&np);pads.resize(np);for(auto&p:pads){int g,m;fscanf(f,"%d%d%d%d",&p.net,&g,&p.l,&m);p.x.resize(m);p.y.resize(m);p.bx0=p.by0=1e9;p.bx1=p.by1=-1e9;for(int i=0;i<m;i++){fscanf(f,"%lf%lf",&p.x[i],&p.y[i]);p.bx0=min(p.bx0,p.x[i]);p.bx1=max(p.bx1,p.x[i]);p.by0=min(p.by0,p.y[i]);p.by1=max(p.by1,p.y[i]);}
  if(p.net>=0){auto&gs=nets[p.net].groups;if((int)gs.size()<=g)gs.resize(g+1);gs[g].push_back(&p-&pads[0]);}
  double deep=0;nearpad(p,0,[&](int i,int j,double d){deep=min(deep,d);});nearpad(p,0,[&](int i,int j,double d){if(d<=max(deep+0.06,-0.45)||d<=deep+0.06)p.inner.push_back(id(p.l,i,j));});
  for(int c=0;c<NC;c++){double rr=wid[c]/2+CLR;nearpad(p,rr,[&](int i,int j,double d){if(d<rr-1e-6)padc[c][id(p.l,i,j)]++;});}}
 fscanf(f,"%d",&nh);while(nh--){int l;double x,y,r;fscanf(f,"%d%lf%lf%lf",&l,&x,&y,&r);for(int c=0;c<NC;c++){double rr=r+0.35+wid[c]/2;for(int j=max(0,(int)((y-rr-oy)/G));j<H&&oy+j*G<=y+rr;j++)for(int i=max(0,(int)((x-rr-ox)/G));i<W&&ox+i*G<=x+rr;i++)if(hypot(ox+i*G-x,oy+j*G-y)<rr)padc[c][id(l,i,j)]+=50;}}
 fscanf(f,"%d",&ns);while(ns--){double x,y;int c;fscanf(f,"%lf%lf%d",&x,&y,&c);int i=lround((x-ox)/G),j=lround((y-oy)/G);if(i>=0&&j>=0&&i<W&&j<H)site[j*W+i]=c;}
 fclose(f);
 double P[3][3]={{1,0,0},{1.7,1,0},{4,1.6,1}};for(int a=0;a<3;a++)for(int b=0;b<3;b++)pen[a][b]=P[a][b];
 R.resize(nn);vector<int> ord(nn);for(int i=0;i<nn;i++)ord[i]=i;shuffle(ord.begin(),ord.end(),rng);
 stable_sort(ord.begin(),ord.end(),[&](int a,int b){return nets[a].cls>nets[b].cls;});
 auto t0=chrono::steady_clock::now();double maxs=ac>5?atof(av[5]):60;int best=1e9;vector<Route> B;
 for(int it=0;it<maxit;it++){pres=it==0?0.5:min(400.0,1.0*pow(1.3,it));int nr=0;
  if(it)shuffle(ord.begin(),ord.end(),rng);
  for(int n:ord){if(nets[n].groups.empty())continue;if(it&&conflicts(n,false)==0&&R[n].ok)continue;if(it)apply(R[n],-1);route(n);apply(R[n],1);nr++;}
  int bad=0,un=0;for(int n=0;n<nn;n++){bad+=conflicts(n,true)>0;un+=!R[n].ok;}
  int score=bad+un*100;if(score<best){best=score;B=R;}
  if(it%5==0||!bad)fprintf(stderr,"seed %d it %d: rerouted %d, nets in conflict %d, not finished %d\n",seed,it,nr,bad,un);
  if(!bad)break;
  if(chrono::duration<double>(chrono::steady_clock::now()-t0).count()>maxs)break;}
 R=B;f=fopen(av[2],"w");fprintf(f,"%d\n",best);for(int n=0;n<nn;n++){Route&r=R[n];if(!r.ok)fprintf(f,"U %d\n",n);if(conflicts(n,false))fprintf(f,"C %d\n",n);
  for(int v:r.vias)fprintf(f,"V %d %.4f %.4f\n",n,ox+(v%W)*G,oy+(v/W)*G);
  for(size_t p=0;p<r.paths.size();p++){auto&q=r.paths[p];auto&c=r.cls[p];size_t a=0;while(a+1<q.size()){int st=q[a+1]-q[a];int k=min(c[a],c[a+1]);size_t b=a+1;while(b+1<q.size()&&q[b+1]-q[b]==st&&min(c[b],c[b+1])==k)b++;
   int u=q[a]%(W*H),v=q[b]%(W*H);fprintf(f,"T %d %d %.4f %.4f %.4f %.4f %.2f\n",n,q[a]/(W*H),ox+(u%W)*G,oy+(u/W)*G,ox+(v%W)*G,oy+(v/W)*G,wid[k]);a=b;}}}
 fclose(f);return best?2:0;}
