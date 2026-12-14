"""Authentication and role-based authorization dependencies."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.enums import UserRole
from backend.app.models.user import User
from backend.app.utils.security import decode_access_token


bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the active user identified by a valid bearer token."""
    if credentials is None:
        raise _unauthorized()

    try:
        payload = decode_access_token(credentials.credentials)
    except JWTError as exc:
        raise _unauthorized() from exc

    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise _unauthorized()
    try:
        user_id = int(subject)
    except ValueError as exc:
        raise _unauthorized() from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


def require_roles(*roles: str | UserRole) -> Callable[..., User]:
    """Return a dependency that permits only the specified account roles."""
    allowed = {
        role.value if isinstance(role, UserRole) else role
        for role in roles
    }
    valid_roles = {role.value for role in UserRole}
    if not allowed or not allowed.issubset(valid_roles):
        raise ValueError("At least one valid user role must be specified.")

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return current_user

    return role_dependency
