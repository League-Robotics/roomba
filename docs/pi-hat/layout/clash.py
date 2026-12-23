"""List where the kept routing breaks its own spacing rule."""
import json, math, sys, collections, os; O = os.environ.get('PIHAT_OUT', 'out')
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
d=json.load(open(O+'/pads.json')); r=json.load(open(os.environ.get('R') or O+'/routes.json'))
S=[]
for p in d['pads']: S.append((p['layer'],p['net'],p['id'],Polygon(p['poly'])))
for n,x,y in r['pins']:
    for l in (0,1): S.append((l,n,f'pin@{x},{y}',Point(x,y).buffer(.95)))
for n,l,a,b,c,e,w in r['tracks']: S.append((l,n,'track',LineString([(a,b),(c,e)]).buffer(w/2)))
t=STRtree([s[3] for s in S]); out=collections.defaultdict(list)
for i,s in enumerate(S):
    for j in t.query(s[3].buffer(.31)):
        q=S[j]
        if j>i and q[0]==s[0] and (q[1]!=s[1]) and s[3].distance(q[3])<.29:
            c=s[3].buffer(.16).intersection(q[3].buffer(.16)).centroid; out[(s[0],*sorted((s[1],q[1])))].append((round(c.x,1),round(c.y,1),round(s[3].distance(q[3]),2),s[2],q[2]))
for k,v in out.items(): print(k,len(v),min(v,key=lambda z:z[2]))
print(len(out),'pairs too close')
