"""Notification service — screening events for the notification bell.

Every notification is produced by a *real* event that happened in the
application (a screening was run, a doctor opened a review, a doctor made a
decision). Nothing is ever seeded or invented.

Two rules are enforced here:

  * **No duplicates** — each (event, audience) pair has a unique
    ``dedupe_key``; a second attempt to record the same event is ignored.
  * **Honest targeting** — a notification is only shown to the user (or the
    role) it was addressed to, so patient information is not leaked to
    unrelated accounts.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import or_

from app.db import db
from app.models import (
    Notification, NotificationRead, Patient, Screening, User,
)

#: Event type constants (mirrored on the model).
TYPE_SCREENING_COMPLETED = Notification.TYPE_SCREENING_COMPLETED
TYPE_PENDING_DOCTOR_REVIEW = Notification.TYPE_PENDING_DOCTOR_REVIEW
TYPE_DOCTOR_APPROVAL = Notification.TYPE_DOCTOR_APPROVAL
TYPE_FLAGGED_FOR_REVIEW = Notification.TYPE_FLAGGED_FOR_REVIEW


def _now() -> datetime:
    return datetime.now(timezone.utc)


def visible_notifications(user):
    """All notifications this user is allowed to see (newest first)."""
    if user is None:
        return []
    return (
        Notification.query.filter(
            or_(
                Notification.target_user_id == user.id,
                (Notification.target_user_id.is_(None)) & (Notification.target_role == user.role),
                (Notification.target_user_id.is_(None)) & (Notification.target_role.is_(None)),
            )
        )
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .all()
    )


def read_notification_ids(user, notification_ids=None):
    """The ids of the notifications this user has already read."""
    if user is None:
        return set()
    q = NotificationRead.query.filter_by(user_id=user.id)
    if notification_ids is not None:
        q = q.filter(NotificationRead.notification_id.in_(list(notification_ids)))
    return {row.notification_id for row in q.all()}


def unread_count(user) -> int:
    if user is None:
        return 0
    visible = visible_notifications(user)
    if not visible:
        return 0
    read_ids = read_notification_ids(user, [n.id for n in visible])
    return sum(1 for n in visible if n.id not in read_ids)


def mark_read(user, notification) -> bool:
    """Mark one notification as read for this user. True if it changed."""
    if user is None or notification is None:
        return False
    existing = NotificationRead.query.filter_by(
        notification_id=notification.id, user_id=user.id).first()
    if existing is not None:
        return False
    db.session.add(NotificationRead(
        notification_id=notification.id, user_id=user.id, read_at=_now()))
    return True


def mark_all_read(user) -> int:
    """Mark every visible notification as read for this user."""
    if user is None:
        return 0
    visible = visible_notifications(user)
    if not visible:
        return 0
    read_ids = read_notification_ids(user, [n.id for n in visible])
    count = 0
    for notification in visible:
        if notification.id in read_ids:
            continue
        db.session.add(NotificationRead(
            notification_id=notification.id, user_id=user.id, read_at=_now()))
        count += 1
    return count


def _target_rows(base_key, targets):
    """Turn ``("user", 3)`` / ``("role", "admin")`` targets into row kwargs."""
    rows = []
    for kind, value in targets:
        if kind == "user" and value:
            rows.append({
                "target_user_id": int(value),
                "target_role": None,
                "dedupe_key": f"{base_key}:u{value}",
            })
        elif kind == "role" and value:
            rows.append({
                "target_user_id": None,
                "target_role": str(value),
                "dedupe_key": f"{base_key}:r{value}",
            })
    return rows


def notify(event_type: str, title: str, description: str, targets,
           screening: Screening = None, patient: Patient = None,
           link: str = None, actor_name: str = None,
           dedupe_base: str = None) -> list:
    """Create one notification per audience.

    ``targets`` is a list of ``("user", user_id)`` / ``("role", role)`` pairs.
    Returns the notifications that were actually created (empty when every
    notification for this event already existed).
    """
    rows = _target_rows(dedupe_base or f"{event_type}:{screening.id if screening else 'global'}",
                        targets)
    if not rows:
        return []

    created = []
    for row in rows:
        # Duplicate guard: the same event must never be stored twice.
        if Notification.query.filter_by(dedupe_key=row["dedupe_key"]).first() is not None:
            continue
        notification = Notification(
            type=event_type,
            title=title[:200],
            description=description,
            screening_id=screening.id if screening else None,
            patient_id=patient.id if patient else (screening.patient_id if screening else None),
            link=link or (f"/screenings/{screening.id}" if screening else None),
            actor_name=actor_name,
            **row,
        )
        db.session.add(notification)
        created.append(notification)
    if created:
        db.session.commit()
    return created


def _doctor_for_patient(patient):
    if patient is None or not patient.doctor_id:
        return None
    return User.query.get(patient.doctor_id)


def notify_screening_completed(screening: Screening, actor=None) -> list:
    """A screening finished the AI pipeline and is waiting for a doctor."""
    if screening is None:
        return []
    patient = screening.patient
    prediction = screening.prediction
    stage = prediction.class_label if prediction else "no AI result"
    confidence = f"{prediction.confidence * 100:.1f}%" if prediction and prediction.confidence else "n/a"

    targets = [("role", "admin")]
    doctor = _doctor_for_patient(patient)
    if doctor is not None:
        targets.append(("user", doctor.id))

    description = (
        f"Screening {screening.screening_id} for patient {patient.patient_id if patient else 'n/a'} "
        f"completed the AI stage (AI suggestion: {stage}, confidence {confidence}). "
        f"It is now Pending Doctor Review — the AI result is not a confirmed diagnosis."
    )
    return notify(
        TYPE_SCREENING_COMPLETED,
        "New screening completed",
        description,
        targets,
        screening=screening,
        patient=patient,
        actor_name=actor.name if actor is not None else None,
        dedupe_base=f"completed:{screening.id}",
    )


def notify_pending_doctor_review(screening: Screening, actor=None) -> list:
    """The screening is in the doctor's queue awaiting verification."""
    if screening is None:
        return []
    patient = screening.patient
    targets = [("role", "admin")]
    doctor = _doctor_for_patient(patient)
    if doctor is not None:
        targets.append(("user", doctor.id))

    description = (
        f"Screening {screening.screening_id} for patient {patient.patient_id if patient else 'n/a'} "
        f"is pending doctor verification. A doctor must confirm, modify or reject the AI "
        f"result before it can be treated as verified."
    )
    return notify(
        TYPE_PENDING_DOCTOR_REVIEW,
        "Screening pending doctor verification",
        description,
        targets,
        screening=screening,
        patient=patient,
        actor_name=actor.name if actor is not None else None,
        dedupe_base=f"pending:{screening.id}",
    )


