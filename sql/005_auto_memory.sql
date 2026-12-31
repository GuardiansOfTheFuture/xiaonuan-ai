-- One control record per account and role. No historical text is imported.
CREATE TABLE IF NOT EXISTS role_memory_state (
    user_id VARCHAR(32) NOT NULL,
    character_id VARCHAR(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    sources TEXT NOT NULL,
    PRIMARY KEY(user_id, character_id),
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
