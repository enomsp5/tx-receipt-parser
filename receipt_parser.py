"""Parse Ethereum-style transaction receipts from JSON."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence


@dataclass(frozen=True)
class Receipt:
    tx_hash: str
    status: int
    gas_used: int
    log_count: int
    block_number: int | None = None

    @property
    def failed(self) -> bool:
        return self.status == 0


def _as_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f"empty {field}")
        if text.lower().startswith("0x"):
            return int(text, 16)
        return int(text, 10)
    raise ValueError(f"invalid {field}: {value!r}")


def _as_status(value: Any) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return 1 if value else 0
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"success", "true", "1", "0x1"}:
            return 1
        if lowered in {"failed", "failure", "false", "0", "0x0"}:
            return 0
        return 1 if _as_int(lowered, "status") else 0
    raise ValueError(f"invalid status: {value!r}")


def _first(raw: dict[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if name in raw:
            return raw[name]
    return default


def parse_receipt(raw: dict[str, Any]) -> Receipt:
    if not isinstance(raw, dict):
        raise ValueError("receipt must be an object")
    tx_hash = _first(raw, "transactionHash", "transaction_hash", "hash")
    if not isinstance(tx_hash, str) or not tx_hash.strip():
        raise ValueError("receipt missing transaction hash")
    status_raw = _first(raw, "status", default=1)
    gas_raw = _first(raw, "gasUsed", "gas_used", default=0)
    logs_raw = _first(raw, "logs", default=[])
    block_raw = _first(raw, "blockNumber", "block_number")
    if logs_raw is None:
        logs_raw = []
    if not isinstance(logs_raw, list):
        raise ValueError("logs must be a list")
    block_number = None if block_raw is None else _as_int(block_raw, "blockNumber")
    return Receipt(
        tx_hash=tx_hash.strip(),
        status=_as_status(status_raw),
        gas_used=_as_int(gas_raw, "gasUsed"),
        log_count=len(logs_raw),
        block_number=block_number,
    )


def _raw_receipts(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("receipts", "result", "transactions"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        return [payload]
    raise ValueError("receipt file must contain an object or list")


def load_receipts(path: Path) -> list[Receipt]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid json in {path}: {exc}") from exc
    receipts: list[Receipt] = []
    for index, raw in enumerate(_raw_receipts(payload)):
        try:
            receipts.append(parse_receipt(raw))
        except ValueError as exc:
            raise ValueError(f"receipt {index}: {exc}") from exc
    return receipts


def format_receipt(receipt: Receipt) -> str:
    state = "failed" if receipt.failed else "ok"
    block = "" if receipt.block_number is None else f" block={receipt.block_number}"
    return (
        f"{receipt.tx_hash} gas={receipt.gas_used} "
        f"logs={receipt.log_count} status={state}{block}"
    )


def select_receipts(receipts: Iterable[Receipt], failed_only: bool) -> list[Receipt]:
    items = list(receipts)
    if failed_only:
        return [item for item in items if item.failed]
    return items


def summarize(receipts: Iterable[Receipt]) -> str:
    items = list(receipts)
    gas = sum(item.gas_used for item in items)
    logs = sum(item.log_count for item in items)
    failed = sum(1 for item in items if item.failed)
    return f"receipts={len(items)} gas={gas} logs={logs} failed={failed}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Parse transaction receipts and print gas used and log counts.",
    )
    parser.add_argument("path", type=Path, help="JSON file containing receipts")
    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="print only receipts with status 0",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.path)
    except (OSError, ValueError) as exc:
        print(f"receipt: {exc}", file=sys.stderr)
        return 2
    selected = select_receipts(receipts, args.failed_only)
    for receipt in selected:
        print(format_receipt(receipt))
    print(summarize(selected))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
