"""Deterministic motion recipes shared by the builder and verifier."""
import math
from mathutils import Vector


def clamp01(x):
    return max(0.0, min(1.0, x))


def smoother(x):
    x = clamp01(x)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def smooth(x):
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


FRAME_START = 1
FRAME_END = 288
FPS = 24

ROOT_HOVER = 0.075
# v2 rework: the studio floor mesh's top plane is at z=-0.00005 m in the
# authored scene.  With the root at rest z=0 the evaluated rubber foot pads
# already meet that plane; the former 0.025 m parked hover left a real 25.05 mm
# air gap.  Drive the settled root to the measured plane, not into the floor.
# (The hidden rigid twin keeps its own z=0 proxy plane; this is a world-space
# remap of the sampled normalized drop, not a claim that Bullet changed.)
FLOOR_TOP_Z = -0.00005
ROOT_RELEASE = FLOOR_TOP_Z
V2_REWORK = "20261219_5656_rework_v2"
RELEASE_FRAME = 276
RIGID_START_FRAME = 252

LAYER_OFFSETS = {
    "GLASS": 0.255,
    "ELECTRODES": 0.205,
    "LCD": 0.155,
    "PCB": 0.092,
    "SENSORS": 0.040,
    "HOUSING": 0.0,
    # v2 rework: the four rubber feet and four steel fasteners are already in
    # their assembled world positions beneath the housing.  Exploding them
    # downwards detached the pads from the base and made the screw/pad pairs
    # read as loose shrapnel.  Keep both layers rigidly attached to the
    # housing in v2; the internal stack above them still separates in order.
    "FEET": 0.0,
    "FASTENERS": 0.0,
}

# (layer, explode start, explode end, return start, return end)
LAYER_WINDOWS = {
    "HOUSING": (49, 49, 276, 276),
    "GLASS": (49, 88, 250, 275),
    "ELECTRODES": (64, 102, 238, 263),
    "LCD": (78, 115, 230, 255),
    "PCB": (92, 127, 222, 246),
    "SENSORS": (105, 138, 217, 241),
    "FEET": (116, 141, 217, 244),
    "FASTENERS": (121, 145, 217, 247),
}


def root_z(frame):
    if frame <= 49:
        return 0.0
    if frame < 102:
        return ROOT_HOVER * smoother((frame - 49) / 53.0)
    if frame <= RIGID_START_FRAME:
        return ROOT_HOVER
    if frame < RELEASE_FRAME:
        return ROOT_HOVER + (ROOT_RELEASE - ROOT_HOVER) * smoother(
            (frame - RIGID_START_FRAME) / float(RELEASE_FRAME - RIGID_START_FRAME))
    return ROOT_RELEASE


def layer_offset(frame, layer):
    amp = LAYER_OFFSETS[layer]
    if amp == 0.0:
        return 0.0
    es, ee, rs, re = LAYER_WINDOWS[layer]
    if frame < es:
        return 0.0
    if frame <= ee:
        return amp * smoother((frame - es) / float(ee - es))
    if frame < rs:
        return amp
    if frame <= re:
        return amp * (1.0 - smoother((frame - rs) / float(re - rs)))
    return 0.0


def hermite(frame, frames, values):
    """C1 cubic Hermite through (frame_i, Vector-ish values_i)."""
    n = len(frames)
    if frame <= frames[0]:
        return values[0].copy()
    if frame >= frames[-1]:
        return values[-1].copy()
    for i in range(n - 1):
        if frames[i] <= frame <= frames[i + 1]:
            f0, f1 = frames[i], frames[i + 1]
            dt = float(f1 - f0)
            s = (frame - f0) / dt
            v0, v1 = values[i], values[i + 1]
            if i == 0:
                m0 = (v1 - v0) * 0.0
            else:
                m0 = (v1 - values[i - 1]) * (dt / float(f1 - frames[i - 1]))
            if i + 1 == n - 1:
                m1 = (v1 - v0) * 0.0
            else:
                m1 = (values[i + 2] - v0) * (dt / float(frames[i + 2] - f0))
            s2, s3 = s * s, s * s * s
            return (v0 * (2 * s3 - 3 * s2 + 1) + m0 * (s3 - 2 * s2 + s) +
                    v1 * (-2 * s3 + 3 * s2) + m1 * (s3 - s2))
    return values[-1].copy()


CAMERA_KEYS = [
    (1, (-0.018, -0.667, 0.209), (0.0, 0.0, 0.020)),
    (25, (-0.015, -0.678, 0.211), (0.0, 0.0, 0.020)),
    (49, (-0.011, -0.665, 0.209), (0.0, 0.0, 0.020)),
    (86, (0.339, -1.042, 0.400), (0.0, 0.0, 0.185)),
    (145, (0.714, -1.058, 0.458), (0.0, 0.0, 0.169)),
    (217, (1.135, -0.552, 0.408), (0.0, 0.0, 0.170)),
    (238, (0.914, -0.883, 0.400), (0.0, 0.0, 0.168)),
    (250, (0.6207, -1.0753, 0.385), (0.0, 0.0, 0.171)),
    (254, (0.4484, -1.1088, 0.370), (0.0, 0.0, 0.165)),
    (258, (0.3519, -1.1490, 0.335), (0.0, 0.0, 0.158)),
    (263, (0.1156, -0.8132, 0.285), (0.0, 0.0, 0.110)),
    (270, (0.030, -0.625, 0.225), (0.0, 0.0, 0.050)),
    (278, (0.012, -0.605, 0.192), (0.0, 0.0, 0.022)),
    (288, (0.0062, -0.616, 0.191), (0.0, 0.0, 0.021)),
]


SWEEP_KEYS = [
    (1, -0.250), (49, 0.240), (90, 0.100), (145, -0.150),
    (217, 0.080), (258, 0.200), (288, -0.160),
]

EMISSION_KEYS = [
    (1, 4.8), (49, 4.8), (76, 0.62), (250, 0.58),
    (281, 5.4), (288, 5.2),
]


def sweep_x(frame):
    fs = [k[0] for k in SWEEP_KEYS]
    vs = [Vector((k[1], 0.0)) for k in SWEEP_KEYS]
    return hermite(frame, fs, vs).x


def emission_strength(frame):
    fs = [k[0] for k in EMISSION_KEYS]
    vs = [Vector((k[1], 0.0)) for k in EMISSION_KEYS]
    return hermite(frame, fs, vs).x
