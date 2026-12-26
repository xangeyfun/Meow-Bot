import asyncio
from types import SimpleNamespace

from cogs.reactions import TUTORIAL, ReactionsCog


class FakeUser:
    def __init__(self, user_id, bot=False):
        self.id = user_id
        self.bot = bot

    def __str__(self):
        return f"user-{self.id}"


class FakeChannel:
    def __init__(self, channel_id=10):
        self.id = channel_id
        self.sent = []

    async def send(self, content, **kwargs):
        self.sent.append((content, kwargs))
        return SimpleNamespace()


class FakeMessage:
    def __init__(self, content, *, guild_id=1, author_bot=False, mentions=None, channel=None):
        self.guild = SimpleNamespace(id=guild_id)
        self.author = FakeUser(99, bot=author_bot)
        self.webhook_id = None
        self.content = content
        self.channel = channel or FakeChannel()
        self.mentions = list(mentions or [])
        self.replies = []

    async def reply(self, content, **kwargs):
        self.replies.append((content, kwargs))
        return SimpleNamespace()


class FakeStore:
    def __init__(self, *, enabled=True, channel_allowed=True):
        self.enabled = enabled
        self.channel_allowed_value = channel_allowed

    def get(self, guild_id):
        return SimpleNamespace(
            enabled=self.enabled,
            custom_triggers=[],
            builtin_enabled={"meow": True, "woof": False},
            channel_allowed=lambda channel_id: self.channel_allowed_value,
        )


class FakeStats:
    def __init__(self):
        self.records = []

    def record(self, guild_id, user_id):
        self.records.append((guild_id, user_id))


class FakeBucket:
    def __init__(self, allow=True):
        self.allow_value = allow

    def allow(self, guild_id, channel_id):
        return self.allow_value


def make_cog(*, enabled=True, channel_allowed=True, bucket_allow=True):
    bot_user = FakeUser(123, bot=True)
    bot = SimpleNamespace(user=bot_user, config_store=FakeStore(enabled=enabled, channel_allowed=channel_allowed), stats_buffer=FakeStats())
    cog = ReactionsCog(bot)
    cog.buckets = FakeBucket(bucket_allow)
    return cog, bot_user


def test_mention_sends_tutorial():
    cog, bot_user = make_cog()
    message = FakeMessage("<@123>", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert len(message.replies) == 1
    assert message.replies[0][0] == TUTORIAL
    assert message.replies[0][1]["mention_author"] is False
    assert cog.bot.stats_buffer.records == [(1, 99)]


def test_mention_with_other_text_sends_tutorial():
    cog, bot_user = make_cog()
    message = FakeMessage("hey <@123> help", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert message.replies[0][0] == TUTORIAL


def test_mention_with_meow_match_still_sends_tutorial():
    cog, bot_user = make_cog()
    message = FakeMessage("<@123> meow", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert len(message.replies) == 1
    assert message.replies[0][0] == TUTORIAL


def test_no_mention_no_match_does_nothing():
    cog, _ = make_cog()
    message = FakeMessage("hello there")

    asyncio.run(cog._handle_message(message))

    assert message.replies == []
    assert cog.bot.stats_buffer.records == []


def test_mention_respects_disabled_guild():
    cog, bot_user = make_cog(enabled=False)
    message = FakeMessage("<@123>", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert message.replies == []


def test_mention_respects_channel_rules():
    cog, bot_user = make_cog(channel_allowed=False)
    message = FakeMessage("<@123>", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert message.replies == []


def test_mention_respects_rate_limit():
    cog, bot_user = make_cog(bucket_allow=False)
    message = FakeMessage("<@123>", mentions=[bot_user])

    asyncio.run(cog._handle_message(message))

    assert message.replies == []


def test_normal_meow_still_works():
    cog, _ = make_cog()
    message = FakeMessage("meow")

    asyncio.run(cog._handle_message(message))

    assert len(message.replies) == 1
    assert message.replies[0][0] != TUTORIAL
    assert cog.bot.stats_buffer.records == [(1, 99)]
