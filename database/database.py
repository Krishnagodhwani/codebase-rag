"""
Database configuration and session management.
Creates code_rag.db automatically on startup.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator
import os

# Get project root directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_PATH = os.path.join(PROJECT_ROOT, "code_rag.db")

# SQLite URL - creates file automatically
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# Create engine
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},  # Required for SQLite
    echo=False,  # Set to True to see SQL queries
    pool_pre_ping=True,  # Verify connections before using
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency to get database session.
    Usage: db: Session = Depends(get_db)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """
    Initialize database - creates all tables.
    Call this on startup.
    """
    # Import all models here so they are registered with Base
    from database.models import User, Repository, IngestionJob, OTPCode
    
    Base.metadata.create_all(bind=engine)
    print(f"✅ Database initialized: {DATABASE_PATH}")


def get_db_session() -> Session:
    """
    Get a database session for background tasks.
    Remember to close it!
    """
    return SessionLocal()