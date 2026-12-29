from .. import schema,models,utils,database
from sqlalchemy.orm import Session
from ..database import get_db
from fastapi import HTTPException,status,Depends,APIRouter
from sqlalchemy.exc import IntegrityError

routers = APIRouter(
    tags=["Users"],
    prefix="/users"
)


@routers.post("/",status_code=status.HTTP_201_CREATED,response_model=schema.UserOut)
def create_user(user : schema.User,db: Session = Depends(get_db)):
    hashed_password = utils.hash(user.password)

    payload = user.model_dump() if hasattr(user, "model_dump") else user.dict()
    payload["password"] = hashed_password
    new_user = models.User(**payload)
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this username already exists",
        ) from exc
    db.refresh(new_user)    
    return new_user

@routers.get("/{id}",response_model=schema.UserOut)
def get_user(id:int,db: Session = Depends(get_db)):
   user = db.query(models.User).filter(models.User.id == id).first()

   if not user:
       raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"The user with id :{id} doesn't exists")

   return user