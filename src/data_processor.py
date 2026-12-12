"""CSV ingestion, validation, normalization, and deduplication."""

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

# Simple RFC-style email pattern suitable for registration validation
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


@dataclass(frozen=True)
class Participant:
    """Represents a cleaned, unique event participant."""

    name: str
    email: str
    year: str
    branch: str


@dataclass
class LoadResult:
    """Holds cleaned participants plus summary statistics from CSV processing."""

    participants: list[Participant] = field(default_factory=list)
    total_rows: int = 0
    blank_rows_skipped: int = 0
    invalid_rows_skipped: int = 0
    duplicates_removed: int = 0
    warnings: list[str] = field(default_factory=list)


def normalize_text(value: str | None) -> str:
    """Trim surrounding whitespace and collapse internal spacing."""
    if value is None:
        return ""
    return " ".join(value.strip().split())


def normalize_email(email: str | None) -> str:
    """Normalize an email address for case-insensitive comparison."""
    if email is None:
        return ""
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """Return True if the normalized email has a valid basic structure."""
    return bool(EMAIL_REGEX.match(email))


def is_blank_row(raw_row: list[str]) -> bool:
    """Return True if a CSV row is empty or contains only whitespace cells."""
    return not any(cell.strip() for cell in raw_row)


def load_participants(csv_path: Path) -> LoadResult:
    """
    Read registrations from a CSV file, clean fields, skip invalid/blank rows,
    and remove duplicate emails while keeping the first valid occurrence.
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Registration CSV not found: {csv_path}")

    result = LoadResult()
    seen_emails: set[str] = set()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        # Use csv.reader instead of csv.DictReader so completely empty lines are
        # yielded as [] and counted explicitly in blank_rows_skipped.
        reader = csv.reader(file)
        header = next(reader, None)
        if not header:
            raise ValueError(
                "CSV must include header columns: name, email, year, branch"
            )

        col_index = {col.strip().lower(): idx for idx, col in enumerate(header) if col}
        required_columns = {"name", "email", "year", "branch"}
        if not required_columns.issubset(col_index.keys()):
            raise ValueError(
                "CSV must include header columns: name, email, year, branch"
            )

        def get_cell(cells: list[str], field_name: str) -> str:
            idx = col_index[field_name]
            return cells[idx] if idx < len(cells) else ""

        for row_num, raw_row in enumerate(reader, start=2):
            result.total_rows += 1

            if is_blank_row(raw_row):
                result.blank_rows_skipped += 1
                continue

            name = normalize_text(get_cell(raw_row, "name"))
            raw_email = get_cell(raw_row, "email")
            email = normalize_email(raw_email)
            year = normalize_text(get_cell(raw_row, "year")) or "N/A"
            branch = normalize_text(get_cell(raw_row, "branch")) or "N/A"

            if not name:
                result.invalid_rows_skipped += 1
                result.warnings.append(
                    f"Row {row_num}: skipped because participant name is missing."
                )
                continue

            if not is_valid_email(email):
                result.invalid_rows_skipped += 1
                result.warnings.append(
                    f"Row {row_num}: skipped invalid email '{raw_email}'."
                )
                continue

            if email in seen_emails:
                result.duplicates_removed += 1
                result.warnings.append(
                    f"Row {row_num}: duplicate email '{email}' ignored "
                    "(kept first valid registration)."
                )
                continue

            seen_emails.add(email)
            result.participants.append(
                Participant(name=name, email=email, year=year, branch=branch)
            )

    return result
