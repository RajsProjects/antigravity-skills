"""Render the 24s 1080p launch promo video for product-promo-video-studio.

Uses generated text-free studio plates with 2.5D camera motion, supersampled
deterministic motion graphics, cut-synced audio, and FFmpeg H.264 encoding.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH = 1920
HEIGHT = 1080
FPS = 30
DURATION = 24.0
TOTAL_FRAMES = int(round(DURATION * FPS))

ROOT = Path(__file__).resolve().parent
PLATES_DIR = ROOT / "assets" / "plates"
AUDIO_WAV = ROOT / "assets" / "audio" / "soundtrack.wav"
RENDERS_DIR = ROOT / "renders"
OUT_MP4 = RENDERS_DIR / "product_promo_video_studio_launch_1080p.mp4"
OUT_THUMB = RENDERS_DIR / "thumbnail_1080p.png"
MANIFEST_JSON = ROOT / "generation-manifest.json"

# Brand & studio palette: Brown, Cream (Creme), and Black
BG_DARK = (14, 10, 8)
TEAL = (146, 98, 62)          # Rich walnut/saddle brown (primary accent)
TEAL_BRIGHT = (196, 146, 100) # Warm caramel-cognac brown (bright accent)
TEAL_DIM = (98, 65, 42)       # Deep espresso brown
AMBER = (232, 212, 180)       # Warm creme-champagne highlight
AMBER_SOFT = (204, 176, 140)  # Soft latte-cream accent
WHITE = (245, 236, 220)       # Crisp warm creme primary text
SLATE_LIGHT = (218, 200, 174) # Soft parchment cream body text
SLATE_MUTED = (166, 146, 122) # Warm taupe-brown labels/borders
SLATE_DIM = (122, 104, 84)    # Muted cocoa metadata

FONTS_DIR = Path(r"C:\Windows\Fonts")


def load_font(filename: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a system TrueType font cleanly with fallback."""
    path = FONTS_DIR / filename
    if not path.is_file():
        return ImageFont.load_default()
    return ImageFont.truetype(str(path), size=size)


