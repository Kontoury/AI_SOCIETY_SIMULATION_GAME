# Project architecture map

## Runtime flow

```text
main.py
  └── src.ui.app.main()
        └── App.run()  (Pygame state machine)
              ├── StartScreen        -> begin experiment
              ├── SetupScreen        -> select an ideology for each of 10 roles
              ├── InitScreen         -> opening transition
              ├── Simulation engine  -> calculate Years 0, 10, 25, 50 and 100
              ├── ObservationScreen  -> reveal and inspect one era at a time
              └── FinalReportScreen  -> century summary and graph

Persistence side path:
  App -> GameDatabase -> mysql.connector -> local MySQL Server
```

## Code responsibilities

| Area | Files | Responsibility |
|---|---|---|
| Entry point | `main.py` | Starts the Pygame application. |
| Application/UI flow | `src/ui/app.py`, `src/ui/screens/` | Manages screens, input, timeline and which era is unlocked. |
| Game configuration | `src/config/roles.py`, `ideologies.py`, `influence.py`, `variables.py`, `cross_domain.py` | Defines ten roles, their ideology choices, influence weights and simulation rules. |
| Simulation | `src/simulation/state.py`, `engine.py`, `conflicts.py`, `momentum.py` | Calculates the deterministic consequences of selected ideologies; does not perform database I/O. |
| Narrative | `src/narrative/` | Generates era reports, trends, conflicts, causal chains and the final archetype. |
| MySQL persistence | `src/persistence/database.py`, `mysql_config.py` | Connects to MySQL and saves experiments, choices and discovered outcomes. |
| SQL schema | `database/mysql_setup.sql` | Creates the database and its five related tables. |
| Tests | `tests/` | Checks the simulation and database helper behaviour. |

## Player choices

The setup screen has one page for each role in `ROLES`. The selected values are stored in `SetupScreen.choices`, a mapping of `Role` to ideology string. The application passes this mapping to `create_initial_state()` and `simulate()`. There are ten role/ideology selections; the current game does not have separate mid-simulation policy-choice events.

## When database writes occur

1. After simulation setup is confirmed, the app creates an experiment and inserts all ten minister choices.
2. Year 10 is saved when the first observation screen opens.
3. Years 25, 50 and 100 are saved only when the player advances and unlocks those milestones.
4. At Year 100, the final report is saved and the experiment is marked completed.

Moving backwards through an already unlocked timeline does not save another discovery. A unique key on `(experiment_id, year)` and a pre-insert check make repeat saves idempotent.

## Database relationships

```text
experiments 1 ────────< minister_choices
     │
     └───────────────< discovered_outcomes
                              │
                              ├────────< outcome_values
                              └────────< outcome_sections
```

An experiment is one playthrough. It has ten minister-choice rows and up to four discovered-outcome rows. Each discovered outcome has numerical rows in `outcome_values` and narrative rows in `outcome_sections`. Complete JSON snapshots are also retained in LONGTEXT columns so details from reports are not lost.
