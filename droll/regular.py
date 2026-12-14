# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Functionality for hero-agnostic regular actions."""

from collections.abc import Callable, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import replace
from operator import add

from .dice import roll_dungeon, roll_party
from .dungeon import (
    DRAGON_BLOCKING_THRESHOLD,
    decrement_dungeon,
    defeated_monsters,
    eliminate_dungeon,
)
from .party import decrement_party, decrement_regroup, increment_party
from .struct import (
    DrollError,
    Dungeon,
    Party,
    RandRange,
    World,
    field_names,
    field_values,
)
from .treasure import draw_treasure, replace_treasure

__all__ = (
    "bait_dragon",
    "defeat_all",
    "defeat_dragon",
    "defeat_dragon_heroes",
    "defeat_one",
    "distinct_heroes",
    "elixir",
    "not_reroll",
    "open_all",
    "open_one",
    "quaff",
    "reroll",
)

_DUNGEON_NAMES = frozenset(field_names(Dungeon))
_PARTY_NAMES = frozenset(field_names(Party))


def not_reroll(
    world: World, randrange: RandRange, hero: str, targets: tuple[str, ...]
) -> World:
    """Scrolls cannot target dungeon dice directly; use 'reroll' instead."""
    raise DrollError(f'Use "reroll {targets[0]}" to re-roll with a scroll.')


def defeat_one(
    world: World, randrange: RandRange, hero: str, targets: tuple[str, ...]
) -> World:
    """Update world after hero handles exactly one target."""
    if len(targets) != 1:
        raise DrollError(f"Exactly 1 target required but {len(targets)} given.")
    return replace(
        world,
        dungeon=decrement_dungeon(world.dungeon, targets[0]),
        party=decrement_party(world.party, hero),
        regroup=decrement_regroup(world.regroup, hero),
    )


def defeat_all(
    world: World, randrange: RandRange, hero: str, targets: tuple[str, ...]
) -> World:
    """Update world after hero handles all of one type of target."""
    if len(targets) != 1:
        raise DrollError(f"Exactly 1 target required but {len(targets)} given.")
    return replace(
        world,
        dungeon=eliminate_dungeon(world.dungeon, targets[0]),
        party=decrement_party(world.party, hero),
        regroup=decrement_regroup(world.regroup, hero),
    )


def open_one(
    world: World,
    randrange: RandRange,
    hero: str,
    targets: tuple[str, ...],
    *,
    after_monsters=True,
) -> World:
    """Update world after hero opens exactly one chest."""
    if len(targets) != 1:
        raise DrollError(f"Exactly 1 target required but {len(targets)} given.")
    if after_monsters and not defeated_monsters(world.dungeon):
        raise DrollError("Monsters must be defeated before opening.")
    # Validate via decrements before drawing treasure
    return replace(
        world,
        dungeon=decrement_dungeon(world.dungeon, targets[0]),
        party=decrement_party(world.party, hero),
        regroup=decrement_regroup(world.regroup, hero),
        treasure=draw_treasure(world.treasure, randrange),
    )


def open_all(
    world: World,
    randrange: RandRange,
    hero: str,
    targets: tuple[str, ...],
    *,
    after_monsters=True,
) -> World:
    """Update world after hero opens all chests."""
    if len(targets) != 1:
        raise DrollError(f"Exactly 1 target required but {len(targets)} given.")
    if after_monsters and not defeated_monsters(world.dungeon):
        raise DrollError("Monsters must be defeated before opening.")
    howmany = getattr(world.dungeon, targets[0])
    if not howmany:
        raise DrollError(f"At least 1 {targets[0]} required.")
    # Validate via decrements before drawing treasure
    return replace(
        world,
        dungeon=eliminate_dungeon(world.dungeon, targets[0]),
        party=decrement_party(world.party, hero),
        regroup=decrement_regroup(world.regroup, hero),
        treasure=draw_treasure(world.treasure, randrange, count=howmany),
    )


