# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Testing of the shell (at least driving with basic commands)."""

import io
import random
import typing
from dataclasses import replace
from unittest.mock import patch

import pytest

from droll import heroes, struct
from droll.display import DisplayMode
from droll.game import Game
from droll.help import help_text
from droll.player import Default
from droll.shell import Shell
from droll.struct import DrollError


def _mechanical_shell(game: Game) -> Shell:
    return Shell(game, display_mode=DisplayMode.MECHANICAL)


def test_precmd_emits_reset_when_color_enabled():
    with patch("sys.stdout.isatty", return_value=True):
        s = Shell(Game(), display_mode=DisplayMode.CURRENT)
    s.preloop()
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        result = s.precmd("fighter goblin")
    assert result == "fighter goblin"
    assert fake_out.getvalue() == s._reset


def test_precmd_emits_nothing_when_color_disabled():
    s = _mechanical_shell(Game())
    s.preloop()
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        result = s.precmd("fighter goblin")
    assert result == "fighter goblin"
    assert fake_out.getvalue() == ""


def test_shell_EOF():
    """Confirm providing EOF exits cmdloop(...)."""
    s = _mechanical_shell(Game())
    assert not s.cmdqueue
    s.cmdqueue.append("EOF")
    s.cmdloop()
    assert s.prompt == "Default  0> "
    assert s.lastcmd == ""


def test_postcmd_stop_prints_summary():
    """Confirm postcmd prints summary when game ends naturally."""
    from droll.game import GameState

    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.postcmd(stop=GameState.STOP, line="retire")
    output = fake_out.getvalue()
    assert "delve=" in output


def test_shell_reroll():
    """Confirm reroll command forwards to game."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    # Depth 1 with seed 4 has a single goblin; reroll it
    s.onecmd("reroll goblin")


def test_shell_retreat():
    """Confirm retreat command forwards to game."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    # Need a monster present so retreat is valid
    s._game._world = replace(s._game._world, dungeon=struct.Dungeon(goblin=1))
    s.onecmd("retreat")


def test_shell_help():
    """Confirm help invocations do not throw exceptions."""
    s = _mechanical_shell(Game())
    s.help_ability()
    s.help_bait()
    s.help_champion()
    s.help_chest()
    s.help_cleric()
    s.help_dragon()
    s.help_elixir()
    s.help_fighter()
    s.help_goblin()
    s.help_mage()
    s.help_ooze()
    s.help_potion()
    s.help_ring()
    s.help_sceptre()
    s.help_scale()
    s.help_scroll()
    s.help_skeleton()
    s.help_sword()
    s.help_talisman()
    s.help_thief()
    s.help_tools()
    s.help_score()
    s.help_treasure()


_HELP_COMPLETIONS = [
    "ability", "bait", "champion", "chest", "cleric", "descend", "dragon",
    "elixir", "fighter", "goblin", "mage", "ooze", "portal", "potion",
    "reroll", "retire", "retreat", "ring", "scale", "sceptre", "score",
    "scroll", "skeleton", "sword", "talisman", "thief", "tools", "treasure",
    "undo",
]


@pytest.mark.parametrize("descend", [False, True])
def test_shell_complete_help(descend):
    """Confirm 'help <Tab>' offers every topic regardless of game state."""
    s = _mechanical_shell(Game(random=random.Random(4)))
    s.preloop()
    if descend:
        s.onecmd("descend")
    assert s.complete_help("", "help ", 5, 5) == [
        x + " " for x in _HELP_COMPLETIONS
    ]
    assert s.complete_help("sc", "help sc", 5, 7) == [
        "scale ", "sceptre ", "score ", "scroll "
    ]


@pytest.mark.parametrize("name", heroes.AVAILABLE)
def test_help_text_is_silent_and_matches_shell(name, capsys):
    game = Game(player=heroes.AVAILABLE[name])
    shell = _mechanical_shell(game)
    for method in vars(Shell):
        if method.startswith("help_"):
            text = help_text(method.removeprefix("help_"), game)
            assert capsys.readouterr().out == ""
            getattr(shell, method)()
            assert capsys.readouterr().out == text + "\n"


def test_unknown_help_topic():
    with pytest.raises(KeyError):
        help_text("unknown", Game())


@pytest.mark.parametrize("topic", _HELP_COMPLETIONS)
def test_shell_complete_help_answers(topic):
    """Confirm every completed topic has help."""
    s = _mechanical_shell(Game())
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.stdout = fake_out
        s.onecmd(f"help {topic}")
    assert fake_out.getvalue().strip()
    assert "No help" not in fake_out.getvalue()


@pytest.mark.parametrize("topic", struct.field_names(struct.Dungeon))
def test_shell_help_dungeon(topic):
    """Confirm dungeon help defers to hero-specific rules."""
    s = _mechanical_shell(Game())
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.onecmd(f"help {topic}")
    assert s.doc_hero_rules in fake_out.getvalue()


@pytest.mark.parametrize("topic", struct.field_names(struct.Party))
def test_shell_help_party_aligned(topic):
    """Confirm party help aligns every example comment."""
    s = _mechanical_shell(Game())
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.onecmd(f"help {topic}")
    lines = fake_out.getvalue().splitlines()
    assert len({x.index("#") for x in lines if "#" in x}) == 1


# Strategy for testing, further below, will turn docstrings into assertions
def parse_summary_command(text) -> typing.Iterable[tuple[str, str]]:
    """Parse input like the following into (summary, command) tuples:

    (delve=1, hello
    (droll  0) cleric goblin

    (delve=1, world
    (droll  6) descend
    """
    summaries, commands = [], []
    for line in (x.strip() for x in text.splitlines()):
        if line.startswith("(delve="):
            summaries.append(line)
        elif line.startswith("("):  # For example, "(Bard  6) descend"
            command = line[line.index(") ") + 2 :]
            commands.append(command)
    return zip(summaries, commands)


