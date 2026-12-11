#!/usr/bin/env python3
"""Generate the 3 a.m. fridge poker scene at /output/entry.png."""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

W, H = 2048, 2048
OUT_W, OUT_H = 1024, 1024
OUTLINE = (20, 24, 38)
OUT_W_THICK = 11
OUT_W_MED = 8
OUT_W_THIN = 6


def rot_pt(px, py, cx, cy, angle_deg):
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = px - cx, py - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def lerp_color(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(len(c1)))


def draw_outlined_ellipse(draw, bbox, fill, outline=OUTLINE, width=OUT_W_THICK):
    draw.ellipse(bbox, fill=fill, outline=outline, width=width)


def draw_outlined_round_rect(draw, bbox, radius, fill, outline=OUTLINE, width=OUT_W_THICK):
    draw.rounded_rectangle(bbox, radius=radius, fill=fill, outline=outline, width=width)


def draw_outlined_poly(draw, pts, fill, outline=OUTLINE, width=OUT_W_THICK):
    draw.polygon(pts, fill=fill)
    closed = list(pts) + [pts[0]]
    draw.line(closed, fill=outline, width=width, joint="curve")


def draw_z(draw, zx, zy, sz, col=(235, 245, 255), outline_w=11, fill_w=5):
    pts = [(zx, zy), (zx + sz, zy), (zx, zy + sz * 1.15), (zx + sz, zy + sz * 1.15)]
    draw.line(pts, fill=OUTLINE, width=outline_w, joint="miter")
    draw.line(pts, fill=col, width=fill_w, joint="miter")


def draw_eye(draw, cx, cy, rx, ry, look_dx=0, look_dy=0, pupil_scale=0.48, lid_top=0.0, lid_color=None):
    """Draw a bold expressive cartoon eye."""
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 255, 255), outline=OUTLINE, width=OUT_W_MED)
    prx = max(5, int(rx * pupil_scale))
    pry = max(5, int(ry * pupil_scale))
    px = cx + look_dx
    py = cy + look_dy
    draw.ellipse((px - prx, py - pry, px + prx, py + pry), fill=OUTLINE)
    gr = max(3, int(prx * 0.36))
    gx = px - int(prx * 0.35)
    gy = py - int(pry * 0.35)
    draw.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=(255, 255, 255))
    if lid_top > 0 and lid_color is not None:
        draw.pieslice((cx - rx, cy - ry, cx + rx, cy + ry), start=180, end=360, fill=lid_color, outline=OUTLINE, width=OUT_W_MED)
        draw.line([(cx - rx, cy), (cx + rx, cy)], fill=OUTLINE, width=OUT_W_MED)


def draw_pip(draw, cx, cy, size, suit, angle_deg=0):
    """Draw a crisp playing card suit pip (heart, diamond, spade, club)."""
    red = (220, 38, 42)
    black = (22, 24, 34)
    if suit == "diamond":
        pts = [(cx, cy - size), (cx + size * 0.78, cy), (cx, cy + size), (cx - size * 0.78, cy)]
        pts = [rot_pt(x, y, cx, cy, angle_deg) for x, y in pts]
        draw.polygon(pts, fill=red)
    elif suit == "heart":
        pts = [
            (cx, cy + size * 0.95),
            (cx - size * 0.95, cy - size * 0.1),
            (cx - size * 0.55, cy - size * 0.75),
            (cx, cy - size * 0.3),
            (cx + size * 0.55, cy - size * 0.75),
            (cx + size * 0.95, cy - size * 0.1),
        ]
        pts = [rot_pt(x, y, cx, cy, angle_deg) for x, y in pts]
        draw.polygon(pts, fill=red)
        for ox in (-0.42, 0.42):
            lx, ly = rot_pt(cx + ox * size, cy - 0.32 * size, cx, cy, angle_deg)
            r = size * 0.46
            draw.ellipse((lx - r, ly - r, lx + r, ly + r), fill=red)
    elif suit == "spade":
        pts = [
            (cx, cy - size * 0.95),
            (cx + size * 0.88, cy + size * 0.15),
            (cx + size * 0.35, cy + size * 0.52),
            (cx, cy + size * 0.2),
            (cx - size * 0.35, cy + size * 0.52),
            (cx - size * 0.88, cy + size * 0.15),
        ]
        pts = [rot_pt(x, y, cx, cy, angle_deg) for x, y in pts]
        draw.polygon(pts, fill=black)
        stem = [(cx, cy + size * 0.15), (cx + size * 0.35, cy + size * 0.92), (cx - size * 0.35, cy + size * 0.92)]
        stem = [rot_pt(x, y, cx, cy, angle_deg) for x, y in stem]
        draw.polygon(stem, fill=black)
    else:
        for ox, oy in ((0, -0.45), (-0.45, 0.2), (0.45, 0.2)):
            lx, ly = rot_pt(cx + ox * size, cy + oy * size, cx, cy, angle_deg)
            r = size * 0.42
            draw.ellipse((lx - r, ly - r, lx + r, ly + r), fill=black)
        stem = [(cx, cy + size * 0.1), (cx + size * 0.32, cy + size * 0.92), (cx - size * 0.32, cy + size * 0.92)]
        stem = [rot_pt(x, y, cx, cy, angle_deg) for x, y in stem]
        draw.polygon(stem, fill=black)


def draw_card(draw, cx, cy, w, h, angle_deg, suit="heart", double_pip=False):
    """Draw a white rectangular playing card with dark outline and bold red/black pips."""
    hw, hh = w / 2, h / 2
    corners = [
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
    ]
    rcorners = [rot_pt(x, y, cx, cy, angle_deg) for x, y in corners]
    scorners = [(x + 4, y + 6) for x, y in rcorners]
    draw.polygon(scorners, fill=(15, 70, 35))
    draw_outlined_poly(draw, rcorners, fill=(252, 252, 248), outline=OUTLINE, width=OUT_W_MED)

    if double_pip:
        p1x, p1y = rot_pt(cx - hw * 0.48, cy - hh * 0.48, cx, cy, angle_deg)
        p2x, p2y = rot_pt(cx + hw * 0.48, cy + hh * 0.48, cx, cy, angle_deg)
        draw_pip(draw, p1x, p1y, w * 0.17, suit, angle_deg)
        draw_pip(draw, p2x, p2y, w * 0.17, suit, angle_deg + 180)
        draw_pip(draw, cx, cy, w * 0.27, suit, angle_deg)
    else:
        draw_pip(draw, cx, cy, w * 0.30, suit, angle_deg)


def draw_chip(draw, cx, cy, rx, ry, color_main, color_stripe=(248, 248, 244), thick=14):
    """Draw a single 3D poker chip."""
    draw.rectangle((cx - rx, cy, cx + rx, cy + thick), fill=color_main)
    draw.ellipse((cx - rx, cy + thick - ry, cx + rx, cy + thick + ry), fill=color_main, outline=OUTLINE, width=OUT_W_THIN)
    draw.line([(cx - rx, cy), (cx - rx, cy + thick)], fill=OUTLINE, width=OUT_W_THIN)
    draw.line([(cx + rx, cy), (cx + rx, cy + thick)], fill=OUTLINE, width=OUT_W_THIN)
    for sx in (-0.55, 0.0, 0.55):
        x0 = cx + sx * rx - rx * 0.12
        x1 = cx + sx * rx + rx * 0.12
        draw.rectangle((x0, cy + ry * 0.55, x1, cy + thick + ry * 0.55), fill=color_stripe)
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=color_main, outline=OUTLINE, width=OUT_W_THIN)
    irx, iry = rx * 0.62, ry * 0.62
    draw.ellipse((cx - irx, cy - iry, cx + irx, cy + iry), outline=color_stripe, width=5)


def draw_chip_stack(draw, cx, base_y, count, color_main, color_stripe=(248, 248, 244), rx=38, ry=15, step=15, lean_dx=0.0):
    """Draw a stack of poker chips from bottom to top."""
    draw.ellipse((cx - rx - 6, base_y - ry + 8, cx + rx + 10, base_y + ry + 14), fill=(18, 92, 44))
    for i in range(count):
        cy = base_y - i * step
        ox = cx + i * lean_dx
        draw_chip(draw, ox, cy, rx, ry, color_main, color_stripe, thick=step)


def make_radial_glow(size, center, radius, inner_rgba, outer_rgba, aspect_y=1.0):
    """Create a smooth radial/elliptical gradient RGBA image."""
    gw, gh = 256, 256
    small = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    px = small.load()
    cx = center[0] * gw / size[0]
    cy = center[1] * gh / size[1]
    rad = radius * gw / size[0]
    for y in range(gh):
        for x in range(gw):
            d = math.hypot(x - cx, (y - cy) / aspect_y) / rad
            t = min(1.0, max(0.0, d))
            t_smooth = t * t * (3 - 2 * t)
            px[x, y] = lerp_color(inner_rgba, outer_rgba, t_smooth)
    return small.resize(size, Image.Resampling.BILINEAR)


def make_vignette(size, strength=195, color=(8, 14, 34)):
    """Create deep 3 a.m. blue night corner vignette RGBA overlay."""
    gw, gh = 256, 256
    small = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    px = small.load()
    cx, cy = gw / 2.0, gh / 2.0
    max_d = math.hypot(cx, cy)
    for y in range(gh):
        for x in range(gw):
            d = math.hypot(x - cx, y - cy) / max_d
            t = max(0.0, (d - 0.44) / 0.56)
            t = min(1.0, t) ** 1.55
            a = int(strength * t)
            px[x, y] = (color[0], color[1], color[2], a)
    return small.resize(size, Image.Resampling.BILINEAR)


def draw_fridge_interior(img):
    """Draw fridge walls, 3:00 wall clock, top bulb, warm light pool, and two glass shelves."""
    draw = ImageDraw.Draw(img)

    # 1. Outer fridge body frame
    draw.rectangle((0, 0, W, H), fill=(58, 76, 100))

    # 2. Inner back wall with deeper cool blue-grey gradient
    wall_left, wall_top, wall_right, wall_bot = 150, 90, W - 150, H - 55
    top_col = (196, 216, 234)
    bot_col = (108, 134, 166)
    for y in range(wall_top, wall_bot):
        t = (y - wall_top) / (wall_bot - wall_top)
        col = lerp_color(top_col, bot_col, t)
        draw.line([(wall_left, y), (wall_right, y)], fill=col)

    # 3. Side perspective walls (left & right)
    left_wall_pts = [(75, 40), (150, 90), (150, wall_bot), (75, H - 30)]
    right_wall_pts = [(W - 75, 40), (W - 150, 90), (W - 150, wall_bot), (W - 75, H - 30)]
    top_wall_pts = [(75, 40), (W - 75, 40), (W - 150, 90), (150, 90)]
    draw_outlined_poly(draw, left_wall_pts, fill=(104, 128, 158), outline=OUTLINE, width=OUT_W_MED)
    draw_outlined_poly(draw, right_wall_pts, fill=(104, 128, 158), outline=OUTLINE, width=OUT_W_MED)
    draw_outlined_poly(draw, top_wall_pts, fill=(142, 166, 192), outline=OUTLINE, width=OUT_W_MED)

    # Outer fridge door gasket / frame border
    draw.rectangle((0, 0, W, 42), fill=(68, 88, 114))
    draw.rectangle((0, H - 34, W, H), fill=(56, 74, 98))
    draw.rectangle((0, 0, 76, H), fill=(68, 88, 114))
    draw.rectangle((W - 76, 0, W, H), fill=(68, 88, 114))
    draw.rectangle((74, 38, W - 74, H - 32), outline=OUTLINE, width=OUT_W_THICK)

    # 4. Warm radial light pool from top-center bulb + warm pool over the poker table
    glow_top = make_radial_glow(
        (W, H),
        center=(W // 2, 195),
        radius=1220,
        inner_rgba=(255, 240, 160, 175),
        outer_rgba=(255, 218, 120, 0),
    )
    img.alpha_composite(glow_top)

    glow_table = make_radial_glow(
        (W, H),
        center=(W // 2, 1230),
        radius=940,
        inner_rgba=(255, 224, 132, 118),
        outer_rgba=(255, 200, 95, 0),
        aspect_y=0.72,
    )
    img.alpha_composite(glow_table)
    draw = ImageDraw.Draw(img)

    # 5. Glowing round fridge bulb top-center
    bx, by = W // 2, 115
    draw_outlined_round_rect(draw, (bx - 88, 56, bx + 88, 114), radius=24, fill=(168, 184, 202), outline=OUTLINE, width=OUT_W_MED)
    draw.ellipse((bx - 90, by - 22, bx + 90, by + 112), fill=(255, 244, 168), outline=OUTLINE, width=OUT_W_MED)
    draw.ellipse((bx - 54, by - 4, bx + 54, by + 82), fill=(255, 255, 236))

    # 6. Small round wall clock on back wall showing 3:00
    ck_x, ck_y, ck_r = 650, 240, 88
    draw.ellipse((ck_x - ck_r + 8, ck_y - ck_r + 10, ck_x + ck_r + 8, ck_y + ck_r + 10), fill=(96, 118, 144))
    draw_outlined_ellipse(draw, (ck_x - ck_r, ck_y - ck_r, ck_x + ck_r, ck_y + ck_r), fill=(72, 114, 156), outline=OUTLINE, width=OUT_W_MED)
    ir = ck_r - 16
    draw_outlined_ellipse(draw, (ck_x - ir, ck_y - ir, ck_x + ir, ck_y + ir), fill=(250, 250, 245), outline=OUTLINE, width=OUT_W_THIN)
    for ang in (0, 90, 180, 270):
        rad = math.radians(ang)
        x1 = ck_x + math.cos(rad) * (ir - 21)
        y1 = ck_y + math.sin(rad) * (ir - 21)
        x2 = ck_x + math.cos(rad) * (ir - 7)
        y2 = ck_y + math.sin(rad) * (ir - 7)
        draw.line([(x1, y1), (x2, y2)], fill=OUTLINE, width=8)
    # Minute hand -> 12 (straight up), Hour hand -> 3 (straight right)
    draw.line([(ck_x, ck_y), (ck_x, ck_y - ir + 24)], fill=OUTLINE, width=9)
    draw.line([(ck_x, ck_y), (ck_x + ir - 34, ck_y)], fill=(215, 52, 48), width=11)
    draw.ellipse((ck_x - 9, ck_y - 9, ck_x + 9, ck_y + 9), fill=OUTLINE)

    # 7. Two glass shelves with soft shadows
    def draw_glass_shelf(y_top, thickness=44):
        y_bot = y_top + thickness
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rectangle((140, y_bot, W - 140, y_bot + 54), fill=(20, 34, 62, 85))
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        img.alpha_composite(sh)

        glass = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glass)
        gd.polygon([(148, y_top - 16), (W - 148, y_top - 16), (W - 104, y_top + 10), (104, y_top + 10)], fill=(205, 234, 248, 150))
        gd.polygon([(420, y_top - 16), (540, y_top - 16), (480, y_top + 10), (360, y_top + 10)], fill=(255, 255, 255, 110))
        gd.polygon([(1280, y_top - 16), (1380, y_top - 16), (1320, y_top + 10), (1220, y_top + 10)], fill=(255, 255, 255, 95))
        gd.rectangle((104, y_top + 10, W - 104, y_bot), fill=(170, 214, 236, 215))
        gd.line([(104, y_top + 12), (W - 104, y_top + 12)], fill=(246, 252, 255, 240), width=6)
        gd.rectangle((104, y_top + 10, W - 104, y_bot), outline=OUTLINE, width=OUT_W_MED)
        gd.line([(104, y_top + 10), (148, y_top - 16)], fill=OUTLINE, width=OUT_W_THIN)
        gd.line([(W - 104, y_top + 10), (W - 148, y_top - 16)], fill=OUTLINE, width=OUT_W_THIN)
        img.alpha_composite(glass)

    draw_glass_shelf(595, thickness=40)
    draw_glass_shelf(1555, thickness=46)

    # Deeper blue 3 a.m. corner vignette on walls before characters
    img.alpha_composite(make_vignette((W, H), strength=185, color=(8, 15, 36)))


def draw_top_shelf_gags(img):
    """Draw the three supporting gags on the top shelf (y ~ 595)."""
    draw = ImageDraw.Draw(img)
    shelf_y = 595

    # --- 1. Cake slice with a bite taken out and guilty sideways eyes (Left: x ~ 415) ---
    cx, base_y = 415, shelf_y
    draw_outlined_ellipse(draw, (cx - 140, base_y - 26, cx + 140, base_y + 16), fill=(242, 246, 252), outline=OUTLINE, width=OUT_W_MED)
    sponge_pts = [
        (cx - 105, base_y - 12),
        (cx + 88, base_y - 26),
        (cx + 72, base_y - 46),
        (cx + 86, base_y - 68),
        (cx + 68, base_y - 92),
        (cx + 84, base_y - 114),
        (cx + 68, base_y - 135),
        (cx - 105, base_y - 115),
    ]
    draw_outlined_poly(draw, sponge_pts, fill=(244, 188, 84), outline=OUTLINE, width=OUT_W_MED)
    draw.line([(cx - 100, base_y - 64), (cx + 78, base_y - 78)], fill=(228, 74, 108), width=14)
    top_pts = [
        (cx - 108, base_y - 115),
        (cx + 70, base_y - 135),
        (cx + 82, base_y - 152),
        (cx + 25, base_y - 196),
    ]
    draw_outlined_poly(draw, top_pts, fill=(255, 134, 174), outline=OUTLINE, width=OUT_W_MED)
    # Subtle cold rim light on left edge of cake
    draw.line([(cx - 98, base_y - 110), (cx - 98, base_y - 18)], fill=(185, 232, 255), width=6)
    draw_outlined_ellipse(draw, (cx + 6, base_y - 222, cx + 48, base_y - 180), fill=(226, 36, 48), outline=OUTLINE, width=OUT_W_THIN)
    draw.ellipse((cx + 16, base_y - 214, cx + 28, base_y - 202), fill=(255, 190, 195))

    draw_eye(draw, cx - 36, base_y - 82, 24, 26, look_dx=10, look_dy=0, pupil_scale=0.42)
    draw_eye(draw, cx + 20, base_y - 88, 24, 26, look_dx=10, look_dy=0, pupil_scale=0.42)
    draw.line([(cx - 26, base_y - 36), (cx - 8, base_y - 42), (cx + 10, base_y - 34)], fill=OUTLINE, width=6, joint="curve")

    # --- 2. Leftover container asleep with Zzz (Center: x ~ 910) ---
    lx, ly = 910, shelf_y
    draw.ellipse((lx - 138, ly - 18, lx + 138, ly + 14), fill=(95, 122, 152))
    tub_pts = [(lx - 122, ly - 108), (lx + 122, ly - 108), (lx + 104, ly - 6), (lx - 104, ly - 6)]
    draw_outlined_poly(draw, tub_pts, fill=(195, 224, 238), outline=OUTLINE, width=OUT_W_MED)
    food_pts = [(lx - 108, ly - 56), (lx + 108, ly - 56), (lx + 98, ly - 12), (lx - 98, ly - 12)]
    draw.polygon(food_pts, fill=(230, 140, 72))
    draw_outlined_round_rect(draw, (lx - 134, ly - 134, lx + 134, ly - 100), radius=14, fill=(58, 146, 222), outline=OUTLINE, width=OUT_W_MED)
    draw.line([(lx - 120, ly - 126), (lx + 120, ly - 126)], fill=(180, 228, 255), width=5)
    draw.arc((lx - 58, ly - 92, lx - 12, ly - 60), start=15, end=165, fill=OUTLINE, width=7)
    draw.arc((lx + 12, ly - 92, lx + 58, ly - 60), start=15, end=165, fill=OUTLINE, width=7)
    draw.arc((lx - 18, ly - 64, lx + 18, ly - 40), start=15, end=165, fill=OUTLINE, width=6)

    draw_z(draw, lx + 65, ly - 185, 24)
    draw_z(draw, lx + 98, ly - 228, 32)
    draw_z(draw, lx + 140, ly - 280, 42)

    # --- 3. Milk carton standing guard at the side holding a tiny flashlight with visible light cone (Right: x ~ 1560) ---
    mx, my = 1560, shelf_y
    cone_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cone_img)
    flash_tip = (mx - 128, my - 112)
    cone_pts = [flash_tip, (mx - 580, my - 255), (mx - 560, my + 5)]
    cd.polygon(cone_pts, fill=(255, 246, 130, 96))
    inner_pts = [flash_tip, (mx - 480, my - 195), (mx - 470, my - 45)]
    cd.polygon(inner_pts, fill=(255, 252, 185, 80))
    cone_img = cone_img.filter(ImageFilter.GaussianBlur(8))
    img.alpha_composite(cone_img)
    draw = ImageDraw.Draw(img)

    draw.ellipse((mx - 95, my - 16, mx + 95, my + 14), fill=(95, 122, 152))
    draw_outlined_round_rect(draw, (mx - 76, my - 235, mx + 76, my - 6), radius=10, fill=(246, 250, 255), outline=OUTLINE, width=OUT_W_MED)
    draw.rectangle((mx - 72, my - 115, mx + 72, my - 12), fill=(52, 128, 214))
    # Subtle cold rim light on right edge of milk carton
    draw.line([(mx + 67, my - 226), (mx + 67, my - 16)], fill=(175, 224, 255), width=7)
    draw.rectangle((mx - 76, my - 235, mx + 76, my - 6), outline=OUTLINE, width=OUT_W_MED)
    gable_pts = [(mx - 76, my - 235), (mx - 40, my - 295), (mx + 40, my - 295), (mx + 76, my - 235)]
    draw_outlined_poly(draw, gable_pts, fill=(232, 240, 250), outline=OUTLINE, width=OUT_W_MED)
    draw_outlined_round_rect(draw, (mx - 42, my - 318, mx + 42, my - 292), radius=6, fill=(52, 128, 214), outline=OUTLINE, width=OUT_W_MED)

    draw_eye(draw, mx - 28, my - 178, 22, 24, look_dx=-8, look_dy=0)
    draw_eye(draw, mx + 26, my - 178, 22, 24, look_dx=-8, look_dy=0)
    draw.line([(mx - 50, my - 210), (mx - 6, my - 196)], fill=OUTLINE, width=8)
    draw.line([(mx + 48, my - 210), (mx + 6, my - 196)], fill=OUTLINE, width=8)
    draw.line([(mx - 18, my - 138), (mx + 18, my - 138)], fill=OUTLINE, width=7)

    draw.line([(mx - 74, my - 132), (mx - 104, my - 114)], fill=OUTLINE, width=10)
    draw_outlined_poly(
        draw,
        [(mx - 86, my - 102), (mx - 122, my - 102), (mx - 134, my - 124), (mx - 86, my - 120)],
        fill=(64, 72, 88),
        outline=OUTLINE,
        width=OUT_W_THIN,
    )
    draw.ellipse((mx - 138, my - 124, mx - 122, my - 100), fill=(255, 248, 150), outline=OUTLINE, width=4)