def quaff(
    world: World,
    randrange: RandRange,
    hero: str,
    targets: tuple[str, ...],
    *,
    after_monsters=True,
) -> World:
    """Update world after hero quaffs all available potions.

    Unlike {defeat,open}_{one,all}(...), heroes to revive are arguments."""
    if not targets:
        raise DrollError("At least 1 target required.")
    howmany = getattr(world.dungeon, targets[0])
    if not howmany:
        raise DrollError(f"At least 1 {targets[0]} required.")
    if len(targets) - 1 != howmany:
        raise DrollError(f"Specify exactly {howmany} to revive after 'potion'.")
    if after_monsters and not defeated_monsters(world.dungeon):
        raise DrollError("Monsters must be defeated before quaffing.")
    party = decrement_party(world.party, hero)
    for revived in targets[1:]:
        party = increment_party(party, revived)
    return replace(
        world,
        dungeon=eliminate_dungeon(world.dungeon, targets[0]),
        party=party,
        regroup=decrement_regroup(world.regroup, hero),
    )


def _classify_reroll_targets(
    dungeon_or_party: tuple[str, ...],
    allow_dragon: bool,
) -> tuple[list[str], list[str]]:
    """Classify reroll targets into dungeon and party lists."""
    dungeon_targets = []
    party_targets = []
    for target in dungeon_or_party:
        if not allow_dragon and target == "dragon":
            raise DrollError(f"{target} cannot be re-rolled.")
        if target in _DUNGEON_NAMES:
            dungeon_targets.append(target)
        elif target in _PARTY_NAMES:
            party_targets.append(target)
        else:
            raise DrollError(f"{target} cannot be re-rolled.")
    return dungeon_targets, party_targets


def reroll(
    world: World,
    randrange: RandRange,
    hero: str,
    targets: tuple[str, ...],
    *,
    allow_dragon: bool = False,
) -> World:
    """Update world after hero re-rolls dungeon or party dice."""
    if not targets:
        raise DrollError("At least 1 reroll target required.")

    dungeon_targets, party_targets = _classify_reroll_targets(
        targets, allow_dragon
    )

    # Decrement hero, regroup, and targets BEFORE any dice are rolled to
    # prevent stochastic exploitation: a rolled result cannot be immediately
    # spent.  Failing here also consumes no randomness.
    party = decrement_party(world.party, hero)
    regroup = decrement_regroup(world.regroup, hero)
    for target in party_targets:
        party = decrement_party(party, target)
    dungeon = world.dungeon
    for target in dungeon_targets:
        # No dungeon dice before descending
        dungeon = decrement_dungeon(dungeon or Dungeon(), target)

    if dungeon_targets:
        increased = roll_dungeon(
            dice=len(dungeon_targets), randrange=randrange
        )
        dungeon = Dungeon(
            *map(
                add,
                field_values(dungeon),
                field_values(increased),
            )
        )

    if party_targets:
        increased, _ = roll_party(dice=len(party_targets), randrange=randrange)
        party = Party(
            *map(
                add,
                field_values(party),
                field_values(increased),
            )
        )

    return replace(
        world,
        dungeon=dungeon,
        party=party,
        regroup=regroup,
    )


def distinct_heroes(
    heroes: Sequence[str],
    *,
    wildcard: AbstractSet[str] = frozenset(),
    interchangeable: AbstractSet[str] = frozenset(),
) -> int:
    """How many distinct heroes does the given list represent?

    Wildcards are fungible for any other hero type.
    Interchangeable heroes may substitute for one another.
    """
    n_wildcard = sum(1 for h in heroes if h in wildcard)
    inter = [h for h in heroes if h not in wildcard and h in interchangeable]
    regular = [
        h for h in heroes if h not in wildcard and h not in interchangeable
    ]
    return (
        len(set(regular)) + min(len(inter), len(interchangeable)) + n_wildcard
    )


