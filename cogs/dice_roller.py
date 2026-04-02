# -*- coding: UTF-8 -*-
import re
from random import randint

import discord
from discord import app_commands
from discord.ext import commands

# ---------------------HOLDER CLASSES---------------------


class DieResults:
    def __init__(self, sides: int, amount: int, result: list[int] | None = None) -> None:
        if not result:
            result = [0]
        self.sides: int = sides
        self.amount: int = amount
        self.result: list[int] = result

    def value(self) -> int:
        return sum(self.result)


# -----------------------MAIN CLASS-----------------------
class DiceRoller(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot: commands.Bot = bot

    @app_commands.command(description="Roll a die")
    @app_commands.describe(input="use the ndn+mod (1d20+1) format")
    async def roll(self, interaction: discord.Interaction, input: str) -> None:
        """Rolls an amount of dice with modifier"""

        re_input: list[str] = re.findall(
            "([+\\-])?\\s*(?:([^+\\-\\s]*)\\s*d\\s*([^+\\-\\s]*)(?=\\s*[+\\-]|\\s*$))|([+\\-])?\\s*(\\d+)",
            input,
        )
        rolls: list[int] = []

        if len(input) > 256:
            _ = await interaction.response.send_message(
                content="Input can only be up to 256 characters", ephemeral=True
            )

        for result in re_input:
            if result[3] == "" and result[4] == "":
                # Dice roll:
                try:
                    amount = int(result[1])
                    sides = int(result[2])

                    if sides == 0:
                        _ = await interaction.response.send_message(
                            content="I can't roll a die with zero sides...", ephemeral=True
                        )
                        return

                    if amount == 0:
                        _ = await interaction.response.send_message(
                            content="I can't roll zero dice", ephemeral=True
                        )
                        return

                    if amount > 100:
                        _ = await interaction.response.send_message(
                            content="You can only roll up to 100 die of each type", ephemeral=True
                        )
                        return

                    elif sides > 1000000:
                        _ = await interaction.response.send_message(
                            content="You can only roll dice with up to a million sides, you seriously don't need more than that",
                            ephemeral=True,
                        )
                        return

                except ValueError:
                    _ = await interaction.response.send_message(
                        content="Sorry, I couldn't understand your roll, please try again",
                        ephemeral=True,
                    )
                    return

                if result[0] == "-":
                    mod = -1
                else:
                    mod = 1

                die_rolls: list[int] = []
                for _ in range(0, amount):
                    die_rolls.append(randint(1, sides) * mod)

                rolls.append(DieResults(sides, amount, die_rolls).value())
            else:
                # Modifier:
                try:
                    val = int(result[3] + result[4])
                except ValueError:
                    _ = await interaction.response.send_message(
                        content="Sorry, I couldn't understand your roll, please try again",
                        ephemeral=True,
                    )
                    return

                rolls.append(val)

        embed_length = len(input) + len(interaction.user.display_name)
        embed = discord.Embed(title=input, color=0xFFD700)
        embed = embed.set_author(
            name=interaction.user.display_name, icon_url=interaction.user.display_avatar
        )
        total = 0
        modifiers = ""
        for obj in rolls:
            if isinstance(obj, DieResults):
                res = obj.result
                val = ""
                for num in res:
                    total += num
                    val += f"({num}), "
                val = val[0:-2]
                embed = embed.add_field(name=f"{obj.amount}d{obj.sides}", value=val, inline=False)
                embed_length = embed_length + len(f"{obj.amount}d{obj.sides}") + len(val)
            else:
                total += obj
                if obj < 0:
                    modifiers += f"{obj}, "
                    embed_length += len(f"{obj}, ")
                else:
                    modifiers += f"+{obj}, "
                    embed_length += len(f"+{obj}, ")

        if not modifiers == "":
            modifiers = modifiers[0:-2]
            embed = embed.add_field(name="modifiers", value=modifiers, inline=False)
        embed = embed.add_field(name="Total", value=total, inline=False)
        # Length of "total" is 5, and of "modifiers" is 9.
        embed_length = embed_length + 5 + 9 + len(str(total)) + len(modifiers)

        if embed_length > 6000:
            _ = await interaction.response.send_message(
                content="Sorry, your roll is too large, please try again with a smaller one",
                ephemeral=True,
            )
            return
        _ = await interaction.response.send_message(embed=embed)


# ----------------------MAIN PROGRAM----------------------
# This setup is required for the cog to setup and run,
# and is run when the cog is loaded with bot.load_extensions().
async def setup(bot: commands.Bot) -> None:
    print("\tcogs.dice_roller begin loading")
    await bot.add_cog(DiceRoller(bot))
