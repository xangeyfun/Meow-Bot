import time

import app as webapp
import db
from db import get_db


def test_index(web_client):
    response = web_client.get("/")
    assert response.status_code == 200
    assert b"it says meow." in response.data
    assert b'data-stat="total_meows"' in response.data
    assert b"online" not in response.data
    assert b"showcase-detail" in response.data
    assert b"shot-caption" in response.data


def test_back_to_top_control(web_client):
    for path in ("/", "/commands", "/docs"):
        response = web_client.get(path)
        assert response.status_code == 200
        assert b"data-back-to-top" in response.data
        assert b'aria-label="back to top"' in response.data


def test_status_link_is_in_footer(web_client):
    html = web_client.get("/status").get_data(as_text=True)
    main_nav = html.split('<nav class="site-nav"', 1)[1].split("</nav>", 1)[0]
    footer_nav = html.split('<nav class="footer-nav"', 1)[1].split("</nav>", 1)[0]

    assert 'href="/status"' not in main_nav
    assert 'href="/status"' in footer_nav
    assert 'aria-current="page"' in footer_nav
    assert 'class="skip-link" href="#main"' in html
    assert 'id="main"' in html


def test_footer_layout(web_client):
    html = web_client.get("/").get_data(as_text=True)
    footer = html.split('<footer class="site-footer">', 1)[1].split("</footer>", 1)[0]

    assert 'class="footer-main"' in footer
    assert 'class="footer-brand"' in footer
    assert 'class="footer-invite"' in footer
    assert footer.count('<a href=') == 8
    assert 'class="footer-bottom"' in footer
    assert "built by xangey" in footer


def test_stats_api(web_client):
    response = web_client.get("/api/stats")
    assert response.status_code == 200
    data = response.get_json()
    assert set(data) == {
        "total_meows",
        "total_guilds",
        "total_users",
        "meows_24h",
        "meows_7d",
        "active_meowers_24h",
        "active_meowers_7d",
        "repeat_meowers_pct",
        "busiest_hour_utc",
        "online",
        "uptime",
        "uptime_seconds",
        "started_at",
        "last_heartbeat",
    }
    assert isinstance(data["online"], bool)
    assert isinstance(data["uptime"], str)
    assert isinstance(data["uptime_seconds"], int)


def test_commands(web_client):
    response = web_client.get("/commands")
    assert response.status_code == 200
    assert b"/config" in response.data
    assert b"/profile" in response.data
    assert b"/vote" in response.data
    assert b"built in triggers" in response.data
    assert b"/version" not in response.data
    assert b"hidden" in response.data


def test_theme_toggle(web_client):
    response = web_client.get("/")
    assert response.status_code == 200
    assert b"data-theme-toggle" in response.data
    assert b"js/theme.js" in response.data


def test_open_graph_image(web_client):
    response = web_client.get("/")
    assert response.status_code == 200
    assert b"/static/img/og.png" in response.data
    assert b"/static/img/og.svg" not in response.data

    image = web_client.get("/static/img/og.png")
    assert image.status_code == 200
    assert image.mimetype == "image/png"


def test_screenshots(web_client):
    for path in ["/static/img/screenshot-light.png", "/static/img/screenshot-dark.png"]:
        response = web_client.get(path)
        assert response.status_code == 200
        assert response.mimetype == "image/png"


def test_stats_page(web_client):
    response = web_client.get("/stats")
    assert response.status_code == 200
    assert b"total meows" in response.data
    assert b"meows in 24h" in response.data
    assert b'data-stat="meows_7d"' in response.data
    assert b"last 7 days" in response.data
    assert b"activity-bar" in response.data
    assert b'class="stats-hero"' in response.data
    assert response.data.count(b'class="stat-card"') == 8


def test_status_page(web_client):
    response = web_client.get("/status")
    assert response.status_code == 200
    assert b"offline" in response.data
    assert b'class="status-hero"' in response.data
    assert b'data-status-state' in response.data
    assert b'data-status-dot' in response.data
    assert b'class="status-vitals"' in response.data
    assert response.data.count(b'class="status-vital"') == 4
    assert b'data-status-heartbeat' in response.data
    assert b"next heartbeat in" not in response.data
    assert b"heartbeat-bar" not in response.data
    assert b'data-stat="meows_24h"' in response.data
    assert b'class="status-chips"' not in response.data
    assert b"signal ok" not in response.data


