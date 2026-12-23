"""Packed Blender guides for a reviewed turnaround. Run in a fresh background session.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/turnaround_board.py -- folder Board.blend

In Material Preview show one guide via the Outliner eye, select it, then use
Shift+Numpad7 to align to its local Z. The guide's custom properties record scale.
"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from turnaround import checked


def registration(name, view, front, height):
    """Return image axes, pixel origin at model mid-height, pixel pitch and its basis."""
    left, top, right, bottom = view['box']
    marks = view.get('landmarks', {})
    mid = ((left + right) / 2, (top + bottom) / 2)
    if view['yaw'] is None:
        # Overhead nose points down the page. Soles face the viewer with toes up.
        up = (0, 1 if name == 'top' else -1, 0)
        fm = front['landmarks']
        for key in ('shoulder', 'head'):
            a, b = key + 'L', key + 'R'
            if all(a in m and b in m and m[a][0] != m[b][0] for m in (fm, marks)):
                span = abs(fm[a][0] - fm[b][0]) * height / (fm['floor'][1] - fm['crown'][1])
                mid = tuple((x + y) / 2 for x, y in zip(marks[a], marks[b]))
                return (1, 0, 0), up, mid, span / abs(marks[a][0] - marks[b][0]), key + ' span'
        # No vertical baseline in a plan view. Keep the same framed width as front.
        pitch = height / (fm['floor'][1] - fm['crown'][1])
        pitch *= (front['box'][2] - front['box'][0]) / (right - left)
        return (1, 0, 0), up, mid, pitch, 'Estimated from front framing'

    angle = math.radians(view['yaw'])
    across = (math.cos(angle), -math.sin(angle), 0)
    x, y = marks['floor']
    h = y - marks['crown'][1]
    return across, (0, 0, 1), (x, y - h / 2), height / h, 'Floor and crown'


def sheet_material(image):
    mat = bpy.data.materials.new('Guide · ' + image.name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    mat.use_backface_culling = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    emit = nodes.new('ShaderNodeEmission')
    out = nodes.new('ShaderNodeOutputMaterial')
    tex.location.x, out.location.x = -320, 200
    mat.node_tree.links.new(tex.outputs['Color'], emit.inputs['Color'])
    mat.node_tree.links.new(emit.outputs[0], out.inputs['Surface'])
    return mat


def attach(folder, *, show_front=False):
    """Add render-hidden guides without changing the rig. Call the result before export."""
    folder = Path(folder).resolve()
    manifest, fit, hashes = checked(folder)
    views = manifest['views']
    height = float(fit['height'])
    collection = bpy.data.collections.new('Turnaround')
    bpy.context.scene.collection.children.link(collection)
    collection.hide_render = True
    collection['manifestSha256'] = hashes['manifest']
    collection['briefSha256'] = hashes['brief']
    owned = [collection]
    materials = {}

    def cleanup():
        if owned:
            bpy.data.batch_remove(ids=owned)
            owned.clear()
            bpy.context.view_layer.update()

    try:
        for name, view in views.items():
            path = (folder / view['image']).resolve()
            if path not in materials:
                image = bpy.data.images.load(str(path), check_existing=False)
                owned.append(image)
                image.pack()
                image.filepath_raw = '//Turnaround/' + path.relative_to(folder).as_posix()
                image.packed_files[0].filepath = image.filepath_raw
                mat = sheet_material(image)
                owned.append(mat)
                materials[path] = image, mat
            image, mat = materials[path]
            w, h = image.size
            l, t, r, b = view['box']
            if list(image.size) != manifest['pages'][view['image']]['size']:
                raise ValueError('Check registered page size for ' + name)
            across, up, (cx, cy), pitch, basis = registration(name, view, views['front'], height)
            normal = Vector(across).cross(Vector(up))
            corners = [(l, b), (r, b), (r, t), (l, t)]
            mesh = bpy.data.meshes.new('Guide · ' + name)
            owned.append(mesh)
            mesh.from_pydata([((x-cx)*pitch, (cy-y)*pitch, 0) for x, y in corners], [], [(0, 1, 2, 3)])
            uv = mesh.uv_layers.new()
            for loop, (x, y) in zip(uv.data, corners):
                loop.uv = (x/w, 1-y/h)
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(mesh.name, mesh)
            owned.append(obj)
            collection.objects.link(obj)
            obj.matrix_world = Matrix((across, up, normal)).transposed().to_4x4()
            obj.location = Vector((0, 0, height/2)) - normal * height * .75
            obj.lock_location = obj.lock_rotation = obj.lock_scale = (True, True, True)
            obj.hide_render = True
            obj['view'], obj['registration'], obj['studsPerPixel'] = name, basis, pitch
        bpy.context.view_layer.update()
        for obj in collection.objects:
            obj.hide_set(not (show_front and obj['view'] == 'front'))
    except Exception:
        cleanup()
        raise
    return cleanup


def main(folder, output):
    output = Path(output).resolve()
    if output.suffix.lower() != '.blend' or output.exists():
        raise ValueError('Choose a fresh .blend path')
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError('Start a fresh background session with --factory-startup')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    attach(folder, show_front=True)
    bpy.context.scene.view_settings.view_transform = 'Standard'
    front = bpy.data.objects['Guide · front']
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'MATERIAL'
            space.overlay.show_overlays = False
            region = space.region_3d
            region.view_rotation = front.matrix_world.to_quaternion()
            region.view_location = front.location
            region.view_distance = max(front.dimensions) * 1.6
            region.view_perspective = 'ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--')+1:])
