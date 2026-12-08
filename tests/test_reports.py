"""Unit tests for room-utilization calculations and report date validation."""

from datetime import date, datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from sys import modules
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "KulcskezeloApp"
    / "app"
    / "blueprints"
    / "reports"
    / "service.py"
)


class Column:
    def __eq__(self, other):
        return ("eq", other)

    def __lt__(self, other):
        return ("lt", other)

    def __gt__(self, other):
        return ("gt", other)

    def in_(self, values):
        return ("in", tuple(values))

    def desc(self):
        return ("desc",)


@pytest.fixture
def reports_env():
    class Classroom:
        id = Column()
        is_active = Column()
        query = MagicMock()

    class Reservation:
        room_id = Column()
        start_time = Column()
        end_time = Column()
        status = Column()
        query = MagicMock()

    class Key:
        status = Column()
        query = MagicMock()

    class KeyLog:
        timestamp = Column()
        action = Column()
        query = MagicMock()

    class AuditLog:
        user_id = Column()
        action = Column()
        timestamp = Column()
        id = Column()
        query = MagicMock()

    session = MagicMock()
    dependencies = {
        "app": ModuleType("app"),
        "app.extensions": ModuleType("app.extensions"),
        "app.models": ModuleType("app.models"),
        "app.models.audit_log": ModuleType("app.models.audit_log"),
        "app.models.classroom": ModuleType("app.models.classroom"),
        "app.models.key": ModuleType("app.models.key"),
        "app.models.key_log": ModuleType("app.models.key_log"),
        "app.models.reservation": ModuleType("app.models.reservation"),
    }
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.audit_log"].AuditLog = AuditLog
    dependencies["app.models.classroom"].Classroom = Classroom
    dependencies["app.models.key"].Key = Key
    dependencies["app.models.key_log"].KeyLog = KeyLog
    dependencies["app.models.reservation"].Reservation = Reservation

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("reports_service_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Classroom=Classroom,
            Reservation=Reservation,
            Key=Key,
            KeyLog=KeyLog,
            AuditLog=AuditLog,
            session=session,
        )


def _reservation(reservation_id, room_id, start, end, status):
    return SimpleNamespace(
        id=reservation_id,
        room_id=room_id,
        start_time=start,
        end_time=end,
        status=status,
    )


def _prepare_utilization_queries(env, rooms, reservations):
    room_query = env.Classroom.query.filter_by.return_value.order_by.return_value
    room_query.all.return_value = rooms
    env.Reservation.query.filter.return_value.all.return_value = reservations


def _room_result(env, start_date, end_date):
    result = env.module.get_room_utilization(start_date, end_date)
    assert len(result["rooms"]) == 1
    return result, result["rooms"][0]


def test_utilization_counts_only_work_hours_and_ignores_cancelled_and_no_show(
    reports_env,
):
    env = reports_env
    day = date(2026, 12, 1)
    _prepare_utilization_queries(
        env,
        [SimpleNamespace(id="I1")],
        [
            _reservation(
                1, "I1", datetime(2026, 12, 1, 9), datetime(2026, 12, 1, 11), "active"
            ),
            _reservation(
                2,
                "I1",
                datetime(2026, 12, 1, 8),
                datetime(2026, 12, 1, 12),
                "cancelled",
            ),
            _reservation(
                3, "I1", datetime(2026, 12, 1, 13), datetime(2026, 12, 1, 14), "no-show"
            ),
            _reservation(
                4, "I1", datetime(2026, 12, 1, 21), datetime(2026, 12, 1, 22), "active"
            ),
            _reservation(
                5,
                "I1",
                datetime(2026, 12, 1, 14),
                datetime(2026, 12, 1, 16),
                "maintenance",
            ),
        ],
    )

    result, room = _room_result(env, day, day)

    assert result["calendar_hours"] == 12
    assert room["reservation_count"] == 1
    assert room["booked_hours"] == 2
    assert room["maintenance_hours"] == 2
    assert room["available_hours"] == 10
    assert room["utilization_percent"] == 20