class FontSet:
    """Preloaded supersampled (2x) and 1x typography assets."""

    def __init__(self, scale: int = 2) -> None:
        s = scale
        self.eyebrow = load_font("consolab.ttf", 19 * s)
        self.hero = load_font("segoeuib.ttf", 72 * s)
        self.hero_serif = load_font("georgiab.ttf", 72 * s)
        self.title_lg = load_font("segoeuib.ttf", 58 * s)
        self.title_md = load_font("segoeuib.ttf", 50 * s)
        self.subtitle = load_font("segoeui.ttf", 26 * s)
        self.card_title = load_font("segoeuib.ttf", 26 * s)
        self.card_body = load_font("segoeui.ttf", 22 * s)
        self.mono_lg = load_font("consolab.ttf", 24 * s)
        self.mono_md = load_font("consola.ttf", 21 * s)
        self.mono_sm = load_font("consola.ttf", 17 * s)
        self.badge = load_font("segoeuib.ttf", 18 * s)
        self.footer = load_font("segoeui.ttf", 16 * s)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_out_quart(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 4


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def norm_t(t: float, start: float, end: float) -> float:
    if end <= start:
        return 1.0 if t >= end else 0.0
    return clamp((t - start) / (end - start))


def grade_brown_cream_black(rgb: np.ndarray) -> np.ndarray:
    """Map studio plate luminance to a rich obsidian black, espresso brown, and warm cream grade."""
    f = rgb.astype(np.float32) / 255.0
    # Perceptual luminance
    lum = 0.2126 * f[:, :, 0] + 0.7152 * f[:, :, 1] + 0.0722 * f[:, :, 2]
    # Gentle contrast lift for rich dark blacks and glowing cream speculars
    lum = np.clip((lum - 0.015) * 1.12, 0.0, 1.0)
    lum = np.power(lum, 0.94)

    # 4-stop cinematic ramp: obsidian black -> dark espresso -> warm walnut brown -> warm cream
    xp = np.array([0.0, 0.22, 0.58, 1.0], dtype=np.float32)
    r = np.interp(lum, xp, np.array([10.0, 56.0, 150.0, 244.0], dtype=np.float32))
    g = np.interp(lum, xp, np.array([8.0, 38.0, 102.0, 232.0], dtype=np.float32))
    b = np.interp(lum, xp, np.array([6.0, 26.0, 68.0, 210.0], dtype=np.float32))
    graded = np.stack([r, g, b], axis=-1)

    # Retain 18% subtle desaturated warmth from original highlights for metallic/glass realism
    warm_orig = np.stack(
        [
            np.clip(rgb[:, :, 0].astype(np.float32) * 1.04, 0, 255),
            np.clip(rgb[:, :, 1].astype(np.float32) * 0.88, 0, 255),
            np.clip(rgb[:, :, 2].astype(np.float32) * 0.70, 0, 255),
        ],
        axis=-1,
    )
    blended = graded * 0.84 + warm_orig * 0.16
    return np.clip(blended, 0, 255).astype(np.uint8)


def load_plate(filename: str) -> np.ndarray:
    """Load a studio keyframe plate, upscale to 1920x1080, and apply brown/cream/black grade."""
    path = PLATES_DIR / filename
    img = Image.open(path).convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    return grade_brown_cream_black(np.asarray(img, dtype=np.uint8))


def transform_plate(
    plate: np.ndarray,
    scale: float = 1.0,
    shift_x: float = 0.0,
    shift_y: float = 0.0,
    blur_sigma: float = 0.0,
    darken: float = 1.0,
) -> np.ndarray:
    """Apply smooth sub-pixel camera zoom/pan, optional optical blur, and exposure trim."""
    cx, cy = WIDTH * 0.5, HEIGHT * 0.5
    mat = np.array(
        [
            [scale, 0.0, cx * (1.0 - scale) + shift_x],
            [0.0, scale, cy * (1.0 - scale) + shift_y],
        ],
        dtype=np.float32,
    )
    warped = cv2.warpAffine(
        plate,
        mat,
        (WIDTH, HEIGHT),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    if blur_sigma > 0.2:
        warped = cv2.GaussianBlur(warped, (0, 0), sigmaX=blur_sigma, sigmaY=blur_sigma)
    if darken < 0.999:
        warped = np.clip(warped.astype(np.float32) * darken, 0, 255).astype(np.uint8)
    return warped


def build_vignette_mask() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Precompute coordinate grids and subtle cinema lens edge vignette mask."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    nx = (xx - WIDTH * 0.5) / (WIDTH * 0.56)
    ny = (yy - HEIGHT * 0.5) / (HEIGHT * 0.62)
    r2 = nx * nx + ny * ny
    vig = np.clip(1.0 - 0.34 * (r2 ** 1.35), 0.55, 1.0)
    return vig[:, :, None], xx, yy


def composite_rgba(base_rgb: np.ndarray, overlay_rgba: np.ndarray) -> np.ndarray:
    """Alpha-composite an RGBA uint8 overlay onto an RGB uint8 frame."""
    alpha = overlay_rgba[:, :, 3:4].astype(np.float32) / 255.0
    fg = overlay_rgba[:, :, :3].astype(np.float32)
    bg = base_rgb.astype(np.float32)
    out = fg * alpha + bg * (1.0 - alpha)
    return np.clip(out, 0, 255).astype(np.uint8)


def new_ss_canvas() -> Image.Image:
    """Create a 2x supersampled transparent RGBA canvas for ultra-crisp UI & typography."""
    return Image.new("RGBA", (WIDTH * 2, HEIGHT * 2), (0, 0, 0, 0))


def finish_ss_canvas(canvas: Image.Image) -> np.ndarray:
    """Downsample 2x canvas to 1920x1080 RGBA numpy array quickly with INTER_AREA."""
    arr = np.asarray(canvas, dtype=np.uint8)
    return cv2.resize(arr, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)


def rgba(color: tuple[int, int, int], alpha: float) -> tuple[int, int, int, int]:
    return (color[0], color[1], color[2], int(round(clamp(alpha) * 255)))


def draw_glass_card(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    alpha: float,
    radius: int = 20,
    fill_rgb: tuple[int, int, int] = (18, 13, 10),
    fill_opacity: float = 0.86,
    border_rgb: tuple[int, int, int] = (186, 134, 90),
    border_opacity: float = 0.28,
    accent_top: tuple[int, int, int] | None = None,
) -> None:
    """Draw a 2x-scaled warm dark-espresso smoked-glass card with soft shadow and crisp border."""
    x0, y0, x1, y1 = [v * 2 for v in box]
    r = radius * 2
    if alpha <= 0.01:
        return
    # Soft outer shadow halo
    for pad, op in ((14, 0.14), (7, 0.24)):
        draw.rounded_rectangle(
            (x0 - pad, y0 + pad // 2, x1 + pad, y1 + pad + 6),
            radius=r + pad // 2,
            fill=(4, 2, 1, int(round(255 * op * alpha))),
        )
    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=r,
        fill=rgba(fill_rgb, fill_opacity * alpha),
        outline=rgba(border_rgb, border_opacity * alpha),
        width=2,
    )
    if accent_top is not None:
        draw.line(
            [(x0 + r, y0 + 2), (x1 - r, y0 + 2)],
            fill=rgba(accent_top, 0.75 * alpha),
            width=3,
        )


def draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    alpha: float,
    accent: tuple[int, int, int] = TEAL,
    fill_opacity: float = 0.16,
    pad_x: int = 18,
    pad_y: int = 9,
) -> int:
    """Draw a crisp 2x-scaled pill badge and return its 1x width."""
    if alpha <= 0.01:
        return 0
    sx, sy = x * 2, y * 2
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw = tw + pad_x * 4
    ph = th + pad_y * 4
    draw.rounded_rectangle(
        (sx, sy, sx + pw, sy + ph),
        radius=ph // 2,
        fill=rgba(accent, fill_opacity * alpha),
        outline=rgba(accent, 0.65 * alpha),
        width=2,
    )
    draw.text(
        (sx + pad_x * 2 - bbox[0], sy + pad_y * 2 - bbox[1]),
        text,
        font=font,
        fill=rgba(WHITE, alpha),
    )
    return pw // 2


def draw_text_2x(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    color: tuple[int, int, int],
    alpha: float,
    anchor: str = "la",
) -> None:
    if alpha <= 0.01:
        return
    draw.text((x * 2, y * 2), text, font=font, fill=rgba(color, alpha), anchor=anchor)


def render_s01(
    t: float, plate: np.ndarray, fonts: FontSet, xx: np.ndarray, yy: np.ndarray
) -> np.ndarray:
    """S01 (0.0-3.5s): Hook - Stop prompting chaos. Direct every frame."""
    p = norm_t(t, 0.0, 3.5)
    zoom = 1.00 + 0.09 * ease_in_out_cubic(p)
    shift_x = -18.0 * ease_out_cubic(p)
    frame = transform_plate(plate, scale=zoom, shift_x=shift_x, darken=0.95)

    # Left-side gradient scrim so dark copy contrast stays effortless
    scrim = np.linspace(0.72, 0.0, WIDTH, dtype=np.float32)
    scrim = np.clip((scrim - 0.15) * 1.15, 0.0, 0.68)[None, :, None]
    frame = np.clip(frame.astype(np.float32) * (1.0 - scrim) + np.array(BG_DARK) * scrim, 0, 255).astype(np.uint8)

    # Subtle animated teal optical glint sweeping vertically along the lens rim
    glint_alpha = float(np.sin(np.pi * clamp(norm_t(t, 0.3, 2.8)))) * 0.10
    if glint_alpha > 0.005:
        gx = int(1180 + 220 * p)
        glow = np.exp(-(((xx - gx) / 140.0) ** 2 + ((yy - 500.0) / 260.0) ** 2)) * glint_alpha
        frame = np.clip(frame.astype(np.float32) + glow[:, :, None] * np.array(TEAL), 0, 255).astype(np.uint8)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)

    # Transition cleanly: fade UI out gently right before cut without double-dimming plate
    ui_fade = 1.0 - ease_in_out_cubic(norm_t(t, 3.18, 3.44))
    a_pill = ease_out_cubic(norm_t(t, 0.18, 0.65)) * ui_fade
    y_pill = int(288 + 18 * (1.0 - ease_out_cubic(norm_t(t, 0.18, 0.65))))
    draw_pill(draw, 168, y_pill, "ANTIGRAVITY AGENT SKILL", fonts.eyebrow, a_pill, accent=TEAL)

    a_l1 = ease_out_cubic(norm_t(t, 0.38, 0.92)) * ui_fade
    y_l1 = int(378 + 26 * (1.0 - ease_out_cubic(norm_t(t, 0.38, 0.92))))
    draw_text_2x(draw, 168, y_l1, "Stop prompting chaos.", fonts.hero, WHITE, a_l1)

    a_l2 = ease_out_cubic(norm_t(t, 0.85, 1.40)) * ui_fade
    y_l2 = int(466 + 26 * (1.0 - ease_out_cubic(norm_t(t, 0.85, 1.40))))
    draw_text_2x(draw, 168, y_l2, "Direct every frame.", fonts.hero_serif, AMBER, a_l2)

    # Animated horizontal teal-to-amber hairline rule
    line_prog = ease_out_quart(norm_t(t, 1.15, 1.85))
    if line_prog > 0.01 and ui_fade > 0.01:
        lx0, ly, lx1 = 168 * 2, 578 * 2, int((168 + 380 * line_prog) * 2)
        draw.line([(lx0, ly), (lx1, ly)], fill=rgba(TEAL_BRIGHT, 0.9 * ui_fade), width=5)

    a_sub = ease_out_cubic(norm_t(t, 1.40, 2.00)) * ui_fade
    y_sub = int(608 + 16 * (1.0 - ease_out_cubic(norm_t(t, 1.40, 2.00))))
    draw_text_2x(
        draw,
        168,
        y_sub,
        "Turn product facts & assets into structured,",
        fonts.subtitle,
        SLATE_LIGHT,
        a_sub,
    )
    draw_text_2x(
        draw,
        168,
        y_sub + 40,
        "brand-safe promotional videos.",
        fonts.subtitle,
        SLATE_LIGHT,
        a_sub,
    )

    frame = composite_rgba(frame, finish_ss_canvas(canvas))
    if t < 0.25:
        fade_in = ease_out_cubic(norm_t(t, 0.0, 0.25))
        frame = np.clip(frame.astype(np.float32) * fade_in, 0, 255).astype(np.uint8)
    return frame


