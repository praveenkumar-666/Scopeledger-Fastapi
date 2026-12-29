from fastapi import FastAPI
from pydantic import BaseModel
from . import models
from .database import engine
from .routers import users,tasks,auth,workspaces,audit_logs

app = FastAPI()
models.Base.metadata.create_all(bind=engine)
    
app.include_router(users.routers)
app.include_router(tasks.routers)
app.include_router(auth.routers)
app.include_router(workspaces.routers)
app.include_router(audit_logs.router)

@app.get("/")
def root():
    return{"message" : "Welcome to To-DO App"} 



