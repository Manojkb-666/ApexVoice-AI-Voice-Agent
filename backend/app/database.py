import os
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.app.config import settings

# Ensure data directory exists
db_url = settings.DATABASE_URL
if db_url.startswith("sqlite"):
    data_dir = Path(settings.DATABASE_URL.replace("sqlite:///", "")).parent
    data_dir.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False}
else:
    connect_args = {}

engine = create_engine(db_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    from backend.app.models import call
    from backend.app.models import knowledge
    Base.metadata.create_all(bind=engine)
    # Safe schema migrations & RAG vector table initialization
    with engine.connect() as conn:
        for stmt in [
            "ALTER TABLE calls ADD COLUMN call_type VARCHAR(16) DEFAULT 'DEMO'",
            "ALTER TABLE conversation_sessions ADD COLUMN state_json TEXT DEFAULT '{}'",
            """
            CREATE TABLE IF NOT EXISTS rag_knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chunk_id VARCHAR(64) UNIQUE,
                document_id VARCHAR(64),
                title VARCHAR(255),
                category VARCHAR(64),
                classification VARCHAR(64),
                text TEXT,
                vector_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS knowledge_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id VARCHAR(64) UNIQUE,
                category VARCHAR(64),
                name VARCHAR(255) NOT NULL,
                description TEXT,
                location VARCHAR(255),
                area VARCHAR(128),
                price_info VARCHAR(255),
                availability VARCHAR(255),
                website VARCHAR(500),
                booking_url VARCHAR(500),
                contact VARCHAR(255),
                source_url VARCHAR(500),
                verification_status VARCHAR(32) DEFAULT 'NEEDS_REVIEW',
                cuisine_type VARCHAR(128),
                star_rating VARCHAR(16),
                language VARCHAR(64),
                extra_json TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_verified_at TIMESTAMP
            )
            """
        ]:
            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                pass # Column or table already exists
    seed_knowledge_records()

def seed_knowledge_records():
    """Seeds initial Bengaluru knowledge records if table is empty."""
    from backend.app.models.knowledge import KnowledgeRecord
    db = SessionLocal()
    try:
        count = db.query(KnowledgeRecord).count()
        if count > 0:
            return
        starter_records = [
            KnowledgeRecord(
                record_id="KB-AIRP-BLR001",
                category="airport",
                name="Kempegowda International Airport (BLR)",
                description="Primary international airport serving Bengaluru. Features Terminal 1 (domestic for IndiGo, Akasa, SpiceJet) and Terminal 2 (all international flights plus all Air India & AI Express domestic and international flights).",
                location="Kempegowda International Airport, Devanahalli, Bengaluru 560300",
                area="Devanahalli",
                price_info="BMTC bus ₹250-360, Taxi ₹800-1500 (approximate sample fares)",
                website="https://www.bengaluruairport.com",
                booking_url="https://www.bengaluruairport.com/flight-information",
                source_url="https://www.bengaluruairport.com",
                verification_status="VERIFIED"
            ),
            KnowledgeRecord(
                record_id="KB-FLGT-IND001",
                category="flights",
                name="IndiGo Airlines (6E) - BLR Hub",
                description="India's largest domestic carrier. Operates domestic flights from Terminal 1 (T1) and international flights from Terminal 2 (T2). Frequent flights to Delhi, Mumbai, Goa, Chennai, Hyderabad.",
                location="Kempegowda International Airport T1 (Domestic) & T2 (International)",
                area="Devanahalli",
                price_info="Domestic fares approx ₹3,000-10,000 (sample fare range; check live on goindigo.in)",
                website="https://www.goindigo.in",
                booking_url="https://www.goindigo.in",
                source_url="https://www.goindigo.in",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-FLGT-AIR001",
                category="flights",
                name="Air India (AI) - BLR Operations",
                description="National carrier operating domestic trunk routes (Delhi, Mumbai, Kolkata) and international routes. Operates exclusively from Terminal 2 (T2) for both domestic and international flights. 25kg checked baggage included.",
                location="Kempegowda International Airport Terminal 2 (All Flights)",
                area="Devanahalli",
                price_info="Domestic economy approx ₹3,500-12,000 (sample fare range; check live on airindia.com)",
                website="https://www.airindia.com",
                booking_url="https://www.airindia.com",
                source_url="https://www.airindia.com",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-HOTL-LEE001",
                category="hotels",
                name="The Leela Palace Bengaluru",
                description="Iconic 5-star luxury hotel on Old Airport Road with regal palace architecture, award-winning spa, and fine dining.",
                location="23 HAL Old Airport Rd, Kodihalli, Bengaluru 560008",
                area="Old Airport Road",
                price_info="₹15,000 - ₹45,000 per night",
                website="https://www.theleela.com",
                booking_url="https://www.booking.com/hotel/in/the-leela-palace-bangalore.html",
                source_url="https://www.theleela.com",
                star_rating="5-star",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-HOTL-LEM001",
                category="hotels",
                name="Lemon Tree Premier Bengaluru",
                description="Modern 4-star business hotel located near Ulsoor lake with swimming pool, gym, and Citrus Cafe.",
                location="2/1 St. John's Road, Hermit Colony, Sivanchetti Gardens, Bengaluru 560042",
                area="Ulsoor",
                price_info="₹4,500 - ₹8,500 per night",
                website="https://www.lemontreehotels.com",
                booking_url="https://www.booking.com/hotel/in/lemon-tree-premier-ulsoor-lake-bangalore.html",
                source_url="https://www.lemontreehotels.com",
                star_rating="4-star",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-HOTL-ZOS001",
                category="hotels",
                name="Zostel Bengaluru (Koramangala)",
                description="Vibrant backpacker hostel in Koramangala with dormitories, private rooms, high-speed WiFi, and common social areas.",
                location="Koramangala 4th Block, Bengaluru 560034",
                area="Koramangala",
                price_info="₹800 - ₹2,500 per night",
                website="https://www.zostel.com",
                booking_url="https://www.zostel.com",
                source_url="https://www.zostel.com",
                star_rating="Hostel",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-REST-MTR001",
                category="restaurants",
                name="MTR (Mavalli Tiffin Rooms)",
                description="Legendary South Indian heritage restaurant operating since 1924 near Lalbagh. Famous for authentic rava idli, masala dosa, and filter coffee.",
                location="14 Lalbagh Rd, Mavalli, Bengaluru 560004",
                area="Lalbagh",
                price_info="₹150 - ₹350 per person",
                website="https://www.mavallitiffinrooms.com",
                booking_url="https://www.zomato.com/bangalore/mavalli-tiffin-room-mtr-basavanagudi",
                source_url="https://www.mavallitiffinrooms.com",
                cuisine_type="South Indian Vegetarian",
                verification_status="VERIFIED"
            ),
            KnowledgeRecord(
                record_id="KB-REST-VID001",
                category="restaurants",
                name="Vidyarthi Bhavan",
                description="Historic vegetarian restaurant in Gandhi Bazaar, Basavanagudi established in 1943. Renowned for its crispy ghee masala dosa.",
                location="32 Gandhi Bazaar Main Rd, Basavanagudi, Bengaluru 560004",
                area="Basavanagudi",
                price_info="₹100 - ₹250 per person",
                website="https://vidyarthibhavan.in",
                booking_url="https://www.zomato.com/bangalore/vidyarthi-bhavan-basavanagudi",
                source_url="https://vidyarthibhavan.in",
                cuisine_type="South Indian Vegetarian",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-REST-MEG001",
                category="restaurants",
                name="Meghana Foods (Koramangala)",
                description="Popular restaurant chain famous for spicy Andhra-style special chicken biryani, paneer biryani, and spicy appetisers.",
                location="124 5th Block, KHB Colony, Koramangala, Bengaluru 560095",
                area="Koramangala",
                price_info="₹300 - ₹600 per person",
                website="https://meghanafoods.co.in",
                booking_url="https://www.swiggy.com",
                source_url="https://meghanafoods.co.in",
                cuisine_type="Andhra / Biryani",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-REST-TOI001",
                category="restaurants",
                name="Toit Brewpub",
                description="One of Bengaluru's pioneer microbreweries located on 100 Feet Road, Indiranagar. Craft beers, wood-fired pizzas, and pub fare.",
                location="298 100 Feet Rd, Indiranagar, Bengaluru 560038",
                area="Indiranagar",
                price_info="₹800 - ₹1,800 per person",
                website="https://toit.in",
                booking_url="https://www.zomato.com/bangalore/toit-indiranagar",
                source_url="https://toit.in",
                cuisine_type="Brewpub / Continental",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-MOVI-PVR001",
                category="movies",
                name="PVR Forum Mall Koramangala",
                description="Premier multiplex with 11 screens including IMAX and Gold Class. Screens latest Kannada, English, Hindi, Tamil, and Telugu movies.",
                location="Forum Mall, 21 Hosur Rd, Koramangala, Bengaluru 560095",
                area="Koramangala",
                price_info="₹200 - ₹800 per ticket",
                website="https://www.pvrcinemas.com",
                booking_url="https://in.bookmyshow.com/explore/movies-bengaluru",
                source_url="https://www.pvrcinemas.com",
                language="Kannada, English, Hindi, Tamil, Telugu",
                verification_status="SAMPLE_REFERENCE"
            ),
            KnowledgeRecord(
                record_id="KB-GENL-LAL001",
                category="general",
                name="Lalbagh Botanical Garden",
                description="240-acre botanical garden founded by Hyder Ali in 1760. Features historic Glass House, 1,000+ plant species, and famous annual flower shows.",
                location="Mavalli, Bengaluru, Karnataka 560004",
                area="Mavalli",
                price_info="Entry fee ₹30 (adults), open 6 AM - 7 PM",
                website="https://www.karnataka.com/bangalore/lalbagh",
                source_url="https://www.karnataka.com/bangalore/lalbagh",
                verification_status="VERIFIED"
            )
        ]
        db.add_all(starter_records)
        db.commit()
    except Exception as e:
        db.rollback()
    finally:
        db.close()
