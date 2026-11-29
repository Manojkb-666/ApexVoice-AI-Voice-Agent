import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime
from backend.app.database import Base

def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)

class KnowledgeRecord(Base):
    __tablename__ = "knowledge_records"

    id = Column(Integer, primary_key=True, index=True)
    record_id = Column(String(64), unique=True, index=True)
    category = Column(String(64), index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=True)
    area = Column(String(128), nullable=True)
    price_info = Column(String(255), nullable=True)
    availability = Column(String(255), nullable=True)
    website = Column(String(500), nullable=True)
    booking_url = Column(String(500), nullable=True)
    contact = Column(String(255), nullable=True)
    source_url = Column(String(500), nullable=True)
    verification_status = Column(String(32), default="NEEDS_REVIEW", index=True)
    cuisine_type = Column(String(128), nullable=True)
    star_rating = Column(String(16), nullable=True)
    language = Column(String(64), nullable=True)
    extra_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
    last_verified_at = Column(DateTime, nullable=True)
