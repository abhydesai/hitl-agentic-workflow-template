"""Rules 14 and 15, and the demonstration's switch, on the example's ledger."""

import asyncio
from pathlib import Path

import pytest

from hitl_workflow.request_types import ActionReceipt
from hitl_workflow.swap_points import ActionRefused
from refund_example import local_payment_ledger
from refund_example.local_payment_ledger import LocalPaymentLedger

PAYLOAD = {"order_id": "order-1", "amount_cents": 1250, "currency": "EUR"}


def _pay(
    ledger: LocalPaymentLedger, payload: dict, request_id: str = "r-1"
) -> ActionReceipt:
    return asyncio.run(
        ledger.perform(
            request_id=request_id, idempotency_key=f"action-{request_id}", payload=payload
        )
    )


def test_a_key_paid_twice_holds_one_payment_and_returns_the_first_receipt(
    tmp_path: Path,
) -> None:
    ledger_file = tmp_path / "ledger.sqlite"
    first = _pay(LocalPaymentLedger(ledger_file), PAYLOAD)
    again = _pay(LocalPaymentLedger(ledger_file), dict(PAYLOAD))
    ledger = LocalPaymentLedger(ledger_file)

    assert again == first
    assert ledger.payments_for("action-r-1") == 1


def test_a_used_key_with_another_payload_is_refused_and_adds_no_payment(
    tmp_path: Path,
) -> None:
    ledger = LocalPaymentLedger(tmp_path / "ledger.sqlite")
    _pay(ledger, PAYLOAD)

    with pytest.raises(ActionRefused):
        _pay(ledger, {**PAYLOAD, "amount_cents": 9900})

    assert ledger.payments_for("action-r-1") == 1


def test_the_switch_stops_the_process_once_after_the_payment_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger_file = tmp_path / "ledger.sqlite"
    paid_at_each_stop: list[int] = []

    def stop() -> None:
        paid = LocalPaymentLedger(ledger_file).payments_for("action-r-1")
        paid_at_each_stop.append(paid)
        raise SystemExit(local_payment_ledger.STOPPED_EXIT_CODE)

    monkeypatch.setattr(local_payment_ledger, "_exit_process", stop)
    with pytest.raises(SystemExit):
        _pay(LocalPaymentLedger(ledger_file, stop_after_payment_for="r-1"), PAYLOAD)
    _pay(LocalPaymentLedger(ledger_file, stop_after_payment_for="r-1"), PAYLOAD)
    _pay(LocalPaymentLedger(ledger_file, stop_after_payment_for="r-1"), PAYLOAD, "r-2")

    assert paid_at_each_stop == [1]
