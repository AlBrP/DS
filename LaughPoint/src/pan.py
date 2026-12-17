"""Animated "盘" stickers + GentleWave Sea glass backdrop for Laugh Point.

Run in Blender 4.x from the LaughPoint folder, keeping the base file untouched:

    blender -b DS_Girl_LaughPoint.blend --python src/pan.py -- DS_Girl_LaughPoint_Pan.blend

Design
------
Five DeepSeek-blue stickers (#4D6BFE, the colour of the DeepSeek logo) with a
warm white keyline. Two large anchors and two smaller companions frame the
head and shoulders; a small fifth sticker joins for the "laughing to tears"
beat. They appear one by one once the giggle starts (f19), breathe with every
laugh impulse (scale, 3-4 Hz at 24 fps), rock left/right around their own
centres, and bob outward a few pixels on each burst. They are driven by the
same shake() function as the body, hair, fin and tear motion, with a 1-2 frame
delay and their own phases. All five shrink and fade during "catch your
breath" (f128-143) so the final frame is clean.

The stickers live on a camera-parented plane 0.5 m in front of the lens, so
they are ordinary scene objects (Cycles emission + transparency) rather than
a post-process. The whole layer is in the collection "盘  |  笑点浮字".

The pearl-grey backdrop is replaced by the mint/cream "Sea glass" wall from
GentleWave (same formula, same vertex-colour emission material). GentleWave is
4:3, so its 16:9 window is the same 4:3 field widened by 84 design units on
both sides: the wash, light shafts and bokeh circles keep their GentleWave
positions and proportions, and the circles stay round.
"""
import math
import sys
from math import cos, exp, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

base = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
target = Path(args[0]).resolve() if args else base / 'DS_Girl_LaughPoint_Pan.blend'
scene = bpy.data.scenes['DS  00  |  Laugh Point']
bpy.context.window.scene = scene
assert scene.camera and scene.camera.name == 'Lens  |  Laugh'
cam = scene.camera

# ---------------------------------------------------------------------------
# Look
# ---------------------------------------------------------------------------
PLANE = 0.5                                   # metres in front of the lens
PX = PLANE * cam.data.sensor_width / cam.data.lens / scene.render.resolution_x
BLUE = (77, 107, 254)                         # DeepSeek logo blue  #4D6BFE
WHITE = (251, 247, 239)                       # warm paper white keyline
FONT_PATH = next((p for p in ('/mnt/c/Windows/Fonts/STHUPO.TTF',
                              'C:/Windows/Fonts/STHUPO.TTF') if Path(p).exists()), None)
assert FONT_PATH, 'STHUPO.TTF (华文琥珀) is needed for the 盘 stickers'
font = bpy.data.fonts.load(FONT_PATH)
try:
    font.pack()
except Exception as error:                    # keep the blend usable even if packing is unsupported
    print('PAN font pack skipped:', error)

# ---------------------------------------------------------------------------
# Motion helpers. shake() is copied from animate.py so the stickers ride the
# same six laugh impulses as the body, hair and fins.
# ---------------------------------------------------------------------------
def ease(v):
    x = min(1.0, max(0.0, v))
    return x * x * (3.0 - 2.0 * x)

def shake(f):
    return sum(amp * exp(-((f - t) / span) ** 2) * sin((f - t) * 2 * pi / period)
               for t, span, period, amp in
               ((20, 6, 7.4, .25), (49, 16, 7.2, 1.), (72, 9, 8., .7),
                (97, 11, 6.6, 1.), (116, 11, 7.6, .84), (134, 7, 8., .36)))

def spring(t):
    """Elastic pop-in: 0 -> 121% -> settled around 100% in ten frames."""
    if t <= 0:
        return 0.0
    x = t / 9.0
    if x >= 1.3:
        return 1.0
    return 1.0 - exp(-4.6 * x) * cos(9.2 * x)

def clamp(v, lo=0.0, hi=1.0):
    return min(hi, max(lo, v))

