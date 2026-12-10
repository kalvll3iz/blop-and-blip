"""Props and set pieces, built the same way as the characters: meshes under
one root empty each, animated from a shot script.

    from props import build_vacuum, build_plant, build_bread, build_spoon
    from props import build_floor, build_counter

Everything is in metres, standing on z = 0, and faces -Y.
"""

import math

import bpy
from mathutils import Matrix

from characters import cylinder, ellipsoid, make_material, srgb, torus


# --- helpers -------------------------------------------------------------


def box(name, location, size, mat, bevel=0.0, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def root(name, location):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty.location = location
    empty.empty_display_size = 0.05
    return empty


def attach(children, parent):
    """Children are built relative to their root, so keep the identity inverse.

    A translated inverse here cancelled the root's location and dropped the
    whole counter, plant and spoons at the origin, in front of the characters.
    """
    for child in children:
        child.parent = parent
        child.matrix_parent_inverse = Matrix.Identity(4)


def parent_keep(children, parent):
    for child in children:
        child.parent = parent
        child.matrix_parent_inverse = Matrix.Identity(4)


# --- the antagonist ------------------------------------------------------


def build_vacuum(at=(0.0, 0.0, 0.0), name="Vacuum"):
    """A robot vacuum: low disc, bumper, status LED, dust bin window.

    Its whole acting range is translation and a slight tilt, which is exactly
    what the episode needs and what renders cheaply.
    """
    shell = make_material("VacShell", (0.16, 0.17, 0.19, 1.0), roughness=0.35, metallic=0.6)
    top_mat = make_material("VacTop", (0.09, 0.10, 0.11, 1.0), roughness=0.5)
    bumper = make_material("VacBumper", (0.32, 0.34, 0.37, 1.0), roughness=0.7)
    bin_mat = make_material(
        "VacBin", (0.62, 0.42, 0.18, 1.0), roughness=0.2, emission=(0.55, 0.30, 0.10, 1.0),
        emission_strength=0.4,
    )
    led_mat = make_material(
        "VacLed", (0.25, 0.85, 1.0, 1.0), roughness=0.2,
        emission=(0.25, 0.85, 1.0, 1.0), emission_strength=8.0,
    )

    vac_root = root(name, at)
    parts = []

    parts.append(cylinder(name + "_shell", (0.0, 0.0, 0.036), 0.155, 0.056, shell, bevel=0.014))
    parts.append(cylinder(name + "_top", (0.0, 0.0, 0.070), 0.138, 0.016, top_mat, bevel=0.006))
    parts.append(torus(name + "_bumper", (0.0, 0.0, 0.042), 0.152, 0.013, bumper))
    bin_box = box(name + "_bin", (0.0, 0.045, 0.079), (0.10, 0.065, 0.010), bin_mat, bevel=0.004)
    parts.append(bin_box)

    # Sensor tower and the LED that is its whole face.
    parts.append(ellipsoid(name + "_dome", (0.0, -0.055, 0.082), (0.045, 0.040, 0.018), top_mat))
    led = box(name + "_led", (0.0, -0.152, 0.048), (0.052, 0.012, 0.010), led_mat, bevel=0.003)
    parts.append(led)

    # A brush underneath shows when it rides up over something.
    parts.append(cylinder(name + "_brush", (0.0, -0.075, 0.008), 0.045, 0.012, bumper))

    parent_keep(parts, vac_root)
    return {"root": vac_root, "led": led, "shell": vac_root, "bin": bin_box, "parts": parts}


# --- set dressing --------------------------------------------------------


def build_floor(name="Floor", size=14.0, tiles=14.0):
    """Kitchen tiles, procedural: no texture files, no uv work needed."""
    mat = bpy.data.materials.new("FloorTiles")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    checker = nodes.new("ShaderNodeTexChecker")
    checker.inputs["Scale"].default_value = tiles
    checker.inputs["Color1"].default_value = (0.72, 0.70, 0.66, 1.0)
    checker.inputs["Color2"].default_value = (0.62, 0.60, 0.57, 1.0)
    links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.42
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 60.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = name
    floor.data.materials.append(mat)
    return floor


def build_back_wall(name="BackWall", distance=2.6):
    mat = make_material("WallMat", (0.80, 0.76, 0.70, 1.0), roughness=0.8)
    bpy.ops.mesh.primitive_plane_add(
        size=10, location=(0, distance, 0), rotation=(math.radians(90), 0, 0)
    )
    wall = bpy.context.object
    wall.name = name
    wall.data.materials.append(mat)
    return wall


def build_counter(at=(0.0, 1.9, 0.0), name="Counter"):
    """Box-built kitchen counter. Used when the CC0 GLB is not importable."""
    body_mat = make_material("CounterBody", (0.88, 0.86, 0.82, 1.0), roughness=0.5)
    top_mat = make_material("CounterTop", (0.55, 0.36, 0.22, 1.0), roughness=0.35)
    metal = make_material("CounterMetal", (0.62, 0.66, 0.70, 1.0), roughness=0.3, metallic=1.0)

    counter = root(name, at)
    parts = [
        box(name + "_body", (0.0, 0.0, 0.45), (2.0, 0.8, 0.9), body_mat),
        box(name + "_top", (0.0, 0.0, 0.93), (2.06, 0.86, 0.06), top_mat, bevel=0.01),
        box(name + "_sink", (0.0, -0.05, 0.90), (0.55, 0.42, 0.09), metal, bevel=0.02),
        cylinder(name + "_faucet", (0.0, 0.22, 1.09), 0.022, 0.30, metal),
    ]
    spout = cylinder(
        name + "_spout", (-0.10, 0.22, 1.24), 0.018, 0.22, metal,
        rotation=(0, math.radians(90), 0),
    )
    parts.append(spout)
    attach(parts, counter)
    return counter


def build_plant(at=(0.0, 0.0, 0.0), name="Plant"):
    """The pot Blip hides behind, and the only vertical in the frame."""
    terracotta = make_material("Pot", (0.62, 0.34, 0.24, 1.0), roughness=0.6)
    soil = make_material("Soil", (0.12, 0.09, 0.07, 1.0), roughness=0.9)
    leaf = make_material("Leaf", (0.28, 0.52, 0.30, 1.0), roughness=0.45, subsurface=0.2)
    stem = make_material("Stem", (0.30, 0.42, 0.24, 1.0), roughness=0.6)

    plant_root = root(name, at)
    parts = [
        cylinder(name + "_pot", (0.0, 0.0, 0.065), 0.072, 0.13, terracotta, bevel=0.006),
        cylinder(name + "_soil", (0.0, 0.0, 0.126), 0.066, 0.012, soil),
    ]
    for index, angle in enumerate((-0.9, -0.45, 0.0, 0.35, 0.8, 1.3)):
        height = 0.18 + 0.05 * (index % 3)
        x = math.sin(angle) * 0.05
        y = math.cos(angle) * 0.03
        parts.append(
            cylinder(
                name + "_stem_%d" % index, (x, y, height / 2 + 0.12), 0.005, height, stem,
                rotation=(0.12 * math.cos(angle), 0.12 * math.sin(angle), 0),
                vertices=8,
            )
        )
        blade = ellipsoid(
            name + "_leaf_%d" % index,
            (x * 2.4, y * 2.0, height + 0.16),
            (0.030, 0.055, 0.012),
            leaf,
        )
        blade.rotation_euler = (math.radians(18), 0.0, angle)
        parts.append(blade)
    attach(parts, plant_root)
    return {"root": plant_root, "height": 0.42}


def build_bread(at=(0.0, 0.0, 0.0), name="Bread", mat=None):
    """One chunk of bread. Two of these read as a broken piece."""
    if mat is None:
        mat = make_material("BreadCrust", (0.78, 0.55, 0.28, 1.0), roughness=0.65)
    crumb = make_material("BreadCrumb", (0.94, 0.86, 0.68, 1.0), roughness=0.75)
    bread_root = root(name, at)
    parts = [
        box(name + "_crust", (0.0, 0.0, 0.016), (0.052, 0.040, 0.030), mat, bevel=0.010),
    ]
    # The cut face faces +X so a half turned to the other character shows it.
    face = box(name + "_cut", (0.024, 0.0, 0.016), (0.006, 0.034, 0.024), crumb, bevel=0.003)
    parts.append(face)
    attach(parts, bread_root)
    return bread_root


def build_spoon(at=(0.0, 0.0, 0.0), name="Spoon", rotation_z=0.0):
    metal = make_material("SpoonMetal", (0.74, 0.75, 0.76, 1.0), roughness=0.22, metallic=1.0)
    spoon_root = root(name, at)
    spoon_root.rotation_euler = (0.0, 0.0, rotation_z)
    handle = cylinder(name + "_handle", (0.0, 0.0, 0.055), 0.0035, 0.110, metal, vertices=12)
    bowl = ellipsoid(name + "_bowl", (0.0, 0.0, 0.118), (0.020, 0.013, 0.006), metal)
    attach([handle, bowl], spoon_root)
    return spoon_root


def build_wall(name="Kitchen", distance=2.6):
    """Floor, back wall and counter in one call."""
    build_floor()
    build_back_wall(distance=distance)
    return build_counter()


# --- light: the filmic base module, reused by every shot -----------------


def build_lighting(key_energy=70.0):
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (0.48, 0.50, 0.54, 1.0)
    background.inputs[1].default_value = 0.55
    bpy.context.scene.world = world

    key = bpy.data.lights.new("Key", "AREA")
    key.energy = key_energy
    key.size = 1.4
    key_obj = bpy.data.objects.new("Key", key)
    key_obj.location = (-1.1, -1.2, 1.5)
    key_obj.rotation_euler = (math.radians(42), 0.0, math.radians(-40))
    bpy.context.collection.objects.link(key_obj)

    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = key_energy * 0.25
    fill.size = 2.2
    fill_obj = bpy.data.objects.new("Fill", fill)
    fill_obj.location = (1.4, -1.0, 0.8)
    fill_obj.rotation_euler = (math.radians(72), 0.0, math.radians(55))
    bpy.context.collection.objects.link(fill_obj)

    rim = bpy.data.lights.new("Rim", "AREA")
    rim.energy = key_energy * 0.6
    rim.size = 1.0
    rim_obj = bpy.data.objects.new("Rim", rim)
    rim_obj.location = (0.8, 1.6, 1.2)
    rim_obj.rotation_euler = (math.radians(60), 0.0, math.radians(150))
    bpy.context.collection.objects.link(rim_obj)
    return key_obj, fill_obj, rim_obj



# --- the cartoon kitchen ------------------------------------------------
#
# The first set was a grey wall, a grey floor and a pale counter, and the
# episode read as two toys on an empty studio floor. This is the same room
# built to be looked at: saturated flat colours, a window that lights the left
# of frame, a shelf of jars, a pendant lamp over the action and a rug under
# it. Still primitives only, still no textures, so it renders in seconds.

CREAM = srgb((0.96, 0.93, 0.86))
TEAL = srgb((0.16, 0.68, 0.62))
DEEP_TEAL = srgb((0.07, 0.28, 0.30))
CORAL = srgb((0.95, 0.40, 0.30))
MUSTARD = srgb((0.98, 0.74, 0.26))
ROSE = srgb((0.96, 0.58, 0.64))
SKY = srgb((0.56, 0.84, 0.97))
WOOD = srgb((0.78, 0.52, 0.28))
BRASS = srgb((0.88, 0.72, 0.38))
CHALK = srgb((0.98, 0.97, 0.94))
MID_TEAL = srgb((0.11, 0.44, 0.46))


def cone(name, location, radius_bottom, radius_top, depth, mat, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(
        vertices=40, radius1=radius_bottom, radius2=radius_top, depth=depth,
        location=location, rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def flat(name, color, roughness=0.72, emission=None, strength=0.0):
    """A matte cartoon surface: almost no specular, so colour stays flat."""
    return make_material(
        name, color, roughness=roughness, emission=emission, emission_strength=strength
    )


def tile_material(name, color_a, color_b, scale, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    checker = nodes.new("ShaderNodeTexChecker")
    checker.inputs["Scale"].default_value = scale
    checker.inputs["Color1"].default_value = color_a
    checker.inputs["Color2"].default_value = color_b
    links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def build_cartoon_floor(name="Floor", size=14.0):
    """Teal and cream chequerboard, with a rug for the action to happen on."""
    mat = tile_material("FloorTiles", TEAL, CREAM, 24.0)
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = name
    floor.data.materials.append(mat)

    rug_mat = flat("RugBody", CORAL)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=0.66, depth=0.008, location=(0.02, 0.0, 0.004)
    )
    rug = bpy.context.object
    rug.name = name + "_rug"
    rug.data.materials.append(rug_mat)

    ring = torus(name + "_rugRing", (0.02, 0.0, 0.008), 0.62, 0.022, flat("RugRing", CREAM))
    inner = torus(name + "_rugInner", (0.02, 0.0, 0.008), 0.30, 0.018, flat("RugInner", MUSTARD))
    attach([rug, ring, inner], root(name + "_rugRoot", (0.0, 0.0, 0.0)))
    return floor


def build_cartoon_wall(name="BackWall", distance=2.30):
    """A warm wall, a tiled splashback, a window and a baseboard."""
    wall_mat = flat("WallPaint", CREAM)
    base_mat = flat("Baseboard", DEEP_TEAL)
    frame_mat = flat("WindowFrame", CHALK, roughness=0.4)
    sky_mat = make_material(
        "WindowSky", SKY, roughness=0.9, emission=SKY, emission_strength=3.2
    )
    tiles = tile_material("SplashTiles", CHALK, TEAL, 46.0)

    wall_root = root(name + "_root", (0.0, distance, 0.0))
    parts = [box(name + "_wall", (0.0, 0.06, 1.40), (6.0, 0.12, 2.80), wall_mat)]
    parts.append(box(name + "_base", (0.0, -0.02, 0.06), (6.0, 0.06, 0.12), base_mat, bevel=0.01))
    parts.append(box(name + "_splash", (-0.95, -0.03, 0.55), (2.20, 0.03, 0.80), tiles, bevel=0.01))

    # Window, high enough to be out of the characters' way and bright enough
    # to rim the left side of frame.
    window_x = 1.35
    parts.append(box(name + "_glass", (window_x, -0.09, 1.55), (1.10, 0.02, 0.90), sky_mat))
    parts.append(box(name + "_sill", (window_x, -0.14, 1.08), (1.22, 0.14, 0.07), frame_mat, bevel=0.01))
    parts.append(box(name + "_frameTop", (window_x, -0.13, 2.02), (1.22, 0.10, 0.06), frame_mat, bevel=0.01))
    parts.append(box(name + "_frameL", (window_x - 0.58, -0.13, 1.55), (0.06, 0.10, 0.98), frame_mat, bevel=0.01))
    parts.append(box(name + "_frameR", (window_x + 0.58, -0.13, 1.55), (0.06, 0.10, 0.98), frame_mat, bevel=0.01))
    parts.append(box(name + "_mullion", (window_x, -0.12, 1.55), (0.05, 0.08, 0.94), frame_mat, bevel=0.01))
    attach(parts, wall_root)
    return wall_root


def build_cartoon_counter(at=(0.0, 1.40, 0.0), name="Counter"):
    """Coral cabinets, a wooden top, a sink and three jars to fill the frame."""
    body_mat = flat("CabinetBody", CORAL)
    door_mat = flat("CabinetDoor", ROSE)
    wood_mat = flat("CounterWood", WOOD, roughness=0.5)
    metal = make_material("Chrome", BRASS, roughness=0.25, metallic=1.0)
    glow = make_material(
        "CounterGlow", MUSTARD, roughness=0.6, emission=MUSTARD, emission_strength=2.2
    )

    counter_root = root(name, at)
    parts = [
        box(name + "_body", (0.0, 0.0, 0.44), (2.40, 0.78, 0.86), body_mat, bevel=0.03),
        box(name + "_top", (0.0, -0.02, 0.90), (2.52, 0.86, 0.07), wood_mat, bevel=0.02),
        box(name + "_sink", (-0.55, 0.0, 0.87), (0.55, 0.42, 0.10), metal, bevel=0.02),
    ]
    for index in range(3):
        x = 0.20 + index * 0.72
        parts.append(
            box(name + "_door%d" % index, (x, -0.40, 0.42), (0.62, 0.04, 0.60), door_mat, bevel=0.02)
        )
        handle = cylinder(
            name + "_handle%d" % index, (x, -0.44, 0.70), 0.014, 0.16, metal,
            rotation=(0, math.radians(90), 0),
        )
        parts.append(handle)
    parts.append(box(name + "_kickGlow", (0.0, -0.40, 0.03), (2.30, 0.03, 0.04), glow))

    # Faucet, bent in two pieces so it reads as a tap from this angle.
    parts.append(cylinder(name + "_faucet", (-0.55, 0.16, 1.05), 0.022, 0.30, metal))
    parts.append(
        cylinder(
            name + "_spout", (-0.55, 0.06, 1.18), 0.018, 0.24, metal,
            rotation=(math.radians(90), 0, 0),
        )
    )

    # Jars: fat rounded boxes in the three accent colours, each with a lid.
    for index, colour in enumerate((MUSTARD, TEAL, ROSE)):
        x = 0.30 + index * 0.30
        jar = flat("Jar%d" % index, colour, roughness=0.35)
        parts.append(box(name + "_jar%d" % index, (x, -0.05, 1.10), (0.16, 0.16, 0.22), jar, bevel=0.05))
        parts.append(
            cylinder(
                name + "_jarLid%d" % index, (x, -0.05, 1.23), 0.085, 0.05, wood_mat
            )
        )
    attach(parts, counter_root)
    return counter_root


def build_pendant_lamp(at=(0.02, 0.10, 1.60), name="Pendant"):
    """The warm light over the action, and the cartoon's brightest shape."""
    shade = flat("LampShade", CHALK, roughness=0.45)
    inside = make_material(
        "LampInside", MUSTARD, roughness=0.6, emission=MUSTARD, emission_strength=6.0
    )
    bulb_mat = make_material(
        "LampBulb", CHALK, roughness=0.4, emission=CHALK, emission_strength=14.0
    )
    metal = make_material("LampBrass", BRASS, roughness=0.3, metallic=1.0)

    lamp_root = root(name, at)
    parts = [
        cone(name + "_shade", (0.0, 0.0, 0.0), 0.24, 0.09, 0.20, shade),
        cone(name + "_inside", (0.0, 0.0, -0.02), 0.21, 0.08, 0.17, inside),
        cylinder(name + "_cord", (0.0, 0.0, 0.62), 0.006, 1.00, metal),
        ellipsoid(name + "_bulb", (0.0, 0.0, -0.10), (0.055, 0.055, 0.055), bulb_mat),
        torus(name + "_ring", (0.0, 0.0, -0.10), 0.235, 0.014, metal),
    ]
    attach(parts, lamp_root)
    return lamp_root


def build_dust_motes(count=52, name="Dust"):
    """Floating dust that catches the window light; cheap, and it fills air."""
    mat = make_material(
        "DustMote", CHALK, roughness=0.9, emission=CHALK, emission_strength=0.8
    )
    motes_root = root(name + "_root", (0.0, 0.0, 0.0))
    motes = []
    for index in range(count):
        # A fixed spread, so two renders of the same frame look the same.
        angle = index * 2.399963
        radius = 0.20 + 0.05 * index
        location = (
            math.cos(angle) * radius,
            math.sin(angle) * radius * 0.6 + 0.05,
            0.10 + 0.85 * ((index * 7) % 11) / 11.0,
        )
        mote = ellipsoid(
            name + "_mote%d" % index, location,
            (0.008, 0.008, 0.008), mat, segments=12, rings=8,
        )
        motes.append(mote)
    attach(motes, motes_root)
    return motes_root


def build_sparkle(at=(0.0, 0.0, 0.2), name="Sparkle"):
    """A four-point cartoon star, keyed up for the bump and the pop-out."""
    mat = make_material(
        "SparkleGlow", MUSTARD, roughness=0.5, emission=MUSTARD, emission_strength=9.0
    )
    sparkle_root = root(name, at)
    parts = []
    for index, rotation in enumerate(((0, 0, 0), (0, 0, 45), (0, 0, 90), (0, 0, 135))):
        arm = box(
            name + "_arm%d" % index, (0.0, 0.0, 0.0), (0.20, 0.012, 0.012), mat,
            rotation=(0.0, 0.0, math.radians(rotation[2])),
        )
        parts.append(arm)
    attach(parts, sparkle_root)
    sparkle_root.scale = (0.001, 0.001, 0.001)
    return sparkle_root


def build_cartoon_kitchen():
    """The whole set in one call, for the episode scripts."""
    build_cartoon_floor()
    build_cartoon_wall()
    build_cartoon_counter()
    build_pendant_lamp()
    return build_dust_motes()


def build_cartoon_lighting(key_energy=180.0):
    """Warm key from the window side, cool fill, pink rim, brighter sky."""
    world = bpy.data.worlds.new("CartoonWorld")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (0.55, 0.62, 0.68, 1.0)
    background.inputs[1].default_value = 0.65
    bpy.context.scene.world = world

    key = bpy.data.lights.new("Key", "AREA")
    key.energy = key_energy
    key.size = 2.2
    key.color = (1.0, 0.93, 0.82)
    key_obj = bpy.data.objects.new("Key", key)
    key_obj.location = (-1.30, -1.10, 1.70)
    key_obj.rotation_euler = (math.radians(46), 0.0, math.radians(-48))
    bpy.context.collection.objects.link(key_obj)

    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = key_energy * 0.30
    fill.size = 2.6
    fill.color = (0.72, 0.86, 1.0)
    fill_obj = bpy.data.objects.new("Fill", fill)
    fill_obj.location = (1.60, -0.90, 0.90)
    fill_obj.rotation_euler = (math.radians(74), 0.0, math.radians(58))
    bpy.context.collection.objects.link(fill_obj)

    rim = bpy.data.lights.new("Rim", "AREA")
    rim.energy = key_energy * 0.55
    rim.size = 1.2
    rim.color = (1.0, 0.58, 0.86)
    rim_obj = bpy.data.objects.new("Rim", rim)
    rim_obj.location = (0.70, 1.90, 1.30)
    rim_obj.rotation_euler = (math.radians(64), 0.0, math.radians(146))
    bpy.context.collection.objects.link(rim_obj)
    return key_obj, fill_obj, rim_obj
