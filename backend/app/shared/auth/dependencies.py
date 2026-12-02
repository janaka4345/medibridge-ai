import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.users.models import User
from app.shared.config import Settings, get_settings
from app.shared.db.dependencies import get_async_db


@dataclass(frozen=True)
class AuthenticatedUser:
    id: uuid.UUID
    display_name: str

    @classmethod
    def from_model(cls, user: User) -> "AuthenticatedUser":
        return cls(id=user.id, display_name=user.display_name)


def _decode_jwt(token: str, settings: Settings) -> uuid.UUID:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        sub = payload.get("sub")
        if not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )
        return uuid.UUID(str(sub))
    except (JWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        ) from exc


async def get_current_user(
    db: AsyncSession = Depends(get_async_db),
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    user_id: uuid.UUID | None = None

    if settings.auth_mode == "jwt":
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token"
            )
        user_id = _decode_jwt(authorization.removeprefix("Bearer ").strip(), settings)
    else:
        user_id = uuid.UUID(settings.dev_user_id)

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
        )
    return AuthenticatedUser.from_model(user)


def require_matching_user(
    path_user_id: uuid.UUID, current_user: AuthenticatedUser
) -> None:
    if path_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid user"
        )
