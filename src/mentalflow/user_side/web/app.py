"""Appli Mental Flow (phase 2), en Streamlit. Lancement : `uv run mentalflow appli`.

Ce fichier ne fait que la navigation et le cadre commun à toutes les pages : bouton « Besoin d'aide ? » toujours
visible, bandeau du mode démo, rappel de prévention en bas de page. Les pages sont dans views/ et passent toutes
par le service du journal (session.journal()).
"""

from __future__ import annotations

import streamlit as st

from mentalflow.shared.domain.models.mood_model import TrackingModule
from mentalflow.user_side.web import components, session

st.set_page_config(page_title="Mental Flow", page_icon=":material/water_drop:", layout="centered")

service = session.journal()
user = session.current_user()
settings = service.settings(user)

help_page = st.Page("views/aide.py", title="Besoin d'aide ?", icon=":material/support:")
if settings.onboarded_at is None:  # premier lancement : présentation et choix du niveau de suivi
    pages = [
        st.Page("views/bienvenue.py", title="Bienvenue", icon=":material/waving_hand:", default=True),
        help_page,
    ]
else:
    journal_pages = [
        st.Page("views/nouvelle_note.py", title="Nouvelle note", icon=":material/edit_note:", default=True),
        st.Page("views/mes_notes.py", title="Mes notes", icon=":material/format_list_bulleted:"),
        st.Page("views/tableau_de_bord.py", title="Tableau de bord", icon=":material/monitoring:"),
    ]
    if settings.has(TrackingModule.WHO5):
        journal_pages.append(st.Page("views/who5.py", title="WHO-5", icon=":material/checklist:"))
    pages = [
        *journal_pages,
        st.Page("views/import_export.py", title="Importer, exporter", icon=":material/swap_horiz:"),
        st.Page("views/reglages.py", title="Réglages", icon=":material/settings:"),
        help_page,
    ]

page = st.navigation(pages, position="top")
components.styles()
if page.title != help_page.title:  # sur la page d'aide, les numéros passent avant tout le reste
    components.help_button()
    components.demo_banner()
page.run()
components.footer(service)