def render_s02(t: float, plate: np.ndarray, fonts: FontSet) -> np.ndarray:
    """S02 (3.5-7.5s): Product Reveal & Modular Skill Architecture."""
    p = norm_t(t, 3.5, 7.5)
    zoom = 1.03 + 0.05 * ease_out_cubic(p)
    shift_x = -24.0 + 44.0 * ease_in_out_cubic(p)
    frame = transform_plate(plate, scale=zoom, shift_x=shift_x, darken=0.82)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)
    fade_out = 1.0 - ease_in_out_cubic(norm_t(t, 7.20, 7.46))

    # Left Column: Brand Lockup
    a_cmd = ease_out_cubic(norm_t(t, 3.42, 3.92)) * fade_out
    draw_pill(draw, 160, 240, "/product-promo-video-studio", fonts.mono_sm, a_cmd, accent=TEAL)

    a_title = ease_out_cubic(norm_t(t, 3.55, 4.10)) * fade_out
    y_t = int(318 + 20 * (1.0 - ease_out_cubic(norm_t(t, 3.55, 4.10))))
    draw_text_2x(draw, 160, y_t, "Product Promo", fonts.title_lg, WHITE, a_title)
    draw_text_2x(draw, 160, y_t + 68, "Video Studio", fonts.title_lg, TEAL_BRIGHT, a_title)

    a_desc = ease_out_cubic(norm_t(t, 4.10, 4.65)) * fade_out
    draw_text_2x(
        draw,
        160,
        482,
        "A self-contained Antigravity workflow skill",
        fonts.subtitle,
        SLATE_LIGHT,
        a_desc,
    )
    draw_text_2x(
        draw,
        160,
        522,
        "built on progressive disclosure & JSON Schema.",
        fonts.subtitle,
        SLATE_LIGHT,
        a_desc,
    )

    chips = [
        ("SKILL.md", TEAL, 4.45),
        ("5 Playbooks", AMBER, 4.65),
        ("JSON Schema", TEAL, 4.85),
    ]
    cx = 160
    for label, col, t0 in chips:
        ac = ease_out_cubic(norm_t(t, t0, t0 + 0.40)) * fade_out
        w = draw_pill(draw, cx, 594, label, fonts.badge, ac, accent=col, fill_opacity=0.14)
        cx += max(w, 120) + 16

    # Right Column: Frosted Package Tree Card
    a_card = ease_out_cubic(norm_t(t, 3.75, 4.30)) * fade_out
    slide_x = int(28 * (1.0 - ease_out_cubic(norm_t(t, 3.75, 4.30))))
    card_box = (870 + slide_x, 200, 1760 + slide_x, 860)
    draw_glass_card(draw, card_box, a_card, radius=22, accent_top=TEAL)

    if a_card > 0.02:
        # Card top chrome (warm espresso/bronze/cream studio dots)
        for idx, dot_col in enumerate([(146, 98, 62), (196, 146, 100), (242, 231, 211)]):
            dx = (898 + slide_x + idx * 24) * 2
            dy = 228 * 2
            draw.ellipse((dx - 10, dy - 10, dx + 10, dy + 10), fill=rgba(dot_col, 0.88 * a_card))
        draw_text_2x(
            draw,
            980 + slide_x,
            218,
            "skills/product-promo-video-studio/",
            fonts.mono_sm,
            SLATE_MUTED,
            a_card,
        )
        draw.line(
            [((870 + slide_x) * 2, 264 * 2), ((1760 + slide_x) * 2, 264 * 2)],
            fill=rgba(SLATE_MUTED, 0.22 * a_card),
            width=2,
        )

    tree_rows = [
        ("product-promo-video-studio/", "", WHITE, 4.10),
        ("├── SKILL.md", "Core rules & 9-step workflow", TEAL_BRIGHT, 4.28),
        ("├── references/", "", SLATE_LIGHT, 4.46),
        ("│   ├── visual-style-playbook.md", "8 visual directions", SLATE_MUTED, 4.60),
        ("│   ├── camera-movement-catalog.md", "12 physical camera moves", SLATE_MUTED, 4.74),
        ("│   ├── motion-graphics-playbook.md", "Safe zones & timing", SLATE_MUTED, 4.88),
        ("│   ├── video-prompt-blueprint.md", "11-part prompt template", SLATE_MUTED, 5.02),
        ("│   └── quality-control-checklist.md", "Pre-delivery audit", SLATE_MUTED, 5.16),
        ("├── assets/shotlist.schema.json", "Draft 2020-12 schema", AMBER, 5.34),
        ("└── examples/sample-shotlist.json", "Illustrative 5-shot flow", AMBER_SOFT, 5.50),
    ]
    row_y = 296
    for left_txt, right_txt, col, t_start in tree_rows:
        ar = ease_out_cubic(norm_t(t, t_start, t_start + 0.35)) * fade_out
        rx_off = int(12 * (1.0 - ease_out_cubic(norm_t(t, t_start, t_start + 0.35))))
        draw_text_2x(draw, 902 + slide_x + rx_off, row_y, left_txt, fonts.mono_sm, col, ar)
        if right_txt:
            draw_text_2x(
                draw,
                1728 + slide_x,
                row_y,
                right_txt,
                fonts.mono_sm,
                SLATE_DIM,
                ar,
                anchor="ra",
            )
        row_y += 52

    return composite_rgba(frame, finish_ss_canvas(canvas))


