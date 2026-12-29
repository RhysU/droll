# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Testing of Game (at least driving with basic commands)."""

import copy
import json
import random
from dataclasses import replace

import pytest

from droll import heroes, struct
from droll.game import Game, GameState, History
from droll.player import Default
from droll.struct import DrollError


def test_game_repr():
    """Game has a meaningful repr showing player, score, delve, and depth."""
    g = Game(random=random.Random(4), player=Default)
    r = repr(g)
    assert r.startswith("Game(")
    assert "player=Default" in r
    assert "score=" in r
    assert "delve=" in r
    assert "depth=" in r


def test_reroll_dungeon_dice():
    """Test rerolling dungeon dice using a scroll."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()  # Start delve
    # Set up dungeon with goblin and party with scroll
    g._world = replace(
        g._world,
        depth=1,
        party=replace(g._world.party, scroll=1),
        dungeon=struct.Dungeon(goblin=2),
    )
    pre_scroll = g._world.party.scroll
    g.reroll("goblin")
    # Scroll consumed, dungeon rerolled
    assert g._world.party.scroll == pre_scroll - 1


def test_reroll_portion():
    """Test rerolling potion using a scroll."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()  # Start delve
    # Set up dungeon with goblin and party with scroll
    g._world = replace(
        g._world,
        depth=1,
        party=replace(g._world.party, scroll=1),
        dungeon=struct.Dungeon(potion=2),
    )
    pre_scroll = g._world.party.scroll
    g.reroll("potion")
    # Scroll consumed, dungeon rerolled
    assert g._world.party.scroll == pre_scroll - 1


def test_reroll_multiple_targets():
    """Test rerolling multiple dungeon dice."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        depth=1,
        party=replace(g._world.party, scroll=1),
        dungeon=struct.Dungeon(goblin=1, skeleton=1),
    )
    g.reroll("goblin", "skeleton")
    assert g._world.party.scroll == 0


def test_apply_portal_directly_fails():
    """Test that using portal directly gives helpful error."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        treasure=replace(
            g._world.treasure, own=replace(g._world.treasure.own, portal=1)
        ),
    )
    with pytest.raises(DrollError):
        g.apply("portal")


def test_apply_ring_directly_fails():
    """Test that using ring directly gives helpful error."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        treasure=replace(
            g._world.treasure, own=replace(g._world.treasure.own, ring=1)
        ),
    )
    with pytest.raises(DrollError):
        g.apply("ring")


def test_retreat():
    """Game.retreat() retreats from dungeon and starts next delve."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    # Place a monster so retreat is valid (can't retreat from cleared dungeon)
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1))
    result = g.retreat()
    assert result == GameState.PLAY
    # After retreat, a new delve should have started
    assert g._world.depth == 0
    assert g._world.party is not None


def test_completenames():
    """completenames returns contextual completions."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()

    # With monsters: retreat is possible, retire is not
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1))
    names = g.completenames(text="", head=[], tail=[])
    assert "ability" in names
    assert "retreat" in names
    assert "retire" not in names
    # Hero-related completions appear (dungeon not exhausted)
    assert any(
        n not in ("ability", "descend", "retire", "retreat") for n in names
    )

    # With cleared dungeon: retire is possible
    g._world = replace(g._world, dungeon=struct.Dungeon())
    names = g.completenames(text="", head=[], tail=[])
    assert "retire" in names


def test_completedefault():
    """completedefault delegates to player.complete."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        dungeon=struct.Dungeon(goblin=1),
        party=struct.Party(fighter=1),
    )
    results = g.completedefault(text="fi", head=[], tail=[])
    assert "fighter" in results


def test_score_deltas_retire_cleared():
    """score_deltas returns +depth for retire with cleared dungeon."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon())
    deltas = g.score_deltas()
    assert "retire" in deltas
    assert deltas["retire"] == g._world.depth


def test_score_deltas_retreat_with_monsters():
    """score_deltas returns 0 for retreat with monsters present."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1))
    deltas = g.score_deltas()
    assert "retreat" in deltas
    assert deltas["retreat"] == 0


def test_score_deltas_retire_consumes_portal():
    """score_deltas accounts for portal consumption when monsters remain."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        depth=1,
        dungeon=struct.Dungeon(goblin=1),
        treasure=replace(
            g._world.treasure, own=replace(g._world.treasure.own, portal=1)
        ),
    )
    deltas = g.score_deltas()
    assert "retire" in deltas
    # depth 1 XP gained, but portal worth 2 is consumed: net -1
    assert deltas["retire"] == -1


def test_score_deltas_retire_nonzero():
    """Retire at depth 5 with cleared dungeon earns +5."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(g._world, depth=5, dungeon=struct.Dungeon())
    deltas = g.score_deltas()
    assert deltas["retire"] == 5


