def _add_column(conn, table, column, definition):
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def create_schema(conn):
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS guild_settings (
            guild_id INTEGER PRIMARY KEY,
            enabled BOOLEAN NOT NULL DEFAULT 1,
            created_at INTEGER,
            updated_at INTEGER
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS trigger_overrides (
            guild_id INTEGER NOT NULL,
            trigger_key TEXT NOT NULL,
            enabled BOOLEAN NOT NULL,
            PRIMARY KEY (guild_id, trigger_key)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_triggers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            name_lower TEXT NOT NULL,
            pattern TEXT NOT NULL,
            enabled BOOLEAN NOT NULL DEFAULT 1,
            created_by INTEGER,
            created_at INTEGER NOT NULL,
            UNIQUE (guild_id, name_lower)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS channel_rules (
            guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL,
            allowed BOOLEAN NOT NULL,
            PRIMARY KEY (guild_id, channel_id)
        )
        """
    )

    _add_column(conn, "custom_triggers", "response", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "custom_triggers", "simple_text", "TEXT")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS meow_counts (
            guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            last_meow_at INTEGER,
            PRIMARY KEY (guild_id, user_id)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS guild_stats (
            guild_id INTEGER PRIMARY KEY,
            total_meows INTEGER NOT NULL DEFAULT 0
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS bot_stats (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            total_meows INTEGER NOT NULL DEFAULT 0,
            total_guilds INTEGER NOT NULL DEFAULT 0,
            total_users INTEGER NOT NULL DEFAULT 0,
            started_at INTEGER,
            last_heartbeat INTEGER
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS meow_activity_hourly (
            bucket_start INTEGER PRIMARY KEY,
            meows INTEGER NOT NULL DEFAULT 0
        )
        """
    )

    cur.execute(
        "INSERT OR IGNORE INTO bot_stats (id, total_meows, total_guilds, total_users) VALUES (1, 0, 0, 0)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_meow_counts_guild_count ON meow_counts(guild_id, count DESC)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_meow_counts_user ON meow_counts(user_id)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_custom_triggers_guild ON custom_triggers(guild_id)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_channel_rules_guild ON channel_rules(guild_id)"
    )

    conn.commit()
