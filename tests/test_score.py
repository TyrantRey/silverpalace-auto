"""Hands scored in recorded footage (docs/score-evidence.md)."""

import pytest

from silverpalace.score import evaluate, parse, solve

LEVELS = {"双发": (60, 4)}


@pytest.mark.parametrize(
    "hand, crowns, expected",
    [
        ("AM KM QM JM 9M", (), 600),
        ("AR KR QR JR 10R", (), 1510),
        ("AM AR KM KR", ("pair", "moon"), 4050),
        ("AM AR KM KR", ("moon", "pair"), 4860),
        ("10M 3M JR KS 8S", ("moon", "pair"), 330),
        ("JF 10F 9F 8R 7M", ("moon", "pair"), 2142),
    ],
)
def test_recorded_hand(hand, crowns, expected):
    assert evaluate(parse(hand), crowns, LEVELS)["分数"] == expected


def test_best_hand_search():
    assert solve("AM KM QM JM 10M 9M 8M 7M")[0]["分数"] == 1510
