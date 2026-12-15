"""Tests for database data preparation that do not require a running MySQL server."""

import json

import pytest

from src.config.ideologies import IDEOLOGIES
from src.config.roles import ROLES, Role
from src.persistence.database import (
    _json_dump,
    _normalise_choices,
    _signature,
    _database_name_is_safe,
    default_schema_path,
)


def _choices():
    return {role: IDEOLOGIES[role][0] for role in ROLES}


def test_normalise_choices_keeps_all_ten_roles_in_project_order():
    choices = _normalise_choices(_choices())
    assert list(choices) == [role.value for role in ROLES]
    assert len(choices) == 10


def test_normalise_choices_rejects_missing_role():
    choices = _choices()
    choices.pop(Role.teacher)
    with pytest.raises(ValueError, match="missing"):
        _normalise_choices(choices)


def test_json_dump_and_signature_are_deterministic():
    payload = {"year": 10, "values": {"health": 75.0, "education": 80.0}}
    assert json.loads(_json_dump(payload)) == payload
    assert _signature(payload) == _signature(payload)
    assert len(_signature(payload)) == 64


def test_database_name_validation():
    assert _database_name_is_safe("society_simulation")
    assert not _database_name_is_safe("society-simulation")
    assert not _database_name_is_safe("society`simulation")


def test_mysql_setup_script_exists_and_contains_all_five_tables():
    sql = default_schema_path().read_text(encoding="utf-8").lower()
    for table in (
        "experiments", "minister_choices", "discovered_outcomes",
        "outcome_values", "outcome_sections",
    ):
        assert f"create table if not exists {table}" in sql
    assert "foreign key" in sql
    assert "engine=innodb" in sql


def test_initialise_executes_mysql_setup_script_without_sqlite(monkeypatch):
    from types import SimpleNamespace
    import src.persistence.database as database_module

    executed = []
    connection_calls = []

    class FakeCursor:
        def execute(self, statement):
            executed.append(statement)

        def close(self):
            pass

    class FakeConnection:
        def cursor(self, *args, **kwargs):
            return FakeCursor()

        def commit(self):
            pass

        def rollback(self):
            raise AssertionError("Unexpected rollback")

        def close(self):
            pass

    def fake_connect(**kwargs):
        connection_calls.append(kwargs)
        return FakeConnection()

    monkeypatch.setattr(
        database_module, "mysql_connector",
        SimpleNamespace(connect=fake_connect),
    )
    database = database_module.GameDatabase.__new__(database_module.GameDatabase)
    database.initialise()

    assert "database" not in connection_calls[0]
    assert executed[0].startswith("CREATE DATABASE IF NOT EXISTS society_simulation")
    assert executed[1] == "USE society_simulation"
    assert sum(statement.startswith("CREATE TABLE IF NOT EXISTS") for statement in executed) == 5


class _FakeCursor:
    def __init__(self, fetchone_results=(), lastrowid=123):
        self.fetchone_results = list(fetchone_results)
        self.lastrowid = lastrowid
        self.executed = []
        self.closed = False

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.fetchone_results.pop(0) if self.fetchone_results else None

    def fetchall(self):
        return []

    def close(self):
        self.closed = True


class _FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self, **kwargs):
        assert kwargs == {"dictionary": True}
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def _fake_database(monkeypatch, cursor):
    from src.persistence.database import GameDatabase

    connection = _FakeConnection(cursor)
    database = GameDatabase.__new__(GameDatabase)
    monkeypatch.setattr(database, "_connect", lambda include_database=True: connection)
    return database, connection


def test_create_experiment_uses_mysql_placeholders_and_saves_ten_choices(monkeypatch):
    cursor = _FakeCursor(lastrowid=42)
    database, connection = _fake_database(monkeypatch, cursor)

    from src.simulation.state import create_initial_state

    choices = _choices()
    experiment_id = database.create_experiment(choices, create_initial_state(choices))

    assert experiment_id == 42
    assert len(cursor.executed) == 11  # One experiment row plus ten role rows.
    assert all("%s" in sql for sql, _ in cursor.executed)
    minister_inserts = [sql for sql, _ in cursor.executed if "INSERT INTO minister_choices" in sql]
    assert len(minister_inserts) == 10
    assert connection.committed and connection.closed


def test_record_outcome_saves_values_and_six_narrative_sections(monkeypatch):
    from src.narrative.reports import generate_history_reports
    from src.simulation.engine import simulate
    from src.simulation.state import create_initial_state

    cursor = _FakeCursor(fetchone_results=[{"id": 42}, None], lastrowid=77)
    database, connection = _fake_database(monkeypatch, cursor)
    choices = _choices()
    history = simulate(create_initial_state(choices), choices)
    report = generate_history_reports(history)[0]

    outcome_id = database.record_discovered_outcome(42, history.all_states[1], report)

    assert outcome_id == 77
    value_inserts = [sql for sql, _ in cursor.executed if "INSERT INTO outcome_values" in sql]
    section_inserts = [sql for sql, _ in cursor.executed if "INSERT INTO outcome_sections" in sql]
    assert len(value_inserts) == len(history.initial.values)
    assert len(section_inserts) == 6
    assert all("%s" in sql for sql, _ in cursor.executed)
    assert connection.committed and connection.closed


def test_recording_an_existing_year_does_not_insert_duplicates(monkeypatch):
    from src.narrative.reports import generate_history_reports
    from src.simulation.engine import simulate
    from src.simulation.state import create_initial_state

    cursor = _FakeCursor(fetchone_results=[{"id": 42}, {"id": 77}])
    database, connection = _fake_database(monkeypatch, cursor)
    choices = _choices()
    history = simulate(create_initial_state(choices), choices)
    report = generate_history_reports(history)[0]

    outcome_id = database.record_discovered_outcome(42, history.all_states[1], report)

    assert outcome_id == 77
    assert len(cursor.executed) == 2  # Existence check + existing-outcome lookup only.
    assert connection.committed
