"""Episode 001, "The Vacuum": 42 seconds, timed to episodes/ep001/script.md.

Every motion is a keyframe on a root or an empty, written in seconds so the
shot list reads like the script. Nothing moves inside a shot unless it is
keyed here. The bread and the spoon wall are simplified (see the notes at the
bottom of this file's commit message).

    blender -b -P production/render/ep001.py             every frame
    PREVIEW=1 blender -b -P production/render/ep001.py   stills only

Environment:
    FRAME_START / FRAME_END   shard range (default: the whole episode)
    RES_X / RES_Y             default 720 x 1280; the final cut is 1080 x 1920
    SAMPLES                   Cycles samples (default 10)
    DENOISE                   1 turns Cycles denoising on (default 0)
    PREVIEW                   1 renders the stills in PREVIEW_SECONDS
"""

import math
import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "py"))

from characters import build_blip, build_blop, set_status, srgb  # noqa: E402
from props import (  # noqa: E402
    build_bread,
    build_cartoon_counter,
    build_cartoon_floor,
    build_cartoon_lighting,
    build_cartoon_wall,
    build_dust_motes,
    build_pendant_lamp,
    build_plant,
    build_sparkle,
    build_spoon,
    build_vacuum,
)

FPS = 24
DURATION = 42
FRAME_START = int(os.environ.get("FRAME_START", "1"))
FRAME_END = int(os.environ.get("FRAME_END", str(DURATION * FPS)))
RES_X = int(os.environ.get("RES_X", "720"))
RES_Y = int(os.environ.get("RES_Y", "1280"))
SAMPLES = int(os.environ.get("SAMPLES", "10"))
DENOISE = os.environ.get("DENOISE", "0") == "1"
PREVIEW = os.environ.get("PREVIEW", "0") == "1"
FRAMES_DIR = os.path.join(HERE, "frames")
STILLS_DIR = os.path.join(HERE, "stills")
PREVIEW_SECONDS = (
    0.5, 2.5, 4.0, 7.0, 8.6, 9.6, 11.5, 13.5, 16.0, 19.0,
    20.5, 23.0, 26.0, 29.0, 31.4, 33.0, 35.0, 37.0, 39.0, 41.5,
)

# Radii, read from characters.py and props.py: Blop 0.11, Blip 0.07, and the
# vacuum 0.17 with its bumper. Every position below keeps those discs apart.
# The first pass drove the vacuum straight through both characters, which the
# stills showed as Blop standing on the machine.
BLOP_X = -0.21
BLIP_HIDE = (-0.40, 0.18, 0.0)
BLIP_STAGE = (-0.30, -0.16, 0.0)
BLIP_LANDING = (-0.36, -0.24, 0.0)
BLIP_BLOCK = (-0.05, -0.22, 0.0)
MINT = srgb((0.561, 0.878, 0.788))
FLUFF = srgb((0.82, 0.80, 0.75))
BLUE = srgb((0.353, 0.714, 0.941))
RED = srgb((0.92, 0.16, 0.12))
WARM = srgb((0.98, 0.72, 0.32))
DIM = srgb((0.30, 0.36, 0.42))


def T(seconds):
    return int(round(seconds * FPS))


# --- keyframe helpers ----------------------------------------------------


def key_loc(obj, second, value):
    obj.location = Vector(value)
    obj.keyframe_insert("location", frame=T(second))


def key_scale(obj, second, value):
    if isinstance(value, (int, float)):
        value = (value, value, value)
    obj.scale = Vector(value)
    obj.keyframe_insert("scale", frame=T(second))


def key_rot(obj, second, degrees):
    obj.rotation_euler = tuple(math.radians(a) for a in degrees)
    obj.keyframe_insert("rotation_euler", frame=T(second))


def key_color(mat, second, color):
    socket = mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]
    socket.default_value = color
    socket.keyframe_insert("default_value", frame=T(second))


def key_status(blip, second, color, strength):
    """The antenna light is the emotional track: colour and glow both keyed."""
    bsdf = blip["status"].node_tree.nodes.get("Principled BSDF")
    for name in ("Base Color", "Emission Color"):
        socket = bsdf.inputs.get(name)
        if socket is not None:
            socket.default_value = color
            socket.keyframe_insert("default_value", frame=T(second))
    socket = bsdf.inputs.get("Emission Strength")
    if socket is not None:
        socket.default_value = strength
        socket.keyframe_insert("default_value", frame=T(second))