def render_s03(t: float, plate: np.ndarray, fonts: FontSet) -> np.ndarray:
    """S03 (7.5-11.5s): Schema-Validated Shot List & Timeline Scrub."""
    p = norm_t(t, 7.5, 11.5)
    zoom = 1.00 + 0.07 * ease_in_out_cubic(p)
    blur = 0.5 + 3.2 * ease_out_cubic(norm_t(t, 7.5, 9.0))
    frame = transform_plate(plate, scale=zoom, blur_sigma=blur, darken=0.84)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)
    fade_out = 1.0 - ease_in_out_cubic(norm_t(t, 11.20, 11.46))

    a_head = ease_out_cubic(norm_t(t, 7.40, 7.95)) * fade_out
    draw_pill(draw, 160, 108, "01 / PRE-PRODUCTION", fonts.eyebrow, a_head, accent=TEAL)
    draw_text_2x(draw, 160, 168, "Plan shots, not montages.", fonts.title_md, WHITE, a_head)

    a_schema = ease_out_cubic(norm_t(t, 7.65, 8.15)) * fade_out
    draw_pill(
        draw,
        1305,
        172,
        "shotlist.schema.json · Draft 2020-12",
        fonts.mono_sm,
        a_schema,
        accent=AMBER,
        fill_opacity=0.14,
    )

    # Central Timeline HUD Card (leaves lower rail visible at y=785..1080)
    a_hud = ease_out_cubic(norm_t(t, 7.45, 8.00)) * fade_out
    hud_box = (160, 258, 1760, 745)
    draw_glass_card(draw, hud_box, a_hud, radius=24, fill_opacity=0.86, accent_top=AMBER)

    if a_hud > 0.02:
        # Timecode ruler across top of HUD (ticks nicely padded inside card edges)
        ruler_y = 304 * 2
        draw.line([(204 * 2, ruler_y), (1716 * 2, ruler_y)], fill=rgba(SLATE_MUTED, 0.30 * a_hud), width=2)
        for idx, tc in enumerate(["00:00", "00:04", "00:08", "00:12", "00:16", "00:20"]):
            tx = 224 + idx * 290
            draw.line([(tx * 2, ruler_y - 12), (tx * 2, ruler_y + 12)], fill=rgba(SLATE_MUTED, 0.45 * a_hud), width=2)
            draw_text_2x(draw, tx, 278, tc, fonts.mono_sm, SLATE_MUTED, a_hud, anchor="ma")

    # 4 shot blocks inside timeline
    shot_blocks = [
        ("S01 · HOOK", "Macro glide", "0.0 - 2.0 s", 204, 558, TEAL, 8.00),
        ("S02 · REVEAL", "Controlled arc", "2.0 - 5.5 s", 574, 948, TEAL_BRIGHT, 8.18),
        ("S03 · FEATURE", "Slow push-in", "5.5 - 10.0 s", 964, 1344, AMBER, 8.36),
        ("S04 · CTA", "Lateral slider", "10.0 - 15.0 s", 1360, 1716, TEAL, 8.54),
    ]
    scrub = ease_in_out_cubic(norm_t(t, 8.20, 10.90))
    playhead_x = int(204 + (1700 - 204) * scrub)

    active_block = shot_blocks[0]
    for blk in shot_blocks:
        if playhead_x >= blk[3]:
            active_block = blk

    for sid, move, timing, bx0, bx1, col, t_start in shot_blocks:
        ab = ease_out_cubic(norm_t(t, t_start, t_start + 0.35)) * fade_out
        is_active = (sid == active_block[0]) and t >= 8.20
        border_op = 0.90 if is_active else 0.30
        fill_op = 0.24 if is_active else 0.10
        draw.rounded_rectangle(
            (bx0 * 2, 336 * 2, bx1 * 2, 502 * 2),
            radius=28,
            fill=rgba(col, fill_op * ab),
            outline=rgba(col, border_op * ab),
            width=4 if is_active else 2,
        )
        draw_text_2x(draw, bx0 + 22, 358, sid, fonts.badge, WHITE, ab)
        draw_text_2x(draw, bx0 + 22, 398, move, fonts.card_title, col if is_active else SLATE_LIGHT, ab)
        draw_text_2x(draw, bx0 + 22, 448, timing, fonts.mono_sm, SLATE_MUTED, ab)

    # Active shot specification inspector bar inside bottom of HUD
    a_spec = ease_out_cubic(norm_t(t, 8.25, 8.70)) * fade_out
    draw.rounded_rectangle(
        (204 * 2, 540 * 2, 1716 * 2, 698 * 2),
        radius=24,
        fill=rgba((12, 9, 7), 0.82 * a_spec),
        outline=rgba(SLATE_MUTED, 0.28 * a_spec),
        width=2,
    )
    specs = [
        ("ACTIVE SHOT", active_block[0], TEAL_BRIGHT),
        ("CAMERA MOVE", active_block[1], AMBER),
        ("FOCUS & EASING", "Specified per shot · ease-out", WHITE),
        ("CONTINUITY", "Logo, label & geometry locked", SLATE_LIGHT),
    ]
    for idx, (k, v, vc) in enumerate(specs):
        sx = 236 + idx * 372
        draw_text_2x(draw, sx, 566, k, fonts.mono_sm, SLATE_DIM, a_spec)
        draw_text_2x(draw, sx, 608, v, fonts.card_body, vc, a_spec)

    # Animated Playhead needle across timeline
    a_play = ease_out_cubic(norm_t(t, 8.15, 8.45)) * fade_out
    if a_play > 0.02:
        px2 = playhead_x * 2
        draw.line([(px2, 294 * 2), (px2, 514 * 2)], fill=rgba(AMBER, 0.95 * a_play), width=5)
        draw.polygon(
            [(px2, 282 * 2), (px2 - 14, 300 * 2), (px2 + 14, 300 * 2)],
            fill=rgba(AMBER, a_play),
        )

    return composite_rgba(frame, finish_ss_canvas(canvas))


