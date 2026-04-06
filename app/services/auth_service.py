from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def sync_user(
    db: Session,
    *,
    firebase_uid: str,
    name: str | None = None,
    phone: str | None = None,
) -> User:
    user = db.scalar(select(User).where(User.firebase_uid == firebase_uid))
    if user is None:
        user = User(
            firebase_uid=firebase_uid,
            name=name,
            phone=phone,
        )
        db.add(user)
    else:
        if name is not None:
            user.name = name
        if phone is not None:
            user.phone = phone

    db.commit()
    db.refresh(user)
    return user
