import base64
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from app import accounts, main, qr_billing


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("CLIPSTUDIO_LOCAL_MODE", raising=False)
    monkeypatch.setattr(main, "DATA", tmp_path)
    monkeypatch.setattr(main, "JOBS", {})
    monkeypatch.setenv("PUBLIC_URL", "https://studio.example")
    monkeypatch.setenv("RAZORPAY_KEY_ID", "synthetic")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "synthetic")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "synthetic-webhook")
    with TestClient(main.app) as client:
        yield client


def login(client, uid):
    accounts.register_google({"sub": uid, "email": uid + "@example.com", "email_verified": True})
    token = accounts.new_session(uid)
    signed = (
        TimestampSigner(main.secret_file.read_text().strip())
        .sign(base64.b64encode(json.dumps({"token": token}).encode()))
        .decode()
    )
    client.cookies.set("session", signed)


def prior_payment(plan="monthly", qr_id="qr_Test123"):
    amount, _ = qr_billing.PLANS[plan]
    attempt = {"id": "a" * 32, "amount": amount, "expires": int(time.time()) + 300}
    with accounts.database() as db:
        db.execute(
            "INSERT INTO qr_payments(id,uid,plan,amount,qr_id,expires,status) VALUES(?, 'alice', ?, ?, ?, ?, ?)",
            (attempt["id"], plan, amount, qr_id, attempt["expires"], "pending" if qr_id else "unknown"),
        )
    return attempt


def recorded_qr_expiry():
    with accounts.database() as db:
        return db.execute("SELECT qr_paid_until FROM users WHERE id='alice'").fetchone()[0]


def sign(event):
    body = json.dumps(event).encode()
    signature = hmac.new(b"synthetic-webhook", body, hashlib.sha256).hexdigest()
    return body, {"x-razorpay-signature": signature}


def paid_event(attempt, amount, created_at=None):
    return {
        "event": "qr_code.credited",
        "payload": {
            "qr_code": {
                "entity": {
                    "id": "qr_Test123",
                    "type": "upi_qr",
                    "usage": "single_use",
                    "fixed_amount": True,
                    "payment_amount": amount,
                    "notes": {"clipstudio_payment": attempt},
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_Test123",
                    "amount": amount,
                    "currency": "INR",
                    "status": "captured",
                    "captured": True,
                    "created_at": created_at if created_at is not None else int(time.time()),
                }
            },
        },
    }


def test_legacy_payment_status_is_private_to_owner(client):
    login(client, "alice")
    result = prior_payment()
    assert client.get("/api/billing/qr/" + result["id"]).json()["status"] == "pending"
    login(client, "bob")
    assert client.get("/api/billing/qr/" + result["id"]).status_code == 404


def test_payment_requires_verified_matching_capture_and_is_idempotent(client):
    login(client, "alice")
    result = prior_payment()
    event = paid_event(result["id"], result["amount"])
    body, headers = sign(event)
    assert client.post("/api/billing/razorpay/webhook", content=body).status_code == 400
    event["payload"]["payment"]["entity"]["amount"] = 1
    wrong, wrong_headers = sign(event)
    assert (
        client.post("/api/billing/razorpay/webhook", content=wrong, headers=wrong_headers).status_code == 400
    )
    assert recorded_qr_expiry() == 0
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 200
    status = client.get("/api/billing/qr/" + result["id"]).json()
    assert status["status"] == "paid"
    assert recorded_qr_expiry() > time.time()
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 200
    assert client.get("/api/billing/qr/" + result["id"]).json()["paid_until"] == status["paid_until"]


@pytest.mark.parametrize(
    "field,value",
    [("currency", "USD"), ("status", "authorized"), ("captured", False), ("created_at", 9999999999)],
)
def test_invalid_payment_never_activates(client, field, value):
    login(client, "alice")
    result = prior_payment("yearly")
    event = paid_event(result["id"], result["amount"])
    event["payload"]["payment"]["entity"][field] = value
    body, headers = sign(event)
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 400
    assert recorded_qr_expiry() == 0


def test_expired_qr_but_delayed_valid_payment_is_processed(client, monkeypatch):
    login(client, "alice")
    result = prior_payment()
    actual = int(time.time())
    monkeypatch.setattr(qr_billing.time, "time", lambda: result["expires"] + 10)
    assert client.get("/api/billing/qr/" + result["id"]).json()["status"] == "expired"
    body, headers = sign(paid_event(result["id"], result["amount"], actual))
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 200
    assert client.get("/api/billing/qr/" + result["id"]).json()["status"] == "paid"


def test_calendar_periods_handle_month_end_and_leap_year():
    d = int(datetime(2024, 1, 31, 12, tzinfo=UTC).timestamp())
    assert datetime.fromtimestamp(qr_billing.add_months(d, 1), UTC).day == 29
    d = int(datetime(2024, 2, 29, 12, tzinfo=UTC).timestamp())
    assert datetime.fromtimestamp(qr_billing.add_months(d, 12), UTC).day == 28


def test_capture_of_previous_qr_with_unknown_provider_outcome(client):
    login(client, "alice")
    result = prior_payment(qr_id=None)
    body, headers = sign(paid_event(result["id"], result["amount"]))
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 200
    assert client.get("/api/billing/qr/" + result["id"]).json()["status"] == "paid"


def test_unknown_or_mismatched_qr_cannot_activate(client):
    login(client, "alice")
    result = prior_payment()
    event = paid_event(result["id"], result["amount"])
    event["payload"]["qr_code"]["entity"]["id"] = "qr_Other"
    body, headers = sign(event)
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 400
    event["payload"]["qr_code"]["entity"]["id"] = "qr_Test123"
    event["payload"]["qr_code"]["entity"]["notes"]["clipstudio_payment"] = "f" * 32
    body, headers = sign(event)
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 400
    assert recorded_qr_expiry() == 0


def test_existing_subscription_cancellation_does_not_cancel_paid_qr(client, monkeypatch):
    from app import billing

    login(client, "alice")
    result = prior_payment()
    body, headers = sign(paid_event(result["id"], result["amount"]))
    assert client.post("/api/billing/razorpay/webhook", content=body, headers=headers).status_code == 200
    with accounts.database() as db:
        db.execute("UPDATE users SET subscription='sub_legacy', paid_until=2000000000 WHERE id='alice'")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "stripe-test")

    async def stripe(*args, **kwargs):
        return {"id": "sub_legacy", "status": "canceled", "metadata": {"uid": "alice"}}

    monkeypatch.setattr(billing, "stripe", stripe)
    event = {
        "id": "evt_cancel_legacy",
        "type": "customer.subscription.deleted",
        "data": {"object": {"id": "sub_legacy"}},
    }
    payload = json.dumps(event).encode()
    timestamp = str(int(time.time()))
    signature = hmac.new(b"stripe-test", timestamp.encode() + b"." + payload, hashlib.sha256).hexdigest()
    assert (
        client.post(
            "/api/billing/webhook",
            content=payload,
            headers={"stripe-signature": f"t={timestamp},v1={signature}"},
        ).status_code
        == 200
    )
    assert recorded_qr_expiry() > time.time()
