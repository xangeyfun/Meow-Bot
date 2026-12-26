# meow bot

a discord bot that says meow.

it watches chat for meow like messages and replies with a random meow. server admins can add custom triggers and replies, toggle built in triggers, and turn the bot off per server. it also counts successful replies and shows live stats on a Flask website.

## features

- replies to meow, mreow, mew, mrow, mrrp, nya, purr, and similar cat noises
- optional woof trigger, off by default
- per server settings with one `/config` panel
- channel allow and deny lists so admins can choose where the bot replies
- up to 25 custom triggers per server, each with its own reply
- simple mode for a word or phrase, advanced mode for regex
- per channel rate limit of 5 replies per 5 seconds
- server leaderboards, global meow totals, and cross-server profiles
- commands reply in chat by default, with an optional `hidden` flag
- Flask website with landing, commands, stats, status, info, docs, privacy, terms, and support pages
- light and dark website themes with a saved preference
- shared SQLite database between the bot and website

## requirements

- Python 3.11 or newer
- a Discord application and bot token
- message content intent enabled in the Discord developer portal

## setup

1. create a virtual environment and install dependencies:

   ```sh
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
   ```

2. copy `.env.example` to `.env` and fill in `TOKEN`. The bot and website use the same `MEOW_DB_PATH`.

3. start the bot. it creates the database and syncs commands on startup:

   ```sh
   .venv/bin/python bot.py
   ```

4. run the website in a second process:

   ```sh
   .venv/bin/python app.py
   ```

   The default address is `http://127.0.0.1:8000`. Set `FLASK_HOST` and `FLASK_PORT` to change it.

## environment

| variable | required | purpose |
| --- | --- | --- |
| `TOKEN` | yes | Discord bot token |
| `MEOW_DB_PATH` | no | SQLite file shared by the bot and website. Defaults to `database.db` |
| `DEBUG` | no | set to `1` to log commands, non-bot message content/context (including DMs), and app debug output to the console |
| `GUILD_ID` | no | sync slash commands to one server during development |
| `GUILD_LOG_CHANNEL_ID` | no | channel id where join and leave notifications are posted |
| `DISCORD_INVITE_URL` | no | invite link used by the bot and website |
| `SITE_URL` | no | public website URL used for canonical and Open Graph tags |
| `SUPPORT_URL` | no | optional support link. If empty, the site points to GitHub issues |
| `GITHUB_URL` | no | source link. Defaults to the project repository |
| `ERROR_WEBHOOK_URL` | no | Discord webhook for ERROR level logs |
| `ALLOWED_USER_ID` | no | user id to ping on critical errors |
| `FLASK_HOST` | no | website host. Defaults to `127.0.0.1` |
| `FLASK_PORT` | no | website port. Defaults to `8000` |
| `FLASK_DEBUG` | no | set to `1` for Flask debug mode |
| `CACHE_TTL` | no | website stats cache in seconds. Defaults to `20` |
| `VOTE_EMOJI` | no | custom emoji for the vote button. Defaults to `<:catvote:1576651148629245952>` |

The default button emoji uses `static/img/cat-vote.png`. To use a different one, upload it to Discord and set `VOTE_EMOJI` to its emoji markup.

## commands

| command | description |
| --- | --- |
| `/help` | show the command list |
| `/config` | open the server settings panel. requires manage server |
| `/ping` | check latency |
| `/github` | get the source link |
| `/stats [user]` | server rank, share, last meow, and global stats for a user |
| `/leaderboard` | top meowers plus server totals and your rank |
| `/profile [user]` | cross-server meow profile for a user |
| `/totalmeows` | global meows, servers, and meowers |

every command accepts `hidden:true` to show the reply only to the person who ran it. replies are public by default.

## custom triggers

admins can add custom triggers from `/config`. simple mode takes a word or phrase and a reply, and the bot answers when a message contains it. advanced mode takes a regex and a reply for exact control. the same panel has channel allow and deny lists. if the allow list has entries, the bot only replies in those channels. denied channels are always ignored.

matching is capped at 2000 characters per message and a small time budget per message. custom patterns are limited to 200 characters. each pattern is compiled with the `regex` package and tested against a corpus of awkward inputs before it is saved. patterns that match an empty message, time out, or fail a safety test are rejected. stored patterns are checked again when they are loaded. each regex has a 50 ms timeout, and custom and built in matching each have a small total budget per message.

## website

the website reads the same SQLite database as the bot. it only runs read queries and caches stats for 20 seconds by default. the Flask development server is fine for local use. for a public deployment, put it behind a reverse proxy and run it with a production WSGI server.

pages:

- `/` landing
- `/commands`
- `/stats`
- `/status`
- `/info`
- `/docs` and focused guides under `/docs/`
- `/privacy`
- `/terms`
- `/support`
- `/invite` redirects to the Discord invite

## tests

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
```

## contributing

bug reports and small pull requests are welcome. see [.github/CONTRIBUTING.md](.github/CONTRIBUTING.md) for setup, checks, and the security policy.

## project layout

```text
bot.py              bot startup, lifecycle, and command error handling
app.py              Flask website
cogs/               bot cogs
matcher.py          built in triggers and regex safety
store.py            per server settings and cache
stats.py            in memory counters and database queries
schema.py           SQLite schema
templates/          website templates
static/             website CSS, JS, SVG assets, and screenshots
tests/              unit and website tests
.github/            issue templates, pull request template, and CI
```

## license

MIT. See `LICENSE`.
