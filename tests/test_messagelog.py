import logging
from types import SimpleNamespace

from cogs.messagelog import MessageLogCog
from logconf import MESSAGE_LEVEL


class FakeAuthor:
    def __init__(self, bot=False):
        self.bot = bot

    def __str__(self):
        return "alice"


def make_message(
    *,
    bot=False,
    guild=True,
    content="hello",
    attachments=(),
    embeds=(),
    stickers=(),
):
    return SimpleNamespace(
        author=FakeAuthor(bot),
        guild=SimpleNamespace(name="Test Guild") if guild else None,
        channel=SimpleNamespace(name="general"),
        content=content,
        attachments=list(attachments),
        embeds=list(embeds),
        stickers=list(stickers),
    )


def message_records(caplog):
    return [record for record in caplog.records if record.levelno == MESSAGE_LEVEL]


def test_logs_guild_message(caplog):
    caplog.set_level(logging.DEBUG, logger="cogs.messagelog")
    message = make_message(
        attachments=(SimpleNamespace(url="https://example.com/file.png"),),
        embeds=(SimpleNamespace(url="https://example.com/embed"),),
        stickers=(SimpleNamespace(url="https://example.com/sticker.png"),),
    )

    MessageLogCog(bot=None)._log_message(message)

    records = message_records(caplog)
    assert len(records) == 1
    assert records[0].name == "cogs.messagelog"
    assert records[0].getMessage() == (
        "from alice in Test Guild/general: hello "
        "[https://example.com/file.png] "
        "[https://example.com/embed] "
        "[https://example.com/sticker.png]"
    )


def test_logs_dm_without_media(caplog):
    caplog.set_level(logging.DEBUG, logger="cogs.messagelog")

    MessageLogCog(bot=None)._log_message(make_message(guild=False, content="hi"))

    records = message_records(caplog)
    assert len(records) == 1
    assert records[0].getMessage() == "from alice in DM: hi [] [] []"


def test_skips_bot_messages(caplog):
    caplog.set_level(logging.DEBUG, logger="cogs.messagelog")

    MessageLogCog(bot=None)._log_message(make_message(bot=True))

    assert message_records(caplog) == []


def test_skips_when_debug_disabled(caplog):
    caplog.set_level(logging.INFO, logger="cogs.messagelog")

    MessageLogCog(bot=None)._log_message(make_message())

    assert message_records(caplog) == []