def all_fcurves(obj):
    """Blender 4.4 moved fcurves into action layers; read both shapes."""
    data = obj.animation_data
    if not data or not data.action:
        return []
    action = data.action
    curves = list(getattr(action, "fcurves", []) or [])
    if curves:
        return curves
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for bag in getattr(strip, "channelbags", []):
                curves.extend(bag.fcurves)
    return curves


def linear(obj):
    """Constant speed for the vacuum: a machine does not ease in and out."""
    for fcurve in all_fcurves(obj):
        for point in fcurve.keyframe_points:
            point.interpolation = "LINEAR"


# --- scene ---------------------------------------------------------------


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = DURATION * FPS
    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.filepath = os.path.join(FRAMES_DIR, "")
    scene.cycles.samples = SAMPLES
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = DENOISE
    # A cartoon wants its colours left alone. AgX pulled the mint and the coral
    # into grey pastel, which is half of why the first set looked dead.
    for transform in ("Khronos PBR Neutral", "Standard"):
        try:
            scene.view_settings.view_transform = transform
            break
        except TypeError:
            continue
    try:
        scene.view_settings.look = "None"
    except TypeError:
        pass
    return scene


def build_cameras(scene):
    """Fixed cameras, switched by markers: the script forbids camera moves.

    All four sit above the characters and slightly to the side. The first
    straight-on, floor-level rig flattened depth into height, so Blop — who is
    in front of the vacuum, on the -Y side — read as standing on top of it.
    A three-quarter view keeps the front-to-back offsets legible.
    """
    rig = {
        "hero": ((0.42, -0.72, 0.22), (0.00, 0.04, 0.10), 30),
        # The establishing shot is the one that sells the room: back and up
        # enough to hold the window, the pendant and the counter behind them.
        "wide": ((0.75, -1.50, 0.45), (0.06, 0.10, 0.28), 22),
        # Backed off enough to hold Blop and the bumper together: at 0.35 m the
        # suction close-up was all jelly and no machine.
        "close": ((0.44, -0.74, 0.24), (0.10, -0.05, 0.10), 40),
        # Aimed down the floor the machine drives along, so the two of them
        # riding out stay in frame instead of leaving by the right edge.
        "ride": ((1.25, -1.30, 0.38), (0.72, 0.00, 0.12), 28),
    }
    cameras = {}
    for name, (location, target, lens) in rig.items():
        data = bpy.data.cameras.new("Cam_" + name)
        data.lens = lens
        camera = bpy.data.objects.new("Cam_" + name, data)
        bpy.context.collection.objects.link(camera)
        camera.location = Vector(location)
        direction = Vector(target) - camera.location
        camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cameras[name] = camera

    scene.camera = cameras["hero"]
    shots = (
        (0.0, "hero"), (3.0, "wide"), (6.0, "hero"), (8.0, "hero"),
        (10.0, "wide"), (14.0, "wide"), (19.0, "close"), (22.0, "wide"),
        (32.0, "wide"), (36.0, "hero"), (38.0, "wide"), (40.0, "ride"),
    )
    for second, name in shots:
        marker = scene.timeline_markers.new("%s_%02d" % (name, second), frame=T(second))
        marker.camera = cameras[name]
    return cameras


# --- animation -----------------------------------------------------------


def animate_vacuum(vac):
    root = vac["root"]
    # Drives in from the right, bumps Blip, reverses through the spoons,
    # sucks up the bread, then waits with Blop inside it.
    key_loc(root, 0.0, (0.62, 0.02, 0.0))
    key_loc(root, 2.5, (0.10, 0.02, 0.0))
    key_loc(root, 6.0, (0.10, 0.02, 0.0))
    # The bump is a short lurch towards the camera, not a drive across the
    # floor: Blip stands in front of the bumper, where the machine can reach
    # him without rolling over Blop.
    key_loc(root, 8.0, (0.10, -0.08, 0.0))
    key_loc(root, 10.0, (0.10, -0.08, 0.0))
    key_loc(root, 14.0, (0.16, -0.02, 0.0))
    key_loc(root, 40.0, (0.16, -0.02, 0.0))
    key_loc(root, 42.0, (0.95, -0.02, 0.0))
    linear(root)

    # A small lurch when it hits Blip.
    key_rot(root, 7.6, (0, 0, 0))
    key_rot(root, 8.2, (0, -6, 0))
    key_rot(root, 9.4, (0, 0, 0))

    # Light on while it works; dark from 36 to 40, when it is switched off.
    led = vac["led"]
    key_scale(led, 0.0, (1, 1, 1))
    key_scale(led, 36.0, 0.001)
    key_scale(led, 40.0, (1, 1, 1))

    # The bin lid lifts for Blop to pop out at 32.
    bin_box = vac["bin"]
    rest = (0.0, 0.045, 0.079)
    key_loc(bin_box, 0.0, rest)
    key_loc(bin_box, 30.8, rest)
    key_loc(bin_box, 31.4, (0.0, 0.045, 0.13))
    key_loc(bin_box, 32.4, rest)


