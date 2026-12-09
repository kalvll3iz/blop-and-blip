"""Smoke test for the free render path: a squashing Blop and a Blip at a sink counter.

Runs headless on GitHub Actions (no GPU needed, Cycles CPU):
    blender -b -P production/render/blob_test.py

Environment overrides:
    FRAMES=48        frame count (24 fps)
    RES_X=360        width in pixels
    RES_Y=640        height in pixels
    SAMPLES=8        Cycles samples
"""

import math
import os

import bpy

FRAMES = int(os.environ.get("FRAMES", "32"))
FIRST = int(os.environ.get("FRAME_START", "1"))
LAST = int(os.environ.get("FRAME_END", str(FRAMES)))
RES_X = int(os.environ.get("RES_X", "360"))
RES_Y = int(os.environ.get("RES_Y", "640"))
SAMPLES = int(os.environ.get("SAMPLES", "6"))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "frames")
COUNTER_GLB = os.path.join(HERE, "..", "assets", "sets", "kitchen_counter_sink.glb")

# Locked palette, brand/character-lock.md
BLOP_BODY = (0.560, 0.878, 0.788, 1.0)   # #8FE0C9
BLOP_CORE = (0.984, 0.929, 0.796, 1.0)   # #FBEDCB
BLIP_COPPER = (0.871, 0.541, 0.298, 1.0)  # #DE8A4C
BLIP_JOINT = (0.231, 0.251, 0.278, 1.0)  # #3B4047
BLIP_LENS = (0.353, 0.714, 0.941, 1.0)   # #5AB6F0
SET_WHITE = (0.930, 0.925, 0.905, 1.0)
SET_TOP = (0.870, 0.480, 0.250, 1.0)

COUNTER_Y = 1.9
BLOP_AT = (0.28, 0.55, 0.25)
BLIP_AT = (-0.34, 0.6, 0.0)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = FIRST
    scene.frame_end = LAST
    scene.render.fps = 24
    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(OUT_DIR, "")
    scene.render.film_transparent = False
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    return scene