def defeat_dragon_heroes(
    *heroes,
    disallowed_heroes: AbstractSet[str] = frozenset({"scroll"}),
    required: int = 3,
    wildcard: AbstractSet[str] = frozenset(),
    interchangeable: AbstractSet[str] = frozenset(),
) -> None:
    """Validate sufficiently many distinct heroes to slay a dragon.

    Supports strict distinctness, wildcard heroes (fungible for any other),
    and interchangeable heroes (may substitute for one another).
    Raises DrollError if validation fails.
    """
    hero_set = {*heroes}
    if hero_set & {*disallowed_heroes}:
        raise DrollError(
            f"A {', '.join(sorted(disallowed_heroes))} cannot defeat a dragon."
        )
    if len(heroes) != required:
        raise DrollError(f"Exactly {required} heroes required.")
    n_distinct = distinct_heroes(
        heroes, wildcard=wildcard, interchangeable=interchangeable
    )
    if n_distinct != required:
        raise DrollError(
            f"Exactly {required} distinct heroes required"
            f" but '{', '.join(heroes)}' has only {n_distinct}."
        )


def defeat_dragon(
    world: World,
    randrange: RandRange,
    hero: str,
    targets: tuple[str, ...],
    *,
    hero_validator: Callable[..., None] = defeat_dragon_heroes,
    _min_dragon_count: int = DRAGON_BLOCKING_THRESHOLD,
) -> World:
    """Update world after hero handles a dragon using multiple distinct heroes.

    Additional required heroes are specified within the targets tuple."""
    if not targets:
        raise DrollError("At least 1 target required.")
    # Simple prerequisites for attempting to defeat the dragon
    if world.dungeon.dragon < _min_dragon_count:
        raise DrollError(
            f"At least {_min_dragon_count} dragon dice required to fight."
        )
    if not defeated_monsters(world.dungeon):
        raise DrollError(
            f"Enemy {targets[0]} only comes after all others defeated."
        )

    # Confirm required number of distinct heroes available
    party = decrement_party(world.party, hero)
    regroup = decrement_regroup(world.regroup, hero)
    heroes = [hero]
    for other in targets[1:]:
        party = decrement_party(party, other)
        regroup = decrement_regroup(regroup, other)
        heroes.append(other)
    hero_validator(*heroes)

    # Attempt was successful, so update experience and treasure
    return replace(
        world,
        experience=world.experience + 1,
        party=party,
        dungeon=eliminate_dungeon(world.dungeon, targets[0]),
        regroup=regroup,
        treasure=draw_treasure(world.treasure, randrange),
    )


def bait_dragon(
    world: World,
    randrange: RandRange,
    command: str,
    targets: tuple[str, ...] = (),
    *,
    _enemies: Sequence[str] = ("goblin", "skeleton", "ooze"),
    require_treasure: bool = True,
) -> World:
    """Consume dragon bait to convert all monsters into dragon dice."""
    # Confirm well-formed request optionally containing a target
    if any(t != "dragon" for t in targets):
        raise DrollError(f"Can only {command} dragon dice.")
    if require_treasure:
        world = replace(world, treasure=replace_treasure(world.treasure, command))

    # Compute how many new dragons will be produced and remove sources
    dungeon = world.dungeon
    new_dragons = (
        sum(getattr(dungeon, enemy) for enemy in _enemies)
        if dungeon is not None
        else 0
    )
    if not new_dragons:
        raise DrollError(
            f"At least 1 monster ({', '.join(_enemies)}) required for '{command}'."
        )

    # Zero all enemy sources and increment the number of dragons
    return replace(
        world,
        dungeon=replace(
            dungeon,
            **{enemy: 0 for enemy in _enemies},
            dragon=dungeon.dragon + new_dragons,
        ),
    )


def elixir(
    world: World, randrange: RandRange, command: str, targets: tuple[str, ...] = ()
) -> World:
    """Consume an elixir to add one hero die of any type."""
    if not targets:
        raise DrollError(f"Hero required for {command}.")
    return replace(
        world,
        treasure=replace_treasure(world.treasure, command),
        party=increment_party(world.party, targets[0]),
    )
