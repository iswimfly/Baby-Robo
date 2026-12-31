#!/usr/bin/env python3

import io
import os

import aiohttp
import discord
from discord import ButtonStyle, app_commands
from discord.ext import commands
from discord.ui import Button, DynamicItem, View
from dotenv import load_dotenv

os.chdir(os.path.dirname(os.path.realpath(__file__)))
load_dotenv()

import Paginator
import il_battle
from monkey import monkeys
from powerranking import powerranking
from records import ilrecord

EMBED_COLOR = 0xD3EDF5


def _choices(items: dict[str, str]) -> list[app_commands.Choice[str]]:
	return [app_commands.Choice(name=name, value=value) for name, value in items.items()]


GAME_CHOICES = _choices({
	'Banana Blitz HD': 'bbhd',
	'Banana Mania': 'mania',
	'Banana Rumble': 'rumble',
})

IL_CATEGORY_CHOICES = _choices({
	'Story Mode (Mania)': 'story',
	'SMB1 Challenge (Mania)': 'smb1',
	'SMB2 Challenge (Mania)': 'smb2',
	'Specials (Mania)': 'dx,og,reverse,gb,db',
	'DX Mode (Mania)': 'dx',
	'Original Stage Mode (Mania)': 'og',
	'Reverse Mode (Mania)': 'reverse',
	'Golden Banana Mode (Mania)': 'gb',
	'Dark Banana Mode (Mania)': 'db',
	'World Tour (Rumble)': 'wt',
	'World Tour EX (Rumble)': 'wtex',
	'World Tour UEX (Rumble)': 'wtuex',
})

RECORD_CATEGORY_CHOICES = _choices({
	'Story Mode': 'story',
	'SMB1 Challenge': 'smb1',
	'SMB2 Challenge': 'smb2',
	'Original Stage Mode': 'og',
	'Golden Banana Mode': 'gb',
	'Dark Banana Mode': 'db',
	'Reverse Mode': 'reverse',
	'DX Mode': 'dx',
	'Adventure (Normal)': 'adv',
	'Adventure (Super Speed)': 'advss',
})

HELP_EMBEDS = {
	'ilbattle': (
		'/ilbattle',
		'Generates a shuffled set of stages selected uniformly at random. The `Roll Next Set` button generates another set without repeating previously selected stages in the same IL battle, and is available for 32 days (unless the bot restarts).',
		(
			('game (Required)', 'Game to roll stages from.'),
			('stages (Required)', 'Maximum number of stages per roll.'),
			('category1–3 (Optional)', 'Only roll from selected categories. Leave all blank to include every stage.'),
		),
	),
	'monkey': (
		'/monkey',
		'Provides the number of records each playable character has in Banana Rumble!',
		(('user (Optional)', 'Only pull records based on a specific username.'),),
	),
	'poopster': (
		'/poopster',
		'Combines two stage names from various marble rollers using https://poopster.anvilsp.com.',
		(('args (Optional)', 'Use [`-help`](https://poopster.anvilsp.com/api?input=-help) for more info.'),),
	),
	'powerrankings': (
		'/powerrankings',
		"Shows the power rankings (number of ILs each player has) from a given game's IL World Record Sheet.",
		(('game (Required)', 'Select which game.'),),
	),
	'record': (
		'/record',
		'Provides the Live Proof WR of a given IL courtesy of SMB Elite! Check parameters for specifics with stages!',
		(
			('game (Required)', 'Select which game.'),
			('level (Required)', 'Level name (in English), can be partial, full is recommended. BBHD Names are as they are in-game, World Name #.'),
			('type (Optional)', 'Time or Score - only applicable for BBHD. Will default to time and overwrite score with time if not BBHD.'),
			('category (Optional)', 'Specify a category your record should be from. If left blank will return the first instance of level in database.'),
			('jump (Optional)', 'Banana Mania only, provide jump record instead of jumpless. Defaults to jumpless.'),
			('color (Optional)', 'Banana Mania only, goal color if a stage has more than one. Defaults to Blue.'),
		),
	),
}

HELP_COMMAND_CHOICES = [
	app_commands.Choice(name=title, value=key)
	for key, (title, _, _) in HELP_EMBEDS.items()
]


async def _send_roll_response(
	interaction: discord.Interaction,
	next_key: int | None,
	message: str,
) -> None:
	if next_key is None:
		view = discord.utils.MISSING
	else:
		view = View(timeout=None)
		view.add_item(RollNextSetButton(next_key))

	if len(message) <= 2000:
		await interaction.response.send_message(message, view=view)
	elif len(message) <= 4096:
		await interaction.response.send_message(
			embed=discord.Embed(description=message, color=EMBED_COLOR),
			view=view,
		)
	else:
		header, sep, stages = message.partition('\n```\n')
		if sep:
			message = stages.removesuffix('\n```')
		else:
			header = 'Rolled stages attached:'
		await interaction.response.send_message(
			header,
			file=discord.File(io.BytesIO(message.encode()), filename='stages.txt'),
			view=view
		)


