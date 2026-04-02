# -*- coding: UTF-8 -*-
from typing import Self, override

import discord
from discord import (
    Forbidden,
    HTTPException,
    Interaction,
    NotFound,
    TextChannel,
    Thread,
    app_commands,
)
from discord.ext import commands
from discord.ui import TextInput
from sqlalchemy import select

import db_handler as db
from main import DatabaseBot


class StickyModal(discord.ui.Modal):

    def __init__(
        self,
        bot: DatabaseBot,
        sticky_channels: list[int],
        sticky: db.Sticky | None = None,
    ) -> None:
        super().__init__(title="Edit sticky message" if sticky else "Create sticky message")

        self.sticky: db.Sticky | None = sticky
        self.bot: DatabaseBot = bot
        self.sticky_channel_list: list[int] = sticky_channels

        self.sticky_title: TextInput[Self] = discord.ui.TextInput(
            label="Title",
            placeholder="title text here...",
            max_length=256,
            default=sticky.title if sticky else None,
        )
        self.sticky_description: TextInput[Self] = discord.ui.TextInput(
            label="Description",
            placeholder="description here...",
            max_length=4000,
            style=discord.TextStyle.paragraph,
            default=sticky.description if sticky else None,
        )

        _ = self.add_item(self.sticky_title)
        _ = self.add_item(self.sticky_description)

    @override
    async def on_submit(self, interaction: Interaction) -> None:
        assert interaction.channel_id
        assert isinstance(
            interaction.channel,
            (
                TextChannel,
                Thread,
            ),
        )

        created = False
        if self.sticky is None:
            self.sticky = db.Sticky(channel_id=interaction.channel_id)
            created = True

        self.sticky.description = self.sticky_description.value
        self.sticky.title = self.sticky_title.value

        async with self.bot.get_session() as session:
            async with session.begin():
                sticky_embed = discord.Embed(
                    title=self.sticky.title,
                    description=self.sticky.description,
                    color=0x00FF00,
                )
                _ = sticky_embed.set_footer(text="Stickied by Nat 1 Fred")

                new_sticky = await interaction.channel.send(embed=sticky_embed)

                if self.sticky.message_id:
                    await interaction.channel.get_partial_message(self.sticky.message_id).delete()

                self.sticky.message_id = new_sticky.id
                self.sticky = await session.merge(self.sticky)

                self.sticky_channel_list.append(self.sticky.channel_id)
                _ = await interaction.response.send_message(
                    (
                        "Sticky "
                        + ("edited" if created else "created")
                        + f" in channel: {interaction.channel.name}"
                    ),
                    ephemeral=True,
                )


# -----------------------MAIN CLASS-----------------------


