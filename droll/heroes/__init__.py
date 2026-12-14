# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""All known hero definitions."""

from types import MappingProxyType

from ..player import Default
from .crusader import Crusader, Paladin
from .enchantress import Beguiler, Enchantress
from .halfgoblin import Chieftain, HalfGoblin
from .knight import DragonSlayer, Knight
from .mercenary import Commander, Mercenary
from .minstrel import Bard, Minstrel
from .occultist import Necromancer, Occultist
from .spellsword import Battlemage, Spellsword

__all__ = (
    "AVAILABLE",
    "Bard",
    "Battlemage",
    "Beguiler",
    "Chieftain",
    "Commander",
    "Crusader",
    "Default",
    "DragonSlayer",
    "Enchantress",
    "HalfGoblin",
    "Knight",
    "Mercenary",
    "Minstrel",
    "Necromancer",
    "Occultist",
    "Paladin",
    "Spellsword",
)

AVAILABLE = MappingProxyType(
    {
        Crusader.name: Crusader,
        Enchantress.name: Enchantress,
        HalfGoblin.name: HalfGoblin,
        Knight.name: Knight,
        Mercenary.name: Mercenary,
        Minstrel.name: Minstrel,
        Occultist.name: Occultist,
        Spellsword.name: Spellsword,
    }
)
