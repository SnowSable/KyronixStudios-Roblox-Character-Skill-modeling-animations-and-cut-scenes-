"""A low, fast running cycle. The back heel peaks high while the opposite boot catches.

Use the exported motion as editable keys. The only accent in the clean animation is
spacing. Optional wind marks consume the same Exchange markers independently.
"""
import math

# Time in frames at 30 Hz. Offset 0 is the lead heel touching the ground.
# Pitch, twist, shoulder drop, gaze counter-pitch. Alternate the signed columns.
BACK=[
 (0, -42,-16, -4,22), (1.45,-46,-14,-6,23), (2.3,-48,-10,-5,25),
 (3.3,-46,-3,-1,26), (4.4,-43,8,3,24), (5.6,-41,16,5,21),
 (6.8,-40,18,5,21)]
# One leg from the front catch through support, push, heel lift and return.
# R15 only. Time, splay, reach angle, knee bend and sole pitch.
LEGS=[
    (0, 3, 28, 26, 6), (1.35, 3, 18, 37, 14), (2.45, 3, 6, 36, 16),
    (3.0, 3, -5, 29, 18), (3.48, 3, -16, 21, 22), (3.75, 3, -21, 15, 26),
    (4.05, 4, -28, 14, 24), (4.4, 5, -38, 20, 26), (4.9, 5, -50, 33, 34),
    (5.65, 5, -59, 52, 38), (6.6, 5, -62, 72, 48), (8, 4, -59, 91, 51),
    (9.9, 4, -45, 110, 38), (10.5, 4, -32, 119, 31), (11.0, 4, -13, 126, 19),
    (11.45, 4, 5, 124, 10), (11.9, 4, 20, 115, 0), (12.35, 4, 32, 103, -6),
    (13.0, 4, 39, 82, -10), (14.3, 3, 39, 48, -8), (15.3, 3, 33, 34, -2)]
# The arm on the side of the catching leg trails. Vary the wrist roll as it passes.
# Time, roll, reach angle, elbow bend and wrist pitch.
ARMS=[
    (0, 12, -27, 85, 14), (1.6, 15, -26, 89, 18), (2.3, 17, -18, 93, 14),
    (2.8, 18, -6, 99, 12), (3.3, 11, 12, 105, 7), (3.84, 5, 32, 110, -7),
    (4.43, -4, 52, 112, -14), (5.4, -15, 66, 100, -18), (6.7, -20, 71, 90, -13),
    (8, -17, 65, 86, -7), (9.5, -13, 60, 89, -6), (10.12, -9, 55, 91, -3),
    (10.62, -5, 44, 91, 5), (11.16, 4, 31, 95, 7), (11.68, 11, 10, 89, 13),
    (12.25, 14, -15, 74, 16), (13.05, 18, -29, 76, 12), (14.2, 17, -35, 78, 13),
    (15.4, 15, -30, 83, 15)]

def section(kind='R6',steps=6,spacing=3.48):
    """Return a forward (-Z) loop in frames. Consecutive catches are eight frames apart."""
    if kind not in ('R6','R15') or type(steps)!=int or steps<2 or steps%2 or steps>200:
        raise ValueError('Choose R6 or R15 and an even step count between 2 and 200')
    if not math.isfinite(spacing) or spacing<=0:raise ValueError('Use positive distance per step')
    end=steps*8
    c={k:[] for k in ('travel','body','head','tilt','RA','LA')}
    lane=dict(span=[0,end],fade=[0,0],heading=[[0,0]],RL=[],LL=[],carry=True,
              check=dict(minPlants=steps,maxAir=.21,maxLateral=.20))
    f=dict(rate=30,end=end,ground=True,channels=c,stance=[],air=[],stride=[lane],clearance=.085)
    if kind=='R15':c.update(waist=[],RATip=[],LATip=[],RLTip=[],LLTip=[])
    else:
        from sprint_pose import rigid
        c['travel']=[[i*8,0,0,-spacing*i] for i in range(steps+1)]
        return rigid(c,lane,f,steps)
    for i in range(steps+1):
        sign=(-1)**i
        t=8*i
        c['travel'].append([t,0,0,-spacing*i])
        if i<steps:
            load=[[t,0],[t+2.45,.065],[t+3.75,0]]
            f['stance'].append(dict(span=[t,t+3.75],fade=[0,0],anchor=t,point='roll',
                sides=['Right' if sign>0 else 'Left'],load=load,budget=.32))
            f['air'].append(dict(span=[t+3.75,t+8],height=.29))
        for dt,p,y,r,h in BACK:
            if t+dt>end:break
            c['body'].append([t+dt,p*.39,-.47*sign*y,0])
            c['tilt'].append([t+dt,r*sign*.34])
            c['head'].append([t+dt,h,-.86*sign*y,-.44*sign*r])
            c['waist'].append([t+dt,p*.47,sign*y*1.34,r*sign*.47])
    for side,sgn in [('R',1),('L',-1)]:
        leg=side+'L';arm=side+'A'
        for t in range(-16 if sgn==1 else -8,end+1,16):
            for dt,s,p,k,ankle in LEGS:
                if not 0<=t+dt<=end:continue
                lane[leg].append([t+dt,p,s*sgn,sgn*2,k])
                c[leg+'Tip'].append([t+dt,ankle,sgn*2,0])
            for dt,r,p,e,x in ARMS:
                if not 0<=t+dt<=end:continue
                c[arm].append([t+dt,sgn*7,-p,sgn*r,e])
                c[arm+'Tip'].append([t+dt,x,sgn*5,sgn*r*.54])
    return f

def sprint(steps=6,spacing=3.48):
    base=section('R6',steps,spacing)
    art=section('R15',steps,spacing)
    def marks(flow):
        markers={}
        for i,plant in enumerate(flow['stance']):
            code=plant['sides'][0][0]+f'{i+1:02d}'
            a,b=plant['span']
            markers['Catch_'+code]=a/30
            markers['Push_'+code]=b/30
            markers['Exchange_'+code]=(a+(4 if i%2==0 else 3))/30
        return markers
    return dict(loop=True,performance=True,markers=marks(base),flow=base,
                rigs={'R15':dict(flow=art,markers=marks(art))})
