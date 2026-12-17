# DS-chan frowns and stares at the screen while the camera pushes in.
#
# Build from the Stare folder on the approved base model:
#   blender -b ../FaceSizeBridge/DS_Girl_FaceSizeBridge.blend --python src/animate.py
# Then render the saved scene (Blender must reload it so all shape-key drivers settle):
#   blender -b DS_Girl_Stare.blend -o //frames/Stare_ -a
#
# The action (24 fps, 108 frames, 4.5 s):
#   f1-12   reads the screen, one quick blink
#   f12-40  brows knit, eyes narrow, mouth tightens, head drops a little
#   f8-98   camera pushes in from a bust shot to a tight close-up (smoothstep)
#   f40-108 holds the tight stare while the body leans toward the screen
#
# Expressions are custom shape keys driven by four properties on the head control:
# 皱眉 (brows), 眯眼 (narrow lids), 眨眼 (blink), 抿嘴 (tight mouth). The single
# pair of brow strokes is drawn in front of the fringe (standard anime styling)
# so the frown reads through the bangs. The under-eye/cheek pigment is washed
# smooth to remove the base model's patchy eye-socket shading when lids move.
# The backdrop is GentleWave's Sea glass wall, rebuilt for this 16:9 camera.
import math
import sys
from math import pi, radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / 'FaceSizeBridge' / 'DS_Girl_FaceSizeBridge.blend'
target = base / 'DS_Girl_Stare.blend'
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Stare')
bpy.context.window.scene = sc
sc.render.engine = 'CYCLES'
sc.cycles.use_light_tree = False
sc.cycles.samples = 24
sc.cycles.preview_samples = 4
sc.cycles.max_bounces = 0
sc.cycles.transparent_max_bounces = 32
sc.cycles.filter_width = 1.35
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'Standard'
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = 100
sc.render.image_settings.color_mode = 'RGB'
sc.render.fps = 24
sc.sync_mode = 'FRAME_DROP'
sc.frame_start, sc.frame_end = 1, 108
sc.render.filepath = '//frames/Stare_'
sc.world = old.world.copy()
sc.world.name = 'Stare | daylight'
next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.77, .83, .82, 1)

SCALE = .0018
unit = SCALE * .233
origin = np.array([0., 0., 742 * SCALE + 766 * unit])
axes = np.array([unit, unit, -unit])
ZERO = np.array([0., 0., 957.])

def world(x, y, h):
    return origin + axes * np.stack(np.broadcast_arrays(x, y, h), axis=-1)

def W(q):
    return (np.asarray(q, dtype=float) + ZERO) * SCALE

def ease(t):
    x = np.clip(t, 0., 1.)
    return x * x * (3. - 2. * x)

def points(ob):
    m = ob.data
    def read(data):
        p = np.empty((len(data), 3), 'f')
        data.foreach_get('co', p.ravel())
        return p.astype(float)
    if m.shape_keys:
        basis = read(m.shape_keys.reference_key.data)
        co = basis.copy()
        for k in list(m.shape_keys.key_blocks)[1:]:
            co += (read(k.data) - basis) * k.value
    else:
        co = read(m.vertices)
    return (co + np.array(ob.location) - origin) / axes

def collection(n):
    c = bpy.data.collections.new(n)
    sc.collection.children.link(c)
    return c

def attach(ob, parent):
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()

controls = collection('00  |  动作控制')
def control(n, pos, parent=None):
    ob = bpy.data.objects.new(n, None)
    controls.objects.link(ob)
    ob.empty_display_type = 'CIRCLE'
    ob.empty_display_size = .036
    ob.location = pos
    if parent:
        attach(ob, parent)
    bpy.context.view_layer.update()
    return ob

body = control('01  |  呼吸 · 前倾', (0, 0, .925))
head = control('02  |  歪头 · 皱眉 · 盯', world(0, 0, 690), body)
hair = control('03  |  发尾跟随', world(0, 12, 458), head)
crest = control('04  |  呆毛回弹', world(1, -60, 154), head)
fins = {s: control('05  |  耳鳍 ' + str(s), world(s * 211, 6, 525), head) for s in (-1, 1)}
for name in ('皱眉', '眯眼', '眨眼', '抿嘴'):
    head[name] = 0.
    head.id_properties_ui(name).update(min=0., max=1., default=0., precision=3)

