from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from .. import models, oauth2, schema
from ..audit import record_audit_log
from ..database import get_db
from sqlalchemy.exc import SQLAlchemyError
from ..dependencies import require_role


routers = APIRouter(
    tags=["Tasks"],
    prefix="/workspaces/{workspace_id}/tasks",
)


@routers.get("/", response_model=List[schema.TaskResponse])
def get_tasks(
    workspace_id: int,
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1),
    skip: int = Query(0, ge=0),
    search: Optional[str] = Query(""),
    _: models.WorkspaceMember = Depends(require_role("viewer")),
):
    return (
        db.query(models.Task)
        .filter(
            models.Task.workspace_id == workspace_id,
            models.Task.task.contains(search or ""),
        )
        .order_by(models.Task.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@routers.get("/{id}", response_model=schema.TaskResponse)
def get_specific_task(
    workspace_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    _: models.WorkspaceMember = Depends(require_role("viewer")),
):
    task = (
        db.query(models.Task)
        .filter(
            models.Task.id == task_id,
            models.Task.workspace_id == workspace_id,
        )
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The task with the id:{task_id} doesn't exist",
        )
    return task


@routers.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=schema.TaskResponse,
)
def create_task(
    workspace_id: int,
    task: schema.CreateTask,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(oauth2.get_current_user),
    _: models.WorkspaceMember = Depends(require_role("editor")),
):
    payload = task.model_dump() if hasattr(task, "model_dump") else task.dict()
    audit_payload = (
        task.model_dump(mode="json")
        if hasattr(task, "model_dump")
        else task.dict()
    )
    new_task = models.Task(
        user_id=current_user.id,
        created_by=current_user.id,
        workspace_id=workspace_id,
        **payload,
    )

    try:
        db.add(new_task)
        db.flush()  

        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="task",
            entity_id=new_task.id,
            action="created",
            changes={"after": audit_payload},
        )

        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist task changes",
        )

    db.refresh(new_task)
    return new_task


@routers.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    workspace_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(oauth2.get_current_user),
    _: models.WorkspaceMember = Depends(require_role("owner")),
):
    task_query = db.query(models.Task).filter(
        models.Task.id == task_id,
        models.Task.workspace_id == workspace_id,
    )
    task = task_query.first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The task with the id:{task_id} doesn't exist",
        )

    try:
        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="task",
            entity_id=task.id,
            action="deleted",
            changes={"before": {"task": task.task}},
        )
        task_query.delete(synchronize_session=False)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist task changes",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routers.put("/{id}", response_model=schema.TaskResponse)
def update_task(
    workspace_id: int,
    task_id: int,
    updated_task: schema.CreateTask,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(oauth2.get_current_user),
    _: models.WorkspaceMember = Depends(require_role("editor")),
):
    task_query = db.query(models.Task).filter(
        models.Task.id == task_id,
        models.Task.workspace_id == workspace_id,
    )
    task = task_query.first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The task with the id:{task_id} doesn't exist",
        )

    try:
        payload = (
            updated_task.model_dump()
            if hasattr(updated_task, "model_dump")
            else updated_task.dict()
        )
        audit_payload = (
            updated_task.model_dump(mode="json")
            if hasattr(updated_task, "model_dump")
            else updated_task.dict()
        )
        before_data = {key: getattr(task, key) for key in payload}
        before_data = {
            key: value.isoformat() if hasattr(value, "isoformat") else value
            for key, value in before_data.items()
        }
        task_query.update(payload, synchronize_session=False)
        record_audit_log(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            entity_type="task",
            entity_id=task.id,
            action="updated",
            changes={"before": before_data, "after": audit_payload},
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist task changes",
        )
    return task_query.first()
