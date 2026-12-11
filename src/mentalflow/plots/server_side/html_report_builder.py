"""Rapport HTML autonome : graphiques, tableau des jours et prévention toujours visible."""

from __future__ import annotations

import math
from html import escape

import pandas as pd
import plotly.graph_objects as go

from mentalflow.plots.domain.interfaces.base_report_builder import BaseReportBuilder
from mentalflow.plots.domain.models.plot_config import Palette
from mentalflow.plots.domain.models.report_model import ReportContext
from mentalflow.shared.domain.models.mood_model import MessageLevel

WEEKDAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
PHONE_WINDOW_DAYS = 31

CSS = f"""
:root {{ color-scheme: light; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #f7f7f5; color: {Palette.TEXT};
  font-family: system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif; line-height: 1.5; }}
main {{ max-width: 1080px; margin: 0 auto; padding: 24px 16px 64px; }}
header h1 {{ margin: 0 0 4px; font-size: 28px; }}
header p {{ margin: 0; color: {Palette.TEXT_SECONDARY}; }}
section {{ background: #fff; border: 1px solid #e6e6e6; border-radius: 12px; padding: 20px; margin-top: 20px; }}
section h2 {{ margin: 0 0 4px; font-size: 20px; }}
.caption {{ color: {Palette.TEXT_SECONDARY}; margin: 0 0 8px; font-size: 14px; }}
.help-button {{ position: fixed; top: 16px; right: 16px; z-index: 10; background: #1f3a5f; color: #fff;
  padding: 10px 16px; border-radius: 999px; text-decoration: none; font-weight: 600; box-shadow: 0 2px 8px rgba(0,0,0,.15); }}
.help-button:focus, .help-button:hover {{ background: #16304f; outline: 3px solid #9dc8f7; }}
.message {{ border-left: 4px solid #6a8caf; background: #f1f5fa; padding: 12px 16px; border-radius: 8px; margin-top: 12px; }}
.message.soutien {{ border-left-color: #1f3a5f; }}
.stale {{ border-left: 4px solid #b26b00; background: #fff6e5; padding: 12px 16px; border-radius: 8px; margin-top: 16px; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-top: 20px; }}
.tile {{ background: #fff; border: 1px solid #e6e6e6; border-radius: 12px; padding: 14px 16px; }}
.tile .label {{ color: {Palette.TEXT_SECONDARY}; font-size: 13px; }}
.tile .value {{ font-size: 28px; font-weight: 650; font-variant-numeric: tabular-nums; }}
.tile .sub {{ color: {Palette.TEXT_SECONDARY}; font-size: 13px; }}
.table-wrap {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 14px; }}
th, td {{ padding: 6px 10px; border-bottom: 1px solid #eee; text-align: right; white-space: nowrap; }}
th:first-child, td:first-child {{ text-align: left; }}
th {{ color: {Palette.TEXT_SECONDARY}; font-weight: 600; }}
tr.missing td {{ color: #9a9a9a; }}
#aide {{ border: 2px solid #1f3a5f; }}
.helplines {{ list-style: none; margin: 12px 0 8px; padding: 0; }}
.helplines li {{ padding: 10px 0; border-bottom: 1px solid #eee; }}
.helplines .number {{ font-size: 20px; font-weight: 700; white-space: nowrap; color: #1f3a5f; margin-right: 10px;
  font-variant-numeric: tabular-nums; }}
.helplines .name {{ font-weight: 600; }}
.helplines .details {{ display: block; color: {Palette.TEXT_SECONDARY}; font-size: 14px; }}
footer {{ margin-top: 24px; color: {Palette.TEXT_SECONDARY}; font-size: 14px; text-align: center; }}
@media (max-width: 600px) {{ .help-button {{ top: auto; bottom: 16px; }} main {{ padding-bottom: 96px; }} }}
"""


def _fr(value: float | None, digits: int = 1) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{digits}f}".replace(".", ",")


def _day(ts: pd.Timestamp) -> str:
    return f"{WEEKDAYS[ts.weekday()]} {ts:%d/%m/%Y}"


