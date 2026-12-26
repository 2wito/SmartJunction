from random import Random

LEVELS = ("LOW", "MED", "HIGH")

# Chance to move (down, up) one level in each report. The rest is no change.
MOVE_CHANCES = {"LOW": (0.0, 0.3), "MED": (0.3, 0.15), "HIGH": (0.4, 0.0)}


def next_level(level: str, random: Random) -> str:
    """Return the next traffic level, at most one step away."""
    down, up = MOVE_CHANCES[level]
    roll = random.random()
    index = LEVELS.index(level)
    if roll < down:
        return LEVELS[index - 1]
    if roll < down + up:
        return LEVELS[index + 1]
    return level
