"""Éléments communs de l'appli : aide toujours visible, pied de page, messages, formats français."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from html import escape

import streamlit as st

from mentalflow.journal.domain.interfaces.base_journal_service import BaseJournalService
from mentalflow.journal.domain.models.journal_model import StorageLocation
from mentalflow.prevention.domain.models.prevention_model import PreventionInfo
from mentalflow.shared.domain.models.mood_model import ContextMessage, MessageLevel
from mentalflow.user_side.web import session

HELP_PAGE = "views/aide.py"
NOTE_PAGE = "views/nouvelle_note.py"
NOTES_PAGE = "views/mes_notes.py"
SCALE = list(range(11))  # échelles de 0 à 10, sans valeur par défaut
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
SHORT_DAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]  # fmt: skip
PLOTLY_CONFIG = {"displaylogo": False, "responsive": True, "modeBarButtonsToRemove": ["select2d", "lasso2d"]}

# Bouton « Besoin d'aide ? » fixé en bas à droite, comme dans le rapport HTML ; place libre sous le contenu.
CSS = """
<style>
.st-key-mf-aide { position: fixed; right: 1rem; bottom: 1rem; z-index: 1000; width: auto !important; }
.st-key-mf-aide a { background: #1f3a5f; border-radius: 999px; padding: 0.45rem 1rem;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2); }
.st-key-mf-aide a:hover, .st-key-mf-aide a:focus-visible { background: #16304f; outline: 3px solid #9dc8f7; }
.st-key-mf-aide a, .st-key-mf-aide a * { color: #ffffff !important; font-weight: 600; }
[data-testid="stMainBlockContainer"] { padding-bottom: 6rem; }
.mf-tel a { font-size: 1.25rem; font-weight: 700; color: #1f3a5f; }
/* Échelles de 0 à 10 : les 11 boutons tiennent sur une ligne, même sur téléphone. */
[class*="__scale"] [data-testid="stButtonGroup"] > div[data-orientation="horizontal"] { flex-wrap: nowrap;
  width: 100%; max-width: 36rem; gap: 3px; }
[class*="__scale"] [data-testid="stButtonGroup"] button { flex: 1 1 0; min-width: 0;
  padding-left: 0; padding-right: 0; justify-content: center; }
</style>
"""

# Après un enregistrement, la page remonte en haut : la confirmation et les messages se voient aussi sur téléphone.
SCROLL_TO_TOP = """
<script>
for (const selector of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]']) {
  const element = document.querySelector(selector);
  if (element) { element.scrollTo({ top: 0, behavior: "smooth" }); }
}
window.scrollTo({ top: 0, behavior: "smooth" });
</script>
"""

_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~$])")


# ---------- formats français ----------
def fr_number(value: float | None, digits: int = 1) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{digits}f}".replace(".", ",")


def long_day(day: date, today: date | None = None) -> str:
    """« jeudi 10 décembre » (avec l'année si ce n'est pas l'année en cours)."""
    text = f"{DAYS[day.weekday()]} {day.day}{'er' if day.day == 1 else ''} {MONTHS[day.month - 1]}"
    if today is not None and day.year != today.year:
        text += f" {day.year}"
    return text


def day_title(day: date, today: date) -> str:
    """« Aujourd'hui, jeudi 10 décembre », « Hier, mercredi 9 décembre » ou « lundi 7 décembre »."""
    text = long_day(day, today)
    if day == today:
        return f"Aujourd'hui, {text}"
    if (today - day).days == 1:
        return f"Hier, {text}"
    return text[0].upper() + text[1:]


def short_day(day: date) -> str:
    return f"{SHORT_DAYS[day.weekday()]} {day:%d/%m/%Y}"


def clock(moment: datetime) -> str:
    return moment.strftime("%H:%M")


def plain(text: str) -> str:
    """Texte libre affiché tel quel : ni mise en forme Markdown, ni HTML, retours à la ligne gardés."""
    return _MARKDOWN_SPECIALS.sub(r"\\\1", text).replace("\n", "  \n")


# ---------- aide toujours visible ----------
def styles() -> None:
    st.html(CSS)


def scroll_to_top() -> None:
    st.html(SCROLL_TO_TOP, unsafe_allow_javascript=True)


def help_button() -> None:
    with st.container(key="mf-aide"):
        st.page_link(HELP_PAGE, label="Besoin d'aide ?", icon=":material/support:")


def demo_banner() -> None:
    if not session.is_demo():
        return
    with st.container(border=True):
        st.markdown(
            ":material/science: **Mode démo** : tu explores des données fictives. "
            "Tes propres notes ne sont ni affichées ni modifiées."
        )
        if st.button("Quitter le mode démo", icon=":material/logout:", key="mf-quit-demo"):
            session.set_demo(False)
            st.rerun()


def footer(service: BaseJournalService) -> None:
    info = service.prevention_info()
    st.divider()
    st.caption(info.footer)
    if service.helplines_stale():
        stale_warning(info)


def stale_warning(info: PreventionInfo) -> None:
    st.warning(
        f"Les numéros d'aide n'ont pas été revérifiés depuis le {info.last_verified:%d/%m/%Y}. "
        "Revérifie-les sur santé.fr, puis mets à jour settings/helplines.yaml.",
        icon=":material/update:",
    )


def show_messages(messages: list[ContextMessage]) -> None:
    """Messages sobres : jamais d'alerte rouge, toujours un chemin vers l'aide."""
    for message in messages:
        icon = ":material/support:" if message.level is MessageLevel.SUPPORT else ":material/info:"
        st.info(message.text, icon=icon)
    if any(m.level is MessageLevel.SUPPORT for m in messages):
        st.page_link(HELP_PAGE, label="Voir les numéros d'aide", icon=":material/call:")


def helplines(info: PreventionInfo) -> None:
    for helpline in info.helplines:
        with st.container(border=True):
            st.markdown(
                f'<span class="mf-tel"><a href="{escape(helpline.href)}">{escape(helpline.number)}</a></span>'
                f" &nbsp; <strong>{escape(helpline.name)}</strong>",
                unsafe_allow_html=True,
            )
            st.caption(f"{helpline.description} · {helpline.hours}")
    st.caption(
        f"Sur téléphone, touche un numéro pour appeler. "
        f"Numéros vérifiés le {info.last_verified:%d/%m/%Y} ({info.source})."
    )


def notes_not_kept_warning(location: StorageLocation) -> None:
    """Appli hébergée sans base en ligne : les notes iraient sur le disque du serveur, effacé aux redémarrages."""
    st.warning(
        "**Tes notes ne seraient pas gardées.** Cette appli en ligne écrit sur le disque du serveur qui l'héberge "
        f"({location.description}). Sur Streamlit Community Cloud, ce disque est effacé à chaque redémarrage. "
        "Ajoute `MENTALFLOW_DATABASE_URL` dans les secrets de l'appli (README, « Mettre en ligne »), "
        "puis redémarre-la (« Reboot app »).",
        icon=":material/warning:",
    )


def storage_unavailable(error: Exception, info: PreventionInfo) -> None:
    """La base ne répond pas : expliquer quoi faire, sans trace technique, et garder les numéros d'aide."""
    st.title("Mental Flow")
    st.warning("**Mental Flow n'arrive pas à joindre ta base de données.** Tes notes ne sont pas perdues.")
    st.markdown(
        """
- **L'appli n'a pas servi depuis une semaine ?** Supabase a sans doute mis la base en pause. Ouvre
  [ton tableau de bord Supabase](https://supabase.com/dashboard), choisis le projet, clique sur **Resume project**,
  attends deux minutes, puis recharge cette page.
- **Sinon**, c'est sans doute une coupure passagère : réessaie dans une minute.
- **Tu as changé le mot de passe de la base, ou l'adresse vient d'être collée ?** Vérifie MENTALFLOW_DATABASE_URL
  dans les secrets de l'appli (le détail ci-dessous dit ce qui ne va pas), puis « Reboot app ».
"""
    )
    st.caption(f"Détail : {error}")
    if st.button("Réessayer", icon=":material/refresh:", key="mf-retry"):
        st.rerun()
    st.divider()
    st.markdown(
        "**Besoin d'aide ?** En danger, ou quelqu'un l'est : appelle le **15** ou le **112**. Idées suicidaires, "
        "pour toi ou pour un proche : le **3114**, 24 h/24, gratuit."
    )
    helplines(info)


def scale_key(key: str) -> str:
    """Clé d'une échelle de 0 à 10 : le suffixe sert au style (une seule ligne de boutons)."""
    return f"{key}__scale"


def scale(label: str, anchor: str, key: str, default: int | None = None, optional: bool = False) -> int | None:
    """Échelle de 0 à 10 en boutons : aucune valeur n'est choisie à l'avance."""
    title = f"**{label}**" + (" (facultatif)" if optional else "")
    return st.pills(f"{title} :gray[· {anchor}]", SCALE, default=default, key=scale_key(key), width="stretch")