class StickyHandler(commands.GroupCog, group_name="sticky"):
    def __init__(self, bot: DatabaseBot, sticky_channels: list[int]) -> None:
        self.bot: DatabaseBot = bot
        self.sticky_channels: list[int] = sticky_channels

    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message) -> None:

        # Stickies can only be subscribed in guild text channels.
        if not isinstance(msg.channel, (discord.TextChannel, discord.Thread)):
            return

        # This is only for the character sticky messages.
        # If the bot sent the message, ignore.
        assert self.bot.user
        if msg.author.id == self.bot.user.id:
            return

        # If we don't have a sticky in the channel, ignore.
        if msg.channel.id not in self.sticky_channels:
            return

        async with self.bot.get_session() as session:
            async with session.begin():
                sticky = await session.get(db.Sticky, msg.channel.id)

                # If we don't have a sticky_id here we have a problem.
                assert sticky

                sticky_embed = discord.Embed(
                    title=sticky.title,
                    description=sticky.description,
                    color=0x00FF00,
                )
                _ = sticky_embed.set_footer(text="Stickied by Nat 1 Fred")

                new_sticky = await msg.channel.send(embed=sticky_embed)
                try:
                    await msg.channel.get_partial_message(sticky.message_id).delete()
                except NotFound:
                    assert msg.channel
                    assert msg.channel.guild
                    # TODO: Make a proper error log class to both log to a database and log to console properly, prepending name of cog and the like.
                    print(
                        f"Message in channel: {msg.channel.guild.name}-{msg.channel.name}, could not be found, was probably already deleted."
                    )
                except Forbidden:
                    print(
                        f"Message in channel: {msg.channel.guild.name}-{msg.channel.name}, could not be deleted, I probably do not have permissions."
                    )
                except HTTPException as e:
                    print(
                        f"Something failed, '{e.text}' with error code {e.code} and status {e.status}."
                    )

                sticky.message_id = new_sticky.id

    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.command(description="Creates a sticky message in this channel")
    async def create(self, interaction: discord.Interaction) -> None:
        """Discord command (/sticky add) that creates a sticky message from
        user input in a specific channel as well as the database. This command
        should be locked behind an admin role on discord.

        Args:
            interaction (discord.Interaction): Object with info about the command interaction.
        """
        assert interaction.channel
        assert isinstance(
            interaction.channel,
            (
                TextChannel,
                Thread,
            ),
        )

        # Check if the sticky already exists in the channel.
        if interaction.channel.id in self.sticky_channels:
            # If it exists, just return an error message.
            _ = await interaction.response.send_message(
                "There is already a sticky in this channel", ephemeral=True
            )
        else:
            _ = await interaction.response.send_modal(StickyModal(self.bot, self.sticky_channels))

    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.command(description="Edits the sticky message in this channel.")
    async def edit(self, interaction: discord.Interaction) -> None:
        """Discord command (/sticky edit) that edits a sticky message in a
        specific channel as well as the database. This command should be locked
        behind an admin role on discord.

        Args:
            interaction (discord.Interaction): Object with info about the command interaction.
        """
        assert interaction.channel
        assert isinstance(
            interaction.channel,
            (
                TextChannel,
                Thread,
            ),
        )

        # Check so we have a sticky to edit
        if interaction.channel.id in self.sticky_channels:
            async with self.bot.get_session() as session:
                async with session.begin():
                    sticky = await session.get(db.Sticky, interaction.channel.id)
                    if not sticky:
                        _ = await interaction.response.send_message(
                            "The sticky in this channel doesn't exist in the database, please contact an admin",
                            ephemeral=True,
                        )
                        return
            _ = await interaction.response.send_modal(
                StickyModal(self.bot, self.sticky_channels, sticky)
            )
        else:
            # Just return an error as there isn't a sticky message edit in this channel.
            _ = await interaction.response.send_message(
                f"There is no sticky message to edit in this channel", ephemeral=True
            )

    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.command(description="Removes the sticky message in this channel.")
    @app_commands.describe(
        keep_last_message="Should the latest sticky message in the chat be saved?"
    )
    async def delete(
        self, interaction: discord.Interaction, keep_last_message: bool | None = False
    ) -> None:
        """Discord command (/sticky remove) that removes a sticky message in a
        specifc channel as well as the database. This command should be locked
        behind an admin role on discord.

        Args:
            interaction (discord.Interaction): Object with info about the command interaction.
            del_sticky (Optional[bool], optional): Delete the current sticky message or not; defaults to False.
        """
        assert interaction.channel
        assert isinstance(
            interaction.channel,
            (
                TextChannel,
                Thread,
            ),
        )

        # If a sticky exists in selected channel.
        if interaction.channel.id in self.sticky_channels:
            # If del_sticky flag is set, delete message, else just delete the
            # database entry.
            async with self.bot.get_session() as session:
                async with session.begin():
                    sticky = await session.get(db.Sticky, interaction.channel.id)
                    if not sticky:
                        _ = await interaction.response.send_message(
                            f"Sticky does not exist in my database!", ephemeral=True
                        )
                        self.sticky_channels.remove(interaction.channel.id)
                        return
                    await session.delete(sticky)
                    self.sticky_channels.remove(interaction.channel.id)

            if not keep_last_message:
                await interaction.channel.get_partial_message(sticky.message_id).delete()

            _ = await interaction.response.send_message(
                "Sticky has been unsubscribed" if keep_last_message else "Sticky has been deleted",
                ephemeral=True,
            )
        else:
            # Just return an error as there isn't a sticky message to remove.
            _ = await interaction.response.send_message(
                f"There is no sticky message to remove in this channel", ephemeral=True
            )


# ----------------------MAIN PROGRAM----------------------
# This setup is required for the cog to setup and run,
# and is run when the cog is loaded with bot.load_extensions().
async def setup(bot: DatabaseBot) -> None:
    print("\tcogs.sticky_handler begin loading")

    async with bot.get_session() as session:
        async with session.begin():
            STICKY_CHANNELS: list[db.Sticky] = list(
                (await session.execute(select(db.Sticky))).scalars()
            )
    print("\t\tLoaded stickies in channels:")

    sticky_channels: list[int] = []

    if not STICKY_CHANNELS:
        print("\t\t\tNo stickies in database")
    else:
        for sticky in STICKY_CHANNELS:
            print(f"\t\t\t{sticky.channel_id}")
            sticky_channels.append(sticky.channel_id)

    await bot.add_cog(StickyHandler(bot, sticky_channels))