def test_undo():
    """Based upon test_simple(...), verify undo behaving as expected."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))

    # Supplies a private flag so that DrollErrors percolate to this level
    def onecmd(line):
        """Execute shell command with errors raised instead of printed."""
        s.onecmd(line, raises=True)

    s.preloop()

    # (delve=1, party=(fighter=1, cleric=2, mage=1, thief=2, scroll=1), ...)
    with pytest.raises(DrollError):
        onecmd("undo")
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("descend")

    # (delve=1, depth=1, dungeon=(goblin=1),
    #  party=(fighter=1, cleric=2, mage=1, thief=2, scroll=1), ...)
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("fighter goblin")
    onecmd("undo")
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("cleric goblin")
    onecmd("undo")
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("mage goblin")
    onecmd("descend")

    # (delve=1, depth=2, dungeon=(goblin=2), ...)
    assert s._game._world.dungeon.goblin == 2
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("thief goblin")
    onecmd("fighter goblin")
    onecmd("undo")
    onecmd("undo")
    onecmd("fighter goblin")
    onecmd("descend")

    # (delve=1, depth=3, dungeon=(ooze=1, chest=1, potion=1), ...)
    assert s._game._world.dungeon.ooze == 1
    assert s._game._world.dungeon.chest == 1
    assert s._game._world.dungeon.potion == 1
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("cleric ooze")
    onecmd("undo")
    onecmd("cleric ooze")
    onecmd("thief chest")
    with pytest.raises(DrollError):
        onecmd("undo")
    onecmd("scroll potion champion")
    onecmd("undo")
    onecmd("scroll potion thief")
    onecmd("descend")


@pytest.mark.parametrize("line", ["undo", "undo ", " undo"])
def test_undo_whitespace(line):
    """Confirm undo ignores surrounding whitespace, as tab completion adds."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    s.onecmd("fighter goblin")
    s.onecmd(line)
    assert s._history.moves == 1
    assert not s._history.undoable


@pytest.mark.parametrize("line", ["help", "undo", "bogus", "descend now"])
def test_moves_unchanged(line):
    """Confirm help and failing commands leave moves unchanged."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    s.onecmd(line)
    assert s._history.moves == 1


def test_undo_after_failed_chest():
    """Undo after a failed chest command keeps random state."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend", raises=True)
    s._game._world = replace(
        s._game._world,
        dungeon=struct.Dungeon(goblin=1, chest=1),
        party=struct.Party(fighter=1, thief=1),
    )
    s.onecmd("fighter goblin", raises=True)
    with pytest.raises(DrollError):
        s.onecmd("fighter chest", raises=True)
    randstate = s._game.randstate()
    s.onecmd("undo", raises=True)
    assert s._game.randstate() == randstate
    assert s._game.world.dungeon.goblin == 1


def test_undo_in_available_commands():
    """Verify undo appears only when undo stack is not empty."""
    s = _mechanical_shell(Game(random=random.Random(42), player=Default))
    s.preloop()

    # Initially, undo stack is empty, so "undo" should not be available
    available = s._available_commands()
    assert "undo" not in available

    # Execute undoable command (ability doesn't change random state)
    s.onecmd("ability")

    # Now undo stack has one item, so "undo" should be available
    available = s._available_commands()
    assert "undo" in available

    # Execute undo to restore previous state
    s.onecmd("undo")

    # Undo stack is empty again, so "undo" should not be available
    available = s._available_commands()
    assert "undo" not in available


def test_retire():
    """Shell.do_retire exercises the retire command path."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    # Seed 4 at depth 1 produces goblin=1; defeat it
    s.onecmd("fighter goblin")
    # Dungeon cleared: retire covers shell.py do_retire
    s.onecmd("retire")


def test_quaff_wrong_revive_count_prints_error():
    """Quaffing with wrong revive count prints DrollError via onecmd."""
    s = _mechanical_shell(Game(random=random.Random(4), player=Default))
    s.preloop()
    s.onecmd("descend")
    # Replace dungeon with a single potion and no monsters
    s._game._world = replace(
        s._game._world,
        dungeon=struct.Dungeon(potion=1),
    )
    # Quaff 1 potion providing 0 revive targets:
    # - regular.py quaff raises "Specify exactly 1 to revive after 'potion'."
    # - onecmd catches and prints the DrollError
    s.onecmd("fighter potion")


@pytest.mark.parametrize(
    "name, shown", [("Knight", False), ("Spellsword", True)]
)
def test_shell_help_ability_specialty(name, shown):
    """Confirm 'help ability' shows a specialty only when present."""
    s = _mechanical_shell(Game(player=heroes.AVAILABLE[name]))
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.help_ability()
    assert fake_out.getvalue().startswith(f"── {name} ")
    assert "\n        ability\n" in fake_out.getvalue()
    assert ("For this hero:" in fake_out.getvalue()) == shown


def test_shell_banner_once_per_delve():
    """Confirm one banner per delve and one pointer to help ability."""
    crusader = heroes.AVAILABLE["Crusader"]
    s = Shell(Game(random=random.Random(1), player=crusader))
    with patch("sys.stdout", new_callable=io.StringIO) as fake_out:
        s.preloop()
        for line in ("help", "ability", "undo", "descend", "retire"):
            s.postcmd(s.onecmd(line), line)
    output = fake_out.getvalue()
    assert output.count("── Crusader") == 2
    assert output.count("Try: help ability") == 1
