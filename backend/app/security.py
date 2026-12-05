import os, secrets
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from .db import get_db
from .models import User

SECRET = os.getenv('JWT_SECRET') or secrets.token_urlsafe(48)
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
def token(user):
    return jwt.encode({'sub': str(user.id), 'exp': datetime.now(timezone.utc)+timedelta(hours=1), 'iss':'stockflow'}, SECRET, algorithm='HS256')
def current_user(value: str = Depends(bearer), db: Session = Depends(get_db)):
    try:
        claims = jwt.decode(value, SECRET, algorithms=['HS256'], issuer='stockflow', options={'require':['sub','exp','iss']})
        user = db.get(User, int(claims['sub']))
        if not user or not user.active:
            raise ValueError()
        return user
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(401, 'Invalid or expired session', headers={'WWW-Authenticate':'Bearer'})
def require(*roles):
    def check(user: User = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, 'Your role cannot perform this action')
        return user
    return check
