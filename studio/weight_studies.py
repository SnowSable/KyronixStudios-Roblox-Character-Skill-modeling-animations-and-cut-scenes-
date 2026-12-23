"""Editable paired performance exercises with different mechanics for rigid and hinged rigs."""
def document(function,beats):
    return dict(performance=True,flow=function(False),rigs={'R15':dict(flow=function(True))},
                markers={k:f/30 for k,f in beats.items()})

def drive(art):
    # R contact at 0, toe drive by 5. Left catches 11 frames later.
    # The motion is an excerpt with moving endpoints. Start it mid-action.
    end=49
    c=dict(body=[],head=[],tilt=[],travel=[],RA=[],LA=[])
    if art:c.update(waist=[],RATip=[],LATip=[],RLTip=[],LLTip=[])
    flow=dict(rate=30,end=end,channels=c,air=[],stance=[],ground=True,clearance=.065)
    step=dict(span=[0,end],fade=[0,0],heading=[[0,0]],RL=[],LL=[],carry=True,
        check=dict(minPlants=5,maxAir=.24,maxLateral=.24,highDrive=not art))
    flow['stride']=[step]
    for i,t in enumerate(range(0,46,11)):
        s=1 if i%2==0 else -1
        side='Right' if s==1 else 'Left'
        c['travel'].append([t,0,0,-3.75*i])
        c['travel'].append([t+5,0,0,-3.75*i-1.44])
        flow['stance'].append(dict(span=[t,t+5],anchor=t+2.5,sides=[side],fade=[0,0],point='roll',
            load=[[t,0],[t+2.45,.08 if art else .149],[t+5,0]]))
        if t+11<=end:flow['air'].append(dict(span=[t+5,t+11],height=.62))
        for dt,p,y,r,eye in [(0,-29,-12,6,21),(2.35,-41,1,-2,25),(5,-32,15,-8,26),(7,-22,22,-11,18),(9,-23,17,-9,21)]:
            if t+dt>end:continue
            c['body'].append([t+dt,p*(.49 if art else 1),y*s*(-.41 if art else 1),0])
            c['tilt'].append([t+dt,r*s*(.5 if art else 1)])
            c['head'].append([max(0,t+dt-.45),eye,-.78*y*s,-r*s*.45])
            if art:c['waist'].append([t+dt,p*.54,y*s*1.43,r*s*.42])
    # Print the two legs in a single heading frame. Elbows, knees, hands and ankles have their own beats.
    for tag,side in [('R',1),('L',-1)]:
        shift=0 if side==1 else 11
        def keys(table):
            return [[t,*v] for base in range(shift-22,end+1,22) for dt,*v in table if 0<=(t:=base+dt)<=end]
        # frame, rigid pitch, articulated pitch, outward angle, knee bend, ankle, passing offset
        swing=[[0,15,12,3,18,1,0],[2,2,1,3,27,11,0],[5,-21,-20,4,13,17,0],
            [7,-51,-47,5,41,28,0],[9,-56,-53,6,73,42,0],[11,-41,-37,4,90,41,0],
            [13,-15,-4,4,117,36,.15],[15,29,28,5,119,14,.26],[16,61,43,5,109,2,.205],
            [17,99,57,6,98,-13,.131],[18.5,71,50,5,74,-17,.097],
            [20,44,34,4,53,-9,.056],[21,29,22,3,32,-4,.015]]
        step[tag+'L']=keys([[dt,q if art else p,d*side,2*side,k if art else 0] for dt,p,q,d,k,x,u in swing])
        arms=[[0,-37,-21,69],[2,2,-2,80],[5,50,33,92],[7,69,53,70],[9,57,49,62],
              [11,31,28,59],[13,2,6,65],[15,-42,-21,89],[16,-60,-39,94],
              [17,-76,-52,93],[18.5,-69,-46,90],[20,-60,-40,84]]
        c[tag+'A']=keys([[dt,(6 if depth>0 else 11)*side,elbow if art else depth,4*side,bend if art else 0]
                         for dt,depth,elbow,bend in arms])
        if art:
            c[tag+'LTip']=keys([[dt,x,0,0] for dt,p,q,d,k,x,u in swing])
            c[tag+'ATip']=keys([[0,-9,2,6*side],[5,12,0,-7*side],[11,4,-5,0],[17,-24,-4,8*side],[20,-13,1,3*side]])
        else:
            offsets=keys([[dt,u*.11*side,u,-u*.12,-u*.21] for dt,p,q,d,k,x,u in swing])
            if offsets[-1][0]==end:offsets[-1][1:]=[0.,0.,0.,0.]
            flow.setdefault('release',{})[tag+'L']=dict(keys=offsets,budget=.31)
    return flow

