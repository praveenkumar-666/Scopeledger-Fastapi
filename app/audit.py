from datetime import datetime
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models import AuditLog


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def record_audit_log(
    db: Session,
    *,
    workspace_id: int,
    actor_id: Optional[int],
    entity_type: str,
    entity_id: str | int,
    action: str,
    changes: Optional[dict[str, Any]] = None,
) -> None:
    entry = AuditLog(
        workspace_id=workspace_id,
        actor_id=actor_id,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        changes=_json_safe(changes) if changes is not None else None,
    )
    db.add(entry)