def draw_cheese_character(draw, cx, cy):
    """Yellow Swiss cheese wedge sweating nervously behind upper-left of poker table."""
    top_face = [(cx - 162, cy - 106), (cx + 12, cy - 196), (cx + 168, cy - 84), (cx - 16, cy + 6)]
    front_face = [(cx - 162, cy - 106), (cx - 16, cy + 6), (cx - 16, cy + 184), (cx - 162, cy + 62)]
    right_face = [(cx - 16, cy + 6), (cx + 168, cy - 84), (cx + 168, cy + 94), (cx - 16, cy + 184)]

    draw_outlined_poly(draw, front_face, fill=(238, 174, 24), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_poly(draw, right_face, fill=(255, 212, 46), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_poly(draw, top_face, fill=(255, 226, 86), outline=OUTLINE, width=OUT_W_THICK)

    # Subtle cold rim light on outer left & top-left edge
    draw.line([(cx - 154, cy - 98), (cx - 154, cy + 54)], fill=(180, 232, 255), width=8)
    draw.line([(cx - 152, cy - 106), (cx + 10, cy - 188)], fill=(205, 242, 255), width=7)

    # Swiss cheese holes
    for hx, hy, hr, col in [
        (cx - 106, cy - 14, 20, (206, 140, 12)),
        (cx - 64, cy + 68, 16, (206, 140, 12)),
        (cx + 114, cy + 36, 20, (226, 168, 22)),
        (cx + 10, cy - 128, 18, (235, 186, 36)),
    ]:
        draw.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=col, outline=OUTLINE, width=5)

    # Nervous wide eyes on the right_face
    draw_eye(draw, cx + 42, cy + 18, 29, 32, look_dx=-9, look_dy=4, pupil_scale=0.35)
    draw_eye(draw, cx + 108, cy - 8, 29, 32, look_dx=-9, look_dy=4, pupil_scale=0.35)
    draw.line([(cx + 14, cy - 24), (cx + 58, cy - 38)], fill=OUTLINE, width=8)
    draw.line([(cx + 84, cy - 46), (cx + 130, cy - 52)], fill=OUTLINE, width=8)
    draw.line(
        [(cx + 42, cy + 74), (cx + 64, cy + 64), (cx + 86, cy + 76), (cx + 108, cy + 62)],
        fill=OUTLINE,
        width=8,
        joint="curve",
    )

    # Sweat drops
    for sx, sy, s in [(cx - 16, cy - 196, 1.05), (cx + 178, cy - 106, 0.90), (cx + 165, cy - 22, 0.78)]:
        drop = [(sx, sy - 26 * s), (sx + 16 * s, sy + 6 * s), (sx, sy + 20 * s), (sx - 16 * s, sy + 6 * s)]
        draw_outlined_poly(draw, drop, fill=(105, 224, 255), outline=OUTLINE, width=5)

    # Tiny arms clutching cards clearly visible above table rim
    draw.line([(cx - 12, cy + 94), (cx + 28, cy + 116)], fill=OUTLINE, width=12)
    draw_card(draw, cx + 38, cy + 112, 66, 90, angle_deg=-12, suit="club")
    draw_card(draw, cx + 78, cy + 108, 66, 90, angle_deg=8, suit="diamond")


def draw_egg_character(draw, cx, cy):
    """White egg with a crack seated behind upper-right of poker table, arms up in shock."""
    rx, ry = 124, 166
    # Egg body
    draw_outlined_ellipse(draw, (cx - rx, cy - ry, cx + rx, cy + ry), fill=(252, 249, 242), outline=OUTLINE, width=OUT_W_THICK)
    # Subtle cel shadow on right edge + cool cold rim light along outer right arc
    draw.arc((cx - rx + 12, cy - ry + 12, cx + rx - 8, cy + ry - 8), start=300, end=65, fill=(214, 224, 240), width=22)
    draw.arc((cx - rx + 8, cy - ry + 8, cx + rx - 8, cy + ry - 8), start=295, end=355, fill=(175, 226, 255), width=8)
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=OUTLINE, width=OUT_W_THICK)

    # Jagged crack across top/brow
    crack = [
        (cx - 52, cy - 148),
        (cx - 24, cy - 104),
        (cx - 46, cy - 78),
        (cx - 6, cy - 56),
        (cx - 18, cy - 30),
    ]
    draw.line(crack, fill=OUTLINE, width=9, joint="miter")
    draw.line([(cx - 24, cy - 104), (cx + 10, cy - 118)], fill=OUTLINE, width=6)

    # Huge shocked eyes
    draw_eye(draw, cx - 46, cy - 12, 33, 37, look_dx=0, look_dy=4, pupil_scale=0.30)
    draw_eye(draw, cx + 42, cy - 12, 33, 37, look_dx=0, look_dy=4, pupil_scale=0.30)
    draw.arc((cx - 78, cy - 70, cx - 14, cy - 40), start=190, end=350, fill=OUTLINE, width=8)
    draw.arc((cx + 14, cy - 70, cx + 78, cy - 40), start=190, end=350, fill=OUTLINE, width=8)
    # Big O-shaped shocked mouth
    draw_outlined_ellipse(draw, (cx - 26, cy + 44, cx + 26, cy + 106), fill=(58, 28, 38), outline=OUTLINE, width=OUT_W_MED)

    # Arms thrown up in shock
    draw.line([(cx - 118, cy + 28), (cx - 172, cy - 30)], fill=OUTLINE, width=13)
    draw.ellipse((cx - 186, cy - 44, cx - 158, cy - 16), fill=(252, 249, 242), outline=OUTLINE, width=6)
    draw.line([(cx + 118, cy + 28), (cx + 172, cy - 30)], fill=OUTLINE, width=13)
    draw.ellipse((cx + 158, cy - 44, cx + 186, cy - 16), fill=(252, 249, 242), outline=OUTLINE, width=6)


