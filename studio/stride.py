"""Author limb swings in the direction of travel independently of torso, blade or shot."""
import numpy as np
from scipy.spatial.transform import Rotation
from motion import rot

def prepare(flow,pins,art,cycle=False):
    from flow import Curve
    previous=0.
    end=flow['end']
    tracks=[]
    for block in flow.get('stride',[]):
        if set(block)-{'heading','RL','LL','RA','LA','span','fade','carry','check'} or not {'heading','RL','LL','span'}<=set(block):
            raise ValueError('Stride needs heading, RL, LL and a span')
        a,b=block['span']
        pre,post=block.get('fade',[1,1])
        first,last=a-pre,b+post
        if not previous-1e-6<=first<=a<b<=last<=end+1e-6 or first<0:
            raise ValueError('Include stride fades in the non-overlapping clip range')
        if (a>0 and pre<=0) or (b<end and post<=0):
            raise ValueError('Blend stride boundaries into the adjacent poses')
        if 'check' in block:
            check=block['check']
            if set(check)-{'span','maxAir','minPlants','maxLateral','maxReverse','highDrive','alternate','rearLift','maxFrontLift'}:
                raise ValueError('Unknown stride check')
            u,v=check.get('span',[a,b])
            if not a<=u<v<=b:raise ValueError('Check range must be within stride')
            for k in ('maxAir','maxLateral','minPlants','maxReverse','maxFrontLift'):
                if k in check and not (np.isfinite(check[k]) and check[k]>=0):raise ValueError('Invalid stride threshold')
            pins.extend([u/flow['rate'],v/flow['rate']])
        curves={}
        for k in ('heading','RL','LL','RA','LA'):
            if k not in block:continue
            fn=curves[k]=Curve(block[k],1 if k=='heading' else 4,end,cycle)
            if fn.t[0]<first-1e-6 or fn.t[-1]>last+1e-6:raise ValueError('Stride keys must fall inside its fades')
            if k!='heading':
                for _,swing,splay,toe,flex in block[k]:
                    if abs(splay)>35:raise ValueError('Use a free limb channel for a lateral cut')
                    if not 0<=flex<=(156 if art else 0):raise ValueError('Use R15 joint bend or zero for R6')
            pins.extend(fn.t/flow['rate'])
        pins.extend(t/flow['rate'] for t in (first,a,b,last))
        tracks.append((first,a,b,last,curves))
        previous=last
    return tracks

def steer(tracks,frame,tag,base,flex):
    from flow import smooth
    for first,a,b,last,curves in tracks:
        if tag in curves and first-1.e-6<=frame<=last+1.e-6:
            w=smooth((frame-first)/(a-first)) if frame<a and a>first else smooth((last-frame)/(last-b)) if frame>b and last>b else 1.
            pitch,splay,toe,bend=curves[tag](frame)
            # Splay is applied before pitch so the free boot stays on its side even over 90 degrees.
            goal=rot(y=curves['heading'](frame)[0])@rot(x=pitch)@rot(z=splay)@rot(y=toe)
            if w>=1-1.e-9:return goal,bend
            delta=Rotation.from_matrix(base[:3,:3].T@goal[:3,:3]).as_rotvec()
            base[:3,:3]=base[:3,:3]@Rotation.from_rotvec(w*delta).as_matrix()
            return base,flex+(bend-flex)*w
    return base,flex

def carry(blocks,flow,frames,loop=False):
    """Join confirmed plants across short flights without snapping back to the guessed XZ path.

    Foot roll already set the supported samples. Shape preserving interpolation uses the
    measured exit and arrival velocities. A long leap or a direction change needs its own keys.
    """
    from scipy.interpolate import PchipInterpolator
    from stance import FRAME_EPS
    t=np.array([x[0]*flow['rate'] for x in frames])
    for block in blocks:
        if not block.get('carry'):continue
        a,b=block['span'] if block['carry'] is True else block['carry']
        if not block['span'][0]<=a<b<=block['span'][1]:raise ValueError('Carry range outside stride')
        pairs=[]
        for item in flow.get('stance',[]):
            u,v=item['span']
            if not (a-FRAME_EPS<=u and v<=b+FRAME_EPS):continue
            ids=np.where((t>=u-FRAME_EPS)&(t<=v+FRAME_EPS))[0]
            pairs.append((item,ids))
        pairs.sort(key=lambda x:x[0]['span'][0])
        if len(pairs)<2:raise ValueError('Carry needs at least two complete planted intervals')
        for (l,i),(r,j) in zip(pairs,pairs[1:]):
            if len(i)<2 or len(j)<2:raise ValueError('Sample each stance at both ends')
            if not any(l['span'][1]<=x['span'][0]<x['span'][1]<=r['span'][0] for x in flow.get('air',[])):
                continue
            sel=[*i[-2:],*j[:2]]
            spline=PchipInterpolator(t[sel],np.array([frames[k][2][[0,2]] for k in sel]))
            for k in range(i[-1]+1,j[0]):
                frames[k][2][[0,2]]=spline(t[k])


        # A loop may end with an airborne return to the first catch, without
        # another stance in the file. Avoid a one-sample snap to raw travel.
        last,ids=pairs[-1]
        v=last['span'][1]
        landing=next((row['span'][1] for row in flow.get('air',[])
                      if abs(row['span'][0]-v)<FRAME_EPS and row['span'][1]<=b+FRAME_EPS),None)
        if landing is None:continue
        end=int(np.argmin(abs(t-landing)))
        if abs(t[end]-landing)>FRAME_EPS or end<=ids[-1]+1:continue
        idx=[*ids[-2:],end]
        pts=np.array([frames[k][2][[0,2]] for k in idx])
        times=t[idx]
        if loop:
            i,j=pairs[0][1][:2]
            if pairs[0][0]['span'][0]<pairs[0][0].get('anchor',0):
                i=int(np.argmin(abs(t-pairs[0][0]['anchor'])))
                j=i+1
            delta=(frames[j][2]-frames[i][2])[[0,2]]
            pts=np.vstack((pts,pts[-1]+delta))
            times=np.r_[times,t[end]+(t[j]-t[i])]
        spline=PchipInterpolator(times,pts)
        for k in range(ids[-1]+1,end):
            frames[k][2][[0,2]]=spline(t[k])

