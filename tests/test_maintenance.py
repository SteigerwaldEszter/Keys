"""Unit tests for maintenance windows and conflicting reservation handling."""

from datetime import datetime, timedelta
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
    / "maintenance"
    / "service.py"
)


class Column:
    def __eq__(self, other):
        return ("eq", other)

    def __ne__(self, other):
        return ("ne", other)

    def __lt__(self, other):
        return ("lt", other)

    def __gt__(self, other):
        return ("gt", other)

    def in_(self, values):
        return ("in", tuple(values))


class AbortError(Exception):
    def __init__(self, status_code, message=None, detail=None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.detail = detail


def _abort(status_code, message=None, detail=None):
    raise AbortError(status_code, message, detail)


@pytest.fixture
def maintenance_env():
    class Classroom:
        id = Column()

    class Reservation:
        id = Column()
        room_id = Column()
        status = Column()
        start_time = Column()
        end_time = Column()
        users = None
        query = MagicMock()

        def __init__(self, **values):
            self.__dict__.update(values)
            self.id = 101
            self.users = None

    session = MagicMock()
    audit = MagicMock()

    apiflask = ModuleType("apiflask")
    apiflask.abort = _abort
    sqlalchemy = ModuleType("sqlalchemy")
    sqlalchemy_orm = ModuleType("sqlalchemy.orm")
    sqlalchemy_orm.joinedload = lambda value: ("joinedload", value)

    dependencies = {
        "app": ModuleType("app"),
        "app.blueprints": ModuleType("app.blueprints"),
        "app.blueprints.reports": ModuleType("app.blueprints.reports"),
        "app.blueprints.reports.service": ModuleType(
            "app.blueprints.reports.service"
        ),
        "app.extensions": ModuleType("app.extensions"),
        "app.models": ModuleType("app.models"),
        "app.models.classroom": ModuleType("app.models.classroom"),
        "app.models.reservation": ModuleType("app.models.reservation"),
        "apiflask": apiflask,
        "sqlalchemy": sqlalchemy,
        "sqlalchemy.orm": sqlalchemy_orm,
    }
    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.classroom"].Classroom = Classroom
    dependencies["app.models.reservation"].Reservation = Reservation

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("maintenance_service_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Classroom=Classroom,
            Reservation=Reservation,
            session=session,
            audit=audit,
        )


def _future_window(days=2, start_hour=10, duration_hours=1):
    start = (datetime.now() + timedelta(days=days)).replace(
        hour=start_hour, minute=0, second=0, microsecond=0
    )
    return start, start + timedelta(hours=duration_hours)


def _allow_no_existing_maintenance(env, monkeypatch):
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_overlapping_window",
        staticmethod(lambda *args: None),
    )


def _no_conflicting_bookings(env, monkeypatch):
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_conflicting_reservations",
        staticmethod(lambda *args: []),
    )


def _conflict(reservation_id=77):
    return SimpleNamespace(
        id=reservation_id,
        room_id="I1",
        start_time=datetime(2026, 12, 10, 10),
        end_time=datetime(2026, 12, 10, 11),
        status="active",
        user_id=8,
        users=SimpleNamespace(name="Teszt Elek", email="elek@example.test"),
    )


def test_maintenance_rejects_end_time_not_after_start(maintenance_env):
    env = maintenance_env
    start, _ = _future_window()

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.create_window(
            {"room_id": "I1", "start_time": start, "end_time": start}, 1
        )

    assert error.value.status_code == 400
    env.session.add.assert_not_called()
    env.audit.assert_not_called()


def test_maintenance_rejects_window_fully_in_the_past(maintenance_env):
    env = maintenance_env
    start = datetime.now() - timedelta(days=2)
    end = start + timedelta(hours=1)

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.create_window(
            {"room_id": "I1", "start_time": start, "end_time": end}, 1
        )

    assert error.value.status_code == 400
    env.session.add.assert_not_called()


def test_maintenance_rejects_unknown_room(maintenance_env, monkeypatch):
    env = maintenance_env
    start, end = _future_window()
    env.session.get.return_value = None
    _allow_no_existing_maintenance(env, monkeypatch)

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.create_window(
            {"room_id": "NINCS", "start_time": start, "end_time": end}, 1
        )

    assert error.value.status_code == 404
    env.session.add.assert_not_called()


def test_maintenance_rejects_overlapping_maintenance_window(
    maintenance_env, monkeypatch
):
    env = maintenance_env
    start, end = _future_window()
    existing = SimpleNamespace(
        start_time=start - timedelta(minutes=30),
        end_time=end + timedelta(minutes=30),
    )
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_overlapping_window",
        staticmethod(lambda *args: existing),
    )

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.create_window(
            {"room_id": "I1", "start_time": start, "end_time": end}, 1
        )

    assert error.value.status_code == 400
    env.session.add.assert_not_called()
    env.audit.assert_not_called()


def test_maintenance_conflict_requires_explicit_confirmation(
    maintenance_env, monkeypatch
):
    env = maintenance_env
    start, end = _future_window()
    conflict = _conflict()
    env.session.get.return_value = env.Classroom()
    _allow_no_existing_maintenance(env, monkeypatch)
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_conflicting_reservations",
        staticmethod(lambda *args: [conflict]),
    )

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.create_window(
            {"room_id": "I1", "start_time": start, "end_time": end}, 1
        )

    assert error.value.status_code == 409
    assert error.value.detail["conflicts"][0]["id"] == conflict.id
    assert error.value.detail["conflicts"][0]["user_name"] == "Teszt Elek"
    env.session.add.assert_not_called()
    env.audit.assert_not_called()


