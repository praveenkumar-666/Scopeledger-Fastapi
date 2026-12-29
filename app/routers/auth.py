from fastapi import APIRouter,HTTPException,status,Depends
from .. import models,utils,oauth2,schema
from sqlalchemy.orm import Session
from ..database import get_db
from fastapi.security import OAuth2PasswordRequestForm

routers = APIRouter(
    prefix="/login",
    tags=["Login"]

)

@routers.post("/", response_model=schema.Token)
def user_login(user_credentials : OAuth2PasswordRequestForm = Depends(),db: Session = Depends(get_db)):
  user =  db.query(models.User).filter(models.User.username == user_credentials.username).first()
  if not user:
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials")
  if not utils.verify(user_credentials.password,user.password):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials")
  
  access_token = oauth2.create_access_token(data={"user_id":user.id})

  return {"access_token": access_token, "token_type": "bearer"}
