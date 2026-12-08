import secrets
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import delete
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, AuthSession
from .config import JWT_SECRET

SECRET = JWT_SECRET or secrets.token_urlsafe(48)
if len(SECRET) < 32:
    raise RuntimeError('JWT_SECRET must contain at least 32 characters')
ph = PasswordHasher()
bearer = OAuth2PasswordBearer(tokenUrl='/api/auth/login')
def hash_password(password):
    return ph.hash(password)
def verify_password(password, hashed):
    try:
        return ph.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False
DUMMY = hash_password(secrets.token_urlsafe(32))
def token(user, db):
    now = int(datetime.now(timezone.utc).timestamp())
    expiry = now + 3600
    session_id = secrets.token_hex(32)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    db.add(AuthSession(id=session_id, user_id=user.id, expires_at=expiry))
    db.commit()
    return jwt.encode({'sub': str(user.id), 'exp': expiry, 'iss':'stockflow', 'jti':session_id}, SECRET, algorithm='HS256')

def active_session(value: str = Depends(bearer), db: Session = Depends(get_db)):
    try:
        claims = jwt.decode(value, SECRET, algorithms=['HS256'], issuer='stockflow',
                            options={'require':['sub','exp','iss','jti']})
        session = db.get(AuthSession, claims['jti'])
        if not session or session.user_id != int(claims['sub']) or session.expires_at <= int(datetime.now(timezone.utc).timestamp()):
            raise ValueError()
        user = db.get(User, session.user_id)
        if not user or not user.active:
            raise ValueError()
        return session
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(401, 'Invalid or expired session', headers={'WWW-Authenticate':'Bearer'})

def current_user(session: AuthSession = Depends(active_session), db: Session = Depends(get_db)):
    return db.get(User, session.user_id)

def require(*roles):
    def check(user: User = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, 'Your role cannot perform this action')
        return user
    return check
