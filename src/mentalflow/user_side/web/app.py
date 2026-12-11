"""Appli Mental Flow, en Streamlit. Sur l'ordinateur : `uv run mentalflow appli`. En ligne : Streamlit Community Cloud.

Ce fichier ne fait que la navigation et le cadre commun à toutes les pages : bouton « Besoin d'aide ? » toujours
visible, bandeau du mode démo, rappel de prévention en bas de page. Les pages sont dans views/ et passent toutes
par le service du journal (session.journal()).
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[3])
if _SRC not in sys.path:  # en ligne, le paquet est lu dans src/ même s'il n'a pas été installé
    sys.path.insert(0, _SRC)

import streamlit as st  # noqa: E402

from mentalflow.shared.domain.models.mood_model import TrackingModule  # noqa: E402
from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError  # noqa: E402
from mentalflow.user_side.web import access, components, session  # noqa: E402

st.set_page_config(page_title="Mental Flow", page_icon=":material/water_drop:", layout="centered")
components.styles()

access.load_secrets()  # en ligne : adresse de la base et mot de passe viennent des secrets de l'appli
service = session.journal()  # ne touche pas encore la base
info = service.prevention_info()
access.require_password(info)
try:
    location = service.storage_location()  # sans requête, mais l'adresse peut être illisible
    if access.opened_from_afar() and not location.online:  # appli hébergée qui écrirait sur un disque temporaire
        components.notes_not_kept_warning(location)
    user = session.current_user()
    settings = service.settings(user)
except StorageUnavailableError as error:
    components.storage_unavailable(error, info)
    st.stop()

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
if page.title != help_page.title:  # sur la page d'aide, les numéros passent avant tout le reste
    components.help_button()
    components.demo_banner()
try:
    page.run()
except StorageUnavailableError as error:  # coupure en cours de route
    components.storage_unavailable(error, info)
    st.stop()
components.footer(service)
