from fastapi import Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import User


class RedirectToLogin(Exception):
    pass


def get_db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_login(request: Request) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise RedirectToLogin()
    db: Session = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            raise RedirectToLogin()
        return user
    finally:
        db.close()


async def redirect_to_login_handler(request: Request, exc: RedirectToLogin):
    return RedirectResponse(url="/login", status_code=303)
