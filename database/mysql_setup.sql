-- The World Machine: MySQL database setup
-- Run this whole script once in MySQL Workbench, or let the Python game run it.

CREATE DATABASE IF NOT EXISTS society_simulation
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE society_simulation;

CREATE TABLE IF NOT EXISTS experiments (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    started_at DATETIME NOT NULL,
    completed_at DATETIME NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'in_progress',
    choices_signature CHAR(64) NOT NULL,
    initial_state_json LONGTEXT NOT NULL,
    final_archetype_key VARCHAR(100) NULL,
    final_archetype_title VARCHAR(255) NULL,
    century_summary TEXT NULL,
    major_fault_lines_json LONGTEXT NULL,
    long_term_consequences_json LONGTEXT NULL,
    final_state_json LONGTEXT NULL,
    final_report_json LONGTEXT NULL,
    PRIMARY KEY (id),
    INDEX idx_experiments_started_at (started_at),
    INDEX idx_experiments_choices_signature (choices_signature)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS minister_choices (
    experiment_id BIGINT UNSIGNED NOT NULL,
    role VARCHAR(80) NOT NULL,
    ideology VARCHAR(120) NOT NULL,
    PRIMARY KEY (experiment_id, role),
    CONSTRAINT fk_minister_choices_experiment
        FOREIGN KEY (experiment_id) REFERENCES experiments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS discovered_outcomes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    experiment_id BIGINT UNSIGNED NOT NULL,
    `year` INT NOT NULL,
    discovered_at DATETIME NOT NULL,
    outcome_signature CHAR(64) NOT NULL,
    opening TEXT NOT NULL,
    ideology_sentence TEXT NOT NULL,
    state_json LONGTEXT NOT NULL,
    report_json LONGTEXT NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_experiment_year (experiment_id, `year`),
    INDEX idx_outcomes_signature (outcome_signature),
    INDEX idx_outcomes_year (`year`),
    CONSTRAINT fk_outcomes_experiment
        FOREIGN KEY (experiment_id) REFERENCES experiments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS outcome_values (
    outcome_id BIGINT UNSIGNED NOT NULL,
    variable VARCHAR(100) NOT NULL,
    value DOUBLE NOT NULL,
    PRIMARY KEY (outcome_id, variable),
    INDEX idx_outcome_values_variable_value (variable, value),
    CONSTRAINT fk_outcome_values_outcome
        FOREIGN KEY (outcome_id) REFERENCES discovered_outcomes(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS outcome_sections (
    outcome_id BIGINT UNSIGNED NOT NULL,
    domain VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    narrative LONGTEXT NOT NULL,
    PRIMARY KEY (outcome_id, domain),
    CONSTRAINT fk_outcome_sections_outcome
        FOREIGN KEY (outcome_id) REFERENCES discovered_outcomes(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
