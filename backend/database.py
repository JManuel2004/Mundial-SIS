from sqlalchemy import create_engine, text, inspect
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
import logging

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./mundial2026.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_matches_table():
    """Add home_team_id / away_team_id columns if they don't exist yet."""
    insp = inspect(engine)
    if "matches" not in insp.get_table_names():
        return
    existing_cols = {c["name"] for c in insp.get_columns("matches")}
    with engine.begin() as conn:
        for col in ("home_team_id", "away_team_id"):
            if col not in existing_cols:
                conn.execute(text(f"ALTER TABLE matches ADD COLUMN {col} INTEGER"))
                logger.info("[DB] Added column matches.%s", col)


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate_matches_table()