def draw_pickle_character(draw, cx, cy):
    """Green pickle wearing sunglasses holding cards on the left of the poker table."""
    # Contact shadow on shelf
    draw.ellipse((cx - 130, cy + 175, cx + 130, cy + 230), fill=(88, 114, 142))

    # Curved pickle body
    body_pts = [
        (cx - 80, cy - 185),
        (cx + 18, cy - 218),
        (cx + 98, cy - 156),
        (cx + 108, cy - 12),
        (cx + 122, cy + 135),
        (cx + 62, cy + 206),
        (cx - 65, cy + 198),
        (cx - 114, cy + 100),
        (cx - 120, cy - 62),
    ]
    draw_outlined_poly(draw, body_pts, fill=(56, 174, 68), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_ellipse(draw, (cx - 108, cy - 218, cx + 104, cy + 22), fill=(56, 174, 68), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_ellipse(draw, (cx - 116, cy - 44, cx + 118, cy + 210), fill=(56, 174, 68), outline=OUTLINE, width=OUT_W_THICK)
    draw.ellipse((cx - 98, cy - 168, cx + 96, cy + 158), fill=(56, 174, 68))

    # Lighter green belly highlight
    draw.ellipse((cx - 58, cy - 140, cx + 26, cy + 128), fill=(96, 206, 98))

    # Subtle cold rim light along outer left edge
    draw.arc((cx - 108, cy - 210, cx + 96, cy + 14), start=130, end=235, fill=(165, 232, 255), width=8)
    draw.arc((cx - 110, cy - 36, cx + 110, cy + 202), start=125, end=210, fill=(165, 232, 255), width=8)

    # Pickle bumps/warts
    for bx, by, br in [
        (cx - 80, cy - 92, 14),
        (cx - 88, cy + 48, 16),
        (cx + 76, cy + 114, 15),
        (cx + 70, cy - 132, 13),
        (cx - 16, cy + 158, 14),
    ]:
        draw_outlined_ellipse(draw, (bx - br, by - br, bx + br, by + br), fill=(38, 138, 50), outline=OUTLINE, width=5)

    # Cool dark sunglasses
    draw.line([(cx - 18, cy - 84), (cx + 28, cy - 84)], fill=OUTLINE, width=10)
    draw_outlined_round_rect(draw, (cx - 104, cy - 118, cx - 12, cy - 50), radius=15, fill=(20, 24, 34), outline=OUTLINE, width=OUT_W_MED)
    draw_outlined_round_rect(draw, (cx + 14, cy - 118, cx + 108, cy - 50), radius=15, fill=(20, 24, 34), outline=OUTLINE, width=OUT_W_MED)
    draw.line([(cx - 88, cy - 102), (cx - 58, cy - 64)], fill=(235, 245, 255), width=7)
    draw.line([(cx + 32, cy - 102), (cx + 62, cy - 64)], fill=(235, 245, 255), width=7)

    # Sly smirk
    draw.arc((cx - 36, cy - 40, cx + 54, cy + 14), start=10, end=155, fill=OUTLINE, width=8)

    # Arm holding fan of cards
    draw.line([(cx + 92, cy + 32), (cx + 178, cy + 54)], fill=OUTLINE, width=14)
    draw.ellipse((cx + 164, cy + 36, cx + 196, cy + 68), fill=(56, 174, 68), outline=OUTLINE, width=6)

    # Fan of 3 playing cards
    draw_card(draw, cx + 200, cy + 36, 82, 114, angle_deg=-20, suit="spade", double_pip=True)
    draw_card(draw, cx + 245, cy + 24, 82, 114, angle_deg=-2, suit="heart", double_pip=True)
    draw_card(draw, cx + 290, cy + 38, 82, 114, angle_deg=18, suit="spade", double_pip=True)


def draw_sausage_character(draw, cx, cy):
    """Curved red sausage with tied ends and glossy highlight pushing chips all-in."""
    # Contact shadow on shelf
    draw.ellipse((cx - 115, cy + 175, cx + 125, cy + 230), fill=(88, 114, 142))

    # Quadratic Bezier spine for curved sausage: bows forward-left toward the table, ends curve right
    p0 = (cx + 38, cy - 196)
    p1 = (cx - 56, cy)
    p2 = (cx + 38, cy + 196)

    def bezier(t):
        u = 1.0 - t
        bx = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        by = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        tx = 2 * u * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
        ty = 2 * u * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
        length = math.hypot(tx, ty) or 1.0
        tx /= length
        ty /= length
        # Right-hand normal
        nx, ny = ty, -tx
        return bx, by, tx, ty, nx, ny

    # Tied sausage casing ends at top (t=0) and bottom (t=1)
    def draw_tied_end(bx, by, tx, ty, nx, ny, sign):
        # sign = -1 at top, +1 at bottom
        knot_x = bx + sign * tx * 14
        knot_y = by + sign * ty * 14
        tip_x = bx + sign * tx * 46
        tip_y = by + sign * ty * 46
        flare_pts = [
            (knot_x - nx * 12, knot_y - ny * 12),
            (tip_x - nx * 30, tip_y - ny * 30),
            (tip_x + nx * 30, tip_y + ny * 30),
            (knot_x + nx * 12, knot_y + ny * 12),
        ]
        draw_outlined_poly(draw, flare_pts, fill=(198, 42, 36), outline=OUTLINE, width=OUT_W_MED)
        # String/casing pinch ring
        draw.line(
            [(knot_x - nx * 18, knot_y - ny * 18), (knot_x + nx * 18, knot_y + ny * 18)],
            fill=(238, 196, 128),
            width=11,
        )
        draw.line(
            [(knot_x - nx * 18, knot_y - ny * 18), (knot_x + nx * 18, knot_y + ny * 18)],
            fill=OUTLINE,
            width=4,
        )

    b0 = bezier(0.0)
    b1 = bezier(1.0)
    draw_tied_end(*b0, sign=-1)
    draw_tied_end(*b1, sign=1)

    # Build curved sausage body polygon with rounded ends
    steps = 44
    left_side = []
    right_side = []
    max_r = 88.0
    for i in range(steps + 1):
        t = i / steps
        bx, by, tx, ty, nx, ny = bezier(t)
        # Smooth rounded-cap taper at very ends
        if t < 0.14:
            k = t / 0.14
            r = max_r * math.sqrt(max(0.04, 1.0 - (1.0 - k) ** 2))
        elif t > 0.86:
            k = (1.0 - t) / 0.14
            r = max_r * math.sqrt(max(0.04, 1.0 - (1.0 - k) ** 2))
        else:
            r = max_r
        left_side.append((bx - nx * r, by - ny * r))
        right_side.append((bx + nx * r, by + ny * r))

    body_poly = left_side + list(reversed(right_side))
    draw_outlined_poly(draw, body_poly, fill=(224, 54, 44), outline=OUTLINE, width=OUT_W_THICK)

    # Darker cel shade along outer right curved edge + cold rim light on far right edge
    shade_pts = []
    rim_pts = []
    for i in range(4, steps - 3):
        t = i / steps
        bx, by, tx, ty, nx, ny = bezier(t)
        shade_pts.append((bx + nx * 64, by + ny * 64))
        rim_pts.append((bx + nx * 77, by + ny * 77))
    draw.line(shade_pts, fill=(182, 36, 30), width=18, joint="curve")
    draw.line(rim_pts, fill=(170, 224, 255), width=7, joint="curve")

    # Glossy sausage highlight curve along front-left face
    gloss_pts = []
    for i in range(7, steps - 14):
        t = i / steps
        bx, by, tx, ty, nx, ny = bezier(t)
        gloss_pts.append((bx - nx * 50, by - ny * 50))
    draw.line(gloss_pts, fill=(255, 162, 148), width=16, joint="curve")
    spec_pts = []
    for i in range(9, 18):
        t = i / steps
        bx, by, tx, ty, nx, ny = bezier(t)
        spec_pts.append((bx - nx * 52, by - ny * 52))
    draw.line(spec_pts, fill=(255, 224, 218), width=8, joint="curve")

    # Scheming half-lidded eyes positioned on the curved face
    face_x = cx - 16
    draw_eye(draw, face_x - 36, cy - 72, 25, 25, look_dx=-8, look_dy=2, lid_top=0.35, lid_color=(224, 54, 44))
    draw_eye(draw, face_x + 28, cy - 72, 25, 25, look_dx=-8, look_dy=2, lid_top=0.35, lid_color=(224, 54, 44))

    # Mischievous wide grin with white teeth
    draw.pieslice((face_x - 58, cy - 38, face_x + 54, cy + 48), start=5, end=175, fill=(255, 255, 255), outline=OUTLINE, width=OUT_W_MED)
    draw.line([(face_x - 58, cy + 5), (face_x + 54, cy + 5)], fill=OUTLINE, width=OUT_W_MED)

    # Arms reaching left onto the table pushing the tall all-in chip stack
    draw.line([(face_x - 76, cy + 20), (cx - 268, cy + 22)], fill=OUTLINE, width=15)
    draw.ellipse((cx - 284, cy + 6, cx - 252, cy + 38), fill=(224, 54, 44), outline=OUTLINE, width=6)
    draw.line([(face_x - 68, cy + 68), (cx - 262, cy + 80)], fill=OUTLINE, width=15)
    draw.ellipse((cx - 278, cy + 64, cx - 246, cy + 96), fill=(224, 54, 44), outline=OUTLINE, width=6)


def draw_poker_scene(img):
    """Draw the enlarged center focal point: poker game on the middle shelf."""
    draw = ImageDraw.Draw(img)

    tx, ty = 1024, 1345
    trx, try_ = 540, 202

    # 1. Back characters (seated behind the table!)
    draw_cheese_character(draw, 720, 1030)
    # Egg seated behind the table rim (mouth stays above rim, base tucks behind)
    draw_egg_character(draw, 1335, 1048)

    # Contact shadow behind the table rim where the egg sits
    egg_table_y = ty - try_ * math.sqrt(max(0.0, 1.0 - ((1335 - tx) / trx) ** 2))
    draw.ellipse((1335 - 106, egg_table_y - 8, 1335 + 106, egg_table_y + 22), fill=(18, 68, 38))

    # 2. Round green poker table (upturned container lid)
    draw.ellipse((tx - trx - 14, ty - try_ + 30, tx + trx + 14, ty + try_ + 48), fill=(76, 106, 136))
    draw_outlined_ellipse(draw, (tx - trx, ty - try_ + 24, tx + trx, ty + try_ + 28), fill=(22, 114, 54), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_ellipse(draw, (tx - trx, ty - try_, tx + trx, ty + try_), fill=(34, 158, 78), outline=OUTLINE, width=OUT_W_THICK)
    irx, iry = trx - 32, try_ - 16
    draw.ellipse((tx - irx, ty - iry, tx + irx, ty + iry), outline=(66, 198, 112), width=8)

    # Contact shadow on the felt/rim right in front of the egg so it feels grounded
    draw.ellipse((1335 - 102, egg_table_y + 2, 1335 + 102, egg_table_y + 30), fill=(24, 118, 56))

    # 3. Community cards & pot chips on the table
    draw_card(draw, tx - 162, ty - 32, 84, 118, angle_deg=-14, suit="heart", double_pip=True)
    draw_card(draw, tx - 68, ty - 48, 84, 118, angle_deg=-3, suit="spade", double_pip=True)
    draw_card(draw, tx + 26, ty - 38, 84, 118, angle_deg=10, suit="diamond", double_pip=True)

    # Small chip stacks around players
    draw_chip_stack(draw, tx - 305, ty + 38, 4, (42, 104, 212), rx=38, ry=15, step=15)
    draw_chip_stack(draw, tx - 220, ty - 95, 3, (226, 178, 34), rx=36, ry=14, step=14)
    draw_chip_stack(draw, tx + 125, ty - 102, 4, (218, 48, 52), rx=36, ry=14, step=14)

    # Center pot pile
    draw_chip_stack(draw, tx - 12, ty + 70, 3, (218, 48, 52), rx=38, ry=15, step=15)
    draw_chip_stack(draw, tx + 66, ty + 88, 2, (42, 104, 212), rx=38, ry=15, step=15)
    draw_chip_stack(draw, tx + 26, ty + 108, 2, (242, 242, 236), color_stripe=(218, 48, 52), rx=38, ry=15, step=15)

    # Tall leaning stack of chips being pushed ALL-IN by the sausage
    draw_chip_stack(
        draw,
        tx + 322,
        ty + 36,
        11,
        (218, 48, 52),
        color_stripe=(250, 248, 240),
        rx=44,
        ry=16,
        step=16,
        lean_dx=-1.9,
    )
    draw_chip_stack(
        draw,
        tx + 242,
        ty + 70,
        7,
        (42, 104, 212),
        color_stripe=(250, 248, 240),
        rx=42,
        ry=15,
        step=15,
        lean_dx=-1.3,
    )

    # 4. Front/side characters
    draw_pickle_character(draw, 395, 1250)
    draw_sausage_character(draw, 1650, 1250)


def draw_crisper_drawer(img):
    """Draw bottom crisper drawer with translucent front and two sleeping carrots under a lettuce blanket."""
    draw = ImageDraw.Draw(img)
    dx0, dy0, dx1, dy1 = 165, 1620, W - 165, 1995

    # 1. Dark cool interior cavity of the crisper drawer
    draw_outlined_round_rect(draw, (dx0, dy0, dx1, dy1), radius=26, fill=(44, 66, 98), outline=OUTLINE, width=OUT_W_THICK)
    draw_outlined_round_rect(draw, (dx0 + 18, dy0 + 22, dx1 - 18, dy1 - 18), radius=18, fill=(56, 82, 118), outline=(32, 48, 74), width=5)

    # 2. Helper to draw a sleeping carrot lying horizontally (head left, tip right)
    def draw_carrot(cx, cy, tilt_deg, snoring=False):
        # Leafy green carrot top on the left
        leaf_strokes = [
            [(cx - 175, cy), (cx - 245, cy - 38)],
            [(cx - 175, cy), (cx - 258, cy - 2)],
            [(cx - 175, cy), (cx - 238, cy + 36)],
        ]
        for pts in leaf_strokes:
            rpts = [rot_pt(x, y, cx, cy, tilt_deg) for x, y in pts]
            draw.line(rpts, fill=OUTLINE, width=24, joint="curve")
            draw.line(rpts, fill=(56, 178, 72), width=12, joint="curve")

        # Tapered plump carrot body
        body = [
            (cx - 165, cy - 46),
            (cx - 80, cy - 54),
            (cx + 185, cy - 22),
            (cx + 220, cy),
            (cx + 185, cy + 24),
            (cx - 80, cy + 54),
            (cx - 165, cy + 46),
            (cx - 185, cy),
        ]
        rbody = [rot_pt(x, y, cx, cy, tilt_deg) for x, y in body]
        draw_outlined_poly(draw, rbody, fill=(246, 132, 34), outline=OUTLINE, width=OUT_W_MED)

        # Warm highlight & carrot crease lines
        hl = [rot_pt(cx - 140, cy - 28, cx, cy, tilt_deg), rot_pt(cx + 40, cy - 22, cx, cy, tilt_deg)]
        draw.line(hl, fill=(255, 176, 86), width=10)
        for ox, oy0, oy1 in [(-55, -42, -16), (25, 16, 40)]:
            p_a = rot_pt(cx + ox, cy + oy0, cx, cy, tilt_deg)
            p_b = rot_pt(cx + ox - 4, cy + oy1, cx, cy, tilt_deg)
            draw.line([p_a, p_b], fill=(196, 86, 16), width=6)

        # Closed peaceful sleeping eyes
        for ex in (-126, -78):
            e_center = rot_pt(cx + ex, cy - 6, cx, cy, tilt_deg)
            draw.arc(
                (e_center[0] - 16, e_center[1] - 10, e_center[0] + 16, e_center[1] + 14),
                start=15,
                end=165,
                fill=OUTLINE,
                width=7,
            )

        # Mouth: snoring O-mouth on snoring carrot, content smile on the other
        m_pos = rot_pt(cx - 102, cy + 20, cx, cy, tilt_deg)
        if snoring:
            draw_outlined_ellipse(draw, (m_pos[0] - 13, m_pos[1] - 14, m_pos[0] + 13, m_pos[1] + 14), fill=(88, 28, 32), outline=OUTLINE, width=5)
        else:
            draw.arc((m_pos[0] - 14, m_pos[1] - 10, m_pos[0] + 14, m_pos[1] + 10), start=15, end=165, fill=OUTLINE, width=6)

    # Back carrot (snoring) and front carrot
    draw_carrot(790, 1755, tilt_deg=-3, snoring=True)
    draw_carrot(850, 1865, tilt_deg=2, snoring=False)

    # 3. Lettuce leaf blanket tucked over both carrots
    blanket_pts = [
        (885, 1705),
        (980, 1688),
        (1085, 1702),
        (1195, 1684),
        (1310, 1706),
        (1420, 1690),
        (1535, 1718),
        (1605, 1785),
        (1585, 1865),
        (1515, 1922),
        (1390, 1936),
        (1255, 1920),
        (1130, 1938),
        (1005, 1922),
        (890, 1932),
        (855, 1875),
        (878, 1815),
        (852, 1755),
    ]
    draw_outlined_poly(draw, blanket_pts, fill=(98, 202, 82), outline=OUTLINE, width=OUT_W_MED)
    # Lighter ruffled lettuce fold & veins
    draw.line([(878, 1750), (960, 1720), (1080, 1735), (1200, 1718), (1330, 1738), (1460, 1724)], fill=(154, 236, 126), width=12, joint="curve")
    for vx0, vy0, vx1, vy1 in [
        (1010, 1795, 1260, 1768),
        (1030, 1858, 1340, 1838),
        (1240, 1882, 1505, 1855),
    ]:
        draw.line([(vx0, vy0), (vx1, vy1)], fill=(64, 158, 56), width=7)

    # Small "Zzz" from the snoring carrot tucked cleanly inside the drawer
    draw_z(draw, 705, 1712, 18, outline_w=8, fill_w=4)
    draw_z(draw, 732, 1682, 22, outline_w=8, fill_w=4)
    draw_z(draw, 764, 1648, 27, outline_w=9, fill_w=4)

    # 4. Translucent frosted plastic drawer front overlay
    front = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(front)
    fd.rounded_rectangle((dx0, dy0, dx1, dy1), radius=26, fill=(182, 224, 248, 102))
    # Diagonal frosted plastic sheen streaks
    fd.polygon([(380, dy0 + 14), (520, dy0 + 14), (360, dy1 - 14), (220, dy1 - 14)], fill=(255, 255, 255, 58))
    fd.polygon([(1260, dy0 + 14), (1380, dy0 + 14), (1220, dy1 - 14), (1100, dy1 - 14)], fill=(255, 255, 255, 48))
    # Top plastic rim highlight
    fd.rounded_rectangle((dx0 + 4, dy0 + 4, dx1 - 4, dy0 + 44), radius=18, fill=(212, 240, 255, 165))
    fd.line([(dx0 + 24, dy0 + 10), (dx1 - 24, dy0 + 10)], fill=(250, 254, 255, 225), width=6)
    # Molded recessed handle in top-center of drawer front
    hx0, hy0, hx1, hy1 = W // 2 - 195, dy0 + 44, W // 2 + 195, dy0 + 96
    fd.rounded_rectangle((hx0, hy0, hx1, hy1), radius=18, fill=(145, 198, 232, 190), outline=OUTLINE, width=OUT_W_MED)
    fd.line([(hx0 + 22, hy0 + 12), (hx1 - 22, hy0 + 12)], fill=(242, 250, 255, 220), width=6)
    # Crisp outer drawer border
    fd.rounded_rectangle((dx0, dy0, dx1, dy1), radius=26, outline=OUTLINE, width=OUT_W_THICK)
    img.alpha_composite(front)


def main():
    os.makedirs("/output", exist_ok=True)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    draw_fridge_interior(canvas)
    draw_top_shelf_gags(canvas)
    draw_poker_scene(canvas)
    draw_crisper_drawer(canvas)

    # Final 3 a.m. deep blue corner vignette
    canvas.alpha_composite(make_vignette((W, H), strength=105, color=(8, 14, 34)))

    # Downscale 2048x2048 -> 1024x1024 with LANCZOS for crisp antialiasing
    final_img = canvas.convert("RGB").resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    out_path = "/output/entry.png"
    final_img.save(out_path, format="PNG", optimize=True)


if __name__ == "__main__":
    main()
