"""Stable photo URLs: database-backed uploads and legacy disk fallback."""
import uuid

from fastapi import APIRouter, Depends, Response
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.db.session import get_db
from app.models import PropertyImage
from app.services.storage import legacy_path

router = APIRouter()


@router.get("/media/properties/{property_id}/{filename}")
def photo(property_id: uuid.UUID, filename: str, db: Session = Depends(get_db)):
    path = f"properties/{property_id}/{filename}"
    image = db.scalars(select(PropertyImage).where(
        PropertyImage.property_id == property_id, PropertyImage.storage_path == path)).first()
    if image is None:
        raise not_found("Image")
    headers = {"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"}
    if image.image_data is not None:
        return Response(content=image.image_data, media_type=image.content_type, headers=headers)
    disk = legacy_path(path)
    if disk is not None:
        return FileResponse(disk, media_type=image.content_type, headers=headers)
    raise not_found("Image")
