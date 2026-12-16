from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.config import get_settings
from app.core.security import TokenType, create_token
from app.main import app
from app.models import DonorProfile, NGOProfile, StudentProfile, User
from app.models.enums import AccountStatus, UserRole
from app.services.seed import ensure_admin

AUTH = "/api/v1/auth"
PASSWORD = "correct-horse-battery"
LOCATION = {"latitude": 19.2, "longitude": 72.85, "address": "Kandivali West, Mumbai"}
COMMON = {"name": "Asha", "password": PASSWORD}

DONOR = COMMON | {
    "role": "DONOR",
    "email": "donor@example.com",
    "organisation_name": "KES College Canteen",
    "contact_information": "022 0000 0000",
}
STUDENT = (
    COMMON
    | LOCATION
    | {
        "role": "STUDENT",
        "email": "student@example.com",
        "college_name": "KES College",
        "accepts_no_reselling": True,
    }
)
NGO = (
    COMMON
    | LOCATION
    | {
        "role": "NGO",
        "email": "ngo@example.com",
        "organisation_name": "Food For All",
        "registration_number": "MH/2020/1234",
        "authorised_representative": "Ravi",
    }
)

# Routes that exist only in the tests, one for each role.
guarded = APIRouter(prefix="/test-guard")
for _role in UserRole:
    guarded.add_api_route(
        f"/{_role.value}", lambda: {"ok": True}, dependencies=[Depends(require_role(_role))]
    )
app.include_router(guarded)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client: TestClient, data: dict) -> dict:
    response = client.post(f"{AUTH}/register", json=data)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize(
    ("data", "profile_model", "profile_key"),
    [
        (DONOR, DonorProfile, "donor_profile"),
        (STUDENT, StudentProfile, "student_profile"),
        (NGO, NGOProfile, "ngo_profile"),
    ],
)
def test_registration_creates_user_and_profile(
    client: TestClient, db: Session, data: dict, profile_model: type, profile_key: str
) -> None:
    body = register(client, data)
    user = db.scalars(select(User).where(User.email == data["email"])).one()
    assert user.role.value == data["role"]
    assert user.password_hash.startswith("$argon2")
    assert db.scalar(select(func.count()).select_from(profile_model)) == 1
    profiles = {key for key in body["user"] if key.endswith("_profile") and body["user"][key]}
    assert profiles == {profile_key}
    assert "password" not in str(body)


def test_ngo_starts_unverified_even_if_it_claims_otherwise(client: TestClient) -> None:
    response = client.post(f"{AUTH}/register", json=NGO | {"verification_status": "VERIFIED"})
    assert response.status_code == 422
    body = register(client, NGO)
    assert body["user"]["ngo_profile"]["verification_status"] == "PENDING"


def test_admin_cannot_register(client: TestClient, db: Session) -> None:
    response = client.post(f"{AUTH}/register", json=DONOR | {"role": "ADMIN"})
    assert response.status_code == 422
    assert db.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    ("data", "field"),
    [
        (DONOR | {"password": "short"}, "password"),
        (DONOR | {"email": "nope"}, "email"),
        (DONOR | {"organisation_name": "   "}, "organisation_name"),
        (STUDENT | {"accepts_no_reselling": False}, "accepts_no_reselling"),
        (STUDENT | {"latitude": 120}, "latitude"),
        (NGO | {"registration_number": ""}, "registration_number"),
    ],
)
def test_invalid_registration_names_the_field(client: TestClient, data: dict, field: str) -> None:
    response = client.post(f"{AUTH}/register", json=data)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]
    assert data["password"] not in response.text


