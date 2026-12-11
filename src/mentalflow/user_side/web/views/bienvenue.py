"""Premier lancement : ce que Mental Flow est, et n'est pas, les numéros d'aide, puis le niveau de suivi."""

from __future__ import annotations

import streamlit as st

from mentalflow.shared.domain.models.mood_model import TRACKING_PRESETS, TrackingLevel, UserSettings
from mentalflow.user_side.web import components, session

service = session.journal()
user = session.current_user()
info = service.prevention_info()

st.title("Bienvenue dans Mental Flow")
st.markdown("Un journal d'humeur : tu notes ton état quand tu le décides, et tu suis son évolution.")

with st.container(border=True):
    st.subheader("Ce que Mental Flow est, et n'est pas")
    st.markdown(
        """
- C'est **un journal personnel**, pas un outil de soin ni de diagnostic.
- **Personne ne lit tes notes** en temps réel et **personne ne sera alerté**.
- Il **ne remplace pas un suivi** : si ça ne va pas, parles-en à un professionnel (psychologue, médecin traitant).
"""
    )
    st.markdown("**Urgence : 15 ou 112.** Idées suicidaires, pour toi ou pour un proche : **3114**, 24 h/24, gratuit.")
    with st.expander("Tous les numéros d'aide", icon=":material/call:"):
        components.helplines(info)

st.subheader("Ce que tu veux noter")
st.caption("Tu pourras tout changer plus tard dans Réglages. Les durées sont des estimations, à vérifier à l'usage.")
levels = list(TrackingLevel)
level = st.radio(
    "Niveau de suivi",
    levels,
    index=levels.index(TrackingLevel.STANDARD),
    format_func=lambda lv: TRACKING_PRESETS[lv].label,
    captions=[f"{p.summary} {p.time_estimate[:1].upper()}{p.time_estimate[1:]}." for p in TRACKING_PRESETS.values()],
    key="mf_welcome_level",
)

understood = st.checkbox("J'ai compris que Mental Flow ne remplace pas un professionnel.", key="mf_welcome_understood")
with st.container(horizontal=True):
    if st.button("Commencer", type="primary", icon=":material/arrow_forward:", disabled=not understood):
        service.save_settings(UserSettings.from_preset(user.id, level, onboarded_at=service.now()))
        st.rerun()
    if st.button("Explorer d'abord avec des données fictives", icon=":material/science:"):
        session.set_demo(True)
        st.rerun()
