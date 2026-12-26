import logging

import discord
from discord.ext import commands

from logconf import MESSAGE_LEVEL

logger = logging.getLogger("cogs.messagelog")


class MessageLogCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        try:
            self._log_message(message)
        except Exception:
            logger.exception("Failed to log a message")

    def _log_message(self, message: discord.Message):
        if message.author.bot:
            return
        if not logger.isEnabledFor(logging.DEBUG):
            return

        guild_name = message.guild.name if message.guild else "DM"
        channel_name = f"/{message.channel.name}" if message.guild else ""
        attachment_url = message.attachments[0].url if message.attachments else ""
        embed_url = message.embeds[0].url if message.embeds else ""
        sticker_url = message.stickers[0].url if message.stickers else ""

        logger.log(
            MESSAGE_LEVEL,
            "from %s in %s%s: %s [%s] [%s] [%s]",
            message.author,
            guild_name,
            channel_name,
            message.content,
            attachment_url,
            embed_url,
            sticker_url,
        )


async def setup(bot):
    await bot.add_cog(MessageLogCog(bot))
