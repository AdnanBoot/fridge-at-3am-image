#!/usr/bin/env python3
"""Generate the 3 a.m. fridge poker night scene at /output/entry.png using only Python stdlib."""

import math
import os
import struct
import zlib

W, H = 1024, 1024
OUT_PATH = "/output/entry.png"
OUTLINE = (14, 18, 30)


def clamp_byte(v):
    if v <= 0:
        return 0
    if v >= 255:
        return 255
    return int(v)


def lerp_color(c1, c2, t):
    if t <= 0.0:
        return c1
    if t >= 1.0:
        return c2
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def rot_pt(px, py, cx, cy, angle_deg):
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = px - cx, py - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def bezier_pts(p0, p1, p2, p3, steps=20):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u * u * u) * p0[0] + 3 * (u * u) * t * p1[0] + 3 * u * (t * t) * p2[0] + (t * t * t) * p3[0]
        y = (u * u * u) * p0[1] + 3 * (u * u) * t * p1[1] + 3 * u * (t * t) * p2[1] + (t * t * t) * p3[1]
        pts.append((x, y))
    return pts


def write_png(path, width, height, rgb_buf):
    """Write an RGB bytearray to a valid PNG file using struct and zlib."""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def chunk(tag, data):
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    stride = width * 3
    rows = bytearray((stride + 1) * height)
    for y in range(height):
        src_off = y * stride
        dst_off = y * (stride + 1)
        rows[dst_off] = 1  # Sub filter
        row_slice = rgb_buf[src_off : src_off + stride]
        rows[dst_off + 1 : dst_off + 4] = row_slice[0:3]
        for i in range(3, stride):
            rows[dst_off + 1 + i] = (row_slice[i] - row_slice[i - 3]) & 0xFF

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=9)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", idat))
        f.write(chunk(b"IEND", b""))


