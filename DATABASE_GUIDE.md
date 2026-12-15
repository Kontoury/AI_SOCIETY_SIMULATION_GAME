# MySQL database guide — The World Machine

This project uses **MySQL with Python's `mysql.connector` module**. It does not use SQLite.

## 1. What the database stores

One row in `experiments` represents one complete run of the simulation. The game also records:

- The ten institutional roles and the ideology selected for each role.
- Each milestone outcome the player has unlocked: Year 10, 25, 50 and 100.
- The numerical value of every society variable at each discovered milestone.
- The six narrative domain sections for each discovered milestone.
- The final archetype, century summary, fault lines, consequences and final report.

The game does not have separate mid-simulation policy choices. The player's configurable choices are the ten role/ideology selections, and those are what the database records.

## 2. The five tables

| Table | Purpose | Main key / relationship |
|---|---|---|
| `experiments` | One row for each playthrough | `id` is the primary key |
| `minister_choices` | Ten role/ideology selections per playthrough | Composite primary key: (`experiment_id`, `role`); `experiment_id` references `experiments.id` |
| `discovered_outcomes` | One row for each unlocked milestone | `id` is the primary key; `experiment_id` references `experiments.id`; one year per experiment |
| `outcome_values` | Numerical variable values for an outcome | Composite primary key: (`outcome_id`, `variable`); `outcome_id` references `discovered_outcomes.id` |
| `outcome_sections` | Narrative text for each outcome's six domains | Composite primary key: (`outcome_id`, `domain`); `outcome_id` references `discovered_outcomes.id` |

All five tables use the InnoDB storage engine so MySQL enforces foreign-key relationships.

## 3. Install the Python package

Open a terminal in the project folder and run:

```bash
python -m pip install -r requirements.txt
```

This installs Pygame and `mysql-connector-python`. The Python standard library already provides the JSON, hashing and date/time modules used by the persistence code.

## 4. Set up MySQL Server

MySQL Server must be installed and running on the computer. MySQL Workbench is a graphical program that can connect to the server and run SQL statements; Workbench alone is not a replacement for MySQL Server.

Open `src/persistence/mysql_config.py` and check these settings:

```python
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = ""  # Enter your MySQL password between the quotes, if one is set.
MYSQL_DATABASE = "society_simulation"
MYSQL_PORT = 3306
```

Change `MYSQL_PASSWORD` to the password configured for your MySQL account. If you use a different MySQL username, update `MYSQL_USER` too.

## 5. Create the database and tables

There are two ways to do this:

**Option A — let the game do it:** with MySQL Server running and the connection settings correct, launch the game. `GameDatabase` runs `database/mysql_setup.sql` automatically. The database and tables are created if they do not already exist.

**Option B — run the SQL script yourself:** open MySQL Workbench, connect to your local MySQL Server, open `database/mysql_setup.sql`, and execute the whole script. It contains `CREATE DATABASE`, `USE`, and five `CREATE TABLE` statements. Then launch the game.

The setup script is safe to run more than once because it uses `CREATE DATABASE IF NOT EXISTS` and `CREATE TABLE IF NOT EXISTS`.

## 6. Run and test the game

```bash
python main.py
```

Start a new experiment and finish the ten minister/ideology selections. The game saves the experiment and all ten selections, then saves Year 10 when the first observation screen opens. Each time you advance to a newly unlocked year, that milestone is saved. Year 100 also saves the final report and changes the experiment status to `completed`.

The game prints database connection and save messages in the terminal. If the connection fails, the simulation can still run, but it will not save database records. Check the terminal message and the settings in `mysql_config.py`.

## 7. View the records in MySQL Workbench

Connect to the same MySQL Server account used in `mysql_config.py`. In the Schemas panel, refresh the schemas and expand `society_simulation` → `Tables`. You should see the five tables.

Right-click a table and choose **Select Rows - Limit 1000**, or open a new SQL tab and run the example queries below.

## 8. Example SQL queries for a demonstration

### Show all playthroughs

```sql
SELECT id, started_at, completed_at, status, final_archetype_title
FROM experiments
ORDER BY id DESC;
```

### Show the ten selected role/ideology combinations for one playthrough

```sql
SELECT role, ideology
FROM minister_choices
WHERE experiment_id = 1
ORDER BY role;
```

### Show the milestones discovered by the player

```sql
SELECT `year`, discovered_at, outcome_signature
FROM discovered_outcomes
WHERE experiment_id = 1
ORDER BY `year`;
```

### Join playthroughs with their minister choices

```sql
SELECT e.id AS experiment_id, e.status, m.role, m.ideology
FROM experiments AS e
INNER JOIN minister_choices AS m
    ON e.id = m.experiment_id
ORDER BY e.id, m.role;
```

### Count how many outcomes have been discovered at each year

```sql
SELECT `year`, COUNT(*) AS discoveries
FROM discovered_outcomes
GROUP BY `year`
ORDER BY `year`;
```

### Find the highest recorded value of a society variable

```sql
SELECT o.experiment_id, o.`year`, v.variable, v.value
FROM outcome_values AS v
INNER JOIN discovered_outcomes AS o
    ON v.outcome_id = o.id
WHERE v.variable = 'public_health'
ORDER BY v.value DESC;
```

## 9. Taking the database to another computer

MySQL data is stored inside the MySQL Server installation, not in a portable `.db` file. To move your saved playthroughs to a school computer, use MySQL Workbench's **Server → Data Export** feature to export the `society_simulation` schema (including its data) as a self-contained SQL file. On the school computer, install/start MySQL Server, open that export in MySQL Workbench and execute/import it. Also bring the game folder and install its Python requirements.

If the school computer does not allow software installation or starting MySQL Server, ask your teacher/lab administrator whether a MySQL server is already available. The game cannot connect to a MySQL database if no MySQL Server is running.
