# Project architecture map

## Runtime flow

```text
main.py
  └── src.ui.app.main()
        └── App.run()  (Pygame state machine)
              ├── StartScreen       -> begin experiment
              ├── SetupScreen       -> choose an ideology for each of 10 roles
              ├── InitScreen        -> opening transition
              ├── Simulation engine -> calculate Years 0, 10, 25, 50 and 100
              ├── ObservationScreen -> reveal and inspect one era at a time
              └── FinalReportScreen -> century summary and graph
```

## Code responsibilities

| Area | Files | Responsibility |
|---|---|---|
| Entry point | `main.py` | Starts the Pygame application. |
| Application/UI flow | `src/ui/app.py`, `src/ui/screens/` | Manages screens, input, the timeline and which era is unlocked. |
| Game configuration | `src/config/roles.py`, `ideologies.py`, `influence.py`, `variables.py`, `cross_domain.py` | Defines the ten roles, their ideology choices, influence weights and the society variables/rules. |
| Simulation | `src/simulation/state.py`, `engine.py`, `conflicts.py`, `momentum.py` | Holds state/history and calculates the deterministic consequences of the selected ideologies. It does not perform file or database I/O. |
| Narrative | `src/narrative/` | Turns simulation history into era reports, trends, conflicts, causal chains and the final archetype. |
| Persistence (added) | `src/persistence/database.py`, `schema.sql` | Creates and writes the SQLite database. |
| Tests | `tests/` | Checks the deterministic engine, narrative, state and database. |

## Where the player's choices enter the simulation

`SetupScreen` has one page for each member of `ROLES`. Each page changes `SetupScreen.choices`, a mapping of `Role -> ideology string`. When the player presses Begin, `App._start_init()` copies that mapping and `App._start_simulation()` passes it to `create_initial_state()` and `simulate()`.

There are currently ten role/ideology selections and no separate mid-simulation policy-decision events. The database therefore stores the actual choices the current game exposes, rather than inventing additional decisions.

## How persistence is triggered

```text
Player confirms all role ideologies
  -> App._start_simulation()
      -> create experiment row
      -> save ten rows in minister_choices
      -> save Year 10 (unlocked immediately)

Player presses ADVANCE in the observation timeline
  -> ObservationScreen increments max_unlocked
  -> App saves that newly unlocked year (25, 50 or 100)
      -> save state variables and all six narrative sections
      -> save the full era report as JSON
      -> at Year 100, save the final report and mark experiment completed
```

Moving backward through an already-unlocked timeline does not write again. A unique constraint on `(experiment_id, year)` plus an idempotent insert makes repeated saves safe.

## Database relationship map

```text
experiments 1 ────────< minister_choices
     │
     └───────────────< discovered_outcomes
                              │
                              ├────────< outcome_values
                              └────────< outcome_sections
```

An experiment is one playthrough. It has ten role/ideology rows and up to four discovered outcome rows. Each discovered outcome has one row per simulated variable and one row per narrative domain. The complete report JSON is also retained so richer report details (conflicts, trends and causal chains) are not lost.