# key, label, centre x/y (1920x1080 px), filled height px, tilt deg, pop frame,
# exit frame + length, pulse amp/lag, rock deg/lag, push px, float amp/period,
# keyline px, entry kick sign.
STICKERS = [
    ('A', '左上 · 大', 336, 268, 168, -8.0, 19, 131, 11, .20, 0.90, 4.6, 1.10, 11, 4.5, 46, 6.0, -1),
    ('B', '右上 · 大', 1518, 328, 172, 7.0, 24, 133, 11, .21, 1.25, 4.4, 1.40, 12, 5.0, 52, 6.0, 1),
    ('C', '左下', 250, 752, 112, -6.0, 31, 128, 10, .16, 1.55, 5.3, 1.70, 8, 4.0, 40, 5.0, -1),
    ('D', '右下', 1600, 770, 118, 8.0, 39, 130, 10, .17, 1.85, 5.0, 2.00, 9, 4.0, 44, 5.0, 1),
    ('E', '右上小 · 笑出泪', 1436, 136, 74, 4.0, 95, 129, 9, .22, 2.05, 6.0, 2.20, 6, 3.0, 36, 3.5, 1),
]
PHASE = {'A': 0.4, 'B': 1.9, 'C': 3.1, 'D': 4.4, 'E': 5.2}
HUB = (915.0, 360.0)                           # roughly her head, for outward pushes

def linear(value):
    c = value / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

# ---------------------------------------------------------------------------
# Backdrop: GentleWave's "Light | Sea glass" rebuilt for Laugh Point's 16:9
# perspective camera. Colours are the same sRGB vertex colours as GentleWave.
# ---------------------------------------------------------------------------
SCALE = 0.0018
ZERO = np.array([0.0, 0.0, 957.0])

def W(q):
    return (np.asarray(q, dtype=float) + ZERO) * SCALE

