import collections
import logging
import sqlite3
import threading
import time

from db import get_db

logger = logging.getLogger("stats")
_flush_lock = threading.Lock()
ACTIVITY_RETENTION_DAYS = 30
HEARTBEAT_TIMEOUT_SECONDS = 90


class StatsBuffer:
    def __init__(self):
        self.counts = collections.Counter()
        self.guild_totals = collections.Counter()
        self.total = 0
        self._lock = threading.Lock()

    def record(self, guild_id, user_id):
        with self._lock:
            self.counts[(guild_id, user_id)] += 1
            self.guild_totals[guild_id] += 1
            self.total += 1

    def snapshot(self):
        with self._lock:
            return dict(self.counts), dict(self.guild_totals), self.total

    def clear(self, counts, guild_totals, total):
        with self._lock:
            for key, value in counts.items():
                self.counts[key] -= value
                if self.counts[key] <= 0:
                    self.counts.pop(key, None)
            for key, value in guild_totals.items():
                self.guild_totals[key] -= value
                if self.guild_totals[key] <= 0:
                    self.guild_totals.pop(key, None)
            self.total -= total


def flush_buffer(buffer, db_path=None):
    with _flush_lock:
        counts, guild_totals, total = buffer.snapshot()
        if not counts and not guild_totals and not total:
            return True

        now = int(time.time())
        conn = get_db(db_path)
        try:
            conn.executemany(
                "INSERT INTO meow_counts (guild_id, user_id, count, last_meow_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(guild_id, user_id) DO UPDATE SET "
                "count = count + excluded.count, last_meow_at = excluded.last_meow_at",
                [
                    (guild_id, user_id, count, now)
                    for (guild_id, user_id), count in counts.items()
                ],
            )
            conn.executemany(
                "INSERT INTO guild_stats (guild_id, total_meows) VALUES (?, ?) "
                "ON CONFLICT(guild_id) DO UPDATE SET "
                "total_meows = total_meows + excluded.total_meows",
                [(guild_id, count) for guild_id, count in guild_totals.items()],
            )
            conn.execute(
                "UPDATE bot_stats SET total_meows = total_meows + ? WHERE id = 1", (total,)
            )
            conn.execute(
                "INSERT INTO meow_activity_hourly (bucket_start, meows) VALUES (?, ?) "
                "ON CONFLICT(bucket_start) DO UPDATE SET meows = meows + excluded.meows",
                (now - (now % 3600), total),
            )
            conn.execute(
                "DELETE FROM meow_activity_hourly WHERE bucket_start < ?",
                (now - ACTIVITY_RETENTION_DAYS * 86400,),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            logger.exception("Failed to flush meow stats")
            return False
        finally:
            conn.close()

        buffer.clear(counts, guild_totals, total)
        return True


def write_heartbeat(guild_count, db_path=None):
    conn = get_db(db_path)
    try:
        conn.execute(
            "UPDATE bot_stats SET last_heartbeat = ?, total_guilds = ? WHERE id = 1",
            (int(time.time()), int(guild_count)),
        )
        conn.commit()
    finally:
        conn.close()


def bot_started(db_path=None):
    now = int(time.time())
    conn = get_db(db_path)
    try:
        conn.execute(
            "UPDATE bot_stats SET started_at = ?, last_heartbeat = ? WHERE id = 1",
            (now, now),
        )
        conn.commit()
    finally:
        conn.close()


def refresh_user_count(db_path=None):
    conn = get_db(db_path)
    try:
        total = conn.execute("SELECT COUNT(DISTINCT user_id) FROM meow_counts").fetchone()[0]
        conn.execute("UPDATE bot_stats SET total_users = ? WHERE id = 1", (total,))
        conn.commit()
    finally:
        conn.close()


def server_user_stats(guild_id, user_id, db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        row = conn.execute(
            "SELECT count, last_meow_at FROM meow_counts "
            "WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        count = row["count"] if row else 0
        last_meow_at = row["last_meow_at"] if row else None

        server_row = conn.execute(
            "SELECT total_meows FROM guild_stats WHERE guild_id = ?", (guild_id,)
        ).fetchone()
        server_total = server_row["total_meows"] if server_row else 0
        server_meowers = conn.execute(
            "SELECT COUNT(*) FROM meow_counts WHERE guild_id = ?", (guild_id,)
        ).fetchone()[0]

        rank = 0
        if count:
            rank = (
                conn.execute(
                    "SELECT COUNT(*) FROM meow_counts WHERE guild_id = ? AND count > ?",
                    (guild_id, count),
                ).fetchone()[0]
                + 1
            )

        share = (count / server_total * 100) if server_total else 0.0
        return {
            "count": count,
            "rank": rank,
            "server_total": server_total,
            "server_meowers": server_meowers,
            "share": share,
            "last_meow_at": last_meow_at,
        }
    finally:
        conn.close()


def global_user_stats(user_id, db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        rows = conn.execute(
            "SELECT guild_id, count, last_meow_at FROM meow_counts "
            "WHERE user_id = ? ORDER BY count DESC, last_meow_at ASC",
            (user_id,),
        ).fetchall()
        count = sum(row["count"] for row in rows)
        best = rows[0] if rows else None
        last_meow_at = max(
            (row["last_meow_at"] for row in rows if row["last_meow_at"] is not None),
            default=None,
        )

        rank = 0
        if count:
            rank = (
                conn.execute(
                    "SELECT COUNT(*) + 1 FROM ("
                    "SELECT user_id, SUM(count) AS total FROM meow_counts "
                    "GROUP BY user_id"
                    ") WHERE total > ?",
                    (count,),
                ).fetchone()[0]
            )

        return {
            "count": count,
            "rank": rank,
            "servers": len(rows),
            "best_guild_id": best["guild_id"] if best else None,
            "best_count": best["count"] if best else 0,
            "last_meow_at": last_meow_at,
        }
    finally:
        conn.close()


def server_summary(guild_id, db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        row = conn.execute(
            "SELECT total_meows FROM guild_stats WHERE guild_id = ?", (guild_id,)
        ).fetchone()
        total = row["total_meows"] if row else 0
        meowers = conn.execute(
            "SELECT COUNT(*) FROM meow_counts WHERE guild_id = ?", (guild_id,)
        ).fetchone()[0]
        average = total / meowers if meowers else 0.0
        return {"total": total, "meowers": meowers, "average": average}
    finally:
        conn.close()


def global_summary(db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        row = conn.execute(
            "SELECT total_meows, total_guilds, total_users FROM bot_stats WHERE id = 1"
        ).fetchone()
        total = row["total_meows"] if row else 0
        servers = row["total_guilds"] if row else 0
        meowers = row["total_users"] if row else 0
        return {
            "total": total,
            "servers": servers,
            "meowers": meowers,
            "per_server": total / servers if servers else 0.0,
            "per_meower": total / meowers if meowers else 0.0,
        }
    finally:
        conn.close()


def server_leaderboard(guild_id, limit=10, db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        rows = conn.execute(
            "SELECT user_id, count FROM meow_counts WHERE guild_id = ? "
            "ORDER BY count DESC, last_meow_at ASC LIMIT ?",
            (guild_id, limit),
        ).fetchall()
        return [(row["user_id"], row["count"]) for row in rows]
    finally:
        conn.close()


def global_total(db_path=None):
    conn = get_db(db_path, readonly=True)
    try:
        row = conn.execute("SELECT total_meows FROM bot_stats WHERE id = 1").fetchone()
        return row["total_meows"] if row else 0
    finally:
        conn.close()


def empty_activity_stats(now=None):
    now = int(now if now is not None else time.time())
    today = now // 86400
    return {
        "meows_24h": 0,
        "meows_7d": 0,
        "active_meowers_24h": 0,
        "active_meowers_7d": 0,
        "repeat_meowers_pct": 0,
        "last_meow_at": None,
        "busiest_hour_utc": None,
        "daily_7d": [
            {
                "day": time.strftime("%m-%d", time.gmtime((today - offset) * 86400)),
                "meows": 0,
            }
            for offset in range(6, -1, -1)
        ],
        "peak_day_meows": 0,
    }


def website_activity_stats(db_path=None):
    now = int(time.time())
    empty = empty_activity_stats(now)
    try:
        conn = get_db(db_path, readonly=True)
    except sqlite3.OperationalError:
        return empty

    try:
        row = conn.execute(
            """
            WITH per_user AS (
                SELECT user_id, SUM(count) AS meows
                FROM meow_counts
                GROUP BY user_id
            )
            SELECT
                (SELECT COALESCE(SUM(meows), 0) FROM meow_activity_hourly
                 WHERE bucket_start >= ?) AS meows_24h,
                (SELECT COALESCE(SUM(meows), 0) FROM meow_activity_hourly
                 WHERE bucket_start >= ?) AS meows_7d,
                (SELECT COUNT(DISTINCT CASE WHEN last_meow_at >= ? THEN user_id END)
                 FROM meow_counts) AS active_24h,
                (SELECT COUNT(DISTINCT CASE WHEN last_meow_at >= ? THEN user_id END)
                 FROM meow_counts) AS active_7d,
                (SELECT COUNT(*) FROM per_user) AS lifetime_users,
                (SELECT COUNT(*) FROM per_user WHERE meows > 1) AS repeat_users,
                (SELECT MAX(last_meow_at) FROM meow_counts) AS last_meow_at
            """,
            (now - 86400, now - 7 * 86400, now - 86400, now - 7 * 86400),
        ).fetchone()
        peak_row = conn.execute(
            "SELECT bucket_start FROM meow_activity_hourly WHERE meows > 0 "
            "ORDER BY meows DESC, bucket_start DESC LIMIT 1"
        ).fetchone()
        daily_rows = conn.execute(
            "SELECT bucket_start, SUM(meows) AS meows FROM meow_activity_hourly "
            "WHERE bucket_start >= ? GROUP BY bucket_start / 86400 ORDER BY bucket_start",
            (now - 7 * 86400,),
        ).fetchall()
    except sqlite3.OperationalError:
        return empty
    finally:
        conn.close()

    lifetime_users = row["lifetime_users"] or 0
    repeat_users = row["repeat_users"] or 0
    daily_counts = {
        daily["bucket_start"] // 86400: daily["meows"] or 0 for daily in daily_rows
    }
    today = now // 86400
    daily_7d = [
        {
            "day": time.strftime("%m-%d", time.gmtime((today - offset) * 86400)),
            "meows": daily_counts.get(today - offset, 0),
        }
        for offset in range(6, -1, -1)
    ]

    return {
        "meows_24h": row["meows_24h"] or 0,
        "meows_7d": row["meows_7d"] or 0,
        "active_meowers_24h": row["active_24h"] or 0,
        "active_meowers_7d": row["active_7d"] or 0,
        "repeat_meowers_pct": (
            round(100 * repeat_users / lifetime_users) if lifetime_users else 0
        ),
        "last_meow_at": row["last_meow_at"],
        "busiest_hour_utc": (
            (peak_row["bucket_start"] // 3600) % 24 if peak_row else None
        ),
        "daily_7d": daily_7d,
        "peak_day_meows": max((entry["meows"] for entry in daily_7d), default=0),
    }


def website_stats(db_path=None):
    now = int(time.time())
    conn = get_db(db_path, readonly=True)
    try:
        row = conn.execute(
            "SELECT total_meows, total_guilds, total_users, started_at, last_heartbeat "
            "FROM bot_stats WHERE id = 1"
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return {
            "total_meows": 0,
            "total_guilds": 0,
            "total_users": 0,
            "started_at": None,
            "last_heartbeat": None,
            "online": False,
            "uptime_seconds": 0,
        }

    last_heartbeat = row["last_heartbeat"]
    started_at = row["started_at"]
    heartbeat_age = max(0, now - last_heartbeat) if last_heartbeat else None
    online = bool(last_heartbeat and heartbeat_age <= HEARTBEAT_TIMEOUT_SECONDS)
    uptime_seconds = max(0, now - started_at) if started_at and online else 0

    return {
        "total_meows": row["total_meows"] or 0,
        "total_guilds": row["total_guilds"] or 0,
        "total_users": row["total_users"] or 0,
        "started_at": started_at,
        "last_heartbeat": last_heartbeat,
        "online": online,
        "uptime_seconds": uptime_seconds,
    }



def format_uptime(seconds):
    seconds = max(0, int(seconds or 0))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)

    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)
