"""Page « Réglages » : niveau de suivi, blocs de la saisie, critères du jour, mode démo, heure et données."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from mentalflow.journal.domain.interfaces.base_journal_service import JournalError
from mentalflow.shared.domain.models.mood_model import (
    CRITERION_KIND_LABELS,
    MODULE_LABELS,
    TRACKING_PRESETS,
    CriterionKind,
    TrackingLevel,
    TrackingModule,
    UserSettings,
)
from mentalflow.user_side.web import note_form, session

FORM_ID = "mf_settings_form_id"

service = session.journal()
user = session.current_user()
saved = service.settings(user)
form_id = st.session_state.get(FORM_ID, 0)
app_config = session.app_context().app_config


def _refresh(message: str) -> None:
    note_form.set_feedback(message)
    st.session_state[FORM_ID] = form_id + 1
    st.rerun()


def _switch_demo() -> None:
    session.set_demo(not session.is_demo())


st.title("Réglages")

# ---------- ce que tu notes ----------
st.header("Ce que tu notes", divider="gray")
levels = list(TrackingLevel)
level = st.radio(
    "Niveau de suivi",
    levels,
    index=levels.index(saved.level),
    format_func=lambda lv: TRACKING_PRESETS[lv].label,
    captions=[f"{p.summary} {p.time_estimate[:1].upper()}{p.time_estimate[1:]}." for p in TRACKING_PRESETS.values()],
    key=f"settings_{form_id}_level",
)
base = saved if level == saved.level else UserSettings.from_preset(user.id, level)
suffix = f"{form_id}_{level.value}"

st.markdown("**Blocs de la saisie**")
st.caption("Bonheur, énergie et la note libre sont toujours là. Le niveau choisi coche les blocs ; ajuste à ta guise.")
modules = frozenset(
    m for m in TrackingModule if st.toggle(MODULE_LABELS[m], value=base.has(m), key=f"settings_{suffix}_{m.value}")
)
criteria_keys = list(base.criteria_keys)
if TrackingModule.DAY_CRITERIA in modules:
    labels = {c.key: c.label + (" (personnel)" if c.is_personal else "") for c in service.criteria(user)}
    criteria_keys = st.multiselect(
        "Critères du jour",
        list(labels),
        default=[k for k in base.criteria_keys if k in labels],
        format_func=labels.get,
        placeholder="Aucun critère",
        select_all=False,
        key=f"settings_{suffix}_criteria",
    )
    st.caption("Ils s'affichent dans cet ordre dans la saisie. Chacun est facultatif à chaque note.")

draft = saved.model_copy(update={"level": level, "modules": modules, "criteria_keys": criteria_keys})
changed = (draft.level, draft.modules, draft.criteria_keys) != (saved.level, saved.modules, saved.criteria_keys)
with st.container(horizontal=True, vertical_alignment="center"):
    if st.button("Enregistrer les réglages", type="primary", icon=":material/check:", disabled=not changed):
        service.save_settings(draft)
        _refresh("Réglages enregistrés.")
    if changed:
        st.caption("Modifications pas encore enregistrées.")
note_form.show_feedback()

with st.expander("Ajouter un critère personnel", icon=":material/add:"):
    with st.form(f"mf-new-criterion-{form_id}", border=False):
        label = st.text_input("Nom du critère", placeholder="Par exemple : méditation (minutes)", max_chars=60)
        kind = st.selectbox("Type de valeur", list(CriterionKind), format_func=CRITERION_KIND_LABELS.get)
        add = st.form_submit_button("Ajouter", icon=":material/add:")
    if add:
        try:
            criterion = service.add_personal_criterion(user, label, kind)
        except JournalError as error:
            st.error(str(error)[:1].upper() + str(error)[1:], icon=":material/error:")
        else:
            service.save_settings(
                saved.model_copy(
                    update={
                        "criteria_keys": [*saved.criteria_keys, criterion.key],
                        "modules": saved.modules | {TrackingModule.DAY_CRITERIA},
                    }
                )
            )
            _refresh(f"Critère « {criterion.label} » ajouté à tes critères du jour.")

# ---------- mode démo ----------
st.header("Mode démo", divider="gray")
st.markdown(
    "Explore l'appli avec des données fictives, rangées dans un compte à part : tes notes ne sont ni affichées "
    "ni modifiées. Pratique pour voir les graphiques avant d'avoir des semaines de notes."
)
st.toggle(
    "Explorer avec des données fictives",
    value=session.is_demo(),
    on_change=_switch_demo,
    key=f"settings_demo_{session.is_demo()}",
)

# ---------- heure et données ----------
st.header("Heure et données", divider="gray")
st.markdown(
    f"Fuseau horaire : **{app_config.timezone}**. Une note écrite avant **{app_config.day_cutoff_hour} h** compte "
    "pour la veille."
)
st.caption("Ces deux réglages se changent dans settings/settings.yaml (timezone, day_cutoff_hour).")
location = service.storage_location()
if location.online:
    st.markdown(
        f"Tes notes sont enregistrées **en ligne**, dans ta {location.description}. L'adresse et le mot de passe de "
        "la base restent dans les secrets de l'appli, jamais dans le code. Personne d'autre ne lit tes notes, aucune "
        "alerte n'est envoyée, et l'appli n'analyse jamais le texte de tes notes."
    )
    st.caption(
        "Sauvegardes : une copie chiffrée chaque nuit sur GitHub si tu l'as configurée, et une copie sur ton "
        "ordinateur quand tu veux avec « mentalflow sauvegarder --depuis en-ligne » (voir le README)."
    )
else:
    st.markdown(
        f"Tes notes sont enregistrées sur cet ordinateur, dans **{Path(location.description.split()[-1]).name}**"
        " (dossier data du projet). Personne d'autre ne les lit, aucune alerte n'est envoyée, et l'appli n'analyse "
        "jamais le texte de tes notes."
    )
