import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi import HTTPException
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from app import accounts, billing, main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("CLIPSTUDIO_LOCAL_MODE", raising=False)
    monkeypatch.setattr(main, "DATA", tmp_path)
    monkeypatch.setattr(main, "JOBS", {})
    with TestClient(main.app) as client:
        yield client


def user(uid="alice", email="alice@example.com"):
    accounts.register_google({"sub": uid, "email": email, "email_verified": True, "name": uid})
    return {"id": uid, "email": email}


def login(client, uid):
    token = accounts.new_session(uid)
    signer = TimestampSigner(main.secret_file.read_text().strip())
    cookie = signer.sign(base64.b64encode(json.dumps({"token": token}).encode())).decode()
    client.cookies.set("session", cookie)


def test_google_only_fail_closed_and_verified_owner(client, monkeypatch):
    # Old VS Code environment files must no longer bypass Google.
    monkeypatch.setenv("CLIPSTUDIO_LOCAL_MODE", "1")
    assert client.get("/api/jobs").status_code == 401
    assert client.put("/api/uploads/stream", content=b"invalid").status_code == 401
    assert client.post("/api/jobs", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}).status_code == 401
    assert client.post("/api/uploads", files={"file": ("video.mp4", b"test")}).status_code == 401
    assert client.post("/api/downloads", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 401
    assert client.get("/api/downloads").status_code == 401
    assert client.get("/api/me").json() is None
    with pytest.raises(HTTPException):
        accounts.register_google({"sub": "fake", "email": accounts.OWNER_EMAIL, "email_verified": False})
    user("owner", accounts.OWNER_EMAIL)
    login(client, "owner")
    assert client.get("/api/me").json()["owner"] is True
    assert client.get("/api/me").json()["unlimited"] is True


def test_google_sign_in_creates_account_once_and_establishes_session(client, monkeypatch):
    class Google:
        async def authorize_redirect(self, request, callback):
            assert callback == "http://127.0.0.1:8000/auth/callback"
            return RedirectResponse("https://accounts.google.com/", status_code=302)

        async def authorize_access_token(self, request):
            return {"userinfo": {"sub": "google-user", "email": "tester@example.com", "email_verified": True}}

    monkeypatch.setenv("PUBLIC_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "synthetic")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "synthetic")
    monkeypatch.setattr(main.OAUTH, "google", Google())
    assert client.get("/auth/google", follow_redirects=False).status_code == 302
    for _ in range(2):
        assert client.get("/auth/callback", follow_redirects=False).status_code == 303
        assert client.get("/api/me").json()["id"] == "google-user"
        assert client.get("/api/jobs").status_code == 200
        assert client.get("/api/downloads").status_code == 200
        assert client.post("/api/logout").status_code == 200
        assert client.get("/api/downloads").status_code == 401
    with accounts.database() as db:
        assert db.execute("SELECT count(*) FROM users WHERE id='google-user'").fetchone()[0] == 1


def test_account_and_auth_responses_are_never_cached(client):
    for path in ("/api/config", "/api/me", "/api/jobs", "/auth/google"):
        response = client.get(path, follow_redirects=False)
        assert response.headers["cache-control"] == "private, no-store"
        assert response.headers["vercel-cdn-cache-control"] == "no-store"
    user()
    login(client, "alice")
    response = client.get("/api/jobs")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["cdn-cache-control"] == "no-store"


def test_ordinary_account_can_create_again_after_old_trial_and_completed_job(client, monkeypatch):
    alice = user()
    login(client, "alice")
    job = main.new_job("First", main.Options(), alice)
    main.save(job["id"], status="completed")
    # An account migrating from the old paywall may have a completed or reserved usage row.
    with accounts.database() as db:
        db.execute("CREATE TABLE usage (job TEXT PRIMARY KEY, uid TEXT, state TEXT)")
        db.execute("INSERT INTO usage VALUES (?, 'alice', 'completed')", (job["id"],))
    monkeypatch.setattr(main.EXECUTOR, "submit", lambda *a, **k: None)
    assert client.post("/api/jobs", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 202
    assert client.put("/api/uploads/stream", content=b"sample").status_code == 202
    me = client.get("/api/me").json()
    assert me["unlimited"] is True and not me["has_subscription"]


def test_project_and_export_isolation_and_csrf(client):
    alice = user()
    job = main.new_job("Private", main.Options(), alice)
    user("bob", "bob@example.com")
    login(client, "bob")
    assert client.get("/api/jobs").json() == []
    assert client.get(f"/api/jobs/{job['id']}").status_code == 404
    assert client.get(f"/api/jobs/{job['id']}/files/clip-01.mp4").status_code == 404
    assert client.delete(f"/api/jobs/{job['id']}").status_code == 404
    assert client.post("/api/logout", headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/jobs").status_code == 401


def test_stream_upload_without_multipart_spooling(client, monkeypatch):
    alice = user()
    login(client, "alice")
    monkeypatch.setattr(main.pipeline, "MAX_BYTES", 0)
    monkeypatch.setattr(main.EXECUTOR, "submit", lambda *a, **k: None)
    response = client.put(
        "/api/uploads/stream?speed=fast&resolution=720",
        content=b"video-data",
        headers={"x-file-name": "my%20video.mp4"},
    )
    assert response.status_code == 202
    job = response.json()
    assert job["owner_id"] == alice["id"]
    assert job["options"]["resolution"] == 720
    assert (main.DATA / job["id"] / "upload.mp4").read_bytes() == b"video-data"


def signed(event):
    body = json.dumps(event).encode()
    timestamp = str(int(time.time()))
    digest = hmac.new(b"webhook-test", timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return body, {"stripe-signature": f"t={timestamp},v1={digest}"}


def test_subscription_requires_signed_server_event_and_replay_is_safe(client, monkeypatch):
    user()
    login(client, "alice")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "webhook-test")
    future = int(time.time()) + 3600
    sub = {
        "id": "sub_test",
        "status": "active",
        "customer": "cus_test",
        "metadata": {"uid": "alice"},
        "items": {"data": [{"current_period_end": future}]},
    }
    calls = []

    async def stripe(*args, **kwargs):
        calls.append(args)
        return sub

    monkeypatch.setattr(billing, "stripe", stripe)
    event = {"id": "evt_test", "type": "invoice.paid", "data": {"object": {"subscription": "sub_test"}}}
    body, headers = signed(event)
    assert client.post("/api/billing/webhook", content=body).status_code == 400
    assert client.get("/api/me").json()["has_subscription"] is False
    assert client.post("/api/billing/webhook", content=body, headers=headers).status_code == 200
    assert client.get("/api/me").json()["has_subscription"] is True
    assert client.post("/api/billing/webhook", content=body, headers=headers).status_code == 200
    assert len(calls) == 1
    sub["status"] = "canceled"
    event.update(id="evt_cancel", type="customer.subscription.deleted", data={"object": {"id": "sub_test"}})
    body, headers = signed(event)
    assert client.post("/api/billing/webhook", content=body, headers=headers).status_code == 200
    with accounts.database() as db:
        assert db.execute("SELECT paid_until FROM users WHERE id='alice'").fetchone()[0] == 0
    assert client.get("/api/me").json()["unlimited"] is True


def test_stream_upload_limit_and_cleanup(client, monkeypatch):
    user()
    login(client, "alice")
    monkeypatch.setattr(main.pipeline, "MAX_BYTES", 4)
    response = client.put("/api/uploads/stream", content=b"12345", headers={"x-file-name": "large.mp4"})
    assert response.status_code == 413
    assert not list(main.DATA.glob("*/upload.mp4"))


def test_new_purchases_are_closed_even_with_provider_credentials(client, monkeypatch):
    user()
    login(client, "alice")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "synthetic")
    monkeypatch.setenv("RAZORPAY_KEY_ID", "synthetic")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "synthetic")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "synthetic")
    config = client.get("/api/config").json()
    assert "plans" not in config and "payments_ready" not in config
    for path in ("/api/billing/checkout", "/api/billing/qr"):
        assert client.post(path, json={"plan": "monthly"}).status_code == 410


def test_download_queue_and_files_are_private_and_separate_from_clip_projects(client, monkeypatch):
    user()
    login(client, "alice")
    monkeypatch.setattr(main.EXECUTOR, "submit", lambda *a, **k: None)

    def fetch(url, folder, progress):
        assert url == "https://www.instagram.com/reel/Abc_123/"
        progress(70, "Fetching the video…")
        (folder / main.shorts.FILENAME).write_bytes(b"fixture")
        return "Public Reel"

    monkeypatch.setattr(main.shorts, "fetch", fetch)
    payload = {"url": "https://instagram.com/reel/Abc_123/?igsh=tracking"}
    assert client.post("/api/downloads", json={"url": "https://example.com/reel/Abc_123/"}).status_code == 422
    assert client.post("/api/downloads", json=payload, headers={"Origin": "https://other.example"}).status_code == 403
    job = client.post("/api/downloads", json=payload).json()
    download = f"/api/downloads/{job['id']}"
    assert client.get(download + "/file").status_code == 404
    assert client.delete(download).status_code == 409
    main.process_download(job["id"], "https://www.instagram.com/reel/Abc_123/")
    assert client.get("/api/jobs").json() == []
    assert client.get(f"/api/jobs/{job['id']}").status_code == 404
    assert client.get("/api/downloads").json()[0]["title"] == "Public Reel"
    response = client.get(download + "/file")
    assert response.content == b"fixture"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["cache-control"] == "private, no-store"

    user("bob", "bob@example.com")
    login(client, "bob")
    assert client.get("/api/downloads").json() == []
    assert client.get(download + "/file").status_code == 404
    assert client.delete(download).status_code == 404
    login(client, "alice")
    assert client.delete(download).status_code == 204
    assert not (main.DATA / job["id"]).exists()
