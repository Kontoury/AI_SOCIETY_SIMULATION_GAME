"""MySQL persistence for The World Machine.

The simulation engine remains independent of SQL. The Pygame application calls
this class after minister selection and whenever the player discovers a new era.

Uses the CBSE-familiar mysql.connector API: connect(), cursor(), execute(),
fetchone(), fetchall(), commit() and rollback().
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from pathlib import Path
import re

from src.config.roles import Role, ROLES
from src.simulation.state import State
from src.persistence.mysql_config import MYSQL_DATABASE, get_mysql_config

try:
    import mysql.connector as mysql_connector
except ImportError:  # Keep the game importable; persistence reports a clear setup error.
    mysql_connector = None


def _now() -> datetime:
    """MySQL DATETIME has no timezone; store UTC as a naive datetime."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _json_safe(value):
    """Convert dataclasses, enums and nested containers into JSON-safe values."""
    if is_dataclass(value):
        return {item.name: _json_safe(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(_json_safe(key)): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise TypeError(f"Cannot serialize value of type {type(value).__name__}")


def _json_dump(value) -> str:
    return json.dumps(
        _json_safe(value), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )


def _normalise_choices(choices: dict) -> dict[str, str]:
    normalised = {
        role.value if isinstance(role, Role) else str(role): str(ideology)
        for role, ideology in choices.items()
    }
    expected = {role.value for role in ROLES}
    if set(normalised) != expected:
        missing = sorted(expected - set(normalised))
        extra = sorted(set(normalised) - expected)
        raise ValueError(
            f"Expected choices for all {len(ROLES)} roles; missing={missing}, extra={extra}"
        )
    return {role.value: normalised[role.value] for role in ROLES}


def _signature(payload) -> str:
    canonical = _json_dump(payload).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _slug(text: str) -> str:
    slug = text.lower().replace("&", " and ")
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")
    return slug or "other"


def _database_name_is_safe(name: str) -> bool:
    """Database names are SQL identifiers, not query values."""
    return bool(re.fullmatch(r"[A-Za-z0-9_]+", name))


def default_schema_path() -> Path:
    """Return the setup SQL file, independent of the current working directory."""
    project_root = Path(__file__).resolve().parents[2]
    return project_root / "database" / "mysql_setup.sql"


class GameDatabase:
    """Small MySQL repository used by the graphical application.

    Every public write is a transaction. A failed database connection is reported
    to the console by the application, while the simulation itself can still run.
    """

    def __init__(self):
        if mysql_connector is None:
            raise RuntimeError(
                "MySQL connector is not installed. Run: "
                "python -m pip install mysql-connector-python"
            )
        if not _database_name_is_safe(MYSQL_DATABASE):
            raise ValueError("MYSQL_DATABASE must contain only letters, numbers and underscores")
        self.initialise()

    def _connect(self, include_database=True):
        if mysql_connector is None:
            raise RuntimeError(
                "mysql-connector-python is missing. Install it with: "
                "python -m pip install mysql-connector-python"
            )
        return mysql_connector.connect(**get_mysql_config(include_database=include_database))

    @contextmanager
    def _transaction(self):
        connection = self._connect(include_database=True)
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            yield connection, cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def initialise(self) -> None:
        """Create the database and its tables if they do not already exist."""
        schema_path = default_schema_path()
        if not schema_path.is_file():
            raise FileNotFoundError(f"MySQL setup script was not found: {schema_path}")

        # First connect to the MySQL server without selecting a database. The SQL
        # setup script creates the database, selects it, and creates all tables.
        connection = self._connect(include_database=False)
        cursor = None
        try:
            cursor = connection.cursor()
            script = schema_path.read_text(encoding="utf-8")
            # Remove full-line SQL comments, then execute each ordinary DDL
            # statement separately (the file contains no procedures/triggers).
            script = "\n".join(
                line for line in script.splitlines()
                if not line.lstrip().startswith("--")
            )
            for statement in script.split(";"):
                statement = statement.strip()
                if statement:
                    cursor.execute(statement)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def create_experiment(self, choices: dict, initial_state: State) -> int:
        """Create one playthrough and save its ten role/ideology selections."""
        normalised = _normalise_choices(choices)
        if initial_state.year != 0:
            raise ValueError("An experiment must begin with the Year 0 state")

        choices_signature = _signature(normalised)
        initial_state_json = _json_dump(initial_state.to_dict())
        with self._transaction() as (connection, cursor):
            cursor.execute(
                """INSERT INTO experiments
                   (started_at, status, choices_signature, initial_state_json)
                   VALUES (%s, 'in_progress', %s, %s)""",
                (_now(), choices_signature, initial_state_json),
            )
            experiment_id = int(cursor.lastrowid)
            for role, ideology in normalised.items():
                cursor.execute(
                    "INSERT INTO minister_choices (experiment_id, role, ideology) VALUES (%s, %s, %s)",
                    (experiment_id, role, ideology),
                )
        return experiment_id

    def record_discovered_outcome(self, experiment_id: int, state: State, report) -> int:
        """Save a milestone once; revisiting an unlocked year creates no duplicate."""
        if state.year not in (10, 25, 50, 100):
            raise ValueError(f"Unsupported discovery year: {state.year}")
        if int(report.year) != int(state.year):
            raise ValueError("The report year must match the state year")

        choices = _normalise_choices(state.choices)
        state_payload = state.to_dict()
        report_payload = _json_safe(report)
        outcome_signature = _signature({
            "year": state.year,
            "choices": choices,
            "values": state.values,
        })
        domain_sections = list(getattr(report, "domain_sections", []))

        with self._transaction() as (connection, cursor):
            cursor.execute("SELECT id FROM experiments WHERE id = %s", (int(experiment_id),))
            if cursor.fetchone() is None:
                raise ValueError(f"Experiment {experiment_id} does not exist")

            cursor.execute(
                "SELECT id FROM discovered_outcomes WHERE experiment_id = %s AND `year` = %s",
                (int(experiment_id), int(state.year)),
            )
            existing = cursor.fetchone()
            if existing is not None:
                return int(existing["id"])

            cursor.execute(
                """INSERT INTO discovered_outcomes
                   (experiment_id, `year`, discovered_at, outcome_signature,
                    opening, ideology_sentence, state_json, report_json)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    int(experiment_id), int(state.year), _now(), outcome_signature,
                    str(report.opening), str(report.ideology_sentence),
                    _json_dump(state_payload), _json_dump(report_payload),
                ),
            )
            outcome_id = int(cursor.lastrowid)
            for name, value in state.values.items():
                cursor.execute(
                    "INSERT INTO outcome_values (outcome_id, variable, value) VALUES (%s, %s, %s)",
                    (outcome_id, str(name), float(value)),
                )
            for section in domain_sections:
                cursor.execute(
                    """INSERT INTO outcome_sections (outcome_id, domain, title, narrative)
                       VALUES (%s, %s, %s, %s)""",
                    (outcome_id, _slug(section.title), str(section.title), str(section.text)),
                )
        return outcome_id

    def complete_experiment(self, experiment_id: int, final_report) -> None:
        """Save the century-level conclusion and mark the experiment complete."""
        archetype = final_report.final_archetype
        with self._transaction() as (connection, cursor):
            cursor.execute("SELECT id FROM experiments WHERE id = %s", (int(experiment_id),))
            if cursor.fetchone() is None:
                raise ValueError(f"Experiment {experiment_id} does not exist")
            cursor.execute(
                """UPDATE experiments
                   SET status = 'completed',
                       completed_at = COALESCE(completed_at, %s),
                       final_archetype_key = %s,
                       final_archetype_title = %s,
                       century_summary = %s,
                       major_fault_lines_json = %s,
                       long_term_consequences_json = %s,
                       final_state_json = %s,
                       final_report_json = %s
                   WHERE id = %s""",
                (
                    _now(), str(archetype.key), str(archetype.title),
                    str(final_report.century_summary), _json_dump(final_report.major_fault_lines),
                    _json_dump(final_report.long_term_consequences),
                    _json_dump(final_report.final_state), _json_dump(final_report),
                    int(experiment_id),
                ),
            )

    def list_experiments(self) -> list[dict]:
        """Return a newest-first list of saved playthroughs."""
        with self._transaction() as (connection, cursor):
            cursor.execute(
                """SELECT id, started_at, completed_at, status,
                          final_archetype_title, century_summary
                   FROM experiments ORDER BY id DESC"""
            )
            return cursor.fetchall()

    def get_experiment(self, experiment_id: int) -> dict | None:
        """Return an experiment with its minister choices and discovered years."""
        with self._transaction() as (connection, cursor):
            cursor.execute("SELECT * FROM experiments WHERE id = %s", (int(experiment_id),))
            row = cursor.fetchone()
            if row is None:
                return None
            result = dict(row)
            cursor.execute(
                "SELECT role, ideology FROM minister_choices WHERE experiment_id = %s ORDER BY role",
                (int(experiment_id),),
            )
            result["minister_choices"] = cursor.fetchall()
            cursor.execute(
                "SELECT `year` FROM discovered_outcomes WHERE experiment_id = %s ORDER BY `year`",
                (int(experiment_id),),
            )
            result["discovered_years"] = [item["year"] for item in cursor.fetchall()]
            return result
