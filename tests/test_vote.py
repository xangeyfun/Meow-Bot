import discord

import vote


def test_vote_links():
    assert vote.VOTE_LINKS == (
        ("top.gg", "https://top.gg/bot/1446086806926786581/vote"),
        ("discordlist.gg", "https://discordlist.gg/bot/1446086806926786581/vote"),
    )


def test_vote_page_url(monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://example.test/")
    assert vote.vote_page_url() == "https://example.test/vote"


def test_vote_view(monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://example.test")
    monkeypatch.delenv("VOTE_EMOJI", raising=False)
    monkeypatch.setattr(
        vote.random, "choice", lambda labels: "the cat says you should vote"
    )

    view = vote.VoteView()

    assert view.timeout is None
    assert len(view.children) == 1
    button = view.children[0]
    assert button.label == "the cat says you should vote"
    assert button.url == "https://example.test/vote"
    assert button.style is discord.ButtonStyle.link
    assert button.emoji.name == "catvote"
    assert button.emoji.id == 1576651148629245952


def test_vote_view_uses_random_label(monkeypatch):
    monkeypatch.setattr(vote.random, "choice", lambda labels: "meow. vote for the cat")

    view = vote.VoteView()

    assert view.children[0].label == "meow. vote for the cat"


def test_vote_view_labels_come_from_pool():
    labels = {vote.VoteView().children[0].label for _ in range(50)}

    assert labels <= set(vote.VOTE_LABELS)


def test_vote_labels_fit_button():
    assert all(0 < len(label) <= 80 for label in vote.VOTE_LABELS)


def test_vote_view_custom_emoji(monkeypatch):
    monkeypatch.setenv("VOTE_EMOJI", "<:othercat:1234567890123456789>")

    button = vote.VoteView().children[0]

    assert button.emoji.name == "othercat"
    assert button.emoji.id == 1234567890123456789
