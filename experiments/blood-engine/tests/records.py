"""Comparing two records as the baseline's fingerprint reads them: by their
JSON, where a Counter's zero, a float and a bool differ from none, an int and
an int (``==`` takes them for equal)."""

from python_baseline import fingerprint


def differences(expected: dict, found: dict) -> dict:
    """The keys under which two records differ, each with both values."""
    return {key: (expected.get(key), found.get(key)) for key in {**expected, **found}
            if fingerprint(expected.get(key)) != fingerprint(found.get(key))}
