"""Login codes: long random secrets that stand in for a password.

A code carries 150 bits of randomness, so guessing one is hopeless and a
plain SHA-256 is enough to store it: slow password hashes exist to protect
secrets that people made up. A plain hash also lets the code alone find its
account, which is what makes signing in without a username possible.
"""

from __future__ import annotations

import hashlib
import secrets

# Crockford's base 32: no I, L, O or U, so a code survives being read
# aloud or copied by hand.
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
GROUPS = 6
GROUP_LENGTH = 5

_LOOKALIKES = str.maketrans({"O": "0", "I": "1", "L": "1"})


def new_code() -> str:
    """Return a fresh code, in groups that are easy to compare by eye."""
    return "-".join(
        "".join(secrets.choice(ALPHABET) for _ in range(GROUP_LENGTH))
        for _ in range(GROUPS)
    )


def normalise(raw: str) -> str:
    """Undo what typing does to a code: case, spacing and lookalikes."""
    return "".join(raw.split()).replace("-", "").upper().translate(_LOOKALIKES)


def hash_code(raw: str) -> str:
    """Return the form in which a code is stored and looked up."""
    return hashlib.sha256(normalise(raw).encode()).hexdigest()
