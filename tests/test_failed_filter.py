import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from receipt_parser import main


class FailedFilterCliTests(unittest.TestCase):
    def test_keeps_only_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            path.write_text(
                json.dumps(
                    [
                        {"transactionHash": "0xok", "status": 1, "gasUsed": 1},
                        {"transactionHash": "0xbad", "status": 0, "gasUsed": 2},
                    ]
                ),
                encoding="utf-8",
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([str(path), "--failed-only"])
            text = out.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("0xbad", text)
            self.assertNotIn("0xok", text)


if __name__ == "__main__":
    unittest.main()
