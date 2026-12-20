import csv, sys
O=sys.argv[1]
INK,DIM,GRID="#191919","#666666","#e4e4e4"
def load(n):
    return [(float(r[1])/60,float(r[2])) for r in csv.reader(open(f"{O}/data/run{n}.csv")) if len(r)==5 and r[0][:2]=="20" and r[4]!="nan" and float(r[4])>1.9]
# name, run, colour, label dx, dy, anchor
S=[("Makita 18 V lithium",6,"#257de0","61 min, from two-thirds charge",10,-2,"start"),
   ("Cheap 18650 lithium, 4 cells",3,"#f47230","46 min",-227,-172,"start"),
   ("REV Slim 12 V NiMH",8,"#00b894","71 min",10,-4,"start"),
   ("Tetrix 12 V NiMH",7,"#f2a600","62 min",-10,22,"end"),
   ("Cheap 12 V NiMH",5,"#ee7fac","23 min",10,-4,"start")]
W,H,L,R,T,B=900,560,60,190,74,56
xmax,ymin,ymax=80,8,20
pw,ph=W-L-R,H-T-B
X=lambda x:L+x/xmax*pw
Y=lambda y:T+(ymax-y)/(ymax-ymin)*ph
s=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui,-apple-system,Helvetica,Arial,sans-serif">',
   f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
   f'<text x="{L}" y="28" font-size="17" font-weight="600" fill="{INK}">Battery pack discharge curves, 18 December 2026</text>',
   f'<text x="{L}" y="48" font-size="12.5" fill="{DIM}">Each pack powering the USB hub with 3.8 A drawn from its ports (about 20 W from the pack), until the cutoff voltage</text>']
for y in range(ymin,ymax+1,2):
    s.append(f'<line x1="{L}" x2="{L+pw}" y1="{Y(y):.1f}" y2="{Y(y):.1f}" stroke="{GRID}"/>')
    s.append(f'<text x="{L-8}" y="{Y(y)+4:.1f}" font-size="12" fill="{DIM}" text-anchor="end">{y}</text>')
for x in range(0,xmax+1,10):
    s.append(f'<line x1="{X(x):.1f}" x2="{X(x):.1f}" y1="{T+ph}" y2="{T+ph+5}" stroke="{DIM}"/>')
    s.append(f'<text x="{X(x):.1f}" y="{T+ph+20}" font-size="12" fill="{DIM}" text-anchor="middle">{x}</text>')
s.append(f'<line x1="{L}" x2="{L+pw}" y1="{T+ph}" y2="{T+ph}" stroke="{DIM}"/>')
s.append(f'<text x="{L+pw/2}" y="{H-12}" font-size="12.5" fill="{DIM}" text-anchor="middle">Minutes since load on</text>')
s.append(f'<text transform="translate(16,{T+ph/2}) rotate(-90)" font-size="12.5" fill="{DIM}" text-anchor="middle">Pack voltage (V)</text>')
for name,n,c,sub,dx,dy,anc in S:
    p=load(n)
    d=" ".join(f"{'M' if j==0 else 'L'}{X(a):.1f},{Y(b):.1f}" for j,(a,b) in enumerate(p))
    s.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    a,b=p[-1]
    s.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4" fill="{c}" stroke="#fff" stroke-width="2"/>')
    s.append(f'<text x="{X(a)+dx:.1f}" y="{Y(b)+dy:.1f}" font-size="12.5" font-weight="600" fill="{INK}" text-anchor="{anc}">{name}</text>')
    s.append(f'<text x="{X(a)+dx:.1f}" y="{Y(b)+dy+15:.1f}" font-size="12" fill="{DIM}" text-anchor="{anc}">{sub}</text>')
s.append('</svg>')
open(f"{O}/all-packs.svg","w").write("\n".join(s))
