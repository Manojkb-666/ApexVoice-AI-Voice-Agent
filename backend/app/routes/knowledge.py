import json
import csv
import io
import datetime
import hashlib
import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from pydantic import BaseModel, ConfigDict
from backend.app.database import get_db
from backend.app.models.knowledge import KnowledgeRecord
from backend.app.security import verify_dashboard_auth, check_rate_limit

logger = logging.getLogger("voice_agent.knowledge")
router = APIRouter(dependencies=[Depends(verify_dashboard_auth), Depends(check_rate_limit)])


class KBRecordCreate(BaseModel):
    category: str
    name: str
    description: Optional[str] = None
    location: Optional[str] = None
    area: Optional[str] = None
    price_info: Optional[str] = None
    availability: Optional[str] = None
    website: Optional[str] = None
    booking_url: Optional[str] = None
    contact: Optional[str] = None
    source_url: Optional[str] = None
    verification_status: str = "NEEDS_REVIEW"
    cuisine_type: Optional[str] = None
    star_rating: Optional[str] = None
    language: Optional[str] = None
    extra_json: Optional[str] = "{}"


class KBRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: str
    category: str
    name: str
    description: Optional[str] = None
    location: Optional[str] = None
    area: Optional[str] = None
    price_info: Optional[str] = None
    availability: Optional[str] = None
    website: Optional[str] = None
    booking_url: Optional[str] = None
    contact: Optional[str] = None
    source_url: Optional[str] = None
    verification_status: str
    cuisine_type: Optional[str] = None
    star_rating: Optional[str] = None
    language: Optional[str] = None
    created_at: Optional[datetime.datetime] = None
    updated_at: Optional[datetime.datetime] = None


@router.get("/kb/records", response_model=List[KBRecordResponse])
def list_kb_records(
    db: Session = Depends(get_db),
    category: Optional[str] = Query(None),
    area: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0)
):
    q = db.query(KnowledgeRecord)
    if category:
        q = q.filter(KnowledgeRecord.category == category)
    if area:
        q = q.filter(KnowledgeRecord.area.ilike(f"%{area}%"))
    if verification_status:
        q = q.filter(KnowledgeRecord.verification_status == verification_status)
    if search:
        s = f"%{search}%"
        q = q.filter(
            (KnowledgeRecord.name.ilike(s)) |
            (KnowledgeRecord.description.ilike(s)) |
            (KnowledgeRecord.location.ilike(s)) |
            (KnowledgeRecord.area.ilike(s))
        )
    return q.order_by(desc(KnowledgeRecord.updated_at)).offset(offset).limit(limit).all()


