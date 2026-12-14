# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Functionality associated with treasure inventory management."""

from dataclasses import replace

from .struct import (
    Artifacts,
    DrollError,
    RandRange,
    Treasure,
    field_items,
    field_values,
)

__all__ = (
    "draw_treasure",
    "replace_treasure",
)


def _draw(box: Artifacts, randrange: RandRange) -> str:
    """Draw a random treasure from the box, weighted by counts."""
    choice = randrange(0, sum(field_values(box)))
    cumulative = 0
    for name, count in field_items(box):
        cumulative += count
        if choice < cumulative:
            return name
    raise RuntimeError("Unreachable")


def draw_treasure(
    treasure: Treasure, randrange: RandRange, *, count: int = 1
) -> Treasure:
    """Draw count items from the box into the player's own artifacts.

    Raises DrollError before drawing when the box holds fewer."""
    remaining = sum(field_values(treasure.box))
    if remaining < count:
        raise DrollError(
            f"{count} treasure required but box holds {remaining}."
        )
    for _ in range(count):
        drawn = _draw(box=treasure.box, randrange=randrange)
        own, box = treasure.own, treasure.box
        treasure = replace(
            treasure,
            own=replace(own, **{drawn: getattr(own, drawn) + 1}),
            box=replace(box, **{drawn: getattr(box, drawn) - 1}),
        )
    return treasure


def replace_treasure(treasure: Treasure, item: str) -> Treasure:
    """Replace a single item from the player's own artifacts into the box."""
    if not hasattr(treasure.own, item):
        raise DrollError(f"'{item}' is not a valid treasure type.")
    prior_count = getattr(treasure.own, item)
    if not prior_count:
        raise DrollError(f"'{item}' not in player's treasure.")
    return replace(
        treasure,
        own=replace(treasure.own, **{item: prior_count - 1}),
        box=replace(treasure.box, **{item: getattr(treasure.box, item) + 1}),
    )