class HtmlReportBuilder(BaseReportBuilder):
    def build(self, context: ReportContext) -> str:
        figures: list[tuple[str, str, str, go.Figure]] = [
            (
                "Au fil des jours",
                "Points pâles : tes notes, à leur heure. Ligne : la moyenne du jour, avec une barre du plus bas au plus haut. "
                "Un jour sans note laisse un trou : aucune valeur n'est inventée.",
                "timeline",
                self._plotter.timeline_figure(context.notes, context.daily),
            ),
            (
                "Bonheur et énergie",
                "Chaque bulle regroupe les notes qui ont la même paire bonheur-énergie ; plus elle est grosse, plus ces notes "
                "sont nombreuses. Le bonheur sert d'axe plaisir-déplaisir (modèle circumplexe).",
                "circumplex",
                self._plotter.mood_energy_figure(context.notes),
            ),
        ]
        if context.who5:
            figures.append(
                (
                    "WHO-5, toutes les deux semaines",
                    "Score sur 100. Sous 50, l'OMS conseille d'en parler à un professionnel ; ce n'est pas un diagnostic. "
                    "Un écart de 10 points est considéré comme notable.",
                    "who5",
                    self._plotter.who5_figure(context.who5),
                )
            )
        parts = [
            "<!doctype html>",
            '<html lang="fr"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f"<title>{escape(self._config.title)} · rapport</title>",
            f"<style>{CSS}</style></head><body>",
            '<a class="help-button" href="#aide">Besoin d\'aide ?</a>',
            "<main>",
            self._header(context),
            self._notice(context),
            self._stale(context),
            self._messages(context),
            self._tiles(context),
        ]
        include = True if self._config.offline else "cdn"
        for title, caption, name, figure in figures:
            html = figure.to_html(
                full_html=False,
                include_plotlyjs=include,
                div_id=f"chart-{name}",
                config={"displaylogo": False, "responsive": True},
            )
            include = False
            parts.append(f'<section><h2>{escape(title)}</h2><p class="caption">{escape(caption)}</p>{html}</section>')
        parts += [
            self._table(context),
            self._help(context),
            self._footer(context),
            self._phone_script(context),
            "</main></body></html>",
        ]
        return "\n".join(p for p in parts if p)

    # ---------- blocs ----------
    def _header(self, c: ReportContext) -> str:
        if not c.daily.empty:
            period = f"du {c.daily['local_date'].min():%d/%m/%Y} au {c.daily['local_date'].max():%d/%m/%Y}"
        else:
            period = "aucune note sur la période"
        return (
            f"<header><h1>{escape(self._config.title)}</h1>"
            f"<p>Rapport {escape(period)} · {escape(c.user_name)} · généré le {c.generated_at:%d/%m/%Y à %H:%M}</p></header>"
        )

    @staticmethod
    def _notice(c: ReportContext) -> str:
        return f'<div class="stale" role="status">{escape(c.notice)}</div>' if c.notice else ""

    @staticmethod
    def _stale(c: ReportContext) -> str:
        if not c.helplines_stale:
            return ""
        return (
            f'<div class="stale" role="status">Les numéros d\'aide n\'ont pas été revérifiés depuis le '
            f"{c.prevention.last_verified:%d/%m/%Y}. Revérifie-les sur santé.fr, puis mets à jour settings/helplines.yaml.</div>"
        )

    @staticmethod
    def _messages(c: ReportContext) -> str:
        if not c.messages:
            return ""
        items = "".join(
            f'<div class="message {"soutien" if m.level is MessageLevel.SUPPORT else "info"}" role="note">{escape(m.text)}</div>'
            for m in c.messages
        )
        return f'<div aria-label="Messages">{items}</div>'

    @staticmethod
    def _tiles(c: ReportContext) -> str:
        daily = c.daily
        noted = daily[daily["n_notes"] > 0] if not daily.empty else daily
        n_days = len(daily)
        tiles = [
            ("Jours notés", f"{len(noted)}", f"sur {n_days} jour{'s' if n_days > 1 else ''}"),
            ("Notes", f"{len(c.notes)}", "au total sur la période"),
            (
                "Bonheur moyen",
                _fr(noted["mood_mean"].mean() if len(noted) else None),
                "moyenne des jours notés, sur 10",
            ),
        ]
        if c.who5:
            last = c.who5[-1]
            tiles.append(("Dernier WHO-5", f"{last.percent}", f"sur 100, le {last.answered_on:%d/%m/%Y}"))
        body = "".join(
            f'<div class="tile"><div class="label">{escape(a)}</div><div class="value">{escape(b)}</div>'
            f'<div class="sub">{escape(d)}</div></div>'
            for a, b, d in tiles
        )
        return (
            f'<div class="tiles">{body}</div>'
            '<p class="caption" style="margin-top:12px">Ces chiffres décrivent les moments que tu as choisi de noter, '
            "pas toute ta journée.</p>"
        )

    def _table(self, c: ReportContext) -> str:
        if c.daily.empty:
            return ""
        recent = c.daily.sort_values("local_date", ascending=False).head(self._config.table_days)
        head = "".join(
            f"<th>{h}</th>"
            for h in (
                "Jour",
                "Notes",
                "Bonheur moyen",
                "Plus bas",
                "Plus haut",
                "Amplitude",
                "Énergie moyenne",
                "Tension moyenne",
            )
        )
        rows = []
        for _, r in recent.iterrows():
            if r["n_notes"] == 0:
                rows.append(
                    f'<tr class="missing"><td>{_day(r["local_date"])}</td><td>0</td>'
                    '<td colspan="6" style="text-align:left">aucune note</td></tr>'
                )
                continue
            cells = [
                _day(r["local_date"]),
                str(int(r["n_notes"])),
                _fr(r["mood_mean"]),
                _fr(r["mood_min"], 0),
                _fr(r["mood_max"], 0),
                _fr(r["mood_amplitude"], 0),
                _fr(r["energy_mean"]),
                _fr(r["tension_mean"]),
            ]
            rows.append("<tr>" + "".join(f"<td>{escape(x)}</td>" for x in cells) + "</tr>")
        return (
            f"<section><h2>Les {len(recent)} derniers jours</h2>"
            '<p class="caption">Le tableau reprend les chiffres des graphiques. Les moyennes sont calculées sur les notes du jour.</p>'
            f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>'
        )

    @staticmethod
    def _help(c: ReportContext) -> str:
        items = "".join(
            f'<li><a class="number" href="{escape(h.href)}">{escape(h.number)}</a>'
            f'<span class="name">{escape(h.name)}</span>'
            f'<span class="details">{escape(h.description)} · {escape(h.hours).replace(" ", "&nbsp;")}</span></li>'
            for h in c.prevention.helplines
        )
        return (
            '<section id="aide"><h2>Besoin d\'aide ?</h2>'
            "<p>Mental Flow est un journal personnel, pas un outil de soin ni de diagnostic. Personne ne lit tes notes "
            "et personne n'est alerté. Si ça ne va pas, parles-en à un professionnel : psychologue, médecin traitant.</p>"
            f'<ul class="helplines">{items}</ul>'
            f'<p class="caption">Sur téléphone, touche un numéro pour appeler. Numéros vérifiés le {c.prevention.last_verified:%d/%m/%Y} ({escape(c.prevention.source)}).</p>'
            "</section>"
        )

    @staticmethod
    def _phone_script(c: ReportContext) -> str:
        """Sur un écran étroit, la frise s'ouvre sur le dernier mois (tout reste accessible avec le bouton Tout)."""
        if c.daily.empty:
            return ""
        last = c.daily["local_date"].max() + pd.Timedelta(days=1)
        first = last - pd.Timedelta(days=PHONE_WINDOW_DAYS)
        if first <= c.daily["local_date"].min():
            return ""
        return (
            "<script>window.addEventListener('load', function () { try {"
            " var el = document.getElementById('chart-timeline');"
            " if (window.innerWidth < 640 && el && window.Plotly) { var update = {};"
            " Object.keys(el.layout).filter(function (k) { return /^xaxis[0-9]*$/.test(k); })"
            f".forEach(function (k) {{ update[k + '.range'] = ['{first:%Y-%m-%d}', '{last:%Y-%m-%d}']; }});"
            " Plotly.relayout(el, update); }"
            " } catch (e) {} });</script>"
        )

    @staticmethod
    def _footer(c: ReportContext) -> str:
        return f"<footer>{escape(c.prevention.footer)}</footer>"
