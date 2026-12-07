import json
from datetime import date, datetime, time, timedelta

from app.extensions import db
from app.models.audit_log import AuditLog
from app.models.classroom import Classroom
from app.models.key import Key
from app.models.key_log import KeyLog
from app.models.reservation import Reservation

EXCLUDED_UTILIZATION_STATUSES = {"cancelled", "no-show"}
MAINTENANCE_STATUS = "maintenance"
TRAFFIC_ACTIONS = ("ISSUE", "RETURN")


def parse_iso_date(value, field_name="date"):

    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"A(z) {field_name} mezőnek YYYY-MM-DD formátumú dátumnak kell lennie."
        ) from None


def get_usage_statistics():
    total = Key.query.count()
    handed_out = Key.query.filter_by(status="handed_out").count()
    available = Key.query.filter_by(status="available").count()

    return {
        "total_keys": total,
        "handed_out_keys": handed_out,
        "available_keys": available,
    }


def get_traffic_statistics(period="day", target_date=None, date_from=None, date_to=None):

    if period not in {"day", "week", "range"}:
        raise ValueError("A period értéke csak 'day', 'week' vagy 'range' lehet.")

    if period == "range":
        if date_from is None or date_to is None:
            raise ValueError("Időszaknál a kezdő és a záró dátum megadása kötelező.")
        if date_to < date_from:
            raise ValueError("A záró dátum nem lehet korábbi a kezdő dátumnál.")
        if (date_to - date_from).days > 365:
            raise ValueError("Az időszak legfeljebb egy év lehet.")
        start_date = date_from
        day_count = (date_to - date_from).days + 1
    else:
        target_date = target_date or date.today()
        start_date = (
            target_date
            if period == "day"
            else target_date - timedelta(days=target_date.weekday())
        )
        day_count = 1 if period == "day" else 7
    end_date_exclusive = start_date + timedelta(days=day_count)
    start_at = datetime.combine(start_date, time.min)
    end_at = datetime.combine(end_date_exclusive, time.min)

    daily = {}
    for offset in range(day_count):
        current_day = start_date + timedelta(days=offset)
        daily[current_day.isoformat()] = {
            "date": current_day.isoformat(),
            "issue_count": 0,
            "return_count": 0,
            "movement_count": 0,
        }

    events = KeyLog.query.filter(
        KeyLog.timestamp >= start_at,
        KeyLog.timestamp < end_at,
        KeyLog.action.in_(TRAFFIC_ACTIONS),
    ).all()

    for event in events:
        event_day = event.timestamp.date()
        bucket = daily.get(event_day.isoformat())
        if bucket is None:
            continue
        if event.action == "ISSUE":
            bucket["issue_count"] += 1
        elif event.action == "RETURN":
            bucket["return_count"] += 1
        else:
            continue
        bucket["movement_count"] += 1

    days = list(daily.values())
    issue_count = sum(item["issue_count"] for item in days)
    return_count = sum(item["return_count"] for item in days)
    return {
        "period": period,
        "start_date": start_date.isoformat(),
        "end_date": (end_date_exclusive - timedelta(days=1)).isoformat(),
        "issue_count": issue_count,
        "return_count": return_count,
        "movement_count": issue_count + return_count,
        "days": days,
    }


def get_room_utilization(date_from, date_to):

    if date_to < date_from:
        raise ValueError("A záró dátum nem lehet korábbi a kezdő dátumnál.")
    if (date_to - date_from).days > 365:
        raise ValueError("Legfeljebb 366 napos időszak kérhető le egyszerre.")

    start_at = datetime.combine(date_from, time.min)
    end_at = datetime.combine(date_to + timedelta(days=1), time.min)
    total_hours = (end_at - start_at).total_seconds() / 3600

    rooms = Classroom.query.filter_by(is_active=True).order_by(Classroom.id).all()
    reservations = Reservation.query.filter(
        Reservation.start_time < end_at,
        Reservation.end_time > start_at,
    ).all()

    result = []
    for room in rooms:
        reservation_count = 0
        booked_seconds = 0.0
        maintenance_seconds = 0.0

        for reservation in reservations:
            if reservation.room_id != room.id:
                continue
            if reservation.end_time <= start_at or reservation.start_time >= end_at:
                continue

            overlap_start = max(reservation.start_time, start_at)
            overlap_end = min(reservation.end_time, end_at)
            seconds = max(0.0, (overlap_end - overlap_start).total_seconds())
            if seconds == 0:
                continue

            if reservation.status == MAINTENANCE_STATUS:
                maintenance_seconds += seconds
            elif reservation.status not in EXCLUDED_UTILIZATION_STATUSES:
                reservation_count += 1
                booked_seconds += seconds

        booked_hours = booked_seconds / 3600
        maintenance_hours = maintenance_seconds / 3600
        available_hours = max(0.0, total_hours - maintenance_hours)
        utilization_percent = (
            booked_hours / available_hours * 100 if available_hours else 0.0
        )

        result.append(
            {
                "room_id": room.id,
                "reservation_count": reservation_count,
                "booked_hours": round(booked_hours, 2),
                "maintenance_hours": round(maintenance_hours, 2),
                "available_hours": round(available_hours, 2),
                "utilization_percent": round(utilization_percent, 2),
            }
        )

    return {
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "calendar_hours": round(total_hours, 2),
        "rooms": result,
    }


def get_missing_keys():
    now = datetime.now()
    missing_keys_list = []

    handed_out_keys = Key.query.filter_by(status="handed_out").all()

    for key in handed_out_keys:
        last_issue_log = (
            KeyLog.query.filter_by(key_id=key.id, action="ISSUE")
            .order_by(KeyLog.id.desc())
            .first()
        )

        if last_issue_log and last_issue_log.reservation_id:
            reservation = Reservation.query.get(last_issue_log.reservation_id)
            if reservation and reservation.end_time < now:
                missing_keys_list.append(
                    {
                        "key_id": key.id,
                        "key_name": key.name,
                        "room_id": key.room_id,
                        "reservation_id": reservation.id,
                        "end_time": reservation.end_time,
                        "handler_id": last_issue_log.handler_id,
                        "handler_name": (
                            last_issue_log.handlers.name
                            if last_issue_log.handlers
                            else None
                        ),
                    }
                )

    return missing_keys_list


def create_audit_log(
    action, entity_name, entity_value=None, user_id=None, old_value=None, new_value=None
):
    audit_entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_name=entity_name,
        entity_value=(str(entity_value) if entity_value is not None else None),
        old_value=(
            json.dumps(old_value, default=str, ensure_ascii=False)
            if old_value is not None
            else None
        ),
        new_value=(
            json.dumps(new_value, default=str, ensure_ascii=False)
            if new_value is not None
            else None
        ),
    )

    db.session.add(audit_entry)
    return audit_entry


def get_audit_logs(
    user_id=None,
    action=None,
    date_from=None,
    date_to=None,
    limit=500,
):

    query = AuditLog.query

    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if action:
        query = query.filter(AuditLog.action == action)
    if date_from is not None:
        query = query.filter(
            AuditLog.timestamp >= datetime.combine(date_from, time.min)
        )
    if date_to is not None:
        query = query.filter(
            AuditLog.timestamp < datetime.combine(date_to + timedelta(days=1), time.min)
        )

    query = query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
    if limit is not None:
        query = query.limit(limit)
    return query.all()