def wince(art):
    # Give the torso a second contraction before the gaze recovers.
    c=dict(travel=[[0,0,0,0]],body=[],tilt=[],head=[],RA=[],LA=[])
    if art:c.update(waist=[],RATip=[],LATip=[],RLTip=[[0,-12,0,0]],LLTip=[[0,24,0,0]])
    poses=[
        # load, bow, heading, tilt, chin, guarding arm, hanging arm
        (0,.013,-8,2,-2,5, 12,-4, -8,6),
        (4,.022,6,-4,5,-2, 5,-33, -17,27),
        (7,.096,-31,-11,-8,-13,-29,-54,-25,31),
        (10,.193,-56,-14,-16,-16,-71,-19,-8,8),
        (13,.184,-54,-12,-14,-21,-72,-19,-5,-8),
        (18,.123,-43,-8,-11,-8,-67,-22,-14,-16),
        (23,.091,-35,-4,-9,-4,-62,-23,-11,-5),
        (28,.138,-47,-11,-14,-13,-69,-20,-9,4),
        (31,.172,-51,-13,-15,-16,-75,-19,-7,-7),
        (36,.123,-40,-7,-10,-8,-66,-22,-13,-11),
        (41,.104,-36,-6,-8,5,-65,-22,-12,-7),
        (46,.092,-32,-5,-6,23,-64,-24,-9,3),
        (51,.061,-27,2,-4,24,-55,-32,-7,9)]
    load=[];wrap=[]
    for t,amount,pitch,yaw,tilt,chin,guard,depth,x,y in poses:
        c['body'].append([t,pitch*(.48 if art else 1),yaw*(.24 if art else 1),0])
        c['tilt'].append([t,tilt*(.25 if art else 1)])
        c['head'].append([t,chin,4-yaw*.5,-tilt*.35])
        c['LA'].append([t,x,y,tilt,27 if art else 0])
        c['RA'].append([t,guard*.93 if art else guard,depth*.87 if art else depth,0,83 if art else 0])
        load.append([t,amount*(.53 if art else 1)])
        if art:
            c['waist'].append([t,pitch*.55,yaw*.72,tilt*.69])
            c['RATip'].append([t,8+guard*.25,-6,-9])
            c['LATip'].append([t,tilt*.9,4,-3])
        else:wrap.append([t,guard,depth-3,-guard*1.08,1])
    lane=dict(span=[0,51],fade=[0,0],heading=[[0,0]],RL=[[0,16 if art else 25,6,4,34 if art else 0]],
        LL=[[0,-14 if art else -25,-6,-5,33 if art else 0]])
    f=dict(rate=30,end=51,channels=c,ground=True,clearance=.055,stride=[lane],
        stance=[dict(span=[0,51],sides=['Left','Right'],fade=[0,0],anchor=26,budget=.3,load=load)])
    if art:
        # The R15 guard bends inside the line of the chest. Its swing follows the torso.
        f['space']='local'
        c['LA']=[[t,x,y+pitch,0,21] for t,_,pitch,_,_,_,_,_,x,y in poses]
    else:
        f['overlays']={'Right Arm':wrap}
        c['RAOffset']=[[0,0,0,0],[6,0,0,-.080],[11,.063,.016,-.084],[31,.063,.015,-.083],[51,.043,0,-.075]]
    return f

def exercise(name):
    if name=='Drive':
        return document(drive,dict(RightCatch=0,RightToe=5,LeftCatch=11,LeftToe=16,
            Drive=17,RightReturn=22,Load=24.45,LeftReturn=33,Exit=49))
    if name=='Wince':
        doc=document(wince,dict(Hit=4,Fold=10,Breath=23,Spasm=31,Look=46))
        doc['rigs']['R15']['targets']=[dict(side='Right',limb='arm',span=[.1,1.7],fade=.165,
            follow='UpperTorso',poleFollow=True,pole=[1.63,2.98,-.74],
            targetKeys=[[.1,.2,3.61,-.88],[.34,.09,3.65,-.77],[.8,.03,3.55,-.755],
                        [1.05,.09,3.63,-.74],[1.7,.15,3.57,-.84]])]
        return doc
    raise ValueError(name)
