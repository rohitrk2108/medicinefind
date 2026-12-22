"""SQLAlchemy database engine, session management, and demo data seeding."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


db_session = scoped_session(sessionmaker(autocommit=False, autoflush=False))
_engine = None
ACTIVE_DB_MODE = "uninitialized"
ACTIVE_DB_DETAILS = ""


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def init_db(app, override_uri: str | None = None, seed: bool = True):
    """Initialize SQLAlchemy engine, create missing tables, and optionally seed demo data."""
    global _engine, ACTIVE_DB_MODE, ACTIVE_DB_DETAILS

    # Import models so metadata knows every table
    from models import (  # noqa: F401
        Medicine,
        Pharmacy,
        PharmacyApprovalLog,
        PharmacyInventory,
        SearchHistory,
        User,
    )

    if _engine is not None:
        db_session.remove()
        _engine.dispose()
        _engine = None

    if override_uri:
        engine_uri = override_uri
        ACTIVE_DB_MODE = "sqlite-test" if engine_uri.startswith("sqlite") else "mysql"
        ACTIVE_DB_DETAILS = "Isolated test database"
    elif app.config.get("DB_BACKEND") == "sqlite":
        engine_uri = app.config["SQLITE_URI"]
        ACTIVE_DB_MODE = "sqlite-dev-fallback"
        ACTIVE_DB_DETAILS = "SQLite local development database (DB_BACKEND=sqlite)"
    else:
        mysql_uri = app.config["MYSQL_URI"]
        max_attempts = 6 if app.config.get("IS_RAILWAY") else 1
        last_exc = None
        for attempt in range(1, max_attempts + 1):
            try:
                test_engine = create_engine(
                    mysql_uri,
                    pool_pre_ping=True,
                    pool_recycle=1800,
                    connect_args={"connect_timeout": 5},
                )
                with test_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                _engine = test_engine
                engine_uri = mysql_uri
                ACTIVE_DB_MODE = "mysql"
                ACTIVE_DB_DETAILS = (
                    "MySQL (Railway managed database)"
                    if app.config.get("MYSQL_URL") or app.config.get("IS_RAILWAY")
                    else f"MySQL ({app.config['DB_HOST']}:{app.config['DB_PORT']}/{app.config['DB_NAME']})"
                )
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if attempt < max_attempts:
                    logger.warning(
                        "MySQL connection attempt %d/%d failed (%s); retrying...",
                        attempt,
                        max_attempts,
                        exc,
                    )
                    time.sleep(2)

        if last_exc is not None:
            exc = last_exc
            if not app.config.get("ALLOW_SQLITE_DEV_FALLBACK", True):
                raise RuntimeError(
                    f"Unable to connect to MySQL database ({exc}). "
                    "Ensure MySQL Server is running and .env credentials are valid."
                ) from exc
            logger.warning(
                "MySQL Server unreachable (%s). Activating SQLite local development fallback.",
                exc,
            )
            engine_uri = app.config["SQLITE_URI"]
            ACTIVE_DB_MODE = "sqlite-dev-fallback"
            ACTIVE_DB_DETAILS = (
                "SQLite local development fallback (MySQL Server not running on port "
                f"{app.config['DB_PORT']})"
            )

    if _engine is None or override_uri or ACTIVE_DB_MODE != "mysql":
        connect_args = (
            {"check_same_thread": False} if engine_uri.startswith("sqlite") else {}
        )
        _engine = create_engine(
            engine_uri,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        if engine_uri.startswith("sqlite"):
            event.listen(_engine, "connect", _enable_sqlite_foreign_keys)

    db_session.remove()
    db_session.configure(bind=_engine)
    Base.metadata.create_all(bind=_engine)

    if seed:
        seed_demo_data()

    return _engine


def dispose_db() -> None:
    """Close active DB sessions and dispose engine connections."""
    global _engine
    db_session.remove()
    if _engine is not None:
        _engine.dispose()
        _engine = None


def get_db_status() -> dict:
    return {
        "mode": ACTIVE_DB_MODE,
        "details": ACTIVE_DB_DETAILS,
        "is_fallback": ACTIVE_DB_MODE != "mysql",
    }


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def seed_demo_data() -> None:
    """Populate realistic demonstration data if the database has no users yet."""
    from models import (
        Medicine,
        Pharmacy,
        PharmacyApprovalLog,
        PharmacyInventory,
        SearchHistory,
        User,
    )

    if db_session.query(User).count() > 0:
        return

    now = _utcnow_naive()

    # 1. Users (Demo Admin, 6 Pharmacy Owners, 2 Customers)
    admin = User(
        full_name="Dr. Arvind Rao (Demo Admin)",
        email="admin@medfind.demo",
        phone="9800000001",
        address="MedFind HQ, MG Road",
        city="Bengaluru",
        pincode="560001",
        role="admin",
        is_active=True,
    )
    admin.set_password("Admin@123")

    owners_spec = [
        ("Rajesh Kulkarni (Demo Owner)", "apollo.indiranagar@medfind.demo", "9845011001", "100 Feet Road, Indiranagar", "560038"),
        ("Meera Nair (Demo Owner)", "wellness.koramangala@medfind.demo", "9845011002", "80 Feet Road, Koramangala 4th Block", "560034"),
        ("Suresh Iyer (Demo Owner)", "greencross.jayanagar@medfind.demo", "9845011003", "11th Main Road, Jayanagar 4th Block", "560011"),
        ("Ananya Deshmukh (Demo Owner)", "lifecare.whitefield@medfind.demo", "9845011004", "ITPL Main Road, Whitefield", "560066"),
        ("Vikram Shetty (Demo Owner)", "citymed.malleshwaram@medfind.demo", "9845011005", "Sampige Road, Malleshwaram", "560003"),
        ("Kavitha Reddy (Demo Owner)", "careplus.hsr@medfind.demo", "9845011006", "27th Main Road, HSR Layout Sector 2", "560102"),
    ]
    owner_users = []
    for full_name, email, phone, addr, pin in owners_spec:
        u = User(
            full_name=full_name,
            email=email,
            phone=phone,
            address=addr,
            city="Bengaluru",
            pincode=pin,
            role="pharmacy",
            is_active=True,
        )
        u.set_password("Pharmacy@123")
        owner_users.append(u)

    cust1 = User(
        full_name="Aarav Sharma (Demo Customer)",
        email="aarav.sharma@medfind.demo",
        phone="9880123456",
        address="12th Main, HAL 2nd Stage, Indiranagar",
        city="Bengaluru",
        pincode="560038",
        role="customer",
        is_active=True,
    )
    cust1.set_password("Customer@123")

    cust2 = User(
        full_name="Priya Menon (Demo Customer)",
        email="priya.menon@medfind.demo",
        phone="9880654321",
        address="6th Block, Koramangala",
        city="Bengaluru",
        pincode="560095",
        role="customer",
        is_active=True,
    )
    cust2.set_password("Customer@123")

    db_session.add_all([admin, *owner_users, cust1, cust2])
    db_session.flush()

    # 2. Pharmacies (5 Approved, 1 Pending)
    pharmacies_spec = [
        (owner_users[0], "MedPlus Care Pharmacy (Demo)", "080-41231001", "apollo.indiranagar@medfind.demo", "No. 412, 100 Feet Road, Indiranagar", "Bengaluru", "560038", Decimal("12.978400"), Decimal("77.640800"), "KA-BLR-DEMO-1001", "approved", True),
        (owner_users[1], "Wellness Forever Medicals (Demo)", "080-41231002", "wellness.koramangala@medfind.demo", "No. 88, 80 Feet Road, Koramangala 4th Block", "Bengaluru", "560034", Decimal("12.935200"), Decimal("77.624500"), "KA-BLR-DEMO-1002", "approved", True),
        (owner_users[2], "GreenCross Health Pharmacy (Demo)", "080-41231003", "greencross.jayanagar@medfind.demo", "No. 19, 11th Main Road, Jayanagar 4th Block", "Bengaluru", "560011", Decimal("12.929900"), Decimal("77.582400"), "KA-BLR-DEMO-1003", "approved", True),
        (owner_users[3], "LifeCare Chemists & Druggists (Demo)", "080-41231004", "lifecare.whitefield@medfind.demo", "Plot 24, ITPL Main Road, Whitefield", "Bengaluru", "560066", Decimal("12.969800"), Decimal("77.750000"), "KA-BLR-DEMO-1004", "approved", True),
        (owner_users[4], "CityMed 24x7 Pharmacy (Demo)", "080-41231005", "citymed.malleshwaram@medfind.demo", "No. 104, Sampige Road, Malleshwaram", "Bengaluru", "560003", Decimal("13.003100"), Decimal("77.564300"), "KA-BLR-DEMO-1005", "approved", True),
        (owner_users[5], "CarePlus Community Pharmacy (Demo)", "080-41231006", "careplus.hsr@medfind.demo", "No. 52, 27th Main Road, HSR Layout Sector 2", "Bengaluru", "560102", Decimal("12.912100"), Decimal("77.644600"), "KA-BLR-DEMO-1006", "pending", False),
    ]
    pharmacies = []
    for owner, name, phone, email, addr, city, pin, lat, lng, reg, status, verified in pharmacies_spec:
        p = Pharmacy(
            owner_user_id=owner.id,
            pharmacy_name=name,
            phone=phone,
            email=email,
            address=addr,
            city=city,
            pincode=pin,
            latitude=lat,
            longitude=lng,
            registration_number=reg,
            approval_status=status,
            is_verified=verified,
        )
        pharmacies.append(p)
    db_session.add_all(pharmacies)
    db_session.flush()

    # 3. Medicines (15 Demo Records)
    meds_spec = [
        ("Paracetamol 500mg Tablet", "Calpol 500", "Paracetamol", "Analgesic & Antipyretic", "Standard 500mg oral tablet listed in general pharmacy catalogs. Demonstration sample record."),
        ("Dolo 650 Tablet", "Dolo 650", "Paracetamol 650mg", "Analgesic & Antipyretic", "650mg paracetamol oral tablet formulation (strip of 15 tablets). Demonstration sample record."),
        ("Cetirizine 10mg Tablet", "Okacet 10", "Cetirizine Hydrochloride", "Antihistamine", "10mg antihistamine tablet commonly stocked in retail pharmacies. Demonstration sample record."),
        ("Amoxicillin 500mg Capsule", "Mox 500", "Amoxicillin Trihydrate", "Antibiotic", "500mg oral capsule dispensed against valid prescription where required. Demonstration sample record."),
        ("Azithromycin 500mg Tablet", "Azithral 500", "Azithromycin", "Antibiotic", "500mg macrolide tablet formulation supplied against valid prescription. Demonstration sample record."),
        ("Metformin 500mg Tablet", "Glycomet 500", "Metformin Hydrochloride", "Antidiabetic", "500mg oral tablet used in regular chronic care supply. Demonstration sample record."),
        ("Atorvastatin 10mg Tablet", "Atorva 10", "Atorvastatin Calcium", "Cardiovascular", "10mg lipid-lowering oral tablet supplied by retail pharmacies. Demonstration sample record."),
        ("Omeprazole 20mg Capsule", "Omez 20", "Omeprazole", "Gastrointestinal", "20mg proton-pump inhibitor capsule formulation. Demonstration sample record."),
        ("Pantoprazole 40mg Tablet", "Pan 40", "Pantoprazole Sodium", "Gastrointestinal", "40mg gastro-resistant tablet formulation. Demonstration sample record."),
        ("Ibuprofen 400mg Tablet", "Brufen 400", "Ibuprofen", "Analgesic & Anti-inflammatory", "400mg NSAID oral tablet formulation. Demonstration sample record."),
        ("Montelukast + Levocetirizine Tablet", "Montair LC", "Montelukast 10mg + Levocetirizine 5mg", "Respiratory & Allergy", "Combination allergy & respiratory tablet formulation. Demonstration sample record."),
        ("Salbutamol Inhaler 100mcg", "Asthalin Inhaler", "Salbutamol", "Respiratory", "Metered-dose inhalation aerosol canister (200 doses). Demonstration sample record."),
        ("Oral Rehydration Salts (ORS)", "Electral Powder", "WHO ORS Formula", "Electrolytes & Hydration", "21.8g oral rehydration electrolyte sachet. Demonstration sample record."),
        ("Cholecalciferol 60000 IU Capsule", "Uprise-D3 60K", "Vitamin D3", "Vitamins & Supplements", "Weekly high-strength Vitamin D3 softgel capsule pack. Demonstration sample record."),
        ("Insulin Glargine 100 IU/ml Pen", "Lantus SoloStar", "Insulin Glargine", "Cold-Chain Biologic", "Refrigerated prefilled insulin pen. Currently unstocked in sample data to demonstrate unavailable medicine handling."),
    ]
    medicines = [
        Medicine(
            medicine_name=m[0],
            brand_name=m[1],
            generic_name=m[2],
            category=m[3],
            description=m[4],
        )
        for m in meds_spec
    ]
    db_session.add_all(medicines)
    db_session.flush()

    # 4. Inventory across the 5 approved pharmacies
    # tuple: (pharm_idx, med_idx, qty, price, days_ago, status_override)
    inv_spec = [
        # Pharmacy 1 (Indiranagar)
        (0, 0, 45, "16.50", 0, "In Stock"),
        (0, 1, 60, "32.00", 0, "In Stock"),
        (0, 2, 28, "19.00", 0, "In Stock"),
        (0, 3, 8, "92.00", 0, "Low Stock"),
        (0, 4, 18, "118.50", 1, "In Stock"),
        (0, 7, 0, "56.00", 0, "Out of Stock"),
        (0, 10, 22, "198.00", 0, "In Stock"),
        (0, 12, 50, "21.00", 0, "In Stock"),
        # Pharmacy 2 (Koramangala)
        (1, 0, 22, "15.80", 0, "In Stock"),
        (1, 1, 7, "30.50", 0, "Low Stock"),
        (1, 2, 35, "18.50", 1, "In Stock"),
        (1, 5, 40, "48.00", 0, "In Stock"),
        (1, 6, 15, "74.00", 0, "In Stock"),
        (1, 8, 9, "145.00", 0, "Low Stock"),
        (1, 11, 4, "168.00", 0, "Low Stock"),
        (1, 13, 12, "132.00", 15, "Availability Not Confirmed"),
        # Pharmacy 3 (Jayanagar)
        (2, 1, 38, "33.00", 0, "In Stock"),
        (2, 3, 25, "88.00", 0, "In Stock"),
        (2, 5, 0, "49.00", 0, "Out of Stock"),
        (2, 7, 30, "54.00", 1, "In Stock"),
        (2, 9, 19, "26.00", 0, "In Stock"),
        (2, 12, 6, "20.50", 0, "Low Stock"),
        # Pharmacy 4 (Whitefield)
        (3, 0, 14, "17.00", 12, "Availability Not Confirmed"),
        (3, 1, 52, "31.00", 0, "In Stock"),
        (3, 2, 5, "20.00", 0, "Low Stock"),
        (3, 4, 16, "121.00", 0, "In Stock"),
        (3, 6, 24, "72.50", 1, "In Stock"),
        (3, 8, 34, "142.00", 0, "In Stock"),
        (3, 13, 20, "129.00", 0, "In Stock"),
        # Pharmacy 5 (Malleshwaram)
        (4, 0, 30, "16.00", 0, "In Stock"),
        (4, 1, 0, "31.50", 0, "Out of Stock"),
        (4, 3, 14, "90.00", 0, "In Stock"),
        (4, 9, 8, "25.00", 1, "Low Stock"),
        (4, 10, 15, "195.00", 0, "In Stock"),
        (4, 11, 11, "165.00", 0, "In Stock"),
    ]
    for p_idx, m_idx, qty, price, days_ago, status in inv_spec:
        db_session.add(
            PharmacyInventory(
                pharmacy_id=pharmacies[p_idx].id,
                medicine_id=medicines[m_idx].id,
                quantity=qty,
                price=Decimal(price),
                last_updated=now - timedelta(days=days_ago, hours=2 if days_ago == 0 else 0),
                availability_status=status,
            )
        )

    # 5. Search History
    db_session.add_all(
        [
            SearchHistory(
                user_id=cust1.id,
                medicine_id=medicines[1].id,
                search_query="Dolo 650",
                searched_at=now - timedelta(hours=2),
            ),
            SearchHistory(
                user_id=cust1.id,
                medicine_id=medicines[2].id,
                search_query="Cetirizine",
                searched_at=now - timedelta(days=1),
            ),
            SearchHistory(
                user_id=cust1.id,
                medicine_id=medicines[3].id,
                search_query="Amoxicillin",
                searched_at=now - timedelta(days=3),
            ),
            SearchHistory(
                user_id=cust2.id,
                medicine_id=medicines[0].id,
                search_query="Paracetamol",
                searched_at=now - timedelta(hours=4),
            ),
        ]
    )

    # 6. Pharmacy Approval Logs
    for idx in range(5):
        db_session.add(
            PharmacyApprovalLog(
                pharmacy_id=pharmacies[idx].id,
                admin_id=admin.id,
                action="approved",
                remarks=f"License {pharmacies[idx].registration_number} verified during demonstration setup.",
                created_at=now - timedelta(days=30 - idx * 3),
            )
        )

    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
