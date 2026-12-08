"""Unit tests for the shared role_required authorization decorator."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from sys import modules
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "KulcskezeloApp"
    / "app"
    / "blueprints"
    / "__init__.py"
)


class HTTPError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@pytest.fixture
def rbac_env():
    token_auth = SimpleNamespace(current_user=None, verify_token=lambda fn: fn)
    session = MagicMock()
    audit = MagicMock()
    jwt = MagicMock()

    apiflask = ModuleType("apiflask")
    apiflask.APIBlueprint = MagicMock()
    apiflask.HTTPError = HTTPError
    authlib = ModuleType("authlib")
    authlib_jose = ModuleType("authlib.jose")
    authlib_jose.jwt = jwt
    sqlalchemy = ModuleType("sqlalchemy")
    sqlalchemy.text = lambda value: value

    dependencies = {
        "app": ModuleType("app"),
        "app.blueprints": ModuleType("app.blueprints"),
        "app.blueprints.reports": ModuleType("app.blueprints.reports"),
        "app.blueprints.reports.service": ModuleType(
            "app.blueprints.reports.service"
        ),
        "app.extensions": ModuleType("app.extensions"),
        "app.models": ModuleType("app.models"),
        "app.models.user": ModuleType("app.models.user"),
        "apiflask": apiflask,
        "authlib": authlib,
        "authlib.jose": authlib_jose,
        "sqlalchemy": sqlalchemy,
    }
    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].auth = token_auth
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.user"].User = object

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("blueprints_init_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        app = Flask("rbac-tests")

        yield SimpleNamespace(
            module=module,
            token_auth=token_auth,
            session=session,
            audit=audit,
            app=app,
        )


def test_unauthenticated_user_receives_401(rbac_env):
    env = rbac_env
    env.token_auth.current_user = None
    protected = env.module.role_required("Admin")(lambda: "secret")

    with env.app.test_request_context("/admin"):
        with pytest.raises(HTTPError) as error:
            protected()

    assert error.value.status_code == 401
    env.audit.assert_not_called()
    env.session.commit.assert_not_called()


def test_user_without_required_role_receives_403_and_audit_entry(rbac_env):
    env = rbac_env
    env.token_auth.current_user = {"user_id": 7, "roles": ["Instructor"]}
    protected = env.module.role_required("Admin")(lambda: "secret")

    with env.app.test_request_context("/admin/users", method="DELETE"):
        with pytest.raises(HTTPError) as error:
            protected()

    assert error.value.status_code == 403
    assert env.audit.call_args.kwargs["action"] == "ACCESS_DENIED"
    assert env.audit.call_args.kwargs["user_id"] == 7
    assert env.audit.call_args.kwargs["new_value"]["required_roles"] == ["Admin"]
    assert env.audit.call_args.kwargs["new_value"]["user_roles"] == ["Instructor"]
    env.session.commit.assert_called_once()


def test_user_with_one_of_allowed_roles_can_access(rbac_env):
    env = rbac_env
    env.token_auth.current_user = {"user_id": 7, "roles": ["Receptionist"]}
    protected = env.module.role_required(["Admin", "Receptionist"])(
        lambda: "allowed"
    )

    with env.app.test_request_context("/keys"):
        assert protected() == "allowed"

    env.audit.assert_not_called()
    env.session.commit.assert_not_called()


def test_role_check_uses_current_token_roles_not_unrelated_user_fields(rbac_env):
    env = rbac_env
    env.token_auth.current_user = {
        "user_id": 9,
        "roles": [],
        "is_admin": True,
    }
    protected = env.module.role_required("Admin")(lambda: "secret")

    with env.app.test_request_context("/admin"):
        with pytest.raises(HTTPError) as error:
            protected()

    assert error.value.status_code == 403
    assert env.audit.call_args.kwargs["new_value"]["user_roles"] == []