def test_score_deltas_retreat_nonzero():
    """Retreat with a portal earns depth XP minus portal cost."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(
        g._world,
        depth=5,
        dungeon=struct.Dungeon(goblin=1),
        treasure=replace(
            g._world.treasure, own=replace(g._world.treasure.own, portal=1)
        ),
    )
    deltas = g.score_deltas()
    # depth 5 XP gained, portal worth 2 consumed: net +3
    assert deltas["retreat"] == 3


def test_next_delve_returns_stop_after_three():
    """Game returns STOP when no more delves remain."""
    g = Game(random=random.Random(4), player=Default)
    # Play through 3 delves by retiring from each
    for _ in range(2):
        g.descend()
        g._world = replace(g._world, dungeon=struct.Dungeon())
        result = g.retire()
        assert result == GameState.PLAY
    # Third delve: retire should trigger STOP
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon())
    result = g.retire()
    assert result == GameState.STOP


def test_history_retains_change():
    """History retains a changed game sharing random state."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    before = copy.copy(g)
    g.apply("fighter", "goblin")
    h = History()
    h.record(before, g)
    assert h.undoable
    assert h.undo() == before
    assert not h.undoable


def test_history_ignores_no_change():
    """History ignores an unchanged game."""
    g = Game(random=random.Random(4), player=Default)
    h = History()
    h.record(copy.copy(g), g)
    assert not h.undoable


