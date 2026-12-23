import unittest
import numpy as np
from motion import rig,cf,T,solve,clip
from rig_profile import profile,read_bind,unique
from articulated import pose
from landmark_motion import fit
from body_review import review

def measured(kind):
    out={n:dict(parent=p,bind=cf(T(*x))) for n,(p,x) in rig(kind).items()}
    for s,x in [('Right',.46),('Left',-.46)]:
        out[s+('Foot' if kind=='R15' else ' Leg')]['sole']=[[x+d,0,z] for d in (-.35,.35) for z in (-.5,.4)]
    return out

def example():
    frames=[]
    for i in range(31):
        theta=np.sin(i*np.pi/30)*1.3
        r=dict(Neck=[0,4.25,0],Crown=[0,5,0],support=['Left','Right'],time=i/60)
        for s,k in [('Right',1),('Left',-1)]:
            ang=theta if k==1 else 0
            for n,p in dict(Hip=[.46*k,2.43,0],Knee=[.46*k,1.31,0],Ankle=[.46*k,.31,0],
                Toe=[.46*k,.31,-.4],Shoulder=[1.03*k,3.98,0],Elbow=[1.14*k,3.07,0],
                Wrist=[1.14*k,3.07-.79*np.cos(ang),-.79*np.sin(ang)],
                Palm=[1.14*k,3.07-np.cos(ang),-np.sin(ang)]).items():r[s+n]=p
        frames.append(r)
    return dict(frames=frames,markers={'Lift':.25})

class Routing(unittest.TestCase):
    def test_identify(self):
        for k in ['R6','R15']:
            a=measured(k)
            self.assertEqual(profile(a)['rig'],k)
            with self.assertRaises(ValueError):profile(a,'R15' if k=='R6' else 'R6')
            del a['Head']
            with self.assertRaises(ValueError):profile(a)
    def test_malformed(self):
        with self.assertRaises(ValueError):unique([('Head',1),('Head',2)])
        for key,val in [('parent','Head'),('kinematic',False),('enabled',False),('bind',[0]*12)]:
            a=measured('R15');a['LeftFoot'][key]=val
            with self.assertRaises(ValueError):profile(a)
        a=measured('R15');a['Left Arm']={}
        with self.assertRaises(ValueError):profile(a)
    def test_knee_independence(self):
        a=np.zeros(17);b=a.copy();b[12]=83
        w,u=[pose(q,rig('R15'),0,1,'natural') for q in (a,b)]
        np.testing.assert_allclose(w['UpperTorso'],u['UpperTorso'])
        self.assertFalse(np.allclose(w['RightFoot'],u['RightFoot']))
    def test_landmarks(self):
        for k in ['R6','R15']:
            doc=example();doc['frames'][6].pop('RightWrist')
            spec=fit(doc,measured(k))
            self.assertEqual(spec['reference']['inferred'],[['RightWrist',6,6]])
            rows=solve(spec,k)
            self.assertEqual(len(rows),31)
            self.assertLess(spec['reference']['maxSupportResidual'],1e-5)
            for i in range(1,15):doc['frames'][i].pop('LeftHip')
            with self.assertRaises(ValueError):fit(doc,measured(k))
    def test_study(self):
        for k in ['R6','R15']:
            a=measured(k)
            soles={n:r['sole'] for n,r in a.items() if 'sole' in r}
            rows=solve(clip('StrideWalk'),k,sole=soles)
            self.assertIn('balance',review(rows,a,soles))
            if k=='R15':
                for t,w,path,_ in rows:
                    for name,(parent,p) in rig(k).items():
                        if parent=="HumanoidRootPart":continue  # pelvis carries the weight shift
                        np.testing.assert_allclose(w[name]@np.r_[p,1],w[parent]@np.r_[p,1],atol=.0001)


    def test_tempo(self):
        from posing import warp
        a=clip('StrideWalk');end=a['keys'][-1][0]
        with self.assertRaises(ValueError):warp(a,[[0,0],[.25,.2],[end,end]])
        self.assertAlmostEqual(warp(a,[[0,0],[end,end*2]])['steps']['seconds'],2*a['steps']['seconds'])
        slide=clip('SlideDodge');end=slide['keys'][-1][0]
        self.assertAlmostEqual(warp(slide,[[0,0],[end,end*2]])['slide'][-1][0],2*end)

    def test_clearance_and_scaling(self):
        from build import skeleton
        for ratio in (.68,1.32):
            a=measured('R15')
            for r in a.values():
                r['bind'][:3]=[ratio*v for v in r['bind'][:3]]
                r.update(center=r['bind'][:3],size=[.6,.6,.6])
                if 'sole' in r:r['sole']=(np.asarray(r['sole'])*ratio).tolist()
            a['UpperTorso']['clearance']={'Head':[a['Head']['center']]}
            profile(a)
            h,_=skeleton('R15',a)
            soles={n:r['sole'] for n,r in a.items() if 'sole' in r}
            for move in ['SlideDodge','Stairs','Jog']:
                frames=solve(clip(move),'R15',h=h,sole=soles)
                self.assertTrue(review(frames,a,soles)['costumeCandidates'])