def test_duplicate_email_is_rejected_whatever_its_case(client: TestClient, db: Session) -> None:
    register(client, DONOR)
    response = client.post(f"{AUTH}/register", json=STUDENT | {"email": "DONOR@example.com"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"
    assert db.scalar(select(func.count()).select_from(StudentProfile)) == 0


def test_login_and_me(client: TestClient) -> None:
    register(client, STUDENT)
    login = client.post(
        f"{AUTH}/login", json={"email": "Student@Example.com", "password": PASSWORD}
    )
    assert login.status_code == 200
    me = client.get(f"{AUTH}/me", headers=bearer(login.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["student_profile"]["college_name"] == "KES College"


def test_login_failures_do_not_reveal_whether_the_email_exists(client: TestClient) -> None:
    register(client, DONOR)
    wrong = client.post(f"{AUTH}/login", json={"email": DONOR["email"], "password": "wrong-one"})
    unknown = client.post(f"{AUTH}/login", json={"email": "x@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_refresh_issues_working_tokens(client: TestClient) -> None:
    body = register(client, DONOR)
    response = client.post(f"{AUTH}/refresh", json={"refresh_token": body["refresh_token"]})
    assert response.status_code == 200
    me = client.get(f"{AUTH}/me", headers=bearer(response.json()["access_token"]))
    assert me.status_code == 200


def test_token_types_are_not_interchangeable(client: TestClient) -> None:
    body = register(client, DONOR)
    as_access = client.get(f"{AUTH}/me", headers=bearer(body["refresh_token"]))
    as_refresh = client.post(f"{AUTH}/refresh", json={"refresh_token": body["access_token"]})
    assert as_access.status_code == as_refresh.status_code == 401


def test_missing_expired_and_forged_tokens_are_rejected(client: TestClient) -> None:
    user_id = register(client, DONOR)["user"]["id"]
    claims = {"sub": user_id, "role": "DONOR", "type": "access"}
    secret = get_settings().jwt_secret.get_secret_value()
    past = datetime.now(UTC) - timedelta(minutes=1)
    future = datetime.now(UTC) + timedelta(hours=1)
    expired = jwt.encode(claims | {"exp": past}, secret, "HS256")
    forged = jwt.encode(claims | {"exp": future}, "another-secret-of-sufficient-length!", "HS256")
    unsigned = jwt.encode(claims | {"exp": future}, None, "none")

    assert client.get(f"{AUTH}/me").status_code == 401
    for token in (expired, forged, unsigned, "garbage"):
        assert client.get(f"{AUTH}/me", headers=bearer(token)).status_code == 401


def test_each_role_reaches_only_its_own_routes(client: TestClient, db: Session) -> None:
    tokens = {
        data["role"]: register(client, data)["access_token"] for data in (DONOR, STUDENT, NGO)
    }
    ensure_admin(db, "admin@example.com", PASSWORD)
    login = client.post(f"{AUTH}/login", json={"email": "admin@example.com", "password": PASSWORD})
    tokens["ADMIN"] = login.json()["access_token"]
    for holder, token in tokens.items():
        for role in UserRole:
            response = client.get(f"/test-guard/{role.value}", headers=bearer(token))
            assert response.status_code == (200 if role.value == holder else 403)


def test_role_claim_in_token_is_ignored(client: TestClient, db: Session) -> None:
    """Even a correctly signed token cannot raise the role stored on the user row."""
    body = register(client, STUDENT)
    user = db.scalars(select(User).where(User.email == STUDENT["email"])).one()
    token = create_token(user.id, UserRole.ADMIN, TokenType.ACCESS)
    assert client.get("/test-guard/ADMIN", headers=bearer(token)).status_code == 403
    assert client.get("/test-guard/STUDENT", headers=bearer(token)).status_code == 200

    user.role = UserRole.DONOR
    db.commit()
    old_token = bearer(body["access_token"])
    assert client.get("/test-guard/STUDENT", headers=old_token).status_code == 403


def test_suspension_takes_effect_immediately(client: TestClient, db: Session) -> None:
    body = register(client, DONOR)
    user = db.scalars(select(User)).one()
    user.account_status = AccountStatus.SUSPENDED
    db.commit()
    responses = [
        client.get(f"{AUTH}/me", headers=bearer(body["access_token"])),
        client.post(f"{AUTH}/refresh", json={"refresh_token": body["refresh_token"]}),
        client.post(f"{AUTH}/login", json={"email": DONOR["email"], "password": PASSWORD}),
    ]
    for response in responses:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "account_suspended"


def test_admin_seed_is_idempotent(db: Session) -> None:
    assert ensure_admin(db, "Admin@example.com", PASSWORD) is True
    assert ensure_admin(db, "admin@example.com", "a-different-password") is False
    assert db.scalars(select(User)).one().role is UserRole.ADMIN


def test_admin_seed_never_promotes_an_existing_user(client: TestClient, db: Session) -> None:
    register(client, DONOR)
    with pytest.raises(ValueError, match="not an admin"):
        ensure_admin(db, DONOR["email"], PASSWORD)


def test_unknown_route_uses_the_same_error_shape(client: TestClient) -> None:
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert set(response.json()["error"]) == {"code", "message", "fields"}
