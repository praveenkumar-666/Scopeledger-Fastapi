from . import models,oauth2
from enum import IntEnum
from typing import Callable
from fastapi import Depends, HTTPException, Path, status
from sqlalchemy.orm import Session
from .database import get_db


class RoleRank(IntEnum):
    viewer = 1
    editor = 2
    owner = 3

def get_workspace_membership(
    workspace_id: int = Path(..., gt=0),
    current_user: models.User = Depends(oauth2.get_current_user),
    db: Session = Depends(get_db),
) -> models.WorkspaceMember:

    workspace_exists = db.query(models.Workspace.id).filter(models.Workspace.id == workspace_id).first()
    if workspace_exists is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Workspace Not Found")

    membership = db.query(models.WorkspaceMember).filter(
        models.WorkspaceMember.workspace_id == workspace_id,
        models.WorkspaceMember.user_id == current_user.id,).first()
    
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Workspace Not Found")

    return membership

def require_role(min_role: str) -> Callable:
    
    try:
        required_rank = RoleRank[min_role]
    except KeyError as exc:
        raise ValueError(f"Unsupported workspace role: {min_role}") from exc

    def _dependency(
        membership: models.WorkspaceMember = Depends(get_workspace_membership),
    ) -> models.WorkspaceMember:
        try:
            current_rank = RoleRank[membership.role]
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Invalid workspace member role configuration",
            ) from exc

        if current_rank < required_rank:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires '{min_role}' role or higher",
            )
        return membership

    return _dependency