def drive(channel, attr, prop, expr='v'):
    d = channel.driver_add(attr).driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name = 'v'
    v.type = 'SINGLE_PROP'
    v.targets[0].id = head
    v.targets[0].data_path = '["' + prop + '"]'
    d.expression = expr

def morph(ob, p, new, prop, label=None, expr='v'):
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis', from_mix=False)
    k = ob.shape_key_add(name=label or prop, from_mix=False)
    b = np.empty(p.shape, dtype='f')
    k.relative_key.data.foreach_get('co', b.ravel())
    b += (new - p) * axes
    assert np.isfinite(b).all()
    k.data.foreach_set('co', b.ravel())
    drive(k, 'value', prop, expr)

# ------------------------------- camera --------------------------------
LENS = 85.
START_Y, START_Z = -2.30, 1.450
END_Y, END_Z = -1.300, 1.435
PUSH_START, PUSH_END = 8., 98.

cam = bpy.data.objects.new('Lens  |  Stare', bpy.data.cameras.new('Lens  |  Stare'))
controls.objects.link(cam)
sc.camera = cam
cam.rotation_euler = (pi / 2, 0, 0)
cam.location = (0., START_Y, START_Z)
cam.data.type = 'PERSP'
cam.data.lens = LENS
cam.data.sensor_fit = 'HORIZONTAL'
cam.data.sensor_width = 36.
cam.data.passepartout_alpha = 1.

# --------------------------- Sea glass wall -----------------------------
def bell(t):
    return np.exp(-t * t)

def paint(mesh, rgb):
    a = mesh.color_attributes.new(name='Pigment', type='BYTE_COLOR', domain='POINT')
    color = np.clip(rgb.reshape(-1, 3) / 255., 0., 1.)
    a.data.foreach_set('color_srgb', np.column_stack((color, np.ones(len(color)))).astype('f').ravel())
    mesh.color_attributes.active_color = a

def sea_glass():
    wall_y = 420. * SCALE
    distance = wall_y - START_Y
    half_w = distance * cam.data.sensor_width / (2. * cam.data.lens) / SCALE
    half_h = half_w * sc.render.resolution_y / sc.render.resolution_x
    hc = 957. - START_Z / SCALE
    # GentleWave's 4:3 window (x -338..330, h 17.1..392.9) mapped onto the
    # opening 16:9 frame; one equal scale keeps every bokeh circle round.
    zoom = 668. / (2. * half_w)
    margin_x, margin_h = 85., 65.
    nx = int(round((2. * half_w + 2. * margin_x) * zoom / 2.8))
    nh = int(round((2. * half_h + 2. * margin_h) * zoom / 2.8))
    xs = np.linspace(-half_w - margin_x, half_w + margin_x, nx)
    hs = np.linspace(hc - half_h - margin_h, hc + half_h + margin_h, nh)
    X, H = np.meshgrid(xs, hs)
    gx = X * zoom - 4.
    gh = (H - hc) * zoom + 205.
    base = np.clip(.3 - .43 * gx / 270. + .3 * gh / 414., 0., 1.)
    rgb = np.array([249., 242., 224.]) + base[..., None] * [-64., -24., -12.]
    def glow(c):
        nonlocal rgb
        rgb += (np.array([255., 252., 239.]) - rgb) * c[..., None]
    glow(.36 * bell((gx + 12) / 210) * bell((gh - 176) / 208))
    glow(.24 * bell((gx - .48 * gh + 260) / 29) + .13 * bell((gx - .48 * gh + 214) / 10))
    glow(.30 * bell((gx - .51 * gh - 82) / 53))
    for cx, ch, r, intensity in [
            (-211, 87, 30, .31), (-162, 50, 12, .26), (-248, 167, 19, .15),
            (-201, 293, 38, .22), (-137, 338, 13, .25), (-113, 313, 9, .2),
            (168, 115, 22, .44), (216, 189, 38, .29), (147, 160, 10, .37),
            (104, 30, 16, .22), (148, 315, 40, .35), (79, 344, 11, .28)]:
        glow(intensity * ease((r * 1.52 - np.hypot(gx - cx, gh - ch)) / (r * .92)))
    rgb = np.clip(rgb, 0., 255.)
    pos = W(np.stack((X, X * 0. + 420., -H), axis=-1))
    n, m = pos.shape[:2]
    ids = np.arange(n * m).reshape(n, m)[:-1, :-1].ravel()
    faces = np.stack((ids, ids + 1, ids + m + 1, ids + m), axis=-1)
    mesh = bpy.data.meshes.new('Light  |  Sea glass')
    mesh.from_pydata(pos.reshape(-1, 3).tolist(), [], faces.tolist())
    mesh.materials.append(bpy.data.materials['01   Face & neck'])
    paint(mesh, rgb)
    mesh.update()
    wall = bpy.data.objects.new('Light  |  Sea glass', mesh)
    controls.objects.link(wall)
    wall.hide_select = True
    wall.visible_shadow = False
    print('SEA GLASS', nx, 'x', nh, 'zoom', round(zoom, 4), flush=True)

