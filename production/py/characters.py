"""Blop and Blip as procedural meshes, built to brand/character-lock.md.

No armatures anywhere: every part is a rigid mesh parented to one root empty
per character, so a shot only animates empties and object transforms. That is
the whole reason this pipeline works without a viewport.

Units are metres. Both characters stand on z = 0 and face -Y (towards the
default camera in the render scripts).

    from characters import build_blop, build_blip, make_material

The return value is a dict of the named parts, so a shot can grab
``blip["head"]`` or ``blop["eyes"]`` and keyframe them.
"""

import math

import bpy
from mathutils import Matrix

def srgb(color, alpha=1.0):
    """Brand colours are quoted as sRGB hex; Blender sockets want linear.

    Feeding hex values straight in is why the first renders looked pale: every
    colour was being read as if it were already linear.
    """

    def convert(value):
        value = max(0.0, min(1.0, value))
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return (convert(color[0]), convert(color[1]), convert(color[2]), alpha)


# Locked palette — brand/character-lock.md
BLOP_BODY = srgb((0.561, 0.878, 0.788))    # #8FE0C9
BLOP_CORE = srgb((0.984, 0.929, 0.796))    # #FBEDCB
BLOP_EYE = srgb((0.996, 0.976, 0.925))
BLOP_IRIS = srgb((0.910, 0.635, 0.235))    # #E8A23C
BLOP_DARK = srgb((0.090, 0.075, 0.070))
BLIP_COPPER = srgb((0.871, 0.541, 0.298))  # #DE8A4C
BLIP_JOINT = srgb((0.231, 0.251, 0.278))   # #3B4047
BLIP_LENS = srgb((0.353, 0.714, 0.941))    # #5AB6F0

# Silhouette targets from the lock: Blop is wider than he is tall, Blip is
# taller and narrower. Keep these two numbers in sync with the doc.
BLOP_HEIGHT = 0.25
BLIP_HEIGHT = 0.30


# --- small helpers -------------------------------------------------------


