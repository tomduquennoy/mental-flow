"""Page « Importer, exporter » : le tableur (avec un aperçu avant de remplacer quoi que ce soit) et les exports."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import streamlit as st

from mentalflow.importers.domain.interfaces.base_importer import ImportFormatError
from mentalflow.journal.domain.models.journal_model import ImportSummary
from mentalflow.shared.config.config import PROJECT_ROOT
from mentalflow.user_side.web import components, note_form, session

TEMPLATE = PROJECT_ROOT / "templates" / "mental-flow-modele-saisie-v2.xlsx"
UPLOAD_ID = "mf_upload_id"
MAX_WARNINGS = 30

service = session.journal()
user = session.current_user()
today = service.today()
demo = session.is_demo()
upload_id = st.session_state.get(UPLOAD_ID, 0)


def _read(uploaded, action) -> ImportSummary:  # noqa: ANN001 - fichier envoyé par Streamlit
    """Le lecteur du tableur attend un chemin : copie temporaire, effacée aussitôt après."""
    handle, name = tempfile.mkstemp(suffix=".xlsx")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(uploaded.getvalue())
        return action(Path(name))
    finally:
        Path(name).unlink(missing_ok=True)


def _period(summary: ImportSummary) -> str:
    if summary.first_day is None:
        return "aucun jour noté"
    return f"du {summary.first_day:%d/%m/%Y} au {summary.last_day:%d/%m/%Y}"


st.title("Importer, exporter")
note_form.show_feedback()

st.header("Importer ton tableur", divider="gray")
st.markdown(
    "Le tableur reste la référence pour les notes qu'il contient : un nouvel import **remplace** les notes du "
    "tableur importées la fois précédente. Les notes écrites dans l'appli ne sont jamais touchées."
)
if demo:
    st.info("L'import est désactivé en mode démo : il irait dans ton propre compte.", icon=":material/science:")
uploaded = st.file_uploader(
    "Ton tableur (.xlsx, modèle v2)", type=["xlsx"], disabled=demo, key=f"mf_upload_{upload_id}"
)
if uploaded is not None and not demo:
    try:
        preview = _read(uploaded, service.preview_import)
    except ImportFormatError as error:
        st.error(f"Ce fichier ne peut pas être importé : {error}", icon=":material/error:")
    else:
        with st.container(border=True):
            st.markdown(
                f"**Aperçu** : {preview.n_entries} notes sur {preview.n_noted_days} jours ({_period(preview)}), "
                f"{preview.n_questionnaires} WHO-5."
            )
            if preview.personal_criteria:
                st.markdown("Critères personnels reconnus : " + ", ".join(preview.personal_criteria) + ".")
            if preview.warnings:
                with st.expander(f"{len(preview.warnings)} remarque(s) sur le fichier", icon=":material/warning:"):
                    for warning in preview.warnings[:MAX_WARNINGS]:
                        st.markdown(f"- {components.plain(warning)}")
                    if len(preview.warnings) > MAX_WARNINGS:
                        st.caption(f"... et {len(preview.warnings) - MAX_WARNINGS} autre(s).")
            nothing = preview.n_entries == 0 and preview.n_questionnaires == 0
            if nothing:
                st.error("Aucune note ni aucun WHO-5 valide : rien ne sera importé.", icon=":material/error:")
            elif preview.n_replaced:
                st.warning(
                    f"Cet import remplacera les {preview.n_replaced} notes importées la dernière fois depuis le "
                    "tableur. Les notes écrites dans l'appli ne bougent pas.",
                    icon=":material/sync:",
                )
            if st.button("Importer ce fichier", type="primary", icon=":material/upload:", disabled=nothing):
                try:
                    summary = _read(uploaded, service.import_file)
                except ImportFormatError as error:
                    st.error(f"Import impossible : {error}", icon=":material/error:")
                else:
                    note_form.set_feedback(
                        f"Import terminé : {summary.n_entries} notes sur {summary.n_noted_days} jours "
                        f"({_period(summary)}), {summary.n_questionnaires} WHO-5."
                    )
                    st.session_state[UPLOAD_ID] = upload_id + 1
                    st.rerun()
if TEMPLATE.exists():
    st.download_button(
        "Télécharger le modèle de tableur vide",
        data=TEMPLATE.read_bytes(),
        file_name=TEMPLATE.name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/table:",
        on_click="ignore",
    )

st.header("Exporter", divider="gray")
st.markdown(
    "**CSV** : tes notes (mêmes colonnes que le tableur), les chiffres de chaque jour et tes WHO-5, dans une archive "
    "zip. **Rapport** : les graphiques et le tableau des jours dans un seul fichier HTML, lisible sans connexion."
)
prefix = "mentalflow-simulation" if demo else "mentalflow"
with st.container(horizontal=True):
    st.download_button(
        "Télécharger les CSV (zip)",
        data=lambda: service.export_archive(user),
        file_name=f"{prefix}-export-{today:%Y-%m-%d}.zip",
        mime="application/zip",
        icon=":material/download:",
        on_click="ignore",
    )
    st.download_button(
        "Télécharger le rapport (HTML)",
        data=lambda: service.report_html(user),
        file_name=f"{prefix}-rapport-{today:%Y-%m-%d}.html",
        mime="text/html",
        icon=":material/download:",
        on_click="ignore",
    )
st.caption(
    "Ces fichiers contiennent tes notes personnelles : garde-les pour toi, ou partage-les en connaissance de cause."
)
