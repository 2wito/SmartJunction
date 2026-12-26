from random import Random

import pytest

from smart_junctions.simulator.traffic import LEVELS, next_level


@pytest.mark.parametrize(
    ("level", "reachable"),
    [
        ("LOW", {"LOW", "MED"}),
        ("MED", {"LOW", "MED", "HIGH"}),
        ("HIGH", {"MED", "HIGH"}),
    ],
)
def test_level_moves_at_most_one_step(level, reachable):
    random = Random(1)

    assert {next_level(level, random) for _ in range(200)} == reachable


def test_long_run_visits_every_level_and_high_is_the_rarest():
    random = Random(1)
    level, counts = "LOW", dict.fromkeys(LEVELS, 0)
    for _ in range(5000):
        level = next_level(level, random)
        counts[level] += 1

    assert 0 < counts["HIGH"] < min(counts["LOW"], counts["MED"])
