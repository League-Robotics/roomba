import csv, sys, math
O=sys.argv[1]
INK,DIM,GRID="#191919","#666666","#e4e4e4"
C=["#257de0","#f47230","#00b894"]
def load(f):
    out=[]
    for r in csv.reader(open(f)):
        if len(r)==5 and r[0][:2]=="20":
            out.append((float(r[1])/60,float(r[2]),float(r[3]),float(r[4])))
    return out
def chart(fn,title,sub,xl,yl,series,xmax,ymin,ymax,xstep,ystep,notes=(),W=860,H=460,labels=True):
    L,R,T,B=64,150,70,54
    pw,ph=W-L-R,H-T-B
    X=lambda x:L+x/xmax*pw
    Y=lambda y:T+(ymax-y)/(ymax-ymin)*ph
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui,-apple-system,Helvetica,Arial,sans-serif">',
       f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
       f'<text x="{L}" y="28" font-size="17" font-weight="600" fill="{INK}">{title}</text>',
       f'<text x="{L}" y="48" font-size="12.5" fill="{DIM}">{sub}</text>']
    y=ymin
    while y<=ymax+1e-9:
        s.append(f'<line x1="{L}" x2="{L+pw}" y1="{Y(y):.1f}" y2="{Y(y):.1f}" stroke="{GRID}"/>')
        s.append(f'<text x="{L-8}" y="{Y(y)+4:.1f}" font-size="12" fill="{DIM}" text-anchor="end">{y:g}</text>')
        y+=ystep
    x=0
    while x<=xmax+1e-9:
        s.append(f'<line x1="{X(x):.1f}" x2="{X(x):.1f}" y1="{T+ph}" y2="{T+ph+5}" stroke="{DIM}"/>')
        s.append(f'<text x="{X(x):.1f}" y="{T+ph+20}" font-size="12" fill="{DIM}" text-anchor="middle">{x:g}</text>')
        x+=xstep
    s.append(f'<line x1="{L}" x2="{L+pw}" y1="{T+ph}" y2="{T+ph}" stroke="{DIM}"/>')
    s.append(f'<text x="{L+pw/2}" y="{H-10}" font-size="12.5" fill="{DIM}" text-anchor="middle">{xl}</text>')
    s.append(f'<text transform="translate(16,{T+ph/2}) rotate(-90)" font-size="12.5" fill="{DIM}" text-anchor="middle">{yl}</text>')
    for i,(name,segs,endlabel,dots) in enumerate(series):
        for pts in segs:
            d=" ".join(f"{'M' if j==0 else 'L'}{X(a):.1f},{Y(b):.1f}" for j,(a,b) in enumerate(pts))
            s.append(f'<path d="{d}" fill="none" stroke="{C[i]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
            if dots:
                for a,b in pts: s.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4" fill="{C[i]}" stroke="#fff" stroke-width="2"/>')
        a,b,dy=endlabel
        s.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4" fill="{C[i]}" stroke="#fff" stroke-width="2"/>')
        for k,line in enumerate(name.split("|")):
            s.append(f'<text x="{X(a)+10:.1f}" y="{Y(b)+4+dy+k*15:.1f}" font-size="12.5" fill="{INK}"{" font-weight=\"600\"" if k==0 else ""}>{line}</text>')
    for (a,b,txt,anchor,dx,dy) in notes:
        s.append(f'<text x="{X(a)+dx:.1f}" y="{Y(b)+dy:.1f}" font-size="12" fill="{DIM}" text-anchor="{anchor}">{txt}</text>')
    s.append('</svg>')
    open(f"{O}/{fn}","w").write("\n".join(s))
r1,r2,r3=load(f"{O}/data/run1.csv"),load(f"{O}/data/run2.csv"),load(f"{O}/data/run3.csv")
# chart 1: full discharge runs
p2=[(t,v) for t,v,_,_ in r2]; p3=[(t,v) for t,v,_,_ in r3]
chart("discharge.svg","Pack voltage during discharge through the hub","Load switched off automatically when the pack reached 12.0 V","Minutes since load on","Pack voltage (V)",
      [("Pack B|3.8 A from hub|46 min",[p3],(p3[-1][0],p3[-1][1],-22),False),
       ("Pack A, second run|2.0 A from hub|30 min",[p2],(p2[-1][0],p2[-1][1],-64),False)],
      50,11,17,10,1,notes=[(0,12.0,"12.0 V cutoff","start",6,-6)])
# fix label positions: draw cutoff line by adding as note only
# chart 2: run 1 with gap and direct segment
segs=[[]]
prev=None
for t,v,uv,ua in r1:
    if prev is not None and t-prev>1: segs.append([])
    segs[-1].append((t,v)); prev=t
chart("run1.svg","Pack A, first run: 2 A through the hub, then 2 A direct","Gaps are a 20-minute logging outage and cable changes; the load ran throughout the first gap","Minutes since load on","Pack voltage (V)",
      [("Pack A",[x for x in segs if len(x)>1],(segs[-1][-1][0],segs[-1][-1][1],0),False)],
      55,14,16.5,10,0.5,
      notes=[(22,15.62,"not logged","middle",0,-10),(40.5,14.9,"load moved to the pack directly:","end",-8,22),(40.5,14.9,"2 A from the pack instead of about 0.7 A","end",-8,37)],labels=False)
# chart 3: sweep
def sw(f): return [r for r in csv.DictReader(open(f))]
s1,s3=sw(f"{O}/data/sweep1.csv"),sw(f"{O}/data/sweep3.csv")
port=[4.96,4.97,4.93,4.90,4.86,4.83,4.79,4.76,4.72,4.68,4.64]
amps=[float(r["load_a"]) for r in s1][:11]
pp=list(zip(amps,port))
pc=[(float(r["load_a"]),float(r["pack_v"])) for r in s3]
pl=[(float(r["load_a"]),float(r["load_v"])) for r in s1][:11]
chart("sweep.svg","Hub output voltage against load current","One port, load stepped in 0.25 A steps; the port shut off at 2.75 A","Load current (A)","Voltage (V)",
      [("At the hub port",[pp],(pp[-1][0],pp[-1][1],0),True),
       ("At the end of|the USB cable",[pc],(pc[-1][0],pc[-1][1],-12),True),
       ("At the load tester",[pl],(pl[-1][0],pl[-1][1],16),True)],
      3,3.5,5.25,0.5,0.25,notes=[(2.75,3.5,"port off at 2.75 A","middle",0,-8)])
print(len(r1),len(r2),len(r3),[len(x) for x in segs])
