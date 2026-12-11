"""Le modèle de tableur v2 et le code partagent le même contrat de colonnes."""

from openpyxl import load_workbook

from mentalflow.shared.domain.models.columns_model import (
    DAY_CRITERIA_COLUMNS,
    MANDATORY_COLUMNS,
    SAISIES_COLUMNS,
    WHO5_ITEM_COLUMNS,
    Who5Column,
)
from mentalflow.shared.domain.models.mood_model import DEFAULT_EMOTION_WORDS, Quadrant

from ..conftest import TEMPLATE


def _rows(sheet_name: str) -> list[tuple]:
    workbook = load_workbook(TEMPLATE, read_only=True)
    try:
        return list(workbook[sheet_name].iter_rows(values_only=True))
    finally:
        workbook.close()


def test_saisies_header_matches_the_33_columns() -> None:
    header = [v for v in _rows("Saisies")[0] if v is not None]
    assert header == list(SAISIES_COLUMNS)
    assert len(SAISIES_COLUMNS) == 33


def test_mandatory_and_criteria_columns_belong_to_the_contract() -> None:
    assert {c.value for c in MANDATORY_COLUMNS} == {"date", "heure", "bonheur", "energie"}
    assert all(column.value in SAISIES_COLUMNS for column in DAY_CRITERIA_COLUMNS)
    keys = [criterion.key for criterion in DAY_CRITERIA_COLUMNS.values()]
    assert len(keys) == len(set(keys))


def test_dictionary_sheet_documents_every_column_in_order() -> None:
    documented = [row[0] for row in _rows("Dictionnaire")[1:] if row[0]]
    assert documented[: len(SAISIES_COLUMNS)] == list(SAISIES_COLUMNS)


def test_lists_sheet_matches_default_emotion_words() -> None:
    rows = _rows("Listes")[1:]
    words = {row[0]: Quadrant(row[1]) for row in rows if row[0] and row[1]}
    assert words == DEFAULT_EMOTION_WORDS


def test_who5_sheet_header() -> None:
    header = list(_rows("WHO-5")[0][:6])
    assert header == [Who5Column.DATE.value, *[c.value for c in WHO5_ITEM_COLUMNS]]
