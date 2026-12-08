"""Unit tests for master-key authorization and assigned-room restrictions."""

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
    / "master_keys.py"
)


class AbortError(Exception):
    def __init__(self, status_code, message=None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _abort(status_code, message=None):
    raise AbortError(status_code, message)


@pytest.fixture
def master_keys_env():
    class Key:
        query = MagicMock()

    class Reservation:
        pass

    class User:
        pass

    class MasterKeyPermissions:
        query = MagicMock()

        def __init__(self, **values):
            self.__dict__.update(values)

    class MasterKeyRooms:
        query = MagicMock()

        def __init__(self, **values):
            self.__dict__.update(values)

    class Classroom:
        pass

    session = MagicMock()
    audit = MagicMock()
    apiflask = ModuleType("apiflask")
    apiflask.abort = _abort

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
        "app.models.key": ModuleType("app.models.key"),
        "app.models.master_key_permissions": ModuleType(
            "app.models.master_key_permissions"
        ),
        "app.models.master_key_rooms": ModuleType("app.models.master_key_rooms"),
        "app.models.reservation": ModuleType("app.models.reservation"),
        "app.models.user": ModuleType("app.models.user"),
        "apiflask": apiflask,
    }
    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.classroom"].Classroom = Classroom
    dependencies["app.models.key"].Key = Key
    dependencies["app.models.master_key_permissions"].MasterKeyPermissions = (
        MasterKeyPermissions
    )
    dependencies["app.models.master_key_rooms"].MasterKeyRooms = MasterKeyRooms
    dependencies["app.models.reservation"].Reservation = Reservation
    dependencies["app.models.user"].User = User

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("master_keys_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Key=Key,
            Reservation=Reservation,
            User=User,
            MasterKeyPermissions=MasterKeyPermissions,
            MasterKeyRooms=MasterKeyRooms,
            Classroom=Classroom,
            session=session,
            audit=audit,
        )


def _select_key(env, key):
    (
        env.Key.query.filter_by.return_value.with_for_update.return_value
        .first_or_404.return_value
    ) = key


def _handover_records(
    env,
    *,
    receiver_active=True,
    reservation_user_id=7,
    permission_exists=True,
    assigned_room=True,
):
    reservation = SimpleNamespace(id=11, user_id=reservation_user_id, room_id="I1")
    receiver = SimpleNamespace(id=7, is_active=receiver_active)
    permission = SimpleNamespace(key_id=4, user_id=7) if permission_exists else None
    room_assignment = (
        SimpleNamespace(key_id=4, room_id="I1") if assigned_room else None
    )
    lookup = {
        (env.Reservation, 11): reservation,
        (env.User, 7): receiver,
        (env.MasterKeyPermissions, (4, 7)): permission,
        (env.MasterKeyRooms, (4, "I1")): room_assignment,
    }
    env.session.get.side_effect = lambda model, key: lookup.get((model, key))
    return reservation, receiver


def test_non_master_key_does_not_require_master_permissions(master_keys_env):
    env = master_keys_env
    _select_key(
        env,
        SimpleNamespace(id=4, name="I1 kulcs", is_master=False),
    )

    env.module.validate_master_key_handover(4, 11, 7, 3)

    env.session.get.assert_not_called()
    env.audit.assert_not_called()


def test_master_key_handover_is_allowed_with_user_and_room_permission(
    master_keys_env,
):
    env = master_keys_env
    _select_key(env, SimpleNamespace(id=4, name="Mesterkulcs", is_master=True))
    _handover_records(env)

    env.module.validate_master_key_handover(4, 11, 7, 3)

    env.audit.assert_not_called()
    env.session.commit.assert_not_called()


@pytest.mark.parametrize(
    ("record_options", "expected_reason"),
    [
        ({"receiver_active": False}, "inactive_receiver"),
        ({"reservation_user_id": 99}, "wrong_receiver"),
        ({"permission_exists": False}, "user_not_authorized"),
        ({"assigned_room": False}, "room_not_covered"),
    ],
)
def test_master_key_handover_is_denied_for_invalid_authorization(
    master_keys_env, record_options, expected_reason
):
    env = master_keys_env
    _select_key(env, SimpleNamespace(id=4, name="Mesterkulcs", is_master=True))
    _handover_records(env, **record_options)

    with pytest.raises(AbortError) as error:
        env.module.validate_master_key_handover(4, 11, 7, 3)

    assert error.value.status_code == 403
    assert env.audit.call_args.kwargs["action"] == "MASTER_KEY_ACCESS_DENIED"
    assert env.audit.call_args.kwargs["new_value"]["reason"] == expected_reason
    env.session.commit.assert_called_once()


def test_master_key_handover_rejects_missing_reservation(master_keys_env):
    env = master_keys_env
    _select_key(env, SimpleNamespace(id=4, name="Mesterkulcs", is_master=True))
    env.session.get.return_value = None

    with pytest.raises(AbortError) as error:
        env.module.validate_master_key_handover(4, 11, 7, 3)

    assert error.value.status_code == 404
    env.audit.assert_not_called()


def test_grant_master_key_user_creates_permission_and_audit_entry(master_keys_env):
    env = master_keys_env
    _select_key(env, SimpleNamespace(id=4, name="Mesterkulcs", is_master=True))
    env.session.get.side_effect = [
        SimpleNamespace(id=7, is_active=True),
        None,
    ]

    result = env.module.grant_master_key_user(4, 7, actor_user_id=3)

    assert "hozzáadva" in result["message"]
    permission = env.session.add.call_args.args[0]
    assert permission.key_id == 4
    assert permission.user_id == 7
    assert env.audit.call_args.kwargs["action"] == "MASTER_KEY_USER_GRANTED"
    env.session.commit.assert_called_once()


def test_grant_master_key_user_rejects_inactive_user(master_keys_env):
    env = master_keys_env
    _select_key(env, SimpleNamespace(id=4, name="Mesterkulcs", is_master=True))
    env.session.get.return_value = SimpleNamespace(id=7, is_active=False)

    with pytest.raises(AbortError) as error:
        env.module.grant_master_key_user(4, 7, actor_user_id=3)

    assert error.value.status_code == 400
    env.session.add.assert_not_called()
    env.audit.assert_not_called()
