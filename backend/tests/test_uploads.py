import io
import uuid
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import PropertyImage
from tests.conftest import create_listing


def image_bytes(fmt="PNG", size=(32, 24), **options):
    out = io.BytesIO()
    Image.new("RGB", size, "green").save(out, format=fmt, **options)
    return out.getvalue()


PNG = image_bytes()


def _upload(client, pid, headers, data, name="photo.png", ctype="image/png"):
    return client.post(f"/api/v1/properties/{pid}/images", headers=headers,
                       files={"file": (name, io.BytesIO(data), ctype)})


def test_image_upload_and_serving(client, seller_h, admin_h):
    p = create_listing(client, seller_h, approve_with=admin_h)
    r = _upload(client, p["id"], seller_h, PNG)
    assert r.status_code == 201, r.text
    url = r.json()["url"]
    assert url.startswith("/media/properties/") and url.endswith(".png") and "photo" not in url
    served = client.get(url)
    assert served.status_code == 200 and served.headers["content-type"] == "image/png"
    with Image.open(io.BytesIO(served.content)) as image:
        image.load()
        assert image.size == (32, 24)
    with SessionLocal() as db:
        stored = db.get(PropertyImage, r.json()["id"])
        assert stored.image_data == served.content
        assert not (Path(get_settings().storage_dir) / stored.storage_path).exists()
    detail = client.get(f"/api/v1/properties/{p['id']}").json()
    assert detail["cover_image_url"] == url and len(detail["images"]) == 1


def test_upload_rejects_spoofed_type_and_other_users(client, seller_h, seller_b_h, admin_h):
    p = create_listing(client, seller_h, approve_with=admin_h)
    r = _upload(client, p["id"], seller_h, b"<?php echo 'x'; ?>", name="evil.jpg", ctype="image/jpeg")
    assert r.status_code == 415
    assert _upload(client, p["id"], seller_b_h, PNG).status_code == 403
    assert _upload(client, p["id"], {}, PNG).status_code == 401


def test_upload_size_and_count_limits(client, seller_h, admin_h, monkeypatch):
    p = create_listing(client, seller_h, approve_with=admin_h)
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    big = b"\x89PNG\r\n\x1a\n" + b"\x00" * (1024 * 1024 + 10)
    assert _upload(client, p["id"], seller_h, big).status_code == 413
    monkeypatch.setattr(get_settings(), "max_images_per_property", 2)
    assert _upload(client, p["id"], seller_h, PNG).status_code == 201
    assert _upload(client, p["id"], seller_h, PNG).status_code == 201
    assert _upload(client, p["id"], seller_h, PNG).status_code == 409


def test_admin_can_manage_another_owners_pending_photos(client, seller_h, admin_h):
    p = create_listing(client, seller_h)
    r = _upload(client, p["id"], admin_h, PNG)
    assert r.status_code == 201, r.text
    image = r.json()
    assert client.delete(f"/api/v1/properties/{p['id']}/images/{image['id']}", headers=admin_h).status_code == 204
    assert client.get(image["url"]).status_code == 404
    assert client.get(f"/api/v1/properties/{p['id']}", headers=seller_h).json()["images"] == []


def test_other_users_cannot_delete_photos(client, seller_h, seller_b_h, buyer_h, admin_h):
    p = create_listing(client, seller_h, approve_with=admin_h)
    r = _upload(client, p["id"], seller_h, PNG).json()
    url = f"/api/v1/properties/{p['id']}/images/{r['id']}"
    for headers in (seller_b_h, buyer_h):
        assert client.delete(url, headers=headers).status_code == 403
    assert client.delete(url).status_code == 401
    assert client.get(r["url"]).status_code == 200


@pytest.mark.parametrize("data", [b"", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64, PNG[:40]])
def test_upload_rejects_empty_and_corrupt_images(client, seller_h, data):
    p = create_listing(client, seller_h)
    assert _upload(client, p["id"], seller_h, data).status_code in (415, 422)
    with SessionLocal() as db:
        assert db.scalar(select(PropertyImage.id).where(PropertyImage.property_id == uuid.UUID(p['id']))) is None


def test_normalizes_exif_orientation_dimensions_and_metadata(client, seller_h):
    p = create_listing(client, seller_h)
    exif = Image.Exif()
    exif[274] = 6  # rotate 90 degrees clockwise
    exif[315] = "Private owner metadata"
    data = image_bytes("JPEG", (3000, 1000), exif=exif)
    r = _upload(client, p["id"], seller_h, data, name="portrait.jpg", ctype="image/jpeg")
    assert r.status_code == 201, r.text
    with Image.open(io.BytesIO(client.get(r.json()["url"]).content)) as image:
        assert image.size == (800, 2400)
        assert not image.getexif()


def test_rejects_oversized_dimensions(client, seller_h, monkeypatch):
    from app.services import storage
    p = create_listing(client, seller_h)
    monkeypatch.setattr(storage, "MAX_PIXELS", 500)
    assert _upload(client, p["id"], seller_h, PNG).status_code == 413


def test_archived_photos_cannot_be_changed(client, seller_h, admin_h):
    p = create_listing(client, seller_h)
    image = _upload(client, p["id"], seller_h, PNG).json()
    assert client.delete(f"/api/v1/properties/{p['id']}", headers=seller_h).status_code == 204
    for headers in (seller_h, admin_h):
        assert _upload(client, p["id"], headers, PNG).status_code == 409
        assert client.delete(f"/api/v1/properties/{p['id']}/images/{image['id']}", headers=headers).status_code == 409


def test_legacy_disk_photos_still_serve(client, seller_h):
    p = create_listing(client, seller_h)
    image = _upload(client, p["id"], seller_h, PNG).json()
    with SessionLocal() as db:
        stored = db.get(PropertyImage, image["id"])
        path = Path(get_settings().storage_dir) / stored.storage_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(stored.image_data)
        stored.image_data = None
        db.commit()
    assert client.get(image["url"]).status_code == 200
    assert client.delete(f"/api/v1/properties/{p['id']}/images/{image['id']}", headers=seller_h).status_code == 204
    assert not path.exists()


def test_media_only_serves_registered_images(client, seller_h):
    p = create_listing(client, seller_h)
    path = Path(get_settings().storage_dir) / f"properties/{p['id']}/unregistered.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(PNG)
    assert client.get(f"/media/properties/{p['id']}/unregistered.png").status_code == 404
