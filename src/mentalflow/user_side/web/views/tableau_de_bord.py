"""Page « Tableau de bord » : les mêmes graphiques que le rapport HTML, sur la période choisie."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from mentalflow.user_side.web import components, session

PERIODS = {30: "30 jours", 90: "3 mois", 180: "6 mois", 0: "Tout"}
TABLE_DAYS = 30

service = session.journal()
user = session.current_user()
today = service.today()

st.title("Tableau de bord")
period = st.segmented_control(
    "Période", list(PERIODS), format_func=PERIODS.get, default=90, required=True, key="mf_dashboard_period"
)
start = today - timedelta(days=period - 1) if period else None
dashboard = service.dashboard(user, start)
components.show_messages(dashboard.messages)

if dashboard.notes.empty:
    st.info("Pas encore de note sur cette période : les graphiques apparaîtront avec tes premières notes.")
    st.page_link(components.NOTE_PAGE, label="Écrire une note", icon=":material/edit_note:")
else:
    daily = dashboard.daily
    noted = daily[daily["n_notes"] > 0]
    with st.container(horizontal=True):
        st.metric("Jours notés", f"{len(noted)} sur {len(daily)}", border=True)
        st.metric("Notes", f"{len(dashboard.notes)}", border=True)
        st.metric(
            "Bonheur moyen",
            components.fr_number(noted["mood_mean"].mean() if len(noted) else None),
            help="Moyenne des jours notés, sur 10.",
            border=True,
        )
        if dashboard.who5:
            last = dashboard.who5[-1]
            st.metric("Dernier WHO-5", f"{last.percent} sur 100", help=f"Le {last.answered_on:%d/%m/%Y}.", border=True)
    st.caption("Ces chiffres décrivent les moments que tu as choisi de noter, pas toute ta journée.")

    st.subheader("Au fil des jours")
    st.caption(
        "Points pâles : chaque note, à son heure. Ligne : la moyenne du jour, avec une barre du plus bas au plus "
        "haut. Un trou dans la ligne : un jour sans note (rien n'est inventé)."
    )
    st.plotly_chart(dashboard.timeline, theme=None, config=components.PLOTLY_CONFIG, key="mf-timeline")

    st.subheader("Bonheur et énergie")
    st.caption(
        "Chaque bulle regroupe les notes qui ont le même bonheur et la même énergie : plus elle est grosse, plus "
        "il y a de notes. Les quatre coins suivent le modèle circumplexe (plaisir et énergie)."
    )
    st.plotly_chart(dashboard.circumplex, theme=None, config=components.PLOTLY_CONFIG, key="mf-circumplex")

    if dashboard.who5_figure is not None:
        st.subheader("WHO-5")
        st.caption("Bien-être des deux semaines précédant chaque questionnaire, sur 100.")
        st.plotly_chart(dashboard.who5_figure, theme=None, config=components.PLOTLY_CONFIG, key="mf-who5")

    st.subheader(f"Les {min(TABLE_DAYS, len(daily))} derniers jours")
    recent = daily.sort_values("local_date", ascending=False).head(TABLE_DAYS)
    table = pd.DataFrame(
        {
            "Jour": [components.short_day(d.date()) for d in recent["local_date"]],
            "Notes": recent["n_notes"].astype(int),
            "Bonheur moyen": recent["mood_mean"],
            "Plus bas": recent["mood_min"],
            "Plus haut": recent["mood_max"],
            "Énergie moyenne": recent["energy_mean"],
            "Tension moyenne": recent["tension_mean"],
        }
    )
    st.dataframe(
        table,
        hide_index=True,
        column_config={
            "Bonheur moyen": st.column_config.NumberColumn(format="%.1f"),
            "Plus bas": st.column_config.NumberColumn(format="%d"),
            "Plus haut": st.column_config.NumberColumn(format="%d"),
            "Énergie moyenne": st.column_config.NumberColumn(format="%.1f"),
            "Tension moyenne": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    st.caption("Une ligne vide : aucune note ce jour-là.")

    st.download_button(
        "Télécharger le rapport (HTML)",
        data=lambda: service.report_html(user, start),
        file_name=f"mentalflow{'-simulation' if session.is_demo() else ''}-rapport-{today:%Y-%m-%d}.html",
        mime="text/html",
        icon=":material/download:",
        on_click="ignore",
        help="Le même contenu dans un seul fichier, lisible sans connexion : à garder ou à montrer à ta psychologue.",
    )
