"""Profile landmarks per 30 Hz source frame, expressed as angles rather than image coordinates.

In a 16-frame loop the first catch is the frame before the reference starts.
The two transitions have different lengths. At frames 4 and 11 the feet are obscured.
Keep the underlying passing poses even when optional streaks are off.
"""
# Time from right catch, chest pitch, yaw, shoulder slope, head counter-pitch.
BODY=[
    (0,-39,-15,-3,19),(1,-41,-18,-4,21),(2,-42,-17,-5,22),(3,-43,-14,-4,22),
    (4,-46,1,-1,25),(5,-50,16,4,28),(6,-49,20,6,27),(7,-46,20,6,25),
    (8,-43,18,4,23),(9,-42,17,4,22),(10,-43,13,5,22),(11,-45,3,1,24),
    (12,-49,-12,-4,27),(13,-50,-18,-5,28),(14,-48,-21,-5,26),(15,-43,-19,-3,22)]
# World pitch of a rigid leg. + = front swing, - = heel behind the hip.
# Lift and forward offset in measured leg lengths. Last column extends along the limb.
LEAD=[
 (0,45,0,.225,0),(1,43,.008,.174,0),(2,37,.03,.146,0),
 (3,29,.089,.143,0),(3.6,20,.151,.189,0),(3.9,15,.185,.235,0),
 (4.15,4,.20,.19,0),(4.42,-19,.209,.121,0),(4.67,-46,.153,.068,.015),
 (5,-68,.057,.016,.026),(6,-91,.014,0,.039),(7,-100,0,0,.05),
 (8,-107,.012,.009,.06),(9,-111,.014,.011,.059),(10,-95,.032,.013,.043),
 (10.46,-71,.101,.03,.019),(10.77,-41,.218,.059,-.012),
 (11.12,-10,.30,.116,-.036),(11.46,5,.285,.174,-.034),
 (12,13,.282,.179,-.024),(13,29,.154,.185,-.005),(14,35,.069,.17,.002),(15,41,.018,.204,0)]
TRAIL=[
 (0,-110,.01,.007,.045),(1,-101,.013,.009,.04),(2,-96,.023,.013,.034),
 (3,-89,.012,.016,.026),(3.45,-70,.106,.029,.013),(3.8,-41,.21,.052,-.018),
 (4.12,-8,.30,.112,-.027),(4.51,9,.275,.15,-.026),(5,21,.186,.18,-.014),
 (6,30,.094,.171,.004),(7,38,.038,.204,.001),
 (8,45.4,0,.218,0),(9,42.8,.01,.171,0),(10,34,.055,.179,0),
 (10.6,23,.119,.225,0),(10.98,15,.183,.275,0),(11.24,3,.207,.194,0),
 (11.58,-16,.213,.116,0),(11.8,-34,.176,.072,.013),(12,-47,.086,.044,.023),
 (12.45,-72,.046,.011,.025),(13,-85,.018,0,.04),
 (14,-97,.015,.002,.046),(15,-103,.011,.006,.047)]
# Separate the two arms just before and after the obscured change of lead.
ARMS=[
 (0,-69,95),(1,-65,84),(2,-65,79),(3,-63,71),
 (3.48,-42,54),(3.85,-26,42),(4.21,14,-6),(4.6,59,-56),
 (5,83,-77),(6,91,-84),(7,89,-85),(8,86,-82),(9,91,-78),(10,75,-65),
 (10.5,53,-46),(10.9,33,-37),(11.23,-5,3),(11.6,-46,52),
 (12,-71,79),(13,-80,91),(14,-79,86),(15,-72,96)]

def rigid(c,lane,f,steps):
    # Generate tracks in the -Z facing frame. The flight includes a short elastic
    # passing pose to give the upper end of each boot room under the pelvis.
    f['sockets']='auto'
    lane['check'].update(rearLift=True,maxFrontLift=0.)
    end=f['end']
    for tag in ('RA','LA'):
        c.pop(tag)
        lane[tag]=[]
    f['release']={tag:dict(keys=[],budget=.375 if tag.endswith('L') else .312,continuation=True)
                  for tag in ('RA','LA','RL','LL')}
    for t in range(0,end+1,16):
        for dt,p,y,r,h in BODY:
            if t+dt>end:break
            c['body'].append([t+dt,p,y,0])
            c['head'].append([t+dt,h,-y*.87,r*1.48])
            c['tilt'].append([t+dt,-3.5*r])
        for side,sign,track in [('R',1,LEAD),('L',-1,TRAIL)]:
            leg=side+'L'
            for dt,q,up,forward,e in track:
                if t+dt>end:break
                lane[leg].append([t+dt,q,sign*3,sign*2,0])
                f['release'][leg]['keys'].append([t+dt,sign*.007,up,-forward,e])
            for dt,a,b in ARMS:
                if t+dt>end:break
                q=a if sign==1 else b
                arm=side+'A';w=min(1,abs(q)/82)**2
                forward=max(0,min(1,q/75))
                swing=q if q>=0 else q+1.5*w
                lane[arm].append([t+dt,swing,(10-21*forward)*sign,-sign*q*.18,0])
                f['release'][arm]['keys'].append([t+dt,(.067+.037*forward)*sign*w,(.253-.289*forward)*w,0,(.13+.065*forward)*w])
    for i in range(steps):
        a=i*8;right=i%2==0
        # First foot releases sooner while the opposite shoulder changes lead.
        length=3.9 if right else 2.98
        load=[[a+t,d] for t,d in ([(0,0),(1,.043),(2,.081),(3,.084),(3.6,.043),(3.9,0)]
             if right else [(0,0),(1,.033),(2,.074),(2.6,.048),(2.98,0)])]
        f['stance'].append(dict(span=[a,a+length],fade=[0,0],anchor=a,point='roll',
            sides=['Right' if right else 'Left'],load=load,budget=.375))
        f['air'].append(dict(span=[a+length,a+8],height=.238 if right else .263))
    return f
