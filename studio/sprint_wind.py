"""Short, untextured strokes at a change of lead. The motion carries no effects."""
import numpy as np

def exchanges(events):
    return sorted((t,1 if name.startswith('Exchange_R') else -1)
                  for name,t in events['markers'].items() if name.startswith(('Exchange_R','Exchange_L')))

def wind(origin,seconds,cues,scale=1.,rate=30.):
    """Triangle strips in stage space for the -Z study. Return no draw outside the accents."""
    t,side=min(cues,key=lambda v:abs(seconds-v[0]),default=(np.inf,1))
    age=(seconds-t)*rate
    if not -1.18<age<1.48:return None
    # A small scratch, a white brush-shaped crest, then a few thinning whiskers.
    energy=max(0.,1-abs(age)*(.84 if age<0 else .68))**1.18
    wobble=.24*side
    strokes=[]
    def swish(x,z0,z1,y0,y1,dip,width,gain,seed):
        u=np.linspace(0.,1.,23)
        fold=np.sin(np.pi*u)
        z=(1-u)*z0+u*z1+age*.37
        y=y0+(y1-y0)*u-dip*4*u*(1-u)+.1*age
        # Curve away into the distance at the trailing end. The geometry is occluded by the rig.
        x=x*(.52+.65*fold)+wobble*(u-.5)
        serrated=1+.21*np.sin(u*29+seed)+.14*np.cos(u*57+seed)
        half=.5*width*fold**.74*(1+(.48-u)*.75)*serrated*(.5+.5*energy)
        color=np.outer(energy*gain*fold**.27,[.83,.93,1.])
        pts=np.stack((x,y,z),axis=1)*scale+origin
        dv=np.outer(half*scale,[0.,1.,0.])
        a=np.column_stack([pts-dv,color])
        b=np.column_stack([pts+dv,color])
        strokes.extend([a[:-1],b[:-1],a[1:],b[:-1],b[1:],a[1:]])
    for i,d in enumerate([-1,1]):
        swish(1.73*d,-2.35,2.46,.29,.67+wobble,.81,.43,.94,i)
        swish(1.71*d,-1.71,2.81,.15,1.06+wobble,.85,.107,.85,i+1)
        swish(1.62*d,-2.70,1.71,.56,.21,.74,.068,.74,i+2)
        swish(1.40*d,-1.66,1.96,-.14,.48,.91,.149,.78,i+4)
        for j,(a,b) in enumerate([(-1.9,.46),(-.55,2.12)]):
            for k in range(4):
                y=-.71-.207*k-.105*j
                swish(d*1.11,a+.18*k,b-.045*k,y,y+.24*(1-2*j),.35,
                      .29 if k in (0,2) else .113,.77+.06*k,2*j+k)
        swish(d*.85,-2.47,2.54,-1.83,-1.47,.58,.146,.91,i+3)
        swish(d*.90,-1.63,2.05,-2.,-1.77,.43,.054,.73,i+5)
    return np.stack(strokes,axis=1).reshape(-1,6).astype('f4')