sea_glass()

# --------------------------- character copy -----------------------------
actors = {}
for group in sorted(bpy.data.collections['DS  |  Character'].children, key=lambda g: g.name):
    idx = int(group.name[:2])
    dst = collection('Act  |  ' + group.name)
    for src in group.objects:
        name = src.name
        ob = src.copy()
        ob.name = 'Act  |  ' + name
        dst.objects.link(ob)
        actors[name] = ob
        if idx in (1, 2) or src.data.shape_keys:
            ob.data = src.data.copy()
            ob.data.name = 'Act  |  ' + name
        for mod in ob.modifiers:
            if mod.name.startswith('Ink |'):
                mod.thickness *= .81 if idx != 9 else .85
        if idx == 1:
            parent = body if name == 'Neck' else head
        elif idx == 2:
            parent = head
        elif idx == 3:
            parent = hair if name.startswith('Nape') else head
        elif idx == 4:
            parent = crest if name.startswith('Whorl') else head
        elif idx == 5:
            parent = fins[1 if ob.location.x > 0 else -1]
        elif idx in (6, 7, 8, 9):
            parent = body
        else:
            parent = None
        if parent:
            attach(ob, parent)

face = actors['Head | cheek planes & nose']
old_face_keys = bpy.data.objects['Head | cheek planes & nose'].data.shape_keys
new_face_keys = face.data.shape_keys
for ob in actors.values():
    keys = ob.data.shape_keys
    if keys and keys.animation_data:
        for curve in keys.animation_data.drivers:
            for var in curve.driver.variables:
                for t in var.targets:
                    if t.id == old_face_keys:
                        t.id = new_face_keys
bpy.context.view_layer.update()

# Smoothly seat the neck under the turning head.
neck = actors['Neck']
vg = neck.vertex_groups.new(name='颈部过渡')
for i, h in enumerate(points(neck)[:, 2]):
    vg.add([i], float(ease((807. - h) / 146.)), 'REPLACE')
hook = neck.modifiers.new('颈部随动', 'HOOK')
hook.object = head
hook.vertex_group = vg.name
hook.matrix_inverse = head.matrix_world.inverted() @ neck.matrix_world
neck.modifiers.move(len(neck.modifiers) - 1, 0)

# Face surface lookup used to seat lid/brow/mouth strokes.
fp = points(face)
rings = fp.reshape(340, 320, 3)[:, :81]
def skin(x, h):
    x, h = np.broadcast_arrays(np.abs(x), h)
    t = np.clip((h - 154) * (339 / 609), 0, 338.9999)
    i = t.astype(int)
    def row(j):
        a = rings[j]
        k = np.clip(np.sum(a[..., 0] <= x[..., None], axis=-1) - 1, 0, 79)
        f = (x - rings[j, k, 0]) / np.maximum(rings[j, k + 1, 0] - rings[j, k, 0], .00001)
        return rings[j, k, 1] + f * (rings[j, k + 1, 1] - rings[j, k, 1])
    return row(i) * (1 - (t - i)) + row(i + 1) * (t - i)

