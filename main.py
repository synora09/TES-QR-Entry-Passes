"""Main entry point for generating TES QR entry passes and ticket registry."""

import json
from datetime import datetime, timezone
from pathlib import Path

from src.config import (
    DATA_FILE,
    EVENT_NAME,
    PASS_OUTPUT_DIR,
    QR_OUTPUT_DIR,
    REGISTRY_FILE,
    SESSION_YEAR,
)
from src.data_processor import load_participants
from src.pass_designer import design_entry_pass
from src.qr_generator import generate_qr_code
from src.ticket_generator import assign_ticket_ids


def _clear_png_files(directory: Path) -> None:
    """Create directory if needed and remove stale PNG files from prior runs."""
    directory.mkdir(parents=True, exist_ok=True)
    for item in directory.iterdir():
        if item.is_file() and item.suffix.lower() == ".png":
            item.unlink()


def build_passes(
    csv_path: Path = DATA_FILE,
    qr_dir: Path = QR_OUTPUT_DIR,
    pass_dir: Path = PASS_OUTPUT_DIR,
    registry_path: Path = REGISTRY_FILE,
) -> dict[str, object]:
    """
    Execute the complete pass generation pipeline:
    1. Load and clean participant CSV data.
    2. Assign deterministic SHA-256 ticket IDs.
    3. Clean stale PNG files in the QR and pass output directories.
    4. Generate QR code PNGs containing only the ticket ID.
    5. Render individual PNG entry passes.
    6. Save the ticket registry JSON for validation.
    """
    load_result = load_participants(csv_path)
    ticket_map = assign_ticket_ids(load_result.participants)

    qr_dir = Path(qr_dir)
    pass_dir = Path(pass_dir)
    _clear_png_files(qr_dir)
    _clear_png_files(pass_dir)

    registry_path = Path(registry_path)
    registry_path.parent.mkdir(parents=True, exist_ok=True)

    registry_tickets: dict[str, dict[str, str]] = {}

    for ticket_id, participant in ticket_map.items():
        qr_path = generate_qr_code(ticket_id=ticket_id, output_dir=qr_dir)
        pass_path = design_entry_pass(
            participant=participant,
            ticket_id=ticket_id,
            qr_image_path=qr_path,
            output_dir=pass_dir,
        )

        registry_tickets[ticket_id] = {
            "ticket_id": ticket_id,
            "name": participant.name,
            "email": participant.email,
            "year": participant.year,
            "branch": participant.branch,
            "qr_file": str(qr_path.name),
            "pass_file": str(pass_path.name),
        }

    registry_payload = {
        "event_name": EVENT_NAME,
        "session_year": SESSION_YEAR,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_valid_passes": len(registry_tickets),
        "tickets": registry_tickets,
    }

    with registry_path.open("w", encoding="utf-8") as file:
        json.dump(registry_payload, file, indent=2)

    return {
        "load_result": load_result,
        "ticket_map": ticket_map,
        "registry_path": registry_path,
    }


def main() -> None:
    """Run the pipeline from default paths and print a clear execution summary."""
    summary = build_passes()
    load_result = summary["load_result"]
    ticket_map = summary["ticket_map"]

    print("=== TES QR Entry Pass Generator ===")
    print(f"Total CSV rows read   : {load_result.total_rows}")
    print(f"Blank rows skipped    : {load_result.blank_rows_skipped}")
    print(f"Invalid rows skipped  : {load_result.invalid_rows_skipped}")
    print(f"Duplicates removed    : {load_result.duplicates_removed}")
    print(f"Valid unique passes   : {len(ticket_map)}")
    print(f"QR codes saved in     : {QR_OUTPUT_DIR}")
    print(f"Entry passes saved in : {PASS_OUTPUT_DIR}")
    print(f"Ticket registry saved : {summary['registry_path']}")

    if load_result.warnings:
        print("\nCleaning notices:")
        for warning in load_result.warnings:
            print(f"  - {warning}")


if __name__ == "__main__":
    main()
