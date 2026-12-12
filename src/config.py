"""Central configuration for the TES QR Entry Pass Generator."""

from pathlib import Path

# Project paths resolved relative to the repository root
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "registrations.csv"
OUTPUT_DIR = BASE_DIR / "output"
QR_OUTPUT_DIR = OUTPUT_DIR / "qr_codes"
PASS_OUTPUT_DIR = OUTPUT_DIR / "passes"
REGISTRY_FILE = OUTPUT_DIR / "ticket_registry.json"

# Society and event metadata (fictional college technical event)
SOCIETY_NAME = "TES"
SOCIETY_FULL_NAME = "Technical & Engineering Society"
EVENT_NAME = "TES DevSummit 2026"
EVENT_TAGLINE = "Systems, AI & Open-Source Symposium"
EVENT_DATE = "18 April 2026"
EVENT_TIME = "09:30 AM - 05:00 PM"
EVENT_VENUE = "Main Auditorium, Block C"
SESSION_YEAR = "2026-27"

# Deterministic ticket ID configuration
TICKET_NAMESPACE = "TES-DEVSUMMIT-2026"
TICKET_PREFIX = "TES"
TICKET_HASH_LENGTH = 8
