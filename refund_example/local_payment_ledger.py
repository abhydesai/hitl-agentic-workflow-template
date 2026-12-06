"""The `OutsideAction` stand-in: a SQLite file of payments, one per key."""

import hashlib
import json
import os
import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from hitl_workflow.request_types import ActionReceipt
from hitl_workflow.swap_points import ActionRefused

STOPPED_EXIT_CODE = 3


class LocalPaymentLedger:
    """Pays once per key; a repeat with the same payload gets the first receipt."""

    def __init__(
        self, ledger_file: Path, stop_after_payment_for: str | None = None
    ) -> None:
        self._ledger_file = ledger_file
        self._stop_after_payment_for = stop_after_payment_for

    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt:
        """Pay the payload's amount once for the key, or refuse a changed payload."""
        receipt = self._pay_once(idempotency_key, payload)
        if self._stop_now(request_id):
            _exit_process()
        return receipt

    def payments_for(self, idempotency_key: str) -> int:
        """How many payments the ledger holds for a key, written by any instance."""
        with self._transaction() as connection:
            [count] = connection.execute(
                "SELECT COUNT(*) FROM payments WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
        return count

    def _pay_once(self, idempotency_key: str, payload: dict[str, Any]) -> ActionReceipt:
        fingerprint = _fingerprint(payload)
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT payload_fingerprint, reference FROM payments"
                " WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None:
                reference = f"payment-{uuid4().hex}"
                connection.execute(
                    "INSERT INTO payments VALUES (?, ?, ?, ?)",
                    (
                        idempotency_key,
                        fingerprint,
                        payload.get("amount_cents"),
                        reference,
                    ),
                )
            elif row[0] != fingerprint:
                raise ActionRefused(
                    f"The key {idempotency_key} was used with another payload."
                )
            else:
                reference = row[1]
        return ActionReceipt(reference=reference, idempotency_key=idempotency_key)

    def _stop_now(self, request_id: str) -> bool:
        """The demonstration's switch: true once for its request, then never again."""
        if request_id != self._stop_after_payment_for:
            return False
        with self._transaction() as connection:
            inserted = connection.execute(
                "INSERT OR IGNORE INTO stops_used VALUES (?)", (request_id,)
            ).rowcount
        return inserted == 1

    @contextmanager
    def _transaction(self) -> Generator[sqlite3.Connection]:
        """One transaction that holds the file's write lock from its start.

        The file and its tables are made on first use, so a command that only reads a
        run never writes the ledger.
        """
        self._ledger_file.parent.mkdir(parents=True, exist_ok=True)
        with closing(
            sqlite3.connect(self._ledger_file, isolation_level=None)
        ) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS payments (idempotency_key TEXT PRIMARY"
                    " KEY, payload_fingerprint TEXT, amount_cents INTEGER,"
                    " reference TEXT)"
                )
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS stops_used (request_id TEXT PRIMARY KEY)"
                )
                yield connection
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")


def _fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _exit_process() -> None:
    """End the worker's process at once, before the step can return its result."""
    os._exit(STOPPED_EXIT_CODE)
