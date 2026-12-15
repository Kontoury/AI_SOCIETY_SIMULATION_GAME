"""SQLite persistence for The World Machine.

The simulation engine remains pure and deterministic. The Pygame application calls
this module when a player starts an experiment and unlocks each era report.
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
import sqlite3
from typing import Iterator

from src.config.roles import Role, ROLES
from src.simulation.state import State


_SCHEMA_PATH = Path(__file__).with_name("schema.sql")

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
    return json.dumps(_json_safe(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _normalise_choices(choices: dict) -> dict[str, str]:
    normalised = {role.value if isinstance(role, Role) else str(role): str(ideology)
                  for role, ideology in choices.items()}
    expected = {role.value for role in ROLES}
    if set(normalised) != expected:
        missing = sorted(expected - set(normalised))
        extra = sorted(set(normalised) - expected)
        raise ValueError(f"Expected choices for all {len(ROLES)} roles; missing={missing}, extra={extra}")
    return {role.value: normalised[role.value] for role in ROLES}


def _signature(payload) -> str:
    canonical = _json_dump(payload).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _slug(text: str) -> str:
    slug = text.lower().replace("&", " and ")
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")
    return slug or "other"


def default_database_path() -> Path:
    """Return the database path inside the project, independent of cwd."""
    project_root = Path(__file__).resolve().parents[2]
    return project_root / "data" / "society_simulation.db"


class GameDatabase:
    """Small SQLite repository used by the graphical application.

    Each public operation uses its own connection and transaction, so a database
    error cannot leave a connection open or partially write an outcome.
    """

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path is not None else default_database_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.db_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialise(self) -> None:
        """Create the schema if this is the first time the game is run."""
        connection = self._connect()
        try:
            connection.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
            connection.commit()
        finally:
            connection.close()

    def create_experiment(self, choices: dict, initial_state: State) -> int:
        """Create a playthrough and save the ten role/ideology selections."""
        normalised = _normalise_choices(choices)
        if initial_state.year != 0:
            raise ValueError("An experiment must begin with the Year 0 state")

        choices_signature = _signature(normalised)
        initial_state_json = _json_dump(initial_state.to_dict())
        with self._transaction() as connection:
            cursor = connection.execute(
                """INSERT INTO experiments
                   (started_at, status, choices_signature, initial_state_json)
                   VALUES (?, 'in_progress', ?, ?)""",
                (_now(), choices_signature, initial_state_json),
            )
            experiment_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO minister_choices (experiment_id, role, ideology) VALUES (?, ?, ?)",
                [(experiment_id, role, ideology) for role, ideology in normalised.items()],
            )
        return experiment_id

    def record_discovered_outcome(self, experiment_id: int, state: State, report) -> int:
        """Persist one era report the first time the player unlocks that year.

        Repeated calls for the same experiment/year are idempotent: revisiting a
        previously unlocked era does not create duplicate discovery records.
        """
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

        with self._transaction() as connection:
            experiment = connection.execute(
                "SELECT id FROM experiments WHERE id = ?", (int(experiment_id),)
            ).fetchone()
            if experiment is None:
                raise ValueError(f"Experiment {experiment_id} does not exist")

            existing = connection.execute(
                "SELECT id FROM discovered_outcomes WHERE experiment_id = ? AND year = ?",
                (int(experiment_id), int(state.year)),
            ).fetchone()
            if existing is not None:
                return int(existing["id"])

            cursor = connection.execute(
                """INSERT INTO discovered_outcomes
                   (experiment_id, year, discovered_at, outcome_signature,
                    opening, ideology_sentence, state_json, report_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    int(experiment_id), int(state.year), _now(), outcome_signature,
                    str(report.opening), str(report.ideology_sentence),
                    _json_dump(state_payload), _json_dump(report_payload),
                ),
            )
            outcome_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO outcome_values (outcome_id, variable, value) VALUES (?, ?, ?)",
                [(outcome_id, str(name), float(value)) for name, value in state.values.items()],
            )
            connection.executemany(
                """INSERT INTO outcome_sections (outcome_id, domain, title, narrative)
                   VALUES (?, ?, ?, ?)""",
                [
                    (outcome_id, _slug(section.title), str(section.title), str(section.text))
                    for section in domain_sections
                ],
            )
        return outcome_id

    def complete_experiment(self, experiment_id: int, final_report) -> None:
        """Mark the playthrough complete and save the century-level conclusion."""
        archetype = final_report.final_archetype
        with self._transaction() as connection:
            cursor = connection.execute(
                """UPDATE experiments
                   SET status = 'completed',
                       completed_at = COALESCE(completed_at, ?),
                       final_archetype_key = ?,
                       final_archetype_title = ?,
                       century_summary = ?,
                       major_fault_lines_json = ?,
                       long_term_consequences_json = ?,
                       final_state_json = ?,
                       final_report_json = ?
                   WHERE id = ?""",
                (
                    _now(), str(archetype.key), str(archetype.title),
                    str(final_report.century_summary), _json_dump(final_report.major_fault_lines),
                    _json_dump(final_report.long_term_consequences),
                    _json_dump(final_report.final_state), _json_dump(final_report), int(experiment_id),
                ),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"Experiment {experiment_id} does not exist")

    def list_experiments(self) -> list[dict]:
        """Return a compact, newest-first list useful for inspection and tests."""
        with self._transaction() as connection:
            rows = connection.execute(
                """SELECT id, started_at, completed_at, status,
                          final_archetype_title, century_summary
                   FROM experiments ORDER BY id DESC"""
            ).fetchall()
            return [dict(row) for row in rows]

    def get_experiment(self, experiment_id: int) -> dict | None:
        """Return an experiment with its minister choices and discovered years."""
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM experiments WHERE id = ?", (int(experiment_id),)
            ).fetchone()
            if row is None:
                return None
            result = dict(row)
            result["minister_choices"] = [
                dict(item) for item in connection.execute(
                    "SELECT role, ideology FROM minister_choices WHERE experiment_id = ? ORDER BY role",
                    (int(experiment_id),),
                ).fetchall()
            ]
            result["discovered_years"] = [
                item["year"] for item in connection.execute(
                    "SELECT year FROM discovered_outcomes WHERE experiment_id = ? ORDER BY year",
                    (int(experiment_id),),
                ).fetchall()
            ]
            return result
