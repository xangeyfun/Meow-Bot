import os
import random

import discord

BOT_ID = "1446086806926786581"
VOTE_LINKS = (
    ("top.gg", f"https://top.gg/bot/{BOT_ID}/vote"),
    ("discordlist.gg", f"https://discordlist.gg/bot/{BOT_ID}/vote"),
)
VOTE_LABELS = (
    "the cat says you should vote",
    "meow. vote for the cat",
    "the cat wants your vote",
    "help the cat climb the leaderboards",
    "the cat requests one vote",
    "meow meow, vote for meow bot",
    "vote? meow.",
    "the cat has voted. now you",
    "give the cat a little support",
    "the cat is counting on you",
    "one vote, many meows",
    "the cat's paws are tired",
    "vote for more meows",
    "the cat says pretty please",
    "cat needs votes, not catnip",
    "meowocracy starts with you",
    "make the cat purr with a vote",
    "the ballot box needs a cat",
)
DEFAULT_VOTE_EMOJI = "<:catvote:1576651148629245952>"


def vote_emoji():
    return os.getenv("VOTE_EMOJI") or DEFAULT_VOTE_EMOJI


def vote_page_url():
    return os.getenv("SITE_URL", "http://localhost:8000").rstrip("/") + "/vote"


class VoteView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(
            discord.ui.Button(
                label=random.choice(VOTE_LABELS),
                emoji=vote_emoji(),
                url=vote_page_url(),
            )
        )