# The base face carries painted eye-socket and cheek shading that turns into
# blotches when the lids move. Replace it with a smooth skin wash, as in the
# other acting scenes (GentleWave / LaughPoint).
def clean_complexion():
    x, y, h = fp.T
    r = np.abs(x)
    attr = face.data.color_attributes['Pigment']
    rgba = np.empty((len(fp), 4), 'f')
    attr.data.foreach_get('color_srgb', rgba.ravel())
    mask = (ease((r - 14) / 26) * ease((194 - r) / 22) * ease((h - 412) / 56)
            * ease((612 - h) / 32) * ease((-y - 34) / 55))
    warm = np.exp(-((h - 604) / 39) ** 2 - ((r - 108) / 70) ** 2)
    shadow = np.exp(-((h - 512) / 24) ** 2 - ((r - 107) / 70) ** 2)
    wash = (np.array([242., 216., 204.]) + warm[:, None] * [-4., -28., -29.]
            + shadow[:, None] * [-6., -12., -12.])
    rgba[:, :3] += (wash / 255. - rgba[:, :3]) * mask[:, None]
    attr.data.foreach_set('color_srgb', rgba.ravel())

clean_complexion()

# ------------------------------ eyelids ----------------------------------
def arc(r, blink=False):
    t = (r - 109) / 65.
    return 560. - 5.5 * t * t if blink else 541.5 + 17. * t * t - 1.8 * t

def eyelids(ob, p, prop, blink):
    x, y, h = p.T
    top = np.tile(h[:156], 90)
    bottom = np.tile(h[-156:], 90)
    y0 = skin(x, h)
    meet = arc(np.abs(x), blink)
    for j in range(1, 11):
        t = j / 10.
        a = top + (meet - top) * t + 8 * t * (1 - t)
        b = bottom + (meet - bottom) * t - 3 * t * (1 - t)
        edge = np.minimum(h - a, b - h)
        q = p.copy()
        q[:, 1] += ease((2.1 - edge) / 4.2) * (y0 - y + 4.5)
        if j == 10:
            q[:, 1] = y0 + 4.5
        morph(ob, p, q, prop, prop + ' %02d' % j, 'max(0,1-abs(10*v-%d))' % j)

def stroke(ob, n, blink=False):
    if n.startswith(('Brow', 'Flush', 'Mouth', 'Nose')):
        return
    prop = '眨眼' if blink else '眯眼'
    p = points(ob)
    if n.startswith('Eye |'):
        eyelids(ob, p, prop, blink)
        return
    rings = p.reshape(60, 12, 3)
    mid = rings.mean(axis=1)
    off = rings - mid[:, None, :]
    u = np.linspace(0, 1, 60)
    s = np.sign(mid[:, 0].mean())
    x, y, h = mid.T
    r = np.abs(x)
    w = 1.
    if n.startswith('Lid fold'):
        xx = x
        hh = arc(r, blink) - 18 + 3 * (u - .5) - (11 if blink else 4) * np.sin(np.pi * u)
        depth = 2.1
        w = .84
    elif n.startswith('Upper lashes'):
        rr = np.interp(u, np.arange(8) / 7, [43, 59, 93, 127, 150, 163, 171, 178])
        xx = s * rr
        hh = arc(rr, blink) - .8 - 6 * ease((u - .87) / .13)
        depth = 9 - 3 * u
        w = 1.17 if blink else 1.15
    elif n.startswith('Lower lashes'):
        xx = x
        hh = arc(r, blink) - 1.25
        depth = 5.
        w = .56
    elif n.startswith('Silk lash'):
        xx = s * (r - 4 - 5 * u)
        hh = arc(np.abs(xx), blink) - (9 if blink else 17) * u
        depth = 12.
        w = 1.04
    elif n.startswith('Wing'):
        xx = s * (148 + 31 * u)
        hh = arc(np.abs(xx), blink) - 17 * u
        depth = 8.
        w = .88
    elif n.startswith('Lash flick'):
        xx = s * (155 + 26 * u)
        hh = arc(np.abs(xx), blink) - 9 * u
        depth = 8.
        w = .82
    elif n.startswith('Lash | curl'):
        xx = x
        hh = arc(r, blink) - 1 - (11 if blink else 15) * u
        depth = 8 + 8 * u
        w = .7
    else:
        raise RuntimeError(n)
    q = np.stack((xx, skin(xx, hh) - depth, hh), axis=-1)
    shape = (q[:, None, :] + off * np.asarray(w).reshape(-1, 1, 1)).reshape(-1, 3)
    morph(ob, p, shape, prop)

