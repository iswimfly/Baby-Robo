import json
from random import SystemRandom
import time

random = SystemRandom()
ROLL_SESSIONS: dict[int, tuple] = {}


def _prune_old_sessions(now: int) -> None:
	cutoff = now - 60 * 60 * 24 * 32
	rm = []
	for k in ROLL_SESSIONS:
		if k < cutoff:
			rm.append(k)
		else:
			break
	for k in rm:
		del ROLL_SESSIONS[k]


def _roll(
	original_start_time: int | None,
	roll_size: int,
	roll_number: int,
	selectable_stages: frozenset[str],
) -> tuple:
	try:
		selected = random.sample(tuple(selectable_stages), roll_size)
	except ValueError:
		selected = list(selectable_stages)
		random.shuffle(selected)

	now = int(time.time())
	_prune_old_sessions(now)
	while now in ROLL_SESSIONS:
		now += 1
	if original_start_time is None:
		original_start_time = now

	unselected_stages = selectable_stages - frozenset(selected)
	if unselected_stages:
		ROLL_SESSIONS[now] = (original_start_time, roll_size, roll_number + 1, unselected_stages)
	else:
		now = None

	return (now, '\n'.join((
		f'IL battle <t:{original_start_time}:S>:',
		f'Roll {roll_number} selected {len(selected)} out of {len(selectable_stages)} stages:',
		'```',
		*selected,
		'```',
	)))


def start_il_battle(
	game: str,
	categories: frozenset[str],
	roll_size: int,
) -> tuple:
	try:
		with open(f'resources/{game}.json', 'r') as f:
			stage_data: dict[str, list[str]] = json.load(f)
	except FileNotFoundError:
		return (None, f'Cannot find `{game=}`.')

	stages = []
	if categories:
		for category in categories:
			try:
				stages += stage_data[category]
			except KeyError:
				return (None, f'Cannot find `{category=}` for `{game=}`.')
	else:
		for stage_list in stage_data.values():
			stages += stage_list

	return _roll(None, roll_size, 1, frozenset(stages))


def roll_next_set(k: int) -> tuple:
	try:
		t = ROLL_SESSIONS[k]
	except KeyError:
		return (None, f'This session (<t:{k}:S>) is no longer available.')
	return _roll(*t)
