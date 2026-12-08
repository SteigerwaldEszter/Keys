"""Boundary and atomicity tests for reservation creation."""

from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from sys import modules
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "KulcskezeloApp"
    / "app"
    / "blueprints"
    / "reservations"
    / "service.py"
)


class Predicate:
    def __init__(self, column_name, operator, expected):
        self.column_name = column_name
        self.operator = operator
        self.expected = expected

    def matches(self, record):
        actual = getattr(record, self.column_name)
        if self.operator == "eq":
            return actual == self.expected
        if self.operator == "lt":
            return actual < self.expected
        if self.operator == "gt":
            return actual > self.expected
        if self.operator == "in":
            return actual in self.expected
        raise AssertionError(f"Unsupported operator: {self.operator}")


class Column:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return Predicate(self.name, "eq", other)

    def __lt__(self, other):
        return Predicate(self.name, "lt", other)

    def __gt__(self, other):
        return Predicate(self.name, "gt", other)

    def in_(self, values):
        return Predicate(self.name, "in", tuple(values))


class InMemoryReservationQuery:
    def __init__(self, records):
        self.records = records

    def filter(self, *predicates):
        matches = [
            record
            for record in self.records
            if all(predicate.matches(record) for predicate in predicates)
        ]
        return SimpleNamespace(first=lambda: matches[0] if matches else None)


@pytest.fixture
def reservation_env():
    class Reservation:
        room_id = Column("room_id")
        status = Column("status")
        start_time = Column("start_time")
        end_time = Column("end_time")
        query = None
        next_id = 1

        def __init__(self, **values):
            self.__dict__.update(values)
            self.id = Reservation.next_id
            Reservation.next_id += 1

    session = MagicMock()
    audit = MagicMock()
    maintenance = MagicMock()
    maintenance.find_overlapping_window.return_value = None
    maintenance.describe_window.return_value = "teszt karbantartási időablak"

    dependencies = {
        "app": ModuleType("app"),
        "app.blueprints": ModuleType("app.blueprints"),
        "app.blueprints.maintenance": ModuleType("app.blueprints.maintenance"),
        "app.blueprints.maintenance.service": ModuleType(
            "app.blueprints.maintenance.service"
        ),
        "app.blueprints.reports": ModuleType("app.blueprints.reports"),
        "app.blueprints.reports.service": ModuleType(
            "app.blueprints.reports.service"
        ),
        "app.extensions": ModuleType("app.extensions"),
        "app.models": ModuleType("app.models"),
        "app.models.reservation": ModuleType("app.models.reservation"),
    }
    dependencies["app.blueprints.maintenance.service"].MaintenanceService = (
        maintenance
    )
    dependencies["app.blueprints.maintenance.service"].BLOCKING_RESERVATION_STATUSES = (
        "pending",
        "active",
    )
    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.reservation"].Reservation = Reservation

    existing = []
    Reservation.query = InMemoryReservationQuery(existing)

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("reservation_service_edges_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Reservation=Reservation,
            existing=existing,
            maintenance=maintenance,
            session=session,
            audit=audit,
        )


def _future_start():
    return (datetime.now() + timedelta(days=3)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )


def _create(env, start, room_id="I1", recurring_weeks=1):
    env.Reservation.query = InMemoryReservationQuery(env.existing)
    return env.module.ReservationService.create_reservation(
        {"user_id": 4},
        {
            "room_id": room_id,
            "start_time": start,
            "duration_slots": 1,
            "recurring_weeks": recurring_weeks,
        },
    )


def test_back_to_back_reservations_do_not_conflict(reservation_env):
    env = reservation_env
    start = _future_start()
    env.existing.append(
        SimpleNamespace(
            room_id="I1",
            status="active",
            start_time=start + timedelta(minutes=45),
            end_time=start + timedelta(minutes=90),
        )
    )

    success, result = _create(env, start)

    assert success is True
    assert "1 db" in result["message"]
    env.session.add_all.assert_called_once()


def test_partial_time_overlap_is_rejected(reservation_env):
    env = reservation_env
    start = _future_start()
    env.existing.append(
        SimpleNamespace(
            room_id="I1",
            status="active",
            start_time=start + timedelta(minutes=30),
            end_time=start + timedelta(minutes=90),
        )
    )

    success, message = _create(env, start)

    assert success is False
    assert "Ütközés" in message
    env.session.add_all.assert_not_called()
    env.audit.assert_not_called()


def test_same_time_in_another_room_is_not_a_conflict(reservation_env):
    env = reservation_env
    start = _future_start()
    env.existing.append(
        SimpleNamespace(
            room_id="I2",
            status="active",
            start_time=start,
            end_time=start + timedelta(minutes=45),
        )
    )

    success, _ = _create(env, start, room_id="I1")

    assert success is True
    env.session.add_all.assert_called_once()


@pytest.mark.parametrize("status", ["cancelled", "no-show", "completed"])
def test_nonblocking_status_does_not_prevent_new_booking(reservation_env, status):
    env = reservation_env
    start = _future_start()
    env.existing.append(
        SimpleNamespace(
            room_id="I1",
            status=status,
            start_time=start,
            end_time=start + timedelta(minutes=45),
        )
    )

    success, _ = _create(env, start)

    assert success is True
    env.session.add_all.assert_called_once()


def test_maintenance_window_blocks_reservation(reservation_env):
    env = reservation_env
    start = _future_start()
    env.maintenance.find_overlapping_window.return_value = SimpleNamespace(
        start_time=start - timedelta(minutes=15),
        end_time=start + timedelta(hours=1),
    )

    success, message = _create(env, start)

    assert success is False
    assert "karbantartás alatt" in message
    env.session.add_all.assert_not_called()
    env.audit.assert_not_called()


def test_recurring_booking_is_all_or_nothing_when_later_week_conflicts(
    reservation_env,
):
    env = reservation_env
    start = _future_start()
    env.existing.append(
        SimpleNamespace(
            room_id="I1",
            status="active",
            start_time=start + timedelta(weeks=1),
            end_time=start + timedelta(weeks=1, minutes=45),
        )
    )

    success, message = _create(env, start, recurring_weeks=3)

    assert success is False
    assert "2. héten" in message
    env.session.add_all.assert_not_called()
    env.audit.assert_not_called()
    env.session.commit.assert_not_called()


def test_past_reservation_is_rejected(reservation_env):
    env = reservation_env
    start = datetime.now() - timedelta(days=1)

    success, message = _create(env, start)

    assert success is False
    assert "utólag" in message
    env.session.add_all.assert_not_called()
