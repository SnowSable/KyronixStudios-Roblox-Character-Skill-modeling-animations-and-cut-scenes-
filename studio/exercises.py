"""Editable starts for original posing studies. Time is in seconds, angles in degrees."""
from motion import LOAD,UP

def key(t,p,**changes):
    row=list(p)
    for name,v in changes.items():
        i={'body':0,'r':5,'l':8,'leg':11,'support':14}[name]
        row[i:i+len(v)]=v
    return [t,*row]

def rows(*keys):return [list(k) for k in keys]
def offset(t,m,e,v):
    return dict(offset=rows((0,0,0,0),(t,0,0,0),(m,*v),(e,0,0,0)))
def ease(t,m,e,v):
    return dict(add=rows((0,0,0,0),(t,0,0,0),(m,*v),(e,0,0,0)))
def rhythm(dur,on,hit,release):
    # Retain contact and end times when changing how long the chamber lasts.
    return {k:[[0,0],[on,on+(hit-on)*x],[hit,hit],[release,release+(dur-release)*y],[dur,dur]]
            for k,x,y in [('extreme',.32,.065),('snappy',.24,-.025),('heavy',.18,.14),
                          ('smooth',-.18,.012),('realistic',-.1,-.015)]}

def attack(name,old):
    schedule={'Jab':(.098,.18,.216,.47),'Cross':(.185,.30,.358,.66),
              'Recoil':(.045,.105,.165,.52),'Slash':(.225,.355,.39,.76),
              'Stagger':(.065,.135,.24,.87),'Finisher':(.23,.49,.58,1.06)}
    if name not in schedule:return old
    a,t,r,e=schedule[name]
    start,load,hit,_,end=[list(x[1:]) for x in old['keys']]
    end[1]=start[1]+(360 if name=='Finisher' else 0)
    left=name=='Cross';back=name in ('Recoil','Stagger');cut=name in ('Slash','Finisher')
    side,other=('Left','Right') if left else ('Right','Left')
    s=-1 if left else 1
    if back:
        hit[:5]=[22 if name=='Recoil' else 35,15,-14,22,-9]
        load[0]=-9
    else:
        load[1]= -s*(29 if name=='Cross' else 19)
        hit[1]=348 if name=='Finisher' else (35 if cut else s*11)
        hit[0]=-13 if not cut else -21
        hit[3]=s*(25 if not cut else 33)
        i=8 if left else 5
        hit[i:i+3]=[71 if cut else 78,7,8]
        hit[13]=12
    follow=hit.copy()
    follow[0]+= -12 if back else 6
    follow[2]+=6*s
    follow[3]*=.68
    follow[5 if left else 8]-=24
    keys=[[0,*start],[a,*load],[t,*hit],[r,*hit],[(e-r)*.29+r,*follow],[e,*end]]
    if name=='Finisher':
        keys.insert(2,key(.354,load,body=[-12,151,-14,-14,5],r=[126,25,56],l=[12,79,31]))
    r6={side+' Arm':offset(a,t,e,[-s*.043,.018,.052 if back else -.085]),
        other+' Arm':ease(a,r,e,[-18,-12*s,10*s]),
        'Head':ease(a,r,e,[9 if back else -5,-11*s,3])}
    r15={'UpperTorso':dict(rotation=rows((0,-4,-21,0),(a,-9,load[3],-4*s),(t,9 if back else -6,hit[3],6*s),
                                            (r,8 if back else -5,hit[3],4*s),(e,-4,-21,0))),
         side+'Hand':ease(a,r,e,[9,0,-14*s]),other+'LowerArm':ease(a,r,e,[17,0,0]),
         'Head':ease(a,r,e,[12 if back else -5,-10*s,0])}
    if not back:
        r15[side+'UpperArm']=ease(a,t,e,[0,-s*(22 if cut else 5),-12*s])
        r15[side+'LowerArm']=dict(rotation=rows((0,start[9 if left else 6],0,0),(a,load[9 if left else 6],0,0),
                                                (t,6,0,0),(r,6,0,0),(r+(e-r)*.5,79,0,0),(e,start[9 if left else 6],0,0)))
    return dict(performance=True,keys=keys,markers=dict(Windup=0,Contact=t,Buffer=r,Cancel=r+(e-r)*.64,
                Recovery=r+(e-r)*.88),pace=rhythm(e,a,t,r) if name!='Finisher' else {},rigs=dict(R6=dict(tracks=r6),R15=dict(tracks=r15)),
                accents=[dict(span=[a,r])])

