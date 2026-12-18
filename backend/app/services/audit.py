from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.operations import AuditLog, Notification


def log_audit(
    db: Session,
    *,
    user_id: Optional[int],
    user_email: Optional[str],
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        user_email=user_email,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    target_role: Optional[str] = None,
    target_user_id: Optional[int] = None,
    category: str,
    severity: str,
    title: str,
    message: str,
    dedup_key: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
) -> Optional[Notification]:
    """Create a role/user notification while avoiding duplicates via dedup_key."""
    if dedup_key:
        existing = db.execute(select(Notification).where(Notification.dedup_key == dedup_key)).scalar_one_or_none()
        if existing is not None:
            return None

    notif = Notification(
        target_role=target_role,
        target_user_id=target_user_id,
        category=category,
        severity=severity,
        title=title,
        message=message,
        dedup_key=dedup_key,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(notif)
    return notif
