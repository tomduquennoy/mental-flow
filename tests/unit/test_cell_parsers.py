"""Lecture tolérante des cellules : formats français acceptés, valeurs invalides signalées, vide = None."""

from datetime import date, datetime, time, timedelta

import pytest

from mentalflow.importers.domain.engine.cell_parsers import (
    CellError,
    to_bool,
    to_date,
    to_int_in_range,
    to_number,
    to_text,
    to_time,
)


@pytest.mark.parametrize(
    "raw",
    [
        date(2026, 12, 2),
        datetime(2026, 12, 2, 0, 0),
        "2026-12-02",
        "02/12/2026",
        "02/12/26",
        (date(2026, 12, 2) - date(1899, 12, 30)).days,
    ],
)
def test_dates(raw) -> None:
    assert to_date(raw) == date(2026, 12, 2)


@pytest.mark.parametrize("raw", [time(8, 30), "08:30", "8h30", "8 h 30", 8.5 / 24, timedelta(hours=8, minutes=30)])
def test_clock_times(raw) -> None:
    assert to_time(raw) == time(8, 30)


def test_blank_cells_stay_missing() -> None:
    for parse in (to_date, to_time, to_number, to_text, to_bool):
        assert parse(None) is None
        assert parse("  ") is None


def test_numbers_and_ranges() -> None:
    assert to_number("7,5") == 7.5
    assert to_int_in_range("7", 0, 10) == 7
    with pytest.raises(CellError):
        to_int_in_range(11, 0, 10)
    with pytest.raises(CellError):
        to_int_in_range(6.5, 0, 10)


def test_yes_no() -> None:
    assert to_bool("Oui") is True
    assert to_bool("non") is False
    assert to_bool(1) is True
    with pytest.raises(CellError):
        to_bool("peut-être")


def test_unreadable_values_raise() -> None:
    with pytest.raises(CellError):
        to_date("demain")
    with pytest.raises(CellError):
        to_time("25:00")