def render_s04(t: float, plate: np.ndarray, fonts: FontSet) -> np.ndarray:
    """S04 (11.5-16.0s): Identity Protection & Deterministic Post-Production Stack."""
    p = norm_t(t, 11.5, 16.0)
    zoom = 1.04
    shift_x = 28.0 - 56.0 * p  # Smooth linear lateral slider
    frame = transform_plate(plate, scale=zoom, shift_x=shift_x, darken=0.80)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)
    fade_out = 1.0 - ease_in_out_cubic(norm_t(t, 15.70, 15.96))

    a_head = ease_out_cubic(norm_t(t, 11.40, 11.95)) * fade_out
    draw_pill(draw, 160, 106, "02 / PRODUCTION ARCHITECTURE", fonts.eyebrow, a_head, accent=AMBER)
    draw_text_2x(draw, 160, 166, "Protect identity. Render text in post.", fonts.title_md, WHITE, a_head)
    draw_text_2x(
        draw,
        160,
        232,
        "Never rely on video generation models to preserve logos or spell brand copy.",
        fonts.subtitle,
        SLATE_LIGHT,
        a_head,
    )

    layers = [
        (
            "01 / SOURCE PLATE",
            "Brand Assets Locked",
            "Supplied product photos, packaging & logos stay locked as source-of-truth.",
            160,
            320,
            TEAL,
            11.95,
        ),
        (
            "02 / CAMERA & LIGHTING",
            "12 Cataloged Moves",
            "Push-in, orbit, slider, tilt, rack focus & macro glide matched to story.",
            480,
            516,
            TEAL_BRIGHT,
            12.60,
        ),
        (
            "03 / DETERMINISTIC POST",
            "Editable Graphics & Mix",
            "Vector titles, callouts, safe zones, captions & balanced stereo audio.",
            800,
            712,
            AMBER,
            13.25,
        ),
    ]

    card_w = 960
    card_h = 166
    for idx, (tag, title, desc, x0, y0, col, t_start) in enumerate(layers):
        prog = ease_out_cubic(norm_t(t, t_start, t_start + 0.50))
        al = prog * fade_out
        slide = int(34 * (1.0 - prog))
        box = (x0 + slide, y0, x0 + card_w + slide, y0 + card_h)
        draw_glass_card(draw, box, al, radius=20, fill_opacity=0.88, accent_top=col)
        draw_pill(draw, x0 + 28 + slide, y0 + 26, tag, fonts.mono_sm, al, accent=col)
        draw_text_2x(draw, x0 + 312 + slide, y0 + 29, title, fonts.card_title, WHITE, al)
        draw_text_2x(draw, x0 + 28 + slide, y0 + 98, desc, fonts.card_body, SLATE_LIGHT, al)

        # Clean L-shaped connector from bottom-left of card to left edge of next card (zero text overlap)
        if idx < 2:
            c_prog = ease_out_quart(norm_t(t, t_start + 0.35, t_start + 0.72))
            if c_prog > 0.02 and fade_out > 0.02:
                next_x0 = layers[idx + 1][3]
                next_y_mid = layers[idx + 1][4] + card_h // 2
                elbow_x = (x0 + 130) * 2
                start_y = (y0 + card_h) * 2
                target_y = next_y_mid * 2
                target_x = next_x0 * 2
                if c_prog <= 0.5:
                    sub_p = c_prog * 2.0
                    cur_y = int(start_y + (target_y - start_y) * sub_p)
                    draw.line([(elbow_x, start_y), (elbow_x, cur_y)], fill=rgba(col, 0.85 * fade_out), width=5)
                else:
                    sub_p = (c_prog - 0.5) * 2.0
                    cur_x = int(elbow_x + (target_x - elbow_x) * sub_p)
                    draw.line(
                        [(elbow_x, start_y), (elbow_x, target_y), (cur_x, target_y)],
                        fill=rgba(col, 0.85 * fade_out),
                        width=5,
                    )

    return composite_rgba(frame, finish_ss_canvas(canvas))