def animate_blop(blop):
    root, body, eyes = blop["root"], blop["body"], blop["eyes"]
    fluff = body.data.materials[0]

    # Breathing lives on the body, so the squash and suction on the root stay clean.
    for second in range(DURATION):
        wide = 1.02 if second % 2 == 0 else 1.0
        key_scale(body, second, (wide, wide, 2.0 - wide))

    # Eyes go wide when the vacuum rolls in, then settle.
    key_scale(eyes, 0.0, 1.0)
    key_scale(eyes, 1.4, 1.3)
    key_scale(eyes, 3.0, 1.0)

    # Hook to 14: eating in its path, unaware. A lick of foam at 16.
    key_loc(root, 0.0, (BLOP_X, 0.0, 0.0))
    key_scale(root, 0.0, 1.0)
    key_scale(root, 15.6, 1.0)
    key_scale(root, 16.2, (1.10, 1.10, 0.90))
    key_scale(root, 17.2, 1.0)

    # Suction, 18 to 22: dragged across the floor towards the bumper, stretched
    # thin, then gone. He is already tiny when he reaches it, so the meshes
    # never interpenetrate.
    key_loc(root, 18.0, (BLOP_X, 0.0, 0.0))
    key_loc(root, 19.0, (-0.12, -0.06, 0.0))
    key_scale(root, 19.0, (1.35, 0.80, 0.85))
    key_loc(root, 20.5, (0.00, -0.12, 0.0))
    key_scale(root, 20.5, (1.60, 0.70, 0.70))
    key_loc(root, 21.5, (0.06, -0.15, 0.0))
    key_scale(root, 21.5, (1.90, 0.50, 0.50))
    key_loc(root, 22.0, (0.09, -0.17, 0.0))
    key_scale(root, 22.0, 0.001)

    # Inside the vacuum until the bin lifts at 31.4.
    key_loc(root, 31.9, (0.09, -0.17, 0.0))
    key_scale(root, 31.9, 0.001)

    # Pops out of the bin covered in fluff, and lands clear of the machine.
    key_color(fluff, 0.0, MINT)
    key_color(fluff, 31.9, MINT)
    key_color(fluff, 32.0, FLUFF)
    key_loc(root, 32.0, (0.16, 0.03, 0.10))
    key_scale(root, 32.0, 0.2)
    key_scale(root, 32.5, (1.40, 1.40, 1.20))
    key_loc(root, 33.2, (0.22, 0.30, 0.0))
    key_scale(root, 33.2, 1.0)

    # Solution: he walks onto the clean floor, then shakes the dust off.
    key_loc(root, 35.5, (-0.06, 0.26, 0.0))
    key_loc(root, 36.0, (-0.06, 0.26, 0.0))
    key_rot(root, 36.0, (0, 0, 0))
    key_rot(root, 36.2, (0, 0, -12))
    key_rot(root, 36.4, (0, 0, 12))
    key_rot(root, 36.6, (0, 0, -12))
    key_rot(root, 36.8, (0, 0, 12))
    key_rot(root, 37.0, (0, 0, 0))
    # The shake is what gets the dust off him; without this key the fluff colour
    # stayed on for the ride-out, and he ended the episode grey.
    key_color(fluff, 36.4, MINT)

    # Climbs onto the switched-off vacuum, and rides out with it.
    key_loc(root, 38.0, (-0.06, 0.26, 0.0))
    key_loc(root, 38.6, (0.02, 0.10, 0.20))
    key_loc(root, 39.2, (0.06, 0.02, 0.11))
    key_loc(root, 40.0, (0.06, 0.02, 0.11))
    key_loc(root, 42.0, (0.89, 0.06, 0.11))


