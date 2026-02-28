"""
Database module for storing financial analysis results and user data.
Uses SQLite via SQLAlchemy — zero external setup required.
"""

import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, String, Text, DateTime, Float, Integer
from sqlalchemy.orm import declarative_base, sessionmaker

# Database file stored in project root
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///financial_analyzer.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ─── Models ───────────────────────────────────────────────────────────

class AnalysisResult(Base):
    """Stores every financial analysis request and its result."""
    __tablename__ = "analysis_results"

    id = Column(String, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    query = Column(Text, nullable=False)
    status = Column(String, default="pending")  # pending | processing | completed | failed
    analysis = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)
    processing_time_seconds = Column(Float, nullable=True)


class UserData(Base):
    """Stores user information and API usage tracking."""
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=True)
    email = Column(String, nullable=True, unique=True)
    api_key = Column(String, nullable=True)
    total_requests = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_request_at = Column(DateTime, nullable=True)


# ─── Create tables ────────────────────────────────────────────────────

def init_db():
    """Create all database tables if they don't exist."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency — yields a database session and auto-closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Auto-initialize on import
init_db()
