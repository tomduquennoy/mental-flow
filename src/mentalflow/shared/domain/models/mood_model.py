"""Modèles métier de Mental Flow : les objets échangés entre les modules.

Objets Pydantic purs, sans logique de calcul (elle vit dans analysis/domain/engine).
Règle : une valeur non saisie reste None, jamais remplacée par une valeur inventée.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class EntryKind(StrEnum):
    """Type d'entrée. Une seule sorte de note depuis le 2 décembre 2026 (plus de bilan du soir)."""

    NOTE = "note"


class EntrySource(StrEnum):
    """D'où vient l'entrée : le tableur est la source de vérité en phase 1."""

    SPREADSHEET = "tableur"
    APP = "appli"
    SIMULATION = "simulation"


class Quadrant(StrEnum):
    """Quadrants plaisir x énergie (Mood Meter de Yale, modèle circumplexe)."""

    PLEASANT_HIGH = "plaisant, énergie haute"
    PLEASANT_LOW = "plaisant, énergie basse"
    UNPLEASANT_HIGH = "déplaisant, énergie haute"
    UNPLEASANT_LOW = "déplaisant, énergie basse"


# Mots d'émotion proposés par défaut (onglet Listes du tableur), rangés par quadrant.
# Chacun peut ajouter ses propres mots : ils deviennent des mots personnels.
DEFAULT_EMOTION_WORDS: dict[str, Quadrant] = {
    **dict.fromkeys(["joie", "enthousiasme", "fierté", "motivation", "amusement"], Quadrant.PLEASANT_HIGH),
    **dict.fromkeys(["calme", "sérénité", "contentement", "soulagement", "gratitude"], Quadrant.PLEASANT_LOW),
    **dict.fromkeys(["anxiété", "colère", "irritation", "frustration", "peur"], Quadrant.UNPLEASANT_HIGH),
    **dict.fromkeys(["tristesse", "épuisement", "découragement", "solitude", "vide", "ennui"], Quadrant.UNPLEASANT_LOW),
}


class CriterionKind(StrEnum):
    SCORE_0_10 = "note_0_10"
    MINUTES = "minutes"
    COUNT = "nombre"
    HOURS = "heures"
    YES_NO = "oui_non"
    CLOCK_TIME = "heure_du_jour"
    NUMBER = "nombre_libre"
    TEXT = "texte"


class Instrument(StrEnum):
    WHO5 = "WHO-5"


