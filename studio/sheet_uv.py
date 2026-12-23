"""Project original painted panels onto the donor's existing face and body UV loops."""
def project(panel, x, y, z, u, size):
    width,height=(1,1) if panel.get('normalized') else size
    if 'frontCenter' in panel:
        # A planar registration keeps the painted eye angle intact in straight-on orthographic view.
        cx,cy=panel['frontCenter']
        sx,sy=panel['span']
        px=cx+(x-.5)*sx
        py=cy+(.5-z)*sy
        if 'limits' in panel:
            left,top,right,bottom=panel['limits']
            px=max(left,min(px,right))
            py=max(top,min(py,bottom))
    else:
        left,top,right,bottom=panel['rect']
        px=left+u*(right-left)
        py=bottom+z*(top-bottom)
    if not (0<=px<=width and 0<=py<=height):
        raise ValueError('Sheet UV outside source')
    return px/width, 1-py/height
