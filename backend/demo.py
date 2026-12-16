"""Fill a running SecondServe site with demo accounts and fresh donations.

    .venv/bin/python demo.py https://your-backend.onrender.com

Run it shortly before a demo, because donations expire. Running it again adds new donations to
the same accounts. It goes through the public API, so it needs no database access. It asks for
the passwords, or reads DEMO_PASSWORD, ADMIN_EMAIL and ADMIN_PASSWORD from the environment.
"""

import argparse
import io
import os
import sys
import time
from datetime import UTC, datetime, timedelta
from getpass import getpass
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

DONOR, STUDENT, NGO = (
    "demo-donor@example.com",
    "demo-student@example.com",
    "demo-ngo@example.com",
)
# name, description, student portions, NGO portions, hours until the deadline, colour
DONATIONS = [
    ("Veg Pulao", "Rice with peas, carrots and beans. Contains ghee.", 20, 30, 5, "#d9a033"),
    ("Paneer Thali", "Paneer curry, dal, two rotis and rice.", 15, 25, 4, "#c8552d"),
    ("Idli Sambar", "Three idlis with sambar and coconut chutney.", 10, 0, 3, "#efe6cf"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Add demo accounts and donations.")
    parser.add_argument("url", help="address of the backend")
    parser.add_argument("--photos", type=Path, help="folder with JPG photos, used in name order")
    parser.add_argument("--latitude", type=float, default=19.2040)
    parser.add_argument("--longitude", type=float, default=72.8510)
    parser.add_argument("--address", default="Kandivali West, Mumbai")
    args = parser.parse_args()
    photos = sorted(args.photos.glob("*.jp*g")) if args.photos else []
    if args.photos and len(photos) < len(DONATIONS):
        sys.exit(f"Put at least {len(DONATIONS)} JPG photos in {args.photos}.")

    password = os.environ.get("DEMO_PASSWORD") or getpass("Password for the demo accounts: ")
    admin_email = os.environ.get("ADMIN_EMAIL") or input("Admin email: ")
    admin_password = os.environ.get("ADMIN_PASSWORD") or getpass("Admin password: ")

    # A sleeping free server needs about a minute to wake up.
    with httpx.Client(base_url=f"{args.url.rstrip('/')}/api/v1", timeout=120) as api:
        check(api.get("/health"))
        admin = login(api, admin_email, admin_password)
        point = {"latitude": args.latitude, "longitude": args.longitude, "address": args.address}
        donor = ensure_account(
            api,
            password,
            role="DONOR",
            name="Demo Donor",
            email=DONOR,
            organisation_name="Demo College Canteen",
            contact_information="Demo account",
        )
        ensure_account(
            api,
            password,
            role="STUDENT",
            name="Demo Student",
            email=STUDENT,
            college_name="Demo College",
            accepts_no_reselling=True,
            **point,
        )
        ensure_account(
            api,
            password,
            role="NGO",
            name="Demo NGO",
            email=NGO,
            organisation_name="Demo Food Relief",
            registration_number="DEMO-0001",
            authorised_representative="Demo Person",
            **point,
        )
        for profile in check(api.get("/admin/ngos/pending", headers=admin)):
            if profile["user"]["email"] == NGO:
                url = f"/admin/ngos/{profile['id']}/verify"
                check(api.patch(url, headers=admin, json={"status": "VERIFIED"}))

        created = {}
        for index, donation in enumerate(DONATIONS):
            photo = photos[index].read_bytes() if photos else draw_plate(donation[-1])
            created[donate(api, donor, donation, photo, args)] = donation[0]
        publish(api, donor, admin, created)
    print(f"Log in as {DONOR}, {STUDENT} or {NGO} with the demo password.")


def check(response: httpx.Response):
    if response.is_success:
        return response.json()
    try:
        problem = response.json()["error"]
        details = " ".join([problem["message"], *problem.get("fields", {}).values()])
    except (ValueError, KeyError, TypeError):
        details = response.text[:200]
    sys.exit(f"{response.request.method} {response.request.url.path} failed: {details}")


def login(api: httpx.Client, email: str, password: str) -> dict[str, str]:
    tokens = check(api.post("/auth/login", json={"email": email, "password": password}))
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def ensure_account(api: httpx.Client, password: str, **details) -> dict[str, str]:
    response = api.post("/auth/register", json={"password": password, **details})
    if response.status_code != 409:  # 409: created by an earlier run
        check(response)
    return login(api, details["email"], password)


def donate(api: httpx.Client, donor: dict, donation: tuple, photo: bytes, args) -> str:
    name, description, students, ngos, hours, _ = donation
    now = datetime.now(UTC)
    form = {
        "food_name": name,
        "description": description,
        "total_quantity": students + ngos,
        "student_quantity": students,
        "ngo_quantity": ngos,
        "prepared_at": (now - timedelta(hours=1)).isoformat(),
        "pickup_deadline": (now + timedelta(hours=hours)).isoformat(),
        "pickup_address": args.address,
        "pickup_instructions": "Main canteen, ground floor",
        "latitude": args.latitude + 0.004,
        "longitude": args.longitude,
    }
    files = {"photo": ("photo.jpg", photo)}
    return check(api.post("/listings", headers=donor, data=form, files=files))["id"]


def publish(api: httpx.Client, donor: dict, admin: dict, waiting: dict[str, str]) -> None:
    """Wait for the AI check, and approve as the admin what it hands over."""
    give_up = time.monotonic() + 120
    while waiting and time.monotonic() < give_up:
        for listing_id, name in list(waiting.items()):
            listing = check(api.get(f"/listings/{listing_id}", headers=donor))
            if listing["status"] == "PENDING_AI" and listing["ai_approval_status"] == (
                "NEEDS_REVIEW"
            ):
                url = f"/admin/listings/{listing_id}/review"
                listing = check(api.patch(url, headers=admin, json={"status": "APPROVED"}))
            if listing["status"] != "PENDING_AI":
                print(f"{name}: {listing['status']} {listing['ai_rejection_reason'] or ''}")
                del waiting[listing_id]
        if waiting:
            time.sleep(3)
    for name in waiting.values():
        print(f"{name}: still waiting for the AI check")


def draw_plate(colour: str) -> bytes:
    """A simple picture for when no real photos are given."""
    image = Image.new("RGB", (1200, 900), "#6b4a2f")
    draw = ImageDraw.Draw(image)
    draw.ellipse((240, 90, 960, 810), fill="#f4efe4")
    draw.ellipse((345, 195, 855, 705), fill=colour)
    data = io.BytesIO()
    image.save(data, "JPEG", quality=90)
    return data.getvalue()


if __name__ == "__main__":
    main()
