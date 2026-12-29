from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app.schema import User , WorkspaceMemberResponse
from app.oauth2 import get_current_user
from app.models import User, Workspace, WorkspaceMember
from app.dependencies import require_role
from app.audit import record_audit_log
from sqlalchemy.exc import SQLAlchemyError


routers  = APIRouter(tags=["workspace"],prefix="/workspaces")

VALID_ROLES ={ "viewer" , "editor" , "owner"}

class WorkspaceCreate(BaseModel):
    name : str

class MemberAdd(BaseModel):
    user_id : int
    role : str = "viewer"

class MemberRoleUpdate(BaseModel):
    role : str


@routers.post("/",status_code = status.HTTP_201_CREATED)
def create_worksapce(
                     payload : WorkspaceCreate,
                     db:Session = Depends(get_db),
                     current_user : User = Depends(get_current_user)
                     ):
    try:
        workspace = Workspace(name = payload.name, owner_id = current_user.id)
        db.add(workspace)
        db.flush()

        membership = WorkspaceMember(workspace_id = workspace.id,
                                     user_id = current_user.id,
                                     role = "owner")
        db.add(membership)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist workspace changes",
        )
    db.refresh(membership)
    return {"id": workspace.id, "name": workspace.name, "role": "owner"}

@routers.get("/")
def list_my_workspace(db:Session = Depends(get_db),
                      current_user : User = Depends(get_current_user)):
    rows = db.query(Workspace,WorkspaceMember.role).join(
        WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id).filter(
            WorkspaceMember.user_id == current_user.id
        ).all()

    return([
        {
            "id" : ws.id, "name" : ws.name , "role":role
        }
        for ws,role in rows
    ])

@routers.get("/{workspace_id}/members", response_model=list[WorkspaceMemberResponse])
def list_workspace_members(
    workspace_id: int,
    db: Session = Depends(get_db),
    _:WorkspaceMember = Depends(require_role("viewer")),
):
    return (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.id.asc())
        .all()
    )


@routers.post("/{workspace_id}/members",status_code=status.HTTP_201_CREATED)
def add_member(payload: MemberAdd,
               workspace_id: int = ...,
               db:Session = Depends(get_db),
               current_user: User = Depends(get_current_user),
               _: WorkspaceMember = Depends(require_role("owner")),
              ):
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Invalid Role")
    
    user = db.query(User).filter(User.id == payload.user_id).first()

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="User not found")
    
    existing = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id,
                                                WorkspaceMember.user_id == payload.user_id).first()

    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="user is already a member")
                
    member = WorkspaceMember(
        workspace_id = workspace_id,
        user_id = payload.user_id,
        role = payload.role
    )

    try:
        db.add(member)
        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="workspace_member",
            entity_id=payload.user_id,
            action="created",
            changes={"role": payload.role},
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist workspace member changes",
        )
    db.refresh(member)

    return {"user_id": member.user_id, "role": member.role}


@routers.patch("/{workspace_id}/members/{user_id}")
def update_member_role(
    payload : MemberRoleUpdate,
    workspace_id : int,
    user_id : int,
    current_user: User = Depends(get_current_user),
    db :Session = Depends(get_db),
    _ : WorkspaceMember = Depends(require_role("owner"))):

    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Invalid Role")

    member = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id
                                              , WorkspaceMember.user_id == user_id).first()

    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Member Not Found")

    if member.role == "owner" and payload.role != "owner":
        owner_count = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id,
                                                       WorkspaceMember.role == "owner").count()
        if owner_count <= 1:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Cannot demote the last owner of the workspace")

    try:
        old_role = member.role
        new_role = payload.role
        member.role = new_role
        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="workspace_member",
            entity_id=user_id,
            action="Updated",
            changes={"before": {"role": old_role}, "after": {"role": new_role}},
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist workspace member changes",
        )
    return {"user_id": member.user_id, "role": member.role}


@routers.delete("/{workspace_id}/members/{user_id}",status_code=status.HTTP_204_NO_CONTENT)
def delete_member(
    workspace_id : int,
    user_id : int,
    db :Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _ : WorkspaceMember = Depends(require_role("owner"))
    ):

    member = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id
                                              , WorkspaceMember.user_id == user_id).first()

    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Member Not Found")

    if member.role == "owner":
        owner_count = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id,
                                                       WorkspaceMember.role == "owner").count()
        if owner_count <= 1:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Cannot remove the last owner of the workspace")
    try:
        old_role = member.role
        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="workspace_member",
            entity_id=user_id,
            action="Deleted",
            changes={"before": {"role": old_role}},
        )
        db.delete(member)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist workspace member changes",
        )

