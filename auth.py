from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import get_db
from models import User
from security import hash_password

from fastapi.security import (
    OAuth2PasswordRequestForm,
    OAuth2PasswordBearer
)

from sqlalchemy import select
from jwt.exceptions import InvalidTokenError

from security import (
    verify_password,
    create_access_token,
    decode_access_token
)
router = APIRouter()


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=15, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str

    model_config = ConfigDict(from_attributes=True)


@router.post("/register", status_code=201, response_model=UserResponse)
def register(user: UserCreate, db: Session = Depends(get_db)):

    new_user = User(
        username=user.username.lower(),
        hashed_password=hash_password(user.password)
    )

    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    db.refresh(new_user)

    return new_user


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

DUMMY_HASH = hash_password("dummy-password")


@router.post("/login")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    user = db.scalar(
        select(User).where(
            User.username == form.username.lower()
        )
    )

    valid_password = verify_password(
        form.password,
        user.hashed_password if user else DUMMY_HASH
    )

    if user is None or not valid_password:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer"
    }


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):

    error = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])

    except (InvalidTokenError, ValueError, TypeError):
        raise error

    user = db.get(User, user_id)

    if user is None:
        raise error

    return user


@router.get("/me", response_model=UserResponse)
def read_me(
    current_user: User = Depends(get_current_user)
):

    return current_user