def animate_blip(blip):
    root = blip["root"]
    arm_r, arm_l, head = blip["arm_r"], blip["arm_l"], blip["head"]

    # Behind the plant until he steps out at 3.
    key_loc(root, 0.0, BLIP_HIDE)
    key_loc(root, 2.9, BLIP_HIDE)
    key_loc(root, 3.4, BLIP_STAGE)

    # Salute: "this device must be managed".
    key_rot(arm_r, 3.4, (0, 0, 0))
    key_rot(arm_r, 3.8, (-150, 0, 0))
    key_rot(arm_r, 4.6, (-150, 0, 0))
    key_rot(arm_r, 5.0, (0, 0, 0))

    # Hand up at 6: "stop". The vacuum does not stop; it bumps him at 8.
    key_rot(arm_l, 5.8, (0, 0, 0))
    key_rot(arm_l, 6.3, (-90, 0, 0))
    key_rot(arm_l, 7.8, (-90, 0, 0))
    key_rot(arm_l, 8.2, (0, 0, 0))

    # He steps into the path to stop it, and it bumps him anyway: a full roll
    # forward, then he lands further back. The roll has to climb as it turns,
    # because Blip is modelled from z = 0 upwards: a 180 degree flip about his
    # origin leaves him hanging under the floor, which is where he vanished in
    # the still at 9.6.
    key_loc(root, 7.4, BLIP_STAGE)
    key_loc(root, 7.9, BLIP_BLOCK)
    key_rot(root, 7.9, (0, 0, 0))
    key_loc(root, 8.4, (-0.08, -0.30, 0.10))
    key_rot(root, 8.4, (90, 0, 0))
    key_loc(root, 8.9, (-0.18, -0.30, 0.30))
    key_rot(root, 8.9, (180, 0, 0))
    key_loc(root, 9.3, (-0.22, -0.28, 0.12))
    key_rot(root, 9.3, (270, 0, 0))
    # He lands at the left of frame, not off it: at -0.36 he was outside the
    # hero camera for the whole punchline of the bump.
    key_loc(root, 9.8, (-0.24, -0.20, 0.0))
    key_rot(root, 9.8, (360, 0, 0))

    # Circles the vacuum in a panic, from 22 to 31, and ends beside the bin
    # so the arm can actually reach the lid. The circle keeps clear of it.
    key_loc(root, 22.0, BLIP_LANDING)
    key_loc(root, 23.5, (-0.28, 0.04, 0.0))
    key_loc(root, 25.0, (-0.16, -0.26, 0.0))
    key_loc(root, 27.0, (0.14, -0.38, 0.0))
    key_loc(root, 29.0, (0.40, -0.16, 0.0))
    key_loc(root, 30.5, (0.34, 0.14, 0.0))
    key_loc(root, 31.0, (0.22, 0.22, 0.0))

    # Opens the bin at 31 with his arm, and stays there watching.
    key_rot(arm_r, 30.8, (0, 0, 0))
    key_rot(arm_r, 31.2, (-90, 0, 0))
    key_rot(arm_r, 32.2, (-90, 0, 0))
    key_rot(arm_r, 32.6, (0, 0, 0))

    # Sighs once the floor is clean, then climbs up beside Blop on the lid.
    key_loc(root, 37.8, (0.20, 0.24, 0.0))
    key_loc(root, 38.8, (0.30, 0.12, 0.0))
    key_loc(root, 39.6, (0.24, 0.10, 0.09))
    key_loc(root, 40.0, (0.24, 0.10, 0.09))
    key_loc(root, 42.0, (1.03, 0.10, 0.09))
    key_rot(head, 34.0, (0, 0, 0))
    key_rot(head, 36.0, (0, 12, 0))
    key_rot(head, 38.0, (0, 0, 0))

    # The antenna light: calm, proud, alarmed, grieving, panicked, calm.
    key_status(blip, 0.0, BLUE, 5.0)
    key_status(blip, 3.4, BLUE, 9.0)
    key_status(blip, 6.0, WARM, 6.0)
    key_status(blip, 8.0, RED, 9.0)
    key_status(blip, 12.0, WARM, 6.0)
    key_status(blip, 14.0, BLUE, 6.0)
    key_status(blip, 21.0, DIM, 1.5)
    key_status(blip, 23.5, RED, 9.0)
    key_status(blip, 32.0, WARM, 7.0)
    key_status(blip, 34.0, BLUE, 6.0)


def animate_spoons(spoons):
    # The spoons stand up one by one at 10, and the vacuum eats them from 12.
    for index, spoon in enumerate(spoons):
        base = tuple(spoon.location)
        turn = -12 + 8 * index
        pop = 10.0 + 0.2 * index
        launch = 12.0 + 0.2 * index
        key_scale(spoon, 0.0, 0.001)
        key_scale(spoon, pop, 0.001)
        key_scale(spoon, pop + 0.4, 1.0)
        key_scale(spoon, launch + 1.0, 1.0)
        key_scale(spoon, launch + 1.3, 0.001)
        key_loc(spoon, launch, base)
        key_loc(spoon, launch + 0.5, (base[0] + 0.10, base[1] + 0.08, base[2] + 0.16))
        key_loc(spoon, launch + 1.0, (base[0] + 0.20, base[1] + 0.16, base[2] + 0.05))
        key_rot(spoon, launch, (0, 0, turn))
        key_rot(spoon, launch + 0.5, (70, 0, turn + 60))
        key_rot(spoon, launch + 1.0, (140, 0, turn + 120))


