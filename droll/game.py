# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Tracks details associated with a playable game."""

import copy
import dataclasses
import enum
import inspect
from collections.abc import Sequence
from random import Random

from . import dungeon, heroes, player, struct, world
from .struct import DrollError

__all__ = (
    "Game",
    "GameState",
    "History",
)


class GameState(enum.Enum):
    """Game should STOP or one can still PLAY?"""

    STOP = 0
    PLAY = 1


class Game:
    """Tracks all state associated with a programmatically driven game."""

    def __init__(
        self,
        player: struct.Player = player.Default,
        random: Random | None = None,
    ) -> None:
        """Initialize a new game with the given player and RNG."""
        self._player = player
        self._random = Random() if random is None else copy.copy(random)
        self._world = world.new_world()
        if self._next_delve() != GameState.PLAY:
            raise RuntimeError("Unexpected GameState during constructor()")

    def __eq__(self, other) -> bool:
        """Is other equivalent to self?"""
        return (
            isinstance(other, Game)
            and self._player == other._player
            and self._world == other._world
            and self._random.getstate() == other._random.getstate()
        )

    def __copy__(self):
        """Shallow copy sharing frozen fields, copying random state."""
        new = object.__new__(type(self))
        new._player = self._player  # Frozen dataclass, safe to share
        new._world = self._world  # Frozen dataclass, safe to share
        new._random = copy.copy(self._random)  # Mutable, needs state copy
        return new

    def __repr__(self) -> str:
        """Provide a meaningful representation of the game state."""
        return (
            f"Game(player={self._player.name}"
            f", score={self.score}"
            f", delve={self._world.delve}"
            f", depth={self._world.depth})"
        )

    def to_dict(self) -> dict:
        """JSON-compatible data restorable by from_dict(...)."""
        if getattr(heroes, self._player.name, None) is not self._player:
            raise ValueError(f"Unknown player '{self._player.name}'.")
        version, internal, gauss = self._random.getstate()
        return {
            "player": self._player.name,
            "world": dataclasses.asdict(self._world),
            "random": [version, list(internal), gauss],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Game":
        """Restore a Game from to_dict(...) data."""
        player = getattr(heroes, data["player"])
        if not isinstance(player, struct.Player):
            raise TypeError(f"'{data['player']}' names no player.")
        new = object.__new__(cls)
        new._player = player
        new._world = _world_from_dict(data["world"])
        version, internal, gauss = data["random"]
        new._random = Random()
        new._random.setstate((version, tuple(internal), gauss))
        return new

    def randstate(self) -> tuple:
        """The current random state for comparison."""
        return self._random.getstate()

    def _next_delve(self) -> GameState:
        """Either start next delve or complete this game."""
        try:
            # Record any world updates
            self._world = world.delve(
                self._world, self._player.roll.party, self._random.randrange
            )
            # Permit the player to advance to higher abilities
            self._player = self._player.advance(self._world)
            return GameState.PLAY
        except DrollError:
            return GameState.STOP

    @property
    def player_name(self) -> str:
        """The name of the current player/hero."""
        return self._player.name

    @property
    def ability_doc(self) -> str:
        """The docstring of the current player's ability."""
        return inspect.cleandoc(self._player.ability.__doc__)

    @property
    def specialty(self) -> str:
        """Example commands where the current player's party differs."""
        return self._player.specialty

    @property
    def bait_doc(self) -> str:
        """The docstring of the current player's bait action."""
        return self._player.bait.__doc__

    @property
    def elixir_doc(self) -> str:
        """The docstring of the current player's elixir action."""
        return self._player.elixir.__doc__

    @property
    def world(self) -> struct.World:
        """The current world state (read-only frozen dataclass)."""
        return self._world

    @property
    def summary(self) -> str:
        """Brief, string description of the world."""
        return struct.brief(self._world)

    @property
    def score(self) -> int:
        """The current score for the world."""
        return world.score(self._world)

    def ability(self, *args: str) -> GameState:
        """Invoke the player's ability."""
        self._world = player.apply(
            self._player, self._world, self._random.randrange, "ability", *args
        )
        return GameState.PLAY

    def apply(self, *args: str) -> GameState:
        """Apply some named hero or treasure to some collection of nouns."""
        self._world = player.apply(
            self._player, self._world, self._random.randrange, *args
        )
        return GameState.PLAY

    def descend(self) -> GameState:
        """Enter the dungeon at the start of a delve or go one depth deeper."""
        self._world = world.descend(
            self._world, self._player.roll.dungeon, self._random.randrange
        )
        return GameState.PLAY

    def reroll(self, *args: str) -> GameState:
        """Reroll any number of party or dungeon dice by consuming a scroll."""
        # Reroll implemented in player.apply(...) because close to apply(...)
        # except for fact that it does not name a hero die as initial token.
        self._world = player.apply(
            self._player, self._world, self._random.randrange, "reroll", *args
        )
        return GameState.PLAY

    def retire(self) -> GameState:
        """Retire from the dungeon after clearing all monsters.

        Earns experience equal to the current depth.
        Automatically starts a new delve or ends game, as suitable."""
        self._world = world.retire(self._world)
        return self._next_delve()

    def retreat(self) -> GameState:
        """Retreat from the dungeon while monsters remain.

        Automatically starts a new delve or ends game, as suitable."""
        self._world = world.retreat(self._world)
        return self._next_delve()

    def score_deltas(self) -> dict[str, int]:
        """Hypothetical score deltas for retire and retreat."""
        current = self.score
        deltas = {}
        for name, action in (("retire", world.retire), ("retreat", world.retreat)):
            try:
                deltas[name] = world.score(action(self._world)) - current
            except DrollError:
                pass
        return deltas

    def feasible(self, *tokens: str) -> bool:
        """Whether a complete game command succeeds without changing this game.

        Tokens use the same command names and arguments as the shell's game
        actions, not shell-only commands such as undo or help. Check on a
        copy so neither the world nor the random state can be advanced.
        """
        if not tokens:
            return False
        command, *args = tokens
        trial = copy.copy(self)
        try:
            if command in {"descend", "retire", "retreat"}:
                if args:
                    return False
                actions = {
                    "descend": trial.descend,
                    "retire": trial.retire,
                    "retreat": trial.retreat,
                }
                actions[command]()
            elif command == "ability":
                trial.ability(*args)
            elif command == "reroll":
                trial.reroll(*args)
            else:
                trial.apply(*tokens)
        except DrollError:
            return False
        return True

    def _possible_world_actions(self) -> list[str]:
        """Determine which world-level actions can currently succeed."""
        return [
            command
            for command in ("ability", "descend", "retire", "retreat")
            if (command != "ability" or self._world.ability)
            and self.feasible(command)
        ]

    def completenames(
        self,
        text: str,
        head: Sequence[str],
        tail: Sequence[str],
    ) -> Sequence[str]:
        """Complete possible command names based upon context."""
        results = [
            x for x in self._possible_world_actions() if x.startswith(text)
        ]
        if not dungeon.finished_dungeon(self._world.dungeon):
            results += self.completedefault(text, head, tail)
        return results

    def completedefault(
        self,
        text: str,
        head: Sequence[str],
        tail: Sequence[str],
    ) -> Sequence[str]:
        """Complete loosely based upon available heroes/treasures/dungeon."""
        return player.complete(
            world=self._world,
            tokens=head + tail,
            text=text,
            position=len(head),
        )


def _world_from_dict(data: dict) -> struct.World:
    """Invert dataclasses.asdict(...) for a World."""
    dungeon, treasure = data["dungeon"], data["treasure"]
    return struct.World(
        **{
            **data,
            "dungeon": None if dungeon is None else struct.Dungeon(**dungeon),
            "party": struct.Party(**data["party"]),
            "regroup": struct.Regroup(
                discard=struct.Party(**data["regroup"]["discard"])
            ),
            "treasure": struct.Treasure(
                own=struct.Artifacts(**treasure["own"]),
                box=struct.Artifacts(**treasure["box"]),
            ),
        }
    )


class History:
    """Prior games restorable without re-rolling or re-drawing."""

    def __init__(self) -> None:
        """Begin with no moves and nothing to undo."""
        self._games = []
        self.moves = 0  # Changing commands net of undos

    def to_dict(self) -> dict:
        """JSON-compatible data restorable by from_dict(...)."""
        return {
            "moves": self.moves,
            "games": [g.to_dict() for g in self._games],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "History":
        """Restore a History from to_dict(...) data."""
        new = cls()
        new.moves = data["moves"]
        new._games = [Game.from_dict(g) for g in data["games"]]
        return new

    @property
    def undoable(self) -> bool:
        """Is any prior game restorable?"""
        return bool(self._games)

    def record(self, before: Game, after: Game) -> None:
        """Remember before, forgetting all once randomness is consumed."""
        # Okay would be 'Oh! I should have used a fighter on the goblin!'
        # Not okay would be undoing a 'descend' to roll a different dungeon.
        if before == after:
            return
        self.moves += 1
        if before.randstate() != after.randstate():
            self._games.clear()
        else:
            self._games.append(before)

    def undo(self) -> Game:
        """Most recent prior game."""
        if not self._games:
            raise DrollError("Cannot undo any prior command(s).")
        self.moves -= 1
        return self._games.pop()
