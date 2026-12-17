#!/usr/bin/env python3
"""
Generate portrait-data.js for the Living ASCII Portrait wallpaper from a
cut-out portrait PNG (RGBA, transparent background).

The renderer (wallpaper.js) expects, per grid cell:
  [col, row, charIdx, lum, region, hairWeight*100, hairStrand, hairZone, uOrEdge, vInt]
regions: 1 hair, 2 face, 3 left eye, 4 right eye, 5 bindi, 6 hand, 7 body

Usage: gen_portrait.py <input.png> <out_dir>
Writes <out_dir>/portrait-data.js and <out_dir>/source.png (padded canvas).
"""
import json
import sys
import os
import numpy as np
from PIL import Image

SRC = sys.argv[1]
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)

# ---- Canvas layout -------------------------------------------------------
# The renderer is tuned for a landscape canvas with the figure on the right
# and black space on the left, so the portrait is placed on a 1600x960 canvas.
CANVAS_W, CANVAS_H = 1600, 960
COLS, ROWS = 360, 152
RAMP = " .,:;-~=+*!?#%@08&$"
RAMP_LEN = len(RAMP)

# ---- Load ----------------------------------------------------------------
im = Image.open(SRC).convert("RGBA")
sub = np.array(im).astype(np.float32)          # subject coords (H, W, 4)
SH, SW = sub.shape[:2]
OFFX = CANVAS_W - SW - 100                      # right-aligned with a 100px margin
OFFY = 0

canvas_rgba = np.zeros((CANVAS_H, CANVAS_W, 4), np.uint8)
canvas_rgba[OFFY:OFFY + SH, OFFX:OFFX + SW] = sub.astype(np.uint8)
Image.fromarray(canvas_rgba, "RGBA").save(os.path.join(OUT, "source.png"))

R, G, B, A = sub[..., 0], sub[..., 1], sub[..., 2], sub[..., 3]
fg = A >= 128
Y = 0.299 * R + 0.587 * G + 0.114 * B

# HSV
mx = np.maximum(np.maximum(R, G), B) / 255.0
mn = np.minimum(np.minimum(R, G), B) / 255.0
dl = mx - mn + 1e-6
Rn, Gn, Bn = R / 255.0, G / 255.0, B / 255.0
h = np.where(mx == Rn, ((Gn - Bn) / dl) % 6,
     np.where(mx == Gn, (Bn - Rn) / dl + 2, (Rn - Gn) / dl + 4)) * 60.0
s = np.where(mx > 0, dl / (mx + 1e-6), 0)
v = mx

# ---- Pixel classes (subject coords) --------------------------------------
# Skin: warm, hue ~ 0-40 deg, moderate saturation, not too dark.
skin = fg & (R > G) & (G >= B - 6) & ((R - G) >= 8) & (h <= 40) & (s > 0.12) & (s < 0.62) & (v > 0.24)
# Pink clothing: blue channel >= green, strong red.
pink = fg & (B >= G - 2) & (R > G + 25) & (s > 0.18) & ~skin
# Dark hair (low value, not skin/pink)
dark = fg & (Y < 98) & ~skin & ~pink

# Face ellipse (subject coords) - covers forehead, cheeks, chin
FACE_CX, FACE_CY, FACE_RX, FACE_RY = 272.0, 495.0, 122.0, 165.0
yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
face_ell = ((xx - FACE_CX) / FACE_RX) ** 2 + ((yy - FACE_CY) / FACE_RY) ** 2 <= 1.0

# Eyes (subject coords): centre, radii
EYES = {
    "left":  dict(cx=197.0, cy=459.0, rx=24.0, ry=14.0),   # image-left eye (subject's right)
    "right": dict(cx=311.0, cy=466.0, rx=30.0, ry=15.0),   # image-right eye (subject's left)
}