def exercise(name):
    if name=='TurnKick':return turn()
    if name=='Breakfall':return reaction()
    if name=='SlipCounter':return slip()
    if name=='Orbit':return orbit()
    if name=='Brace':return brace()
    if name=='Rush':return rush()
    raise ValueError(name)

# Both actors start looking down their local -Z. Actor B faces the other way in the study.
G=[-6,-14,-4,-17,6,28,84,17,49,64,14, 9,16,5,6,13,4]
def turn():
    poses=[
        [0,*G],
        key(.16,G,body=[-19,-45,10,-36,14],r=[-28,76,39],l=[61,53,17],leg=[31,46,10]),
        key(.28,G,body=[-10,-20,9,-38,12],r=[-45,49,54],l=[73,42,30],leg=[75,101,16]),
        key(.39,G,body=[4,19,13,-28,1],r=[-32,26,62],l=[35,68,25],leg=[113,115,23]),
        key(.45,G,body=[11,28,10,-26,-6],r=[-24,21,67],l=[29,70,18],leg=[103,70,18]),
        key(.50,G,body=[17,24,7,-27,-9],r=[-42,16,60],l=[39,69,15],leg=[88,3,3]),
        key(.60,G,body=[17,24,7,-27,-9],r=[-42,16,60],l=[39,69,15],leg=[88,3,3]),
        key(.69,G,body=[7,44,2,-19,-5],r=[-21,32,65],l=[17,74,18],leg=[85,79,21]),
        key(.83,G,body=[-17,17,-9,19,16],r=[28,62,31],l=[-26,56,44],leg=[33,44,7]),
        key(.97,G,body=[-8,-7,-7,-7,5],r=[36,78,14],l=[45,68,20]),
        [1.2,*G]]
    r6={'Right Leg':dict(rotation=rows((0,4,7,8),(.16,15,17,15),(.32,58,8,38),(.425,43,-7,32),
                                       (.5,88,-5,1),(.6,88,-5,1),(.69,42,-13,32),(.87,2,13,5),(1.2,4,7,8)),
                          offset=rows((0,0,0,0),(.16,0,.03,0),(.36,-.05,.095,-.025),(.5,0,.015,-.075),
                                      (.60,0,.015,-.075),(.79,0,.045,.01),(1.2,0,0,0))),
        'Right Arm':ease(.28,.61,.98,[-15,9,6]),'Left Arm':offset(.28,.52,.85,[.065,.02,-.037]),
        'Head':ease(.09,.455,.86,[-6,-11,-3])}
    r15={'UpperTorso':dict(rotation=rows((0,-4,-17,0),(.215,-15,-36,8),(.36,-6,-35,1),(.50,5,-27,3),
                                        (.6,5,-27,3),(.74,-9,9,-9),(.9,-5,17,4),(1.2,-4,-17,0))),
          'RightUpperLeg':dict(rotation=rows((0,9,0,5),(.16,31,2,10),(.28,75,11,16),(.39,113,-7,23),(.45,101,-15,18),(.5,97,-19,2),(.60,97,-19,2),(.69,85,-9,21),(.83,33,0,7),(1.2,9,0,5))),
          'LeftUpperLeg':dict(rotation=rows((0,6,0,-4),(.16,15,0,-6),(.32,5,0,-8),(.5,-25,-5,-9),(.6,-25,-5,-9),(.69,-14,0,-5),(.83,17,0,-8),(1.2,6,0,-4))),'RightFoot':ease(.33,.54,.78,[10,-7,11]),
          'LeftHand':ease(.21,.425,.92,[11,-10,-22]),'RightLowerArm':ease(.34,.66,1.,[16,6,-6]),
          'Head':ease(.11,.52,.9,[-3,-13,-3])}
    return dict(performance=True,keys=poses,markers=dict(Load=.16,Chamber=.39,Contact=.5,Release=.60,Recover=.97),
                rigs=dict(R6=dict(tracks=r6),R15=dict(tracks=r15)),plants=[dict(side='Left',span=[0,1.2],point='toe')],
                levelSupport=True,holds=[dict(span=[.5,.6],joints=['Head'])],accents=[dict(span=[.45,.52])],
                pace=rhythm(1.2,.45,.5,.60))

