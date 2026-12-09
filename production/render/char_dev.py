"""Character dev stills — the only way to see what the procedural models look like.

Renders a handful of views of Blop and Blip, then times one full-size frame so
the next step (a whole episode) can be planned against a real number instead of
a guess.

    blender -b -P production/render/char_dev.py

Environment overrides:
    RES_X=540 RES_Y=960      still size
    SAMPLES=24               Cycles samples
    PROBE=1                  also time one frame at 1080x1920
"""

import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "py"))

from characters import build_blip, build_blop, make_material, set_status  # noqa: E402

OUT_DIR = os.path.join(HERE, "stills")
RES_X = int(os.environ.get("RES_X", "540"))
RES_Y = int(os.environ.get("RES_Y", "960"))
SAMPLES = int(os.environ.get("SAMPLES", "12"))
PROBE = os.environ.get("PROBE", "1") == "1"


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    return scene


def build_studio():
    """A floor, a warm backdrop and three lights — the filmic base module."""
    floor_mat = make_material("StudioFloor", (0.30, 0.27, 0.25, 1.0), roughness=0.55)
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    bpy.context.object.name = "StudioFloor"
    bpy.context.object.data.materials.append(floor_mat)

    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 2.2, 0), rotation=(1.5708, 0, 0))
    bpy.context.object.name = "StudioBackdrop"
    bpy.context.object.data.materials.append(
        make_material("StudioBackdropMat", (0.46, 0.42, 0.38, 1.0), roughness=0.8)
    )

    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.42, 0.44, 0.48, 1.0)
    bg.inputs[1].default_value = 0.7
    bpy.context.scene.world = world

    key = bpy.data.lights.new("Key", "AREA")
    key.energy = 60
    key.size = 1.2
    key_obj = bpy.data.objects.new("Key", key)
    key_obj.location = (-0.85, -0.95, 1.05)
    key_obj.rotation_euler = (0.72, 0.0, -0.68)
    bpy.context.collection.objects.link(key_obj)

    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = 12
    fill.size = 1.6
    fill_obj = bpy.data.objects.new("Fill", fill)
    fill_obj.location = (1.0, -0.8, 0.55)
    fill_obj.rotation_euler = (1.25, 0.0, 0.85)
    bpy.context.collection.objects.link(fill_obj)

    rim = bpy.data.lights.new("Rim", "AREA")
    rim.energy = 40
    rim.size = 0.8
    rim_obj = bpy.data.objects.new("Rim", rim)
    rim_obj.location = (0.5, 1.1, 0.9)
    rim_obj.rotation_euler = (1.05, 0.0, 2.6)
    bpy.context.collection.objects.link(rim_obj)


def make_camera():
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 50
    cam = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def aim(cam, location, target, lens=50):
    cam.location = Vector(location)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def render_still(scene, name):
    scene.render.filepath = os.path.join(OUT_DIR, name + ".png")
    started = time.time()
    bpy.ops.render.render(write_still=True)
    took = time.time() - started
    print("STILL %s  %.1fs  %dx%d  %d samples" % (name, took, RES_X, RES_Y, SAMPLES))
    return took


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    scene = reset_scene()
    build_studio()

    blop = build_blop(at=(-0.16, 0.0, 0.0))
    blip = build_blip(at=(0.17, 0.02, 0.0))
    set_status(blip, (0.353, 0.714, 0.941, 1.0), strength=6.0)

    cam = make_camera()

    # 1. Both characters, straight on: this is the licence plate shot.
    aim(cam, (0.0, -1.05, 0.20), (0.0, 0.0, 0.145), lens=55)
    render_still(scene, "01_both_front")

    # 2. Blop close: eyes have to read at thumbnail size.
    aim(cam, (-0.16, -0.55, 0.19), (-0.16, 0.0, 0.145), lens=70)
    render_still(scene, "02_blop_close")

    # 3. Blip close: lens, brows and the status tip.
    aim(cam, (0.17, -0.50, 0.24), (0.17, 0.02, 0.185), lens=70)
    render_still(scene, "03_blip_close")

    # 4. Three-quarter: proves the silhouette from the side.
    aim(cam, (-0.80, -0.85, 0.34), (0.02, 0.0, 0.14), lens=50)
    render_still(scene, "04_three_quarter")

    # 5. Hero: low and close, the hook framing from episode 1.
    aim(cam, (0.10, -0.42, 0.055), (0.0, 0.0, 0.11), lens=28)
    render_still(scene, "05_hero_low")

    # 6. The fear state: red tip, reads even in a tiny silhouette.
    set_status(blip, (0.92, 0.18, 0.14, 1.0), strength=7.0)
    aim(cam, (0.0, -1.05, 0.20), (0.0, 0.0, 0.145), lens=55)
    render_still(scene, "06_fear_state")

    if PROBE:
        print("PROBE: timing one 1080x1920 frame at 8 samples")
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
        scene.cycles.samples = 8
        aim(cam, (0.0, -1.05, 0.20), (0.0, 0.0, 0.145), lens=55)
        probe = render_still(scene, "07_probe_1080p")
        frames = 42 * 24
        hours = probe * frames / 3600.0
        print("PROBE_RESULT %.1fs per frame -> %.1f compute-hours for 1008 frames" % (probe, hours))

    print("done")


if __name__ == "__main__":
    main()
