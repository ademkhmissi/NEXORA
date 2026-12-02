"""Test setup.

The environment is configured BEFORE the app is imported so that tests always
use a throw-away SQLite database and never touch your real PostgreSQL/Neon one.
No real email is sent: send_email is replaced by a fake that records messages.
"""
import itertools
import os
import tempfile
from pathlib import Path

_tmp_dir = tempfile.mkdtemp(prefix="nexora_tests_")
os.environ["DATABASE_URL"] = "sqlite:///" + Path(_tmp_dir, "test.db").as_posix()
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production-0123456789"
os.environ["FRONTEND_URL"] = "https://nexora-demo.vercel.app"
os.environ["SUPER_ADMIN_EMAIL"] = "owner@nexora.tn"
os.environ["SUPER_ADMIN_PASSWORD"] = "OwnerPass123"
os.environ.pop("RENDER", None)

import pytest  # noqa: E402
from unittest.mock import patch  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import create_super_admin  # noqa: E402
from app.main import app  # noqa: E402

OWNER_EMAIL = os.environ["SUPER_ADMIN_EMAIL"]
OWNER_PASSWORD = os.environ["SUPER_ADMIN_PASSWORD"]
_counter = itertools.count(1)


@pytest.fixture(scope="session")
def client():
    create_super_admin.main()
    return TestClient(app)


@pytest.fixture(scope="session")
def owner_headers(client):
    r = client.post("/login", json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


class Outbox(list):
    """Records every email 'sent'. Set .fail = True to simulate a Brevo error."""
    fail = False


@pytest.fixture(autouse=True)
def outbox():
    box = Outbox()

    def fake_send_email(to, subject, html_content):
        if box.fail:
            raise RuntimeError("Brevo authentication failed.")
        box.append({"to": to, "subject": subject, "html": html_content})
        return {"status": "sent"}

    with patch("app.main.send_email", side_effect=fake_send_email):
        yield box


@pytest.fixture
def school():
    """Unique registration payload for each test."""
    n = next(_counter)
    return {
        "establishment_name": f"Ecole Test {n}",
        "responsible_full_name": "Sami Ben Ali",
        "email": f"director{n}@school{n}.tn",
        "phone": "+21620123456",
        "address": "Sousse",
        "notes": "Test",
    }