def test_maintenance_overlap_is_removed_from_booked_hours(reports_env):
    env = reports_env
    day = date(2026, 12, 2)
    _prepare_utilization_queries(
        env,
        [SimpleNamespace(id="I1")],
        [
            _reservation(
                1, "I1", datetime(2026, 12, 2, 8), datetime(2026, 12, 2, 12), "active"
            ),
            _reservation(
                2,
                "I1",
                datetime(2026, 12, 2, 8),
                datetime(2026, 12, 2, 10),
                "maintenance",
            ),
        ],
    )

    _, room = _room_result(env, day, day)

    assert room["booked_hours"] == 2
    assert room["maintenance_hours"] == 2
    assert room["available_hours"] == 10
    assert room["utilization_percent"] == 20


def test_overlapping_bookings_are_not_double_counted(reports_env):
    env = reports_env
    day = date(2026, 12, 3)
    _prepare_utilization_queries(
        env,
        [SimpleNamespace(id="I1")],
        [
            _reservation(
                1, "I1", datetime(2026, 12, 3, 9), datetime(2026, 12, 3, 11), "active"
            ),
            _reservation(
                2, "I1", datetime(2026, 12, 3, 10), datetime(2026, 12, 3, 12), "active"
            ),
        ],
    )

    _, room = _room_result(env, day, day)

    assert room["reservation_count"] == 2
    assert room["booked_hours"] == 3
    assert room["available_hours"] == 12
    assert room["utilization_percent"] == 25


def test_fully_maintained_room_has_zero_availability_and_zero_utilization(
    reports_env,
):
    env = reports_env
    day = date(2026, 12, 4)
    _prepare_utilization_queries(
        env,
        [SimpleNamespace(id="I1")],
        [
            _reservation(
                1,
                "I1",
                datetime(2026, 12, 4, 8),
                datetime(2026, 12, 4, 20),
                "maintenance",
            ),
        ],
    )

    _, room = _room_result(env, day, day)

    assert room["maintenance_hours"] == 12
    assert room["available_hours"] == 0
    assert room["utilization_percent"] == 0


def test_multi_day_utilization_uses_twelve_work_hours_per_day(reports_env):
    env = reports_env
    start = date(2026, 12, 7)
    end = date(2026, 12, 8)
    _prepare_utilization_queries(
        env,
        [SimpleNamespace(id="I1")],
        [
            _reservation(
                1, "I1", datetime(2026, 12, 7, 9), datetime(2026, 12, 7, 10), "active"
            ),
            _reservation(
                2,
                "I1",
                datetime(2026, 12, 8, 14),
                datetime(2026, 12, 8, 15),
                "maintenance",
            ),
        ],
    )

    result, room = _room_result(env, start, end)

    assert result["calendar_hours"] == 24
    assert room["booked_hours"] == 1
    assert room["maintenance_hours"] == 1
    assert room["available_hours"] == 23
    assert room["utilization_percent"] == 4.35


def test_interval_merge_combines_overlapping_and_adjacent_intervals(reports_env):
    env = reports_env
    intervals = [
        (datetime(2026, 12, 1, 10), datetime(2026, 12, 1, 11)),
        (datetime(2026, 12, 1, 9), datetime(2026, 12, 1, 10, 30)),
        (datetime(2026, 12, 1, 11), datetime(2026, 12, 1, 12)),
    ]

    merged = env.module._merge_intervals(intervals)

    assert merged == [
        (datetime(2026, 12, 1, 9), datetime(2026, 12, 1, 12))
    ]
    assert env.module._interval_seconds(merged) == 3 * 60 * 60


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2026, 12, 2), date(2026, 12, 1)),
        (date(2025, 1, 1), date(2026, 1, 2)),
    ],
)
def test_utilization_rejects_invalid_or_too_long_date_range(reports_env, start, end):
    with pytest.raises(ValueError):
        reports_env.module.get_room_utilization(start, end)
