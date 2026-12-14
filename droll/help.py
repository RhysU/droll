# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Help text for every topic, independent of any front end."""

import textwrap
from collections.abc import Callable

from . import display
from .game import Game

__all__ = (
    "HERO_RULES",
    "text",
)

HERO_RULES = "Your hero may change these rules per 'help ability'."


def text(topic: str, game: Game) -> str:
    """Help text for topic as it applies to game."""
    dynamic = _DYNAMIC.get(topic)
    return dynamic(game) if dynamic else _STATIC[topic]


def _dragon_example(hero: str) -> str:
    """Show a hero attacking a dragon."""
    command = f"{hero} dragon cleric mage"
    return f"        {command:<30}# Attack dragon with party of 3"


def _potion_example(hero: str) -> str:
    """Show a hero drinking potions."""
    command = f"{hero} potion mage thief"
    return f"        {command:<30}# Drink 2 potions obtaining mage, thief"


def _ability(game: Game) -> str:
    """Banner, summary, examples, and any specialty of the hero."""
    lines, tag = game.ability_doc.splitlines(), "Example: "
    examples = [x.removeprefix(tag) for x in lines if x.startswith(tag)]
    parts = [display.banner(game.player_name)]
    parts += [x for x in lines if x and not x.startswith(tag)]
    if examples:
        parts += ["", textwrap.indent("\n".join(examples), " " * 8)]
    if game.specialty:
        parts += ["", "For this hero:", "", textwrap.indent(game.specialty, " " * 8)]
    return "\n".join(parts)


def _scroll(game: Game) -> str:
    """Scroll rules plus any hero-specific twist."""
    extra = {
        "Enchantress": _SCROLL_ENCHANTRESS,
        "Beguiler": _SCROLL_ENCHANTRESS,
        "Knight": _SCROLL_KNIGHT,
        "DragonSlayer": _SCROLL_KNIGHT,
        "Mercenary": _SCROLL_MERCENARY,
        "Commander": _SCROLL_MERCENARY,
    }.get(game.player_name)
    return f"{_STATIC['scroll']}\n\n{extra}" if extra else _STATIC["scroll"]


_SCROLL_ENCHANTRESS = textwrap.dedent("""\
    As Enchantress/Beguiler, scrolls may be used as any companion:

            scroll goblin               # Defeat all goblins
            scroll skeleton             # Defeat all skeletons""")

_SCROLL_KNIGHT = "As Knight/DragonSlayer, scrolls become champions during party roll."

_SCROLL_MERCENARY = (
    "As Mercenary/Commander, you receive one bonus scroll, discarded on regroup."
)

_DYNAMIC: dict[str, Callable[[Game], str]] = {
    "ability": _ability,
    "bait": lambda game: game.bait_doc,
    "elixir": lambda game: game.elixir_doc,
    "scroll": _scroll,
}

