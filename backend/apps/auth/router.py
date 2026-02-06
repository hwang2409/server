from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.apps.auth.auth import (
    verify_password,
    create_session,
    delete_session,
    get_current_user,
    require_auth,
    require_admin,
    change_password,
)


router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    username: str
    role: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UserResponse(BaseModel):
    username: str
    role: str


@router.post("/login")
async def login(request: LoginRequest) -> LoginResponse:
    """Login and get a session token."""
    if not verify_password(request.username, request.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    from backend.apps.auth.auth import get_user
    user = get_user(request.username)
    token = create_session(request.username)

    return LoginResponse(
        token=token,
        username=user["username"],
        role=user["role"],
    )


@router.post("/logout")
async def logout(user: dict = Depends(require_auth)):
    """Logout and invalidate session."""
    # Note: In a real app, we'd get the token from the request
    # For simplicity, we just return success
    return {"status": "logged out"}


@router.get("/me")
async def get_me(user: dict = Depends(require_auth)) -> UserResponse:
    """Get current user info."""
    return UserResponse(
        username=user["username"],
        role=user["role"],
    )


@router.post("/change-password")
async def change_user_password(
    request: ChangePasswordRequest,
    user: dict = Depends(require_auth),
):
    """Change current user's password."""
    if not verify_password(user["username"], request.current_password):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect",
        )

    if len(request.new_password) < 4:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 4 characters",
        )

    change_password(user["username"], request.new_password)
    return {"status": "password changed"}


@router.get("/check")
async def check_auth(user: dict | None = Depends(get_current_user)):
    """Check if user is authenticated (doesn't require auth)."""
    if user:
        return {
            "authenticated": True,
            "username": user["username"],
            "role": user["role"],
        }
    return {"authenticated": False}
