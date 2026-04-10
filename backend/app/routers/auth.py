"""
Authentication router.

Endpoints:
  POST /auth/login       – username + password (form) → JWT access token
  POST /auth/login/json  – username + password (JSON) → JWT access token
  GET  /auth/me          – returns current user profile
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.config import settings
from app.core.rbac import get_allowed_collections
from app.core.security import create_access_token
from app.database import get_db
from app.models.user import User
from app.schemas.user import Token, UserLogin, UserResponse
from app.services.auth_service import authenticate_user, get_current_active_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_token(user: User) -> Token:
    """Create a JWT token and UserResponse for a successfully authenticated user."""
    access_token = create_access_token(
        subject=user.username,
        role=user.role,
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    user_response = UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        department=user.department,
        is_active=user.is_active,
        created_at=user.created_at,
        accessible_collections=get_allowed_collections(user.role),
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_response,
    )


@router.post("/login", response_model=Token, summary="Login with form data")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    conn=Depends(get_db),
) -> Token:
    user = authenticate_user(conn, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _build_token(user)


@router.post("/login/json", response_model=Token, summary="Login with JSON body")
async def login_json(
    credentials: UserLogin,
    conn=Depends(get_db),
) -> Token:
    user = authenticate_user(conn, credentials.username, credentials.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _build_token(user)


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
async def get_me(current_user: User = Depends(get_current_active_user)) -> UserResponse:
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        role=current_user.role,
        department=current_user.department,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        accessible_collections=get_allowed_collections(current_user.role),
    )
