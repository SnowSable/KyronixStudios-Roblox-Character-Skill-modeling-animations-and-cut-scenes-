"""Optional ink hulls for painted actors. Keep separate from the actual hair mesh."""
import bpy,bmesh
def cull_in_cycles(material):
    # Cycles ignores viewport face culling. Use a transparent back in saved renders.
    nt=material.node_tree
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    socket=out.inputs['Surface']
    source=socket.links[0].from_socket
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(400,0)
    transparent=nt.nodes.new('ShaderNodeBsdfTransparent')
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    back=nt.nodes.new('ShaderNodeMath')
    back.operation='SUBTRACT'
    ray=nt.nodes.new('ShaderNodeLightPath')
    nt.links.new(ray.outputs['Is Camera Ray'],back.inputs[0])
    nt.links.new(geo.outputs['Backfacing'],back.inputs[1])
    nt.links.new(back.outputs[0],mix.inputs[0])
    nt.links.new(source,mix.inputs[2])
    nt.links.new(transparent.outputs[0],mix.inputs[1])
    nt.links.new(mix.outputs[0],socket)
    return source,socket
def outline(objects,spec,make,material):
    tint=spec['color']
    mat=material(tint)
    mat.use_backface_culling=True
    mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=0
    targets=spec['widths']
    if set(targets)-{o.name for o in objects}:raise ValueError('Missing ink target')
    for o in list(objects):
        if o.name not in targets:continue
        size=targets[o.name]
        if not 0 < size <= .05:raise ValueError('Check ink width in studs')
        verts=[tuple(v.co+v.normal*size) for v in o.data.vertices]
        hull=make('Ink '+o.name,o['joint'],verts,[list(p.vertices) for p in o.data.polygons],tint)
        b=bmesh.new()
        b.from_mesh(hull.data)
        bmesh.ops.reverse_faces(b,faces=list(b.faces))
        b.to_mesh(hull.data)
        b.free()
        hull['inkHull']=True
        hull.visible_shadow=False
    return mat
