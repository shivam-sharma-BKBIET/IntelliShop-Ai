from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 15} if "sqlite" in settings.DATABASE_URL else {},
    pool_pre_ping=True,
)

if "sqlite" in settings.DATABASE_URL:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.execute("PRAGMA cache_size=-32000")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_EXTRA_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS ix_products_cat_price ON products (category, price)",
    "CREATE INDEX IF NOT EXISTS ix_products_last_updated ON products (last_updated)",
    "CREATE INDEX IF NOT EXISTS ix_price_history_prod_rec ON price_history (product_id, recorded_at)",
    "CREATE INDEX IF NOT EXISTS ix_store_listings_prod_fetched ON store_listings (product_id, fetched_at)",
    "CREATE INDEX IF NOT EXISTS ix_price_alerts_prod_active ON price_alerts (product_id, is_active)",
)


def ensure_database_ready():
    """Create missing tables and ensure composite performance indexes exist."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        for ddl in _EXTRA_INDEX_DDL:
            conn.execute(text(ddl))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