def test_confirmed_maintenance_is_created_and_conflicts_are_audited(
    maintenance_env, monkeypatch
):
    env = maintenance_env
    start, end = _future_window()
    conflict = _conflict()
    env.session.get.return_value = env.Classroom()
    _allow_no_existing_maintenance(env, monkeypatch)
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_conflicting_reservations",
        staticmethod(lambda *args: [conflict]),
    )

    result = env.module.MaintenanceService.create_window(
        {
            "room_id": " I1 ",
            "start_time": start,
            "end_time": end,
            "confirm_conflicts": True,
        },
        actor_user_id=3,
    )

    created = env.session.add.call_args.args[0]
    assert created.status == "maintenance"
    assert created.room_id == "I1"
    assert result["conflicts"][0]["id"] == conflict.id
    assert env.audit.call_args.kwargs["action"] == "MAINTENANCE_CREATED"
    assert env.audit.call_args.kwargs["new_value"]["conflicting_reservation_ids"] == [
        conflict.id
    ]
    env.session.commit.assert_called_once()


def test_delete_maintenance_is_audited(maintenance_env):
    env = maintenance_env
    window = SimpleNamespace(
        id=15,
        status="maintenance",
        room_id="I1",
        start_time=datetime(2026, 12, 10, 8),
        end_time=datetime(2026, 12, 10, 12),
    )
    env.session.get.return_value = window

    env.module.MaintenanceService.delete_window(15, actor_user_id=2)

    assert env.audit.call_args.kwargs["action"] == "MAINTENANCE_DELETED"
    assert env.audit.call_args.kwargs["old_value"]["room_id"] == "I1"
    env.session.delete.assert_called_once_with(window)
    env.session.commit.assert_called_once()


def test_cannot_delete_nonexistent_or_non_maintenance_reservation(maintenance_env):
    env = maintenance_env
    env.session.get.return_value = SimpleNamespace(status="active")

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.delete_window(15, actor_user_id=2)

    assert error.value.status_code == 404
    env.session.delete.assert_not_called()
    env.audit.assert_not_called()


def _existing_booking():
    return SimpleNamespace(
        id=55,
        room_id="I1",
        start_time=datetime.now() + timedelta(days=2),
        end_time=datetime.now() + timedelta(days=2, hours=1),
        status="active",
        user_id=8,
        users=SimpleNamespace(name="Teszt Elek", email="elek@example.test"),
    )


def _prepare_reschedule_query(env, reservation, overlapping=None):
    lookup_query = env.Reservation.query.options.return_value.filter.return_value
    lookup_query.first.return_value = reservation
    overlap_query = env.Reservation.query.filter.return_value.order_by.return_value
    overlap_query.first.return_value = overlapping


def test_conflicting_reservation_can_be_rescheduled_and_audited(
    maintenance_env, monkeypatch
):
    env = maintenance_env
    original = _existing_booking()
    start, end = _future_window(days=5, start_hour=13, duration_hours=2)
    env.session.get.return_value = env.Classroom()
    _prepare_reschedule_query(env, original)
    _allow_no_existing_maintenance(env, monkeypatch)

    result = env.module.MaintenanceService.update_conflicting_reservation(
        original.id,
        {"room_id": "I2", "start_time": start, "end_time": end},
        actor_user_id=3,
    )

    assert original.room_id == "I2"
    assert original.start_time == start
    assert original.end_time == end
    assert result["room_id"] == "I2"
    assert env.audit.call_args.kwargs["action"] == (
        "RESERVATION_RESCHEDULED_FOR_MAINTENANCE"
    )
    assert env.audit.call_args.kwargs["old_value"]["room_id"] == "I1"
    assert env.audit.call_args.kwargs["new_value"]["room_id"] == "I2"
    env.session.commit.assert_called_once()


def test_reschedule_rejects_another_booking_overlap(maintenance_env, monkeypatch):
    env = maintenance_env
    original = _existing_booking()
    start, end = _future_window(days=5, start_hour=13, duration_hours=2)
    overlap = _existing_booking()
    overlap.id = 56
    env.session.get.return_value = env.Classroom()
    _prepare_reschedule_query(env, original, overlapping=overlap)
    _allow_no_existing_maintenance(env, monkeypatch)

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.update_conflicting_reservation(
            original.id,
            {"room_id": "I2", "start_time": start, "end_time": end},
            actor_user_id=3,
        )

    assert error.value.status_code == 409
    assert original.room_id == "I1"
    env.audit.assert_not_called()
    env.session.commit.assert_not_called()


def test_reschedule_rejects_a_maintenance_window(maintenance_env, monkeypatch):
    env = maintenance_env
    original = _existing_booking()
    start, end = _future_window(days=5, start_hour=13, duration_hours=2)
    maintenance = SimpleNamespace(
        start_time=start - timedelta(minutes=15), end_time=end + timedelta(minutes=15)
    )
    env.session.get.return_value = env.Classroom()
    _prepare_reschedule_query(env, original)
    monkeypatch.setattr(
        env.module.MaintenanceService,
        "find_overlapping_window",
        staticmethod(lambda *args: maintenance),
    )

    with pytest.raises(AbortError) as error:
        env.module.MaintenanceService.update_conflicting_reservation(
            original.id,
            {"room_id": "I2", "start_time": start, "end_time": end},
            actor_user_id=3,
        )

    assert error.value.status_code == 409
    assert original.room_id == "I1"
    env.audit.assert_not_called()
    env.session.commit.assert_not_called()
