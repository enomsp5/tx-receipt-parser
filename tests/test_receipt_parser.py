import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from receipt_parser import (
    Receipt,
    format_receipt,
    load_receipts,
    main,
    parse_receipt,
    select_receipts,
    summarize,
)


class ParseReceiptTests(unittest.TestCase):
    def test_hex_fields(self):
        receipt = parse_receipt(
            {
                "transactionHash": "0xabc",
                "status": "0x1",
                "gasUsed": "0x5208",
                "blockNumber": "0x10",
                "logs": [{"address": "0x1"}],
            }
        )
        self.assertEqual(receipt.gas_used, 21000)
        self.assertEqual(receipt.log_count, 1)
        self.assertEqual(receipt.block_number, 16)
        self.assertFalse(receipt.failed)

    def test_bool_status(self):
        receipt = parse_receipt(
            {"transactionHash": "0xdef", "status": False, "gasUsed": 1}
        )
        self.assertTrue(receipt.failed)

    def test_missing_hash(self):
        with self.assertRaises(ValueError):
            parse_receipt({"status": 1, "gasUsed": 1})

    def test_logs_must_be_list(self):
        with self.assertRaises(ValueError):
            parse_receipt({"transactionHash": "0x1", "logs": "nope"})

    def test_format_failed(self):
        text = format_receipt(Receipt("0x1", 0, 10, 0))
        self.assertIn("status=failed", text)


class LoadReceiptsTests(unittest.TestCase):
    def test_wrapped_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            payload = {"receipts": [{"transactionHash": "0x1", "status": 1}]}
            path.write_text(json.dumps(payload), encoding="utf-8")
            receipts = load_receipts(path)
            self.assertEqual(len(receipts), 1)
            self.assertEqual(receipts[0].tx_hash, "0x1")

    def test_bad_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_receipts(path)


class SelectionTests(unittest.TestCase):
    def test_failed_filter(self):
        items = [
            Receipt("0x1", 1, 10, 0),
            Receipt("0x2", 0, 20, 1),
        ]
        selected = select_receipts(items, failed_only=True)
        self.assertEqual([item.tx_hash for item in selected], ["0x2"])

    def test_summary(self):
        items = [Receipt("0x1", 1, 10, 2), Receipt("0x2", 0, 20, 1)]
        self.assertEqual(summarize(items), "receipts=2 gas=30 logs=3 failed=1")


class CliTests(unittest.TestCase):
    def test_cli_failed_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            payload = [
                {"transactionHash": "0xaaa", "status": "0x1", "gasUsed": "0x10"},
                {"transactionHash": "0xbbb", "status": "0x0", "gasUsed": "0x20"},
            ]
            path.write_text(json.dumps(payload), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([str(path), "--failed-only"])
            lines = out.getvalue().strip().splitlines()
            self.assertEqual(code, 0)
            self.assertIn("0xbbb", lines[0])
            self.assertIn("failed=1", lines[1])

    def test_cli_missing_file(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["missing.json"])
        self.assertEqual(code, 2)
        self.assertIn("receipt:", err.getvalue())


if __name__ == "__main__":
    unittest.main()
