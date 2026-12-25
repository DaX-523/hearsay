import pytest

from hearsay.view import where


@pytest.mark.parametrize(
    ("flat", "seen_from", "expected"),
    [
        ("3A", "3B", "next door to"),
        ("2A", "1B", "one floor above"),
        ("1A", "3A", "two floors below"),
        ("4A", "1A", "three floors above"),
    ],
)
def test_where_a_flat_is(flat, seen_from, expected):
    assert where(flat, seen_from) == expected