def test_history_forgets_randomness():
    """History forgets everything once randomness is consumed."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    h = History()
    before = copy.copy(g)
    g.apply("fighter", "goblin")
    h.record(before, g)
    before = copy.copy(g)
    g.descend()
    h.record(before, g)
    assert not h.undoable


def test_history_undo_empty():
    """History refuses to undo nothing."""
    with pytest.raises(DrollError):
        History().undo()


def test_history_moves():
    """Moves count changes net of undos, ignoring no-ops and failures."""
    g = Game(random=random.Random(4), player=Default)
    h = History()

    def play(command, *args):
        """Run a Game command, recording it in History."""
        before = copy.copy(g)
        getattr(g, command)(*args)
        h.record(before, g)

    # Unchanged games and failed undos do not count
    h.record(copy.copy(g), g)
    assert h.moves == 0
    with pytest.raises(DrollError):
        h.undo()
    assert h.moves == 0

    # Changes count whether or not randomness is consumed
    play("descend")
    assert h.moves == 1
    play("apply", "fighter", "goblin")  # Seed 4 depth 1 has a goblin
    assert h.moves == 2

    # Each successful undo decrements
    g = h.undo()
    assert h.moves == 1
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1, ooze=1))
    play("apply", "fighter", "goblin")
    play("apply", "cleric", "ooze")
    assert h.moves == 3
    g = h.undo()
    g = h.undo()
    assert h.moves == 1
    with pytest.raises(DrollError):
        h.undo()
    assert h.moves == 1


def test_failed_chest_consumes_no_randomness():
    """Failed chest command leaves random state unchanged."""
    g = Game(random=random.Random(4))
    g.descend()
    g._world = replace(
        g._world, dungeon=struct.Dungeon(chest=1), party=struct.Party(thief=1)
    )
    before = g.randstate()
    with pytest.raises(DrollError):
        g.apply("fighter", "chest")
    assert g.randstate() == before


_PLAYERS = [
    getattr(heroes, name) for name in heroes.__all__ if name != "AVAILABLE"
]
_NOUNS = (
    *struct.field_names(struct.Party),
    *struct.field_names(struct.Artifacts),
    "ability",
    "bait",
    "elixir",
    "reroll",
)
_TARGETS = (
    *struct.field_names(struct.Party),
    *struct.field_names(struct.Dungeon),
    *struct.field_names(struct.Artifacts),
)


def _random_world(w: struct.World, rng: random.Random) -> struct.World:
    """Scatter 0, 1, or 2 of every die and owned treasure across w."""
    def counts(cls):
        return cls(*(rng.randrange(3) for _ in struct.field_names(cls)))

    return replace(
        w,
        depth=1,
        ability=rng.random() < 0.5,
        dungeon=counts(struct.Dungeon),
        party=counts(struct.Party),
        treasure=replace(w.treasure, own=counts(struct.Artifacts)),
    )


@pytest.mark.parametrize("player", _PLAYERS, ids=lambda p: p.name)
def test_failed_commands_consume_no_randomness(player):
    """Every failing command leaves random state unchanged."""
    rng = random.Random(233)
    g = Game(player=player, random=random.Random(233))
    for _ in range(2000):
        g._world = _random_world(g.world, rng)
        command = [rng.choice(_NOUNS)]
        command += rng.choices(_TARGETS, k=rng.randrange(4))
        before = g.randstate()
        try:
            g.apply(*command)
        except DrollError:
            assert g.randstate() == before, command


def _json(data: dict) -> dict:
    """Round trip data through JSON text."""
    return json.loads(json.dumps(data))


@pytest.mark.parametrize("player", _PLAYERS, ids=lambda p: p.name)
def test_game_round_trip_before_descend(player):
    """Restored games keep the state every game starts in."""
    g = Game(player=player, random=random.Random(231))
    restored = Game.from_dict(_json(g.to_dict()))
    assert restored == g
    w = restored.world
    assert (w.delve, w.depth, w.dungeon) == (1, 0, None)
    assert w.ability is True  # Equality alone accepts 1


@pytest.mark.parametrize("player", _PLAYERS, ids=lambda p: p.name)
def test_game_round_trip_after_descend(player):
    """Restored games compare equal once a dungeon is rolled."""
    g = Game(player=player, random=random.Random(231))
    g.descend()
    assert Game.from_dict(_json(g.to_dict())) == g


@pytest.mark.parametrize("name", ["Default", "Nobody"])
def test_game_to_dict_unknown_player(name):
    """Only players restorable by name serialize."""
    g = Game(player=Default)
    g._player = replace(Default, name=name)
    with pytest.raises(ValueError):
        g.to_dict()


@pytest.mark.parametrize("name", ["AVAILABLE", "crusader"])
def test_game_from_dict_unknown_player(name):
    """Only heroes attributes holding a Player restore."""
    data = Game(player=Default).to_dict()
    data["player"] = name
    with pytest.raises(TypeError):
        Game.from_dict(data)


def test_history_round_trip():
    """Restored history undoes to equal games with equal moves."""
    g = Game(random=random.Random(4), player=Default)
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1, ooze=1))
    h = History()
    for hero, target in (("fighter", "goblin"), ("cleric", "ooze")):
        before = copy.copy(g)
        g.apply(hero, target)
        h.record(before, g)
    restored = History.from_dict(_json(h.to_dict()))
    assert restored.moves == h.moves == 2
    assert restored.undo() == h.undo()
    assert restored.undo() == h.undo()
    assert not restored.undoable


def test_feasible_checks_complete_commands_without_changing_game():
    """Check full, partial, and invalid actions against a copy of the game."""
    g = Game(random=random.Random(4), player=Default)
    before = copy.copy(g)
    assert g.feasible("descend")
    assert not g.feasible()
    assert not g.feasible("descend", "goblin")
    assert not g.feasible("unknown")
    assert not g.feasible("fighter")
    assert g == before
    g.descend()
    g._world = replace(
        g._world,
        dungeon=struct.Dungeon(goblin=1, skeleton=1),
        party=struct.Party(fighter=1, scroll=1),
    )
    before = copy.copy(g)
    for tokens, expected in (
        (("fighter", "goblin"), True),
        (("fighter", "unknown"), False),
        (("reroll", "goblin", "skeleton"), True),
        (("reroll", "goblin", "unknown"), False),
        (("retire",), False),
        (("retreat",), True),
        (("retreat", "goblin"), False),
    ):
        assert g.feasible(*tokens) is expected
        assert g == before


def test_feasible_ability_with_required_argument():
    """A hero's incomplete ability is rejected, but a valid target works."""
    g = Game(random=random.Random(4), player=heroes.Enchantress)
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon(goblin=1))
    before = copy.copy(g)
    assert not g.feasible("ability")
    assert g.feasible("ability", "goblin")
    assert not g.feasible("ability", "goblin", "goblin")
    assert g == before
    g.ability("goblin")
    assert not g.feasible("ability", "goblin")


def test_feasible_terminal_retire():
    """A successful action ending the game is still feasible."""
    g = Game(random=random.Random(4), player=Default)
    for _ in range(2):
        g.descend()
        g._world = replace(g._world, dungeon=struct.Dungeon())
        assert g.retire() == GameState.PLAY
    g.descend()
    g._world = replace(g._world, dungeon=struct.Dungeon())
    before = copy.copy(g)
    assert g.feasible("retire")
    assert not g.feasible("retire", "goblin")
    assert g == before
    assert g.retire() == GameState.STOP
