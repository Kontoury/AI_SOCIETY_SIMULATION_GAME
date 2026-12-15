CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL DEFAULT 'in_progress'
        CHECK (status IN ('in_progress', 'completed')),
    choices_signature TEXT NOT NULL,
    initial_state_json TEXT NOT NULL,
    final_archetype_key TEXT,
    final_archetype_title TEXT,
    century_summary TEXT,
    major_fault_lines_json TEXT,
    long_term_consequences_json TEXT,
    final_state_json TEXT,
    final_report_json TEXT
);

CREATE TABLE IF NOT EXISTS minister_choices (
    experiment_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    ideology TEXT NOT NULL,
    PRIMARY KEY (experiment_id, role),
    FOREIGN KEY (experiment_id) REFERENCES experiments(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS discovered_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id INTEGER NOT NULL,
    year INTEGER NOT NULL CHECK (year IN (10, 25, 50, 100)),
    discovered_at TEXT NOT NULL,
    outcome_signature TEXT NOT NULL,
    opening TEXT NOT NULL,
    ideology_sentence TEXT NOT NULL,
    state_json TEXT NOT NULL,
    report_json TEXT NOT NULL,
    UNIQUE (experiment_id, year),
    FOREIGN KEY (experiment_id) REFERENCES experiments(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS outcome_values (
    outcome_id INTEGER NOT NULL,
    variable TEXT NOT NULL,
    value REAL NOT NULL CHECK (value >= 0.0 AND value <= 100.0),
    PRIMARY KEY (outcome_id, variable),
    FOREIGN KEY (outcome_id) REFERENCES discovered_outcomes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS outcome_sections (
    outcome_id INTEGER NOT NULL,
    domain TEXT NOT NULL,
    title TEXT NOT NULL,
    narrative TEXT NOT NULL,
    PRIMARY KEY (outcome_id, domain),
    FOREIGN KEY (outcome_id) REFERENCES discovered_outcomes(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_experiments_started_at
    ON experiments(started_at);
CREATE INDEX IF NOT EXISTS idx_experiments_choices_signature
    ON experiments(choices_signature);
CREATE INDEX IF NOT EXISTS idx_outcomes_signature
    ON discovered_outcomes(outcome_signature);
CREATE INDEX IF NOT EXISTS idx_outcomes_year
    ON discovered_outcomes(year);
CREATE INDEX IF NOT EXISTS idx_outcome_values_variable_value
    ON outcome_values(variable, value);
