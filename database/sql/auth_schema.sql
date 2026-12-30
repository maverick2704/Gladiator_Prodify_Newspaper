CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('CXO', 'PM', 'DEVOPS', 'SM', 'TEAM')),
    team_id INTEGER,
    team_name TEXT,
    CHECK ((role = 'TEAM' AND team_id IS NOT NULL AND team_name IS NOT NULL)
        OR (role <> 'TEAM' AND team_id IS NULL AND team_name IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_team_id
    ON users(team_id) WHERE role = 'TEAM';
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_team_name
    ON users(team_name COLLATE NOCASE) WHERE role = 'TEAM';