for src in bpy.data.collections['02   Eyes & expression'].objects:
    stroke(actors[src.name], src.name, False)
    stroke(actors[src.name], src.name, True)

# ------------------------- brows and closed mouth ------------------------
def brow_frown(ob):
    p = points(ob)
    rings = p.reshape(60, 12, 3)
    mid = rings.mean(axis=1)
    off = rings - mid[:, None, :]
    u = np.linspace(0, 1, 60)
    s = np.sign(mid[:, 0].mean())
    x, y, h = mid.T
    depth0 = y - skin(x, h)
    # Inner ends dive toward the nose, outer ends lift: a tight frown.
    th = np.interp(u, [0, .15, .31, .51, .69, .85, 1.0], [482, 468, 456, 449, 446, 446, 449])
    th = th + (1.2 * (1 - u) ** 1.5 if s > 0 else 0.)
    xx = x - s * 5.0 * (1 - u) ** 1.5
    q = np.stack((xx, skin(xx, th) + depth0, th), axis=-1)
    weight = 1.0 + .42 * (1 - u) ** 1.2
    shape = (q[:, None, :] + off * weight[:, None, None]).reshape(-1, 3)
    morph(ob, p, shape, '皱眉', '皱眉')

def mouth_tight(ob):
    p = points(ob)
    rings = p.reshape(60, 12, 3)
    mid = rings.mean(axis=1)
    off = rings - mid[:, None, :]
    u = np.linspace(0, 1, 60)
    t = u * 2 - 1
    x, y, h = mid.T
    depth0 = y - skin(x, h)
    xx = x * .91
    hh = h + 5.0 * np.abs(t) ** 1.7 + .6 * np.exp(-(t / .45) ** 2)
    q = np.stack((xx, skin(xx, hh) + depth0, hh), axis=-1)
    shape = (q[:, None, :] + off * 1.1).reshape(-1, 3)
    morph(ob, p, shape, '抿嘴', '抿嘴')

for n in ('Brow', 'Brow.001'):
    brow_frown(actors[n])
mouth_tight(actors['Mouth'])

bpy.context.view_layer.update()

# Only one pair of brows exists. Sit it just in front of the fringe, as anime
# brows are normally drawn over the bangs, so the frown is not hidden by hair.
for n in ('Brow', 'Brow.001'):
    actors[n].location.y -= .050
bpy.context.view_layer.update()

# ------------------------------ animation -------------------------------
def rot(ctrl, keys):
    for f, rx, ry, rz in keys:
        ctrl.rotation_euler = (radians(rx), radians(ry), radians(rz))
        ctrl.keyframe_insert('rotation_euler', frame=f, group='旋转')

def loc(ctrl, keys, start):
    for f, x, y, z in keys:
        ctrl.location = Vector((start[0] + x, start[1] + y, start[2] + z))
        ctrl.keyframe_insert('location', frame=f, group='位置')

def prop(name, keys):
    for f, v in keys:
        head[name] = float(v)
        head.keyframe_insert(data_path='["' + name + '"]', frame=f, group='表情')

# 1) Anticipation, then a small lean toward the screen.
rot(body, [(1, 0, 0, 0), (9, -.1, 0, .05), (20, .4, .08, -.12), (34, 1.1, .16, -.3),
           (50, 1.5, .18, -.38), (66, 1.35, .16, -.32), (84, 1.55, .15, -.35),
           (96, 1.4, .14, -.3), (108, 1.45, .15, -.32)])
rot(head, [(1, 0, 0, 0), (7, -.6, .3, .8), (14, -.2, .2, .9), (22, .9, -.4, -.4),
           (32, 2., -.9, -1.8), (44, 2.6, -1., -2.5), (56, 2.1, -.7, -2.2),
           (70, 2.5, -.85, -2.4), (84, 2.8, -.8, -2.0), (96, 2.6, -.75, -2.1),
           (108, 2.75, -.78, -2.15)])
rot(hair, [(1, 0, 0, 0), (16, 0, .3, .2), (26, .2, -.8, -.5), (38, -.2, -1.6, -.8),
           (50, .15, -1.1, -.4), (62, -.1, -1.5, -.55), (76, .08, -1.2, -.4),
           (90, -.05, -1.35, -.45), (108, 0, -1.3, -.4)])
