import re

import pytest

from pritisk.accounts import codes


def test_a_code_is_long_and_easy_to_read() -> None:
    """Thirty characters of base 32 make 150 bits."""
    pattern = rf"([{codes.ALPHABET}]{{5}}-){{5}}[{codes.ALPHABET}]{{5}}"
    assert re.fullmatch(pattern, codes.new_code())


def test_codes_do_not_repeat() -> None:
    """Each code is drawn afresh."""
    assert len({codes.new_code() for _ in range(200)}) == 200


@pytest.mark.parametrize(
    "typed",
    ["AB01C-D2E3F", "ab01cd2e3f", " ab01c d2e3f\n", "ABOIC-D2E3F", "abolcd2e3f"],
)
def test_a_code_survives_being_typed_by_hand(typed: str) -> None:
    """Case, spacing and lookalike letters make no difference."""
    assert codes.hash_code(typed) == codes.hash_code("AB01C-D2E3F")


def test_the_hash_does_not_contain_the_code() -> None:
    """What is stored cannot be used to sign in."""
    raw = codes.new_code()
    assert codes.normalise(raw) not in codes.hash_code(raw).upper()