class User(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    name: str
    timezone: str = "Europe/Paris"


class Criterion(BaseModel):
    """Un critère du jour (sommeil, sport...). Catalogue en lignes : on en ajoute sans changer le schéma."""

    model_config = ConfigDict(frozen=True)

    key: str
    label: str
    kind: CriterionKind
    is_personal: bool = False


class CriterionValue(BaseModel):
    """Valeur d'un critère saisie sur une note. La valeur du jour est la dernière saisie ce jour-là."""

    criterion_key: str
    value_num: float | None = None
    value_text: str | None = None


class EmotionTag(BaseModel):
    word: str
    intensity: int | None = Field(default=None, ge=0, le=10)
    quadrant: Quadrant | None = None


class MajorChange(BaseModel):
    """Fiche pensées-émotions de la TCC, remplie quand la note marque un gros changement."""

    trigger_category: str | None = None
    situation: str | None = None
    thought: str | None = None
    reaction: str | None = None
    what_helped: str | None = None


class Entry(BaseModel):
    """Une note : ton état au moment où tu choisis de l'écrire."""

    id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    occurred_at: AwareDatetime  # instant réel, avec fuseau (stocké en UTC)
    local_date: date  # jour concerné (bascule à day_cutoff_hour)
    kind: EntryKind = EntryKind.NOTE
    mood: int = Field(ge=0, le=10)  # bonheur, obligatoire
    energy: int = Field(ge=0, le=10)  # énergie, obligatoire
    tension: int | None = Field(default=None, ge=0, le=10)
    note: str | None = None
    is_major_change: bool | None = None
    major_change: MajorChange | None = None
    emotions: list[EmotionTag] = Field(default_factory=list)
    criteria: list[CriterionValue] = Field(default_factory=list)
    recorded_late: bool | None = None
    source: EntrySource = EntrySource.APP
    created_at: datetime | None = None
    deleted_at: datetime | None = None


class QuestionnaireResponse(BaseModel):
    """Réponses à un questionnaire (WHO-5 en phase 1). Items manquants : None."""

    id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    instrument: Instrument = Instrument.WHO5
    answered_on: date
    items: list[int | None] = Field(min_length=1)
    source: EntrySource = EntrySource.APP


class Who5Score(BaseModel):
    answered_on: date
    raw_score: int = Field(ge=0, le=25)
    percent: int = Field(ge=0, le=100)
    is_low: bool  # sous le repère de l'OMS : à évoquer avec un professionnel


class DaySummary(BaseModel):
    """Chiffres d'un jour noté. Ils décrivent les moments notés, pas toute la journée."""

    local_date: date
    n_notes: int
    mood_mean: float
    mood_min: int
    mood_max: int
    mood_amplitude: int
    energy_mean: float
    tension_mean: float | None = None


class MessageLevel(StrEnum):
    INFO = "info"
    SUPPORT = "soutien"


class ContextMessage(BaseModel):
    """Message sobre, jamais alarmiste, qui renvoie vers un professionnel et les numéros d'aide."""

    level: MessageLevel
    reason: str
    text: str


class ImportReport(BaseModel):
    entries: list[Entry] = Field(default_factory=list)
    questionnaires: list[QuestionnaireResponse] = Field(default_factory=list)
    personal_criteria: list[Criterion] = Field(default_factory=list)
    emotion_quadrants: dict[str, Quadrant] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 2 : saisie dans l'appli
# ---------------------------------------------------------------------------

# Repères des échelles, repris du dictionnaire du tableur (mêmes mots partout).
SCALE_ANCHORS: dict[str, str] = {
    "mood": "0 = le pire état imaginable, 10 = le meilleur.",
    "energy": "0 = aucune énergie, 10 = énergie au maximum.",
    "tension": "0 = aucune tension, 10 = tension extrême.",
}

# Déclencheurs proposés pour un gros changement (onglet Listes du tableur).
TRIGGER_CATEGORIES: tuple[str, ...] = ("travail", "relation", "famille", "santé", "autre")

MAX_EMOTIONS = 3  # comme les trois colonnes émotion du tableur

# Bornes des critères du jour, les mêmes que les validations du tableur (import et saisie dans l'appli).
CRITERION_RANGES: dict[CriterionKind, tuple[float, float]] = {
    CriterionKind.SCORE_0_10: (0, 10),
    CriterionKind.MINUTES: (0, 600),
    CriterionKind.COUNT: (0, 50),
    CriterionKind.HOURS: (0, 24),
}

CRITERION_KIND_LABELS: dict[CriterionKind, str] = {
    CriterionKind.SCORE_0_10: "Note de 0 à 10",
    CriterionKind.MINUTES: "Durée en minutes",
    CriterionKind.COUNT: "Nombre (0 à 50)",
    CriterionKind.HOURS: "Durée en heures",
    CriterionKind.YES_NO: "Oui ou non",
    CriterionKind.CLOCK_TIME: "Heure de la journée",
    CriterionKind.NUMBER: "Nombre libre",
    CriterionKind.TEXT: "Texte court",
}


class TrackingModule(StrEnum):
    """Blocs facultatifs de la saisie. Bonheur, énergie et note libre sont toujours proposés."""

    TENSION = "tension"
    EMOTIONS = "emotions"
    MAJOR_CHANGE = "gros_changement"
    DAY_CRITERIA = "criteres_du_jour"
    WHO5 = "who5"


MODULE_LABELS: dict[TrackingModule, str] = {
    TrackingModule.TENSION: "Tension (0 à 10)",
    TrackingModule.EMOTIONS: "Mots d'émotion, avec leur intensité",
    TrackingModule.MAJOR_CHANGE: "Fiche TCC pour les gros changements d'humeur",
    TrackingModule.DAY_CRITERIA: "Critères du jour (sommeil, sport...)",
    TrackingModule.WHO5: "WHO-5 toutes les deux semaines",
}


class TrackingLevel(StrEnum):
    LIGHT = "leger"
    STANDARD = "standard"
    DEEP = "approfondi"


class TrackingPreset(BaseModel):
    """Niveau de suivi choisi au premier lancement. Les durées sont des estimations, à vérifier à l'usage."""

    model_config = ConfigDict(frozen=True)

    level: TrackingLevel
    label: str
    summary: str
    time_estimate: str
    modules: frozenset[TrackingModule]
    criteria_keys: tuple[str, ...]


TRACKING_PRESETS: dict[TrackingLevel, TrackingPreset] = {
    TrackingLevel.LIGHT: TrackingPreset(
        level=TrackingLevel.LIGHT,
        label="Léger",
        summary="Bonheur, énergie et, si tu veux, une phrase.",
        time_estimate="environ 20 secondes par note (estimation)",
        modules=frozenset(),
        criteria_keys=(),
    ),
    TrackingLevel.STANDARD: TrackingPreset(
        level=TrackingLevel.STANDARD,
        label="Standard",
        summary="Ajoute la tension, les mots d'émotion, quatre critères du jour et le WHO-5 toutes les deux semaines.",
        time_estimate="environ 1 minute par note, plus 2 minutes toutes les deux semaines (estimation)",
        modules=frozenset(
            {TrackingModule.TENSION, TrackingModule.EMOTIONS, TrackingModule.DAY_CRITERIA, TrackingModule.WHO5}
        ),
        criteria_keys=("sleep_quality", "activity", "sport_minutes", "social"),
    ),
    TrackingLevel.DEEP: TrackingPreset(
        level=TrackingLevel.DEEP,
        label="Approfondi",
        summary="Ajoute la fiche TCC pour les gros changements d'humeur et tous les critères du jour.",
        time_estimate="1 à 3 minutes par note, davantage pour un gros changement (estimation)",
        modules=frozenset(TrackingModule),
        criteria_keys=(
            "sleep_bedtime",
            "sleep_waketime",
            "sleep_quality",
            "activity",
            "sport_minutes",
            "music",
            "social",
            "love_life",
            "workload",
            "alcohol_drinks",
            "caffeine_cups",
            "screen_hours",
            "outdoors",
            "therapy_session",
        ),
    ),
}


class UserSettings(BaseModel):
    """Réglages d'un compte : niveau de suivi, blocs affichés, critères du jour choisis (dans l'ordre)."""

    user_id: UUID
    level: TrackingLevel = TrackingLevel.STANDARD
    modules: frozenset[TrackingModule] = Field(default_factory=frozenset)
    criteria_keys: list[str] = Field(default_factory=list)
    onboarded_at: datetime | None = None

    def has(self, module: TrackingModule) -> bool:
        return module in self.modules

    @classmethod
    def from_preset(cls, user_id: UUID, level: TrackingLevel, onboarded_at: datetime | None = None) -> UserSettings:
        preset = TRACKING_PRESETS[level]
        return cls(
            user_id=user_id,
            level=level,
            modules=preset.modules,
            criteria_keys=list(preset.criteria_keys),
            onboarded_at=onboarded_at,
        )


# WHO-5, version française du centre collaborateur de l'OMS (1999), citée par l'INSPQ ;
# libellés des réponses identiques dans la fiche INRS FRPS 43 (2019).
WHO5_INSTRUCTION = (
    "Pour chacune des cinq affirmations, indique ce qui se rapproche le plus de ce que tu as ressenti "
    "au cours des deux dernières semaines."
)
WHO5_ITEMS: tuple[str, ...] = (
    "Je me suis senti(e) bien et de bonne humeur.",
    "Je me suis senti(e) calme et tranquille.",
    "Je me suis senti(e) plein(e) d'énergie et vigoureux(se).",
    "Je me suis réveillé(e) en me sentant frais(che) et dispos(e).",
    "Ma vie quotidienne a été remplie de choses intéressantes.",
)
WHO5_CHOICES: tuple[tuple[int, str], ...] = (
    (5, "Tout le temps"),
    (4, "La plupart du temps"),
    (3, "Plus de la moitié du temps"),
    (2, "Moins de la moitié du temps"),
    (1, "De temps en temps"),
    (0, "Jamais"),
)
WHO5_INTERVAL_DAYS = 14
WHO5_NOTABLE_CHANGE = 10  # points sur 100 : écart considéré comme cliniquement pertinent (INRS FRPS 43)