rot(crest, [(1, 0, 0, 0), (18, 0, 0, 0), (25, 1.8, -2.6, .9), (33, -2., 2., -.8),
            (41, 1.1, -1.1, .45), (50, -.6, .7, -.25), (60, .3, -.35, .1),
            (72, 0, 0, 0), (84, .25, -.2, .05), (94, -.1, .1, 0), (108, 0, 0, 0)])
for side, fin in fins.items():
    rot(fin, [(1, 0, 0, 0), (15, 0, 0, 0), (20, 0, 1.8 * side, .4),
              (24, 0, -1.3 * side, -.3), (28, 0, .6 * side, .15), (34, 0, 0, 0),
              (60, 0, .9 * side, .15), (65, 0, -.6 * side, -.1), (70, 0, 0, 0),
              (88, 0, .45 * side, 0), (93, 0, -.25 * side, 0), (98, 0, 0, 0), (108, 0, 0, 0)])
loc(body, [(1, 0, 0, 0), (12, 0, 0, 0), (24, 0, -.004, -.001), (40, 0, -.011, -.003),
           (58, 0, -.016, -.004), (76, 0, -.018, -.003), (90, 0, -.015, -.003),
           (108, 0, -.016, -.003)], (0., 0., .925))

# 2) Face: a blink, then the frown and narrowing stare.
prop('眨眼', [(1, 0), (3, 0), (4, 1), (5, 1), (7, 0), (108, 0)])
prop('皱眉', [(1, 0), (7, 0), (13, .12), (20, .5), (30, .86), (40, .98), (52, 1.),
             (70, .97), (82, 1.), (94, 1.), (108, 1.)])
prop('眯眼', [(1, 0), (8, 0), (14, .06), (22, .22), (34, .38), (48, .50),
             (62, .57), (78, .61), (92, .63), (108, .64)])
prop('抿嘴', [(1, 0), (8, 0), (14, .15), (22, .55), (32, .9), (42, 1.),
             (66, .97), (80, 1.), (108, 1.)])

# 3) Camera: a smooth dolly-in, then a held close-up.
def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3. - 2. * x)

for f in range(1, 109):
    p = smooth((f - PUSH_START) / (PUSH_END - PUSH_START))
    cam.location = (0., START_Y + (END_Y - START_Y) * p, START_Z + (END_Z - START_Z) * p)
    cam.keyframe_insert('location', frame=f, group='推镜')

# Give every action a clear name and forgiving interpolation.
for ob in (body, head, hair, crest, *fins.values(), cam):
    if ob.animation_data and ob.animation_data.action:
        ob.animation_data.action.name = ob.name
for act in bpy.data.actions:
    is_cam = act.name.startswith('Lens')
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            if is_cam:
                kp.interpolation = 'LINEAR'
            else:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

for f, title in [(1, '看屏幕'), (5, '眨眼'), (13, '察觉'), (24, '皱眉'), (40, '前倾'),
                 (62, '紧盯'), (82, '特写'), (98, '停稳'), (108, '盯——')]:
    sc.timeline_markers.new(title, frame=f)

# ------------------------------ viewport --------------------------------
sc.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        sp = area.spaces.active
        sp.camera = cam
        sp.region_3d.view_perspective = 'CAMERA'
        aspect = max(1., area.width / max(1, area.height))
        sp.region_3d.view_camera_zoom = 50 * (2 * math.sqrt(.88 * min(1., (16 / 9) / aspect)) - math.sqrt(2))
        sp.region_3d.view_camera_offset = (0., 0.)
        sp.region_3d.view_location = world(0, -60, 530)
        sp.region_3d.view_distance = .8
        sp.overlay.show_overlays = False
        sp.shading.type = 'SOLID'
        sp.shading.light = 'FLAT'
        sp.shading.color_type = 'VERTEX'
        sp.shading.background_type = 'VIEWPORT'
        sp.shading.background_color = (.61, .76, .75)
    elif area.type == 'PROPERTIES':
        area.spaces.active.context = 'OBJECT'
for ob in bpy.context.selected_objects:
    ob.select_set(False)
head.select_set(True)
bpy.context.view_layer.objects.active = head
bpy.context.view_layer.update()
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.compression = 20

if target.exists():
    raise FileExistsError(target)
sc.frame_set(100)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, relative_remap=False, copy=True)
print('SAVED', target, flush=True)
