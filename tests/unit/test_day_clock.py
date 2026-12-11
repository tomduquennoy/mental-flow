"""Une note écrite avant 4 h compte pour la veille ; l'instant réel est gardé en UTC."""

from datetime import UTC, date, datetime, time

from mentalflow.shared.domain.engine.day_clock import local_clock_of, local_date_of, occurred_at_from_sheet

PARIS = "Europe/Paris"


def test_note_after_midnight_belongs_to_previous_day() -> None:
    written = datetime(2026, 12, 3, 0, 30, tzinfo=UTC)  # 1 h 30 à Paris
    assert local_date_of(written, PARIS, 4) == date(2026, 12, 2)


def test_note_at_cutoff_belongs_to_new_day() -> None:
    written = datetime(2026, 12, 3, 3, 0, tzinfo=UTC)  # 4 h 00 à Paris
    assert local_date_of(written, PARIS, 4) == date(2026, 12, 3)


def test_sheet_row_after_midnight_is_the_next_calendar_night() -> None:
    occurred = occurred_at_from_sheet(date(2026, 12, 2), time(1, 30), PARIS, 4)
    assert occurred == datetime(2026, 12, 3, 0, 30, tzinfo=UTC)
    assert local_date_of(occurred, PARIS, 4) == date(2026, 12, 2)
    assert local_clock_of(occurred, PARIS) == time(1, 30)


def test_summer_time_is_applied() -> None:
    assert occurred_at_from_sheet(date(2026, 7, 1), time(12, 0), PARIS, 4) == datetime(2026, 7, 1, 10, 0, tzinfo=UTC)
