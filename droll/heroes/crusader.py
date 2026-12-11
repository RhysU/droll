# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Hero definitions for Crusader advancing to Paladin."""

from dataclasses import replace
from functools import partial

from .. import regular, struct
from ..ability import crusader_ability, paladin_ability
from ..player import Default

__all__ = (
    "Crusader",
    "Paladin",
)

# Fighter/cleric are interchangeable for dragon defeats
_crusader_defeat_dragon = partial(
    regular.defeat_dragon,
    hero_validator=partial(
        regular.defeat_dragon_heroes,
        interchangeable=frozenset({"fighter", "cleric"}),
    ),
)

_SPECIALTY = """\
cleric goblin               # Defeat all goblins
fighter skeleton            # Defeat all skeletons
cleric dragon cleric mage   # Clerics stand in for fighters"""

# Defined in terms of Default, not Crusader, to permit advance(...) closure
Paladin = replace(
    Default,
    name="Paladin",
    ability=paladin_ability,
    specialty=_SPECIALTY,
    advance=(lambda _: Paladin),
    party=struct.Party(
        fighter=replace(
            Default.party.fighter,
            dragon=_crusader_defeat_dragon,
            skeleton=Default.party.cleric.skeleton,
        ),
        cleric=replace(
            Default.party.cleric,
            dragon=_crusader_defeat_dragon,
            goblin=Default.party.fighter.goblin,
        ),
        mage=replace(
            Default.party.mage,
            dragon=_crusader_defeat_dragon,
        ),
        thief=replace(
            Default.party.thief,
            dragon=_crusader_defeat_dragon,
        ),
        champion=replace(
            Default.party.champion,
            dragon=_crusader_defeat_dragon,
        ),
        scroll=replace(
            Default.party.scroll,
            dragon=_crusader_defeat_dragon,
        ),
    ),
)

# Defined after Paladin to permit advance(...) closure
Crusader = replace(
    Paladin,
    name="Crusader",
    ability=crusader_ability,
    advance=(lambda world: Crusader if world.experience < 5 else Paladin),
    party=Paladin.party,
)