def reaction():
    p=key(.5,G,body=[-2,8,6,13,-2],r=[58,100,32],l=[42,92,40])
    keys=[[0,*G],key(.235,G,body=[-14,-6,3,11,11],l=[54,50,21]),key(.43,G,body=[-10,0,3,4,6],r=[59,54,21]),
          p,[.545,*p[1:]],key(.615,G,body=[28,16,14,19,-8],r=[-14,58,45],l=[26,76,38],leg=[32,32,10]),
          key(.74,G,body=[16,29,19,29,-18],r=[-37,43,61],l=[16,52,44],leg=[48,58,22]),
          key(.91,G,body=[-24,9,-6,-6,17],r=[19,28,38],l=[29,59,19],leg=[22,43,18]),
          key(1.04,G,body=[-12,-9,-5,-22,12]),[1.2,*G]]
    return dict(performance=True,keys=keys,markers=dict(Brace=.43,Contact=.5,Release=.60,Recover=1.04),
      path=rows((0,0,0,1.48),(.20,0,.09,1.24),(.39,0,0,.44),(.5,0,0,0),(.54,0,0,0),(.74,-.16,.46,1.48),(.91,-.25,0,2.3),(1.2,-.25,0,2.3)),
      rigs=dict(R6=dict(tracks={'Head':ease(.525,.66,.99,[15,16,-6]),'Right Arm':offset(.538,.68,.94,[.034,0,.08]),
                                'Right Leg':offset(.55,.72,.995,[-.025,.078,0])}),
                R15=dict(tracks={'UpperTorso':ease(.55,.65,.96,[13,16,4]),'Head':ease(.575,.69,.97,[13,13,-9]),
                                 'RightHand':ease(.59,.78,1.06,[-14,0,25]),'RightFoot':ease(.62,.81,.96,[-26,-6,0])})),
      accents=[dict(span=[.54,.64])],pace=rhythm(1.2,.45,.5,.60))

def slip():
    keys=[[0,*G],key(.14,G,body=[-14,-27,16,-18,7],l=[58,65,20]),
          key(.24,G,body=[-28,-21,29,-16,21],leg=[37,63,12],support=[24,46,15]),
          key(.35,G,body=[-18,-9,18,-31,9],r=[-8,91,29],l=[61,37,29]),
          key(.43,G,body=[-13,13,-7,25,8],r=[86,4,3],l=[1,94,29]),
          key(.48,G,body=[-13,13,-7,25,8],r=[86,4,3],l=[1,94,29]),
          key(.585,G,body=[-7,19,-14,26,2],r=[54,43,16],l=[11,81,24]),
          key(.71,G,body=[-9,-17,-5,-27,6],r=[23,83,23],l=[39,85,18]),[.87,*G]]
    return dict(performance=True,keys=keys,markers=dict(Slip=.24,Contact=.43,Release=.48,Recovery=.71),
      pace=rhythm(.87,.35,.43,.48),accents=[dict(span=[.35,.48])],levelSupport=True,plants=[dict(side='Left',span=[0,.87])],
      rigs=dict(R6=dict(tracks={'Right Arm':offset(.32,.43,.67,[-.063,0,-.083]),'Left Arm':ease(.23,.49,.76,[-12,0,-3]),
                                'Right Leg':offset(.05,.245,.406,[-.029,.065,.028])}),
                R15=dict(tracks={'UpperTorso':ease(.1,.27,.51,[-12,-9,8]),'RightUpperArm':ease(.32,.43,.68,[0,-18,-8]),
                                 'RightHand':ease(.35,.46,.69,[7,-12,-6]),'LeftFoot':ease(.14,.27,.53,[3,9,2])})))

def brace():
    keys=[[0,*G],key(.235,G,body=[-8,0,0,0,0],r=[102,33,29],l=[121,24,43],leg=[30,43,8]),
          key(.378,G,body=[-28,-11,4,-23,13],r=[-17,32,67],l=[-27,65,55],leg=[63,118,16],support=[65,112,17]),
          key(.45,G,body=[-25,-15,1,-13,13],r=[-45,26,51],l=[-17,47,51],leg=[56,107,17],support=[48,85,16]),
          key(.65,G,body=[-3,-7,3,-15,9]),[.93,*G]]
    return dict(keys=keys,performance=True,markers=dict(Landing=.235,Compress=.378,Recovery=.65),
     path=rows((0,0,1.36,0),(.12,0,.93,-.32),(.235,0,0,-.65),(.93,0,0,-.65)),
     rigs=dict(R6=dict(tracks={s+' Leg':offset(.235,.378,.61,[0,.106,.021]) for s in ('Right','Left')}),
               R15=dict(tracks={'UpperTorso':ease(.24,.417,.65,[-16,0,0]),'Head':ease(.32,.475,.76,[-10,0,0])})))

