"""Lightweight faceted props. Pivot at the palm with +X down the shaft."""
import numpy as np
from model import Shape
from math import pi,cos,sin
def weapon(style):
    s=Shape()
    # Midnight steel, indigo edge, bronze guard, cold mirror, leather, ivory, inset.
    palette=['1b162c','453d66','ecb45d','aab8df','352236','efedff','b8454a','f9e3ac','655a86']
    def lathe(nodes,shade,N=12,phase=0):
        loops=[]
        for x,w,*rest in nodes:
            d,y=(rest+[w,0])[:2] if not rest else (rest+[0])[:2]
            loops.append([[x,y+cos(i*2*pi/N+phase)*w,sin(i*2*pi/N+phase)*d]for i in range(N)])
        s.shell('Mesh',loops,shade,True)
    def line(a,b,r,c):
        s.strand('Mesh',[(x,y,0) for x,y in (a,b)],[r,r*.28],c,8,.7)
    if style=='saber':
        lathe([(-1.24,.05),(-1.11,.131),(-.96,.117),(-.94,.094),(.73,.108)],4)
        for i in range(11):
            x=-.85+i*.133
            lathe([(x,.102),(x+.045,.114),(x+.084,.103)],0,8)
        for x in (-1.04,.58,.72):lathe([(x,.12),(x+.042,.143),(x+.11,.12)],2)
        lathe([(.63,.27,.204),(.69,.39,.24),(.76,.4,.243),(.82,.27,.168)],lambda i,j:[2,0,7][i],10)
        for d in (-1,1):
            line((.71,d*.18),(.52,d*.63),.093,2)
            line((.69,d*.33),(.99,d*.42),.063,0)
        # Distinct cutting edge and dark fuller.
        blade=[]
        for x,w in [(.8,.16),(1.15,.197),(2.5,.191),(3.8,.183),(4.75,.163),(5.25,.126),(5.53,.073),(5.71,.003)]:
            y=.058*(max(0,x-2.1)**1.45)
            blade.append([[x,y+h*w,z*w] for h,z in [(1,0),(.7,.32),(-.18,.47),(-.25,.47),(-1,0),(-.25,-.47),(-.18,-.47),(.7,-.32)]])
        s.shell('Mesh',blade,lambda i,j:[8,1,2,5,5,2,1,8][j])
    elif style=='spear':
        lathe([(-5.33,.008),(-4.81,.153),(-4.44,.077),(3.64,.089),(4,.132)],lambda i,j:[3,2,4,2][i],10)
        for x in (-4.67,-4.25,-1.25,1.25,3.04,3.27,3.75):
            lathe([(x,.092),(x+.035,.143),(x+.11,.133),(x+.14,.088)],2,9)
        lathe([(-1.19,.086),(-1.12,.119),(1.14,.119),(1.22,.089)],0)
        lathe([(3.16,.09),(3.54,.22),(3.79,.39),(4,.331),(4.53,.243),(5.7,.005)],
              lambda i,j:[0,3,6,8,5,3,1,6][j],8)
        for d in (-1,1):
            line((3.79,.243*d),(4.37,.59*d),.15,0)
            line((4.29,.521*d),(5.13,.54*d),.11,2)
            line((3.71,.18*d),(3.06,.38*d),.119,2)
        lathe([(3.49,.01,.12),(3.81,.19,.201),(4.34,.013,.07)],6,6)
    else:raise ValueError('Unknown prop shape')
    v,f,c=s.parts['Mesh']
    return np.asarray(v),np.asarray(f),np.asarray(c),np.array([list(bytes.fromhex(x)) for x in palette])/255.
