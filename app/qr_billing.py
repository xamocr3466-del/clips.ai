"""Reconcile previously issued Razorpay UPI payment QRs."""

import calendar
import hashlib
import hmac
import json
import os
import re
import time
from datetime import UTC, datetime

from fastapi import HTTPException

from app import accounts

PLANS = {"monthly": (10000, 1), "yearly": (100000, 12)}  # INR paise, calendar months


def configure():
    with accounts.database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS qr_payments (
            id TEXT PRIMARY KEY, uid TEXT NOT NULL, plan TEXT NOT NULL, amount INTEGER NOT NULL,
            qr_id TEXT UNIQUE, image_url TEXT, expires INTEGER NOT NULL, status TEXT NOT NULL,
            payment_id TEXT UNIQUE, paid_until INTEGER
        )""")


def add_months(timestamp, months):
    date = datetime.fromtimestamp(timestamp, UTC)
    index = date.year * 12 + date.month - 1 + months
    year, month0 = divmod(index, 12)
    return int(
        date.replace(
            year=year, month=month0 + 1, day=min(date.day, calendar.monthrange(year, month0 + 1)[1])
        ).timestamp()
    )


def status(user, attempt_id):
    with accounts.database() as db:
        row = db.execute(
            "SELECT * FROM qr_payments WHERE id=? AND uid=?", (attempt_id, user["id"])
        ).fetchone()
    if not row:
        raise HTTPException(404, "Payment not found.")
    state = row["status"]
    if state != "paid" and row["expires"] <= time.time():
        state = "expired"
    return {"id": row["id"], "status": state, "expires": row["expires"], "paid_until": row["paid_until"]}


def webhook(body, signature):
    secret = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(503, "Payments are not configured.")
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature or ""):
        raise HTTPException(400, "Invalid webhook signature.")
    try:
        event = json.loads(body)
        if event.get("event") != "qr_code.credited":
            return {"received": True}
        qr = event["payload"]["qr_code"]["entity"]
        payment = event["payload"]["payment"]["entity"]
        attempt_id = qr["notes"]["clipstudio_payment"]
        qr_id, payment_id = qr["id"], payment["id"]
        if not all(isinstance(x, str) for x in (attempt_id, qr_id, payment_id)):
            raise ValueError
        if (
            not re.fullmatch(r"[0-9a-f]{32}", attempt_id)
            or not re.fullmatch(r"qr_[A-Za-z0-9]+", qr_id)
            or not re.fullmatch(r"pay_[A-Za-z0-9]+", payment_id)
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(400, "Invalid payment event.") from None
    with accounts.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM qr_payments WHERE id=?", (attempt_id,)).fetchone()
        if not row:
            raise HTTPException(400, "Unknown payment QR.")
        if row["status"] == "paid":
            if row["payment_id"] == payment_id and row["qr_id"] == qr_id:
                return {"received": True}
            raise HTTPException(400, "Payment QR already used.")
        if (
            row["qr_id"] not in (None, qr_id)
            or qr.get("type") != "upi_qr"
            or qr.get("usage") != "single_use"
            or qr.get("fixed_amount") is not True
            or qr.get("payment_amount") != row["amount"]
            or payment.get("amount") != row["amount"]
            or payment.get("currency") != "INR"
            or payment.get("status") != "captured"
            or payment.get("captured") is not True
            or type(payment.get("created_at")) is not int
            or payment["created_at"] > row["expires"]
        ):
            raise HTTPException(400, "Payment could not be verified.")
        account = db.execute(
            "SELECT paid_until, qr_paid_until FROM users WHERE id=?", (row["uid"],)
        ).fetchone()
        if not account:
            raise HTTPException(400, "Payment account not found.")
        end = add_months(
            max(int(time.time()), account["paid_until"], account["qr_paid_until"]), PLANS[row["plan"]][1]
        )
        db.execute("UPDATE users SET qr_paid_until=? WHERE id=?", (end, row["uid"]))
        db.execute(
            "UPDATE qr_payments SET status='paid', qr_id=?, payment_id=?, paid_until=? WHERE id=?",
            (qr_id, payment_id, end, attempt_id),
        )
    return {"received": True}