def set_input(bsdf, name, value):
    """Principled BSDF sockets moved between versions; set what exists."""
    socket = bsdf.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def make_material(
    name,
    color,
    roughness=0.4,
    metallic=0.0,
    subsurface=0.0,
    emission=None,
    emission_strength=2.0,
    transmission=0.0,
    ior=1.45,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_input(bsdf, "Base Color", color)
    set_input(bsdf, "Roughness", roughness)
    set_input(bsdf, "Metallic", metallic)
    set_input(bsdf, "IOR", ior)
    # 3.x calls it "Subsurface", 4.x splits it into weight and radius
    set_input(bsdf, "Subsurface", subsurface)
    set_input(bsdf, "Subsurface Weight", subsurface)
    # Same story for transmission
    set_input(bsdf, "Transmission", transmission)
    set_input(bsdf, "Transmission Weight", transmission)
    if emission is not None:
        set_input(bsdf, "Emission", emission)
        set_input(bsdf, "Emission Color", emission)
        set_input(bsdf, "Emission Strength", emission_strength)
    return mat


def _activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _finish(obj, name, mat, smooth=True, scale=None):
    obj.name = name
    if scale is not None:
        obj.scale = scale
        _activate(obj)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if smooth:
        _activate(obj)
        bpy.ops.object.shade_smooth()
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def ellipsoid(name, location, radii, mat, segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, radius=1.0, location=location
    )
    return _finish(bpy.context.object, name, mat, scale=radii)


def cylinder(name, location, radius, depth, mat, rotation=(0, 0, 0), vertices=64, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = name
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def torus(name, location, major, minor, mat, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, location=location, rotation=rotation
    )
    return _finish(bpy.context.object, name, mat)


def curve_line(name, points, thickness, mat):
    """A bent tube through the given points — used for mouths and brows."""
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = thickness
    data.bevel_resolution = 2
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co in zip(spline.bezier_points, points):
        point.co = co
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def _parent(children, parent):
    """Parent keeping the part's own local transform.

    The parent inverse must stay identity: the parts are modelled at
    origin-relative coordinates, so the root's own location is what places the
    whole character. Setting the inverse to the root's world matrix would
    cancel that, and every character would sit at the origin.
    """
    for child in children:
        child.parent = parent
        child.matrix_parent_inverse = Matrix.Identity(4)


def _pivot(name, at):
    """An empty to rotate a limb around, placed at the joint."""
    return _root(name, at)


def _attach(children, pivot):
    """Parent to a pivot so the part keeps its place but turns about the joint."""
    offset = Matrix.Translation(-pivot.location)
    for child in children:
        child.parent = pivot
        child.matrix_parent_inverse = offset


def _root(name, location):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = location
    root.empty_display_size = 0.05
    return root


# --- Blop ----------------------------------------------------------------


def build_blop(at=(0.0, 0.0, 0.0), name="Blop", body_mat=None, core_mat=None):
    """Mint jelly: one egg body, no neck, eyes on the front, two round feet.

    The face sits at y = -0.12 because -Y is forward. Eyes are their own empty
    (``blop["eyes"]``) so a shot can squash the body without squashing them.
    """
    if body_mat is None:
        body_mat = make_material(
            "BlopBody", BLOP_BODY, roughness=0.16, subsurface=0.35, transmission=0.55, ior=1.35
        )
    if core_mat is None:
        core_mat = make_material(
            "BlopCore", BLOP_CORE, roughness=0.6, emission=BLOP_CORE, emission_strength=1.6
        )
    eye_mat = make_material("BlopEye", BLOP_EYE, roughness=0.25)
    iris_mat = make_material("BlopIris", BLOP_IRIS, roughness=0.3)
    dark_mat = make_material("BlopDark", BLOP_DARK, roughness=0.35)
    shine_mat = make_material(
        "BlopShine", (1.0, 1.0, 1.0, 1.0), emission=(1.0, 1.0, 1.0, 1.0), emission_strength=3.0
    )

    root = _root(name, at)
    parts = []

    # Body: 0.28 wide, 0.25 tall, sitting just off the floor.
    body = ellipsoid(
        name + "_body", (0.0, 0.0, 0.118), (0.140, 0.132, 0.120), body_mat
    )
    parts.append(body)

    # Inner glow, visible through the jelly skin.
    core = ellipsoid(name + "_core", (0.0, -0.01, 0.100), (0.085, 0.080, 0.068), core_mat)
    parts.append(core)

    # Feet: two round pads that poke out at the front bottom.
    feet = {}
    for side, x in (("l", -0.062), ("r", 0.062)):
        foot = ellipsoid(name + "_foot_" + side, (x, -0.030, 0.030), (0.048, 0.058, 0.030), body_mat)
        feet[side] = foot
        parts.append(foot)

    # Arms: short bumps with no fingers, one each side.
    arms = {}
    for side, x in (("l", -0.136), ("r", 0.136)):
        arm = ellipsoid(name + "_arm_" + side, (x, -0.010, 0.128), (0.046, 0.042, 0.038), body_mat)
        arm.rotation_euler = (0.0, math.radians(18 if x > 0 else -18), 0.0)
        arms[side] = arm
        parts.append(arm)

    # Face on its own empty, so it stays readable during a squash.
    face = _root(name + "_face", (0.0, 0.0, 0.0))
    eyes = _root(name + "_eyes", (0.0, 0.0, 0.0))
    face_parts = []

    for side, x in (("l", -0.052), ("r", 0.052)):
        eye_parts = []
        eye_parts.append(
            ellipsoid(name + "_eye_" + side, (x, -0.104, 0.152), (0.042, 0.032, 0.048), eye_mat)
        )
        eye_parts.append(
            ellipsoid(name + "_iris_" + side, (x, -0.128, 0.150), (0.026, 0.016, 0.028), iris_mat)
        )
        eye_parts.append(
            ellipsoid(name + "_pupil_" + side, (x, -0.138, 0.150), (0.013, 0.010, 0.015), dark_mat)
        )
        eye_parts.append(
            ellipsoid(
                name + "_shine_" + side,
                (x + 0.010, -0.142, 0.161),
                (0.007, 0.005, 0.007),
                shine_mat,
                segments=16,
                rings=8,
            )
        )
        _parent(eye_parts, eyes)
        face_parts.extend(eye_parts)

    # Mouth: one soft upward line, no lips.
    mouth = curve_line(
        name + "_mouth",
        [(-0.024, -0.126, 0.096), (0.0, -0.134, 0.088), (0.024, -0.126, 0.096)],
        0.0035,
        dark_mat,
    )
    face_parts.append(mouth)

    _parent(face_parts, face)
    _parent([face], root)
    _parent(parts, root)

    return {
        "root": root,
        "body": body,
        "core": core,
        "face": face,
        "eyes": eyes,
        "mouth": mouth,
        "arm_l": arms["l"],
        "arm_r": arms["r"],
        "foot_l": feet["l"],
        "foot_r": feet["r"],
    }


# --- Blip ----------------------------------------------------------------


def build_blip(at=(0.0, 0.0, 0.0), name="Blip"):
    """Brushed copper robot: spherical head, one lens, brows, status antenna.

    Everything is rigid, so there is no skinning anywhere. The five things a
    shot needs to touch are returned by name.
    """
    copper = make_material("BlipCopper", BLIP_COPPER, roughness=0.34, metallic=1.0)
    joint = make_material("BlipJoint", BLIP_JOINT, roughness=0.55, metallic=1.0)
    lens_glass = make_material(
        "BlipLensGlass",
        BLIP_LENS,
        roughness=0.06,
        emission=BLIP_LENS,
        emission_strength=0.7,
    )
    # The pupil is dark glass with a blue glow: at 6.0 it blew out to white.
    pupil_mat = make_material(
        "BlipPupil",
        srgb((0.10, 0.32, 0.50)),
        roughness=0.15,
        emission=BLIP_LENS,
        emission_strength=1.4,
    )
    status = make_material(
        "BlipStatus", BLIP_LENS, roughness=0.2, emission=BLIP_LENS, emission_strength=6.0
    )

    root = _root(name, at)
    parts = []

    # Boots and legs: dark angled joints with copper boots.
    legs = {}
    for side, x in (("l", -0.046), ("r", 0.046)):
        leg_parts = []
        leg_parts.append(
            ellipsoid(name + "_boot_" + side, (x, -0.010, 0.028), (0.038, 0.050, 0.028), copper)
        )
        leg_parts.append(
            cylinder(
                name + "_leg_" + side,
                (x, 0.0, 0.078),
                0.014,
                0.070,
                joint,
                rotation=(0, math.radians(4 if x > 0 else -4), 0),
                bevel=0.004,
            )
        )
        leg_parts.append(
            ellipsoid(name + "_knee_" + side, (x, 0.0, 0.112), (0.020, 0.020, 0.020), joint)
        )
        # A hip pivot so a step rotates the whole leg, not the knee in place.
        hip = _pivot(name + "_hip_" + side, (x, 0.0, 0.115))
        _attach(leg_parts, hip)
        legs[side] = hip
        parts.append(hip)

    # Body: a short copper drum, one panel ring.
    body = cylinder(name + "_body", (0.0, 0.0, 0.163), 0.055, 0.088, copper, bevel=0.010)
    parts.append(body)
    parts.append(torus(name + "_waist", (0.0, 0.0, 0.126), 0.052, 0.006, joint))
    parts.append(ellipsoid(name + "_shoulder_l", (-0.062, 0.0, 0.196), (0.022, 0.022, 0.022), joint))
    parts.append(ellipsoid(name + "_shoulder_r", (0.062, 0.0, 0.196), (0.022, 0.022, 0.022), joint))

    # Arms hang down, claws at the end, on a shoulder pivot.
    arms = {}
    for side, x in (("l", -0.074), ("r", 0.074)):
        arm_parts = []
        arm_parts.append(
            cylinder(
                name + "_arm_" + side,
                (x, -0.004, 0.163),
                0.012,
                0.062,
                joint,
                rotation=(0, math.radians(-6 if x > 0 else 6), 0),
                bevel=0.003,
            )
        )
        arm_parts.append(
            ellipsoid(name + "_wrist_" + side, (x, -0.004, 0.126), (0.016, 0.016, 0.016), joint)
        )
        for finger in (-1, 0, 1):
            arm_parts.append(
                cylinder(
                    name + "_claw%d_%s" % (finger, side),
                    (x + finger * 0.010, -0.012, 0.108),
                    0.005,
                    0.030,
                    copper,
                    rotation=(math.radians(14 * finger), 0, 0),
                    vertices=8,
                )
            )
        shoulder = _pivot(name + "_shoulder_" + side, (x, -0.004, 0.196))
        _attach(arm_parts, shoulder)
        arms[side] = shoulder
        parts.append(shoulder)

    # Head: one sphere, one big lens, two disc ears.
    head = ellipsoid(name + "_head", (0.0, 0.0, 0.250), (0.056, 0.056, 0.055), copper)
    parts.append(head)
    parts.append(torus(name + "_lensring", (0.0, -0.049, 0.252), 0.034, 0.008, joint,
                       rotation=(math.radians(90), 0, 0)))
    lens = cylinder(
        name + "_lens", (0.0, -0.055, 0.252), 0.031, 0.012, lens_glass,
        rotation=(math.radians(90), 0, 0),
    )
    parts.append(lens)
    pupil = ellipsoid(name + "_pupil", (0.0, -0.062, 0.252), (0.016, 0.008, 0.016), pupil_mat)
    parts.append(pupil)
    for side, x in (("l", -0.055), ("r", 0.055)):
        parts.append(
            cylinder(
                name + "_ear_" + side,
                (x, 0.0, 0.250),
                0.020,
                0.010,
                joint,
                rotation=(0, math.radians(90), 0),
            )
        )

    # Brows: the cheapest emotion this character has.
    brows = _root(name + "_brows", (0.0, 0.0, 0.0))
    brow_parts = []
    for side, x in (("l", -0.024), ("r", 0.024)):
        brow_parts.append(
            curve_line(
                name + "_brow_" + side,
                [(x - 0.017, -0.046, 0.286), (x, -0.050, 0.291), (x + 0.017, -0.046, 0.286)],
                0.0045,
                joint,
            )
        )
    _parent(brow_parts, brows)
    parts.append(brows)

    # Antenna: status light that carries the emotion in a small silhouette.
    parts.append(cylinder(name + "_antenna", (0.0, 0.0, 0.322), 0.004, 0.058, joint, vertices=12))
    tip = ellipsoid(name + "_tip", (0.0, 0.0, 0.356), (0.013, 0.013, 0.013), status)
    parts.append(tip)

    _parent(parts, root)

    return {
        "root": root,
        "body": body,
        "head": head,
        "lens": lens,
        "pupil": pupil,
        "brows": brows,
        "tip": tip,
        "status": status,
        "arm_l": arms["l"],
        "arm_r": arms["r"],
        "leg_l": legs["l"],
        "leg_r": legs["r"],
    }


# --- shared behaviour ----------------------------------------------------


def set_status(blip, color, strength=6.0):
    """Drive the antenna tip: blue calm, red fear, dark grief."""
    mat = blip["status"]
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_input(bsdf, "Base Color", color)
    set_input(bsdf, "Emission Color", color)
    set_input(bsdf, "Emission", color)
    set_input(bsdf, "Emission Strength", strength)
