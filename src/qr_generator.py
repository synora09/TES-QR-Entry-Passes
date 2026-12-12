"""QR code generation encoding only the participant's unique ticket ID."""

from pathlib import Path

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def generate_qr_code(
    ticket_id: str,
    output_dir: Path,
    box_size: int = 10,
    border: int = 2,
) -> Path:
    """
    Generate a crisp QR code PNG containing only the unique ticket_id string.

    Storing only the ticket ID keeps the QR code compact, easy to scan, and
    prevents exposing participant personal details directly in the QR payload.
    """
    cleaned_id = ticket_id.strip()
    if not cleaned_id:
        raise ValueError("Cannot generate QR code for an empty ticket ID.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(cleaned_id)
    qr.make(fit=True)

    qr_image = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF").convert("RGB")
    qr_path = output_dir / f"{cleaned_id}.png"
    qr_image.save(qr_path, format="PNG")
    return qr_path
