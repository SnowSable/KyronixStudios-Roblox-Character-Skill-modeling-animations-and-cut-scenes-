"""Lead-in and braking for a running phrase, with a separate grounded performance per rig."""
from sprint import sprint

# Frame, chest pitch/yaw/slope, head aim, right and left arm sweeps.
BODY=[
 (0,-6, 0,0,  2,  6, -5), (3,-9,7,2,   8, 12,-15),
 (6,-32,16,6,  21, 39,-44), (8,-52,20,7, 32, 76,-71),
 (10,-57,11,4, 34, 63,-60), (11.7,-54,-3,-2,31, 14,-12),
 (13.5,-47,-13,-6,28,-48,69), (15,-41,-14,-4,21,-67,92),
 (49.4,-35,-15,-5,20,-57,83),(51,-20,-11,-8,10,-21,60),
 (53, -4, 7,-5,-10, 44,17),(55,-11,22,3, 5,72,-20),
 (57,-28,20,6,21,58,-51),(60,-34,11,4,24,25,-27),
 (63,-20,4,1,14,2,-4),(67,-5,-3,-1,2,-4,11),
 (70,-8,-1,0,4,4,-1),(73,-8,0,0,4,6,-5)]
# Stagger the timing of the two feet. The free boot comes through while the
# supported one is still rolling. Keep the final ankle under the decelerating hip.
# Frame, R6 pitch, R6 lift, R6 advance, R15 pitch, knee flex, toe pitch
RIGHT=[
 (0,0,0,0,0,8,4),(3,2,.004,0,2,13,4),(6,-3,.04,0,0,48,12),
 (8,-21,.05,.02,-18,85,22),(10,-32,.11,.03,-26,118,33),
 (11.7,-7,.25,.1,3,122,6),(13.2,26,.18,.18,34,93,-6),
 (14.6,38,.041,.23,38,53,0),(15.4,43,.018,.224,33,35,3),
 (49.3,43,.012,.17,27,33,8),(51,35,.035,.09,20,46,15),
 (53,27,.048,.046,12,46,21),(55,19,.07,.012,5,50,24),
 (57,10,.09,0,-1,53,25),(60,2,.04,0,-2,38,21),
 (63,0,0,0,0,24,12),(67,0,0,0,0,10,5),(73,0,0,0,0,8,4)]
LEFT=[
 (0,0,0,0,0,8,4),(3,3,0,0,2,13,4),(6,8,0,0,6,32,9),
 (8,4,0,0,3,43,18),(10,-11,0,0,-9,33,20),(11.7,-33,0,0,-24,14,27),
 (13.2,-70,.01,0,-48,47,43),(14.6,-92,.01,0,-58,74,51),(15.4,-105,.011,.008,-60,85,51),
 (49.6,-95,.012,0,-54,103,47),(51,-68,.031,.018,-35,118,34),
 (53,-23,.114,.08,-7,108,10),(54.6,6,.126,.076,14,87,-7),
 (56,17,.068,.061,21,60,-6),(58,12,.04,.021,12,42,4),
 (60,6,.018,.01,5,33,11),(63,0,0,0,0,24,12),
 (67,0,0,0,0,10,5),(73,0,0,0,0,8,4)]

def bookends(doc,art):
    f=doc['flow']
    c=f['channels']
    lane=f['stride'][0]
    release=f.get('release',{})
    end=f['end']=73
    def shifted(span):return [t+16 for t in span]
    for plant in f['stance']:
        plant['span']=shifted(plant['span'])
        plant['anchor']+=16
        for row in plant['load']:row[0]+=16
    for air in f['air']:air['span']=shifted(air['span'])
    lane['span']=[0,end]
    lane['check']['span']=[16,48]
    channels=list(c.values())+[lane[n] for n in ('RL','LL','RA','LA') if n in lane]
    for row in release.values():
        row.pop('continuation',None)
        channels.append(row['keys'])
    for rows in channels:
        for row in rows:row[0]+=16
    for row in c['travel']:row[3]-=3.88
    c['travel'].extend([[0,0,0,0],[8,0,0,-.4],[11.7,0,0,-1.9],[54,0,0,-19],[73,0,0,-20]])
    for t,p,y,r,h,a,b in BODY:
        c['body'].append([t,p*.39,-.47*y,0] if art else [t,p,y,0])
        c['tilt'].append([t,r*.34 if art else -2.75*r])
        c['head'].append([t,h,-.87*y,r*(-.44 if art else 1.1)])
        if art:c['waist'].append([t,p*.47,y*1.34,r*.47])
        for name,sgn,theta in [('RA',1,a),('LA',-1,b)]:
            flare=abs(theta)/95
            if art:
                curl=max(0,min(1,(t-1)/7,(73-t)/16))
                c[name].append([t,sgn*7,-theta*.73,sgn*(10-22*max(0,theta/91)),11+curl*78])
                c[name+'Tip'].append([t,-theta*.14,sgn*4,-sgn*theta*.09])
            else:
                lane[name].append([t,theta,sgn*(10-19*max(0,theta/91)),-sgn*theta*.18,0])
                relax=max(0,min(1,t/7,(71-t)/11))
                release[name]['keys'].append([t,sgn*.09*flare*relax,
                    (.28 if theta<0 else -.03)*flare*relax,0,.155*flare*relax])
    for name,sgn,table in [('RL',1,RIGHT),('LL',-1,LEFT)]:
        for t,p,up,advance,q,bend,toe in table:
            spread=3 if t<49 else 3+min(3,(t-49)*.4)
            lane[name].append([t,q if art else p,sgn*spread,sgn*2,bend if art else 0])
            if art:c[name+'Tip'].append([t,toe,sgn*2,0])
            else:release[name]['keys'].append([t,0,up,-advance,0])
    for rows in channels:rows.sort(key=lambda r:r[0])
    f['stance'].insert(0,dict(span=[0,11.7],fade=[0,0],sides=['Left'],point='roll',budget=.375,
        swingClearance=[[0,0],[.5,.009],[2,.018],[6,.053],[9,.069],[11.7,0]],
        load=[[0,0],[3,.01],[6,.113],[8,.164],[10,.084],[11.7,0]]))
    f['air'].insert(0,dict(span=[11.7,16],height=.21))
    f['stance'].append(dict(span=[48,60],fade=[0,0],sides=['Right'],point='roll',budget=.375,
        swingClearance=[[48,0],[51,.047],[53,.076],[56,.055],[58,.032],[59.5,.012],[60,0]],
        load=[[48,0],[50,.02],[54,.085],[57,.143],[60,0]]))
    f['stance'].append(dict(span=[60,end],fade=[0,0],sides=['Left','Right'],point='roll',budget=.375,
        load=[[60,0],[63,.028],[67,.014],[73,0]]))
    doc['markers']={n:t+16/30 for n,t in doc['markers'].items()}
    doc['markers'].update(Load=8/30,Launch=11.7/30,Brake=48/30,Absorb=57/30,Settle=67/30)
    return doc

def burst():
    doc=sprint(4)
    doc['loop']=False
    bookends(doc,False)
    bookends(doc['rigs']['R15'],True)
    return doc
