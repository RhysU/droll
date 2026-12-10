# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Functionality associated with player action mechanics."""

from collections.abc import Sequence
from dataclasses import replace

from . import ability, dice, regular, struct
from .struct import DrollError
from .treasure import replace_treasure

__all__ = (
    "Default",
    "apply",
    "complete",
)

# Rules governing a default player lacking any special abilities.
# Effectively, this data is one large, dense dispatch table.
# Other players will generally be defined in terms of this one.
Default = struct.Player(
    name="Default",
    # Behavior of special commands?
    ability=ability.default_ability,
    # Advance maps struct.World -> struct.Player, permitting promotion.
    # However, the Default player is not promotable.
    advance=(lambda _: Default),
    bait=regular.bait_dragon,
    elixir=regular.elixir,
    # Behavior at specific lifecycle events?
    roll=struct.Roll(dungeon=dice.roll_dungeon, party=dice.roll_party),
    # How do artifacts map to heroes?
    artifacts=struct.Party(
        fighter="sword",
        cleric="talisman",
        mage="sceptre",
        thief="tools",
        champion=None,
        scroll="scroll",
    ),
    # What effect does each hero have on each enemy?
    party=struct.Party(
        fighter=struct.Dungeon(
            goblin=regular.defeat_all,
            skeleton=regular.defeat_one,
            ooze=regular.defeat_one,
            chest=regular.open_one,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
        cleric=struct.Dungeon(
            goblin=regular.defeat_one,
            skeleton=regular.defeat_all,
            ooze=regular.defeat_one,
            chest=regular.open_one,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
        mage=struct.Dungeon(
            goblin=regular.defeat_one,
            skeleton=regular.defeat_one,
            ooze=regular.defeat_all,
            chest=regular.open_one,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
        thief=struct.Dungeon(
            goblin=regular.defeat_one,
            skeleton=regular.defeat_one,
            ooze=regular.defeat_one,
            chest=regular.open_all,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
        champion=struct.Dungeon(
            goblin=regular.defeat_all,
            skeleton=regular.defeat_all,
            ooze=regular.defeat_all,
            chest=regular.open_all,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
        # Scrolls re-roll via the 'reroll' command (see issue #133).
        # Using 'scroll' as a noun targets only quaff and dragon.
        scroll=struct.Dungeon(
            goblin=regular.not_reroll,
            skeleton=regular.not_reroll,
            ooze=regular.not_reroll,
            chest=regular.not_reroll,
            potion=regular.quaff,
            dragon=regular.defeat_dragon,
        ),
    ),
)


def _adjust_phantom_treasures(world, artifacts, treasure, sign):
    """Add (+1) or remove (-1) treasure counts as phantom party members."""
    return replace(
        world,
        party=replace(
            world.party,
            **{
                hero: getattr(world.party, hero)
                + sign * getattr(treasure, artifact)
                for hero, artifact in struct.field_items(artifacts)
                if artifact is not None
            },
        ),
    )


def apply(
    player: struct.Player,
    world: struct.World,
    randrange: struct.RandRange,
    command: str,
    *targets: str,
) -> struct.World:
    """Apply command to targets within world, returning a new version.

    Processes hero-like artifacts (i.e. not rings/portals/scales).
    For example, what heroes to revive when quaffing a potion."""
    # One-off handling of some treasures, with error wrapping to aid usability
    if command == "portal":
        raise DrollError('To use a portal, directly "retire".')
    if command == "ring":
        raise DrollError(
            "Rings are consumed automatically when a dragon blocks."
            ' Just "descend" or "retire".'
        )

    # Dispatch ability/bait/elixir before artifact-to-hero translation (#181).
    # These commands define their own target semantics (e.g. paladin_ability
    # expects a treasure name, not a hero name) so _partify_all is wrong here.
    if command in {"ability", "bait", "elixir"}:
        try:
            action_ = getattr(player, command)
            return action_(world, randrange, command, targets)
        except AttributeError as cause:
            if world.dungeon is None:
                raise DrollError("You must descend first.") from cause
            raise DrollError(str(cause)) from cause

    # Dragon allies follow 'dragon' and, like the command, may be artifacts
    allies = targets[1:] if targets[:1] == ("dragon",) else ()

    # Reject artifacts the player doesn't own
    for name in (command, *allies):
        if name in _ARTIFACT_COMMANDS and not getattr(world.treasure.own, name, 0):
            raise DrollError(f"'{name}' not in player's treasure.")

    # Convert artifact names into corresponding hero types
    command = _partify(player.artifacts, command)
    if allies:
        targets = ("dragon", *(_partify(player.artifacts, a) for a in allies))

    # Temporarily inflate party with treasure-as-hero counts
    prior_own = world.treasure.own
    world = _adjust_phantom_treasures(world, player.artifacts, prior_own, +1)

    # Dispatch: reroll always uses scroll mechanics;
    # everything else is hero-target
    if command == "reroll":
        world = regular.reroll(world, randrange, "scroll", targets)
    else:
        if command not in struct.field_names(player.party):
            raise DrollError(f'Unknown command "{command}".')
        action_ = getattr(player.party, command)
        if not targets:
            valid = [
                name for name, _ in struct.field_items(action_)
                if world.dungeon is not None and getattr(world.dungeon, name, 0)
            ]
            hint = f" Available: {', '.join(valid)}." if valid else ""
            raise DrollError(f'"{command}" requires a target.{hint}')
        if targets[0] not in struct.field_names(action_):
            raise DrollError(f'Unknown target "{targets[0]}".')
        if world.dungeon is None:
            raise DrollError("You must descend first.")
        try:
            action_ = getattr(action_, targets[0])
            world = action_(world, randrange, command, targets)
        except (AttributeError, TypeError) as cause:
            raise DrollError(str(cause)) from cause

    # Undo phantom inflation, then consume treasure for any artifacts spent
    world = _adjust_phantom_treasures(world, player.artifacts, prior_own, -1)
    treasure = world.treasure
    party_updates = {}
    for hero, quantity in struct.field_items(world.party):
        if quantity >= 0:
            continue
        artifact = getattr(player.artifacts, hero)
        for _ in range(-quantity):
            treasure = replace_treasure(treasure, artifact)
        party_updates[hero] = 0
    if party_updates:
        world = replace(
            world,
            party=replace(world.party, **party_updates),
            treasure=treasure,
        )

    return world


def _partify(artifacts: struct.Party, name: str) -> str:
    """Convert an artifact name to its hero name."""
    reverse = {
        artifact: hero
        for hero, artifact in struct.field_items(artifacts)
        if artifact is not None
    }
    return reverse.get(name, name)


# Early tokens dominated by items/dice that can be applied/attacked.
# Later tokens contain mixtures of present and requested items.
# Attempts to specialize much beyond this seem to quickly go awry.
# One notable special case is 'elixir' as any party die follows.

# Artifact names that can be used as commands (sword, talisman, etc.).
# Excludes artifacts whose name matches their hero (e.g. scroll -> scroll),
# since those are already valid party die commands.
_ARTIFACT_COMMANDS = frozenset(
    artifact
    for hero, artifact in struct.field_items(Default.artifacts)
    if artifact is not None and artifact != hero
)

# Treasures excluded from completion because they lack associated commands.
# Portal and ring are auto-used; scale is for scoring only.
_TREASURE_NO_COMMAND = frozenset({"portal", "ring", "scale"})


def _available_nouns(world: struct.World) -> set[str]:
    """Candidate nouns (position 0): available party members and treasures."""
    candidates = {
        key
        for source in (world.party, world.treasure.own)
        if source is not None
        for key, value in struct.field_items(source)
        if value and key not in _TREASURE_NO_COMMAND
    }
    if "scroll" in candidates:
        candidates.add("reroll")
    return candidates


def _available_targets(world: struct.World) -> set[str]:
    """Candidate targets (position 1): available party and dungeon dice."""
    return {
        key
        for source in (world.party, world.dungeon)
        if source is not None
        for key, value in struct.field_items(source)
        if value
    }


def _available_allies(world: struct.World) -> set[str]:
    """Candidate dragon allies (position 2+): party and hero treasures."""
    party = {key for key, value in struct.field_items(world.party) if value}
    own = world.treasure.own
    owned = {key for key in _ARTIFACT_COMMANDS if getattr(own, key)}
    return party | owned


def _all_dice_names() -> set[str]:
    """All possible party and dungeon field names (position 2+)."""
    return {
        key
        for source in (struct.Party, struct.Dungeon)
        for key in struct.field_names(source)
    }


def complete(
    world: struct.World,
    tokens: Sequence[str],
    text: str,
    position: int,
) -> Sequence[str]:
    """Possible completions for text with position among (partial) tokens."""
    if position == 0:
        candidates = _available_nouns(world)
    elif position == 1 and tokens[0] == "elixir":
        candidates = set(struct.field_names(struct.Party))
    elif position == 1:
        candidates = _available_targets(world)
    elif tokens[1] == "dragon":
        candidates = _available_allies(world)
    else:
        candidates = _all_dice_names()

    return sorted(key for key in candidates if key.startswith(text))
