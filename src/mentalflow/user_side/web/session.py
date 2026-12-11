"""État de la session Streamlit : contexte de l'appli (construit une fois), compte affiché, mode démo."""

from __future__ import annotations

import os
from datetime import timedelta

import streamlit as st

from mentalflow.initializer import AppContext, get_app_context
from mentalflow.journal.domain.interfaces.base_journal_service import BaseJournalService
from mentalflow.shared.domain.models.mood_model import User

SETTINGS_ENV = "MENTALFLOW_SETTINGS"  # chemin des réglages transmis par `mentalflow appli --settings`
DEMO = "mf_demo"
DEMO_READY = "mf_demo_ready"
DEMO_MAX_AGE_DAYS = 3  # données fictives recréées si elles s'arrêtent avant


@st.cache_resource(show_spinner=False)
def _context(settings_path: str | None) -> AppContext:
    return get_app_context(settings_path)


def app_context() -> AppContext:
    return _context(os.environ.get(SETTINGS_ENV) or None)


def journal() -> BaseJournalService:
    return app_context().journal


def is_demo() -> bool:
    return bool(st.session_state.get(DEMO, False))


def set_demo(enabled: bool) -> None:
    st.session_state[DEMO] = enabled


def current_user() -> User:
    """Compte affiché : le tien, ou le compte « simulation » en mode démo (créé avec des données fictives)."""
    service = journal()
    if not is_demo():
        return service.account()
    demo = service.account(simulation=True)
    if not st.session_state.get(DEMO_READY):
        if not service.list_notes(demo, start=service.today() - timedelta(days=DEMO_MAX_AGE_DAYS)):
            with st.spinner("Création des données fictives..."):
                service.simulate()
        st.session_state[DEMO_READY] = True
    return demo
