#!/usr/bin/env python3
"""Put minotaur on its dock: back straight out to about 0.7 m in front of it, face it
(ceiling tags), then the Open Interface's Seek Dock (143), which homes in by infrared.

    python3 tools/dock.py

The robot must be awake and already near the line in front of the dock: this does not
plan a way round the shop (use tools/ceiling_drive.py to get to about (-0.41, 0.08)).
Seek Dock sent from 10 cm away and 17 deg off did nothing (2026-12-16); from 0.7 m it
docked in 18 s. The dock gets moved. When the robot faces the place it knows and hears no dock
signal, it turns once round on the spot, listening, and goes for the direction the signal comes
from. Where it ends up docked, and heading which way, is kept in dock.json ($STATE_DIRECTORY, on the Pi) for next time.
`--search` does the listening turn first, whatever it hears; `--at x,y,heading` is where the robot sits on another dock
(shop m, degrees); a number is the dock's y.
"""
import os,sys,time,math,json,signal,urllib.request; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from roomba_link import Robot
KNOWN=os.path.join(os.environ.get('STATE_DIRECTORY','/nowhere'),'dock.json')
def known():
    """Where the robot sits docked, shop frame: x, y (m), heading (rad). The last place it docked, else 2026-12-16 15:47's.
    A dock.json without a heading is from when every dock was approached heading south."""
    try: d=json.load(open(KNOWN)); return float(d['x']),float(d['y']),float(d.get('th',math.pi))
    except (OSError,ValueError,KeyError,TypeError): return -1.12,.08,math.pi
def ahead(p,dock):
    """(m out in front of the docked place, m to the side of the line it docks along)."""
    dx,dy=dock[0]-p[0],dock[1]-p[1]; c,s=math.cos(dock[2]),math.sin(dock[2]); return dx*c+dy*s,dx*s-dy*c
def bearing(heard):
    """Heading of the dock from {'left': [headings], 'right': [...]}, rad: the two front receivers look a little to
    either side, so it lies midway between where each heard it. None unless both did, and roughly the same way."""
    if not heard['left'] or not heard['right']: return None
    m=[math.atan2(sum(map(math.sin,a)),sum(map(math.cos,a))) for a in (heard['left'],heard['right'])]; d=math.remainder(m[1]-m[0],2*math.pi)
    return math.remainder(m[0]+d/2,2*math.pi) if abs(d)<math.radians(60) else None
def pose():
    for _ in range(12):
        d=json.load(urllib.request.urlopen('http://'+os.environ.get('ROOMBA_HOST','kjarr.home')+':8080/state.json',timeout=5)); p=d['pose']
        if p and d['now']-p['t']<1.5: return p['x'],p['y'],p['th']
        time.sleep(.5)