def render_s05(t: float, plate: np.ndarray, fonts: FontSet) -> np.ndarray:
    """S05 (16.0-19.5s): Quality Control & Technical Verification."""
    p = norm_t(t, 16.0, 19.5)
    zoom = 1.09 - 0.09 * ease_out_cubic(p)  # Pull-back reveal
    frame = transform_plate(plate, scale=zoom, darken=0.84)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)
    fade_out = 1.0 - ease_in_out_cubic(norm_t(t, 19.18, 19.46))

    a_card = ease_out_cubic(norm_t(t, 15.80, 16.30)) * fade_out
    draw_glass_card(draw, (220, 128, 1700, 932), a_card, radius=26, fill_opacity=0.88, accent_top=TEAL)

    draw_pill(draw, 272, 168, "03 / QUALITY CONTROL CHECKLIST", fonts.eyebrow, a_card, accent=TEAL)
    draw_text_2x(draw, 272, 224, "Verify every frame before delivery.", fonts.title_md, WHITE, a_card)

    checks = [
        ("Product silhouette, brand marks & approved claims match references", 16.35),
        ("Camera moves remain smooth, motivated & free of product warping", 16.79),
        ("Deterministic typography verified for contrast, spelling & safe zones", 17.23),
        ("Balanced stereo audio mix verified with clean headroom (-1.5 dBFS)", 17.67),
        ("Honest pipeline disclosure & editable project files prepared for handoff", 18.11),
    ]

    ry = 326
    for text, t_check in checks:
        row_a = ease_out_cubic(norm_t(t, 16.18, 16.52)) * fade_out
        done_p = ease_out_cubic(norm_t(t, t_check, t_check + 0.25))

        # Check circle & checkmark
        cx, cy = 296 * 2, (ry + 18) * 2
        r = 26
        bg_col = TEAL if done_p > 0.35 else SLATE_DIM
        draw.ellipse(
            (cx - r, cy - r, cx + r, cy + r),
            fill=rgba(bg_col, (0.25 + 0.65 * done_p) * row_a),
            outline=rgba(TEAL_BRIGHT if done_p > 0.35 else SLATE_MUTED, row_a),
            width=3,
        )
        if done_p > 0.2:
            draw.line(
                [(cx - 12, cy + 1), (cx - 2, cy + 11), (cx + 13, cy - 10)],
                fill=rgba(WHITE, done_p * row_a),
                width=6,
            )

        txt_col = WHITE if done_p > 0.4 else SLATE_MUTED
        draw_text_2x(draw, 342, ry + 2, text, fonts.card_body, txt_col, row_a)
        draw.line(
            [(272 * 2, (ry + 62) * 2), (1648 * 2, (ry + 62) * 2)],
            fill=rgba(SLATE_MUTED, 0.14 * row_a),
            width=2,
        )
        ry += 92

    # Bottom technical readout bar
    a_spec = ease_out_cubic(norm_t(t, 18.25, 18.70)) * fade_out
    draw.rounded_rectangle(
        (272 * 2, 816 * 2, 1648 * 2, 886 * 2),
        radius=20,
        fill=rgba((11, 8, 6), 0.88 * a_spec),
        outline=rgba(AMBER, 0.55 * a_spec),
        width=2,
    )
    draw_text_2x(
        draw,
        960,
        851,
        "DELIVERY SPEC:   1920 x 1080 (16:9)   |   30 FPS   |   H.264 yuv420p   |   AAC 48 kHz Stereo",
        fonts.mono_sm,
        AMBER,
        a_spec,
        anchor="mm",
    )

    return composite_rgba(frame, finish_ss_canvas(canvas))


