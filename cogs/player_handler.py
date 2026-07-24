# ----------------------MAIN PROGRAM----------------------
# This setup is required for the cog to setup and run,
# and is run when the cog is loaded with bot.load_extensions().


import traceback
from typing import override

import discord
import discord.ui as ui
from discord import TextChannel, Thread, app_commands
from discord.ext import commands
from discord.member import Member
from discord.threads import ThreadMember
from sqlalchemy import select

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
        self.quest_played_input.component.default = (
            str(player_data.quests_completed) if player_data.quests_completed else "0"
        )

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

    @app_commands.guild_only()
    @app_commands.default_permissions(
        manage_events=True, manage_messages=True, create_public_threads=True
    )
    @quest_count_group.command(
        description="Get amount of quests played for all users in the channel"
    )
    async def get_for_all(self, interaction: discord.Interaction) -> None:
        """Command to get how many quests players in a channel have played (/quest_count get_for_all).
        Should be locked to DM role.

        Args:
            interaction (discord.Interaction): The discord interaction obj that is passed automatically.
        """
        if not isinstance(
            interaction.channel,
            (TextChannel, Thread),
        ):
            _ = await interaction.response.send_message(
                "Error, this is not a text channel or thread. Please try again in a different channel",
                ephemeral=True,
            )
            return
        interaction.channel
        embed = await get_all_quests_played(self.bot, interaction.channel)
        _ = await interaction.response.send_message(embed=embed)


async def get_all_quests_played(
    bot: DatabaseBot,
    channel: TextChannel | Thread,
    quest: db.Quest | None = None,
    increment: bool = False,
) -> discord.Embed:
    """Returns an Embed containing all players in a channel, along with how
    many quests they've played.
    May cause fred to hit a rate limit if used too much, handle with care.

    Args:
        bot (FredBot): a link to the bot so we can get the database session.
        channel (TextChannel or Thread): The channel to check for players in.
        quest (Quest, optional): Database object containing info about the quest.
        increment (bool, optional): whether or not to increment the players quest
                                    count in the database. Defaults to False.

    Returns:
        discord.Embed: An embed with all players in a channel along with how
                       many quests they've played.
    """
    player_role: discord.Role | None = discord.utils.get(channel.guild.roles, name="Player")
    if not player_role:
        return discord.Embed(
            title="Error getting Quest Played:",
            description="Error, could not find role named Player",
            color=discord.Color.from_str("#ff0000"),
        )
    namestring = ""

    # If we are passed a quest_info object we already have a list of players
    # we can grab, and thus make less api calls.
    if quest:
        members_in_channel: list[Member] = []
        player_list: list[int] = quest.get_player_list()

        # Check so that we don't have over 20 players in the quest, which would
        # warrant pure fear for other reasons, but eh, it's fiiine.
        if len(player_list) > 20:
            return discord.Embed(
                title="Error getting Quests Played:",
                description="Too many players in channel (more than 20)",
                color=discord.Color.from_str("#ffffff"),
            )
        for player_id in player_list:
            member = channel.guild.get_member(player_id)
            if member:
                members_in_channel.append(member)

    else:
        if isinstance(channel, Thread):
            # We are in a thread
            thread_members: list[ThreadMember] = await channel.fetch_members()
            non_cached_members: list[ThreadMember] = []
            members_in_channel = []

            for thread_member in thread_members:
                member = channel.guild.get_member(thread_member.id)
                if member:
                    members_in_channel.append(member)
                else:
                    non_cached_members.append(thread_member)

            # NOTE: debug print to keep track of how many fetches we are doing.
            print(f"Get all quests will have to fetch {len(non_cached_members)} members")

            if len(non_cached_members) <= 20:
                for non_cached_member in non_cached_members:
                    # Fetch_members is an api call to discord, which isn't great, but I
                    # couldn't find a better solution, and this *shouldn't* be too bad...
                    # Hopefully...

                    # Since this command is most often run in quest
                    # threads, this is why it's important that it fetches
                    # non-cached members in threads.
                    members_in_channel.append(
                        await channel.guild.fetch_member(non_cached_member.id)
                    )
            else:
                return discord.Embed(
                    title="Error getting Quests Played:",
                    description="There were too many unfetched members, please contact an admin for help",
                    color=discord.Color.from_str("#ff0000"),
                )
        else:
            # We are in a regular channel
            members_in_channel = channel.members

    if len(members_in_channel) > 20:
        return discord.Embed(
            title="Error getting Quests Played:",
            description="Too many players in channel (more than 20)",
            color=discord.Color.from_str("#ffffff"),
        )
    async with bot.get_session() as session:
        async with session.begin():
            player_data = (
                await session.scalars(
                    select(db.Player).where(db.Player.player_id.in_(members_in_channel))
                )
            ).all()
            for player in player_data:
                member = channel.guild.get_member(player.player_id)
                if not member or player_role not in member.roles:
                    continue
                if increment:
                    player.quests_completed = (
                        player.quests_completed + 1 if player.quests_completed else 1
                    )

                namestring += f"{member.display_name}: {player.quests_completed}\n"

    if quest is None:
        embed_colour = "#ffffff"
    else:
        embed_colour = quest.embed_colour
    return discord.Embed(
        title="Quests Played:",
        description=namestring,
        color=discord.Color.from_str(embed_colour),
    )


async def setup(bot: DatabaseBot) -> None:
    print(f"\tcogs.player_handler begin loading")
    await bot.add_cog(PlayerHandler(bot))
