import sqlite3
import time

import pytest

import stats
from db import get_db
from stats import (
    StatsBuffer,
    bot_started,
    empty_activity_stats,
    flush_buffer,
    format_uptime,
    global_summary,
    global_total,
    global_user_stats,
    refresh_user_count,
    server_leaderboard,
    server_summary,
    server_user_stats,
    website_activity_stats,
    website_stats,
    write_heartbeat,
)


def test_readonly_missing_database(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(sqlite3.OperationalError):
        get_db(str(path), readonly=True)
    assert not path.exists()


def test_buffer_record_and_clear():
    buffer = StatsBuffer()
    buffer.record(1, 10)
    buffer.record(1, 10)
    buffer.record(2, 20)
    counts, guilds, total = buffer.snapshot()
    assert counts == {(1, 10): 2, (2, 20): 1}
    assert guilds == {1: 2, 2: 1}
    assert total == 3
    buffer.clear(counts, guilds, total)
    counts, guilds, total = buffer.snapshot()
    assert counts == {}
    assert guilds == {}
    assert total == 0


def test_flush_buffer(schema):
    buffer = StatsBuffer()
    buffer.record(1, 10)
    buffer.record(1, 10)
    buffer.record(2, 20)
    assert flush_buffer(buffer, str(schema)) is True
    assert buffer.snapshot() == ({}, {}, 0)

    conn = get_db(str(schema), readonly=True)
    try:
        row = conn.execute(
            "SELECT count FROM meow_counts WHERE guild_id = 1 AND user_id = 10"
        ).fetchone()
        assert row["count"] == 2
        row = conn.execute(
            "SELECT total_meows FROM guild_stats WHERE guild_id = 1"
        ).fetchone()
        assert row["total_meows"] == 2
        row = conn.execute(
            "SELECT total_meows FROM bot_stats WHERE id = 1"
        ).fetchone()
        assert row["total_meows"] == 3
    finally:
        conn.close()


def test_flush_empty_buffer(schema):
    buffer = StatsBuffer()
    assert flush_buffer(buffer, str(schema)) is True
    assert buffer.snapshot() == ({}, {}, 0)


def test_flush_buffer_records_hourly_activity(schema):
    buffer = StatsBuffer()
    buffer.record(1, 10)
    buffer.record(2, 20)

    assert flush_buffer(buffer, str(schema)) is True

    conn = get_db(str(schema), readonly=True)
    try:
        rows = conn.execute(
            "SELECT bucket_start, meows FROM meow_activity_hourly"
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) == 1
    assert rows[0]["bucket_start"] % 3600 == 0
    assert rows[0]["meows"] == 2


def test_flush_buffer_prunes_old_activity(schema, monkeypatch):
    monkeypatch.setattr(stats, "ACTIVITY_RETENTION_DAYS", 1)
    old_bucket = int(time.time()) - 10 * 86400
    conn = get_db(str(schema))
    try:
        conn.execute(
            "INSERT INTO meow_activity_hourly (bucket_start, meows) VALUES (?, ?)",
            (old_bucket - (old_bucket % 3600), 99),
        )
        conn.commit()
    finally:
        conn.close()

    buffer = StatsBuffer()
    buffer.record(1, 10)
    assert flush_buffer(buffer, str(schema)) is True

    conn = get_db(str(schema), readonly=True)
    try:
        buckets = {
            row["bucket_start"]
            for row in conn.execute("SELECT bucket_start FROM meow_activity_hourly")
        }
    finally:
        conn.close()

    assert old_bucket - (old_bucket % 3600) not in buckets


def test_website_activity_stats(schema):
    now = int(time.time())
    bucket = now - (now % 3600)
    conn = get_db(str(schema))
    try:
        conn.executemany(
            "INSERT INTO meow_activity_hourly (bucket_start, meows) VALUES (?, ?)",
            [
                (bucket - 10 * 86400, 100),
                (bucket - 2 * 86400, 5),
                (bucket, 7),
            ],
        )
        conn.executemany(
            "INSERT INTO meow_counts (guild_id, user_id, count, last_meow_at) "
            "VALUES (?, ?, ?, ?)",
            [
                (1, 10, 3, now - 100),
                (1, 11, 2, now - 100),
                (2, 10, 2, now - 3 * 86400),
                (2, 12, 1, now - 3 * 86400),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    data = website_activity_stats(str(schema))

    assert data["meows_24h"] == 7
    assert data["meows_7d"] == 12
    assert data["active_meowers_24h"] == 2
    assert data["active_meowers_7d"] == 3
    assert data["repeat_meowers_pct"] == 67
    assert data["last_meow_at"] == now - 100
    assert data["busiest_hour_utc"] == (bucket // 3600) % 24
    assert len(data["daily_7d"]) == 7
    assert data["daily_7d"][-1]["meows"] == 7
    assert data["peak_day_meows"] == 7


def test_website_activity_stats_without_hourly_table(tmp_path):
    path = tmp_path / "old.db"
    path.touch()

    data = website_activity_stats(str(path))

    assert set(data) == set(empty_activity_stats())
    assert data["meows_24h"] == 0
    assert data["active_meowers_7d"] == 0
    assert data["busiest_hour_utc"] is None
    assert len(data["daily_7d"]) == 7


def test_server_user_stats_and_leaderboard(schema):
    buffer = StatsBuffer()
    for _ in range(5):
        buffer.record(1, 10)
    for _ in range(3):
        buffer.record(1, 20)
    buffer.record(1, 30)
    flush_buffer(buffer, str(schema))

    data = server_user_stats(1, 10, str(schema))
    assert data["count"] == 5
    assert data["rank"] == 1
    assert data["server_total"] == 9
    assert data["server_meowers"] == 3
    assert data["share"] == pytest.approx(5 / 9 * 100)
    assert data["last_meow_at"] is not None

    data = server_user_stats(1, 20, str(schema))
    assert data["count"] == 3
    assert data["rank"] == 2

    data = server_user_stats(1, 30, str(schema))
    assert data["count"] == 1
    assert data["rank"] == 3

    data = server_user_stats(1, 99, str(schema))
    assert data["count"] == 0
    assert data["rank"] == 0
    assert data["server_total"] == 9
    assert data["share"] == 0
    assert data["last_meow_at"] is None

    rows = server_leaderboard(1, limit=2, db_path=str(schema))
    assert rows == [(10, 5), (20, 3)]


def test_global_user_stats(schema):
    buffer = StatsBuffer()
    for _ in range(5):
        buffer.record(1, 10)
    for _ in range(3):
        buffer.record(1, 20)
    buffer.record(1, 30)
    for _ in range(2):
        buffer.record(2, 10)
    for _ in range(4):
        buffer.record(2, 20)
    buffer.record(2, 40)
    flush_buffer(buffer, str(schema))

    conn = get_db(str(schema))
    conn.execute(
        "UPDATE meow_counts SET last_meow_at = 100 "
        "WHERE guild_id = 1 AND user_id = 10"
    )
    conn.execute(
        "UPDATE meow_counts SET last_meow_at = 200 "
        "WHERE guild_id = 2 AND user_id = 10"
    )
    conn.commit()
    conn.close()

    data = global_user_stats(10, str(schema))
    assert data["count"] == 7
    assert data["rank"] == 1
    assert data["servers"] == 2
    assert data["best_guild_id"] == 1
    assert data["best_count"] == 5
    assert data["last_meow_at"] == 200

    data = global_user_stats(20, str(schema))
    assert data["count"] == 7
    assert data["rank"] == 1

    data = global_user_stats(30, str(schema))
    assert data["count"] == 1
    assert data["rank"] == 3

    data = global_user_stats(99, str(schema))
    assert data == {
        "count": 0,
        "rank": 0,
        "servers": 0,
        "best_guild_id": None,
        "best_count": 0,
        "last_meow_at": None,
    }


def test_server_summary(schema):
    buffer = StatsBuffer()
    for _ in range(5):
        buffer.record(1, 10)
    for _ in range(3):
        buffer.record(1, 20)
    buffer.record(1, 30)
    flush_buffer(buffer, str(schema))

    assert server_summary(1, str(schema)) == {
        "total": 9,
        "meowers": 3,
        "average": 3.0,
    }
    assert server_summary(99, str(schema)) == {
        "total": 0,
        "meowers": 0,
        "average": 0.0,
    }


def test_global_summary(schema):
    buffer = StatsBuffer()
    for _ in range(5):
        buffer.record(1, 10)
    for _ in range(3):
        buffer.record(1, 20)
    buffer.record(1, 30)
    for _ in range(2):
        buffer.record(2, 10)
    for _ in range(4):
        buffer.record(2, 20)
    buffer.record(2, 40)
    flush_buffer(buffer, str(schema))
    write_heartbeat(2, str(schema))
    refresh_user_count(str(schema))

    data = global_summary(str(schema))
    assert data["total"] == 16
    assert data["servers"] == 2
    assert data["meowers"] == 4
    assert data["per_server"] == 8.0
    assert data["per_meower"] == 4.0


def test_global_total(schema):
    buffer = StatsBuffer()
    buffer.record(1, 10)
    buffer.record(2, 20)
    flush_buffer(buffer, str(schema))
    assert global_total(str(schema)) == 2


def test_heartbeat_and_started(schema):
    now = int(time.time())
    bot_started(str(schema))
    write_heartbeat(4, str(schema))
    data = website_stats(str(schema))
    assert data["total_guilds"] == 4
    assert data["online"] is True
    assert data["started_at"] >= now
    assert data["last_heartbeat"] >= now
    assert data["uptime_seconds"] >= 0


def test_website_stats_offline(schema):
    conn = get_db(str(schema))
    conn.execute(
        "UPDATE bot_stats SET started_at = ?, last_heartbeat = ? WHERE id = 1",
        (100, 100),
    )
    conn.commit()
    conn.close()

    data = website_stats(str(schema))
    assert data["online"] is False
    assert data["uptime_seconds"] == 0


def test_website_stats_without_row(schema):
    conn = get_db(str(schema))
    conn.execute("DELETE FROM bot_stats")
    conn.commit()
    conn.close()

    data = website_stats(str(schema))
    assert data["total_meows"] == 0
    assert data["total_guilds"] == 0
    assert data["online"] is False


def test_refresh_user_count(schema):
    buffer = StatsBuffer()
    buffer.record(1, 10)
    buffer.record(1, 20)
    buffer.record(2, 20)
    flush_buffer(buffer, str(schema))

    refresh_user_count(str(schema))
    data = website_stats(str(schema))
    assert data["total_users"] == 2


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0s"),
        (1, "1s"),
        (60, "1m"),
        (65, "1m"),
        (3600, "1h"),
        (3661, "1h 1m"),
        (86400, "1d"),
        (90061, "1d 1h 1m"),
    ],
)
def test_format_uptime(seconds, expected):
    assert format_uptime(seconds) == expected