def inspect(result,frames,h,sole,flow):
    """Measure the solved pose in the travel frame, including R6 offsets and any R15 IK."""
    from flow import Curve
    from posing import foot,landmark
    rate=flow['rate']
    result['runs']=[]
    for block in flow.get('stride',[]):
        check=block.get('check')
        if check is None:continue
        a,b=check.get('span',block['span'])
        data=[(t*rate,W,path) for t,W,path,q in frames if a-1e-5<=t*rate<=b+1e-5]
        if len(data)<3:raise ValueError('Review a complete running interval')
        track=Curve(block['heading'],1,flow['end'])
        tm=np.array([t for t,W,p in data])
        A=np.deg2rad([track(t)[0] for t in tm])
        side=np.stack((np.cos(A),np.zeros_like(A),-np.sin(A)),axis=1)
        forward=np.stack((-np.sin(A),np.zeros_like(A),-np.cos(A)),axis=1)
        torso=next(iter(h))
        def point(n,p):
            return np.array([(W[n]@np.r_[p,1])[:3]+path for t,W,path in data])
        root=point(torso,h[torso][1])
        dot=lambda v,d:np.einsum('ij,ij->i',v,d)
        travel=dot(np.diff(root,axis=0),(forward[:-1]+forward[1:])*.5)
        feet={};summary={};clear=[]
        for label in ('Left','Right'):
            n=foot(label,h)
            limb=label+(' Leg' if 'Torso' in h else 'UpperLeg')
            boot=landmark(sole[n],'center')
            length=np.linalg.norm(h[limb][1]-np.array(boot))
            hip=point(limb,h[limb][1])
            v=feet[label]=point(n,boot)
            out=np.abs(dot(v-hip,side))/length
            step=dot(v-hip,forward)/length
            margin=v[:,1]-root[:,1]
            height=(v[:,1]-hip[:,1])/length
            rear=float(np.max(height[step<-.45],initial=-2.))
            front=float(np.max(height[step>.35],initial=-2.))
            if check.get('rearLift') and rear<=0:
                result['flags'].append(label+' heel never rises behind the hip')
            if front>check.get('maxFrontLift',np.inf):
                result['flags'].append(label+' forward swing turns into a kick')
            clear.append(np.array([min(np.asarray(sole[n])@W[n][1,:3])+W[n][1,3]+p[1] for t,W,p in data]))
            summary[label]=dict(peakFrame=float(tm[margin.argmax()]),soleAboveRoot=float(margin.max()),
                rearAboveHip=rear if rear>-2 else None,frontAboveHip=front if front>-2 else None,
                foreAftRange=float(np.ptp(step)),lateralFraction=float(out.max()),maxSideFrame=float(tm[out.argmax()]))
            if out.max()>check.get('maxLateral',.25):result['flags'].append(label+' boot swings across the travel direction')
        lift=np.minimum(*clear)>.025
        cuts=np.where(np.diff(np.r_[False,lift,False]))[0].reshape(-1,2)
        longest=max([0.]+[(tm[y-1]-tm[x])/rate for x,y in cuts])
        plants=[
            x['sides'] for x in flow.get('stance',[]) if a<=x.get('anchor',x['span'][0])<=b]
        gap=float(min(dot(feet['Right']-feet['Left'],side)))
        backward=float(-np.minimum(travel,0).sum())
        if gap<0:result['flags'].append('Boots cross lanes during straight run')
        if longest>check.get('maxAir',.35):result['flags'].append('Long unsupported flight in run')
        if backward>check.get('maxReverse',.08):result['flags'].append('Runner reverses between contacts')
        if len(plants)<check.get('minPlants',2):result['flags'].append('Too few marked steps in run')
        if check.get('highDrive') and max(s['soleAboveRoot'] for s in summary.values())<=0:
            result['flags'].append('High drive never clears root height')
        if check.get('alternate',True) and any(x==y and len(x)==1 for x,y in zip(plants,plants[1:])):
            result['flags'].append('Same boot repeats in alternating run')
        result['runs'].append(dict(span=[a,b],plants=plants,feet=summary,minimumLaneGap=gap,
            longestFlightSeconds=float(longest),reverseStuds=backward,forwardStuds=float(travel.sum())))