def set_input(bsdf, name, value):
    """Principled BSDF sockets moved between versions; set what exists."""
    socket = bsdf.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def material(name, color, roughness=0.4, subsurface=0.0, metallic=0.0, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_input(bsdf, "Base Color", color)
    set_input(bsdf, "Roughness", roughness)
    set_input(bsdf, "Metallic", metallic)
    # 3.x calls it "Subsurface", 4.x splits it into weight and radius
    set_input(bsdf, "Subsurface", subsurface)
    set_input(bsdf, "Subsurface Weight", subsurface)
    if emission is not None:
        set_input(bsdf, "Emission Color", emission)
        set_input(bsdf, "Emission Strength", 2.0)
        set_input(bsdf, "Emission", emission)
    return mat


def add_sphere(name, location, radius, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location)
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


def add_cylinder(name, location, radius, depth, mat):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def add_box(name, location, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    obj.data.materials.append(mat)
    return obj


def build_floor(mat):
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "Floor"
    floor.data.materials.append(mat)
    return floor


def import_counter(mat_white, mat_top, mat_dark):
    """Kitchencounter Sink by Kay Lousberg, KayKit, CC0, via 3D Valley.

    The downloaded GLB is used when Blender's glTF addon works; otherwise a
    box-built stand-in keeps the test running.
    """
    if os.path.exists(COUNTER_GLB):
        before = set(bpy.data.objects)
        try:
            bpy.ops.import_scene.gltf(filepath=COUNTER_GLB)
        except Exception as error:  # the bundled addon varies by build
            print("glTF import failed, using the built-in counter:", error)
        else:
            imported = [obj for obj in bpy.data.objects if obj not in before]
            root = bpy.data.objects.new("KitchenCounter", None)
            bpy.context.collection.objects.link(root)
            root.location = (0.0, COUNTER_Y, 0.0)
            for obj in imported:
                if obj.parent is None:
                    obj.parent = root
            return root

    add_box("CounterBody", (0.0, COUNTER_Y, 0.45), (2.0, 0.8, 0.9), mat_white)
    add_box("CounterTop", (0.0, COUNTER_Y, 0.93), (2.06, 0.86, 0.06), mat_top)
    add_box("CounterSink", (0.0, COUNTER_Y - 0.05, 0.92), (0.55, 0.42, 0.08), mat_dark)
    add_cylinder("FaucetStem", (0.0, COUNTER_Y + 0.28, 1.09), 0.022, 0.28, mat_dark)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.018, depth=0.22, location=(-0.11, COUNTER_Y + 0.28, 1.23)
    )
    spout = bpy.context.object
    spout.name = "FaucetSpout"
    spout.rotation_euler = (0, math.radians(90), 0)
    spout.data.materials.append(mat_dark)
    return None


def build_blop(mat):
    # One jelly body: no bones, form only. Squash comes from object scale.
    blop = add_sphere("Blop", BLOP_AT, 0.25, mat)
    blop.scale = (1.12, 1.12, 0.9)
    return blop


def build_blip(mat_metal, mat_joint, mat_lens):
    # Rigid parts only: this is why the robot needs no skinning at all.
    x, y, _ = BLIP_AT
    body = add_cylinder("BlipBody", (x, y, 0.2), 0.11, 0.34, mat_metal)
    head = add_sphere("BlipHead", (x, y, 0.46), 0.14, mat_metal)
    eye = add_sphere("BlipLens", (x, y - 0.12, 0.47), 0.06, mat_lens)
    eye.scale = (1.0, 0.55, 1.0)
    antenna = add_cylinder("BlipAntenna", (x, y, 0.66), 0.008, 0.16, mat_joint)
    for obj in (head, eye, antenna):
        obj.parent = body
    return body, head


def build_camera():
    bpy.ops.object.camera_add(location=(0.0, -1.2, 0.5))
    cam = bpy.context.object
    cam.name = "Camera"
    cam.data.lens = 30
    cam.rotation_euler = (math.radians(80), 0, 0)
    bpy.context.scene.camera = cam
    return cam


def build_light():
    bpy.ops.object.light_add(type="AREA", location=(-1.4, -1.2, 1.6))
    light = bpy.context.object
    light.data.energy = 220
    light.data.size = 2.0
    # One soft source: the 80/20 of the filmic look.
    light.rotation_euler = (math.radians(50), 0, math.radians(-38))
    return light


def build_world():
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.36, 0.38, 0.42, 1.0)
    bg.inputs[1].default_value = 0.6
    bpy.context.scene.world = world


def animate_squash(blop):
    keys = {
        1: (1.12, 1.12, 0.9),
        10: (1.30, 1.30, 0.62),
        18: (0.94, 0.94, 1.18),
        26: (1.12, 1.12, 0.9),
        FRAMES: (1.12, 1.12, 0.9),
    }
    for frame, scale in keys.items():
        blop.scale = scale
        blop.keyframe_insert("scale", frame=frame)


def animate_blip(body):
    keys = {
        1: 0.0,
        10: 0.02,
        18: 0.05,
        26: 0.0,
        FRAMES: 0.0,
    }
    for frame, lift in keys.items():
        body.location.z = 0.2 + lift
        body.keyframe_insert("location", frame=frame, index=2)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    reset_scene()
    build_world()
    build_floor(material("FloorMat", (0.25, 0.26, 0.28, 1.0), roughness=0.7))
    import_counter(
        material("SetWhite", SET_WHITE, roughness=0.5),
        material("SetTop", SET_TOP, roughness=0.35),
        material("SetDark", (0.62, 0.66, 0.70, 1.0), roughness=0.3, metallic=1.0),
    )
    build_blop(material("BlopMat", BLOP_BODY, roughness=0.12, subsurface=0.6))
    blip_body, _ = build_blip(
        material("BlipCopper", BLIP_COPPER, roughness=0.28, metallic=1.0),
        material("BlipJoint", BLIP_JOINT, roughness=0.5, metallic=1.0),
        material("BlipLens", BLIP_LENS, roughness=0.05, emission=BLIP_LENS),
    )
    build_camera()
    build_light()
    animate_squash(bpy.data.objects["Blop"])
    animate_blip(blip_body)
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