class Canvas:
    """Pure-Python 2D RGB rasterizer with anti-aliased SDF primitives and polygon scanfill."""

    def __init__(self, width, height, bg=(12, 18, 34)):
        self.w = width
        self.h = height
        self.buf = bytearray(bg) * (width * height)

    def _blend_idx(self, idx, r, g, b, alpha):
        if alpha <= 0.0:
            return
        if alpha >= 1.0:
            self.buf[idx] = r
            self.buf[idx + 1] = g
            self.buf[idx + 2] = b
            return
        inv = 1.0 - alpha
        self.buf[idx] = int(self.buf[idx] * inv + r * alpha)
        self.buf[idx + 1] = int(self.buf[idx + 1] * inv + g * alpha)
        self.buf[idx + 2] = int(self.buf[idx + 2] * inv + b * alpha)

    def fill_gradient_v(self, y0, y1, c_top, c_bot):
        y_start = max(0, int(y0))
        y_end = min(self.h, int(y1))
        span = max(1, y1 - y0)
        stride = self.w * 3
        for y in range(y_start, y_end):
            t = (y - y0) / span
            r, g, b = lerp_color(c_top, c_bot, t)
            row = bytes((r, g, b)) * self.w
            off = y * stride
            self.buf[off : off + stride] = row

    def radial_glow(self, cx, cy, radius, color, strength=0.65, additive=True):
        x0 = max(0, int(cx - radius))
        x1 = min(self.w, int(cx + radius) + 1)
        y0 = max(0, int(cy - radius))
        y1 = min(self.h, int(cy + radius) + 1)
        r_col, g_col, b_col = color
        inv_r2 = 1.0 / (radius * radius)
        w = self.w
        buf = self.buf
        for y in range(y0, y1):
            dy = y - cy
            dy2 = dy * dy
            row_off = y * w
            for x in range(x0, x1):
                dx = x - cx
                d2 = dx * dx + dy2
                if d2 < radius * radius:
                    t = 1.0 - d2 * inv_r2
                    a = t * t * strength
                    idx = (row_off + x) * 3
                    if additive:
                        buf[idx] = clamp_byte(buf[idx] + r_col * a)
                        buf[idx + 1] = clamp_byte(buf[idx + 1] + g_col * a)
                        buf[idx + 2] = clamp_byte(buf[idx + 2] + b_col * a)
                    else:
                        inv = 1.0 - a
                        buf[idx] = int(buf[idx] * inv + r_col * a)
                        buf[idx + 1] = int(buf[idx + 1] * inv + g_col * a)
                        buf[idx + 2] = int(buf[idx + 2] * inv + b_col * a)

    def vignette(self, strength=0.45):
        cx, cy = self.w * 0.5, self.h * 0.48
        max_d2 = cx * cx + cy * cy
        buf = self.buf
        w = self.w
        for y in range(self.h):
            dy = y - cy
            dy2 = dy * dy
            row_off = y * w
            for x in range(w):
                dx = x - cx
                t = (dx * dx + dy2) / max_d2
                if t > 0.35:
                    k = min(1.0, (t - 0.35) / 0.65)
                    dark = 1.0 - strength * k * k
                    idx = (row_off + x) * 3
                    buf[idx] = int(buf[idx] * dark)
                    buf[idx + 1] = int(buf[idx + 1] * dark)
                    buf[idx + 2] = int(buf[idx + 2] * dark)

    def circle(self, cx, cy, r, fill, outline=None, stroke=0, alpha=1.0):
        outer_r = r + (stroke * 0.5 if outline and stroke > 0 else 0.0)
        x0 = max(0, int(cx - outer_r - 2))
        x1 = min(self.w, int(cx + outer_r + 3))
        y0 = max(0, int(cy - outer_r - 2))
        y1 = min(self.h, int(cy + outer_r + 3))
        w = self.w
        has_stroke = outline is not None and stroke > 0
        inner_r = r - stroke * 0.5 if has_stroke else r

        for y in range(y0, y1):
            dy = y - cy
            row_off = y * w
            for x in range(x0, x1):
                dx = x - cx
                dist = math.hypot(dx, dy)
                if dist > outer_r + 1.0:
                    continue
                idx = (row_off + x) * 3
                if has_stroke:
                    a_out = min(1.0, max(0.0, outer_r + 0.5 - dist)) * alpha
                    if dist <= inner_r - 0.5:
                        self._blend_idx(idx, fill[0], fill[1], fill[2], alpha)
                    elif dist <= inner_r + 0.5:
                        t = inner_r + 0.5 - dist
                        col = lerp_color(outline, fill, t)
                        self._blend_idx(idx, col[0], col[1], col[2], a_out)
                    else:
                        self._blend_idx(idx, outline[0], outline[1], outline[2], a_out)
                else:
                    a = min(1.0, max(0.0, outer_r + 0.5 - dist)) * alpha
                    self._blend_idx(idx, fill[0], fill[1], fill[2], a)

    def ellipse(self, cx, cy, rx, ry, fill, outline=None, stroke=0, angle_deg=0.0, alpha=1.0):
        has_stroke = outline is not None and stroke > 0
        pad = stroke * 0.5 + 3.0
        max_r = max(rx, ry) + pad
        x0 = max(0, int(cx - max_r))
        x1 = min(self.w, int(cx + max_r) + 1)
        y0 = max(0, int(cy - max_r))
        y1 = min(self.h, int(cy + max_r) + 1)
        rad = math.radians(-angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        inv_rx2 = 1.0 / (rx * rx)
        inv_ry2 = 1.0 / (ry * ry)
        half_s = stroke * 0.5 if has_stroke else 0.0
        w = self.w

        for y in range(y0, y1):
            dy = y - cy
            row_off = y * w
            for x in range(x0, x1):
                dx = x - cx
                lx = dx * ca - dy * sa
                ly = dx * sa + dy * ca
                k0 = math.sqrt(lx * lx * inv_rx2 + ly * ly * inv_ry2)
                if k0 < 1e-6:
                    sd = -min(rx, ry)
                else:
                    gx = lx * inv_rx2
                    gy = ly * inv_ry2
                    g_len = math.hypot(gx, gy)
                    sd = (k0 - 1.0) / g_len if g_len > 1e-6 else -min(rx, ry)
                if sd > half_s + 1.0:
                    continue
                idx = (row_off + x) * 3
                if has_stroke:
                    a_out = min(1.0, max(0.0, half_s + 0.5 - sd)) * alpha
                    if sd <= -half_s - 0.5:
                        self._blend_idx(idx, fill[0], fill[1], fill[2], alpha)
                    elif sd <= -half_s + 0.5:
                        t = (-half_s + 0.5) - sd
                        col = lerp_color(outline, fill, t)
                        self._blend_idx(idx, col[0], col[1], col[2], a_out)
                    else:
                        self._blend_idx(idx, outline[0], outline[1], outline[2], a_out)
                else:
                    a = min(1.0, max(0.0, 0.5 - sd)) * alpha
                    self._blend_idx(idx, fill[0], fill[1], fill[2], a)

    def round_rect(self, x, y, w_box, h_box, radius, fill, outline=None, stroke=0, angle_deg=0.0, alpha=1.0):
        cx = x + w_box * 0.5
        cy = y + h_box * 0.5
        hw = max(0.0, w_box * 0.5 - radius)
        hh = max(0.0, h_box * 0.5 - radius)
        has_stroke = outline is not None and stroke > 0
        half_s = stroke * 0.5 if has_stroke else 0.0
        bound = math.hypot(w_box * 0.5, h_box * 0.5) + half_s + 3.0
        x0 = max(0, int(cx - bound))
        x1 = min(self.w, int(cx + bound) + 1)
        y0 = max(0, int(cy - bound))
        y1 = min(self.h, int(cy + bound) + 1)
        rad = math.radians(-angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        cw = self.w

        for py in range(y0, y1):
            dy = py - cy
            row_off = py * cw
            for px in range(x0, x1):
                dx = px - cx
                lx = abs(dx * ca - dy * sa) - hw
                ly = abs(dx * sa + dy * ca) - hh
                qx = max(lx, 0.0)
                qy = max(ly, 0.0)
                sd = math.hypot(qx, qy) + min(max(lx, ly), 0.0) - radius
                if sd > half_s + 1.0:
                    continue
                idx = (row_off + px) * 3
                if has_stroke:
                    a_out = min(1.0, max(0.0, half_s + 0.5 - sd)) * alpha
                    if sd <= -half_s - 0.5:
                        self._blend_idx(idx, fill[0], fill[1], fill[2], alpha)
                    elif sd <= -half_s + 0.5:
                        t = (-half_s + 0.5) - sd
                        col = lerp_color(outline, fill, t)
                        self._blend_idx(idx, col[0], col[1], col[2], a_out)
                    else:
                        self._blend_idx(idx, outline[0], outline[1], outline[2], a_out)
                else:
                    a = min(1.0, max(0.0, 0.5 - sd)) * alpha
                    self._blend_idx(idx, fill[0], fill[1], fill[2], a)

    def capsule(self, x1, y1, x2, y2, radius, color, alpha=1.0):
        x0 = max(0, int(min(x1, x2) - radius - 2))
        xm = min(self.w, int(max(x1, x2) + radius + 3))
        y0 = max(0, int(min(y1, y2) - radius - 2))
        ym = min(self.h, int(max(y1, y2) + radius + 3))
        vx, vy = x2 - x1, y2 - y1
        len2 = vx * vx + vy * vy
        w = self.w

        for y in range(y0, ym):
            py = y - y1
            row_off = y * w
            for x in range(x0, xm):
                px = x - x1
                if len2 > 1e-6:
                    t = max(0.0, min(1.0, (px * vx + py * vy) / len2))
                else:
                    t = 0.0
                dx = px - vx * t
                dy = py - vy * t
                dist = math.hypot(dx, dy)
                if dist <= radius + 0.5:
                    a = min(1.0, max(0.0, radius + 0.5 - dist)) * alpha
                    self._blend_idx((row_off + x) * 3, color[0], color[1], color[2], a)

    def polyline(self, pts, width, color, closed=False, alpha=1.0):
        r = width * 0.5
        n = len(pts)
        limit = n if closed else n - 1
        for i in range(limit):
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            self.capsule(p1[0], p1[1], p2[0], p2[1], r, color, alpha=alpha)

    def polygon(self, pts, fill, outline=None, stroke=0, alpha=1.0):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y_min = max(0, int(math.floor(min(ys))))
        y_max = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        w = self.w
        r, g, b = fill

        for y in range(y_min, y_max + 1):
            sy = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= sy < y2) or (y2 <= sy < y1):
                    x_int = x1 + (sy - y1) * (x2 - x1) / (y2 - y1)
                    xs.append(x_int)
            xs.sort()
            row_off = y * w
            for i in range(0, len(xs) - 1, 2):
                xa = max(0, int(math.floor(xs[i])))
                xb = min(w - 1, int(math.ceil(xs[i + 1])))
                for x in range(xa, xb + 1):
                    self._blend_idx((row_off + x) * 3, r, g, b, alpha)

        if outline is not None and stroke > 0:
            self.polyline(pts, stroke, outline, closed=True, alpha=alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, steps=28, alpha=1.0):
        pts = []
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
            pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry))
        self.polyline(pts, width, color, closed=False, alpha=alpha)


FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "°": ["01100", "10010", "01100", "00000", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_bitmap_text(cv, text, x, y, scale, color, shadow=None, spacing=1, alpha=1.0):
    cursor_x = x
    for ch in text:
        glyph = FONT_5X7.get(ch.upper(), FONT_5X7[" "])
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    px = cursor_x + col_i * scale
                    py = y + row_i * scale
                    if shadow is not None:
                        cv.round_rect(
                            px + scale * 0.35, py + scale * 0.35, scale, scale, scale * 0.15, shadow, alpha=alpha
                        )
                    cv.round_rect(px, py, scale, scale, scale * 0.15, color, alpha=alpha)
        cursor_x += (5 + spacing) * scale


def draw_suit(cv, cx, cy, size, suit, angle_deg, color):
    """Draw crisp playing-card suit symbols (spade, heart, diamond, club)."""
    def rpt(dx, dy):
        return rot_pt(cx + dx * size, cy + dy * size, cx, cy, angle_deg)

    if suit == "diamond":
        pts = [rpt(0, -1.0), rpt(0.75, 0), rpt(0, 1.0), rpt(-0.75, 0)]
        cv.polygon(pts, color)
    elif suit == "heart":
        c1 = rpt(-0.42, -0.30)
        c2 = rpt(0.42, -0.30)
        cv.circle(c1[0], c1[1], size * 0.48, color)
        cv.circle(c2[0], c2[1], size * 0.48, color)
        pts = [rpt(-0.86, -0.14), rpt(0.86, -0.14), rpt(0, 0.95)]
        cv.polygon(pts, color)
    elif suit == "spade":
        c1 = rpt(-0.40, 0.22)
        c2 = rpt(0.40, 0.22)
        cv.circle(c1[0], c1[1], size * 0.44, color)
        cv.circle(c2[0], c2[1], size * 0.44, color)
        pts = [rpt(0, -0.95), rpt(0.82, 0.12), rpt(-0.82, 0.12)]
        cv.polygon(pts, color)
        stem = [rpt(-0.18, 0.25), rpt(0.18, 0.25), rpt(0.32, 0.95), rpt(-0.32, 0.95)]
        cv.polygon(stem, color)
    elif suit == "club":
        for dx, dy in [(0, -0.45), (-0.45, 0.20), (0.45, 0.20)]:
            p = rpt(dx, dy)
            cv.circle(p[0], p[1], size * 0.42, color)
        stem = [rpt(-0.16, 0.18), rpt(0.16, 0.18), rpt(0.30, 0.95), rpt(-0.30, 0.95)]
        cv.polygon(stem, color)


def draw_card(cv, cx, cy, w_c, h_c, angle_deg, rank=None, suit="spade", face_down=False):
    """Draw a playing card with drop shadow, crisp rank, and real suit icon."""
    # Contact shadow.
    cv.round_rect(
        cx - w_c * 0.5 + 4, cy - h_c * 0.5 + 7, w_c, h_c, 8, (8, 20, 14), angle_deg=angle_deg, alpha=0.45
    )
    if face_down:
        cv.round_rect(
            cx - w_c * 0.5, cy - h_c * 0.5, w_c, h_c, 8, (240, 238, 228), outline=OUTLINE, stroke=4, angle_deg=angle_deg
        )
        cv.round_rect(
            cx - w_c * 0.38, cy - h_c * 0.40, w_c * 0.76, h_c * 0.80, 4, (175, 42, 48), angle_deg=angle_deg
        )
        return

    cv.round_rect(
        cx - w_c * 0.5, cy - h_c * 0.5, w_c, h_c, 8, (250, 247, 238), outline=OUTLINE, stroke=4, angle_deg=angle_deg
    )
    suit_col = (212, 36, 44) if suit in ("heart", "diamond") else (22, 26, 38)
    # Center suit pip.
    px, py = rot_pt(cx, cy + h_c * 0.08, cx, cy, angle_deg)
    draw_suit(cv, px, py, w_c * 0.22, suit, angle_deg, suit_col)
    if rank:
        rx, ry = rot_pt(cx - w_c * 0.30, cy - h_c * 0.35, cx, cy, angle_deg)
        draw_bitmap_text(cv, rank, rx - 5, ry - 5, scale=2.2, color=suit_col, spacing=1)


def draw_fridge_background(cv):
    """Draw the cold fridge interior, upper glass shelf with props, and warm overhead bulb."""
    # Deep cool fridge gradient.
    cv.fill_gradient_v(0, H, (24, 42, 74), (10, 16, 30))

    # Back wall & side wall perspective.
    cv.polygon([(0, 0), (132, 112), (132, 650), (0, 770)], (18, 30, 56))
    cv.polygon([(W, 0), (W - 132, 112), (W - 132, 650), (W, 770)], (18, 30, 56))
    cv.polygon([(0, 0), (W, 0), (W - 132, 112), (132, 112)], (34, 54, 92))
    # Subtle horizontal fridge back ridges.
    for ry in (155, 210, 325, 380):
        cv.polyline([(134, ry), (W - 134, ry)], 3, (30, 48, 82), alpha=0.6)
    cv.polyline([(132, 112), (W - 132, 112)], 5, (56, 82, 128))
    cv.polyline([(132, 112), (132, 650)], 5, (48, 70, 112))
    cv.polyline([(W - 132, 112), (W - 132, 650)], 5, (48, 70, 112))

    # --- Upper shelf props (recessed, cool-lit) ---
    # Milk carton (left).
    cv.round_rect(152, 158, 66, 102, 5, (195, 214, 236), outline=(22, 34, 58), stroke=4, alpha=0.68)
    cv.polygon([(152, 158), (185, 128), (218, 158)], (215, 228, 245), outline=(22, 34, 58), stroke=4, alpha=0.68)
    cv.round_rect(162, 186, 46, 38, 4, (58, 112, 178), alpha=0.72)

    # Ketchup & mustard bottles.
    cv.round_rect(236, 172, 44, 88, 14, (162, 46, 52), outline=(22, 34, 58), stroke=4, alpha=0.72)
    cv.polygon([(250, 172), (258, 145), (266, 172)], (185, 56, 60), outline=(22, 34, 58), stroke=3, alpha=0.72)
    cv.round_rect(290, 182, 40, 78, 12, (198, 162, 48), outline=(22, 34, 58), stroke=4, alpha=0.72)
    cv.polygon([(304, 182), (310, 158), (316, 182)], (215, 178, 60), outline=(22, 34, 58), stroke=3, alpha=0.72)

    # Empty pickle jar (center-left, lid off, right in the light!).
    cv.round_rect(356, 178, 56, 80, 12, (74, 122, 128), outline=(22, 34, 58), stroke=4, alpha=0.68)
    cv.round_rect(364, 208, 40, 38, 4, (54, 142, 72), alpha=0.55)
    # Jar lid resting beside it.
    cv.round_rect(418, 244, 44, 14, 4, (175, 142, 62), outline=(22, 34, 58), stroke=3, alpha=0.75)

    # Open egg carton (right-center, missing eggs!).
    cv.round_rect(608, 218, 102, 42, 8, (148, 158, 178), outline=(22, 34, 58), stroke=4, alpha=0.72)
    for ex in (626, 650, 674):
        cv.ellipse(ex, 220, 11, 14, (220, 214, 198), outline=(22, 34, 58), stroke=3, alpha=0.72)
    # Empty egg slot at 696!
    cv.ellipse(696, 222, 10, 8, (88, 98, 118), alpha=0.75)

    # Glass shelf with cool specular edge.
    cv.round_rect(114, 258, W - 228, 18, 6, (72, 116, 164), outline=(26, 44, 74), stroke=4)
    cv.round_rect(128, 261, W - 256, 5, 2, (165, 218, 255), alpha=0.60)
    # Tiny frost / condensation droplets on shelf edge.
    for fx, fy, fr in [(170, 278, 3), (260, 279, 4), (490, 278, 3), (710, 279, 4), (840, 278, 3)]:
        cv.circle(fx, fy, fr, (185, 232, 255), alpha=0.55)

    # Warm overhead fridge bulb light cone.
    cv.polygon([(452, 68), (572, 68), (970, 810), (54, 810)], (255, 232, 155), alpha=0.12)
    cv.polygon([(474, 68), (550, 68), (820, 790), (204, 790)], (255, 240, 180), alpha=0.09)
    cv.radial_glow(512, 85, 520, (255, 228, 135), strength=0.40, additive=True)
    cv.radial_glow(512, 430, 400, (255, 220, 130), strength=0.16, additive=True)

    # Cool blue fridge bounce light on left/right walls.
    cv.radial_glow(95, 520, 260, (65, 145, 245), strength=0.22, additive=True)
    cv.radial_glow(929, 520, 260, (65, 145, 245), strength=0.22, additive=True)

    # Fridge ceiling bulb fixture.
    cv.round_rect(436, 10, 152, 36, 14, (78, 94, 128), outline=OUTLINE, stroke=6)
    cv.ellipse(512, 62, 44, 34, (255, 248, 205), outline=OUTLINE, stroke=6)
    cv.ellipse(503, 54, 20, 13, (255, 255, 252), alpha=0.9)
    cv.radial_glow(512, 62, 145, (255, 244, 175), strength=0.60, additive=True)


def draw_clock_3am(cv):
    """Draw a sleek fridge thermostat/digital clock showing 3:00 AM and 37°F."""
    bx, by, bw, bh = 740, 34, 248, 114
    cv.round_rect(bx, by, bw, bh, 18, (205, 218, 238), outline=OUTLINE, stroke=6)
    cv.round_rect(bx + 10, by + 10, bw - 20, bh - 20, 12, (14, 18, 30), outline=OUTLINE, stroke=4)
    cv.radial_glow(bx + bw * 0.46, by + bh * 0.45, 90, (255, 65, 55), strength=0.35, additive=True)
    draw_bitmap_text(cv, "3:00", bx + 20, by + 22, scale=6.5, color=(255, 86, 70), shadow=(85, 18, 18), spacing=1)
    draw_bitmap_text(cv, "AM", bx + 178, by + 48, scale=2.8, color=(255, 175, 115), spacing=1)
    # Fridge temp readout at bottom of display.
    draw_bitmap_text(cv, "37°F", bx + 154, by + 80, scale=2.3, color=(95, 215, 255), spacing=1)


def draw_poker_table(cv):
    """Draw the green felt poker table with warm center spotlight and cool rim highlights."""
    # Deep floor/shelf shadow under table.
    cv.ellipse(512, 815, 490, 242, (6, 10, 20), alpha=0.72)
    # Mahogany padded rail.
    cv.ellipse(512, 760, 476, 236, (94, 34, 28), outline=OUTLINE, stroke=10)
    cv.ellipse(512, 752, 462, 224, (128, 48, 36))
    # Subtle warm highlight along back rim & cool highlight on front rim.
    cv.arc(512, 744, 444, 206, 205, 335, 6, (182, 84, 62), alpha=0.55)
    cv.arc(512, 756, 446, 212, 25, 155, 6, (95, 155, 225), alpha=0.28)
    # Green felt.
    cv.ellipse(512, 754, 424, 194, (22, 92, 50), outline=OUTLINE, stroke=8)
    # Warm pool of light from overhead fridge bulb.
    cv.ellipse(512, 738, 305, 134, (34, 134, 70), alpha=0.72)
    cv.ellipse(512, 725, 190, 82, (48, 158, 84), alpha=0.45)
    cv.radial_glow(512, 685, 270, (255, 236, 165), strength=0.16, additive=True)


def draw_chip_stack(cv, cx, cy, count, palette, radius=24):
    # Stack contact shadow on felt.
    cv.ellipse(cx + 5, cy + 5, radius + 3, radius * 0.48, (8, 22, 14), alpha=0.55)
    for i in range(count):
        y = cy - i * 8.5
        col, stripe = palette[i % len(palette)]
        cv.ellipse(cx, y, radius, radius * 0.45, col, outline=OUTLINE, stroke=3.5)
        cv.ellipse(cx, y - 0.5, radius * 0.58, radius * 0.23, stripe)
        cv.ellipse(cx, y - 0.5, radius * 0.34, radius * 0.13, col)


def draw_pickle(cv):
    """Cool gherkin pickle on the left, sunglasses reflecting an Ace, holding pocket Aces."""
    cx, cy = 188, 520
    # Contact shadow on table rim/felt.
    cv.ellipse(cx + 12, cy + 128, 76, 26, (8, 18, 14), alpha=0.58)

    # Smoothly rounded curved pickle silhouette (horizontal tangents at top & bottom).
    body_pts = (
        bezier_pts((cx - 8, cy - 130), (cx + 42, cy - 130), (cx + 68, cy - 30), (cx + 58, cy + 45), 14)
        + bezier_pts((cx + 58, cy + 45), (cx + 52, cy + 105), (cx + 38, cy + 134), (cx + 12, cy + 134), 10)
        + bezier_pts((cx + 12, cy + 134), (cx - 26, cy + 134), (cx - 64, cy + 65), (cx - 62, cy - 15), 14)
        + bezier_pts((cx - 62, cy - 15), (cx - 60, cy - 100), (cx - 46, cy - 130), (cx - 8, cy - 130), 10)
    )
    cv.polygon(body_pts, (62, 154, 52), outline=OUTLINE, stroke=9)
    # Inner highlight strictly inside the pickle body.
    cv.ellipse(cx - 24, cy - 18, 15, 76, (118, 212, 92), angle_deg=-6, alpha=0.62)
    cv.ellipse(cx + 22, cy - 58, 9, 36, (165, 236, 118), angle_deg=6, alpha=0.42)

    # Pickle bumps with highlight.
    for bx, by, br in [
        (cx - 40, cy - 52, 9),
        (cx + 42, cy - 28, 9),
        (cx - 44, cy + 32, 10),
        (cx + 42, cy + 48, 9),
        (cx + 24, cy + 94, 8),
    ]:
        cv.circle(bx, by, br, (46, 124, 40), outline=OUTLINE, stroke=3.5)
        cv.circle(bx - 2, by - 2, br * 0.35, (116, 204, 88), alpha=0.7)

    # Cocky raised eyebrow above sunglasses.
    cv.polyline([(cx + 14, cy - 82), (cx + 46, cy - 88)], 5.5, OUTLINE)

    # Sleek dark sunglasses.
    cv.round_rect(cx - 56, cy - 68, 52, 32, 9, (16, 20, 32), outline=OUTLINE, stroke=5, angle_deg=-5)
    cv.round_rect(cx + 6, cy - 72, 52, 32, 9, (16, 20, 32), outline=OUTLINE, stroke=5, angle_deg=-5)
    cv.polyline([(cx - 6, cy - 56), (cx + 8, cy - 57)], 7, OUTLINE)
    # Glare + tiny red Ace reflection in lens!
    cv.polyline([(cx - 45, cy - 60), (cx - 30, cy - 44)], 4.5, (210, 240, 255))
    cv.polyline([(cx + 17, cy - 64), (cx + 32, cy - 48)], 4.5, (210, 240, 255))
    cv.round_rect(cx + 36, cy - 63, 12, 16, 2, (245, 240, 225), angle_deg=8, alpha=0.75)

    # Cool lopsided smirk.
    cv.arc(cx + 6, cy - 16, 24, 12, 15, 145, 5.5, OUTLINE)
    cv.arc(cx + 28, cy - 16, 6, 6, -30, 60, 4, OUTLINE)

    # Left arm resting casually on table rim; right arm holding pocket Aces.
    arm_l = bezier_pts((cx - 46, cy + 28), (cx - 82, cy + 72), (cx - 65, cy + 115), (cx - 34, cy + 118), 12)
    cv.polyline(arm_l, 18, OUTLINE)
    cv.polyline(arm_l, 10, (62, 154, 52))
    cv.circle(cx - 34, cy + 118, 11, (62, 154, 52), outline=OUTLINE, stroke=4.5)

    arm_r = bezier_pts((cx + 46, cy + 22), (cx + 76, cy + 38), (cx + 88, cy + 52), (cx + 98, cy + 54), 10)
    cv.polyline(arm_r, 18, OUTLINE)
    cv.polyline(arm_r, 10, (62, 154, 52))
    draw_card(cv, cx + 104, cy + 48, 46, 66, -12, rank="A", suit="spade")
    draw_card(cv, cx + 124, cy + 54, 46, 66, 8, rank="A", suit="heart")


def draw_cheese(cv):
    """Sweating Swiss cheese wedge in center-left with clean face placement and recessed holes."""
    # Contact shadow on table.
    cv.ellipse(402, 578, 72, 22, (8, 18, 14), alpha=0.58)

    # Clean wedge geometry: wide front face facing viewer, 3D top & right side.
    front_pts = [(328, 412), (452, 418), (446, 562), (334, 534)]
    top_pts = [(328, 412), (412, 344), (484, 366), (452, 418)]
    right_pts = [(452, 418), (484, 366), (476, 498), (446, 562)]

    cv.polygon(right_pts, (206, 134, 22), outline=OUTLINE, stroke=8)
    cv.polygon(top_pts, (255, 222, 82), outline=OUTLINE, stroke=8)
    cv.polygon(front_pts, (248, 186, 42), outline=OUTLINE, stroke=8)

    # 3D Swiss cheese holes (with inner shadow crescent).
    for hx, hy, hr, col in [
        (410, 376, 12, (226, 154, 28)),
        (445, 384, 8, (226, 154, 28)),
        (356, 502, 12, (194, 124, 20)),
        (426, 526, 11, (194, 124, 20)),
        (465, 444, 9, (168, 102, 16)),
    ]:
        cv.circle(hx, hy, hr, col, outline=OUTLINE, stroke=3.5)
        cv.arc(hx - 1, hy - 1, hr * 0.65, hr * 0.65, 190, 340, 3, (148, 86, 14), alpha=0.7)

    # Nervous wide bloodshot eyes (cleanly centered on front face!).
    cv.circle(372, 452, 15, (252, 252, 255), outline=OUTLINE, stroke=4.5)
    cv.circle(412, 456, 15, (252, 252, 255), outline=OUTLINE, stroke=4.5)
    # Pinpoint stressed pupils looking right toward the sausage's all-in!
    cv.circle(378, 453, 4.5, OUTLINE)
    cv.circle(418, 457, 4.5, OUTLINE)
    # Worried angled eyebrows.
    cv.polyline([(356, 434), (382, 426)], 5, OUTLINE)
    cv.polyline([(402, 428), (428, 438)], 5, OUTLINE)

    # Wavy grimacing mouth.
    cv.polyline([(372, 490), (383, 483), (394, 492), (405, 484), (416, 490)], 5.5, OUTLINE)

    # Flying blue sweat drops + shine.
    for sx, sy, sr in [(314, 396, 10), (492, 348, 11), (498, 418, 9), (306, 454, 8)]:
        cv.polygon([(sx, sy - sr * 1.7), (sx - sr, sy), (sx + sr, sy)], (86, 198, 255), outline=OUTLINE, stroke=3.5)
        cv.circle(sx, sy + 2, sr, (86, 198, 255), outline=OUTLINE, stroke=3.5)
        cv.circle(sx - 2.5, sy, sr * 0.35, (225, 248, 255))

    # Trembling hands holding Q7.
    draw_card(cv, 384, 574, 44, 62, -10, rank="Q", suit="club")
    draw_card(cv, 410, 578, 44, 62, 10, rank="7", suit="diamond")


def draw_egg(cv):
    """Shocked cracked egg in center-right with tapered silhouette and oozing golden yolk."""
    cx, cy = 598, 448
    # Contact shadow.
    cv.ellipse(cx, cy + 102, 66, 20, (8, 18, 14), alpha=0.55)

    # Tapered egg contour (narrower top, rounder base).
    egg_pts = (
        bezier_pts((cx, cy - 92), (cx + 52, cy - 90), (cx + 76, cy + 8), (cx + 64, cy + 56), 16)
        + bezier_pts((cx + 64, cy + 56), (cx + 50, cy + 94), (cx - 50, cy + 94), (cx - 64, cy + 56), 16)
        + bezier_pts((cx - 64, cy + 56), (cx - 76, cy + 8), (cx - 52, cy - 90), (cx, cy - 92), 16)
    )
    cv.polygon(egg_pts, (248, 244, 232), outline=OUTLINE, stroke=9)
    # Cool underside shadow & warm top-left highlight.
    cv.ellipse(cx + 14, cy + 32, 44, 48, (212, 214, 218), alpha=0.55)
    cv.ellipse(cx - 22, cy - 42, 16, 28, (255, 255, 250), angle_deg=22, alpha=0.7)

    # Golden yolk oozing from top crack!
    cv.ellipse(cx + 10, cy - 58, 28, 19, (255, 178, 28), outline=OUTLINE, stroke=5)
    cv.ellipse(cx + 4, cy - 63, 12, 6, (255, 232, 140), alpha=0.85)
    cv.circle(cx + 26, cy - 40, 8, (255, 178, 28), outline=OUTLINE, stroke=3.5)
    # Jagged crack line.
    cv.polyline(
        [(cx - 46, cy - 46), (cx - 18, cy - 28), (cx + 2, cy - 48), (cx + 28, cy - 30), (cx + 50, cy - 48)],
        6.5,
        OUTLINE,
    )
    # Tiny flying shell chip!
    cv.polygon([(cx + 58, cy - 78), (cx + 74, cy - 86), (cx + 68, cy - 66)], (248, 244, 232), outline=OUTLINE, stroke=3.5)

    # Huge shocked eyes + raised eyebrows.
    cv.polyline([(cx - 38, cy - 24), (cx - 12, cy - 28)], 5, OUTLINE)
    cv.polyline([(cx + 12, cy - 28), (cx + 38, cy - 24)], 5, OUTLINE)
    cv.circle(cx - 22, cy + 2, 17, (255, 255, 255), outline=OUTLINE, stroke=4.5)
    cv.circle(cx + 22, cy + 2, 17, (255, 255, 255), outline=OUTLINE, stroke=4.5)
    cv.circle(cx - 18, cy + 4, 4.5, OUTLINE)
    cv.circle(cx + 26, cy + 4, 4.5, OUTLINE)

    # Wide gaping 'O' mouth with tongue.
    cv.ellipse(cx, cy + 42, 16, 22, (46, 20, 26), outline=OUTLINE, stroke=5.5)
    cv.ellipse(cx, cy + 52, 10, 8, (224, 92, 92))

    # Cards in hand.
    draw_card(cv, cx - 22, cy + 108, 44, 62, -14, rank="K", suit="spade")
    draw_card(cv, cx + 8, cy + 112, 44, 62, 12, rank="2", suit="heart")


def draw_sausage(cv):
    """Cocky grinning sausage on the right shoving a massive tower of chips all-in."""
    cx, cy = 818, 512
    # Contact shadow.
    cv.ellipse(cx - 8, cy + 125, 78, 24, (8, 18, 14), alpha=0.58)

    # Plump curved sausage body with smooth rounded ends.
    body_pts = (
        bezier_pts((cx + 20, cy - 126), (cx + 76, cy - 122), (cx + 88, cy - 15), (cx + 68, cy + 55), 14)
        + bezier_pts((cx + 68, cy + 55), (cx + 48, cy + 118), (cx + 12, cy + 132), (cx - 16, cy + 128), 10)
        + bezier_pts((cx - 16, cy + 128), (cx - 64, cy + 122), (cx - 76, cy + 25), (cx - 64, cy - 45), 14)
        + bezier_pts((cx - 64, cy - 45), (cx - 52, cy - 115), (cx - 22, cy - 130), (cx + 20, cy - 126), 10)
    )
    cv.polygon(body_pts, (204, 72, 46), outline=OUTLINE, stroke=9)
    # Glossy casing highlight + grill marks.
    cv.ellipse(cx - 20, cy - 28, 18, 72, (242, 132, 96), angle_deg=14, alpha=0.75)
    cv.arc(cx + 38, cy + 20, 18, 8, 140, 230, 5, (142, 42, 26), alpha=0.6)
    cv.arc(cx + 32, cy + 46, 18, 8, 140, 230, 5, (142, 42, 26), alpha=0.6)
    # Tied sausage casing knot at top.
    cv.ellipse(cx + 22, cy - 128, 17, 11, (166, 52, 34), outline=OUTLINE, stroke=5.5, angle_deg=14)

    # Half-lidded confident eyes + cocky brows.
    cv.circle(cx - 20, cy - 48, 13, (255, 255, 255), outline=OUTLINE, stroke=4.5)
    cv.circle(cx + 18, cy - 44, 13, (255, 255, 255), outline=OUTLINE, stroke=4.5)
    cv.circle(cx - 24, cy - 47, 4.5, OUTLINE)
    cv.circle(cx + 14, cy - 43, 4.5, OUTLINE)
    # Smug eyelids.
    cv.polygon([(cx - 34, cy - 62), (cx - 6, cy - 60), (cx - 6, cy - 52), (cx - 34, cy - 54)], (178, 58, 36), outline=OUTLINE, stroke=3)
    cv.polygon([(cx + 4, cy - 58), (cx + 32, cy - 54), (cx + 32, cy - 46), (cx + 4, cy - 50)], (178, 58, 36), outline=OUTLINE, stroke=3)

    # Huge confident toothy grin.
    cv.polygon(
        [(cx - 38, cy - 16), (cx + 28, cy - 6), (cx + 16, cy + 28), (cx - 30, cy + 20)],
        (255, 252, 245),
        outline=OUTLINE,
        stroke=5.5,
    )
    cv.polyline([(cx - 12, cy - 12), (cx - 14, cy + 22)], 3.5, OUTLINE)
    cv.polyline([(cx + 8, cy - 9), (cx + 5, cy + 25)], 3.5, OUTLINE)
    # Cocky toothpick sticking out to the right!
    cv.polyline([(cx + 22, cy + 16), (cx + 48, cy + 24)], 4, (242, 214, 148))

    # Bent expressive arms with elbows pushing the all-in chip tower forward!
    arm1 = bezier_pts((cx - 56, cy + 36), (cx - 102, cy + 56), (722, 668), (696, 725), 14)
    cv.polyline(arm1, 20, OUTLINE)
    cv.polyline(arm1, 12, (204, 72, 46))
    cv.circle(696, 725, 14, (204, 72, 46), outline=OUTLINE, stroke=4.5)

    arm2 = bezier_pts((cx - 24, cy + 78), (cx - 72, cy + 118), (708, 756), (674, 792), 14)
    cv.polyline(arm2, 20, OUTLINE)
    cv.polyline(arm2, 12, (204, 72, 46))
    cv.circle(674, 792, 14, (204, 72, 46), outline=OUTLINE, stroke=4.5)

    # Sausage's face-down hole cards on the felt (is he bluffing?).
    draw_card(cv, cx - 22, cy + 148, 42, 58, -12, face_down=True)
    draw_card(cv, cx + 6, cy + 152, 42, 58, 10, face_down=True)


def draw_poker_action(cv):
    """Draw flop cards, dealer button, center pot, sausage's all-in shove, and ALL IN! burst."""
    # Flop cards (scary board: A♦ K♣ Q♦).
    draw_card(cv, 434, 682, 54, 76, -8, rank="A", suit="diamond")
    draw_card(cv, 502, 676, 54, 76, 2, rank="K", suit="club")
    draw_card(cv, 570, 684, 54, 76, 10, rank="Q", suit="diamond")

    # Dealer button ('D') near pickle/cheese.
    cv.circle(292, 654, 18, (245, 242, 232), outline=OUTLINE, stroke=4)
    draw_bitmap_text(cv, "D", 285, 646, scale=2.2, color=OUTLINE, spacing=1)

    # Center pot chips.
    red_gold = [((215, 46, 54), (255, 232, 120)), ((36, 98, 205), (245, 245, 250))]
    blue_white = [((36, 98, 205), (245, 245, 250)), ((240, 182, 42), (255, 248, 220))]
    gold_red = [((242, 186, 44), (255, 250, 225)), ((215, 46, 54), (255, 250, 225))]

    draw_chip_stack(cv, 462, 804, 4, red_gold, radius=23)
    draw_chip_stack(cv, 520, 816, 5, blue_white, radius=23)
    # Loose bottle-cap ante on the felt!
    cv.ellipse(396, 782, 15, 7, (224, 172, 42), outline=OUTLINE, stroke=3)

    # Sausage's towering ALL-IN chip shove!
    draw_chip_stack(cv, 622, 768, 8, gold_red, radius=25)
    draw_chip_stack(cv, 682, 788, 10, red_gold, radius=25)
    draw_chip_stack(cv, 640, 828, 6, blue_white, radius=25)
    # Two loose chips tumbling forward from the shove.
    cv.ellipse(578, 796, 18, 9, (242, 186, 44), outline=OUTLINE, stroke=3.5, angle_deg=-15)
    cv.ellipse(592, 832, 18, 9, (215, 46, 54), outline=OUTLINE, stroke=3.5, angle_deg=12)

    # Crisp motion swoosh lines.
    cv.polyline([(740, 738), (696, 728)], 5, (255, 242, 165))
    cv.polyline([(752, 760), (706, 750)], 5, (255, 242, 165))
    cv.polyline([(732, 818), (692, 810)], 4.5, (255, 242, 165))

    # Bold comic "ALL IN!" speech bubble above sausage.
    bx, by, bw, bh = 696, 226, 246, 84
    cv.polygon([(776, 304), (812, 304), (792, 348)], (255, 222, 62), outline=OUTLINE, stroke=6)
    cv.round_rect(bx, by, bw, bh, 20, (255, 222, 62), outline=OUTLINE, stroke=7)
    cv.round_rect(bx + 8, by + 6, bw - 16, 10, 5, (255, 246, 155), alpha=0.75)
    draw_bitmap_text(cv, "ALL IN!", bx + 26, by + 24, scale=5.2, color=(205, 28, 38), shadow=OUTLINE, spacing=1)


def main():
    cv = Canvas(W, H)
    draw_fridge_background(cv)
    draw_clock_3am(cv)
    draw_poker_table(cv)

    draw_cheese(cv)
    draw_egg(cv)
    draw_pickle(cv)
    draw_sausage(cv)
    draw_poker_action(cv)

    cv.vignette(strength=0.38)

    write_png(OUT_PATH, W, H, cv.buf)
    size = os.path.getsize(OUT_PATH)
    print(f"Wrote {OUT_PATH} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
