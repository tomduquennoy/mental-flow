"""Noms de colonnes de Mental Flow : le contrat entre le tableur, la base et les exports.

Les colonnes de l'onglet Saisies ne doivent pas être renommées : l'import s'appuie dessus.
Tout changement ici doit suivre le tableur (tools/build_template.py) et inversement.
"""

from __future__ import annotations

from enum import StrEnum

from mentalflow.shared.domain.models.mood_model import Criterion, CriterionKind


class SaisiesColumn(StrEnum):
    """Onglet « Saisies » du tableur v2 : une ligne par note, 33 colonnes."""

    DATE = "date"
    HEURE = "heure"
    BONHEUR = "bonheur"
    ENERGIE = "energie"
    TENSION = "tension"
    NOTE = "note"
    GROS_CHANGEMENT = "gros_changement"
    DECLENCHEUR = "declencheur"
    SITUATION = "situation"
    PENSEE = "pensee"
    REACTION = "reaction"
    CE_QUI_A_AIDE = "ce_qui_a_aide"
    EMOTION_1 = "emotion_1"
    INTENSITE_1 = "intensite_1"
    EMOTION_2 = "emotion_2"
    INTENSITE_2 = "intensite_2"
    EMOTION_3 = "emotion_3"
    INTENSITE_3 = "intensite_3"
    SOMMEIL_COUCHER = "sommeil_coucher"
    SOMMEIL_LEVER = "sommeil_lever"
    SOMMEIL_QUALITE = "sommeil_qualite"
    ACTIF = "actif"
    SPORT_MINUTES = "sport_minutes"
    MUSIQUE = "musique"
    SOCIAL = "social"
    VIE_SENTIMENTALE = "vie_sentimentale"
    CHARGE_TRAVAIL = "charge_travail"
    ALCOOL_VERRES = "alcool_verres"
    CAFEINE_TASSES = "cafeine_tasses"
    ECRAN_HEURES = "ecran_heures"
    DEHORS = "dehors"
    SEANCE_PSY = "seance_psy"
    SAISI_APRES_COUP = "saisi_apres_coup"


SAISIES_COLUMNS: tuple[str, ...] = tuple(c.value for c in SaisiesColumn)
MANDATORY_COLUMNS: tuple[SaisiesColumn, ...] = (
    SaisiesColumn.DATE,
    SaisiesColumn.HEURE,
    SaisiesColumn.BONHEUR,
    SaisiesColumn.ENERGIE,
)
EMOTION_COLUMNS: tuple[tuple[SaisiesColumn, SaisiesColumn], ...] = (
    (SaisiesColumn.EMOTION_1, SaisiesColumn.INTENSITE_1),
    (SaisiesColumn.EMOTION_2, SaisiesColumn.INTENSITE_2),
    (SaisiesColumn.EMOTION_3, SaisiesColumn.INTENSITE_3),
)
MAJOR_CHANGE_COLUMNS: dict[SaisiesColumn, str] = {
    SaisiesColumn.DECLENCHEUR: "trigger_category",
    SaisiesColumn.SITUATION: "situation",
    SaisiesColumn.PENSEE: "thought",
    SaisiesColumn.REACTION: "reaction",
    SaisiesColumn.CE_QUI_A_AIDE: "what_helped",
}

# Critères du jour : colonne du tableur -> critère du catalogue (clé stable en anglais).
DAY_CRITERIA_COLUMNS: dict[SaisiesColumn, Criterion] = {
    SaisiesColumn.SOMMEIL_COUCHER: Criterion(
        key="sleep_bedtime", label="Heure du coucher", kind=CriterionKind.CLOCK_TIME
    ),
    SaisiesColumn.SOMMEIL_LEVER: Criterion(key="sleep_waketime", label="Heure du lever", kind=CriterionKind.CLOCK_TIME),
    SaisiesColumn.SOMMEIL_QUALITE: Criterion(
        key="sleep_quality", label="Qualité du sommeil", kind=CriterionKind.SCORE_0_10
    ),
    SaisiesColumn.ACTIF: Criterion(key="activity", label="Journée active", kind=CriterionKind.SCORE_0_10),
    SaisiesColumn.SPORT_MINUTES: Criterion(key="sport_minutes", label="Sport (minutes)", kind=CriterionKind.MINUTES),
    SaisiesColumn.MUSIQUE: Criterion(key="music", label="Musique", kind=CriterionKind.YES_NO),
    SaisiesColumn.SOCIAL: Criterion(key="social", label="Interactions sociales", kind=CriterionKind.SCORE_0_10),
    SaisiesColumn.VIE_SENTIMENTALE: Criterion(key="love_life", label="Vie sentimentale", kind=CriterionKind.SCORE_0_10),
    SaisiesColumn.CHARGE_TRAVAIL: Criterion(key="workload", label="Charge de travail", kind=CriterionKind.SCORE_0_10),
    SaisiesColumn.ALCOOL_VERRES: Criterion(key="alcohol_drinks", label="Verres d'alcool", kind=CriterionKind.COUNT),
    SaisiesColumn.CAFEINE_TASSES: Criterion(key="caffeine_cups", label="Boissons caféinées", kind=CriterionKind.COUNT),
    SaisiesColumn.ECRAN_HEURES: Criterion(
        key="screen_hours", label="Écran de loisir (heures)", kind=CriterionKind.HOURS
    ),
    SaisiesColumn.DEHORS: Criterion(key="outdoors", label="Dehors à la lumière du jour", kind=CriterionKind.YES_NO),
    SaisiesColumn.SEANCE_PSY: Criterion(
        key="therapy_session", label="Séance avec la psychologue", kind=CriterionKind.YES_NO
    ),
}
DEFAULT_CRITERIA: tuple[Criterion, ...] = tuple(DAY_CRITERIA_COLUMNS.values())
CRITERION_KEY_TO_COLUMN: dict[str, str] = {c.key: col.value for col, c in DAY_CRITERIA_COLUMNS.items()}


class Who5Column(StrEnum):
    """Onglet « WHO-5 » : les colonnes calculées du tableur ne sont pas importées (recalculées)."""

    DATE = "date"
    WHO1 = "who1"
    WHO2 = "who2"
    WHO3 = "who3"
    WHO4 = "who4"
    WHO5 = "who5"


WHO5_ITEM_COLUMNS: tuple[Who5Column, ...] = (
    Who5Column.WHO1,
    Who5Column.WHO2,
    Who5Column.WHO3,
    Who5Column.WHO4,
    Who5Column.WHO5,
)


class ListesColumn(StrEnum):
    EMOTION = "emotion"
    QUADRANT = "quadrant"


class DailyColumn(StrEnum):
    """Export des chiffres du jour (CSV pour l'analyse par LLM, phase 6)."""

    DATE = "date"
    NB_NOTES = "nb_notes"
    BONHEUR_MOYEN = "bonheur_moyen"
    BONHEUR_MIN = "bonheur_min"
    BONHEUR_MAX = "bonheur_max"
    AMPLITUDE = "amplitude"
    ENERGIE_MOYENNE = "energie_moyenne"
    TENSION_MOYENNE = "tension_moyenne"


class Who5ExportColumn(StrEnum):
    DATE = "date"
    SCORE_BRUT = "score_brut"
    SCORE_SUR_100 = "score_sur_100"
    SOUS_REPERE_OMS = "sous_repere_oms"


YES = "oui"
NO = "non"
