import uuid

from sqlalchemy.orm import Session

from app.features.users.models import User
from app.shared.config import get_settings


def ensure_dev_user(db: Session) -> User:
    settings = get_settings()
    user_id = uuid.UUID(settings.dev_user_id)
    user = db.get(User, user_id)
    if user is None:
        user = User(id=user_id, display_name=settings.dev_user_display_name)
        db.add(user)
        db.commit()
        db.refresh(user)
    elif user.display_name != settings.dev_user_display_name:
        user.display_name = settings.dev_user_display_name
        db.commit()
        db.refresh(user)
    return user
