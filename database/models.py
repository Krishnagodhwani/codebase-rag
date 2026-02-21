"""
SQLAlchemy ORM models for Codebase RAG.
Compatible with auth.py authentication system.
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from database.database import Base


def generate_uuid() -> str:
    """Generate unique UUID string."""
    return str(uuid.uuid4())


class User(Base):
    """User model for authentication (compatible with auth.py)."""
    
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    email = Column(String, unique=True, index=True, nullable=False)
    auth_type = Column(String, default="manual")  # manual, google
    hashed_password = Column(String, nullable=True)  # Null for Google auth
    otp_secret = Column(String, nullable=True)
    otp_enabled = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    repositories = relationship("Repository", back_populates="owner", cascade="all, delete-orphan")
    otp_codes = relationship("OTPCode", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(email={self.email}, auth_type={self.auth_type})>"


class Repository(Base):
    """Repository model for ingested codebases."""
    
    __tablename__ = "repositories"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, index=True, nullable=False)
    url = Column(String, nullable=False)
    owner_id = Column(String, ForeignKey("users.id"), nullable=True)  # Null for anonymous
    status = Column(String, default="processing")  # processing, ready, error
    progress = Column(Integer, default=0)  # 0-100
    files_count = Column(Integer, nullable=True)
    chunks_count = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="repositories")
    ingestion_jobs = relationship("IngestionJob", back_populates="repository", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Repository(name={self.name}, status={self.status})>"


class IngestionJob(Base):
    """Track ingestion job status."""
    
    __tablename__ = "ingestion_jobs"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, unique=True, index=True, nullable=False)
    repository_id = Column(String, ForeignKey("repositories.id"), nullable=False)
    status = Column(String, default="processing")  # processing, completed, failed
    progress = Column(Integer, default=0)
    files_processed = Column(Integer, nullable=True)
    chunks_created = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    repository = relationship("Repository", back_populates="ingestion_jobs")
    
    def __repr__(self):
        return f"<IngestionJob(job_id={self.job_id}, status={self.status})>"


class OTPCode(Base):
    """Store OTP codes for email verification."""
    
    __tablename__ = "otp_codes"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    code = Column(String(6), nullable=False)
    purpose = Column(String, default="email_verification")  # email_verification, password_reset
    is_used = Column(Boolean, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="otp_codes")
    
    def __repr__(self):
        return f"<OTPCode(user={self.user_id}, purpose={self.purpose})>"


class QueryLog(Base):
    """Log queries for analytics."""
    
    __tablename__ = "query_logs"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    question = Column(Text, nullable=False)
    repo_filter = Column(String, nullable=True)
    file_extension = Column(String, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    chunks_retrieved = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<QueryLog(user={self.user_id}, question={self.question[:50]}...)>"