def main():
    docked=False; args=sys.argv[1:]; search='--search' in args; at=args[args.index('--at')+1] if '--at' in args else None
    ys=[a for a in args if a not in ('--search','--at',at)]; x,y,th=known()
    if at: x,y,th=map(float,at.split(',')); th=math.radians(th)
    DOCK=(x,float(ys[0]) if ys else y,th)
    def told(*_a): raise RuntimeError('told to stop')
    signal.signal(signal.SIGTERM,told)
    w=lambda a: math.remainder(a,2*math.pi)
    deg=lambda p: p and '(%.2f, %.2f) heading %.0f'%(p[0],p[1],math.degrees(p[2]))
    p0=pose(); print('start',deg(p0)); b=Robot(); time.sleep(1.2); print('sensors',b.sensors)
    def ok(back=False):
        f=b.sensors
        if not b.log or time.time()-b.log[-1][0]>.8: raise RuntimeError('sensor stream stopped')
        if f.get(7,0)&12 or f.get(35) not in (2,3): raise RuntimeError('stop: %s'%f)
    def go(r,l,sec):
        t=time.time()
        while time.time()-t<sec: ok(); b.drive(r,l); time.sleep(.05)
        b.drive(0,0)
    def settle(): 
        t=time.time()
        while time.time()-t<1.8: b.drive(0,0); time.sleep(.1)
        return pose()
    try:
        def face(goal):
            p=pose()
            for _ in range(5):
                e=w(goal(p)-p[2])
                if abs(e)<.07: break
                q=60 if e>0 else -60; go(q,-q,abs(e)*.235/2/.06); p=settle(); print('turned to',deg(p))
            return p
        enc=lambda: (b.sensors[43],b.sensors[44])
        p=face(lambda p: DOCK[2])
        for _ in range(4):
            if ahead(p,DOCK)[0]>.7: break
            e0=enc(); go(-80,-80,2.0); q=settle(); e1=enc(); mm=[((y-x+32768)%65536-32768)*.4446 for x,y in zip(e0,e1)]
            print('backed to',deg(q),'wheels mm',[round(m) for m in mm],'moved mm',round(1000*math.hypot(q[0]-p[0],q[1]-p[1])),'IR',b.sensors.get(17),flush=True)
            p=q
        def listen():
            """One slow turn on the spot: the dock's heading, or None."""
            p=settle(); th=p[2]; turned=0; last=b.sensors; n=len(b.log); heard={'left':[],'right':[]}; t=time.time(); wr=lambda d:(d+32768)%65536-32768
            while turned<2*math.pi+.15:
                ok()
                if b.sensors.get(7,0)&3 or time.time()-t>45: raise RuntimeError('could not finish the listening turn')
                b.drive(40,-40); time.sleep(.04)
                while n<len(b.log):
                    f=b.log[n][1]; n+=1; d=(wr(f[44]-last[44])*.4419-wr(f[43]-last[43])*.4395)/234.6; last=f; turned+=d; th+=d
                    for k,side in ((52,'left'),(53,'right')):
                        if 160<f.get(k,0)<=175: heard[side].append(th)          # a dock's codes, less 160: reserved
            b.drive(0,0); g=bearing(heard); print('listened all round: left %d, right %d times; dock at heading %s'%(len(heard['left']),len(heard['right']),'?' if g is None else round(math.degrees(g))),flush=True)
            return g
        p=face(lambda p: math.atan2(DOCK[1]-p[1],DOCK[0]-p[0])); found=False; print('IR omni/left/right',[b.sensors.get(k) for k in(17,52,53)])
        t=time.time(); heard=set()
        while time.time()-t<2: ok(); b.drive(0,0); heard|={b.sensors.get(k,0) for k in (17,52,53)}-{0}; time.sleep(.05)
        if search or not heard:                                        # Seek Dock without a signal would only wander
            print('no signal from the dock at (%.2f, %.2f)'%DOCK[:2] if not heard else 'search asked for',flush=True); g=listen()
            if g is None: raise RuntimeError('no dock signal in any direction: moved far away, or no power?')
            p=face(lambda p: g); found=True
        print('seek dock'); b.cmd('seek'); t=time.time(); last=0; n=len(b.log)
        while time.time()-t<90:
            time.sleep(.25); f=b.sensors; age=time.time()-b.log[-1][0]
            if time.time()-last>3: last=time.time(); print('%4.0f s'%(time.time()-t),deg(pose()),{k:f.get(k) for k in(7,17,34,35,52,53)},'stream age %.1f'%age,flush=True)
            if time.time()-t>12 and (q:=pose()) and (math.dist(q[:2],p[:2])>1.8 if found else ahead(q,DOCK)[0]>1.27 or abs(ahead(q,DOCK)[1])>.6): print('wandering off at',deg(q),': stopped'); b.cmd('safe'); b.drive(0,0); break
            if f.get(34,0)&2 and age<.5:
                time.sleep(4)
                if b.sensors.get(34,0)&2:
                    docked=True; q=pose()
                    if q and os.path.isdir(os.path.dirname(KNOWN)): json.dump({'x':round(q[0],3),'y':round(q[1],3),'th':round(q[2],3),'t':time.time()},open(KNOWN,'w'))
                    print('DOCKED after %.0f s at'%(time.time()-t),deg(q)); break
        else: print('NOT DOCKED in 90 s'); b.cmd('safe'); b.drive(0,0)
    except Exception as e: b.cmd('safe'); b.drive(0,0); print('STOPPED',e)
    finally: b.close()
    sys.exit(not docked)

if __name__=='__main__': main()
