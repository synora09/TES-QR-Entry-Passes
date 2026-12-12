# TES QR Entry Pass Generator

A modular Python application built for the **TES (Technical & Engineering Society)** assignment that reads participant registrations from a CSV file, cleans and deduplicates records, generates deterministic SHA-256 ticket IDs, creates scannable QR codes, designs printable PNG entry passes, and provides a standalone ticket validator.

---

## Features

- **CSV Cleaning & Deduplication**: Skips blank rows, validates names and email syntax, normalizes email casing/whitespace, and preserves only the first valid registration per email.
- **Deterministic Ticket IDs**: Generates repeatable `TES-XXXXXXXX` ticket IDs using SHA-256 hashing with a project namespace, plus explicit collision checking.
- **Privacy-Preserving QR Codes**: Encodes **only** the unique ticket ID inside each QR code (no personal details inside the QR payload).
- **Modern Entry Pass Layout**: Renders consistent `900 x 1320` PNG passes with Pillow, including text-based TES branding, event details, academic year & branch, QR code, ticket ID, and automatic font scaling/wrapping for long participant names.
- **Registry & Standalone Validator**: Exports `output/ticket_registry.json` and includes a CLI validator (`src/validator.py`) that verifies tickets strictly against issued records (never trusting format alone).
- **Automated Tests**: Covers data cleaning, deterministic IDs, collision checks, QR payloads, long names, pass counts, and ticket validation.

---

## Technologies & Libraries Used

- **Python 3** (standard library modules: `csv`, `hashlib`, `json`, `re`, `pathlib`, `dataclasses`, `argparse`, `unittest`)
- **[qrcode](https://pypi.org/project/qrcode/)**: Generates QR code matrices and PNG images.
- **[Pillow](https://pypi.org/project/pillow/)**: Draws pass cards, shapes, typography, and composites QR images cleanly.

---

## Folder Structure

```text
TES-QR-Entry-Passes/
├── data/
│   └── registrations.csv        # Sample synthetic registrations (with test edge cases)
├── output/
│   ├── qr_codes/                # Generated QR PNGs ({TICKET_ID}.png)
│   ├── passes/                  # Generated entry pass PNGs ({TICKET_ID}_{Name}.png)
│   └── ticket_registry.json     # Issued ticket registry for validation
├── src/
│   ├── __init__.py
│   ├── config.py                # Event metadata, paths, and hash configuration
│   ├── data_processor.py        # CSV ingestion, cleaning, and email deduplication
│   ├── ticket_generator.py      # Deterministic SHA-256 ticket ID generator
│   ├── qr_generator.py          # QR code generation (ticket ID payload only)
│   ├── pass_designer.py         # Pillow entry pass renderer
│   └── validator.py             # Standalone ticket verification CLI
├── tests/
│   ├── __init__.py
│   └── test_pipeline.py         # Unit & integration tests
├── main.py                      # Main pipeline script
├── requirements.txt
└── README.md
```

---

## Installation

1. Clone or open the project folder:
   ```bash
   cd TES-QR-Entry-Passes
   ```
2. Create and activate a virtual environment (recommended):
   - **Windows (PowerShell)**:
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS**:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## How to Run

### 1. Generate QR Codes, Entry Passes, and Ticket Registry
```bash
python main.py
```
This reads `data/registrations.csv` and generates:
- QR images in `output/qr_codes/`
- Entry pass PNGs in `output/passes/`
- Registry file at `output/ticket_registry.json`

### 2. Validate a Ticket ID
Check a single ticket ID via CLI flag:
```bash
python -m src.validator --id TES-XXXXXXXX
```
Or run interactive gate-scanner mode:
```bash
python -m src.validator
```
Enter any scanned or typed ticket ID at the `Ticket ID>` prompt (type `quit` to exit).

### 3. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## How Ticket IDs Are Generated

Each participant's email is normalized (`email.strip().lower()`) and combined with a fixed event namespace (`TES-DEVSUMMIT-2026`). The combined string is hashed with **SHA-256**, and the first 8 uppercase hex characters are formatted as:

```text
TES-<8_HEX_CHARS>
```

Because SHA-256 is deterministic (unlike `random` or `uuid4()`), re-running `main.py` produces the **exact same ticket ID** for every existing participant. During generation, `assign_ticket_ids()` also checks that no two different emails produce the same ticket ID.

---

## Assignment Notes

- **AI Tool Used**: Built with assistance from **Google Antigravity** (AI coding mentor/assistant).
- **Phone Verification & Screenshots**: After running `main.py`, open `output/passes/` to capture screenshots of three sample passes and scan one pass QR code using your phone camera/QR scanner to verify the ticket ID matches the pass text and `src/validator.py`.
