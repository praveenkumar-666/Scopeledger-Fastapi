from jose import JWTError,jwt
from fastapi.security import OAuth2PasswordBearer
from datetime import datetime,timedelta
from . import schema,database,models
from fastapi import HTTPException,status,Depends
from sqlalchemy.orm import Session
from .config import settings

oauth2_scheme = OAuth2PasswordBearer("login")

SECRET_KEY = settings.secret_key
ALGORITHM = settings.algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes

def create_access_token(data:dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp":expire})
    encode_JWT = jwt.encode(to_encode,SECRET_KEY,algorithm=ALGORITHM)
    return encode_JWT

def verify_access_token(token:str,credential_exception):
    try:
        payload = jwt.decode(token,SECRET_KEY,algorithms=[ALGORITHM])
        id:str = payload.get('user_id')

        if id is None:
            raise credential_exception
        token_data = schema.TokenData(id=str(id))

        return token_data
    except JWTError:
        raise credential_exception

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(database.get_db)):
    credentials_exception = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED , 
                                          detail= "could not validate the credentials",
                                          headers={"WWW-Authenticate" : "Bearer"})

    token = verify_access_token(token,credentials_exception)
    if token.id is None:
        raise credentials_exception

    try:
        token_id = int(token.id)
    except (TypeError, ValueError):
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == token_id).first()
    if user is None:
        raise credentials_exception

    return user