_STATIC: dict[str, str] = {
    "champion": textwrap.dedent(f"""\
        Champions defeat ALL of any monster type and open ALL chests:

                champion goblin               # Defeat all goblins
                champion skeleton             # Defeat all skeletons
                champion ooze                 # Defeat all ooze
                champion chest                # Open all chests
        {_potion_example("champion")}
        {_dragon_example("champion")}"""),
    "chest": textwrap.dedent(f"""\
        Chests usually open to ALL thieves or champions but only ONE
        fighter, cleric, or mage:

                thief chest                 # Use a thief
                champion chest              # Use a champion
                fighter chest               # Use a fighter
                tools chest                 # Tools behave like thieves

        {HERO_RULES}"""),
    "cleric": textwrap.dedent(f"""\
        Clerics defeat ALL skeletons but only ONE goblin or ooze:

                cleric skeleton               # Defeat all skeletons
                cleric goblin                 # Defeat one goblin
                cleric ooze                   # Defeat one ooze
                cleric chest                  # Open one chest
        {_potion_example("cleric")}
        {_dragon_example("cleric")}"""),
    "dragon": textwrap.dedent(f"""\
        Dragons accumulate across depths within a single delve.  At 3 or
        more, they prevent descending or retiring.

        Dragons usually fall to 3 distinct heroes after defeating all
        monsters:

                fighter dragon cleric mage  # Use 3 distinct heroes
                champion dragon thief mage  # Champions count as 1 hero

        Scrolls cannot fight dragons.  Defeating a dragon earns 1
        experience point and draws 1 treasure.  See 'help ring' and
        'help portal' for escaping dragons.

        {HERO_RULES}"""),
    "fighter": textwrap.dedent(f"""\
        Fighters defeat ALL goblins but only ONE skeleton or ooze:

                fighter goblin                # Defeat all goblins
                fighter skeleton              # Defeat one skeleton
                fighter ooze                  # Defeat one ooze
                fighter chest                 # Open one chest
        {_potion_example("fighter")}
        {_dragon_example("fighter")}"""),
    "goblin": textwrap.dedent(f"""\
        Goblins usually fall to ALL fighters or champions but only ONE
        cleric, mage, or thief:

                fighter goblin              # Use a fighter
                champion goblin             # Use a champion
                cleric goblin               # Use a cleric
                sword goblin                # Swords behave like fighters

        {HERO_RULES}"""),
    "mage": textwrap.dedent(f"""\
        Mages defeat ALL ooze but only ONE goblin or skeleton:

                mage ooze                     # Defeat all ooze
                mage goblin                   # Defeat one goblin
                mage skeleton                 # Defeat one skeleton
                mage chest                    # Open one chest
        {_potion_example("mage")}
        {_dragon_example("mage")}"""),
    "ooze": textwrap.dedent(f"""\
        Ooze usually falls to ALL mages or champions but only ONE fighter,
        cleric, or thief:

                mage ooze                   # Use a mage
                champion ooze               # Use a champion
                fighter ooze                # Use a fighter
                sceptre ooze                # Sceptres behave like mages

        {HERO_RULES}"""),
    "portal": textwrap.dedent("""\
        Town portals escape the dungeon, worth 2 points each.
        When monsters or a dragon block your path, retiring or
        retreating consumes a portal automatically to clear the
        dungeon and earn experience equal to your depth."""),
    "potion": textwrap.dedent(f"""\
        Potions usually fall to ONE hero or scroll after defeating all
        monsters.  Name ONE hero to revive per potion:

                scroll potion mage thief    # Use a scroll
                fighter potion cleric       # Use a fighter

        {HERO_RULES}"""),
    "reroll": Game.reroll.__doc__ + "\n" + textwrap.dedent("""
        Targets can be any dungeon die (goblin, skeleton, ooze,
        chest, potion) or party die (fighter, cleric, mage, etc.):

                reroll goblin skeleton      # Re-roll a goblin and a skeleton
                reroll fighter              # Re-roll one fighter"""),
    "ring": textwrap.dedent("""\
        Rings of invisibility sneak past a blocking dragon.
        Descending or retiring uses one automatically.
        Retiring uses a ring before a portal."""),
    "scale": "Scales score 1 point each but 4 per pair.",
    "sceptre": textwrap.dedent("""\
        Sceptres behave identically to a mage.
        Commands spend mages before sceptres."""),
    "score": textwrap.dedent("""\
        Your score has two components: experience and treasure.

        Experience is earned by retiring from a delve.  When you retire,
        you gain experience equal to the depth you reached in the dungeon.
        For example, retiring at depth 5 earns 5 experience points.
        Retreating normally earns no experience, but if you hold a town
        portal it is consumed automatically, earning depth as experience.

        Town portals are worth 2 points each.  Scales score 1 point each,
        but every pair of scales scores 4 rather than 2, a +2 bonus per pair.
        Using a treasure during a delve removes it from your collection and
        reduces your score accordingly.

        Total score = experience + treasure points.
        See 'help treasure' for the full treasure list."""),
    "scroll": textwrap.dedent("""\
        Consume a scroll to quaff potions or re-roll dice:

                scroll potion mage thief    # Drink 2 potions obtaining mage, thief
                reroll skeleton goblin      # Re-roll a skeleton and a goblin

        Commands spend party scrolls before treasure scrolls."""),
    "skeleton": textwrap.dedent(f"""\
        Skeletons usually fall to ALL clerics or champions but only ONE
        fighter, mage, or thief:

                cleric skeleton             # Use a cleric
                champion skeleton           # Use a champion
                fighter skeleton            # Use a fighter
                talisman skeleton           # Talismans behave like clerics

        {HERO_RULES}"""),
    "sword": textwrap.dedent("""\
        Swords behave identically to a fighter.
        Commands spend fighters before swords."""),
    "talisman": textwrap.dedent("""\
        Talismans behave identically to a cleric.
        Commands spend clerics before talismans."""),
    "thief": textwrap.dedent(f"""\
        Thieves open ALL chests but only defeat ONE monster at a time:

                thief chest                   # Open all chests
                thief goblin                  # Defeat one goblin
                thief skeleton                # Defeat one skeleton
                thief ooze                    # Defeat one ooze
        {_potion_example("thief")}
        {_dragon_example("thief")}"""),
    "tools": textwrap.dedent("""\
        Tools behave identically to a thief.
        Commands spend thieves before tools."""),
    "treasure": textwrap.dedent("""\
        Treasure is drawn randomly from a shared box whenever you open
        chests.  Each piece of treasure scores 1 point, with two exceptions:

                sword       1   Usable as a fighter
                talisman    1   Usable as a cleric
                sceptre     1   Usable as a mage
                tools       1   Usable as a thief
                scroll      1   Usable as a scroll
                elixir      1   Revive party members
                bait        1   Lure the dragon
                portal      2   Town portal to escape the dungeon
                ring        1   Sneak past a dragon
                scale       1   But a pair of scales scores 4

        Commands spend party dice before matching treasure,
        preserving score."""),
}
