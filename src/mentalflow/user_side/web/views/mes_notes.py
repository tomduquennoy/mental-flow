"""Page « Mes notes » : les notes jour par jour, à modifier ou à supprimer (suppression annulable)."""

from __future__ import annotations

from datetime import timedelta
from itertools import groupby
from statistics import mean
from uuid import UUID

import streamlit as st

from mentalflow.shared.domain.engine.criterion_values import criterion_display
from mentalflow.shared.domain.models.mood_model import Entry, EntrySource
from mentalflow.user_side.web import components, note_form, session

LAST_DELETED = "mf_last_deleted"
MAX_SHOWN = 200
PERIODS = {7: "7 jours", 30: "30 jours", 90: "3 mois", 0: "Tout"}
CHANGE_FIELDS = {
    "trigger_category": "Déclencheur",
    "situation": "Situation",
    "thought": "Pensée",
    "reaction": "Réaction",
    "what_helped": "Ce qui a aidé",
}

service = session.journal()
user = session.current_user()
today = service.today()
timezone = service.now().tzinfo
criteria = {c.key: c for c in service.criteria(user)}


def _undo_banner() -> None:
    deleted = st.session_state.get(LAST_DELETED)
    if not deleted:
        return
    with st.container(border=True, horizontal=True, vertical_alignment="center"):
        st.markdown("Note supprimée.", width="content")
        if st.button("Annuler la suppression", icon=":material/undo:", key="mf-undo"):
            service.restore_note(user, UUID(deleted))
            st.session_state.pop(LAST_DELETED, None)
            note_form.set_feedback("Note restaurée.")
            st.rerun()
        if st.button("Fermer", type="tertiary", key="mf-undo-close"):
            st.session_state.pop(LAST_DELETED, None)
            st.rerun()


@st.dialog("Supprimer cette note ?")
def _confirm_delete(entry_id: str, label: str) -> None:
    st.markdown(f"Note du {label}. Tu pourras encore annuler la suppression en haut de la liste.")
    with st.container(horizontal=True):
        if st.button("Supprimer", type="primary", icon=":material/delete:", key="mf-confirm-delete"):
            service.delete_note(user, UUID(entry_id))
            st.session_state[LAST_DELETED] = entry_id
            st.rerun()
        if st.button("Garder la note", key="mf-keep-note"):
            st.rerun()


def _note_card(entry: Entry) -> None:
    local = entry.occurred_at.astimezone(timezone)
    from_sheet = entry.source is EntrySource.SPREADSHEET
    with st.container(border=True, gap="small"):
        first = [f"**{components.clock(local)}**", f"Bonheur **{entry.mood}**", f"Énergie **{entry.energy}**"]
        if entry.tension is not None:
            first.append(f"Tension **{entry.tension}**")
        badges = [
            text
            for shown, text in (
                (entry.is_major_change, ":violet-badge[:material/swap_vert: Gros changement]"),
                (entry.recorded_late, ":gray-badge[:material/schedule: Écrite après coup]"),
                (from_sheet, ":blue-badge[:material/table: Tableur]"),
            )
            if shown
        ]
        lines = [" · ".join(first) + ("  " + " ".join(badges) if badges else "")]
        if entry.emotions:
            words = [
                components.plain(t.word) + (f" ({t.intensity})" if t.intensity is not None else "")
                for t in entry.emotions
            ]
            lines.append("Émotions : " + ", ".join(words))
        if entry.note:
            lines.append(components.plain(entry.note))
        st.markdown("  \n".join(lines))
        if entry.criteria:
            st.caption(
                " · ".join(
                    criterion_display(criteria[v.criterion_key], v) if v.criterion_key in criteria else v.criterion_key
                    for v in entry.criteria
                )
            )
        if entry.major_change:
            with st.expander("Fiche du gros changement", icon=":material/swap_vert:"):
                for name, label in CHANGE_FIELDS.items():
                    value = getattr(entry.major_change, name)
                    if value:
                        st.markdown(f"**{label}** : {components.plain(value)}")
        if from_sheet:
            st.caption("Importée du tableur : pour la changer, modifie ton tableur puis importe-le de nouveau.")
            return
        with st.container(horizontal=True, gap="small"):
            if st.button("Modifier", icon=":material/edit:", type="tertiary", key=f"edit_{entry.id}"):
                note_form.start_edit(entry.id)
                st.switch_page(components.NOTE_PAGE)
            if st.button("Supprimer", icon=":material/delete:", type="tertiary", key=f"delete_{entry.id}"):
                _confirm_delete(str(entry.id), f"{components.long_day(entry.local_date)}, {components.clock(local)}")


st.title("Mes notes")
note_form.show_feedback(scroll_to_top=True)
_undo_banner()

period = st.segmented_control(
    "Période", list(PERIODS), format_func=PERIODS.get, default=7, required=True, key="mf_notes_period"
)
start = today - timedelta(days=period - 1) if period else None
entries = sorted(service.list_notes(user, start=start), key=lambda e: e.occurred_at, reverse=True)

if not entries:
    st.info("Aucune note sur cette période.", icon=":material/info:")
    st.page_link(components.NOTE_PAGE, label="Écrire une note", icon=":material/edit_note:")
else:
    n_days = len({e.local_date for e in entries})
    st.caption(
        f"{len(entries)} note{'s' if len(entries) > 1 else ''} sur {n_days} jour{'s' if n_days > 1 else ''} "
        "noté" + ("s." if n_days > 1 else ".")
    )
    if len(entries) > MAX_SHOWN:
        st.caption(f"Les {MAX_SHOWN} plus récentes sont affichées : choisis une période plus courte pour les autres.")
    for day, group in groupby(entries[:MAX_SHOWN], key=lambda e: e.local_date):
        notes = list(group)
        moods = [n.mood for n in notes]
        st.subheader(components.day_title(day, today), divider="gray")
        summary = (
            f"{len(notes)} note{'s' if len(notes) > 1 else ''} · bonheur moyen {components.fr_number(mean(moods))}"
        )
        if len(notes) > 1:
            summary += f" (de {min(moods)} à {max(moods)})"
        st.caption(summary)
        for entry in notes:
            _note_card(entry)