def animate_bread(main, half):
    # The first bite: the vacuum takes it off the floor at about 2.3.
    key_scale(main, 2.2, 1.0)
    key_scale(main, 2.45, 0.001)

    # Half a piece lands on the lid at 38.9 and rides out with them.
    key_scale(half, 0.0, 0.001)
    key_scale(half, 38.4, 0.001)
    key_scale(half, 38.9, 1.0)
    key_loc(half, 38.9, (0.13, -0.06, 0.09))
    key_loc(half, 40.0, (0.13, -0.06, 0.09))
    key_loc(half, 42.0, (0.97, -0.06, 0.09))


def animate_sparkles(sparkles):
    """Three cartoon stars: the bump, the last of the suction, the pop-out.

    They are the cheapest possible emphasis: two crossed bars that flash for a
    third of a second. Nothing else in the episode moves faster than this.
    """
    beats = (8.1, 21.6, 32.1)
    places = (
        (-0.12, -0.24, 0.26),
        (0.02, -0.16, 0.20),
        (0.16, 0.06, 0.30),
    )
    for sparkle, beat, place in zip(sparkles, beats, places):
        key_loc(sparkle, beat - 0.12, place)
        key_scale(sparkle, beat - 0.12, 0.001)
        key_scale(sparkle, beat, (1.0, 1.0, 1.0))
        key_scale(sparkle, beat + 0.40, 0.001)
        key_rot(sparkle, beat - 0.12, (0, 0, 0))
        key_rot(sparkle, beat + 0.40, (0, 0, 150))


# --- build and render ----------------------------------------------------


def build_scene():
    scene = reset_scene()
    # The set is half of the appeal of a short, so it is built, dressed and
    # lit before anything is animated: chequerboard floor and rug, tiled
    # splashback, a lit window, coral cabinets with jars, a pendant over the
    # action, and dust in the air for it all to sparkle in.
    build_cartoon_floor()
    build_cartoon_wall(distance=2.30)
    build_cartoon_counter(at=(0.0, 1.40, 0.0))
    build_pendant_lamp()
    build_dust_motes()
    build_cartoon_lighting(key_energy=180.0)
    build_cameras(scene)

    blop = build_blop(at=(BLOP_X, 0.0, 0.0))
    blip = build_blip(at=BLIP_HIDE)
    set_status(blip, BLUE, 5.0)
    vacuum = build_vacuum(at=(0.62, 0.0, 0.0))
    build_plant(at=(-0.52, 0.40, 0.0))
    bread_main = build_bread(at=(0.03, -0.02, 0.0), name="BreadMain")
    bread_half = build_bread(at=(0.13, -0.06, 0.09), name="BreadHalf")
    # The spoons stand up in front of the machine, clear of its 0.17 m disc;
    # at their old spots they came up straight through the vacuum shell.
    spoons = [
        build_spoon(
            at=(0.00 + index * 0.06, -0.28, 0.0),
            name="Spoon%d" % index,
            rotation_z=math.radians(-12 + 8 * index),
        )
        for index in range(3)
    ]

    sparkles = [
        build_sparkle(name="Sparkle%d" % index) for index in range(3)
    ]

    animate_blop(blop)
    animate_blip(blip)
    animate_vacuum(vacuum)
    animate_spoons(spoons)
    animate_bread(bread_main, bread_half)
    animate_sparkles(sparkles)
    return scene


def render_preview(scene):
    os.makedirs(STILLS_DIR, exist_ok=True)
    for second in PREVIEW_SECONDS:
        scene.frame_set(T(second))
        scene.render.filepath = os.path.join(STILLS_DIR, "s%05.2f.png" % second)
        started = time.time()
        bpy.ops.render.render(write_still=True)
        print("PREVIEW second %.1f  %.1fs" % (second, time.time() - started))


def render_frames(scene):
    os.makedirs(FRAMES_DIR, exist_ok=True)
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.filepath = os.path.join(FRAMES_DIR, "")
    count = FRAME_END - FRAME_START + 1
    started = time.time()
    bpy.ops.render.render(animation=True)
    seconds = time.time() - started
    print("RENDERED %d frames in %.0fs (%.1fs per frame)" % (count, seconds, seconds / count))


def main():
    scene = build_scene()
    if PREVIEW:
        render_preview(scene)
    else:
        render_frames(scene)


if __name__ == "__main__":
    main()
