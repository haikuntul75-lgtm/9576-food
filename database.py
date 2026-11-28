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

# Neon/Supabase kadang ngasih "postgres://", SQLAlchemy maunya "postgresql://"
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # NullPool cocok buat serverless; pool_pre_ping jaga koneksi yang udah mati
    engine = create_engine(DATABASE_URL, poolclass=NullPool, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
