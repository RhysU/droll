# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Topic help shared by the shell and other front ends."""

import textwrap

from .game import Game

HERO_RULES = "Your hero may change these rules per 'help ability'."


def banner(text: str) -> str:
    """Format text as a horizontal rule: ── text ─────────..."""
    prefix = f"\u2500\u2500 {text} "
    return f"{prefix}{'─' * max(0, 50 - len(prefix))}"


def _doc_dragon_example(hero: str) -> str:
    """Show a hero attacking a dragon."""
    command = f"{hero} dragon cleric mage"
    return f"        {command:<30}# Attack dragon with party of 3"


def _doc_potion_example(hero: str) -> str:
    """Show a hero drinking potions."""
    command = f"{hero} potion mage thief"
    return f"        {command:<30}# Drink 2 potions obtaining mage, thief"


def help_text(topic: str, game: Game) -> str:
    """Return a help topic without printing it. Raise KeyError for unknown topics."""
    match topic:
        case "ability":
            lines, tag = game.ability_doc.splitlines(), "Example: "
            examples = [x.removeprefix(tag) for x in lines if x.startswith(tag)]
            summary = [x for x in lines if x and not x.startswith(tag)]
            parts = [banner(game.player_name), *summary]
            if examples:
                parts.extend(["", textwrap.indent("\n".join(examples), " " * 8)])
            if game.specialty:
                parts.extend(["", "For this hero:", "", textwrap.indent(game.specialty, " " * 8)])
            return "\n".join(parts)

        case "bait":
            return game.bait_doc

        case "champion":
            return textwrap.dedent(f"""\
                Champions defeat ALL of any monster type and open ALL chests:

                        champion goblin               # Defeat all goblins
                        champion skeleton             # Defeat all skeletons
                        champion ooze                 # Defeat all ooze
                        champion chest                # Open all chests
                {_doc_potion_example("champion")}
                {_doc_dragon_example("champion")}""")

        case "chest":
            return textwrap.dedent(f"""\
                Chests usually open to ALL thieves or champions but only ONE
                fighter, cleric, or mage:

                        thief chest                 # Use a thief
                        champion chest              # Use a champion
                        fighter chest               # Use a fighter
                        tools chest                 # Tools behave like thieves

                {HERO_RULES}""")

        case "cleric":
            return textwrap.dedent(f"""\
                Clerics defeat ALL skeletons but only ONE goblin or ooze:

                        cleric skeleton               # Defeat all skeletons
                        cleric goblin                 # Defeat one goblin
                        cleric ooze                   # Defeat one ooze
                        cleric chest                  # Open one chest
                {_doc_potion_example("cleric")}
                {_doc_dragon_example("cleric")}""")

        case "dragon":
            return textwrap.dedent(f"""\
                Dragons accumulate across depths within a single delve.  At 3 or
                more, they prevent descending or retiring.

                Dragons usually fall to 3 distinct heroes after defeating all
                monsters:

                        fighter dragon cleric mage  # Use 3 distinct heroes
                        champion dragon thief mage  # Champions count as 1 hero

                Scrolls cannot fight dragons.  Defeating a dragon earns 1
                experience point and draws 1 treasure.  See 'help ring' and
                'help portal' for escaping dragons.

                {HERO_RULES}""")

        case "elixir":
            return game.elixir_doc

        case "fighter":
            return textwrap.dedent(f"""\
                Fighters defeat ALL goblins but only ONE skeleton or ooze:

                        fighter goblin                # Defeat all goblins
                        fighter skeleton              # Defeat one skeleton
                        fighter ooze                  # Defeat one ooze
                        fighter chest                 # Open one chest
                {_doc_potion_example("fighter")}
                {_doc_dragon_example("fighter")}""")

        case "goblin":
            return textwrap.dedent(f"""\
                Goblins usually fall to ALL fighters or champions but only ONE
                cleric, mage, or thief:

                        fighter goblin              # Use a fighter
                        champion goblin             # Use a champion
                        cleric goblin               # Use a cleric
                        sword goblin                # Swords behave like fighters

                {HERO_RULES}""")

        case "mage":
            return textwrap.dedent(f"""\
                Mages defeat ALL ooze but only ONE goblin or skeleton:

                        mage ooze                     # Defeat all ooze
                        mage goblin                   # Defeat one goblin
                        mage skeleton                 # Defeat one skeleton
                        mage chest                    # Open one chest
                {_doc_potion_example("mage")}
                {_doc_dragon_example("mage")}""")

        case "ooze":
            return textwrap.dedent(f"""\
                Ooze usually falls to ALL mages or champions but only ONE fighter,
                cleric, or thief:

                        mage ooze                   # Use a mage
                        champion ooze               # Use a champion
                        fighter ooze                # Use a fighter
                        sceptre ooze                # Sceptres behave like mages

                {HERO_RULES}""")

        case "portal":
            return textwrap.dedent("""\
                Town portals escape the dungeon, worth 2 points each.
                When monsters or a dragon block your path, retiring or
                retreating consumes a portal automatically to clear the
                dungeon and earn experience equal to your depth.""")

        case "potion":
            return textwrap.dedent(f"""\
                Potions usually fall to ONE hero or scroll after defeating all
                monsters.  Name ONE hero to revive per potion:

                        scroll potion mage thief    # Use a scroll
                        fighter potion cleric       # Use a fighter

                {HERO_RULES}""")

        case "ring":
            return textwrap.dedent("""\
                Rings of invisibility sneak past a blocking dragon.
                Descending or retiring uses one automatically.
                Retiring uses a ring before a portal.""")

        case "sceptre":
            return textwrap.dedent("""\
                Sceptres behave identically to a mage.
                Commands spend mages before sceptres.""")

        case "scroll":
            body = textwrap.dedent("""\
                Consume a scroll to quaff potions or re-roll dice:

                        scroll potion mage thief    # Drink 2 potions obtaining mage, thief
                        reroll skeleton goblin      # Re-roll a skeleton and a goblin

                Commands spend party scrolls before treasure scrolls.""")
            name = game.player_name
            if name in ("Enchantress", "Beguiler"):
                body += "\n" + textwrap.dedent("""\

                As Enchantress/Beguiler, scrolls may be used as any companion:

                        scroll goblin               # Defeat all goblins
                        scroll skeleton             # Defeat all skeletons""")
            elif name in ("Knight", "DragonSlayer"):
                body += "\n" + (
                    "\nAs Knight/DragonSlayer, scrolls become champions during party roll."
                )
            elif name in ("Mercenary", "Commander"):
                body += "\n" + (
                    "\nAs Mercenary/Commander, you receive one bonus scroll,"
                    " discarded on regroup."
                )
            return body

        case "reroll":
            return str(Game.reroll.__doc__) + "\n" + textwrap.dedent("""
                Targets can be any dungeon die (goblin, skeleton, ooze,
                chest, potion) or party die (fighter, cleric, mage, etc.):

                        reroll goblin skeleton      # Re-roll a goblin and a skeleton
                        reroll fighter              # Re-roll one fighter""")

        case "scale":
            return """Scales score 1 point each but 4 per pair."""

        case "skeleton":
            return textwrap.dedent(f"""\
                Skeletons usually fall to ALL clerics or champions but only ONE
                fighter, mage, or thief:

                        cleric skeleton             # Use a cleric
                        champion skeleton           # Use a champion
                        fighter skeleton            # Use a fighter
                        talisman skeleton           # Talismans behave like clerics

                {HERO_RULES}""")

        case "sword":
            return textwrap.dedent("""\
                Swords behave identically to a fighter.
                Commands spend fighters before swords.""")

        case "talisman":
            return textwrap.dedent("""\
                Talismans behave identically to a cleric.
                Commands spend clerics before talismans.""")

        case "thief":
            return textwrap.dedent(f"""\
                Thieves open ALL chests but only defeat ONE monster at a time:

                        thief chest                   # Open all chests
                        thief goblin                  # Defeat one goblin
                        thief skeleton                # Defeat one skeleton
                        thief ooze                    # Defeat one ooze
                {_doc_potion_example("thief")}
                {_doc_dragon_example("thief")}""")

        case "tools":
            return textwrap.dedent("""\
                Tools behave identically to a thief.
                Commands spend thieves before tools.""")

        case "score":
            return textwrap.dedent("""\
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
                See 'help treasure' for the full treasure list.""")

        case "treasure":
            return textwrap.dedent("""\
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
                preserving score.""")

        case _:
            raise KeyError(topic)
