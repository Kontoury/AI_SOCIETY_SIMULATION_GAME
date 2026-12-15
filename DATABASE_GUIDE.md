# SQLite database guide

The game uses Python's built-in `sqlite3` module. No database server or extra Python package is required.

## Where the database lives

The project ZIP includes an initialized, empty database. If the file is removed, the game recreates it on the next start:

```text
data/society_simulation.db
```

The `data` folder is created automatically. The database is local to this project and is not committed as a pre-populated file; it is created on the player's machine when the application runs.

## What gets saved

A playthrough is created after the player confirms the ten role/ideology selections. The simulation engine still calculates all eras in memory, but the database records an era only when the player unlocks it in the observation screen.

- Year 10 is recorded when the first observation screen opens.
- Years 25, 50 and 100 are recorded when the player advances to them.
- Reopening an already-unlocked year does not create another discovery row.
- Unlocking Year 100 also stores the final archetype, century summary, fault lines and long-term consequences, and marks the playthrough complete.

In the current game, the player's configurable choices are the ideologies selected for the ten institutional roles. The code does not currently contain separate mid-simulation policy-choice events, so those are not fabricated as database decisions.

## Tables

| Table | Purpose |
|---|---|
| `experiments` | One row per playthrough, including timestamps and the final century-level result and the complete final report. |
| `minister_choices` | The ideology selected for each role in that playthrough. |
| `discovered_outcomes` | One row for each discovered year (10, 25, 50 or 100), including a deterministic outcome fingerprint and JSON snapshots. |
| `outcome_values` | Individual variable values for each discovered outcome, so SQL can filter and compare metrics. |
| `outcome_sections` | The six narrative sections generated for each discovered year. |

Foreign keys connect child rows to their playthrough/outcome. A uniqueness constraint on `(experiment_id, year)` prevents duplicate discoveries within one playthrough. The outcome fingerprint also makes identical configurations and results easy to identify across different playthroughs.

## Example SQL queries

Run these from an SQLite browser or the `sqlite3` command-line tool after playing the game.

### List all playthroughs

```sql
SELECT id, started_at, status, final_archetype_title
FROM experiments
ORDER BY started_at DESC;
```

### See the selected ideology for every role in a playthrough

```sql
SELECT role, ideology
FROM minister_choices
WHERE experiment_id = 1
ORDER BY role;
```

### See which years the player discovered

```sql
SELECT year, discovered_at, outcome_signature
FROM discovered_outcomes
WHERE experiment_id = 1
ORDER BY year;
```

### Find the highest recorded value of a variable

```sql
SELECT e.id AS experiment_id, o.year, v.value
FROM outcome_values AS v
JOIN discovered_outcomes AS o ON o.id = v.outcome_id
JOIN experiments AS e ON e.id = o.experiment_id
WHERE v.variable = 'public_health'
ORDER BY v.value DESC;
```

### Find outcomes produced by a particular minister ideology

```sql
SELECT e.id AS experiment_id, o.year, o.outcome_signature
FROM experiments AS e
JOIN minister_choices AS m ON m.experiment_id = e.id
JOIN discovered_outcomes AS o ON o.experiment_id = e.id
WHERE m.role = 'tax_minister'
  AND m.ideology = 'progressive_tax'
ORDER BY e.id, o.year;
```

## Implementation entry points

- `src/persistence/database.py` creates the schema and exposes the persistence methods.
- `src/ui/app.py` starts a database experiment after minister selection and records an outcome when the player unlocks each era.
- `tests/test_database.py` checks the schema, idempotent discovery recording, minister-profile retention and final completion.
