"""Inspect fitted layers and screen texture density on the evaluated pose in Blender."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replica_model import cli, texel_ratio


def camera_geometry(scene, camera, deps):
    if camera.type != 'CAMERA' or camera.data.type not in {'PERSP', 'ORTHO'}:
        raise ValueError('Use a perspective or orthographic camera')
    r = scene.render
    w, h = (int(a * r.resolution_percentage / 100) for a in (r.resolution_x, r.resolution_y))
    if min(w, h) < 1 or r.use_border:
        raise ValueError('Use an uncropped camera at output resolution')
    proj = camera.calc_matrix_camera(deps, x=w, y=h, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    clip = np.asarray(proj @ camera.matrix_world.normalized().inverted(), float)
    m = np.array([w/2*(clip[3]+clip[0]), h/2*(clip[3]-clip[1]), clip[3]])
    inverse = np.linalg.inv(clip)

    def ray(uv):
        x, y = map(float, uv)
        if not (0 <= x < w and 0 <= y < h):
            raise ValueError('Mark a point in the full image')
        def unproject(z):
            p = inverse @ [2*x/w-1, 1-2*y/h, z, 1]
            return Vector(p[:3] / p[3])
        start = unproject(-1.)
        step = unproject(1.) - start
        return start, step.normalized(), step.length

    return m, ray, [w, h]


def density(surface, hit, m, image):
    tree, mesh, vertices = surface
    xyz, _, index, _ = hit
    triangle = mesh.loop_triangles[index]
    material = mesh.materials[triangle.material_index] if triangle.material_index < len(mesh.materials) else None
    if not material or not material.node_tree:
        raise ValueError('No texture graph')
    nodes = [n for n in material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image
             and (not image or n.image.name == image) and any(pin.is_linked for pin in n.outputs)]
    if len(nodes) != 1:
        raise ValueError('Name one linked image for this material')
    node = nodes[0]
    if node.projection != 'FLAT' or node.image.source not in ('FILE', 'GENERATED'):
        raise ValueError('Inspect nonstandard image mapping manually')
    layer = next((layer for layer in mesh.uv_layers if layer.active_render), None)
    links = node.inputs['Vector'].links
    if links:
        link = links[0]
        if link.from_node.type == 'UVMAP':
            if link.from_node.uv_map:
                layer = mesh.uv_layers.get(link.from_node.uv_map)
        elif link.from_node.type != 'TEX_COORD' or link.from_socket.name != 'UV':
            raise ValueError('Inspect transformed UVs manually')
    if not layer:
        raise ValueError('No render UV layer')
    uv = [layer.data[i].uv[:] for i in triangle.loops]
    pts = [vertices[i][:] for i in triangle.vertices]
    result = texel_ratio(m, pts, uv, node.image.size[:], xyz[:])
    return dict(result, material=material.name, image=node.image.name, size=node.image.size[:])


def shot(scene, spec):
    frame = spec['frame']
    if type(frame) is not int or not scene.frame_start <= frame <= scene.frame_end:
        raise ValueError('Use a frame on the saved timeline')
    scene.frame_set(frame)
    deps = bpy.context.evaluated_depsgraph_get()
    cam = scene.objects[spec['camera']] if 'camera' in spec else scene.camera
    if cam is None:
        raise ValueError('Set the shot camera')
    m, ray, size = camera_geometry(scene, cam.evaluated_get(deps), deps)
    surfaces = {}
    samples = {}

    def surface(name):
        if name not in surfaces:
            obj = scene.objects[name].evaluated_get(deps)
            if obj.type != 'MESH' or obj.hide_render:
                raise ValueError('Select a renderable mesh for ' + name)
            mesh = obj.data
            mesh.calc_loop_triangles()
            xyz = [obj.matrix_world @ v.co for v in mesh.vertices]
            if not mesh.loop_triangles:
                raise ValueError('Empty mesh ' + name)
            faces = [tuple(t.vertices) for t in mesh.loop_triangles]
            surfaces[name] = BVHTree.FromPolygons(xyz, faces, all_triangles=True), mesh, xyz
        return surfaces[name]

    for name, mark in spec.get('samples', {}).items():
        front = mark['front']
        behind = mark.get('behind')
        if behind == front:
            raise ValueError('The two layers must be separate meshes')
        sight = ray(mark['pixel'])
        hit = surface(front)[0].ray_cast(*sight)
        flags = []
        samples[name] = dict(pixel=mark['pixel'], front=front, flags=flags)
        if hit[0] is None:
            flags.append('front missed')
            continue
        samples[name]['world'] = list(hit[0])
        if behind:
            other = surface(behind)[0].ray_cast(*sight)
            samples[name]['behind'] = behind
            low, high = map(float, mark.get('gap', [0, float('inf')]))
            if not 0 <= low < high:
                raise ValueError('Expected minimum and maximum layer spacing')
            if other[0] is None:
                flags.append('back missed')
            else:
                dist = other[3] - hit[3]
                samples[name]['rayGap'] = dist
                if dist <= 0:
                    flags.append('reversed or coincident layers')
                elif dist < low or dist > high:
                    flags.append('gap outside tolerance')
        if 'minTexels' in mark:
            if not 0 < mark['minTexels'] < np.inf:
                raise ValueError('Set a positive texture threshold')
            try:
                detail = density(surface(front), hit, m, mark.get('image'))
                samples[name]['texels'] = detail
                if detail['weak'] < mark['minTexels']:
                    flags.append('undersampled texture')
            except ValueError as error:
                flags.append(str(error))
        elif not behind:
            raise ValueError('Choose a second layer or a density threshold')
    return dict(frame=frame, camera=cam.name, size=size, matrix=m.tolist(), samples=samples)


def inspect(plan, base):
    scene = bpy.context.scene
    initial = (scene.frame_current, scene.frame_subframe)
    try:
        shots = {name: shot(scene, spec) for name, spec in plan['shots'].items()}
    finally:
        scene.frame_set(initial[0], subframe=initial[1])
    if not shots:
        raise ValueError('Add at least one view')
    flags = [name + ' / ' + point + ' / ' + flag for name, view in shots.items()
             for point, sample in view['samples'].items() for flag in sample['flags']]
    return dict(shots=shots, flags=flags, manualReview=True)


if __name__ == '__main__':
    sys.argv = [sys.argv[0], *sys.argv[sys.argv.index('--')+1:]]
    cli(inspect)