def sea_glass():
    old = bpy.data.objects.get('Light  |  Pearl grey')
    if old is not None:
        old_mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)
    previous = bpy.data.objects.get('Light  |  Sea glass')
    if previous is not None:
        previous_mesh = previous.data
        bpy.data.objects.remove(previous, do_unlink=True)
        if previous_mesh.users == 0:
            bpy.data.meshes.remove(previous_mesh)
    # Visible rectangle of the backdrop plane (y = 420 drawing units).
    wall_y = 420.0 * SCALE
    distance = wall_y - cam.location.y
    half_w = distance * cam.data.sensor_width / (2.0 * cam.data.lens)
    half_h = half_w * scene.render.resolution_y / scene.render.resolution_x
    half_w /= SCALE
    half_h /= SCALE
    xw = cam.location.x / SCALE
    hc = 957.0 - cam.location.z / SCALE
    # GentleWave's 4:3 background viewed x in [-254.5, 246.5], h in [17, 393].
    # Stretch that rectangle to the 16:9 frame and add 84 units of the same
    # procedural canvas on both sides. Keep one scale for x and h so all
    # bokeh circles remain circular.
    zoom = 668.0 / (2.0 * half_w)
    margin_x, margin_h = 110.0, 95.0
    nx, nh = 293, 183
    xs = np.linspace(xw - half_w - margin_x, xw + half_w + margin_x, nx)
    hs = np.linspace(hc - half_h - margin_h, hc + half_h + margin_h, nh)
    X, H = np.meshgrid(xs, hs)
    gx = X * zoom - 4.0                      # GentleWave design coordinates
    gh = (H - hc) * zoom + 205.0
    base = np.clip(.3 - .43 * gx / 270.0 + .3 * gh / 414.0, 0.0, 1.0)
    rgb = np.array([249., 242., 224.]) + base[..., None] * [-64., -24., -12.]

    def bell(t):
        return np.exp(-t * t)

    def ease_np(v):
        t = np.clip(v, 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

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
        glow(intensity * ease_np((r * 1.52 - np.hypot(gx - cx, gh - ch)) / (r * .92)))
    rgb = np.clip(rgb, 0.0, 255.0)
    pos = W(np.stack((X, X * 0.0 + 420.0, -H), axis=-1))
    n, m = pos.shape[:2]
    ids = np.arange(n * m).reshape(n, m)[:-1, :-1].ravel()
    faces = np.stack((ids, ids + 1, ids + m + 1, ids + m), axis=-1)
    mesh = bpy.data.meshes.new('Light  |  Sea glass')
    mesh.from_pydata(pos.reshape(-1, 3).tolist(), [], faces.tolist())
    mesh.materials.append(bpy.data.materials['01   Face & neck'])
    attr = mesh.color_attributes.new(name='Pigment', type='BYTE_COLOR', domain='POINT')
    color = rgb.reshape(-1, 3)
    attr.data.foreach_set('color_srgb', np.column_stack(
        (np.clip(color / 255.0, 0.0, 1.0), np.ones(len(color)))).astype('f').ravel())
    mesh.color_attributes.active_color = attr
    mesh.update()
    wall = bpy.data.objects.new('Light  |  Sea glass', mesh)
    bpy.data.collections['00  |  动作控制'].objects.link(wall)
    wall.hide_select = True
    wall.visible_shadow = False
    print('SEA GLASS backdrop', nx, 'x', nh, 'design x',
          round(xw * zoom - 4 - half_w * zoom, 1), '..', round(xw * zoom - 4 + half_w * zoom, 1),
          'h', round(205 - half_h * zoom, 1), '..', round(205 + half_h * zoom, 1))
    return wall

sea_glass()

def sticker_material(name, srgb):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    out.location = (260, 0)
    emit = tree.nodes.new('ShaderNodeEmission')
    emit.location = (-220, 90)
    emit.inputs['Color'].default_value = (*[linear(v) for v in srgb], 1.0)
    emit.inputs['Strength'].default_value = 1.0
    transparent = tree.nodes.new('ShaderNodeBsdfTransparent')
    transparent.location = (-220, -90)
    mix = tree.nodes.new('ShaderNodeMixShader')
    mix.location = (20, 0)
    opacity = tree.nodes.new('ShaderNodeValue')
    opacity.location = (-470, 0)
    opacity.name = '不透明度'
    opacity.label = '不透明度'
    opacity.outputs[0].default_value = 1.0
    tree.links.new(opacity.outputs[0], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(emit.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs['Surface'])
    mat.use_backface_culling = False
    mat.blend_method = 'BLEND'
    if hasattr(mat, 'shadow_method'):
        mat.shadow_method = 'NONE'
    mat.diffuse_color = (*[linear(v) for v in srgb], 1.0)
    return mat, opacity.outputs[0]

collection = bpy.data.collections.new('盘  |  笑点浮字')
scene.collection.children.link(collection)
canvas = bpy.data.objects.new('盘 | 画布 · 镜头前 0.5 m', None)
collection.objects.link(canvas)
canvas.empty_display_type = 'PLAIN_AXES'
canvas.empty_display_size = 0.015
canvas.parent = cam
canvas.matrix_parent_inverse = Matrix.Identity(4)
canvas.location = (0.0, 0.0, 0.0)

# Measure the STHUPO glyph once so heights are specified in real screen pixels.
probe_curve = bpy.data.curves.new('盘 | 量测', 'FONT')
probe_curve.body = '盘'
probe_curve.font = font
probe_curve.size = 1.0
probe_curve.align_x = 'CENTER'
probe_curve.align_y = 'CENTER'
probe = bpy.data.objects.new('盘 | 量测', probe_curve)
collection.objects.link(probe)
bpy.context.view_layer.update()
corners = [Vector(c) for c in probe.bound_box]
glyph_center = Vector(((min(c.x for c in corners) + max(c.x for c in corners)) / 2.0,
                       (min(c.y for c in corners) + max(c.y for c in corners)) / 2.0, 0.0))
glyph_height = max(c.y for c in corners) - min(c.y for c in corners)
bpy.data.objects.remove(probe, do_unlink=True)
bpy.data.curves.remove(probe_curve)

def make_layer(name, parent, material, scale, z_offset):
    curve = bpy.data.curves.new(name + ' · 字形', 'FONT')
    curve.body = '盘'
    curve.font = font
    curve.size = 1.0
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.extrude = 0.0
    curve.offset = 0.0
    curve.materials.append(material)
    ob = bpy.data.objects.new(name, curve)
    collection.objects.link(ob)
    ob.parent = parent
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.scale = (scale, scale, scale)
    ob.location = (-glyph_center.x * scale, -glyph_center.y * scale, z_offset)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    ob.visible_volume_scatter = False
    return ob

first, last = scene.frame_start, scene.frame_end
bubbles = []
for (key, label, cx, cy, height, tilt, start, exit_start, exit_len,
     amp, pulse_lag, rock, rock_lag, push, float_amp, float_period,
     keyline, kick_sign) in STICKERS:
    phase = PHASE[key]
    center = Vector((cx, cy, 0.0))
    blue = sticker_material('盘 | %s | DeepSeek 蓝' % key, BLUE)
    white = sticker_material('盘 | %s | 暖白描边' % key, WHITE)
    control = bpy.data.objects.new('盘 | %s · %s' % (key, label), None)
    collection.objects.link(control)
    control.empty_display_type = 'PLAIN_AXES'
    control.empty_display_size = 0.016
    control.color = (*[linear(v) for v in BLUE], 1.0)
    control.rotation_mode = 'XYZ'
    control.parent = canvas
    control.matrix_parent_inverse = Matrix.Identity(4)
    base_scale = height * PX / glyph_height
    white_scale = base_scale * (1.0 + 2.0 * keyline / height)
    layer_blue = make_layer('盘 | %s · 蓝字' % key, control, blue[0], base_scale, 0.0002)
    layer_white = make_layer('盘 | %s · 白边' % key, control, white[0], white_scale, -0.0003)
    for layer in (layer_white, layer_blue):
        layer['sticker'] = key
    radial = Vector((cx - HUB[0], cy - HUB[1], 0.0))
    radial.normalize()
    bubbles.append(dict(key=key, ctrl=control, mats=(blue[1], white[1]), center=center,
                        start=start, exit_start=exit_start, exit_len=exit_len,
                        tilt=tilt, amp=amp, pulse_lag=pulse_lag, rock=rock,
                        rock_lag=rock_lag, push=push, float_amp=float_amp,
                        float_period=float_period, phase=phase, kick_sign=kick_sign,
                        radial=radial))

# ---------------------------------------------------------------------------
# Bake every frame. Everything is a pure function of f, so scrubbing,
# rendering and re-running are deterministic.
# ---------------------------------------------------------------------------
for f in range(first, last + 1):
    for b in bubbles:
        t = f - b['start']
        if t <= 0:
            factor, opacity = 0.0, 0.0
            x, y = b['center'].x, b['center'].y
            degrees = b['tilt']
        else:
            exit_x = clamp((f - b['exit_start']) / float(b['exit_len']))
            gone = f >= b['exit_start'] + b['exit_len']
            if gone:
                factor, opacity = 0.0, 0.0
            else:
                pop = spring(t)
                out = 1.0 - ease(exit_x)
                breath = 0.018 * sin(2 * pi * (f - b['start']) / 25.0 + b['phase'])
                pulse = b['amp'] * shake(f - b['pulse_lag'])
                factor = pop * out * (1.0 + pulse + breath)
                opacity = ease(t / 3.0) * (1.0 - ease(clamp((exit_x - 0.30) / 0.60)))
            thrust = shake(f - b['pulse_lag'])
            drift_x = b['float_amp'] * sin(2 * pi * (f - b['start']) / b['float_period'] + b['phase'])
            drift_y = 0.7 * b['float_amp'] * cos(2 * pi * (f - b['start']) / (b['float_period'] * 1.37) + b['phase'] * 1.6)
            leave = exit_x * exit_x
            x = b['center'].x + b['radial'].x * (b['push'] * thrust + 9.0 * exit_x) + drift_x
            y = b['center'].y + b['radial'].y * (b['push'] * thrust + 9.0 * exit_x) + drift_y - 10.0 * leave
            kick = 9.0 * b['kick_sign'] * exp(-0.30 * t) * sin(0.90 * t)
            degrees = (b['tilt'] + b['rock'] * shake(f - b['rock_lag'])
                       + 1.4 * sin(2 * pi * (f - b['start']) / 64.0 + b['phase'] * 1.3)
                       + kick + b['kick_sign'] * 9.0 * exit_x)
        ctrl = b['ctrl']
        ctrl.location = ((x - 960.0) * PX, (540.0 - y) * PX, -PLANE)
        ctrl.rotation_euler = (0.0, 0.0, radians(degrees))
        ctrl.scale = (factor, factor, factor)
        ctrl.keyframe_insert('location', frame=f, group='气泡轨迹')
        ctrl.keyframe_insert('rotation_euler', frame=f, group='气泡倾角')
        ctrl.keyframe_insert('scale', frame=f, group='气泡胀缩')
        for socket in b['mats']:
            socket.default_value = opacity
            socket.keyframe_insert('default_value', frame=f)

# Linear interpolation between the baked frames; give every action a clear name.
for b in bubbles:
    action = b['ctrl'].animation_data.action
    action.name = '盘 | %s · 气泡' % b['key']
    for fc in action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation = 'LINEAR'
for b in bubbles:
    control = b['ctrl']
    for mat in [m for m in bpy.data.materials if m.name.endswith(('| %s | DeepSeek 蓝' % b['key'],
                                                                  '| %s | 暖白描边' % b['key']))]:
        if mat.node_tree.animation_data and mat.node_tree.animation_data.action:
            mat.node_tree.animation_data.action.name = mat.name + ' · 透明'

# Leave the file on the emotional peak so the effect is visible when opened.
scene.frame_set(102)
bpy.context.view_layer.update()
if target.exists():
    target.unlink()
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, relative_remap=False, copy=True)
print('PAN saved:', target, 'stickers:', len(bubbles), 'plane distance', PLANE, 'px scale', PX)
