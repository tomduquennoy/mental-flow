"""Page « Nouvelle note » : ton état au moment où tu choisis de l'écrire (et modification d'une note)."""

from __future__ import annotations

import streamlit as st

from mentalflow.user_side.web import components, note_form, session

service = session.journal()
user = session.current_user()
settings = service.settings(user)
entry = note_form.edited_entry(service, user)
app_timezone = str(service.now().tzinfo)

if entry is None:
    st.title("Nouvelle note")
    st.caption("Ton état maintenant. Plusieurs notes par jour, une seule ou aucune : c'est toi qui choisis.")
else:
    local = entry.occurred_at.astimezone(service.now().tzinfo)
    st.title("Modifier une note")
    st.caption(f"Note du {components.long_day(entry.local_date)}, {components.clock(local)}.")

note_form.show_feedback(scroll_to_top=True)

browser_timezone = st.context.timezone
if browser_timezone and browser_timezone != app_timezone:
    st.caption(
        f"Ton appareil est réglé sur le fuseau {browser_timezone} ; Mental Flow compte les heures en "
        f"{app_timezone} (réglage timezone de settings/settings.yaml)."
    )

note_form.render(service, user, settings, entry)
