# -*- coding: UTF-8 -*-
import discord
from discord import TextChannel, Thread, app_commands
from discord.ext import commands
from sqlalchemy import select

import db_handler as db
from main import FredBot

# -----------------------MAIN CLASS-----------------------


class StickyHandler(commands.Cog):
    def __init__(self, bot: FredBot, sticky_channels: list[int]) -> None:
        self.bot: FredBot = bot
        self.sticky_channels: list[int] = sticky_channels

    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message) -> None:
        assert self.bot.user
        # This is only for the character sticky messages.
        # If the bot sent the message, ignore.
        if msg.author.id == self.bot.user.id:
            return

        # If we don't have a sticky in the channel, ignore.
        if msg.channel.id not in self.sticky_channels:
            return

        # Create the sticky embed (should probably cash this somewhere, but
        # wth, this works).
        sticky_embed = discord.Embed(
            title="Character Template",
            description="Här lägger ni in era nya karaktärers introduktion, det medlemmar i gillet skulle veta.\nREKOMMENDERAD MALL FÖR HUR MAN SKRIVER IN SIN KARAKTÄR: \n\n(namn), (klass/klasser och antalet levelar i klassen/klasserna, inkludera subclass/subclasses), (race), (Antal GP), (Lista över magic items) \n\n(Kort beskrivning av karaktärens background/personlighet, så vi vet vem vi har att göra med. Inga detaljer behöver vara med här, särskillt ingenting som ni vill att andra spelare inte ska känna till.) \n\n(Kort beskrivning av playstyle, till exempel:\nGet into opponent's faces and hit them with an axe;\nConfuse and disrupt with illusion magic;\nSnipe down important targets with a heavy crossbow) \n\nTryck shift+enter om ni vill göra en radbrytning utan att skicka meddelandet!\n\nP.S. håll er till ett meddelande, ni kan skicka en textfil med backstory om ni får slut på plats, och ni kan skicka character art i #art-gallery",
            color=0x00FF00,
        )
        _ = sticky_embed.set_footer(text="Stickied by Nat 1 Fred")

        # Send the new sticky and delete the old one.
        new_sticky = await msg.channel.send(embed=sticky_embed)
        async with self.bot.get_session() as session:
            async with session.begin():
                sticky = await session.get(db.Sticky, msg.channel.id)

                # If we don't have a sticky_id here we have a problem.
                assert sticky
                assert isinstance(
                    msg.channel, (discord.TextChannel, discord.Thread, discord.DMChannel)
                )

                await msg.channel.get_partial_message(sticky.message_id).delete()

                # Process the data of the sticky (update references and the like), and
                # write the changes to disk.
                sticky.message_id = new_sticky.id

    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.command(description="Creates the New Character sticky in a channel")
    async def new_char_sticky(self, interaction: discord.Interaction) -> None:
        """Discord command (/new_char_sticky) that creates a new-character
        sticky in a specific channel as well as the database.
        This command should be locked behind an admin role on discord.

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

        sticky_embed = discord.Embed(
            title="Character Template",
            description="Här lägger ni in era nya karaktärers introduktion, det medlemmar i gillet skulle veta.\nREKOMMENDERAD MALL FÖR HUR MAN SKRIVER IN SIN KARAKTÄR: \n\n(namn), (klass/klasser och antalet levelar i klassen/klasserna, inkludera subclass/subclasses), (race), (Antal GP), (Lista över magic items) \n\n(Kort beskrivning av karaktärens background/personlighet, så vi vet vem vi har att göra med. Inga detaljer behöver vara med här, särskillt ingenting som ni vill att andra spelare inte ska känna till.) \n\n(Kort beskrivning av playstyle, till exempel:\nGet into opponent's faces and hit them with an axe;\nConfuse and disrupt with illusion magic;\nSnipe down important targets with a heavy crossbow) \n\nTryck shift+enter om ni vill göra en radbrytning utan att skicka meddelandet!",
            color=0x00FF00,
        )
        sticky_embed = sticky_embed.set_footer(text="Stickied by Nat 1 Fred")

        # Check if the sticky already exists in the channel.
        if interaction.channel.id in self.sticky_channels:
            # If it exists, just return an error message.
            _ = await interaction.response.send_message(
                "There is already a sticky in that channel", ephemeral=True
            )
        else:
            # If it doesn't exist, create a new sticky and add it to the db.
            new_sticky = await interaction.channel.send(embed=sticky_embed)
            async with self.bot.get_session() as session:
                async with session.begin():
                    sticky_obj = db.Sticky(
                        channel_id=interaction.channel.id, message_id=new_sticky.id
                    )
                    session.add(sticky_obj)
            self.sticky_channels.append(interaction.channel.id)
            _ = await interaction.response.send_message(
                f"Sticky created in channel: {interaction.channel.name}", ephemeral=True
            )

    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.command(description="Removes the New Character sticky from a channel")
    @app_commands.describe(del_sticky="Should the old sticky message be removed?")
    async def unsubscribe_new_char_sticky(
        self, interaction: discord.Interaction, del_sticky: bool | None = False
    ) -> None:
        """Discord command (/unsubscribe_new_char_sticky) that removes a
        new-character sticky in a specifc channel as well as the database.
        This command should be locked behind an admin role on discord.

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
                    # If we have a sticky to delete we can guarantee it exists in the database
                    assert sticky
                    await session.delete(sticky)
                    self.sticky_channels.remove(interaction.channel.id)

            if del_sticky:
                await interaction.channel.get_partial_message(sticky.message_id).delete()

            _ = await interaction.response.send_message(
                "Sticky has been deleted" if del_sticky else "Sticky has been unsubscribed",
                ephemeral=True,
            )
        else:
            # Just return an error as there isn't a sticky message to remove.
            _ = await interaction.response.send_message(
                f"There is no new character sticky to remove from this channel", ephemeral=True
            )


# ----------------------MAIN PROGRAM----------------------
# This setup is required for the cog to setup and run,
# and is run when the cog is loaded with bot.load_extensions().
async def setup(bot: FredBot) -> None:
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
