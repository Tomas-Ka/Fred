# ----------------------MAIN PROGRAM----------------------
# This setup is required for the cog to setup and run,
# and is run when the cog is loaded with bot.load_extensions().


import traceback
from typing import override

import discord
import discord.ui as ui
from discord import app_commands
from discord.ext import commands

import db_handler as db
from main import DatabaseBot


class EditQuestAmountModal(ui.Modal):
    quest_played_input: ui.Label[ui.Modal] = ui.Label(
        text="",
        component=ui.TextInput(style=discord.TextStyle.short),
    )
    ephermeral_box: ui.Label[ui.Modal] = ui.Label(
        text="Ephemeral",
        component=ui.Checkbox(),
        description="Whether or not the confirmation message should be visible to only you",
    )

    def __init__(
        self,
        bot: DatabaseBot,
        user: discord.Member,
        player_data: db.Player,
    ):
        super().__init__(title="Edit Quest Amount")
        assert isinstance(self.quest_played_input.component, ui.TextInput)
        self.bot: DatabaseBot = bot
        self.user: discord.Member = user
        self.player_data: db.Player = player_data

        self.quest_played_input.text = f"Edit quest count for {user.display_name}"
        self.quest_played_input.description = (
            f"Sets how many quests {user.display_name} has completed."
        )
        self.quest_played_input.component.default = str(player_data.quests_completed)

    @override
    async def on_submit(self, interaction: discord.Interaction) -> None:
        assert isinstance(self.quest_played_input.component, ui.TextInput)
        assert isinstance(self.ephermeral_box.component, ui.Checkbox)
        try:
            self.player_data.quests_completed = int(self.quest_played_input.component.value)
        except ValueError:
            _ = await interaction.response.send_message(
                f"Error! {self.player_data.quests_completed} is not a number, please try again",
                ephemeral=True,
            )
            return
        async with self.bot.get_session() as session:
            async with session.begin():
                _ = await session.merge(self.player_data)
        _ = await interaction.response.send_message(
            f"Successfully set played quest count to {self.player_data.quests_completed} for {self.user.display_name}",
            ephemeral=self.ephermeral_box.component.value,
        )

    @override
    async def on_error(self, interaction: discord.Interaction, error: Exception) -> None:
        _ = await interaction.response.send_message("Oops! Something went wrong.", ephemeral=True)

        # Make sure we know what the error actually is
        traceback.print_exception(type(error), error, error.__traceback__)


@app_commands.guild_only()
class PlayerHandler(commands.GroupCog, group_name="player"):
    def __init__(self, bot: DatabaseBot) -> None:
        self.bot: DatabaseBot = bot

        # get quests count
        self.ctx_get_quests_played: app_commands.ContextMenu = app_commands.ContextMenu(
            name="Get quests played", callback=self.get_quests_played
        )
        self.ctx_get_quests_played.guild_only = True
        self.bot.tree.add_command(self.ctx_get_quests_played)

        # edit quest count
        self.ctx_edit_quests_played: app_commands.ContextMenu = app_commands.ContextMenu(
            name="Edit quests played", callback=self.edit_quests_played
        )
        self.ctx_edit_quests_played.guild_only = True
        self.ctx_edit_quests_played.default_permissions = discord.Permissions(
            manage_events=True, manage_messages=True, create_public_threads=True
        )
        self.bot.tree.add_command(self.ctx_edit_quests_played)

    async def get_quests_played(
        self, interaction: discord.Interaction, user: discord.Member
    ) -> None:
        """Command to get the quests played by a specific user, doesn't have to be locked to DM role.

        Args:
            interaction (discord.Interaction): The discord interaction obj that is passed automatically.
            user (discord.Member): The user who the command should run on, is also passed automatically.
        """
        async with self.bot.get_session() as session:
            async with session.begin():
                player_data = await session.get(
                    db.Player,
                    (interaction.guild_id, user.id),
                )
        if player_data:
            _ = await interaction.response.send_message(
                f"{user.display_name} has played {player_data.quests_completed} quests"
            )
        else:
            _ = await interaction.response.send_message(
                f"{user.display_name} has not played any quests"
            )

    async def edit_quests_played(
        self, interaction: discord.Interaction, user: discord.Member
    ) -> None:
        """Command that sets amount of quests played by a specific user, should be locked to some sort of admin role.

        Args:
            interaction (discord.Interaction): The discord interaction obj that is passed automatically
            user (discord.Member): The user who the commmand should un on, is also passed automatically.
        """
        assert interaction.guild_id
        async with self.bot.get_session() as session:
            async with session.begin():
                player_data = await session.get(
                    db.Player,
                    (interaction.guild_id, user.id),
                )
        if player_data is None:
            player_data = db.Player(
                guild_id=interaction.guild_id, player_id=user.id, quests_completed=0
            )
        _ = await interaction.response.send_modal(EditQuestAmountModal(self.bot, user, player_data))

    quest_count_group: app_commands.Group = app_commands.Group(
        name="quest_count", description="Handle quest count for players."
    )

    @quest_count_group.command(description="Get the amount of quests a certain player has played.")
    async def get(self, interaction: discord.Interaction, user: discord.Member) -> None:
        await self.get_quests_played(interaction, user)

    @quest_count_group.command(description="Edit the amount of quests a certain player has played.")
    @app_commands.default_permissions(
        manage_events=True, manage_messages=True, create_public_threads=True
    )
    async def edit(self, interaction: discord.Interaction, user: discord.Member) -> None:
        await self.edit_quests_played(interaction, user)


async def setup(bot: DatabaseBot) -> None:
    print(f"\tcogs.player_handler begin loading")
    await bot.add_cog(PlayerHandler(bot))
