"""Unit tests for issue-ticket creation and status changes."""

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
    / "issues"
    / "service.py"
)


class AbortError(Exception):
    def __init__(self, status_code, message=None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _abort(status_code, message=None):
    raise AbortError(status_code, message)


@pytest.fixture
def issues_env():
    class Classroom:
        pass

    class IssueTicket:
        query = MagicMock()

        def __init__(self, **values):
            self.__dict__.update(values)
            self.id = 31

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
        "app.models.issue_ticket": ModuleType("app.models.issue_ticket"),
        "apiflask": apiflask,
    }
    dependencies["app.blueprints.reports.service"].create_audit_log = audit
    dependencies["app.extensions"].db = SimpleNamespace(session=session)
    dependencies["app.models.classroom"].Classroom = Classroom
    dependencies["app.models.issue_ticket"].IssueTicket = IssueTicket

    with patch.dict(modules, dependencies):
        spec = spec_from_file_location("issues_service_under_test", SOURCE)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        yield SimpleNamespace(
            module=module,
            Classroom=Classroom,
            IssueTicket=IssueTicket,
            session=session,
            audit=audit,
        )


def test_issue_creation_trims_title_and_creates_audit_entry(issues_env):
    env = issues_env
    env.session.get.return_value = SimpleNamespace(id="I1")

    issue = env.module.create_issue(
        {
            "room_id": "I1",
            "title": "  Nem működik a projektor  ",
            "description": "A kép nem jelenik meg.",
        },
        user_id=4,
    )

    assert issue.title == "Nem működik a projektor"
    assert issue.room_id == "I1"
    assert issue.user_id == 4
    assert issue.status == "open"
    assert env.audit.call_args.kwargs["action"] == "ISSUE_CREATED"
    assert env.audit.call_args.kwargs["new_value"]["status"] == "open"
    env.session.commit.assert_called_once()


def test_issue_creation_rejects_unknown_room(issues_env):
    env = issues_env
    env.session.get.return_value = None

    with pytest.raises(AbortError) as error:
        env.module.create_issue(
            {"room_id": "NINCS", "title": "Hibás lámpa"}, user_id=4
        )

    assert error.value.status_code == 404
    env.session.add.assert_not_called()
    env.audit.assert_not_called()


def test_issue_creation_rejects_blank_title(issues_env):
    env = issues_env
    env.session.get.return_value = SimpleNamespace(id="I1")

    with pytest.raises(AbortError) as error:
        env.module.create_issue({"room_id": "I1", "title": "   "}, user_id=4)

    assert error.value.status_code == 400
    env.session.add.assert_not_called()
    env.audit.assert_not_called()


@pytest.mark.parametrize("status", ["unknown", "done", "OPEN"])
def test_issue_status_rejects_unsupported_value(issues_env, status):
    env = issues_env

    with pytest.raises(AbortError) as error:
        env.module.update_issue_status(31, status, user_id=2)

    assert error.value.status_code == 400
    env.IssueTicket.query.get_or_404.assert_not_called()
    env.audit.assert_not_called()


def test_issue_status_change_is_audited(issues_env):
    env = issues_env
    issue = SimpleNamespace(id=31, status="open")
    env.IssueTicket.query.get_or_404.return_value = issue

    updated = env.module.update_issue_status(31, "in_progress", user_id=2)

    assert updated.status == "in_progress"
    assert env.audit.call_args.kwargs["action"] == "ISSUE_UPDATED"
    assert env.audit.call_args.kwargs["old_value"] == {"status": "open"}
    assert env.audit.call_args.kwargs["new_value"] == {"status": "in_progress"}
    env.session.commit.assert_called_once()


def test_unchanged_issue_status_does_not_create_duplicate_audit_log(issues_env):
    env = issues_env
    issue = SimpleNamespace(id=31, status="open")
    env.IssueTicket.query.get_or_404.return_value = issue

    result = env.module.update_issue_status(31, "open", user_id=2)

    assert result is issue
    env.audit.assert_not_called()
    env.session.commit.assert_not_called()
