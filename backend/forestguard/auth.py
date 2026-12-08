from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import AUTH_SECRET
from .db import User, get_db
from .schemas import Credentials, Profile, SessionResponse

router = APIRouter(prefix="/auth", tags=["Accounts"])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHash.recommended()
dummy_hash = hasher.hash("dummy value used for timing")
Db = Annotated[Session, Depends(get_db)]


def optional_user(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User | None:
    if credentials is None:
        return None
    try:
        identity = jwt.decode(credentials.credentials, AUTH_SECRET, algorithms=["HS256"],
                              options={"require": ["exp", "sub"]}, audience="forestguard")
        user = db.get(User, int(identity["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if not user:
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    return user


def require_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if not user:
        raise HTTPException(401, "Please sign in to continue.")
    return user


OptionalUser = Annotated[User | None, Depends(optional_user)]
CurrentUser = Annotated[User, Depends(require_user)]


def sign_in(user: User) -> SessionResponse:
    token = jwt.encode({"sub": str(user.id), "aud": "forestguard",
                        "exp": datetime.now(timezone.utc) + timedelta(hours=12)}, AUTH_SECRET, algorithm="HS256")
    return SessionResponse(access_token=token, user=Profile.model_validate(user))


@router.post("/register", response_model=SessionResponse, status_code=201)
def register(body: Credentials, db: Db):
    user = User(email=body.email.casefold(), password_hash=hasher.hash(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already uses this email address.") from None
    return sign_in(user)


@router.post("/login", response_model=SessionResponse)
def login(body: Credentials, db: Db):
    user = db.scalar(select(User).where(User.email == body.email.casefold()))
    if not hasher.verify(body.password, user.password_hash if user else dummy_hash) or not user:
        raise HTTPException(401, "The email or password is incorrect.")
    return sign_in(user)


@router.get("/me", response_model=Profile)
def me(user: CurrentUser):
    return user
