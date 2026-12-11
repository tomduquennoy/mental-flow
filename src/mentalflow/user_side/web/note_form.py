"""Formulaire d'une note : création (moment = maintenant par défaut) et modification d'une note existante.

Aucune valeur n'est choisie à l'avance : bonheur et énergie se choisissent à chaque note.
Chaque formulaire a un numéro, repris dans la clé des champs : après l'enregistrement, tout repart à vide.
En modification, un bloc masqué par les réglages garde les valeurs de la note telles quelles.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from uuid import UUID

import streamlit as st

from mentalflow.journal.domain.interfaces.base_journal_service import BaseJournalService, JournalError
from mentalflow.journal.domain.models.journal_model import NoteDraft, NoteResult
from mentalflow.shared.domain.engine.criterion_values import (
    CriterionValueError,
    InputValue,
    criterion_input,
    criterion_value,
)
from mentalflow.shared.domain.models.mood_model import (
    CRITERION_RANGES,
    MAX_EMOTIONS,
    SCALE_ANCHORS,
    TRIGGER_CATEGORIES,
    ContextMessage,
    Criterion,
    CriterionKind,
    CriterionValue,
    EmotionTag,
    Entry,
    EntrySource,
    MajorChange,
    Quadrant,
    TrackingModule,
    User,
    UserSettings,
)
from mentalflow.user_side.web import components

FORM_ID = "mf_note_form_id"
EDIT_ID = "mf_edit_entry_id"
FEEDBACK = "mf_note_feedback"
QUADRANTS = list(Quadrant)


# ---------- état du formulaire ----------
def _key(name: str) -> str:
    return f"note{st.session_state.get(FORM_ID, 0)}_{name}"


def new_form() -> None:
    """Formulaire vierge : de nouvelles clés, donc aucune valeur gardée de la saisie précédente."""
    st.session_state[FORM_ID] = st.session_state.get(FORM_ID, 0) + 1


def start_edit(entry_id: UUID) -> None:
    st.session_state[EDIT_ID] = str(entry_id)
    new_form()


def stop_edit() -> None:
    st.session_state.pop(EDIT_ID, None)
    new_form()


def edited_entry(service: BaseJournalService, user: User) -> Entry | None:
    raw = st.session_state.get(EDIT_ID)
    if not raw:
        return None
    entry = service.get_note(user, UUID(raw))
    if entry is None:  # supprimée entre-temps, ou autre compte (mode démo)
        stop_edit()
    return entry


def set_feedback(text: str, messages: Sequence[ContextMessage] = ()) -> None:
    st.session_state[FEEDBACK] = (text, list(messages))


def show_feedback(scroll_to_top: bool = False) -> None:
    """Confirmation de la dernière action, affichée une seule fois, avec les messages de prévention éventuels."""
    feedback = st.session_state.pop(FEEDBACK, None)
    if feedback:
        text, messages = feedback
        st.success(text, icon=":material/check_circle:")
        components.show_messages(messages)
        if scroll_to_top:
            components.scroll_to_top()


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


# ---------- blocs du formulaire ----------
def _moment(service: BaseJournalService, entry: Entry | None) -> tuple[datetime | None, date]:
    """Moment décrit (None : maintenant, à l'enregistrement) et jour auquel la note compte."""
    now = service.now()
    tz = now.tzinfo
    if entry is None:
        use_now = st.toggle(
            "Maintenant",
            value=True,
            key=_key("now"),
            help="Désactive pour décrire un moment passé : la note sera marquée « écrite après coup » "
            "si ce moment date de plus d'une heure.",
        )
        if use_now:
            today = service.today()
            if today != now.date():
                st.caption(
                    f"Il est {components.clock(now)} : avant 4 h, la note compte pour la veille, "
                    f"{components.long_day(today)}."
                )
            return None, today
        default = now.replace(second=0, microsecond=0)
    else:
        default = entry.occurred_at.astimezone(tz)
    col_day, col_time = st.columns(2)
    day = col_day.date_input("Jour", value=default.date(), max_value=now.date(), format="DD/MM/YYYY", key=_key("day"))
    clock = col_time.time_input(
        "Heure", value=default.time().replace(second=0, microsecond=0), step=timedelta(minutes=5), key=_key("time")
    )
    moment = datetime.combine(day, clock, tzinfo=tz)
    if entry is not None and moment == default.replace(second=0, microsecond=0):
        moment = entry.occurred_at  # même minute : on garde l'instant exact d'origine
    counted = service.day_of(moment)
    if counted != day:
        st.caption(f"Avant 4 h, la note compte pour la veille : {components.long_day(counted)}.")
    return moment, counted


def _emotions(service: BaseJournalService, user: User, entry: Entry | None) -> list[EmotionTag]:
    words = service.emotion_words(user)
    existing = {tag.word: tag for tag in entry.emotions} if entry else {}

    def order(word: str) -> tuple[int, str]:
        quadrant = words.get(word)
        return (QUADRANTS.index(quadrant) if quadrant in QUADRANTS else len(QUADRANTS), word)

    options = sorted(set(words) | set(existing), key=order)
    with st.expander("Mots d'émotion (facultatif)", expanded=bool(existing), icon=":material/mood:"):
        st.caption(f"Jusqu'à {MAX_EMOTIONS} mots. Tape un mot absent de la liste pour l'ajouter à tes mots.")
        chosen = st.multiselect(
            "Émotions",
            options,
            default=list(existing),
            max_selections=MAX_EMOTIONS,
            accept_new_options=True,
            select_all=False,
            placeholder="Choisis ou tape un mot",
            key=_key("emotions"),
        )
        tags: list[EmotionTag] = []
        for word in chosen:
            clean = word.strip().lower()
            if not clean:
                continue
            before = existing.get(clean)
            intensity = st.pills(
                f"Intensité de « {clean} » (0 à 10, facultatif)",
                components.SCALE,
                default=before.intensity if before else None,
                key=components.scale_key(_key(f"intensity_{clean}")),
                width="stretch",
            )
            quadrant = before.quadrant if before else None
            if clean not in words:
                quadrant = st.selectbox(
                    f"Famille de « {clean} » (facultatif)",
                    QUADRANTS,
                    index=QUADRANTS.index(quadrant) if quadrant in QUADRANTS else None,
                    format_func=lambda q: _sentence(q.value),
                    placeholder="Plaisant ou déplaisant, énergie haute ou basse",
                    key=_key(f"quadrant_{clean}"),
                )
            tags.append(EmotionTag(word=clean, intensity=intensity, quadrant=quadrant))
    return tags


def _major_change(entry: Entry | None) -> tuple[bool | None, MajorChange | None]:
    flagged_before = bool(entry and entry.is_major_change)
    change = entry.major_change if entry and entry.major_change else MajorChange()
    with st.expander("Gros changement d'humeur (facultatif)", expanded=flagged_before, icon=":material/swap_vert:"):
        flagged = st.toggle("Cette note marque un gros changement d'humeur", value=flagged_before, key=_key("major"))
        if not flagged:
            st.caption("Active-le pour remplir la fiche de la TCC : situation, pensée, réaction, ce qui a aidé.")
            return (False if entry is not None and entry.is_major_change is False else None), None
        triggers = list(TRIGGER_CATEGORIES)
        if change.trigger_category and change.trigger_category not in triggers:
            triggers.append(change.trigger_category)  # valeur venue du tableur : gardée telle quelle
        trigger = st.pills("Déclencheur", triggers, default=change.trigger_category, key=_key("trigger"))
        fields = {
            "situation": ("Situation", "Où, quand, avec qui, ce qui s'est passé."),
            "thought": ("Pensée", "Ce qui t'est passé par la tête à ce moment-là."),
            "reaction": ("Réaction", "Ce que tu as ressenti, dans ton corps aussi, et ce que tu as fait."),
            "what_helped": ("Ce qui a aidé", "Même un peu. Rien, c'est une réponse possible."),
        }
        texts = {
            name: st.text_area(
                label, value=getattr(change, name) or "", placeholder=hint, height=80, max_chars=2000, key=_key(name)
            )
            for name, (label, hint) in fields.items()
        }
        return True, MajorChange(trigger_category=trigger, **texts)


def _criterion_widget(criterion: Criterion, value: InputValue, key: str) -> InputValue:
    label = criterion.label
    match criterion.kind:
        case CriterionKind.SCORE_0_10:
            return st.pills(label, components.SCALE, default=value, key=components.scale_key(key), width="stretch")
        case CriterionKind.MINUTES | CriterionKind.COUNT:
            low, high = CRITERION_RANGES[criterion.kind]
            step = 5 if criterion.kind is CriterionKind.MINUTES else 1
            return st.number_input(label, int(low), int(high), value=value, step=step, placeholder="vide", key=key)
        case CriterionKind.HOURS:
            low, high = CRITERION_RANGES[criterion.kind]
            shown = None if value is None else float(value)
            return st.number_input(
                label, float(low), float(high), value=shown, step=0.5, format="%.1f", placeholder="vide", key=key
            )
        case CriterionKind.YES_NO:
            default = None if value is None else ("oui" if value else "non")
            choice = st.pills(label, ["oui", "non"], default=default, key=key)
            return None if choice is None else choice == "oui"
        case CriterionKind.CLOCK_TIME:
            return st.time_input(label, value=value, step=timedelta(minutes=15), key=key)
        case CriterionKind.NUMBER:
            shown = None if value is None else float(value)
            return st.number_input(label, value=shown, placeholder="vide", key=key)
        case _:
            return st.text_input(label, value=value or "", max_chars=200, key=key)


def _criteria(
    service: BaseJournalService, user: User, settings: UserSettings, entry: Entry | None, day: date
) -> list[CriterionValue]:
    catalogue = {c.key: c for c in service.criteria(user)}
    own = {v.criterion_key: v for v in entry.criteria} if entry else {}
    keys = list(settings.criteria_keys) if settings.has(TrackingModule.DAY_CRITERIA) else []
    keys += [k for k in own if k not in keys]
    shown = [catalogue[k] for k in keys if k in catalogue]
    kept = [v for k, v in own.items() if k not in catalogue]  # critère inconnu du catalogue : gardé tel quel
    if not shown:
        return kept
    prefill = own if entry else service.day_values(user, day)
    values: list[CriterionValue] = list(kept)
    with st.expander("Critères du jour (facultatif)", expanded=bool(own), icon=":material/tune:"):
        if entry is None:
            st.caption(
                "Une valeur par jour : la dernière saisie du jour compte. Les valeurs déjà notées ce jour-là sont "
                "pré-remplies ; seules celles que tu changes sont enregistrées avec cette note."
            )
        else:
            st.caption("Valeurs enregistrées avec cette note. Pour le jour, la dernière saisie compte.")
        for criterion in shown:
            before = criterion_input(criterion, prefill.get(criterion.key))
            raw = _criterion_widget(criterion, before, _key(f"crit_{day.isoformat()}_{criterion.key}"))
            if entry is None and raw == before:
                continue  # rien de nouveau pour ce jour
            try:
                value = criterion_value(criterion, raw)
            except CriterionValueError as error:
                st.warning(str(error))
                continue
            if value is not None:
                values.append(value)
    return values


# ---------- formulaire complet ----------
def render(service: BaseJournalService, user: User, settings: UserSettings, entry: Entry | None) -> None:
    if entry is not None and entry.source is EntrySource.SPREADSHEET:
        st.warning(
            "Cette note vient du tableur : le prochain import du tableur remplacera cette modification.",
            icon=":material/table:",
        )
    moment, day = _moment(service, entry)

    mood = components.scale("Bonheur", SCALE_ANCHORS["mood"], _key("mood"), entry.mood if entry else None)
    energy = components.scale("Énergie", SCALE_ANCHORS["energy"], _key("energy"), entry.energy if entry else None)
    tension = entry.tension if entry else None
    if settings.has(TrackingModule.TENSION) or tension is not None:
        tension = components.scale("Tension", SCALE_ANCHORS["tension"], _key("tension"), tension, optional=True)

    note = st.text_area(
        "Note (facultatif)",
        value=(entry.note if entry else None) or "",
        placeholder="Ce qui se passe, ce que tu ressens. Une phrase suffit.",
        height=100,
        max_chars=4000,
        key=_key("note"),
    )

    emotions = entry.emotions if entry else []
    if settings.has(TrackingModule.EMOTIONS) or emotions:
        emotions = _emotions(service, user, entry)
    is_change = entry.is_major_change if entry else None
    change = entry.major_change if entry else None
    if settings.has(TrackingModule.MAJOR_CHANGE) or is_change:
        is_change, change = _major_change(entry)
    criteria = _criteria(service, user, settings, entry, day)

    late = None
    if entry is not None:
        late = st.checkbox(
            "Écrite après coup",
            value=bool(entry.recorded_late),
            help="La note décrit un moment passé et a été écrite plus tard.",
            key=_key("late"),
        )

    with st.container(horizontal=True):
        save = st.button(
            "Enregistrer les modifications" if entry else "Enregistrer la note",
            type="primary",
            icon=":material/check:",
            key=_key("save"),
        )
        if entry is not None and st.button("Annuler", key=_key("cancel")):
            stop_edit()
            st.switch_page(components.NOTES_PAGE)
    if not save:
        return
    if mood is None or energy is None:
        st.error("Choisis ton bonheur et ton énergie, de 0 à 10, avant d'enregistrer.", icon=":material/error:")
        return
    draft = NoteDraft(
        occurred_at=moment,
        mood=mood,
        energy=energy,
        tension=tension,
        note=note,
        emotions=emotions,
        is_major_change=is_change,
        major_change=change,
        criteria=criteria,
        recorded_late=late,
    )
    try:
        result = service.update_note(user, entry.id, draft) if entry else service.add_note(user, draft)
    except JournalError as error:
        st.error(_sentence(str(error)), icon=":material/error:")
        return
    _after_save(service, result, edited=entry is not None)


def _after_save(service: BaseJournalService, result: NoteResult, edited: bool) -> None:
    saved = result.entry
    local = saved.occurred_at.astimezone(service.now().tzinfo)
    when = f"{components.long_day(saved.local_date)}, {components.clock(local)}"
    set_feedback(f"Note {'modifiée' if edited else 'enregistrée'} : {when}.", result.messages)
    if edited:
        stop_edit()
        st.switch_page(components.NOTES_PAGE)
    new_form()
    st.rerun()
