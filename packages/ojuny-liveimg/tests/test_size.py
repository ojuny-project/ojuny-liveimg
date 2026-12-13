import pytest

from ojuny_liveimg.size import (
    GIB,
    HOME_FLOOR,
    MIN_TOTAL,
    ROOT_FLOOR,
    SizeError,
    compute_layout,
    format_gib,
    parse_size,
)


def test_parse_size():
    assert parse_size("1G") == GIB
    assert parse_size("512M") == 512 * 1024**2
    assert parse_size(1024) == 1024


def test_minimum_total():
    with pytest.raises(SizeError):
        compute_layout(size="15G")


def test_derived_split():
    layout = compute_layout(size="32G")
    assert layout.root >= ROOT_FLOOR
    assert layout.home >= HOME_FLOOR
    assert layout.image_size + layout.home <= layout.total


def test_explicit_split():
    layout = compute_layout(size="32G", root_size="20G", home_size="7G")
    assert layout.root == 20 * GIB
    assert layout.home == 7 * GIB


def test_explicit_split_too_large():
    with pytest.raises(SizeError):
        compute_layout(size="32G", root_size="28G", home_size="8G")


def test_format_rounds_up():
    assert format_gib(GIB + 1) == "2G"


def test_minimum_total_value():
    assert MIN_TOTAL == 16 * GIB
