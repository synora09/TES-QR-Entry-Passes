"""Pillow-based modern entry pass renderer for TES events."""

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.config import (
    EVENT_DATE,
    EVENT_NAME,
    EVENT_TAGLINE,
    EVENT_TIME,
    EVENT_VENUE,
    SESSION_YEAR,
    SOCIETY_FULL_NAME,
    SOCIETY_NAME,
)
from src.data_processor import Participant

# Pass dimensions and layout constants (vertical badge: 900 x 1320 px)
PASS_WIDTH = 900
PASS_HEIGHT = 1320
CARD_MARGIN_X = 64

# Restrained, modern color palette
COLOR_BG = "#FFFFFF"
COLOR_NAVY = "#0F172A"
COLOR_TEAL = "#0D9488"
COLOR_TEAL_LIGHT = "#5EEAD4"
COLOR_SURFACE = "#F8FAFC"
COLOR_PILL_BG = "#F1F5F9"
COLOR_BORDER = "#CBD5E1"
COLOR_DIVIDER = "#E2E8F0"
COLOR_TEXT_PRIMARY = "#0F172A"
COLOR_TEXT_SECONDARY = "#475569"
COLOR_TEXT_MUTED = "#64748B"

# Candidate system font paths across Windows, Linux, and macOS
SANS_REGULAR_CANDIDATES = [
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
SANS_BOLD_CANDIDATES = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/calibrib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
SANS_SEMIBOLD_CANDIDATES = [
    "C:/Windows/Fonts/seguisb.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
MONO_BOLD_CANDIDATES = [
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
]


def _load_font(
    candidates: list[str], size: int
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load the first available TrueType font at the requested size."""
    for font_path in candidates:
        if Path(font_path).exists():
            try:
                return ImageFont.truetype(font_path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _text_size(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> tuple[int, int]:
    """Measure rendered width and height of text using its bounding box."""
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left, bottom - top


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Wrap words cleanly so each line fits within max_width."""
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current_line = words[0]

    for word in words[1:]:
        candidate = f"{current_line} {word}"
        width, _ = _text_size(draw, candidate, font)
        if width <= max_width:
            current_line = candidate
        else:
            lines.append(current_line)
            current_line = word

    lines.append(current_line)
    return lines


def _fit_participant_name(
    draw: ImageDraw.ImageDraw,
    name: str,
    max_width: int,
) -> tuple[list[str], ImageFont.FreeTypeFont | ImageFont.ImageFont]:
    """
    Choose an appropriate font size (and wrapping if needed) so even long
    participant names stay centered, readable, and inside card boundaries.
    """
    # Try single-line fit first from 52 pt down to 32 pt
    for size in range(52, 31, -2):
        font = _load_font(SANS_BOLD_CANDIDATES, size)
        width, _ = _text_size(draw, name, font)
        if width <= max_width:
            return [name], font

    # Fall back to two-line word wrapping for unusually long names
    for size in range(38, 23, -2):
        font = _load_font(SANS_BOLD_CANDIDATES, size)
        lines = _wrap_text(draw, name, font, max_width)
        if len(lines) <= 2 and all(
            _text_size(draw, line, font)[0] <= max_width for line in lines
        ):
            return lines, font

    # Final fallback: shrink font until wrapped lines fit
    font = _load_font(SANS_BOLD_CANDIDATES, 22)
    return _wrap_text(draw, name, font, max_width), font


def sanitize_filename(name: str) -> str:
    """Convert a participant name into a clean, filesystem-safe suffix."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", name.strip()).strip("_")
    return cleaned[:40] or "participant"


def design_entry_pass(
    participant: Participant,
    ticket_id: str,
    qr_image_path: Path,
    output_dir: Path,
) -> Path:
    """
    Render a clean, consistent PNG entry pass for a single participant.

    Returns the Path to the saved PNG file.
    """
    qr_image_path = Path(qr_image_path)
    if not qr_image_path.exists():
        raise FileNotFoundError(f"QR image not found: {qr_image_path}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    card = Image.new("RGB", (PASS_WIDTH, PASS_HEIGHT), COLOR_BG)
    draw = ImageDraw.Draw(card)

    # Outer subtle frame
    draw.rectangle(
        [(0, 0), (PASS_WIDTH - 1, PASS_HEIGHT - 1)],
        outline=COLOR_BORDER,
        width=2,
    )

    # ------------------------------------------------------------------
    # 1. Header Band: Text-based TES branding & Fictional Event Title
    # ------------------------------------------------------------------
    header_height = 248
    draw.rectangle([(0, 0), (PASS_WIDTH, header_height)], fill=COLOR_NAVY)
    draw.rectangle(
        [(0, header_height), (PASS_WIDTH, header_height + 6)],
        fill=COLOR_TEAL,
    )

    # Text-based TES identity badge (top-left)
    font_brand_badge = _load_font(SANS_BOLD_CANDIDATES, 22)
    font_society = _load_font(SANS_REGULAR_CANDIDATES, 18)
    font_pass_tag = _load_font(SANS_SEMIBOLD_CANDIDATES, 16)

    badge_x, badge_y = CARD_MARGIN_X, 36
    badge_w, badge_h = 68, 36
    draw.rounded_rectangle(
        [(badge_x, badge_y), (badge_x + badge_w, badge_y + badge_h)],
        radius=6,
        fill=COLOR_TEAL,
    )
    draw.text(
        (badge_x + badge_w / 2, badge_y + badge_h / 2),
        SOCIETY_NAME,
        font=font_brand_badge,
        fill="#FFFFFF",
        anchor="mm",
    )

    draw.text(
        (badge_x + badge_w + 14, badge_y + badge_h / 2),
        SOCIETY_FULL_NAME.upper(),
        font=font_society,
        fill="#CBD5E1",
        anchor="lm",
    )

    # Top-right "ENTRY PASS" pill
    tag_text = "ENTRY PASS"
    tag_tw, _ = _text_size(draw, tag_text, font_pass_tag)
    tag_pad_x = 18
    tag_w = tag_tw + tag_pad_x * 2
    tag_x = PASS_WIDTH - CARD_MARGIN_X - tag_w
    draw.rounded_rectangle(
        [(tag_x, badge_y + 2), (tag_x + tag_w, badge_y + 34)],
        radius=16,
        outline=COLOR_TEAL_LIGHT,
        width=2,
    )
    draw.text(
        (tag_x + tag_w / 2, badge_y + 18),
        tag_text,
        font=font_pass_tag,
        fill=COLOR_TEAL_LIGHT,
        anchor="mm",
    )

    # Event Title & Tagline
    font_event = _load_font(SANS_BOLD_CANDIDATES, 48)
    font_tagline = _load_font(SANS_REGULAR_CANDIDATES, 22)
    draw.text((CARD_MARGIN_X, 108), EVENT_NAME, font=font_event, fill="#FFFFFF")
    draw.text(
        (CARD_MARGIN_X, 174),
        EVENT_TAGLINE,
        font=font_tagline,
        fill=COLOR_TEAL_LIGHT,
    )

    # ------------------------------------------------------------------
    # 2. Participant Identity Section (Centered)
    # ------------------------------------------------------------------
    font_label = _load_font(SANS_SEMIBOLD_CANDIDATES, 17)
    label_text = "PARTICIPANT"
    lw, _ = _text_size(draw, label_text, font_label)
    draw.text(
        ((PASS_WIDTH - lw) / 2, 304),
        label_text,
        font=font_label,
        fill=COLOR_TEXT_MUTED,
    )

    max_name_width = PASS_WIDTH - (CARD_MARGIN_X * 2)
    name_lines, name_font = _fit_participant_name(
        draw, participant.name, max_name_width
    )

    name_block_top = 342
    line_gap = 10
    current_y = name_block_top
    for line in name_lines:
        line_w, line_h = _text_size(draw, line, name_font)
        draw.text(
            ((PASS_WIDTH - line_w) / 2, current_y),
            line,
            font=name_font,
            fill=COLOR_TEXT_PRIMARY,
        )
        current_y += line_h + line_gap

    # Academic Year & Branch Pill (placed consistently below name block)
    pill_y = max(current_y + 18, 434)
    academic_info = f"{participant.year}  |  {participant.branch}"
    font_pill = _load_font(SANS_SEMIBOLD_CANDIDATES, 22)
    pill_tw, pill_th = _text_size(draw, academic_info, font_pill)
    pill_w = pill_tw + 52
    pill_h = 46
    pill_x = (PASS_WIDTH - pill_w) / 2
    draw.rounded_rectangle(
        [(pill_x, pill_y), (pill_x + pill_w, pill_y + pill_h)],
        radius=23,
        fill=COLOR_PILL_BG,
        outline=COLOR_BORDER,
        width=1,
    )
    draw.text(
        (pill_x + pill_w / 2, pill_y + pill_h / 2),
        academic_info,
        font=font_pill,
        fill=COLOR_TEXT_PRIMARY,
        anchor="mm",
    )

    # ------------------------------------------------------------------
    # 3. Event Details Grid
    # ------------------------------------------------------------------
    box_top = 530
    box_bottom = 698
    draw.rounded_rectangle(
        [(CARD_MARGIN_X, box_top), (PASS_WIDTH - CARD_MARGIN_X, box_bottom)],
        radius=14,
        fill=COLOR_SURFACE,
        outline=COLOR_DIVIDER,
        width=2,
    )

    # Vertical center separator inside event box
    mid_x = PASS_WIDTH // 2
    draw.line(
        [(mid_x, box_top + 24), (mid_x, box_bottom - 24)],
        fill=COLOR_DIVIDER,
        width=2,
    )

    font_meta_label = _load_font(SANS_SEMIBOLD_CANDIDATES, 15)
    font_meta_value = _load_font(SANS_BOLD_CANDIDATES, 21)
    font_meta_sub = _load_font(SANS_REGULAR_CANDIDATES, 18)

    left_col_x = CARD_MARGIN_X + 32
    right_col_x = mid_x + 32

    draw.text(
        (left_col_x, box_top + 26),
        "DATE & SCHEDULE",
        font=font_meta_label,
        fill=COLOR_TEAL,
    )
    draw.text(
        (left_col_x, box_top + 56),
        EVENT_DATE,
        font=font_meta_value,
        fill=COLOR_TEXT_PRIMARY,
    )
    draw.text(
        (left_col_x, box_top + 92),
        EVENT_TIME,
        font=font_meta_sub,
        fill=COLOR_TEXT_SECONDARY,
    )

    draw.text(
        (right_col_x, box_top + 26),
        "VENUE & ACADEMIC SESSION",
        font=font_meta_label,
        fill=COLOR_TEAL,
    )
    draw.text(
        (right_col_x, box_top + 56),
        EVENT_VENUE,
        font=font_meta_value,
        fill=COLOR_TEXT_PRIMARY,
    )
    draw.text(
        (right_col_x, box_top + 92),
        f"Academic Year {SESSION_YEAR}",
        font=font_meta_sub,
        fill=COLOR_TEXT_SECONDARY,
    )

    # ------------------------------------------------------------------
    # 4. Perforated Ticket Divider
    # ------------------------------------------------------------------
    divider_y = 752
    dash_x = CARD_MARGIN_X
    while dash_x < PASS_WIDTH - CARD_MARGIN_X:
        dash_end = min(dash_x + 12, PASS_WIDTH - CARD_MARGIN_X)
        draw.line(
            [(dash_x, divider_y), (dash_end, divider_y)],
            fill=COLOR_BORDER,
            width=2,
        )
        dash_x += 22

    # ------------------------------------------------------------------
    # 5. QR Code & Ticket ID Verification Block
    # ------------------------------------------------------------------
    qr_box_size = 330
    qr_frame_size = 366
    qr_frame_x = (PASS_WIDTH - qr_frame_size) // 2
    qr_frame_y = 796

    draw.rounded_rectangle(
        [
            (qr_frame_x, qr_frame_y),
            (qr_frame_x + qr_frame_size, qr_frame_y + qr_frame_size),
        ],
        radius=16,
        fill="#FFFFFF",
        outline=COLOR_BORDER,
        width=2,
    )

    with Image.open(qr_image_path) as qr_img:
        # NEAREST keeps QR module edges sharp instead of blurring them
        resized_qr = qr_img.resize(
            (qr_box_size, qr_box_size), Image.Resampling.NEAREST
        )
        qr_paste_x = qr_frame_x + (qr_frame_size - qr_box_size) // 2
        qr_paste_y = qr_frame_y + (qr_frame_size - qr_box_size) // 2
        card.paste(resized_qr, (qr_paste_x, qr_paste_y))

    # Ticket ID caption
    id_label = "UNIQUE TICKET ID"
    id_label_w, _ = _text_size(draw, id_label, font_meta_label)
    draw.text(
        ((PASS_WIDTH - id_label_w) / 2, 1188),
        id_label,
        font=font_meta_label,
        fill=COLOR_TEXT_MUTED,
    )

    font_ticket_id = _load_font(MONO_BOLD_CANDIDATES, 30)
    tid_w, _ = _text_size(draw, ticket_id, font_ticket_id)
    draw.text(
        ((PASS_WIDTH - tid_w) / 2, 1214),
        ticket_id,
        font=font_ticket_id,
        fill=COLOR_TEXT_PRIMARY,
    )

    footer_note = "Present this QR pass at the TES check-in desk for verification."
    font_footer = _load_font(SANS_REGULAR_CANDIDATES, 16)
    fw, _ = _text_size(draw, footer_note, font_footer)
    draw.text(
        ((PASS_WIDTH - fw) / 2, 1268),
        footer_note,
        font=font_footer,
        fill=COLOR_TEXT_MUTED,
    )

    safe_name = sanitize_filename(participant.name)
    pass_path = output_dir / f"{ticket_id}_{safe_name}.png"
    card.save(pass_path, format="PNG")
    return pass_path
