"""
Authentication system with:
- Manual registration
- Login
- OTP (Google Authenticator)
- Google OAuth (secure verification)
"""

import os
import pyotp
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from database.database import get_db
from database import crud
from database.models import User
from config.settings import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7


# =========================
# Models
# =========================

class UserRegister(BaseModel):
    email: str
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    email: str
    password: str


class OTPVerify(BaseModel):
    token: str


class GoogleAuthRequest(BaseModel):
    credential: str  # Google ID token


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    otp_enabled: bool


# =========================
# JWT Helpers
# =========================

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def get_current_user(
    token_data: dict = Depends(verify_token),
    db: Session = Depends(get_db)
):
    email = token_data.get("sub")
    user = crud.get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# =========================
# Manual Registration
# =========================

@router.post("/register")
async def register(user_data: UserRegister, db: Session = Depends(get_db)):
    existing = crud.get_user_by_email(db, user_data.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = crud.create_user(
        db,
        email=user_data.email,
        password=user_data.password,
        auth_type="manual",
        otp_secret=pyotp.random_base32()
    )

    return {
        "message": "Registration successful",
        "user_id": user.id,
        "email": user.email
    }


# =========================
# Manual Login
# =========================

@router.post("/login")
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = crud.get_user_by_email(db, user_data.email)

    if not user or user.auth_type != "manual":
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not crud.verify_password(user_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user.otp_enabled:
        temp_token = create_access_token(
            {"sub": user.email, "type": "otp_pending"},
            expires_delta=timedelta(minutes=5)
        )
        return {
            "temp_token": temp_token,
            "otp_required": True
        }

    access_token = create_access_token({"sub": user.email, "type": "access"})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": user.email,
        "otp_enabled": False
    }


# =========================
# OTP Setup
# =========================

@router.post("/otp/setup")
async def setup_otp(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.auth_type != "manual":
        raise HTTPException(status_code=400, detail="OTP only available for manual auth")

    secret = current_user.otp_secret or pyotp.random_base32()
    current_user.otp_secret = secret
    db.commit()

    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(
        name=current_user.email,
        issuer_name=settings.APP_NAME
    )

    qr = qrcode.make(uri)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode()

    return {
        "secret": secret,
        "qr_code": f"data:image/png;base64,{qr_base64}"
    }


# =========================
# OTP Verify
# =========================

@router.post("/otp/verify", response_model=TokenResponse)
async def verify_otp(
    otp_data: OTPVerify,
    request: Request,
    db: Session = Depends(get_db)
):
    auth_header = request.headers.get("authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Temp token required")

    temp_token = auth_header.split(" ")[1]

    try:
        payload = jwt.decode(
            temp_token,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("type") != "otp_pending":
            raise HTTPException(status_code=401, detail="Invalid token type")

        email = payload.get("sub")
        user = crud.get_user_by_email(db, email)

        totp = pyotp.TOTP(user.otp_secret)
        if not totp.verify(otp_data.token):
            raise HTTPException(status_code=401, detail="Invalid OTP")

        crud.update_user_otp(db, user.id, user.otp_secret, enabled=True)

        access_token = create_access_token({"sub": email, "type": "access"})

        return TokenResponse(
            access_token=access_token,
            user_id=user.id,
            email=user.email,
            otp_enabled=True
        )

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# =========================
# Google OAuth (Secure)
# =========================

@router.post("/google", response_model=TokenResponse)
async def google_auth(data: GoogleAuthRequest, db: Session = Depends(get_db)):
    try:
        idinfo = id_token.verify_oauth2_token(
            data.credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID
        )

        email = idinfo["email"]

        user = crud.get_user_by_email(db, email)

        if not user:
            user = crud.create_user(
                db,
                email=email,
                password=None,
                auth_type="google"
            )

        access_token = create_access_token({"sub": email, "type": "access"})

        return TokenResponse(
            access_token=access_token,
            user_id=user.id,
            email=user.email,
            otp_enabled=False
        )

    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Google token")


# =========================
# Me
# =========================

@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return {
        "user_id": current_user.id,
        "email": current_user.email,
        "auth_type": current_user.auth_type,
        "otp_enabled": current_user.otp_enabled,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None
    }


@router.post("/logout")
async def logout():
    return {"message": "Logged out successfully"}
