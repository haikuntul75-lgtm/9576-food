import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import NullPool

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if not DATABASE_URL:
    if os.getenv("VERCEL"):
        # Fallback darurat: di Vercel cuma /tmp yang bisa ditulis (data hilang tiap restart).
        # Set DATABASE_URL ke Postgres (Neon/Supabase) biar data permanen.
        DATABASE_URL = "sqlite:////tmp/dapurkita.db"
    else:
        DATABASE_URL = "sqlite:///./dapurkita.db"

for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(prefix):]
        break)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
