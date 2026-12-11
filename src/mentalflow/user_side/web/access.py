"""Accès à l'appli en ligne : secrets Streamlit, mot de passe facultatif.

En ligne, le premier verrou est Streamlit : l'appli est privée et réservée à ton adresse e-mail. Le mot de passe est
un second verrou, utile parce qu'une appli déployée depuis un dépôt GitHub public est publique par défaut : si elle le
redevient par erreur (nouveau déploiement), personne ne lit tes notes sans lui.

Les numéros d'aide restent visibles sur l'écran du mot de passe : ils ne doivent jamais être derrière un verrou.
"""

from __future__ import annotations

import hmac
import os
import time
from urllib.parse import urlsplit

import streamlit as st
from dotenv import dotenv_values

from mentalflow.prevention.domain.models.prevention_model import PreventionInfo
from mentalflow.shared.config.config import PROJECT_ROOT
from mentalflow.user_side.web import components

DATABASE_ENV = "MENTALFLOW_DATABASE_URL"
PASSWORD_ENV = "MENTALFLOW_APP_PASSWORD"
SECRET_NAMES = (DATABASE_ENV, PASSWORD_ENV)
ENV_FILE = PROJECT_ROOT / ".env"
UNLOCKED = "mf_unlocked"
WRONG_PASSWORD_DELAY = 1.5  # secondes : ralentit les essais au hasard
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def load_secrets() -> None:
    """Adresse de la base et mot de passe, rangés dans l'environnement pour le reste de l'appli.

    Ordre de priorité : variable déjà définie, puis fichier .env de l'ordinateur (même vide), puis secrets Streamlit
    (réglages de l'appli en ligne, ou .streamlit/secrets.toml). Sur ton ordinateur, le .env garde donc la main ;
    en ligne, il n'y a pas de .env et les secrets s'appliquent.
    """
    local = dotenv_values(ENV_FILE) if ENV_FILE.is_file() else {}
    for name in SECRET_NAMES:
        if os.environ.get(name):
            continue
        if name in local:
            os.environ[name] = local[name] or ""
            continue
        try:
            value = st.secrets.get(name)
        except FileNotFoundError:  # pas de fichier de secrets : appli lancée sur l'ordinateur
            return
        if value:
            os.environ[name] = str(value)


def opened_from_afar() -> bool:
    """Vrai quand le navigateur ouvre l'appli par une autre adresse que cet ordinateur : l'appli est hébergée."""
    url = st.context.url  # adresse vue par le navigateur ; None hors navigateur (tests)
    host = urlsplit(url).hostname if url else None
    return bool(host) and host not in LOCAL_HOSTS


def require_password(info: PreventionInfo) -> None:
    """Arrête la page tant que le mot de passe n'est pas donné (seulement si MENTALFLOW_APP_PASSWORD est défini)."""
    expected = os.environ.get(PASSWORD_ENV, "")
    if not expected or st.session_state.get(UNLOCKED):
        return
    st.title("Mental Flow")
    st.markdown("Ton journal est protégé par un mot de passe.")
    with st.form("mf-login", clear_on_submit=True, enter_to_submit=True):
        given = st.text_input("Mot de passe", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Ouvrir mon journal", type="primary", icon=":material/lock_open:")
    if submitted:
        if hmac.compare_digest(given.encode("utf-8"), expected.encode("utf-8")):
            st.session_state[UNLOCKED] = True
            st.rerun()
        time.sleep(WRONG_PASSWORD_DELAY)
        st.error("Mot de passe incorrect.", icon=":material/lock:")
    _help(info)
    st.stop()


def _help(info: PreventionInfo) -> None:
    st.divider()
    st.markdown(
        "**Besoin d'aide ?** En danger, ou quelqu'un l'est : appelle le **15** ou le **112**. Idées suicidaires, "
        "pour toi ou pour un proche : le **3114**, 24 h/24, gratuit."
    )
    with st.expander("Tous les numéros d'aide", icon=":material/support:"):
        components.helplines(info)
    st.caption(info.footer)