def test_status_page_last_heartbeat(web_client, schema):
    now = int(time.time())
    conn = get_db(str(schema))
    conn.execute(
        "UPDATE bot_stats SET started_at = ?, last_heartbeat = ? WHERE id = 1",
        (now, now),
    )
    conn.commit()
    conn.close()

    webapp._stats_cache["value"] = None
    webapp._stats_cache["expires"] = 0.0

    response = web_client.get("/status")
    assert response.status_code == 200
    assert webapp.timestamp_filter(now).encode() in response.data
    assert b"fresh" in response.data
    assert b"next heartbeat in" not in response.data


def test_info_pages(web_client):
    for path in ["/info", "/privacy", "/terms", "/support"]:
        response = web_client.get(path)
        assert response.status_code == 200


def test_vote_page(web_client):
    response = web_client.get("/vote")
    assert response.status_code == 200
    assert b"https://top.gg/bot/1446086806926786581/vote" in response.data
    assert b"https://discordlist.gg/bot/1446086806926786581/vote" in response.data
    assert b"vote on top.gg" in response.data
    assert b"vote on discordlist.gg" in response.data


def test_meow_page(web_client):
    response = web_client.get("/meow")
    assert response.status_code == 200
    assert b'name="robots" content="noindex, nofollow"' in response.data
    assert b"you found the cat." in response.data
    assert b"data-meow" in response.data
    assert b"data-meow-art" in response.data
    assert b"data-meow-output" in response.data
    assert b'href="/meow"' not in web_client.get("/").data


def test_docs_pages(web_client):
    assert b"read docs" in web_client.get("/info").data

    response = web_client.get("/docs")
    assert response.status_code == 200
    assert b"getting started" in response.data

    for path in [
        "/docs/getting-started",
        "/docs/triggers",
        "/docs/stats",
        "/docs/troubleshooting",
    ]:
        response = web_client.get(path)
        assert response.status_code == 200
        assert b"docs" in response.data


def test_no_defensive_data_copy(web_client):
    paths = [
        "/",
        "/commands",
        "/stats",
        "/status",
        "/info",
        "/privacy",
        "/terms",
        "/support",
        "/vote",
        "/docs",
        "/docs/getting-started",
        "/docs/triggers",
        "/docs/stats",
        "/docs/troubleshooting",
    ]
    forbidden = [
        b"stay in the database",
        b"not shown here",
        b"no ids appear",
        b"does not store message content",
        b"custom text is never saved",
        b"only trigger patterns and replies are stored",
        b"these contain no message text",
        b"website shows only aggregate totals",
        b"database is not public",
    ]

    for path in paths:
        html = web_client.get(path).data
        for phrase in forbidden:
            assert phrase not in html, (path, phrase)


def test_invite_redirect(web_client):
    response = web_client.get("/invite")
    assert response.status_code == 302
    assert "discord.com/oauth2/authorize" in response.headers["Location"]


def test_favicon_redirect(web_client):
    response = web_client.get("/favicon.ico")
    assert response.status_code == 302
    assert "/static/img/pfp.jpg" in response.headers["Location"]


def test_404(web_client):
    response = web_client.get("/does-not-exist")
    assert response.status_code == 404
    assert b"no meows here" in response.data


def test_security_headers(web_client):
    response = web_client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_stats_render_from_database(web_client, schema):
    now = int(time.time())
    conn = get_db(str(schema))
    conn.execute(
        "UPDATE bot_stats SET total_meows = ?, total_guilds = ?, "
        "total_users = ?, started_at = ?, last_heartbeat = ? WHERE id = 1",
        (1234, 5, 42, now, now),
    )
    bucket = now - (now % 3600)
    conn.execute(
        "INSERT INTO meow_activity_hourly (bucket_start, meows) VALUES (?, ?)",
        (bucket, 37),
    )
    conn.commit()
    conn.close()

    webapp._stats_cache["value"] = None
    webapp._stats_cache["expires"] = 0.0

    response = web_client.get("/stats")
    assert response.status_code == 200
    assert b"1,234" in response.data
    assert b"42" in response.data
    assert b'data-stat="meows_24h">37<' in response.data


def test_website_without_database(monkeypatch, tmp_path):
    missing = tmp_path / "missing.db"
    monkeypatch.setattr(db, "DB_PATH", str(missing))
    webapp._stats_cache["value"] = None
    webapp._stats_cache["expires"] = 0.0

    with webapp.app.test_client() as client:
        response = client.get("/stats")

    assert response.status_code == 200
    assert b"total meows" in response.data
    assert b"meows per server" in response.data
    assert not missing.exists()


def test_static_assets(web_client):
    for path in [
        "/static/css/style.css",
        "/static/js/main.js",
        "/static/js/theme.js",
        "/static/img/pfp.jpg",
        "/static/img/og.svg",
    ]:
        response = web_client.get(path)
        assert response.status_code == 200
