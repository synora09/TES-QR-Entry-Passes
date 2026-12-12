"""Standalone ticket validation program for TES entry passes."""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from src.config import REGISTRY_FILE


@dataclass(frozen=True)
class ValidationResult:
    """Structured result of checking a ticket ID against the ticket registry."""

    is_valid: bool
    status: str
    ticket_id: str
    message: str
    participant: dict[str, str] | None = None


def load_registry(registry_path: Path = REGISTRY_FILE) -> dict[str, dict[str, str]]:
    """Load the issued ticket registry JSON mapping ticket_id -> participant info."""
    registry_path = Path(registry_path)
    if not registry_path.exists():
        raise FileNotFoundError(
            f"Ticket registry not found at '{registry_path}'. "
            "Run main.py first to generate passes and the registry."
        )

    with registry_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    tickets = data.get("tickets")
    if not isinstance(tickets, dict):
        raise ValueError("Invalid ticket registry format: missing 'tickets' mapping.")
    return tickets


def validate_ticket(
    raw_ticket_id: str,
    registry: dict[str, dict[str, str]],
) -> ValidationResult:
    """
    Validate a scanned/entered ticket ID strictly by registry lookup.

    An ID that merely looks like 'TES-XXXXXXXX' is still marked INVALID unless
    it exists in the generated ticket registry.
    """
    normalized_id = raw_ticket_id.strip().upper()
    if not normalized_id:
        return ValidationResult(
            is_valid=False,
            status="INVALID",
            ticket_id="",
            message="Empty ticket ID provided.",
        )

    record = registry.get(normalized_id)
    if record is None:
        return ValidationResult(
            is_valid=False,
            status="INVALID",
            ticket_id=normalized_id,
            message=f"Ticket '{normalized_id}' was not found in the registry.",
        )

    return ValidationResult(
        is_valid=True,
        status="VALID",
        ticket_id=normalized_id,
        message=(
            f"Ticket '{normalized_id}' verified for {record['name']} "
            f"({record['year']}, {record['branch']})."
        ),
        participant=record,
    )


def _print_result(result: ValidationResult) -> None:
    """Print a clean human-readable validation verdict."""
    print(f"[{result.status}] {result.message}")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for single-ticket check or interactive gate validation."""
    parser = argparse.ArgumentParser(
        description="Validate TES event entry passes against the ticket registry."
    )
    parser.add_argument(
        "--id",
        dest="ticket_id",
        help="Single ticket ID to validate (omit for interactive scanner mode).",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=REGISTRY_FILE,
        help=f"Path to ticket_registry.json (default: {REGISTRY_FILE})",
    )
    args = parser.parse_args(argv)

    try:
        registry = load_registry(args.registry)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.ticket_id is not None:
        result = validate_ticket(args.ticket_id, registry)
        _print_result(result)
        return 0 if result.is_valid else 1

    print(f"TES Ticket Validator loaded ({len(registry)} valid passes).")
    print("Enter or scan a Ticket ID (type 'exit' or 'quit' to stop):")
    while True:
        try:
            user_input = input("\nTicket ID> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting validator.")
            break

        if user_input.lower() in {"exit", "quit", "q"}:
            print("Exiting validator.")
            break

        result = validate_ticket(user_input, registry)
        _print_result(result)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
