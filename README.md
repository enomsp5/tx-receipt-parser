# tx-receipt-parser

Stdlib-only parser for Ethereum-style transaction receipts. It reads a JSON list or an object with a `receipts` key, then prints gas used and log count per transaction.

```sh
receipt receipts.json --failed-only
```

Output is one line per receipt, followed by a summary:

```text
0xabc gas=21000 logs=2 status=failed block=123
receipts=1 gas=21000 logs=2 failed=1
```

Run the tests with `python -m unittest discover -s tests`.
