from __future__ import annotations

import math
from typing import Optional, Union

import anyio
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.config import Settings
from app.db.database import get_db
from app.db.models import Claim, ClaimDocument, Document, Product, User
from app.dependencies import get_app_settings
from app.exceptions import AppError
from app.schemas.v2 import DocumentRenameRequest
from app.utils.file_validation import validate_and_inspect_upload
from app.utils.security import compute_sha256, delete_private_file, resolve_private_file, save_private_file

router = APIRouter(prefix="/api/documents", tags=["Document Vault"])


def _serialize_doc(doc: Document, product_name: Optional[str] = None) -> dict:
    return {
        "id": doc.id,
        "product_id": doc.product_id,
        "product_name": product_name,
        "document_type": doc.document_type,
        "display_name": doc.display_name,
        "original_filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "uploaded_at": doc.uploaded_at.isoformat(),
    }


@router.get("")
def list_documents(
    search: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    document_type: Optional[str] = Query(default=None),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Union[list[dict], dict]:
    stmt = select(Document).where(Document.user_id == user.id)
    if product_id:
        stmt = stmt.where(Document.product_id == product_id)
    if document_type:
        stmt = stmt.where(Document.document_type == document_type)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(Document.display_name.ilike(like))

    prod_map = {
        pid: pname
        for pid, pname in db.execute(
            select(Product.id, Product.product_name).where(Product.user_id == user.id)
        ).all()
    }

    if page is not None:
        total_items = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        docs = db.execute(
            stmt.order_by(Document.uploaded_at.desc(), Document.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars().all()
        return {
            "items": [_serialize_doc(d, prod_map.get(d.product_id)) for d in docs],
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        }

    docs = db.execute(stmt.order_by(Document.uploaded_at.desc(), Document.id.desc())).scalars().all()
    return [_serialize_doc(d, prod_map.get(d.product_id)) for d in docs]


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    product_id: Optional[str] = Form(default=None),
    document_type: str = Form(default="other"),
    display_name: Optional[str] = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    if product_id:
        prod = db.execute(select(Product).where(Product.id == product_id, Product.user_id == user.id)).scalar_one_or_none()
        if prod is None:
            raise AppError(404, "PRODUCT_NOT_FOUND", "Selected product does not exist.")

    try:
        raw_bytes = await file.read(settings.max_upload_bytes + 1)
    finally:
        await file.close()

    # Validate & sanitize off the event loop
    validated = await anyio.to_thread.run_sync(
        lambda: validate_and_inspect_upload(
            filename=file.filename,
            declared_content_type=file.content_type,
            data=raw_bytes,
            max_upload_bytes=settings.max_upload_bytes,
        )
    )
    # CRITICAL FIX: persist validated/processed bytes (NOT raw uploaded bytes)
    stored_bytes = validated.raw_bytes
    digest = await anyio.to_thread.run_sync(compute_sha256, stored_bytes)
    ext = validated.output_extension
    storage_id = await anyio.to_thread.run_sync(save_private_file, settings.resolved_upload_dir, stored_bytes, ext)

    doc = Document(
        user_id=user.id,
        product_id=product_id or None,
        document_type=document_type,
        display_name=(display_name or validated.filename).strip()[:220],
        original_filename=validated.filename,
        storage_identifier=storage_id,
        mime_type=validated.mime_type,
        file_size=len(stored_bytes),
        sha256_hash=digest,
    )
    try:
        db.add(doc)
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        delete_private_file(settings.resolved_upload_dir, storage_id)
        raise
    return _serialize_doc(doc)


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    inline: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> FileResponse:
    doc = db.execute(select(Document).where(Document.id == document_id, Document.user_id == user.id)).scalar_one_or_none()
    if doc is None:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document not found.")
    path = resolve_private_file(settings.resolved_upload_dir, doc.storage_identifier)
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=path,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'{disposition}; filename="{doc.original_filename}"'},
    )


@router.patch("/{document_id}")
def rename_document(
    document_id: str,
    payload: DocumentRenameRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    doc = db.execute(select(Document).where(Document.id == document_id, Document.user_id == user.id)).scalar_one_or_none()
    if doc is None:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document not found.")
    doc.display_name = payload.display_name.strip()
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.post("/{document_id}/attach/{claim_id}")
def attach_document_to_claim(
    document_id: str,
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    doc = db.execute(select(Document).where(Document.id == document_id, Document.user_id == user.id)).scalar_one_or_none()
    if doc is None:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document not found.")
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim not found.")
    existing = db.execute(
        select(ClaimDocument).where(ClaimDocument.claim_id == claim.id, ClaimDocument.document_id == doc.id)
    ).scalar_one_or_none()
    if existing is None:
        db.add(ClaimDocument(claim_id=claim.id, document_id=doc.id))
        db.commit()
    return {"attached": True, "document_id": doc.id, "claim_id": claim.id}


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    doc = db.execute(select(Document).where(Document.id == document_id, Document.user_id == user.id)).scalar_one_or_none()
    if doc is None:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document not found.")
    storage_id = doc.storage_identifier
    db.delete(doc)
    db.commit()
    # Only unlink if no remaining document row references this storage identifier
    still_ref = db.execute(
        select(Document.id).where(Document.storage_identifier == storage_id).limit(1)
    ).scalar_one_or_none()
    if still_ref is None:
        delete_private_file(settings.resolved_upload_dir, storage_id)
    return {"deleted": True, "document_id": document_id}