# Region per pixel (subject coords): 1 hair, 2 face, 6 hand, 7 body
region_px = np.zeros((SH, SW), np.uint8)
hand_box = (xx < 310) & (yy < 480)
region_px[fg] = 7
region_px[fg & hand_box] = 6
region_px[fg & skin & ~face_ell & ~hand_box] = 7
region_px[fg & skin & face_ell] = 2
region_px[fg & skin & hand_box & ~face_ell] = 6
# Dark pixels: hair outside the face, eyes/brows/lashes inside it
hair_px = dark & (~face_ell | (yy < 335))
region_px[hair_px] = 1
region_px[fg & face_ell & ~hair_px & ~(skin)] = 2   # brows, lashes, shadows -> face
region_px[fg & face_ell & ~hair_px & (region_px == 1)] = 2
region_px[fg & pink] = 7
region_px[fg & ~skin & ~pink & ~dark & face_ell] = 2

# ---- Build per-canvas-pixel arrays ---------------------------------------
cw = CANVAS_W / COLS
ch = CANVAS_H / ROWS
cy_, cx_ = np.mgrid[0:CANVAS_H, 0:CANVAS_W]
col_of = np.clip((cx_ / cw).astype(np.int32), 0, COLS - 1)
row_of = np.clip((cy_ / ch).astype(np.int32), 0, ROWS - 1)
cell_id = (row_of * COLS + col_of).ravel()
NC = COLS * ROWS

# Work in canvas coords by padding subject arrays onto canvas
def to_canvas(arr, fill=0):
    out = np.full((CANVAS_H, CANVAS_W), fill, dtype=arr.dtype)
    out[OFFY:OFFY + SH, OFFX:OFFX + SW] = arr
    return out

fg_c = to_canvas(fg.astype(np.uint8)).astype(bool)
Y_c = to_canvas(Y, 0)
reg_c = to_canvas(region_px, 0)
sx = cx_.astype(np.float32) - OFFX   # subject-relative coords
sy = cy_.astype(np.float32) - OFFY

cnt_all = np.bincount(cell_id, minlength=NC).astype(np.float64)
cnt_fg = np.bincount(cell_id, weights=fg_c.ravel().astype(np.float64), minlength=NC)
ysum = np.bincount(cell_id, weights=(Y_c * fg_c).ravel(), minlength=NC)
ycount = np.maximum(cnt_fg, 1)
ymean = ysum / ycount

# Majority region per cell (among foreground pixels)
reg_votes = np.zeros((NC, 8), np.float64)
for r in (1, 2, 6, 7):
    m = (reg_c == r) & fg_c
    reg_votes[:, r] = np.bincount(cell_id, weights=m.ravel().astype(np.float64), minlength=NC)
cell_reg = reg_votes.argmax(axis=1)
cell_reg[cnt_fg == 0] = 0

# Keep cells that are mostly covered by the figure
coverage = cnt_fg / np.maximum(cnt_all, 1)
keep = coverage >= 0.40

# Cell centres in subject coords
ccol = np.arange(NC) % COLS
crow = np.arange(NC) // COLS
cx_mid = (ccol + 0.5) * cw - OFFX
cy_mid = (crow + 0.5) * ch - OFFY

# Eye assignment by ellipse membership of the cell centre
eye_uv = {}
for name, e in EYES.items():
    du = (cx_mid - e["cx"]) / e["rx"]
    dv = (cy_mid - e["cy"]) / e["ry"]
    inside = (du * du + dv * dv) <= 1.35 ** 2
    eye_uv[name] = (du, dv, inside)

# Hair zone from position: 0 crown, 1 image-left cascade, 2 image-right cascade
def hair_zone_for(x, y):
    if y < 340:
        return 0
    return 1 if x < 262 else 2

# ---- Assemble cells -------------------------------------------------------
fg_vals = Y[fg]
LO, HI = float(np.percentile(fg_vals, 1.0)), float(np.percentile(fg_vals, 99.5))
GAMMA = 0.72

cells = []
hair_index_map = {}
rng = np.random.default_rng(7)

