from datetime import date

from apiflask import APIBlueprint, HTTPError
from flask import request

from app.blueprints import role_required
from app.extensions import auth

from .schemas import AuditLogOutSchema, MissingKeySchema, UsageReportSchema
from .service import (
    get_audit_logs,
    get_missing_keys,
    get_room_utilization,
    get_traffic_statistics,
    get_usage_statistics,
    parse_iso_date,
)

bp = APIBlueprint("reports", __name__, url_prefix="/api")


def _query_date(name, required=False):
    raw_value = request.args.get(name)
    if raw_value is None or raw_value == "":
        if required:
            raise HTTPError(400, message=f"A(z) {name} paraméter megadása kötelező.")
        return None
    try:
        return parse_iso_date(raw_value, name)
    except ValueError as error:
        raise HTTPError(400, message=str(error)) from None


@bp.get("/reports/usage")
@bp.output(UsageReportSchema)
@bp.auth_required(auth)
@role_required("Director")
def usage_report():
    return get_usage_statistics()


@bp.get("/reports/traffic")
@bp.auth_required(auth)
@role_required("Director")
def traffic_report():
    period = request.args.get("period", "day").strip().lower()
    if period not in {"day", "week", "range"}:
        raise HTTPError(
            400, message="A period értéke 'day', 'week' vagy 'range' lehet."
        )
    target_date = _query_date("date") or date.today()
    try:
        return get_traffic_statistics(
            period=period,
            target_date=target_date,
            date_from=_query_date("date_from"),
            date_to=_query_date("date_to"),
        )
    except ValueError as error:
        raise HTTPError(400, message=str(error)) from None


@bp.get("/reports/utilization")
@bp.auth_required(auth)
@role_required("Director")
def room_utilization_report():
    date_from = _query_date("date_from", required=True)
    date_to = _query_date("date_to", required=True)
    try:
        return get_room_utilization(date_from, date_to)
    except ValueError as error:
        raise HTTPError(400, message=str(error)) from None


@bp.get("/reports/missing-keys")
@bp.output(MissingKeySchema(many=True))
@bp.auth_required(auth)
@role_required("Director")
def missing_keys_report():
    return get_missing_keys()


@bp.get("/audit-logs")
@bp.output(AuditLogOutSchema(many=True))
@bp.auth_required(auth)
@role_required("Director")
def audit_logs():
    raw_user_id = request.args.get("user_id")
    raw_limit = request.args.get("limit", "500")
    action = request.args.get("action", "").strip()

    try:
        user_id = int(raw_user_id) if raw_user_id not in (None, "") else None
        limit = int(raw_limit)
    except ValueError:
        raise HTTPError(
            400,
            message="A user_id és a limit paraméternek egész számnak kell lennie.",
        ) from None

    if user_id is not None and user_id < 1:
        raise HTTPError(
            400,
            message="A user_id értékének pozitív egész számnak kell lennie.",
        )
    if not 1 <= limit <= 1000:
        raise HTTPError(400, message="A limit értékének 1 és 1000 között kell lennie.")
    if len(action) > 100:
        raise HTTPError(400, message="Az action legfeljebb 100 karakter lehet.")

    date_from = _query_date("date_from")
    date_to = _query_date("date_to")
    if date_from and date_to and date_to < date_from:
        raise HTTPError(
            400,
            message="A date_to nem lehet korábbi a date_from értékénél.",
        )

    return get_audit_logs(
        user_id=user_id,
        action=action or None,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
