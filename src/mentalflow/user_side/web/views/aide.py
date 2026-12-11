"""Page « Besoin d'aide ? » : les numéros d'abord, puis ce que Mental Flow est, et n'est pas."""

from __future__ import annotations

import streamlit as st

from mentalflow.user_side.web import components, session

service = session.journal()
info = service.prevention_info()

st.title("Besoin d'aide ?")
st.markdown(
    "**En danger, ou quelqu'un l'est : appelle le 15 ou le 112.** Idées suicidaires, pour toi ou pour un proche : "
    "le **3114**, 24 h/24, gratuit."
)
components.helplines(info)
if service.helplines_stale():
    components.stale_warning(info)

st.header("Parler à quelqu'un", divider="gray")
st.markdown(
    """
- **Ta psychologue**, ou un autre professionnel qui te suit : tes notes et le rapport peuvent servir de support
  à la séance, si tu le souhaites.
- **Ton médecin traitant** : il peut t'orienter et t'aider à trouver un suivi.
- **Une personne de confiance** : en parler à un proche, c'est déjà moins porter seul.
"""
)

st.header("Ce que Mental Flow est, et n'est pas", divider="gray")
st.markdown(
    """
- C'est **un journal personnel** pour suivre ton humeur, pas un outil de soin ni de diagnostic.
- **Personne ne lit tes notes** en temps réel et **personne ne sera alerté**, même si une note est très basse.
- L'appli **n'analyse jamais le texte** de tes notes. Ses messages se basent seulement sur les chiffres : une note
  de bonheur très basse, une moyenne sur 7 jours nettement sous ton habitude, un WHO-5 sous 50.
- Les graphiques décrivent **les moments que tu as choisi de noter**, pas toute ta journée.
- Elle **ne remplace pas un suivi** par un professionnel.
"""
)