def orbit():
    k=[[0,*G],[.18,*LOAD],[.32,*UP]]
    for i in range(3):
        t=[.61,.925,1.285][i];y=360*(i+1)
        k.extend([key(t-.145,G,body=[7,y-185,18,31,-7],r=[57,61,45],l=[-16,52,53],leg=[111,117,29],support=[44,78,24]),
                  key(t-.055,G,body=[12,y-41,11,-19,-9],r=[-27,36,41],l=[38,57,31],leg=[116,83,19],support=[34,53,16]),
                  key(t,G,body=[13,y,-12,-20,-6],r=[-42,19,70],l=[46,68,26],leg=[90+i*6,4,6],support=[9,61,25]),
                  key(t+.065,G,body=[16,y+59,-15,-28,6],r=[-16,27,41],l=[57,71,35],leg=[87,76,23],support=[21,71,8])])
    k.extend([key(1.56,G,body=[-6,1064,4,9,6],leg=[5,10,2],support=[5,10,2]),
              key(1.7,LOAD,body=[-22,1055,6,-25,15]),key(2.,G,body=[-6,1066,-4,-17,6])])
    path=[[0,0,0,0],[.32,0,0,0]]
    for i in range(1,13):
        u=i/12;path.append([round(.32+1.24*u,6),0,round(11*u*(1-u),5),-4*u])
    path.append([2,0,0,-4])
    return dict(keys=k,markers=dict(Takeoff=.32,Kick01=.61,Kick02=.925,Kick03=1.285,Landing=1.56),performance=True,
                accents=[dict(span=[.32,1.56])],path=path,
                rigs=dict(R6=dict(tracks={'Right Leg':dict(offset=[[0,0,0,0]]+[[t+d,0,z,x] for t in (.61,.925,1.285)
                        for d,z,x in [(-.14,.078,0),(0,.02,-.08),(.07,.03,0)]]+[[2,0,0,0]])}),
                          R15=dict(tracks={'RightFoot':dict(add=[[0,0,0,0]]+[[t+d,x,0,0] for t in (.61,.925,1.285)
                        for d,x in [(-.08,-15),(0,24),(.07,-8)]]+[[2,0,0,0]])})))

def rush():
    # The release from each strike is the loading pose for the next.
    first=key(.17,G,body=[-12,9,3,16,6],r=[89,6,7],l=[24,86,20])
    second=key(.39,G,body=[-17,-25,-9,-25,11],r=[-6,79,24],l=[87,7,4])
    third=key(.73,G,body=[16,24,8,-27,-7],r=[-38,17,57],l=[47,74,17],leg=[91,3,6])
    return dict(performance=True,keys=[[0,*G],key(.09,G,body=[-13,-23,-8,-28,12],r=[16,115,12]),
      first,[.20,*first[1:]],key(.307,G,body=[-12,31,8,34,3],r=[42,61,23],l=[4,85,25]),
      second,[.442,*second[1:]],key(.56,G,body=[-8,-27,6,-7,6],r=[19,55,37],l=[52,62,15],leg=[61,84,18]),
      key(.661,G,body=[7,8,15,-17,0],leg=[109,94,26]),third,[.815,*third[1:]],
      key(.92,G,body=[-6,42,7,-7,6],r=[16,45,32],l=[19,58,19],leg=[72,81,22]),[1.17,*G]],
      markers=dict(Jab=.17,Cross=.39,Kick=.73,Release=.815,Recover=1.17),
      accents=[dict(span=[.09,.2]),dict(span=[.307,.442]),dict(span=[.66,.815])],
      levelSupport=True,plants=[dict(side='Left',span=[0,1.17],point='toe')],
      rigs=dict(R6=dict(tracks={'Right Arm':offset(.09,.17,.308,[-.06,.021,-.087]),
        'Left Arm':offset(.28,.39,.53,[.065,0,-.09]),'Right Leg':offset(.55,.73,.92,[-.038,.02,-.071]),
        'Head':ease(.14,.35,.52,[4,13,-6])}),
        R15=dict(tracks={'UpperTorso':dict(rotation=rows((0,-4,-17,0),(.09,-8,-18,2),(.17,-4,15,-4),
        (.33,-7,29,6),(.39,-7,-21,-6),(.65,2,-14,1),(.745,9,-37,4),(.93,-12,-7,3),(1.17,-4,-17,0))),
        'LeftHand':ease(.3,.398,.59,[6,12,-9]),'RightHand':ease(.11,.191,.3,[11,-7,8]),
        'LeftUpperLeg':ease(.52,.74,1.,[-29,0,-3]),'RightFoot':ease(.63,.76,.932,[18,-9,-6])})))
