"""Page « WHO-5 » : l'indice de bien-être de l'OMS, toutes les deux semaines."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from mentalflow.journal.domain.interfaces.base_journal_service import JournalError
from mentalflow.shared.domain.models.mood_model import (
    WHO5_CHOICES,
    WHO5_INSTRUCTION,
    WHO5_INTERVAL_DAYS,
    WHO5_ITEMS,
    WHO5_NOTABLE_CHANGE,
)
from mentalflow.user_side.web import components, session

RESULT = "mf_who5_result"
FORM_ID = "mf_who5_form_id"
CHOICE_LABELS = dict(WHO5_CHOICES)

service = session.journal()
user = session.current_user()
today = service.today()
status = service.who5_status(user)
form_id = st.session_state.get(FORM_ID, 0)

st.title("WHO-5")
st.caption("L'indice de bien-être de l'OMS : cinq affirmations sur les deux dernières semaines, environ 2 minutes.")

if status.last is None:
    st.info("Tu n'as pas encore rempli de WHO-5.", icon=":material/info:")
elif status.is_due:
    st.info(
        f"Ton dernier WHO-5 date du {components.long_day(status.last.answered_on, today)} : "
        "tu peux en remplir un nouveau.",
        icon=":material/event_available:",
    )
else:
    st.caption(
        f"Dernier WHO-5 le {components.long_day(status.last.answered_on, today)}. Le prochain est conseillé à "
        f"partir du {components.long_day(status.next_due, today)} : avant, les deux semaines se chevauchent."
    )

with st.form(f"mf-who5-{form_id}", border=True):
    st.markdown(WHO5_INSTRUCTION)
    answers = [
        st.radio(
            f"{number}. {item}",
            [value for value, _ in WHO5_CHOICES],
            index=None,
            format_func=CHOICE_LABELS.get,
            key=f"who5_{form_id}_{number}",
        )
        for number, item in enumerate(WHO5_ITEMS, start=1)
    ]
    answered_on = st.date_input("Date", value=today, max_value=today, format="DD/MM/YYYY", key=f"who5_{form_id}_date")
    submitted = st.form_submit_button("Enregistrer", type="primary", icon=":material/check:")

if submitted:
    missing = [str(number) for number, answer in enumerate(answers, start=1) if answer is None]
    if missing:
        st.error(
            f"Il manque une réponse (affirmation {', '.join(missing)}) : le score n'a de sens qu'avec les cinq.",
            icon=":material/error:",
        )
    else:
        try:
            st.session_state[RESULT] = service.add_who5(user, answered_on, answers)
        except JournalError as error:
            st.error(str(error)[:1].upper() + str(error)[1:], icon=":material/error:")
        else:
            st.session_state[FORM_ID] = form_id + 1
            st.rerun()

result = st.session_state.pop(RESULT, None)
if result is not None:  # sous le formulaire : là où l'on vient de cliquer
    if result.score is None:
        st.success("Réponses enregistrées.", icon=":material/check_circle:")
    else:
        score = result.score
        st.success(
            f"WHO-5 enregistré : {score.percent} sur 100 (score brut {score.raw_score} sur 25).",
            icon=":material/check_circle:",
        )
        if result.previous is not None:
            gap = score.percent - result.previous.percent
            text = (
                f"Le précédent, le {components.long_day(result.previous.answered_on, today)}, était de "
                f"{result.previous.percent} : écart de {gap:+d} points."
            )
            if abs(gap) >= WHO5_NOTABLE_CHANGE:
                text += f" Un écart de {WHO5_NOTABLE_CHANGE} points ou plus est considéré comme notable."
            st.markdown(text)
    components.show_messages(result.messages)

if status.history:
    st.subheader("Tes WHO-5")
    history = pd.DataFrame(
        {
            "Date": [components.short_day(s.answered_on) for s in reversed(status.history)],
            "Score sur 100": [s.percent for s in reversed(status.history)],
            "Score brut sur 25": [s.raw_score for s in reversed(status.history)],
        }
    )
    st.dataframe(history, hide_index=True)
    st.page_link(
        "views/tableau_de_bord.py", label="Voir la courbe dans le tableau de bord", icon=":material/monitoring:"
    )

with st.expander("À propos du WHO-5", icon=":material/menu_book:"):
    st.markdown(
        f"""
- **Ce que c'est** : un questionnaire de bien-être de l'Organisation mondiale de la santé, en cinq affirmations
  sur les deux dernières semaines. Texte français de 1999 du centre collaborateur de l'OMS, cité par l'INSPQ ;
  mêmes réponses dans la fiche INRS FRPS 43 (2019).
- **Le score** : chaque réponse vaut de 0 (« Jamais ») à 5 (« Tout le temps ») ; la somme, sur 25, est multipliée
  par 4 pour donner un score sur 100.
- **Le repère de 50** : sous 50, le bien-être est considéré comme bas et l'OMS invite à en parler à un
  professionnel (fiche INRS FRPS 43 ; revue de Topp et coll., 2015, sur la validité du questionnaire).
- **Un écart de {WHO5_NOTABLE_CHANGE} points** entre deux questionnaires est considéré comme notable (INRS, FRPS 43).
- **Toutes les {WHO5_INTERVAL_DAYS // 7} semaines** : chaque questionnaire couvre deux semaines ; plus souvent,
  les périodes se chevauchent.
- **Limites** : c'est un outil de repérage, pas un diagnostic. Un score décrit deux semaines, pas une personne.
"""
    )
