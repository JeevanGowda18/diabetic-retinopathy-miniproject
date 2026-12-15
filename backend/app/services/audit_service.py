"""Audit trail service for staff actions."""
from typing import Optional

from app.db import db
from app.models import StaffAction


def record_action(actor_id: int, actor_role: str, action: str,
                  target_type: Optional[str] = None, target_id: Optional[str] = None,
                  details: Optional[str] = None):
    entry = StaffAction(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action[:100],
        target_type=target_type,
        target_id=target_id,
        details=details,
    )
    db.session.add(entry)
    db.session.commit()
    return entry