def notify_doctor_decision(screening: Screening, doctor, decision: str) -> list:
    """A doctor recorded a final decision on a screening."""
    if screening is None or doctor is None:
        return []
    patient = screening.patient
    targets = [("role", "admin")]
    uploader_id = screening.uploaded_by
    if uploader_id and uploader_id != doctor.id:
        targets.append(("user", uploader_id))
    assigned = _doctor_for_patient(patient)
    if assigned is not None and assigned.id != doctor.id:
        targets.append(("user", assigned.id))

    if decision == "confirmed":
        title = "Doctor approval completed"
        description = (
            f"Dr {doctor.name} confirmed the AI result for screening {screening.screening_id} "
            f"(patient {patient.patient_id if patient else 'n/a'}). The result is now "
            f"doctor-verified."
        )
        event_type = TYPE_DOCTOR_APPROVAL
    elif decision == "modified":
        title = "Doctor approval completed"
        from app.models import DoctorReview
        review = DoctorReview.query.filter_by(
            screening_id=screening.id, doctor_id=doctor.id).first()
        grade = review.doctor_grade_label if review else None
        description = (
            f"Dr {doctor.name} reviewed screening {screening.screening_id} "
            f"(patient {patient.patient_id if patient else 'n/a'}) and modified the clinical "
            f"assessment"
            + (f" to {grade}" if grade else "")
            + ". The doctor-confirmed grade is now authoritative."
        )
        event_type = TYPE_DOCTOR_APPROVAL
    else:  # rejected / recapture_required
        title = "Screening flagged for further review"
        detail = (
            "the doctor rejected the AI result and asked for a re-review"
            if decision == "rejected"
            else "the doctor requested a new image capture"
        )
        description = (
            f"Screening {screening.screening_id} for patient "
            f"{patient.patient_id if patient else 'n/a'} was flagged: {detail}."
        )
        event_type = TYPE_FLAGGED_FOR_REVIEW

    return notify(
        event_type,
        title,
        description,
        targets,
        screening=screening,
        patient=patient,
        actor_name=doctor.name,
        dedupe_base=f"decision:{screening.id}:{decision}:{doctor.id}",
    )
