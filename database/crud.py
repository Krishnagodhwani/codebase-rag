"""
CRUD operations for database models.
Compatible with auth.py authentication system.
"""

from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional, List
from datetime import datetime, timedelta

from database.models import User, Repository, IngestionJob, OTPCode
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash password."""
    return pwd_context.hash(password)


# ==================== USER CRUD ====================

def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Get user by email."""
    return db.query(User).filter(User.email == email.lower()).first()


def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    """Get user by ID."""
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, email: str, password: Optional[str] = None, 
                auth_type: str = "manual", otp_secret: Optional[str] = None) -> User:
    """Create new user."""
    hashed = get_password_hash(password) if password else None
    
    db_user = User(
        email=email.lower(),
        hashed_password=hashed,
        auth_type=auth_type,
        otp_secret=otp_secret,
        is_active=True
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def update_user_otp(db: Session, user_id: str, otp_secret: str, enabled: bool = True) -> None:
    """Update user's OTP settings."""
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.otp_secret = otp_secret
        user.otp_enabled = enabled
        db.commit()


def verify_user_email(db: Session, user_id: str) -> None:
    """Mark user as verified (for manual registration)."""
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.is_active = True
        db.commit()


# ==================== REPOSITORY CRUD ====================

def get_repository_by_name(db: Session, name: str, owner_id: Optional[str] = None) -> Optional[Repository]:
    """Get repository by name."""
    query = db.query(Repository).filter(Repository.name == name)
    if owner_id:
        query = query.filter(Repository.owner_id == owner_id)
    return query.first()


def get_user_repositories(db: Session, owner_id: str) -> List[Repository]:
    """Get all repositories for a user."""
    return db.query(Repository).filter(
        Repository.owner_id == owner_id
    ).order_by(desc(Repository.created_at)).all()


def create_repository(db: Session, name: str, url: str, owner_id: Optional[str] = None) -> Repository:
    """Create new repository."""
    db_repo = Repository(
        name=name,
        url=url,
        owner_id=owner_id,
        status="processing",
        progress=0
    )
    db.add(db_repo)
    db.commit()
    db.refresh(db_repo)
    return db_repo


def update_repository_status(
    db: Session, 
    repo_id: str, 
    status: str, 
    progress: Optional[int] = None,
    files_count: Optional[int] = None,
    chunks_count: Optional[int] = None,
    error_message: Optional[str] = None
) -> None:
    """Update repository status."""
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if repo:
        repo.status = status
        if progress is not None:
            repo.progress = progress
        if files_count is not None:
            repo.files_count = files_count
        if chunks_count is not None:
            repo.chunks_count = chunks_count
        if error_message is not None:
            repo.error_message = error_message
        repo.updated_at = datetime.utcnow()
        db.commit()


def delete_repository(db: Session, repo_id: str) -> bool:
    """Delete repository."""
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if repo:
        db.delete(repo)
        db.commit()
        return True
    return False


# ==================== INGESTION JOB CRUD ====================

def create_ingestion_job(db: Session, job_id: str, repository_id: str) -> IngestionJob:
    """Create ingestion job."""
    db_job = IngestionJob(
        job_id=job_id,
        repository_id=repository_id,
        status="processing",
        progress=0
    )
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job


def get_ingestion_job(db: Session, job_id: str) -> Optional[IngestionJob]:
    """Get ingestion job."""
    return db.query(IngestionJob).filter(IngestionJob.job_id == job_id).first()


def update_ingestion_job(
    db: Session,
    job_id: str,
    status: Optional[str] = None,
    progress: Optional[int] = None,
    files_processed: Optional[int] = None,
    chunks_created: Optional[int] = None,
    error_message: Optional[str] = None
) -> None:
    """Update ingestion job."""
    job = db.query(IngestionJob).filter(IngestionJob.job_id == job_id).first()
    if job:
        if status:
            job.status = status
        if progress is not None:
            job.progress = progress
        if files_processed is not None:
            job.files_processed = files_processed
        if chunks_created is not None:
            job.chunks_created = chunks_created
        if error_message is not None:
            job.error_message = error_message
        job.updated_at = datetime.utcnow()
        db.commit()


# ==================== OTP CRUD ====================

def create_otp(db: Session, user_id: str, code: str, 
               purpose: str = "email_verification", expires_minutes: int = 10) -> OTPCode:
    """Create OTP code."""
    # Invalidate old OTPs
    db.query(OTPCode).filter(
        OTPCode.user_id == user_id,
        OTPCode.purpose == purpose,
        OTPCode.is_used == False
    ).update({"is_used": True})
    
    db_otp = OTPCode(
        user_id=user_id,
        code=code,
        purpose=purpose,
        expires_at=datetime.utcnow() + timedelta(minutes=expires_minutes)
    )
    db.add(db_otp)
    db.commit()
    db.refresh(db_otp)
    return db_otp


def verify_otp_code(db: Session, user_id: str, code: str, 
                    purpose: str = "email_verification") -> bool:
    """Verify OTP code."""
    otp = db.query(OTPCode).filter(
        OTPCode.user_id == user_id,
        OTPCode.code == code,
        OTPCode.purpose == purpose,
        OTPCode.is_used == False,
        OTPCode.expires_at > datetime.utcnow()
    ).first()
    
    if otp:
        otp.is_used = True
        db.commit()
        return True
    return False