def strand_for(c, r):
    return int((c * 0.37 + r * 0.19) % 13)

for i in range(NC):
    if not keep[i]:
        continue
    col, row = int(ccol[i]), int(crow[i])
    reg = int(cell_reg[i])
    # Levels stretch over the figure's own luminance range, then a mild gamma
    # lift so skin midtones read as bright, as in the original portrait.
    t = float(np.clip((ymean[i] - LO) / (HI - LO), 0.0, 1.0)) ** GAMMA
    lum = int(round(57 + t * 182.0))
    lum = max(57, min(239, lum))
    idx = int(min(17, max(0, np.floor((lum - 57) / 182.0 * 17.0))))

    # Eye override
    eye_name = None
    u_out = 0
    v_out = 0
    for name in ("left", "right"):
        du, dv, inside = eye_uv[name]
        if inside[i]:
            eye_name = name
            u_out = int(round(float(np.clip(du[i], -1.2, 1.2)) * 100))
            v_out = int(round(float(np.clip(dv[i], -1.2, 1.2)) * 100))
            break

    if eye_name is not None:
        region = 3 if eye_name == "left" else 4
        cells.append([col, row, idx, lum, region, 0, 0, 0, u_out, v_out])
        continue

    if reg == 1:  # hair
        x = cx_mid[i] / SW
        y = cy_mid[i]
        zone = hair_zone_for(cx_mid[i], y)
        # Flow weight grows toward the hair ends
        yn = float(np.clip((y - 190.0) / 770.0, 0, 1))
        hw = 0.18 + 0.62 * yn + 0.2 * (rng.random() - 0.5)
        hw = int(round(float(np.clip(hw, 0.05, 1.0)) * 100))
        hs = strand_for(col, row)
        cells.append([col, row, idx, lum, 1, hw, hs, zone, 0, 0])   # edge flag fixed below
    else:
        cells.append([col, row, idx, lum, reg if reg in (2, 6, 7) else 7, 0, 0, 0, 0, 0])

# Hair edge flag: hair cell with a non-hair neighbour (or no cell) on any side
grid = {}
for c in cells:
    grid[(c[0], c[1])] = c
for c in cells:
    if c[4] != 1:
        continue
    edge = 0
    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        n = grid.get((c[0] + dc, c[1] + dr))
        if n is None or n[4] != 1:
            edge = 1
            break
    c[8] = edge

# ---- Eye & face metadata (normalised to canvas) ---------------------------
def norm_eye(e):
    return dict(
        cx=(OFFX + e["cx"]) / CANVAS_W,
        cy=(OFFY + e["cy"]) / CANVAS_H,
        rx=e["rx"] / CANVAS_W,
        ry=e["ry"] / CANVAS_H,
    )

FACE_CENTER = [(OFFX + 255.0) / CANVAS_W, (OFFY + 500.0) / CANVAS_H]

data = {
    "cols": COLS,
    "rows": ROWS,
    "srcW": CANVAS_W,
    "srcH": CANVAS_H,
    "ramp": RAMP,
    "faceCenter": FACE_CENTER,
    "eyes": {"left": norm_eye(EYES["left"]), "right": norm_eye(EYES["right"])},
    "cells": cells,
}

with open(os.path.join(OUT, "portrait-data.js"), "w") as f:
    f.write("// Auto-generated by the batch builder\n")
    f.write("window.PORTRAIT_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")

# ---- Diagnostics ----------------------------------------------------------
from collections import Counter
print("cells:", len(cells))
print("regions:", Counter(c[4] for c in cells))
print("hair zones:", Counter(c[7] for c in cells if c[4] == 1))
print("hair edges:", sum(1 for c in cells if c[4] == 1 and c[8] == 1))
print("eye cells:", Counter(c[4] for c in cells if c[4] in (3, 4)))
print("lum range:", min(c[3] for c in cells), max(c[3] for c in cells))
print("offset:", OFFX, OFFY, "face center:", FACE_CENTER)
