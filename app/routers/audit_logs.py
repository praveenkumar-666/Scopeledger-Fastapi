from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models, schema
from app.database import get_db
from app.dependencies import require_role  
router = APIRouter(
    prefix="/workspaces/{workspace_id}/audit-logs",
    tags=["Audit Logs"],
)


@router.get("/", response_model=schema.AuditLogListResponse)
def list_audit_logs(
    workspace_id: int,
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    actor_id: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: models.WorkspaceMember = Depends(require_role("owner")),
):
    query = db.query(models.AuditLog).filter(
        models.AuditLog.workspace_id == workspace_id
    )

    if action is not None:
        query = query.filter(models.AuditLog.action == action)
    if entity_type is not None:
        query = query.filter(models.AuditLog.entity_type == entity_type)
    if actor_id is not None:
        query = query.filter(models.AuditLog.actor_id == actor_id)

    total = query.count()
    items = (
        query.order_by(models.AuditLog.created_at.desc(), models.AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return schema.AuditLogListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )