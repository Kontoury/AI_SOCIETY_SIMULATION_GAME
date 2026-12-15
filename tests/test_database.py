"""SQLite persistence tests; no Pygame/window is required."""

import json
import sqlite3

from src.config.ideologies import IDEOLOGIES
from src.config.roles import ROLES, Role
from src.narrative.reports import generate_final_report, generate_history_reports
from src.simulation.engine import simulate
from src.simulation.state import create_initial_state
from src.persistence.database import GameDatabase


def _choices():
    return {role: IDEOLOGIES[role][0] for role in ROLES}


def test_database_records_full_playthrough_and_discoveries(tmp_path):
    database = GameDatabase(tmp_path / "test_society.db")
    choices = _choices()
    initial = create_initial_state(choices)
    history = simulate(initial, choices)
    reports = generate_history_reports(history)
    final_report = generate_final_report(history)

    experiment_id = database.create_experiment(choices, initial)
    assert experiment_id > 0

    # Saving the same unlocked report twice must not create duplicate rows.
    first_outcome_id = database.record_discovered_outcome(experiment_id, history.all_states[1], reports[0])
    repeated_outcome_id = database.record_discovered_outcome(experiment_id, history.all_states[1], reports[0])
    assert repeated_outcome_id == first_outcome_id

    for index in range(2, len(history.all_states)):
        database.record_discovered_outcome(experiment_id, history.all_states[index], reports[index - 1])

    database.complete_experiment(experiment_id, final_report)

    saved = database.get_experiment(experiment_id)
    assert saved is not None
    assert saved["status"] == "completed"
    assert saved["final_archetype_title"] == final_report.final_archetype.title
    with sqlite3.connect(database.db_path) as connection:
        final_json = connection.execute(
            "SELECT final_report_json FROM experiments WHERE id = ?", (experiment_id,)
        ).fetchone()[0]
        stored_final = json.loads(final_json)
        assert stored_final["final_archetype"]["description"] == final_report.final_archetype.description
    assert len(saved["minister_choices"]) == len(ROLES) == 10
    assert saved["discovered_years"] == [10, 25, 50, 100]

    with sqlite3.connect(database.db_path) as connection:
        outcomes = connection.execute(
            "SELECT id, year, report_json, state_json FROM discovered_outcomes "
            "WHERE experiment_id = ? ORDER BY year", (experiment_id,)
        ).fetchall()
        assert len(outcomes) == 4

        expected_variables = len(history.initial.values)
        values_count = connection.execute(
            "SELECT COUNT(*) FROM outcome_values ov "
            "JOIN discovered_outcomes o ON o.id = ov.outcome_id "
            "WHERE o.experiment_id = ?", (experiment_id,)
        ).fetchone()[0]
        assert values_count == expected_variables * 4

        section_count = connection.execute(
            "SELECT COUNT(*) FROM outcome_sections os "
            "JOIN discovered_outcomes o ON o.id = os.outcome_id "
            "WHERE o.experiment_id = ?", (experiment_id,)
        ).fetchone()[0]
        assert section_count == 6 * 4

        # Detailed narrative and state snapshots remain readable JSON.
        assert json.loads(outcomes[0][2])["year"] == 10
        assert json.loads(outcomes[0][3])["year"] == 10


def test_different_minister_profiles_are_saved_separately(tmp_path):
    database = GameDatabase(tmp_path / "profiles.db")
    first = _choices()
    second = dict(first)
    teacher_options = IDEOLOGIES[Role.teacher]
    second[Role.teacher] = next(option for option in teacher_options if option != first[Role.teacher])

    first_id = database.create_experiment(first, create_initial_state(first))
    second_id = database.create_experiment(second, create_initial_state(second))

    assert first_id != second_id
    first_saved = database.get_experiment(first_id)
    second_saved = database.get_experiment(second_id)
    assert first_saved["minister_choices"] != second_saved["minister_choices"]
    assert first_saved["choices_signature"] != second_saved["choices_signature"]


def test_invalid_discovery_year_is_rejected(tmp_path):
    database = GameDatabase(tmp_path / "invalid.db")
    choices = _choices()
    experiment_id = database.create_experiment(choices, create_initial_state(choices))
    history = simulate(create_initial_state(choices), choices)
    report = generate_history_reports(history)[0]

    invalid_state = history.all_states[1]
    invalid_state.year = 5
    try:
        database.record_discovered_outcome(experiment_id, invalid_state, report)
    except ValueError as exc:
        assert "Unsupported discovery year" in str(exc)
    else:
        raise AssertionError("Expected invalid discovery year to raise ValueError")