class RollNextSetButton(
	DynamicItem[Button],
	template=r'roll_next_set:(?P<key>\d+)',
):
	def __init__(self, key: int) -> None:
		self.key = key
		super().__init__(
			Button(
				label='Roll Next Set',
				style=ButtonStyle.primary,
				custom_id=f'roll_next_set:{key}',
			)
		)

	@classmethod
	async def from_custom_id(cls, interaction, item, match, /):
		return cls(int(match['key']))

	async def callback(self, interaction: discord.Interaction) -> None:
		await _send_roll_response(interaction, *il_battle.roll_next_set(self.key))


class BabyRobo(commands.Bot):
	def __init__(self) -> None:
		super().__init__(
			command_prefix=commands.when_mentioned,
			intents=discord.Intents.default(),
		)
		self.synced = False
		self.http_session: aiohttp.ClientSession

	async def setup_hook(self) -> None:
		self.add_dynamic_items(RollNextSetButton)
		self.http_session = aiohttp.ClientSession(
			timeout=aiohttp.ClientTimeout(total=2.5)
		)

	async def on_ready(self) -> None:
		print('Hi :3')
		if not self.synced:
			synced = await self.tree.sync()
			self.synced = True
			print(f'{len(synced)} commands synced.')

	async def close(self) -> None:
		if hasattr(self, 'http_session'):
			await self.http_session.close()
		await super().close()

bot = BabyRobo()


@bot.tree.command(
	name='help',
	description='View the help message for a command.',
)
@app_commands.describe(command='Command to view help for.')
@app_commands.choices(command=HELP_COMMAND_CHOICES)
async def help_command(interaction: discord.Interaction, command: str):
	title, description, fields = HELP_EMBEDS[command]
	embed = discord.Embed(title=title, description=description, color=EMBED_COLOR)
	for name, value in fields:
		embed.add_field(name=name, value=value, inline=False)
	await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(
	name='ilbattle',
	description='Generates a set of stages for an IL battle!',
)
@app_commands.describe(
	game='Game to roll stages from.',
	stages='Maximum number of stages per roll.',
	category1='Only roll from selected categories.',
	category2='Only roll from selected categories.',
	category3='Only roll from selected categories.',
)
@app_commands.choices(
	game=GAME_CHOICES,
	category1=IL_CATEGORY_CHOICES,
	category2=IL_CATEGORY_CHOICES,
	category3=IL_CATEGORY_CHOICES,
)
async def ilbattle(
	interaction: discord.Interaction,
	game: str,
	stages: app_commands.Range[int, 1],
	category1: str | None = None,
	category2: str | None = None,
	category3: str | None = None,
):
	await _send_roll_response(interaction, *il_battle.start_il_battle(
		game,
		frozenset(cat for raw in (category1, category2, category3) if raw for cat in raw.split(',')),
		stages,
	))


@bot.tree.command(
	name='monkey',
	description='Provides a list of IL record character data for a user or for all of Banana Rumble!',
)
@app_commands.describe(user="Input a username (AS IT IS ON THE SHEET) to get that player's character data!")
async def monkey(interaction: discord.Interaction, user: str | None = None):
	pages = monkeys(user)
	if isinstance(pages, str):
		await interaction.response.send_message(pages, ephemeral=True)
	else:
		await Paginator.Simple().start(interaction, pages)


@bot.tree.command(
	name='poopster',
	description='Combines two stage names from various marble rollers!',
)
@app_commands.describe(args='Optional flags, such as -help, -games, or -modifiers.')
async def poopster(interaction: discord.Interaction, args: str = ''):
	async with bot.http_session.get('https://poopster.anvilsp.com/api', params={'input': args}) as resp:
		resp.raise_for_status()
		text = await resp.text()
	await interaction.response.send_message(text)


@bot.tree.command(
	name='powerrankings',
	description='Shows the Power Rankings for the provided game!',
)
@app_commands.describe(game='Which Game?')
@app_commands.choices(game=GAME_CHOICES)
async def powerrankings(interaction: discord.Interaction, game: str):
	await Paginator.Simple().start(interaction, powerranking(game))


@bot.tree.command(
	name='record',
	description='Provides the current live proof world record of a stage from SMB Elite!',
)
@app_commands.describe(
	game='What game?',
	level='Stage name (English; full name recommended).',
	type='Time or Score? Time is default.',
	category='Specify a category if the stage appears in multiple; defaults to the first match.',
	jump='If your record is a Mania record, would you like the Jumps WR? Jumpless is default.',
	color='What color is the goal? Defaults to nothing.',
)
@app_commands.choices(
	game=GAME_CHOICES,
	type=_choices({'Time': 'time', 'Score': 'score'}),
	category=RECORD_CATEGORY_CHOICES,
	jump=_choices({'Jumpless': 'nojump', 'Jumps': 'jump'}),
	color=_choices({'Blue': 'blue', 'Green': 'green', 'Red': 'red'}),
)
async def record(
	interaction: discord.Interaction,
	game: str,
	level: str,
	type: str | None = None,
	category: str | None = None,
	jump: str | None = None,
	color: str | None = None,
):
	await interaction.response.send_message(ilrecord(game, level, type, category, jump, color))


def main() -> None:
	token = os.getenv('DISCORD_TOKEN')
	if not token:
		raise RuntimeError('DISCORD_TOKEN is not set in the environment.')
	bot.run(token)


if __name__ == '__main__':
	main()
