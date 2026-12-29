# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""A REPL permitting playing a Game via a tab-completion shell."""

import cmd
import copy
import functools
import sys

from . import display, struct
from .game import Game, GameState, History
from .help import HERO_RULES, banner, help_text
from .struct import DrollError

__all__ = ("Shell",)


class Shell(cmd.Cmd):
    """REPL permitting playing a Game via tab-completion shell."""

    def __init__(
        self,
        game: Game,
        *,
        display_mode: display.DisplayMode = display.DisplayMode.CURRENT,
    ) -> None:
        """Initialize the shell with a game instance and display mode."""
        super().__init__()
        assert game is not None
        self._game = game
        self._history = History()
        self._banner_delve = 0  # Delve whose banner was last printed
        self._display_mode = display_mode
        _color = (
            display_mode == display.DisplayMode.CURRENT and sys.stdout.isatty()
        )
        self._absent = "\033[90m" if _color else ""
        self._command = "\033[96m" if _color else ""
        self._dragon = "\033[31m" if _color else ""
        self._error = "\033[91m" if _color else ""
        self._help = "\033[93m" if _color else ""
        self._chest = "\033[33m" if _color else ""
        self._potion = "\033[36m" if _color else ""
        self._monster = "\033[91m" if _color else ""
        self._prompt_color = "\033[92m" if _color else ""
        self._reset = "\033[0m" if _color else ""

    def precmd(self, line: str) -> str:
        """Reset terminal color after user input."""
        print(self._reset, end="")
        return line

    def preloop(self) -> None:
        """Prepare a new game and start the first delve."""
        self.postcmd(stop=False, line="")  # Prints initial world state

    def _postcmd_current(self, stop, line) -> None:
        """Display state using the compact summary format."""
        self.prompt = (
            f"{self._prompt_color}{self._history.moves:02d}"
            f" {self._game.player_name}> {self._reset}"
        )
        print()
        # Name the hero each delve, pointing once to 'help ability'
        delve = self._game.world.delve
        if line != "EOF" and not stop and delve != self._banner_delve:
            self._banner_delve = delve
            rule = banner(self._game.player_name)
            print(f"{self._help}{rule}{self._reset}")
            if delve == 1:
                print(f"Try: {self._command}help ability{self._reset}")
            print()
        if line != "EOF":
            feasible = [] if stop else [
                name[3:]
                for name in self.get_names()
                if name.startswith("do_")
            ]
            available = [
                command for command in feasible
                if command in self._AVAILABLE_COMMANDS
            ]
            deltas = self._game.score_deltas()
            summary = display.compact_summary(
                self._game.world,
                self._game.player_name,
                self._game.score,
                available,
                deltas,
            )
            for command in feasible:
                summary = summary.replace(
                    command, f"{self._command}{command}{self._reset}"
                )
            summary = summary.replace(
                "dragon", f"{self._dragon}dragon{self._reset}"
            ).replace(
                "goblin", f"{self._monster}goblin{self._reset}"
            ).replace(
                "ooze", f"{self._monster}ooze{self._reset}"
            ).replace(
                "skeleton", f"{self._monster}skeleton{self._reset}"
            ).replace(
                "chest", f"{self._chest}chest{self._reset}"
            ).replace(
                "potion", f"{self._potion}potion{self._reset}"
            ).replace("(empty)", f"{self._absent}(empty){self._reset}")
            print(summary)
            if stop:
                w = self._game.world
                xp = w.experience
                tp = self._game.score - xp
                text = (
                    f"Game over!  Final score: {self._game.score}"
                    f" ({xp} XP + {tp} treasure)"
                )
                print(f"\n{self._help}{banner(text)}{self._reset}")

    def _postcmd_legacy(self, stop, line) -> None:
        """Display state using the brief summary format."""
        self.prompt = f"{self._game.player_name}  {self._game.score}> "
        print()
        if line != "EOF":
            print(self._game.summary)
            if stop:
                w = self._game.world
                xp = w.experience
                tp = self._game.score - xp
                print(
                    f"\nGame over!  Final score: {self._game.score}"
                    f" ({xp} XP + {tp} treasure)"
                )

    def postcmd(self, stop, line) -> bool:
        """Print game state after each command and final details on exit."""
        # cmd.Cmd.cmdloop stops when postcmd returns truthy
        should_stop = stop is GameState.STOP
        if self._display_mode == display.DisplayMode.CURRENT:
            self._postcmd_current(should_stop, line)
        else:
            self._postcmd_legacy(should_stop, line)
        print(end="", flush=True)
        return should_stop

    _AVAILABLE_COMMANDS = frozenset(
        {"ability", "descend", "retire", "retreat", "reroll", "undo"}
    )

    def _available_commands(self) -> list[str]:
        """Get available non-hero/non-treasure commands from help system."""
        return [
            name[3:]
            for name in self.get_names()
            if name.startswith("do_") and name[3:] in self._AVAILABLE_COMMANDS
        ]

    def onecmd(self, line, *, raises=False) -> GameState:
        """Record commands in history and print any DrollError."""
        before = copy.copy(self._game)
        try:
            result = GameState.PLAY
            result = super().onecmd(line)
        except DrollError as e:
            if raises:
                raise
            print(f"{self._error}{' '.join(e.args)}{self._reset}")
            return result

        if self.parseline(line)[0] != "undo":
            self._history.record(before, self._game)

        return result

    def do_undo(self, line) -> GameState:
        """Undo prior commands.  Only permitted when nothing rolled/drawn."""
        _no_arguments(line)
        self._game = self._history.undo()
        return GameState.PLAY

    def do_EOF(self, line) -> GameState:
        """End-of-file causes shell exit."""
        return GameState.STOP

    def emptyline(self) -> GameState:
        """Empty line displays help."""
        return self.onecmd("help")

    ####################
    # ACTIONS BELOW HERE
    ####################

    @functools.wraps(Game.ability)
    def do_ability(self, line) -> GameState:
        """Execute the player's special ability with the given arguments."""
        return self._game.ability(*_tokenize(line))

    @functools.wraps(Game.apply)
    def default(self, line) -> GameState:
        """Handle unknown commands as game actions."""
        return self._game.apply(*_tokenize(line))

    @functools.wraps(Game.descend)
    def do_descend(self, line) -> GameState:
        """Descend to the next dungeon level."""
        _no_arguments(line)
        return self._game.descend()

    @functools.wraps(Game.reroll)
    def do_reroll(self, line) -> GameState:
        """Reroll the specified party or dungeon dice."""
        return self._game.reroll(*_tokenize(line))

    @functools.wraps(Game.retire)
    def do_retire(self, line) -> GameState:
        """Retire to the tavern after clearing a dungeon depth."""
        _no_arguments(line)
        return self._game.retire()

    @functools.wraps(Game.retreat)
    def do_retreat(self, line) -> GameState:
        """Retreat to the tavern without completing the dungeon."""
        _no_arguments(line)
        return self._game.retreat()

    #######################
    # COMPLETION BELOW HERE
    #######################

    def completedefault(self, text, line, begidx, endidx):
        """Provide tab completion suggestions for default commands."""
        # Break line into tokens until and starting from present text
        names = self._game.completenames(
            text=text, head=_tokenize(line[:begidx]), tail=_tokenize(line[begidx:])
        )
        if self._history.undoable and "undo".startswith(text):
            names.append("undo")
        # Trailing space causes tab completion to insert token separators
        return [x + " " for x in names]

    def completenames(self, text, line, begidx, endidx):
        """Provide tab completion suggestions for command names."""
        return self.completedefault(text, line, begidx, endidx)

    def complete_help(self, text, line, begidx, endidx):
        """Complete every help topic regardless of game state."""
        topics = {
            name.split("_", 1)[1]
            for name in cmd.Cmd.get_names(self)
            if name.startswith(("do_", "help_"))
        }
        return sorted(
            x + " " for x in topics - {"EOF", "help"} if x.startswith(text)
        )

    # Overrides superclass behavior relying purely on do_XXX(...) methods.
    # Also, lies that help_XXX(...) present for completedefault(...) methods.
    _HELP_TOPICS = (*struct.field_names(struct.Dungeon), "score", "treasure")

    def get_names(self):
        """Compute potential help topics from contextual completions."""
        names = self._game.completenames(text="", head=[], tail=[])
        if self._history.undoable:
            names.append("undo")
        return (
            ["do_" + x for x in names]
            + [
                "help_" + x
                for x in names
                if not getattr(self, "do_" + x, None)
            ]
            + ["help_" + x for x in self._HELP_TOPICS]
        )

    #################
    # HELP BELOW HERE
    #################

    def do_help(self, arg):
        """List available commands or show help for a specific command."""
        print(self._help, end="")
        try:
            super().do_help(arg)
        finally:
            print(self._reset, end="")

    doc_header = "Feasible commands (help <command>):"
    doc_hero_rules = HERO_RULES

    def help_ability(self):
        """Display help for the ability command."""
        print(help_text("ability", self._game))

    def help_bait(self):
        """Display help for using bait against dragons."""
        print(help_text("bait", self._game))

    def help_champion(self):
        """Display help for using the champion hero."""
        print(help_text("champion", self._game))

    def help_chest(self):
        """Display help for opening chests."""
        print(help_text("chest", self._game))

    def help_cleric(self):
        """Display help for using the cleric hero."""
        print(help_text("cleric", self._game))

    def help_dragon(self):
        """Display help for dragon mechanics."""
        print(help_text("dragon", self._game))

    def help_elixir(self):
        """Display help for using elixir treasures."""
        print(help_text("elixir", self._game))

    def help_fighter(self):
        """Display help for using the fighter hero."""
        print(help_text("fighter", self._game))

    def help_goblin(self):
        """Display help for defeating goblins."""
        print(help_text("goblin", self._game))

    def help_mage(self):
        """Display help for using the mage hero."""
        print(help_text("mage", self._game))

    def help_ooze(self):
        """Display help for defeating ooze."""
        print(help_text("ooze", self._game))

    def help_portal(self):
        """Display help for portal treasures."""
        print(help_text("portal", self._game))

    def help_potion(self):
        """Display help for quaffing potions."""
        print(help_text("potion", self._game))

    def help_ring(self):
        """Display help for using rings of invisibility."""
        print(help_text("ring", self._game))

    def help_sceptre(self):
        """Display help for using sceptre treasures."""
        print(help_text("sceptre", self._game))

    def help_scroll(self):
        """Display help for using scroll treasures."""
        print(help_text("scroll", self._game))

    def help_reroll(self):
        """Display help for the reroll command."""
        print(help_text("reroll", self._game))

    def help_scale(self):
        """Display help for scale treasures."""
        print(help_text("scale", self._game))

    def help_skeleton(self):
        """Display help for defeating skeletons."""
        print(help_text("skeleton", self._game))

    def help_sword(self):
        """Display help for using sword treasures."""
        print(help_text("sword", self._game))

    def help_talisman(self):
        """Display help for using talisman treasures."""
        print(help_text("talisman", self._game))

    def help_thief(self):
        """Display help for using the thief hero."""
        print(help_text("thief", self._game))

    def help_tools(self):
        """Display help for using tools treasures."""
        print(help_text("tools", self._game))

    def help_score(self):
        """Display help for the scoring system."""
        print(help_text("score", self._game))

    def help_treasure(self):
        """Display help for the treasure system."""
        print(help_text("treasure", self._game))


def _tokenize(line: str) -> tuple[str, ...]:
    """Split a line into a tuple of whitespace-delimited tokens."""
    return tuple(line.split())


def _no_arguments(line: str) -> None:
    """Raise DrollError if line is non-empty.

    Strictness here prevents typos like 'retire goblin' from silently
    ignoring the extra argument, which would confuse the player."""
    if line:
        raise DrollError("Command accepts no arguments.")
