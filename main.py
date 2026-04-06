# -*- coding: UTF-8 -*-
import traceback
from contextlib import asynccontextmanager
from os import environ
from typing import override

import discord
from discord.ext import commands
from dotenv import load_dotenv

import db_handler

_ = load_dotenv()
token = environ["TEST_TOKEN"]

# -----------------------STATIC VARS----------------------
# test guild, discord bot testing grounds
TEST_GUILD = discord.Object(environ["TEST_SERVER"])


class DatabaseBot(commands.Bot):
    @asynccontextmanager
    async def get_session(self):
        async with db_handler.AsyncSessionLocal() as session:
            yield session


# -----------------------MAIN CLASS-----------------------
class FredBot(DatabaseBot):
    def __init__(self, command_prefix: str) -> None:
        # Set up intents and initialize the bot.
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(
            intents=intents,
            command_prefix=command_prefix,
            description="DnD Discord Bot",
            activity=discord.Game(name="Here to help you roll absolute garbage"),
        )

    async def on_ready(self) -> None:
        assert self.user
        # login, probably want to log more info here
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        print("------")

    @override
    async def setup_hook(self) -> None:
        # Do any data processing to get data into memory here:

        # Load cogs:
        print("loading cogs:")
        extensions = [
            "cogs.dice_roller",
            # "cogs.quest_handler",
            "cogs.sticky_handler",
            # "cogs.archive_handler",
            # "cogs.whale_handler",
            # "cogs.receipts_handler",
            "cogs.player_handler",
        ]

        for extension in extensions:
            try:
                await bot.load_extension(extension)
                print(f"\t{extension} loaded")
            except Exception as e:
                print(f"Failed to load extension {extension}.")
                traceback.print_exc()

        # Sync app commands with Discord:
        # _ = await self.tree.sync()
        # self.tree.copy_global_to(guild=TEST_GUILD)
        # _ = await self.tree.sync(guild=TEST_GUILD)


# ------------------------MAIN CODE-----------------------
bot = FredBot(command_prefix="!")
if __name__ == "__main__":
    bot.run(token)  # Fred