@router.get("/kb/records/{record_id}")
def get_kb_record(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(KnowledgeRecord).filter(KnowledgeRecord.record_id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    return rec


@router.post("/kb/records", response_model=KBRecordResponse)
def create_kb_record(payload: KBRecordCreate, db: Session = Depends(get_db)):
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
    rid = f"KB-{payload.category.upper()[:4]}-{hashlib.md5((payload.name + ts).encode()).hexdigest()[:8]}"
    rec = KnowledgeRecord(
        record_id=rid,
        category=payload.category,
        name=payload.name,
        description=payload.description,
        location=payload.location,
        area=payload.area,
        price_info=payload.price_info,
        availability=payload.availability,
        website=payload.website,
        booking_url=payload.booking_url,
        contact=payload.contact,
        source_url=payload.source_url,
        verification_status=payload.verification_status,
        cuisine_type=payload.cuisine_type,
        star_rating=payload.star_rating,
        language=payload.language,
        extra_json=payload.extra_json or "{}"
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.put("/kb/records/{record_id}", response_model=KBRecordResponse)
def update_kb_record(record_id: str, payload: KBRecordCreate, db: Session = Depends(get_db)):
    rec = db.query(KnowledgeRecord).filter(KnowledgeRecord.record_id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    for field in ["category", "name", "description", "location", "area", "price_info",
                   "availability", "website", "booking_url", "contact", "source_url",
                   "verification_status", "cuisine_type", "star_rating", "language", "extra_json"]:
        setattr(rec, field, getattr(payload, field))
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/kb/records/{record_id}")
def delete_kb_record(record_id: str, confirm: bool = Query(False), db: Session = Depends(get_db)):
    rec = db.query(KnowledgeRecord).filter(KnowledgeRecord.record_id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    if not confirm:
        return {"status": "confirmation_required", "message": f"Add ?confirm=true to delete '{rec.name}'"}
    db.delete(rec)
    db.commit()
    return {"status": "deleted", "record_id": record_id}


@router.post("/kb/import")
async def import_kb_records(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    text = content.decode("utf-8")
    imported = 0
    errors = []

    if file.filename and file.filename.endswith(".json"):
        try:
            records = json.loads(text)
            if isinstance(records, dict):
                records = [records]
            for rec_data in records:
                try:
                    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    name = rec_data.get("name", "Unknown")
                    rid = f"KB-IMP-{hashlib.md5((name + ts + str(imported)).encode()).hexdigest()[:8]}"
                    rec = KnowledgeRecord(
                        record_id=rid,
                        category=rec_data.get("category", "general"),
                        name=name,
                        description=rec_data.get("description"),
                        location=rec_data.get("location"),
                        area=rec_data.get("area"),
                        price_info=rec_data.get("price_info"),
                        website=rec_data.get("website"),
                        booking_url=rec_data.get("booking_url"),
                        contact=rec_data.get("contact"),
                        source_url=rec_data.get("source_url"),
                        verification_status=rec_data.get("verification_status", "NEEDS_REVIEW"),
                        cuisine_type=rec_data.get("cuisine_type"),
                        star_rating=rec_data.get("star_rating"),
                        language=rec_data.get("language")
                    )
                    db.add(rec)
                    imported += 1
                except Exception as e:
                    errors.append(str(e))
            db.commit()
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
    elif file.filename and file.filename.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            try:
                ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
                name = row.get("name", "Unknown")
                rid = f"KB-CSV-{hashlib.md5((name + ts + str(imported)).encode()).hexdigest()[:8]}"
                rec = KnowledgeRecord(
                    record_id=rid,
                    category=row.get("category", "general"),
                    name=name,
                    description=row.get("description"),
                    location=row.get("location"),
                    area=row.get("area"),
                    price_info=row.get("price_info"),
                    website=row.get("website"),
                    booking_url=row.get("booking_url"),
                    source_url=row.get("source_url"),
                    verification_status=row.get("verification_status", "NEEDS_REVIEW")
                )
                db.add(rec)
                imported += 1
            except Exception as e:
                errors.append(str(e))
        db.commit()
    else:
        raise HTTPException(status_code=400, detail="Only .json and .csv files are supported")

    return {"status": "success", "imported": imported, "errors": errors}


@router.get("/kb/categories")
def list_kb_categories(db: Session = Depends(get_db)):
    results = db.query(
        KnowledgeRecord.category,
        func.count(KnowledgeRecord.id)
    ).group_by(KnowledgeRecord.category).all()
    return {"categories": [{"name": r[0], "count": r[1]} for r in results]}


@router.get("/kb/stats")
def get_kb_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(KnowledgeRecord.id)).scalar() or 0
    by_status = db.query(
        KnowledgeRecord.verification_status,
        func.count(KnowledgeRecord.id)
    ).group_by(KnowledgeRecord.verification_status).all()
    by_category = db.query(
        KnowledgeRecord.category,
        func.count(KnowledgeRecord.id)
    ).group_by(KnowledgeRecord.category).all()
    return {
        "total_records": total,
        "by_status": {r[0]: r[1] for r in by_status},
        "by_category": {r[0]: r[1] for r in by_category}
    }
