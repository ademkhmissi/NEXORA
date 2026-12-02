import re
from datetime import datetime, timedelta, timezone

from app import models
from app.database import SessionLocal

PASSWORD = "Newpass123"


def get_token(html):
    return re.search(r'token=([^"&<\s]+)"', html).group(1)


def submit(client, school):
    r = client.post("/register-school", json=school)
    assert r.status_code in (200, 201), r.text
    return r.json()["request_id"]


def accept(client, headers, request_id):
    return client.post(f"/super-admin/registration-requests/{request_id}/accept", headers=headers)


def set_password(client, token, password=PASSWORD):
    return client.post(
        "/set-new-password",
        json={"token": token, "new_password": password, "confirm_password": password},
    )


def accepted_school(client, headers, outbox, school):
    rid = submit(client, school)
    r = accept(client, headers, rid)
    assert r.status_code == 200 and r.json()["email_sent"] is True
    return rid, get_token(outbox[-1]["html"])


# 1 ------------------------------------------------------------------
def test_01_successful_registration(client, school):
    r = client.post("/register-school", json=school)
    assert r.status_code in (200, 201)
    assert r.json()["status"] == "pending"


# 2 ------------------------------------------------------------------
def test_02_duplicate_email_refused(client, school):
    submit(client, school)
    again = {**school, "establishment_name": school["establishment_name"] + " bis"}
    assert client.post("/register-school", json=again).status_code == 409
    taken = {**school, "email": "owner@nexora.tn", "establishment_name": "Autre ecole"}
    assert client.post("/register-school", json=taken).status_code == 409


# 3 ------------------------------------------------------------------
def test_03_super_admin_is_notified(client, outbox, school):
    submit(client, school)
    mail = outbox[-1]
    assert mail["to"] == "owner@nexora.tn"
    for expected in (school["establishment_name"], school["responsible_full_name"],
                     school["email"], school["phone"]):
        assert expected in mail["html"]
    assert re.search(r"\d{2}/\d{2}/\d{4}", mail["html"])            # date
    assert 'href="https://nexora-demo.vercel.app"' in mail["html"]  # link to the site


# 4 ------------------------------------------------------------------
def test_04_super_admin_lists_requests(client, owner_headers, school):
    rid = submit(client, school)
    r = client.get("/super-admin/registration-requests", headers=owner_headers)
    assert r.status_code == 200
    row = next(x for x in r.json() if x["id"] == rid)
    assert row["status"] == "pending"
    assert client.get("/super-admin/registration-requests").status_code in (401, 403)


# 5 ------------------------------------------------------------------
def test_05_accept_creates_school_and_inactive_admin(client, owner_headers, school):
    rid = submit(client, school)
    assert accept(client, owner_headers, rid).status_code == 200
    db = SessionLocal()
    try:
        user = db.query(models.User).filter(models.User.email == school["email"]).one()
        assert user.role == "admin" and user.is_active is False
        assert db.query(models.Establishment).filter(
            models.Establishment.name == school["establishment_name"]).count() == 1
    finally:
        db.close()
    assert accept(client, owner_headers, rid).status_code == 409   # cannot accept twice


# 6 ------------------------------------------------------------------
def test_06_acceptance_email_content(client, owner_headers, outbox, school):
    rid = submit(client, school)
    r = accept(client, owner_headers, rid)
    assert r.json()["email_sent"] is True
    mail = outbox[-1]
    assert mail["to"] == school["email"]
    assert mail["subject"] == "Votre inscription à NEXORA a été acceptée !"
    html = mail["html"]
    assert school["establishment_name"] in html
    assert "Félicitations" in html
    assert "Définir mon mot de passe" in html
    assert "30 minutes" in html
    assert "max-width:600px" in html and 'name="viewport"' in html   # responsive
    assert "/set-new-password?token=" in html


# 7, 8, 9 -------------------------------------------------------------
def test_07_08_09_set_password_then_login(client, owner_headers, outbox, school):
    _, token = accepted_school(client, owner_headers, outbox, school)
    assert set_password(client, token).status_code == 200
    r = client.post("/login", json={"email": school["email"], "password": PASSWORD})
    assert r.status_code == 200 and "access_token" in r.json()