def render_s06(t: float, plate: np.ndarray, fonts: FontSet) -> np.ndarray:
    """S06 (19.5-24.0s): Brand Close, Terminal Install Bar & CTA End Card."""
    p = norm_t(t, 19.5, 24.0)
    # Gentle push-in over first 2.5s, then calm rock-solid hold for comfortable reading
    zoom = 1.00 + 0.04 * ease_out_cubic(norm_t(t, 19.5, 22.0))
    frame = transform_plate(plate, scale=zoom, darken=0.76)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)

    fade_out = 1.0 - ease_in_out_cubic(norm_t(t, 23.45, 24.0))

    # Centered hero glass backdrop card for impeccable CTA contrast
    a_card = ease_out_cubic(norm_t(t, 19.32, 19.88)) * fade_out
    draw_glass_card(draw, (176, 200, 1744, 830), a_card, radius=28, fill_opacity=0.84, accent_top=AMBER)

    a_pill = ease_out_cubic(norm_t(t, 19.40, 19.95)) * fade_out
    # Center the eyebrow pill manually around x=960
    pill_txt = "OPEN AGENT SKILL · MIT LICENSE"
    bbox = draw.textbbox((0, 0), pill_txt, font=fonts.eyebrow)
    pill_w_1x = (bbox[2] - bbox[0]) // 2 + 36
    draw_pill(draw, 960 - pill_w_1x // 2, 248, pill_txt, fonts.eyebrow, a_pill, accent=TEAL)

    a_title = ease_out_cubic(norm_t(t, 19.82, 20.30)) * fade_out
    y_title = int(356 + 16 * (1.0 - ease_out_cubic(norm_t(t, 19.82, 20.30))))
    draw_text_2x(draw, 960, y_title, "Product Promo Video Studio", fonts.hero, WHITE, a_title, anchor="mm")

    a_tag = ease_out_cubic(norm_t(t, 20.00, 20.48)) * fade_out
    draw_text_2x(
        draw,
        960,
        438,
        "Structured creative direction for Google Antigravity.",
        fonts.subtitle,
        SLATE_LIGHT,
        a_tag,
        anchor="mm",
    )

    # Terminal install command bar
    a_cmd = ease_out_cubic(norm_t(t, 20.15, 20.65)) * fade_out
    y_cmd = int(516 + 14 * (1.0 - ease_out_cubic(norm_t(t, 20.15, 20.65))))
    draw.rounded_rectangle(
        (246 * 2, y_cmd * 2, 1674 * 2, (y_cmd + 96) * 2),
        radius=24,
        fill=rgba((10, 7, 5), 0.94 * a_cmd),
        outline=rgba(TEAL_BRIGHT, 0.72 * a_cmd),
        width=3,
    )
    cmd_text = "$ npx skills add RajsProjects/antigravity-skills --skill product-promo-video-studio -a antigravity -g"
    draw_text_2x(
        draw,
        960,
        y_cmd + 48,
        cmd_text,
        fonts.mono_md,
        TEAL_BRIGHT,
        a_cmd,
        anchor="mm",
    )

    # Repository link + CTA
    a_repo = ease_out_cubic(norm_t(t, 20.35, 20.85)) * fade_out
    draw_text_2x(
        draw,
        960,
        704,
        "github.com/RajsProjects/antigravity-skills",
        fonts.title_md,
        AMBER,
        a_repo,
        anchor="mm",
    )
    draw_text_2x(
        draw,
        960,
        766,
        "Invoke in chat with /product-promo-video-studio",
        fonts.card_body,
        SLATE_LIGHT,
        a_repo,
        anchor="mm",
    )

    # Honest pipeline disclosure in bottom safe area
    draw_text_2x(
        draw,
        960,
        938,
        "Produced with generated text-free keyframe plates, 2.5D motion compositing, and Python/FFmpeg post-production.",
        fonts.footer,
        SLATE_DIM,
        a_repo * 0.90,
        anchor="mm",
    )

    frame = composite_rgba(frame, finish_ss_canvas(canvas))
    if t > 23.45:
        frame = np.clip(frame.astype(np.float32) * fade_out, 0, 255).astype(np.uint8)
    return frame


def render_poster_thumbnail(plate: np.ndarray, fonts: FontSet, vignette: np.ndarray) -> np.ndarray:
    """Create a dedicated high-contrast 1920x1080 poster thumbnail for README/YouTube."""
    frame = transform_plate(plate, scale=1.04, shift_x=-10.0, darken=0.92)
    scrim = np.linspace(0.76, 0.0, WIDTH, dtype=np.float32)
    scrim = np.clip((scrim - 0.12) * 1.15, 0.0, 0.74)[None, :, None]
    frame = np.clip(frame.astype(np.float32) * (1.0 - scrim) + np.array(BG_DARK) * scrim, 0, 255).astype(np.uint8)

    canvas = new_ss_canvas()
    draw = ImageDraw.Draw(canvas)
    draw_pill(draw, 140, 224, "GOOGLE ANTIGRAVITY SKILL", fonts.eyebrow, 1.0, accent=TEAL)
    draw_text_2x(draw, 140, 310, "Product Promo", fonts.hero, WHITE, 1.0)
    draw_text_2x(draw, 140, 396, "Video Studio", fonts.hero_serif, AMBER, 1.0)
    draw.line([(140 * 2, 506 * 2), (560 * 2, 506 * 2)], fill=rgba(TEAL_BRIGHT, 0.95), width=6)
    draw_text_2x(
        draw,
        140,
        542,
        "Storyboards  •  Camera Language  •  Motion Graphics  •  QC",
        fonts.subtitle,
        SLATE_LIGHT,
        1.0,
    )
    draw_pill(draw, 140, 626, "/product-promo-video-studio", fonts.mono_md, 1.0, accent=AMBER, fill_opacity=0.16)
    draw_text_2x(draw, 140, 742, "github.com/RajsProjects/antigravity-skills", fonts.mono_sm, SLATE_MUTED, 0.95)

    out = composite_rgba(frame, finish_ss_canvas(canvas))
    return np.clip(out.astype(np.float32) * vignette, 0.0, 255.0).astype(np.uint8)


def render_frame(
    frame_idx: int,
    plates: dict[str, np.ndarray],
    fonts: FontSet,
    vignette: np.ndarray,
    xx: np.ndarray,
    yy: np.ndarray,
    grain_bank: list[np.ndarray],
) -> np.ndarray:
    """Render one composited 1920x1080 RGB frame with clean cross-dissolves."""
    t = frame_idx / FPS

    if t < 3.5:
        frame = render_s01(t, plates["S01"], fonts, xx, yy)
        if t >= 3.24:
            blend = ease_in_out_cubic(norm_t(t, 3.24, 3.50))
            nxt = render_s02(t, plates["S02"], fonts)
            frame = np.clip(frame * (1.0 - blend) + nxt * blend, 0, 255).astype(np.uint8)
    elif t < 7.5:
        frame = render_s02(t, plates["S02"], fonts)
        if t >= 7.24:
            blend = ease_in_out_cubic(norm_t(t, 7.24, 7.50))
            nxt = render_s03(t, plates["S03"], fonts)
            frame = np.clip(frame * (1.0 - blend) + nxt * blend, 0, 255).astype(np.uint8)
    elif t < 11.5:
        frame = render_s03(t, plates["S03"], fonts)
        if t >= 11.24:
            blend = ease_in_out_cubic(norm_t(t, 11.24, 11.50))
            nxt = render_s04(t, plates["S04"], fonts)
            frame = np.clip(frame * (1.0 - blend) + nxt * blend, 0, 255).astype(np.uint8)
    elif t < 16.0:
        frame = render_s04(t, plates["S04"], fonts)
        if t >= 15.74:
            blend = ease_in_out_cubic(norm_t(t, 15.74, 16.00))
            nxt = render_s05(t, plates["S05"], fonts)
            frame = np.clip(frame * (1.0 - blend) + nxt * blend, 0, 255).astype(np.uint8)
    elif t < 19.5:
        frame = render_s05(t, plates["S05"], fonts)
        if t >= 19.20:
            blend = ease_in_out_cubic(norm_t(t, 19.20, 19.50))
            nxt = render_s06(t, plates["S02"], fonts)
            frame = np.clip(frame * (1.0 - blend) + nxt * blend, 0, 255).astype(np.uint8)
    else:
        frame = render_s06(t, plates["S02"], fonts)

    # Apply cinema lens vignette & ultra-subtle anti-banding grain from precomputed bank
    out = frame.astype(np.float32) * vignette + grain_bank[frame_idx % len(grain_bank)]
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def main() -> int:
    start_ts = time.time()
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    if not AUDIO_WAV.is_file():
        print(f"ERROR: missing audio track at {AUDIO_WAV}", file=sys.stderr)
        return 1

    plates = {
        "S01": load_plate("plate_01_lens_hook.png"),
        "S02": load_plate("plate_02_studio_stage.png"),
        "S03": load_plate("plate_03_motion_rig.png"),
        "S04": load_plate("plate_04_compositing_layers.png"),
        "S05": load_plate("plate_05_qc_darkroom.png"),
    }
    fonts = FontSet(scale=2)
    vignette, xx, yy = build_vignette_mask()
    rng = np.random.default_rng(42)
    grain_bank = [rng.normal(0.0, 1.30, size=(HEIGHT, WIDTH, 1)).astype(np.float32) for _ in range(8)]

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(AUDIO_WAV),
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "16",
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-shortest",
        str(OUT_MP4),
    ]

    ffmpeg_log = RENDERS_DIR / "ffmpeg.log"
    with open(ffmpeg_log, "wb") as log_f:
        proc = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=log_f,
        )
        assert proc.stdin is not None

        try:
            for idx in range(TOTAL_FRAMES):
                rgb = render_frame(idx, plates, fonts, vignette, xx, yy, grain_bank)
                proc.stdin.write(rgb.tobytes())
                if (idx + 1) % 120 == 0:
                    print(
                        f"Rendered {idx + 1}/{TOTAL_FRAMES} frames ({time.time() - start_ts:.1f}s)",
                        flush=True,
                    )
        finally:
            proc.stdin.close()

        retcode = proc.wait()

    if retcode != 0:
        print(ffmpeg_log.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
        return retcode

    thumb_rgb = render_poster_thumbnail(plates["S01"], fonts, vignette)
    Image.fromarray(thumb_rgb).save(OUT_THUMB, "PNG")

    manifest = {
        "project": "product-promo-video-studio",
        "pipeline": "generated-text-free-keyframe-plates + brown-cream-black-grade + 2.5d-compositing + deterministic-post-production",
        "color_theme": "brown, cream (creme), and black",
        "image_generator": "Antigravity image-generator subagent (gemini-nano-banana-3)",
        "plates": sorted(str(p.relative_to(ROOT)) for p in PLATES_DIR.glob("*.png")),
        "audio": str(AUDIO_WAV.relative_to(ROOT)),
        "render": {
            "mp4": str(OUT_MP4.relative_to(ROOT)),
            "thumbnail": str(OUT_THUMB.relative_to(ROOT)),
            "width": WIDTH,
            "height": HEIGHT,
            "fps": FPS,
            "frames": TOTAL_FRAMES,
            "duration_seconds": DURATION,
            "video_codec": "libx264 (CRF 16, preset slow, yuv420p, High profile)",
            "audio_codec": "aac 192k 48kHz stereo",
            "render_seconds": round(time.time() - start_ts, 2),
        },
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Render complete in {time.time() - start_ts:.1f}s -> {OUT_MP4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
