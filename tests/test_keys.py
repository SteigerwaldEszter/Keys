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
    / "keys"
    / "service.py"
)


class AbortError(Exception):

    def __init__(self, status_code, message=None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _abort(status_code, message=None):
    raise AbortError(status_code, message)


class QueryColumn:

    def desc(self):
        return self


@pytest.fixture
def keys_env():
    class Key:
        query = MagicMock()

    class KeyLog:
        id = QueryColumn()
        query = MagicMock()

        def __init__(self, **values):
            self.__dict__.update(values)
            self.id = 202

    class Reservation:
        query = MagicMock()

    class Signature:
        def __init__(self, **values):
            self.__dict__.update(values)
            self.id = 101

    class User:
        pass

    session = MagicMock()
    audit = MagicMock()

    deadlines = ModuleType("app.blueprints.keys.deadlines")
    deadlines.get_overdue_keys = MagicMock(return_value=[])
    deadlines.late_return_grace = lambda: timedelta(minutes=15)

    apiflask = ModuleType("apiflask")
    apiflask.abort = _abort

    sqlalchemy = ModuleType("sqlalchemy")
    sqlalchemy_exc = ModuleType("sqlalchemy.exc")
    sqlalchemy_exc.IntegrityError = type("IntegrityError", (Exception,), {})

    dependencies = {
        "app": ModuleType("app"),
        "app.blueprints": ModuleType("app.blueprints"),
        "app.blueprints.keys": ModuleType("app.blueprints.keys"),
        "app.blueprints.keys.deadlines": deadlines,
        "app.blueprints.reports": ModuleType("app.blueprints.reports"),
        "app.blueprints.reports.service": ModuleType(
            "app.blueprints.reports.service"
        ),
        "app.extensions": ModuleType("app.extensions"),
        "app.models": ModuleType("app.models"),
        "app.models.key": ModuleType("app.models.key"),
        "app.models.key_log": ModuleType("app.models.key_log"),
        "app.models.reservation": ModuleType("app.models.reservation"),
        "app.models.signature": ModuleType("app.models.signature"),
        "app.models.user": ModuleType("app.models.user"),
        "apiflask": apiflask,
        "sqlalchemy": sqlalchemy,
        "sqlalchemy.exc": sqlalchemy_exc,
    }

    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.key"].Key = Key
    dependencies["app.models.key_log"].KeyLog = KeyLog
    dependencies["app.models.reservation"].Reservation = Reservation
    dependencies["app.models.signature"].Signature = Signature
    dependencies["app.models.user"].User = User

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("keys_service_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Key=Key,
            KeyLog=KeyLog,
            Reservation=Reservation,
            Signature=Signature,
            User=User,
            session=session,
            audit=audit,
        )


def _valid_handler(env):
    env.session.get.return_value = SimpleNamespace(
        pin_hash="hashed-pin",
        check_pin=lambda supplied_pin: supplied_pin == "1234",
    )


def _selected_key(env, key):
    query = env.Key.query.filter_by.return_value.with_for_update.return_value
    query.first_or_404.return_value = key


def test_successful_checkout_changes_key_status_and_logs_issue(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="available", room_id="I1", is_master=False)
    reservation = SimpleNamespace(id=9, room_id="I1")
    _valid_handler(env)
    _selected_key(env, key)
    env.Reservation.query.get_or_404.return_value = reservation

    success, result = env.module.handover_key_action(
        key_id=1,
        reservation_id=9,
        receiver_id=12,
        auth_format="PIN",
        signature_payload="1234",
        handler_user_id=3,
        pin="1234",
    )

    assert success is True
    assert result["key_id"] == 1
    assert key.status == "handed_out"

    created_key_log = env.session.add.call_args_list[-1].args[0]
    assert created_key_log.action == "ISSUE"
    assert created_key_log.reservation_id == 9
    assert env.audit.call_args.kwargs["action"] == "KEY_CHECKOUT"
    env.session.commit.assert_called_once()


def test_checkout_rejects_key_for_another_room(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="available", room_id="I1", is_master=False)
    _valid_handler(env)
    _selected_key(env, key)
    env.Reservation.query.get_or_404.return_value = SimpleNamespace(
        id=9,
        room_id="I2",
    )

    with pytest.raises(AbortError) as error:
        env.module.handover_key_action(1, 9, 12, "PIN", "1234", 3, "1234")

    assert error.value.status_code == 400
    assert key.status == "available"
    env.audit.assert_not_called()
    env.session.rollback.assert_called_once()


def test_checkout_rejects_key_that_is_already_handed_out(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="handed_out", room_id="I1", is_master=False)
    _valid_handler(env)
    _selected_key(env, key)

    with pytest.raises(AbortError) as error:
        env.module.handover_key_action(1, 9, 12, "PIN", "1234", 3, "1234")

    assert error.value.status_code == 400
    env.Reservation.query.get_or_404.assert_not_called()
    env.session.add.assert_not_called()


def test_master_key_can_be_checked_out_for_a_different_room(keys_env):
    env = keys_env
    key = SimpleNamespace(id=2, status="available", room_id="I1", is_master=True)
    _valid_handler(env)
    _selected_key(env, key)
    env.Reservation.query.get_or_404.return_value = SimpleNamespace(
        id=10,
        room_id="I2",
    )

    success, _ = env.module.handover_key_action(
        2, 10, 12, "PIN", "1234", 3, "1234"
    )

    assert success is True
    assert key.status == "handed_out"
    assert env.audit.call_args.kwargs["action"] == "MASTER_KEY_CHECKOUT"


def test_invalid_handler_pin_prevents_checkout_and_is_audited(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="available", room_id="I1", is_master=False)
    env.session.get.return_value = SimpleNamespace(
        pin_hash="hashed-pin",
        check_pin=lambda supplied_pin: False,
    )
    _selected_key(env, key)

    with pytest.raises(AbortError) as error:
        env.module.handover_key_action(1, 9, 12, "PIN", "1234", 3, "0000")

    assert error.value.status_code == 403
    assert env.audit.call_args.kwargs["action"] == "KEY_PIN_FAILED"
    env.Reservation.query.get_or_404.assert_not_called()
    env.session.add.assert_not_called()


def test_successful_return_changes_status_and_logs_return(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="handed_out", room_id="I1", is_master=False)
    _selected_key(env, key)
    env.KeyLog.query.filter_by.return_value.order_by.return_value.first.return_value = (
        SimpleNamespace(action="ISSUE", reservation_id=9)
    )
    env.session.get.return_value = SimpleNamespace(
        end_time=datetime.now() + timedelta(hours=1)
    )

    success, result = env.module.return_key_action(
        key_id=1,
        reservation_id=9,
        receiver_id=12,
        auth_format="PIN",
        signature_payload="1234",
        handler_user_id=3,
    )

    assert success is True
    assert result["late"] is False
    assert result["minutes_late"] == 0
    assert key.status == "available"

    created_key_log = env.session.add.call_args_list[-1].args[0]
    assert created_key_log.action == "RETURN"
    assert env.audit.call_args.kwargs["action"] == "KEY_RETURN"
    env.session.commit.assert_called_once()


def test_late_return_is_marked_in_response_and_audit(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="handed_out", room_id="I1", is_master=False)
    _selected_key(env, key)
    env.KeyLog.query.filter_by.return_value.order_by.return_value.first.return_value = (
        SimpleNamespace(action="ISSUE", reservation_id=9)
    )
    env.session.get.return_value = SimpleNamespace(
        end_time=datetime.now() - timedelta(hours=1)
    )

    success, result = env.module.return_key_action(1, 9, 12, "PIN", "1234", 3)

    assert success is True
    assert result["late"] is True
    assert result["minutes_late"] >= 60
    assert env.audit.call_args.kwargs["new_value"]["late"] is True


def test_return_rejects_different_reservation_from_latest_issue(keys_env):
    env = keys_env
    key = SimpleNamespace(id=1, status="handed_out", room_id="I1", is_master=False)
    _selected_key(env, key)
    env.KeyLog.query.filter_by.return_value.order_by.return_value.first.return_value = (
        SimpleNamespace(action="ISSUE", reservation_id=88)
    )

    with pytest.raises(AbortError) as error:
        env.module.return_key_action(1, 9, 12, "PIN", "1234", 3)

    assert error.value.status_code == 400
    env.session.add.assert_not_called()
    env.audit.assert_not_called()