# 10 -----------------------------------------------------------------
def test_10_login_refused_before_activation(client, owner_headers, outbox, school):
    accepted_school(client, owner_headers, outbox, school)
    r = client.post("/login", json={"email": school["email"], "password": PASSWORD})
    assert r.status_code == 403


# 11 -----------------------------------------------------------------
def test_11_expired_token_refused(client, owner_headers, outbox, school):
    _, token = accepted_school(client, owner_headers, outbox, school)
    db = SessionLocal()
    try:
        row = db.query(models.PasswordSetupToken).order_by(models.PasswordSetupToken.id.desc()).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
    r = set_password(client, token)
    assert r.status_code == 400 and "expired" in r.json()["detail"].lower()


# 12 -----------------------------------------------------------------
def test_12_used_token_cannot_be_reused(client, owner_headers, outbox, school):
    _, token = accepted_school(client, owner_headers, outbox, school)
    assert set_password(client, token).status_code == 200
    assert set_password(client, token, "Another12345").status_code == 400


# 13 -----------------------------------------------------------------
def test_13_reject_sends_reason_and_creates_no_account(client, owner_headers, outbox, school):
    rid = submit(client, school)
    r = client.post(f"/super-admin/registration-requests/{rid}/reject",
                    headers=owner_headers, json={"reason": "Dossier incomplet"})
    assert r.status_code == 200 and r.json()["email_sent"] is True
    mail = outbox[-1]
    assert mail["to"] == school["email"] and "Dossier incomplet" in mail["html"]
    db = SessionLocal()
    try:
        assert db.query(models.User).filter(models.User.email == school["email"]).count() == 0
    finally:
        db.close()
    assert client.post("/login", json={"email": school["email"], "password": PASSWORD}).status_code in (401, 403)


# 14 -----------------------------------------------------------------
def test_14_only_super_admin_can_decide(client, owner_headers, outbox, school):
    _, token = accepted_school(client, owner_headers, outbox, school)
    set_password(client, token)
    admin = client.post("/login", json={"email": school["email"], "password": PASSWORD}).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin}"}
    rid = submit(client, {**school, "email": "other." + school["email"],
                          "establishment_name": school["establishment_name"] + " B"})
    assert accept(client, admin_headers, rid).status_code == 403
    assert client.post(f"/super-admin/registration-requests/{rid}/reject",
                       headers=admin_headers, json={}).status_code == 403
    assert client.post(f"/super-admin/registration-requests/{rid}/accept").status_code in (401, 403)


# Extra: security + failure handling --------------------------------------
def test_token_is_stored_hashed(client, owner_headers, outbox, school):
    _, token = accepted_school(client, owner_headers, outbox, school)
    db = SessionLocal()
    try:
        hashes = [t.token_hash for t in db.query(models.PasswordSetupToken).all()]
    finally:
        db.close()
    assert token not in hashes and all(token not in h for h in hashes)


def test_email_failure_is_reported_not_hidden(client, owner_headers, outbox, school):
    rid = submit(client, school)
    outbox.fail = True
    r = accept(client, owner_headers, rid)
    assert r.status_code == 200 and r.json()["email_sent"] is False


def test_resend_activation_replaces_old_link(client, owner_headers, outbox, school):
    rid, old_token = accepted_school(client, owner_headers, outbox, school)
    r = client.post(f"/super-admin/registration-requests/{rid}/resend-activation", headers=owner_headers)
    assert r.status_code == 200 and r.json()["email_sent"] is True
    assert outbox[-1]["to"] == school["email"]
    new_token = get_token(outbox[-1]["html"])
    assert set_password(client, old_token).status_code == 400
    assert set_password(client, new_token).status_code == 200
    again = client.post(f"/super-admin/registration-requests/{rid}/resend-activation", headers=owner_headers)
    assert again.status_code == 409            # already activated
