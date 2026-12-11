# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Type definitions, generally of the struct-like variety."""

from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import Any

__all__ = (
    "Command",
    "Advance",
    "Artifacts",
    "DrollError",
    "Dungeon",
    "Party",
    "Player",
    "RandRange",
    "Regroup",
    "Roll",
    "RollDungeon",
    "RollParty",
    "Treasure",
    "World",
    "brief",
    "field_items",
    "field_names",
    "field_values",
)


class DrollError(Exception):
    """Indicates attempts to take impossible actions."""


def field_names(cls_or_instance: Any) -> tuple[str, ...]:
    """Return field names for a dataclass or instance thereof."""
    return tuple(f.name for f in fields(cls_or_instance))


def field_values(instance: Any) -> tuple[Any, ...]:
    """Return field values for a dataclass instance."""
    return tuple(getattr(instance, f.name) for f in fields(instance))


def field_items(
    instance: Any,
) -> tuple[tuple[str, Any], ...]:
    """Return (name, value) pairs for a dataclass instance."""
    return tuple((f.name, getattr(instance, f.name)) for f in fields(instance))


RandRange = Callable[[int, int], int]

Command = Callable[["World", RandRange, str, tuple[str, ...]], "World"]


@dataclass(frozen=True, slots=True)
class Dungeon:
    goblin: int | Command = 0
    skeleton: int | Command = 0
    ooze: int | Command = 0
    chest: int | Command = 0
    potion: int | Command = 0
    dragon: int | Command = 0


RollDungeon = Callable[[int, RandRange], Dungeon]


@dataclass(frozen=True, slots=True)
class Party:
    fighter: int | Command | str | None = 0
    cleric: int | Command | str | None = 0
    mage: int | Command | str | None = 0
    thief: int | Command | str | None = 0
    champion: int | Command | str | None = 0
    scroll: int | Command | str | None = 0


# Bookkeeping for operations performed during the regroup phase
@dataclass(frozen=True, slots=True)
class Regroup:
    discard: Party = Party()  # Discard N party dice in regroup phase


RollParty = Callable[[int, RandRange], tuple[Party, Regroup]]


@dataclass(frozen=True, slots=True)
class Roll:
    dungeon: RollDungeon
    party: RollParty


@dataclass(frozen=True, slots=True)
class Artifacts:
    sword: int = 0
    talisman: int = 0
    sceptre: int = 0
    tools: int = 0
    scroll: int = 0
    elixir: int = 0
    bait: int = 0
    portal: int = 0
    ring: int = 0
    scale: int = 0


@dataclass(frozen=True, slots=True)
class Treasure:
    own: Artifacts = Artifacts()
    box: Artifacts = Artifacts()


@dataclass(frozen=True, slots=True)
class World:
    delve: int = 0
    depth: int = 0
    experience: int = 0
    dungeon: Dungeon | None = None
    party: Party = Party()
    ability: bool = False
    regroup: Regroup = Regroup()
    treasure: Treasure = Treasure()


@dataclass(frozen=True, slots=True)
class Player:
    name: str
    ability: Command
    advance: "Advance"
    bait: Command
    elixir: Command
    roll: Roll
    artifacts: Party
    party: Party
    specialty: str = ""  # Example commands where party differs


Advance = Callable[[World], Player]


def brief(o: Any) -> str:
    """A __str__(...) variant suppressing False fields within dataclasses."""
    try:
        names = field_names(o)
        values = field_values(o)
    except TypeError:
        return str(o)

    keyvalues = []
    for field, value in zip(names, values):
        if value:
            keyvalues.append(f"{field}={brief(value)}")
    return f"({', '.join(keyvalues)})"
