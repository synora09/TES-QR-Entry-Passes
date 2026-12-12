"""Unit and integration tests for the TES QR Entry Pass Generator."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import qrcode
from PIL import Image
from qrcode.constants import ERROR_CORRECT_M

from main import build_passes
from src.data_processor import Participant, load_participants
from src.pass_designer import PASS_HEIGHT, PASS_WIDTH, design_entry_pass
from src.qr_generator import generate_qr_code
from src.ticket_generator import assign_ticket_ids, generate_ticket_id
from src.validator import load_registry, validate_ticket


class TestDataProcessing(unittest.TestCase):
    """Tests for CSV loading, blank row skipping, and email deduplication."""

    def test_duplicate_email_detection_ignores_case_and_spaces(self) -> None:
        csv_content = (
            "name,email,year,branch\n"
            "Aarav Sharma,aarav@tes.edu,1st Year,CSE\n"
            "Aarav Duplicate,  AARAV@TES.EDU  ,2nd Year,IT\n"
            "Diya Nair,diya@tes.edu,1st Year,ECE\n"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "regs.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            result = load_participants(csv_path)

        self.assertEqual(len(result.participants), 2)
        self.assertEqual(result.duplicates_removed, 1)
        # First valid occurrence must be preserved
        self.assertEqual(result.participants[0].name, "Aarav Sharma")
        self.assertEqual(result.participants[0].email, "aarav@tes.edu")
        self.assertEqual(result.participants[0].year, "1st Year")

    def test_blank_rows_and_invalid_entries_are_skipped(self) -> None:
        csv_content = (
            "name,email,year,branch\n"
            "\n"
            "   ,   ,   ,   \n"
            ",missing@tes.edu,1st Year,CSE\n"
            "Bad Email,not-an-email,1st Year,CSE\n"
            "Valid User,valid@tes.edu,2nd Year,CSE\n"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "regs.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            result = load_participants(csv_path)

        self.assertEqual(result.blank_rows_skipped, 2)
        self.assertEqual(result.invalid_rows_skipped, 2)
        self.assertEqual(len(result.participants), 1)
        self.assertEqual(result.participants[0].name, "Valid User")


class TestTicketGeneration(unittest.TestCase):
    """Tests for deterministic ticket IDs and collision detection."""

    def test_ticket_id_is_stable_across_runs(self) -> None:
        id_run_1 = generate_ticket_id("  Aarav.Sharma@TES.edu ")
        id_run_2 = generate_ticket_id("aarav.sharma@tes.edu")
        id_run_3 = generate_ticket_id("AARAV.SHARMA@tes.EDU")

        self.assertEqual(id_run_1, id_run_2)
        self.assertEqual(id_run_2, id_run_3)
        self.assertTrue(id_run_1.startswith("TES-"))

    def test_different_participants_receive_different_ids(self) -> None:
        participants = [
            Participant("User One", "one@tes.edu", "1st Year", "CSE"),
            Participant("User Two", "two@tes.edu", "2nd Year", "IT"),
            Participant("User Three", "three@tes.edu", "3rd Year", "ECE"),
        ]
        ticket_map = assign_ticket_ids(participants)
        self.assertEqual(len(ticket_map), 3)

    def test_collision_detection_raises_error(self) -> None:
        # With hash_length=1 (only 16 hex buckets), 17 distinct emails guarantee a collision
        participants = [
            Participant(f"Student {i}", f"student{i}@tes.edu", "1st Year", "CSE")
            for i in range(17)
        ]
        with self.assertRaises(ValueError):
            assign_ticket_ids(participants, hash_length=1)


class TestQRAndPassGeneration(unittest.TestCase):
    """Tests for QR payload correctness, long names, and pass counts."""

    def test_qr_contains_only_ticket_id_and_matches_expected_matrix(self) -> None:
        ticket_id = "TES-1234ABCD"
        with tempfile.TemporaryDirectory() as tmp_dir:
            qr_dir = Path(tmp_dir) / "qr_codes"

            with patch.object(
                qrcode.QRCode, "add_data", wraps=qrcode.QRCode.add_data, autospec=True
            ) as mock_add_data:
                qr_path = generate_qr_code(ticket_id=ticket_id, output_dir=qr_dir)

            # Ensure only the ticket ID (not name/email) was added to the QR code
            self.assertEqual(mock_add_data.call_count, 1)
            self.assertEqual(mock_add_data.call_args[0][1], ticket_id)

            # Verify saved PNG pixels match a QR built solely from ticket_id
            expected_qr = qrcode.QRCode(
                version=None,
                error_correction=ERROR_CORRECT_M,
                box_size=10,
                border=2,
            )
            expected_qr.add_data(ticket_id)
            expected_qr.make(fit=True)
            expected_img = expected_qr.make_image(
                fill_color="#0F172A", back_color="#FFFFFF"
            ).convert("RGB")

            with Image.open(qr_path) as actual_img:
                self.assertEqual(actual_img.size, expected_img.size)
                self.assertEqual(actual_img.tobytes(), expected_img.tobytes())

    def test_long_participant_name_renders_cleanly(self) -> None:
        long_participant = Participant(
            name="Venkatanarasimharajuvaripeta Subramanian Krishnamurthy",
            email="long.name@tes.edu",
            year="1st Year",
            branch="CSE",
        )
        ticket_id = generate_ticket_id(long_participant.email)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            qr_path = generate_qr_code(ticket_id, tmp_path / "qr")
            pass_path = design_entry_pass(
                participant=long_participant,
                ticket_id=ticket_id,
                qr_image_path=qr_path,
                output_dir=tmp_path / "passes",
            )

            self.assertTrue(pass_path.exists())
            with Image.open(pass_path) as pass_img:
                self.assertEqual(pass_img.size, (PASS_WIDTH, PASS_HEIGHT))

    def test_pipeline_generates_exact_pass_count_and_stable_registry(self) -> None:
        csv_content = (
            "name,email,year,branch\n"
            "Alice,alice@tes.edu,1st Year,CSE\n"
            "\n"
            "Bob,bob@tes.edu,2nd Year,IT\n"
            "Alice Duplicate, ALICE@tes.edu ,1st Year,CSE\n"
            "Charlie,charlie@tes.edu,3rd Year,ECE\n"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            csv_path = root / "registrations.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            qr_dir = root / "qr_codes"
            pass_dir = root / "passes"
            registry_path = root / "ticket_registry.json"

            summary_run_1 = build_passes(csv_path, qr_dir, pass_dir, registry_path)
            ids_run_1 = set(summary_run_1["ticket_map"].keys())

            summary_run_2 = build_passes(csv_path, qr_dir, pass_dir, registry_path)
            ids_run_2 = set(summary_run_2["ticket_map"].keys())

            self.assertEqual(ids_run_1, ids_run_2)
            self.assertEqual(len(list(qr_dir.glob("*.png"))), 3)
            self.assertEqual(len(list(pass_dir.glob("*.png"))), 3)

            registry_data = json.loads(registry_path.read_text(encoding="utf-8"))
            self.assertEqual(registry_data["total_valid_passes"], 3)
            self.assertEqual(set(registry_data["tickets"].keys()), ids_run_1)

    def test_stale_png_files_are_removed_when_participant_is_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            csv_path = root / "registrations.csv"
            qr_dir = root / "qr_codes"
            pass_dir = root / "passes"
            registry_path = root / "ticket_registry.json"

            # Run 1: Alice and Bob
            csv_path.write_text(
                "name,email,year,branch\n"
                "Alice,alice@tes.edu,1st Year,CSE\n"
                "Bob,bob@tes.edu,2nd Year,IT\n",
                encoding="utf-8",
            )
            build_passes(csv_path, qr_dir, pass_dir, registry_path)

            alice_id = generate_ticket_id("alice@tes.edu")
            bob_id = generate_ticket_id("bob@tes.edu")
            alice_qr = qr_dir / f"{alice_id}.png"
            alice_pass = pass_dir / f"{alice_id}_Alice.png"
            bob_qr = qr_dir / f"{bob_id}.png"
            bob_pass = pass_dir / f"{bob_id}_Bob.png"

            self.assertTrue(alice_qr.exists())
            self.assertTrue(alice_pass.exists())
            self.assertTrue(bob_qr.exists())
            self.assertTrue(bob_pass.exists())

            # Unrelated non-PNG file should remain untouched
            unrelated_note = pass_dir / "notes.txt"
            unrelated_note.write_text("keep me", encoding="utf-8")

            # Run 2: Remove Bob from CSV and rerun pipeline
            csv_path.write_text(
                "name,email,year,branch\n"
                "Alice,alice@tes.edu,1st Year,CSE\n",
                encoding="utf-8",
            )
            build_passes(csv_path, qr_dir, pass_dir, registry_path)

            self.assertFalse(bob_qr.exists())
            self.assertFalse(bob_pass.exists())
            self.assertTrue(alice_qr.exists())
            self.assertTrue(alice_pass.exists())
            self.assertTrue(unrelated_note.exists())
            self.assertEqual(len(list(qr_dir.glob("*.png"))), 1)
            self.assertEqual(len(list(pass_dir.glob("*.png"))), 1)

            registry_data = json.loads(registry_path.read_text(encoding="utf-8"))
            self.assertEqual(registry_data["total_valid_passes"], 1)
            self.assertEqual(set(registry_data["tickets"].keys()), {alice_id})


class TestTicketValidation(unittest.TestCase):
    """Tests for valid, unknown, and format-spoofed ticket validation."""

    def test_valid_and_invalid_ticket_verification(self) -> None:
        csv_content = (
            "name,email,year,branch\n"
            "Meera Iyer,meera@tes.edu,1st Year,CSE\n"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            csv_path = root / "registrations.csv"
            csv_path.write_text(csv_content, encoding="utf-8")
            registry_path = root / "ticket_registry.json"

            summary = build_passes(
                csv_path, root / "qr", root / "passes", registry_path
            )
            valid_id = next(iter(summary["ticket_map"].keys()))
            registry = load_registry(registry_path)

            # Valid exact ID and lowercase/spaced scan input
            res_exact = validate_ticket(valid_id, registry)
            res_case = validate_ticket(f"  {valid_id.lower()}  ", registry)
            self.assertTrue(res_exact.is_valid)
            self.assertEqual(res_exact.status, "VALID")
            self.assertTrue(res_case.is_valid)

            # Unknown ID with valid-looking TES-XXXXXXXX format must be rejected
            res_spoofed = validate_ticket("TES-DEADBEEF", registry)
            self.assertFalse(res_spoofed.is_valid)
            self.assertEqual(res_spoofed.status, "INVALID")

            # Empty input must be rejected
            res_empty = validate_ticket("   ", registry)
            self.assertFalse(res_empty.is_valid)
            self.assertEqual(res_empty.status, "INVALID")


if __name__ == "__main__":
    unittest.main()
