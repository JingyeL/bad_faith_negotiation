#!/usr/bin/env python3
"""
Generate a playing-card-style "BAD FAITH NEGOTIATION" concept card.

Usage:
    poetry run python card.py \
        --label_e "Interference stacking" \
        --label_cn "推理堆叠" \
        --label_class "Double Binds" \
        --output card_interference_stacking.png

Dependencies:
    pip install pillow
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import random
import re
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont, ImageFilter


WIDTH, HEIGHT = 1060, 1484
MARGIN = 48

RANKS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUITS = {
    "spade": "♠",
    "heart": "♥",
    "diamond": "♦",
    "club": "♣",
}
SUIT_NAMES = list(SUITS)
PALETTE = [
    "#103A8C",  # royal blue
    "#8E1B1B",  # deep red
    "#145A32",  # forest green
    "#7D3C0C",  # burnt brown
    "#1B4F72",  # dark teal-blue
    "#17202A",  # charcoal
]


def find_font(candidates: Iterable[str]) -> str:
    """Return the first existing font path."""
    for candidate in candidates:
        p = Path(candidate)
        if p.exists():
            return str(p)
    raise FileNotFoundError(
        "No suitable font found. Edit the font candidate lists near the top "
        "of the script to point to fonts installed on your computer."
    )


SERIF_FONT = find_font([
    "/System/Library/Fonts/Supplemental/Baskerville.ttc",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/System/Library/Fonts/Times.ttc",
])

SERIF_BOLD_FONT = find_font([
    "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Supplemental/Baskerville.ttc",
])

SERIF_ITALIC_FONT = find_font([
    "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
    "/System/Library/Fonts/Supplemental/Baskerville.ttc",
])

CJK_FONT = find_font([
    "/System/Library/Fonts/Supplemental/Songti.ttc"
])

SUIT_FONT = find_font([
    "/System/Library/Fonts/Apple Symbols.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode MS.ttf",
    "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
])


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_centered(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    fnt: ImageFont.ImageFont,
    fill: str,
    anchor: str = "mm",
) -> None:
    draw.text(xy, text, font=fnt, fill=fill, anchor=anchor)


def fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: str,
    max_width: int,
    max_size: int,
    min_size: int = 24,
) -> ImageFont.FreeTypeFont:
    size = max_size
    while size >= min_size:
        fnt = font(font_path, size)
        w, _ = text_size(draw, text, fnt)
        if w <= max_width:
            return fnt
        size -= 2
    return font(font_path, min_size)


def wrap_title(
    draw: ImageDraw.ImageDraw,
    title: str,
    font_path: str,
    max_width: int,
    max_size: int = 160,
) -> tuple[list[str], ImageFont.FreeTypeFont]:
    words = title.split()
    if len(words) == 1:
        fnt = fit_font(draw, title, font_path, max_width, max_size)
        return [title], fnt

    # Prefer balanced two-line title.
    best = None
    for split in range(1, len(words)):
        lines = [" ".join(words[:split]), " ".join(words[split:])]
        fnt = fit_font(draw, max(lines, key=len), font_path, max_width, max_size)
        widths = [text_size(draw, line, fnt)[0] for line in lines]
        score = max(widths) + abs(widths[0] - widths[1]) * 0.35
        if best is None or score < best[0]:
            best = (score, lines, fnt)

    assert best is not None
    return best[1], best[2]


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: str,
    max_width: int,
    max_size: int,
    min_size: int = 20,
    max_lines: int = 12,
) -> tuple[list[str], ImageFont.FreeTypeFont]:
    text = text.strip()
    if not text:
        return [""], font(font_path, min_size)

    if " " not in text:
        return wrap_text_cjk(draw, text, font_path, max_width, max_size, min_size, max_lines)

    words = text.split()

    for size in range(max_size, min_size - 1, -2):
        fnt = font(font_path, size)
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if text_size(draw, candidate, fnt)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        if len(lines) <= max_lines:
            return lines, fnt

    fnt = font(font_path, min_size)
    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if text_size(draw, candidate, fnt)[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines[:max_lines], fnt


def wrap_text_cjk(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: str,
    max_width: int,
    max_size: int,
    min_size: int = 20,
    max_lines: int = 12,
) -> tuple[list[str], ImageFont.FreeTypeFont]:
    for size in range(max_size, min_size - 1, -2):
        fnt = font(font_path, size)
        lines: list[str] = []
        current = ""
        for char in text:
            candidate = f"{current}{char}"
            if not current or text_size(draw, candidate, fnt)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = char
        if current:
            lines.append(current)
        if len(lines) <= max_lines:
            return lines, fnt

    fnt = font(font_path, min_size)
    lines = []
    current = ""
    for char in text:
        candidate = f"{current}{char}"
        if not current or text_size(draw, candidate, fnt)[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines[:max_lines], fnt


def draw_flourish(draw: ImageDraw.ImageDraw, y: int, color: str, width: int = 560) -> None:
    cx = WIDTH // 2
    left = cx - width // 2
    right = cx + width // 2
    draw.line((left, y, cx - 42, y), fill=color, width=2)
    draw.line((cx + 42, y, right, y), fill=color, width=2)
    for x in (left, right):
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=color)
    # Simple symmetric centre ornament.
    draw.arc((cx - 30, y - 28, cx, y + 28), 270, 90, fill=color, width=3)
    draw.arc((cx, y - 28, cx + 30, y + 28), 90, 270, fill=color, width=3)
    draw.line((cx, y - 30, cx, y + 30), fill=color, width=3)
    draw.polygon([(cx, y - 36), (cx - 8, y - 20), (cx + 8, y - 20)], fill=color)
    draw.polygon([(cx, y + 36), (cx - 8, y + 20), (cx + 8, y + 20)], fill=color)


def draw_corner_ornament(draw: ImageDraw.ImageDraw, x: int, y: int, sx: int, sy: int, color: str) -> None:
    # Small repeatable flourish made only from vector primitives.
    pts = [
        (x, y),
        (x + sx * 28, y),
        (x + sx * 44, y + sy * 16),
        (x + sx * 44, y + sy * 38),
    ]
    draw.line(pts, fill=color, width=3, joint="curve")
    draw.arc(
        (
            min(x + sx * 18, x + sx * 60),
            min(y + sy * 10, y + sy * 54),
            max(x + sx * 18, x + sx * 60),
            max(y + sy * 10, y + sy * 54),
        ),
        0 if sx * sy > 0 else 180,
        180 if sx * sy > 0 else 360,
        fill=color,
        width=2,
    )
    draw.ellipse((x + sx * 24 - 3, y + sy * 4 - 3, x + sx * 24 + 3, y + sy * 4 + 3), fill=color)


def draw_card_corner(
    img: Image.Image,
    rank: str,
    suit_symbol: str,
    color: str,
    top_left: bool,
) -> None:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    rank_font = font(SERIF_FONT, 92 if rank != "10" else 74)
    suit_font = font(SUIT_FONT, 68)

    if top_left:
        x, y = 92, 68
        d.text((x, y), rank, font=rank_font, fill=color, anchor="ma")
        d.text((x, y + 94), suit_symbol, font=suit_font, fill=color, anchor="ma")
    else:
        # Draw upright on an overlay, rotate 180 degrees, then composite.
        temp = Image.new("RGBA", (180, 220), (0, 0, 0, 0))
        td = ImageDraw.Draw(temp)
        td.text((90, 15), rank, font=rank_font, fill=color, anchor="ma")
        td.text((90, 112), suit_symbol, font=suit_font, fill=color, anchor="ma")
        temp = temp.rotate(180, expand=False)
        overlay.alpha_composite(temp, (WIDTH - 180, HEIGHT - 220))

    img.alpha_composite(overlay)


def add_paper_texture(img: Image.Image, seed: int) -> None:
    rng = random.Random(seed)
    texture = Image.new("RGBA", img.size, (0, 0, 0, 0))
    px = texture.load()
    for _ in range(18000):
        x = rng.randrange(WIDTH)
        y = rng.randrange(HEIGHT)
        alpha = rng.randrange(2, 12)
        shade = rng.choice([(120, 100, 70, alpha), (255, 255, 255, alpha)])
        px[x, y] = shade
    texture = texture.filter(ImageFilter.GaussianBlur(0.35))
    img.alpha_composite(texture)


def generate_card(
    label_e: str,
    label_cn: str,
    label_class: str,
    output: str,
    rank: str | None = None,
    suit: str | None = None,
    color: str | None = None,
    seed: int | None = None,
) -> None:
    rng = random.Random(seed)
    label_e = title_case_words(label_e.strip())
    label_class = title_case_words(label_class.strip())

    rank = rank or rng.choice(RANKS)
    suit = suit or rng.choice(list(SUITS))
    suit_symbol = SUITS[suit]
    color = color or rng.choice(PALETTE)

    img = Image.new("RGBA", (WIDTH, HEIGHT), "#F8F4E8")
    draw = ImageDraw.Draw(img)

    # Soft card shadow.
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((20, 20, WIDTH - 10, HEIGHT - 10), radius=48, fill=(0, 0, 0, 35))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    base = Image.new("RGBA", img.size, "#EEEAE0")
    base.alpha_composite(shadow)
    base.alpha_composite(img)
    img = base
    draw = ImageDraw.Draw(img)

    # Card face and borders.
    draw.rounded_rectangle((28, 18, WIDTH - 28, HEIGHT - 28), radius=42, fill="#FBF8EE")
    draw.rounded_rectangle((45, 40, WIDTH - 45, HEIGHT - 45), radius=34, outline=color, width=4)
    draw.rounded_rectangle((58, 54, WIDTH - 58, HEIGHT - 58), radius=28, outline=color, width=2)
    draw.rectangle((72, 70, WIDTH - 72, HEIGHT - 72), outline=color, width=2)

    # Corner ornaments.
    draw_corner_ornament(draw, 88, 76, 1, 1, color)
    draw_corner_ornament(draw, WIDTH - 88, 76, -1, 1, color)
    draw_corner_ornament(draw, 88, HEIGHT - 76, 1, -1, color)
    draw_corner_ornament(draw, WIDTH - 88, HEIGHT - 76, -1, -1, color)

    draw_card_corner(img, rank, suit_symbol, color, top_left=True)
    draw_card_corner(img, rank, suit_symbol, color, top_left=False)
    draw = ImageDraw.Draw(img)

    # Header.
    header_font = font(SERIF_BOLD_FONT, 34)
    draw_centered(draw, (WIDTH // 2, 252), "BAD FAITH NEGOTIATION", header_font, color)
    draw.line((230, 252, 300, 252), fill=color, width=2)
    draw.line((760, 252, 830, 252), fill=color, width=2)
    draw_flourish(draw, 335, color, width=580)

    # Main English title.
    lines, title_font = wrap_title(draw, label_e, SERIF_FONT, 850, 170)
    if len(lines) == 1:
        draw_centered(draw, (WIDTH // 2, 555), lines[0], title_font, color)
        title_bottom = 650
    else:
        line_h = int(title_font.size * 1.02)
        y0 = 490
        for i, line in enumerate(lines):
            draw_centered(draw, (WIDTH // 2, y0 + i * line_h), line, title_font, color)
        title_bottom = y0 + len(lines) * line_h + 10

    draw_flourish(draw, title_bottom + 40, color, width=580)

    # Chinese title.
    label_cn_font = fit_font(draw, label_cn, CJK_FONT, 760, 138, 52)
    draw_centered(draw, (WIDTH // 2, title_bottom + 165), label_cn, label_cn_font, color)

    # Class name.
    if label_class:
        class_font = fit_font(draw, f"c: {label_class}", SERIF_ITALIC_FONT, 650, 58, 28)
        draw_centered(draw, (WIDTH // 2, title_bottom + 285), f"c: {label_class}", class_font, color)

    # Centre suit medallion.
    med_y = title_bottom + 405
    draw.line((275, med_y, 425, med_y), fill=color, width=2)
    draw.line((635, med_y, 785, med_y), fill=color, width=2)
    draw.ellipse((470, med_y - 58, 590, med_y + 58), outline=color, width=3)
    med_font = font(SUIT_FONT, 74)
    draw_centered(draw, (WIDTH // 2, med_y + 2), suit_symbol, med_font, color)

    # Brand plaque.
    plaque = (290, HEIGHT - 175, 770, HEIGHT - 90)
    draw.rounded_rectangle(plaque, radius=16, outline=color, width=3)
    draw.rounded_rectangle((plaque[0] + 8, plaque[1] + 8, plaque[2] - 8, plaque[3] - 8),
                           radius=12, outline=color, width=1)
    brand = "(c)老L是个麦肯锡@xhs"
    brand_font = fit_font(draw, brand, CJK_FONT, 430, 34, 22)
    draw_centered(draw, (WIDTH // 2, HEIGHT - 133), brand, brand_font, color)

    add_paper_texture(img, seed if seed is not None else rng.randrange(10_000_000))

    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=95)
    print(f"Saved: {out.resolve()}")
    print(f"Card: {rank}{suit_symbol}  Colour: {color}")


def generate_card_back(
    label_e: str,
    label_cn: str,
    label_class: str,
    label_class_cn: str,
    explanation_en: str,
    explanation_cn: str,
    output: str,
    rank: str,
    suit: str,
    color: str,
    seed: int | None = None,
) -> None:
    rng = random.Random(seed)
    label_e = title_case_words(label_e.strip())
    label_class = title_case_words(label_class.strip())
    label_class_cn = label_class_cn.strip()
    suit_symbol = SUITS[suit]

    img = Image.new("RGBA", (WIDTH, HEIGHT), "#F8F4E8")
    draw = ImageDraw.Draw(img)

    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((20, 20, WIDTH - 10, HEIGHT - 10), radius=48, fill=(0, 0, 0, 35))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    base = Image.new("RGBA", img.size, "#EEEAE0")
    base.alpha_composite(shadow)
    base.alpha_composite(img)
    img = base
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((28, 18, WIDTH - 28, HEIGHT - 28), radius=42, fill="#FBF8EE")
    draw.rounded_rectangle((45, 40, WIDTH - 45, HEIGHT - 45), radius=34, outline=color, width=4)
    draw.rounded_rectangle((58, 54, WIDTH - 58, HEIGHT - 58), radius=28, outline=color, width=2)
    draw.rectangle((72, 70, WIDTH - 72, HEIGHT - 72), outline=color, width=2)

    draw_corner_ornament(draw, 88, 76, 1, 1, color)
    draw_corner_ornament(draw, WIDTH - 88, 76, -1, 1, color)
    draw_corner_ornament(draw, 88, HEIGHT - 76, 1, -1, color)
    draw_corner_ornament(draw, WIDTH - 88, HEIGHT - 76, -1, -1, color)

    draw_card_corner(img, rank, suit_symbol, color, top_left=True)
    draw_card_corner(img, rank, suit_symbol, color, top_left=False)
    draw = ImageDraw.Draw(img)

    header_font = font(SERIF_BOLD_FONT, 34)
    draw_centered(draw, (WIDTH // 2, 230), "BAD FAITH NEGOTIATION", header_font, color)
    draw.line((230, 230, 300, 230), fill=color, width=2)
    draw.line((760, 230, 830, 230), fill=color, width=2)
    draw_flourish(draw, 310, color, width=580)

    title_font = fit_font(draw, label_e, SERIF_FONT, 820, 88, 34)
    draw_centered(draw, (WIDTH // 2, 395), label_e, title_font, color)

    subtitle_y = 470
    if label_class:
        class_font = fit_font(draw, f"c: {label_class}", SERIF_ITALIC_FONT, 680, 48, 24)
        draw_centered(draw, (WIDTH // 2, subtitle_y), f"c: {label_class}", class_font, color)
        subtitle_y += 44
        if label_class_cn:
            class_cn_font = fit_font(draw, label_class_cn, CJK_FONT, 680, 42, 22)
            draw_centered(draw, (WIDTH // 2, subtitle_y), label_class_cn, class_cn_font, color)
            subtitle_y += 44

    draw_flourish(draw, subtitle_y + 25, color, width=580)

    body_top = subtitle_y + 85
    body_bottom = HEIGHT - 240
    body_width = 760

    en_lines, en_font = wrap_text(draw, explanation_en.strip(), SERIF_FONT, body_width, 42, 22, max_lines=9)
    cn_lines, cn_font = wrap_text(draw, explanation_cn.strip(), CJK_FONT, body_width, 40, 22, max_lines=7)
    en_line_h = int(en_font.size * 1.28)
    cn_line_h = int(cn_font.size * 1.35)
    total_height = len(en_lines) * en_line_h + 36 + len(cn_lines) * cn_line_h
    y = body_top + max(0, (body_bottom - body_top - total_height) // 2)

    for line in en_lines:
        draw_centered(draw, (WIDTH // 2, y), line, en_font, color)
        y += en_line_h

    y += 36
    for line in cn_lines:
        draw_centered(draw, (WIDTH // 2, y), line, cn_font, color)
        y += cn_line_h

    med_y = HEIGHT - 230
    draw.line((275, med_y, 425, med_y), fill=color, width=2)
    draw.line((635, med_y, 785, med_y), fill=color, width=2)
    draw.ellipse((470, med_y - 58, 590, med_y + 58), outline=color, width=3)
    med_font = font(SUIT_FONT, 74)
    draw_centered(draw, (WIDTH // 2, med_y + 2), suit_symbol, med_font, color)

    plaque = (290, HEIGHT - 175, 770, HEIGHT - 90)
    draw.rounded_rectangle(plaque, radius=16, outline=color, width=3)
    draw.rounded_rectangle((plaque[0] + 8, plaque[1] + 8, plaque[2] - 8, plaque[3] - 8),
                           radius=12, outline=color, width=1)
    brand = "(c)老L是个麦肯锡@xhs"
    brand_font = fit_font(draw, brand, CJK_FONT, 430, 34, 22)
    draw_centered(draw, (WIDTH // 2, HEIGHT - 133), brand, brand_font, color)

    add_paper_texture(img, seed if seed is not None else rng.randrange(10_000_000))

    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=95)
    print(f"Saved: {out.resolve()}")
    print(f"Card Back: {rank}{suit_symbol}  Colour: {color}")


def stable_index(key: str, size: int) -> int:
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % size


def stable_rank(label_e: str, label_cn: str, label_class: str) -> str:
    key = f"{label_class}\n{label_e}\n{label_cn}"
    return RANKS[stable_index(key, len(RANKS))]


def style_for_class(label_class: str, fallback_key: str = "") -> tuple[str, str]:
    style_key = label_class or fallback_key or "default"
    suit = SUIT_NAMES[stable_index(f"{style_key}:suit", len(SUIT_NAMES))]
    color = PALETTE[stable_index(f"{style_key}:color", len(PALETTE))]
    return suit, color


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "card"


def title_case_words(value: str) -> str:
    return " ".join(word[:1].upper() + word[1:].lower() for word in value.split())


def load_rows(csv_path: str) -> list[dict[str, str]]:
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required_fields = ["label English", "label Chinese", "class"]
        missing = [field for field in required_fields if field not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"Missing required CSV columns: {', '.join(missing)}")
        return list(reader)


def generate_deck(csv_path: str, output_dir: str, seed: int | None = None) -> None:
    rows = load_rows(csv_path)
    output_root = Path(output_dir)

    for index, row in enumerate(rows, start=1):
        label_e = title_case_words((row.get("label English") or "").strip())
        label_cn = (row.get("label Chinese") or "").strip()
        label_class = title_case_words((row.get("class") or "").strip())
        label_class_cn = (row.get("class Chinese") or "").strip()

        if not (label_e and label_cn):
            print(f"Skipping row {index}: missing label English or label Chinese")
            continue

        suit, color = style_for_class(label_class, fallback_key=label_e)
        rank = stable_rank(label_e, label_cn, label_class)
        stem = f"{index:02d}_{slugify(label_class)}_{slugify(label_e)}"
        output = output_root / f"{stem}.png"
        back_output = output_root / f"{stem}_back.png"
        explanation_en = (row.get("Explanation English") or "").strip()
        explanation_cn = (row.get("Explanation Chinese") or "").strip()

        generate_card(
            label_e=label_e,
            label_cn=label_cn,
            label_class=label_class,
            output=str(output),
            rank=rank,
            suit=suit,
            color=color,
            seed=None if seed is None else seed + index,
        )
        generate_card_back(
            label_e=label_e,
            label_cn=label_cn,
            label_class=label_class,
            label_class_cn=label_class_cn,
            explanation_en=explanation_en,
            explanation_cn=explanation_cn,
            output=str(back_output),
            rank=rank,
            suit=suit,
            color=color,
            seed=None if seed is None else seed + 10_000 + index,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a bad-faith-negotiation playing card.")
    parser.add_argument("--csv", default="bad_faith_negotiation_labels.csv",
                        help="CSV source for deck generation")
    parser.add_argument("--output-dir", default="generated_cards", help="Output directory for deck generation")
    parser.add_argument("--label_e", default=None, help='Main English term, e.g. "Interference stacking"')
    parser.add_argument("--label_cn", default=None, help='Chinese translation, e.g. "推理堆叠"')
    parser.add_argument("--label_class", default="", help='Class label, e.g. "Double Binds"')
    parser.add_argument("--label_class_cn", default="", help='Chinese class label, e.g. "双重束缚"')
    parser.add_argument("--explanation_en", default="", help="Back-side English explanation")
    parser.add_argument("--explanation_cn", default="", help="Back-side Chinese explanation")
    parser.add_argument("--output", default="bad_faith_card.png", help="Output PNG path for single-card mode")
    parser.add_argument("--seed", type=int, default=None, help="Optional reproducible random seed")
    parser.add_argument("--rank", choices=RANKS, default=None, help="Optional fixed rank")
    parser.add_argument("--suit", choices=list(SUITS), default=None, help="Optional fixed suit")
    parser.add_argument("--color", default=None, help='Optional fixed colour, e.g. "#103A8C"')
    parser.add_argument("--single-card", action="store_true",
                        help="Generate one card from --label_e/--label_cn/--label_class instead of the CSV deck")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.single_card:
        missing = [
            name for name, value in (
                ("--label_e", args.label_e),
                ("--label_cn", args.label_cn),
            ) if not value
        ]
        if missing:
            raise SystemExit(f"Single-card mode requires: {', '.join(missing)}")

        generate_card(
            label_e=args.label_e,
            label_cn=args.label_cn,
            label_class=args.label_class,
            output=args.output,
            rank=args.rank or stable_rank(args.label_e, args.label_cn, args.label_class),
            suit=args.suit or style_for_class(args.label_class, fallback_key=args.label_e)[0],
            color=args.color or style_for_class(args.label_class, fallback_key=args.label_e)[1],
            seed=args.seed,
        )
        back_output = str(Path(args.output).with_name(f"{Path(args.output).stem}_back{Path(args.output).suffix or '.png'}"))
        generate_card_back(
            label_e=args.label_e,
            label_cn=args.label_cn,
            label_class=args.label_class,
            label_class_cn=args.label_class_cn,
            explanation_en=args.explanation_en,
            explanation_cn=args.explanation_cn,
            output=back_output,
            rank=args.rank or stable_rank(args.label_e, args.label_cn, args.label_class),
            suit=args.suit or style_for_class(args.label_class, fallback_key=args.label_e)[0],
            color=args.color or style_for_class(args.label_class, fallback_key=args.label_e)[1],
            seed=None if args.seed is None else args.seed + 10_000,
        )
    else:
        generate_deck(csv_path=args.csv, output_dir=args.output_dir, seed=args.seed)
