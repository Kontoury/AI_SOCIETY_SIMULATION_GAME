-- The World Machine: example queries for the project demonstration.
-- Run after selecting the society_simulation schema.

-- 1. Every recorded experiment
SELECT id, started_at, completed_at, status, final_archetype_title
FROM experiments
ORDER BY id DESC;

-- 2. The ministers/ideologies chosen for a playthrough
SELECT role, ideology
FROM minister_choices
WHERE experiment_id = 1
ORDER BY role;

-- 3. The years discovered in a playthrough
SELECT `year`, discovered_at, outcome_signature
FROM discovered_outcomes
WHERE experiment_id = 1
ORDER BY `year`;

-- 4. JOIN: each experiment with its selected role/ideology combinations
SELECT e.id AS experiment_id, e.status, m.role, m.ideology
FROM experiments AS e
INNER JOIN minister_choices AS m ON e.id = m.experiment_id
ORDER BY e.id, m.role;

-- 5. GROUP BY: number of discovered outcomes at each milestone year
SELECT `year`, COUNT(*) AS discoveries
FROM discovered_outcomes
GROUP BY `year`
ORDER BY `year`;

-- 6. Numerical values for one variable across all playthroughs
SELECT o.experiment_id, o.`year`, v.variable, v.value
FROM outcome_values AS v
INNER JOIN discovered_outcomes AS o ON v.outcome_id = o.id
WHERE v.variable = 'public_health'
ORDER BY v.value DESC;
