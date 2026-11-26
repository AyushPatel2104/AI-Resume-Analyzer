from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.schemas import (
    AuthTokenResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    UserProfileUpdateRequest,
    UserPublic,
)
from app.services.account import change_user_password, delete_user_account, update_user_profile
from app.services.auth import (
    TOKEN_TYPE,
    create_access_token,
    hash_password,
    normalize_email,
    parse_verified_access_token,
    validate_password_strength,
    verify_password,
)
from app.services.auth_cookie import clear_auth_access_cookie, set_auth_access_cookie
from app.services.csrf import CSRF_RESPONSE_HEADER, issue_csrf_token
from app.services.csrf_request import resolve_session_access_token
from app.services.origin_validation import request_has_trusted_origin

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def _finalize_auth_session(response: Response, settings: Settings, access_token: str) -> None:
    """Issue HttpOnly auth cookie and CSRF header, or fail closed if CSRF cannot be issued."""
    try:
        csrf_token = issue_csrf_token(settings, access_token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not establish session security.",
        ) from exc
    if not csrf_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not establish session security.",
        )
    set_auth_access_cookie(response, settings, access_token)
    response.headers[CSRF_RESPONSE_HEADER] = csrf_token


def _token_response(settings: Settings, user: User) -> tuple[AuthTokenResponse, str]:
    access_token = create_access_token(settings, user.id)
    body = AuthTokenResponse(
        access_token=access_token,
        token_type=TOKEN_TYPE,
        user=_user_public(user),
    )
    return body, access_token


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Create account and issue cookie + CSRF, or fail closed without setting the auth cookie.

    If CSRF issuance fails after the user row is committed, the client receives 503 with no
    session cookie; the account exists. Recovery: call ``POST /auth/login`` with the same
    credentials (do not repeat register, which returns 409).
    """
    validate_password_strength(body.password)
    email = normalize_email(body.email)

    user = User(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip() if body.full_name else None,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc
    db.refresh(user)
    token_body, access_token = _token_response(settings, user)
    _finalize_auth_session(response, settings, access_token)
    return token_body


@router.post("/login", response_model=AuthTokenResponse)
def login(
    body: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    email = normalize_email(body.email)
    user = db.query(User).filter(User.email == email).one_or_none()
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token_body, access_token = _token_response(settings, user)
    _finalize_auth_session(response, settings, access_token)
    return token_body


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, settings: Settings = Depends(get_settings)) -> None:
    """Stateless JWT logout — clears HttpOnly auth cookie only.

    CSRF tokens are stateless (C1); no server-side revocation on logout. Clients must
    discard any stored CSRF token when the session ends (C3 will require a fresh token
    after the next login/register).
    """
    clear_auth_access_cookie(response, settings)
    return None


@router.get("/csrf")
def csrf_refresh(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Re-issue CSRF header for the current session (credentialed browser clients)."""
    if not request_has_trusted_origin(request, settings):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-site request rejected.")
    access_token = resolve_session_access_token(request, settings)
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")
    parsed_user = parse_verified_access_token(settings, access_token)
    if not parsed_user or parsed_user[0] != current_user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")
    csrf_token = issue_csrf_token(settings, access_token)
    if not csrf_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not establish session security.",
        )
    response.headers[CSRF_RESPONSE_HEADER] = csrf_token
    return {"status": "ok"}


@router.get("/me", response_model=UserPublic)
def me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return _user_public(current_user)


@router.patch("/me", response_model=UserPublic)
def patch_me(
    body: UserProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserPublic:
    updated = update_user_profile(db, current_user, body.full_name)
    return _user_public(updated)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> None:
    """Update password and rotate the current browser session cookie.

    JWTs remain valid until expiry; other clients or tabs with an older token are not
    globally revoked until that token expires or they obtain a new session.
    """
    change_user_password(db, current_user, body.current_password, body.new_password)
    access_token = create_access_token(settings, current_user.id)
    _finalize_auth_session(response, settings, access_token)
    return None


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    response: Response,
    body: DeleteAccountRequest = Body(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> None:
    """Permanently delete the authenticated account after password confirmation.

    Storage deletion runs before the database user delete and is not transactional
    with it. Partial storage removal or a DB failure after blobs are deleted may
    require a retry; see ``delete_user_account`` for details.
    """
    delete_user_account(db, settings, current_user, body.password)
    clear_auth_access_cookie(response, settings)
    return None
