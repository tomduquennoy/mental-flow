"""Rapport HTML : graphiques, tableau, et prévention toujours présente, même sans données."""

from datetime import UTC, date, datetime

import pandas as pd
import pytest

from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.analysis.server_side.pandas_analyzer import PandasAnalyzer
from mentalflow.plots.domain.models.plot_config import PlotConfig
from mentalflow.plots.domain.models.report_model import ReportContext
from mentalflow.plots.server_side.html_report_builder import HtmlReportBuilder
from mentalflow.plots.server_side.plotly_plotter import PlotlyPlotter
from mentalflow.prevention.domain.models.prevention_model import PreventionConfig
from mentalflow.prevention.server_side.prevention_service import PreventionService
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import ContextMessage, MessageLevel, User
from mentalflow.simulation.domain.models.simulation_config import SimulationConfig
from mentalflow.simulation.server_side.ar1_simulator import Ar1Simulator

END = date(2026, 12, 2)


@pytest.fixture
def builder() -> HtmlReportBuilder:
    config = PlotConfig(offline=False)  # Plotly par CDN : rapport léger pour les tests
    return HtmlReportBuilder(config, PlotlyPlotter(config))


def _context(entries, who5_responses=(), **overrides) -> ReportContext:
    analyzer = PandasAnalyzer(AnalysisConfig(), "Europe/Paris")
    summaries = analyzer.daily_summaries(entries)
    fields = dict(
        user_name="moi",
        generated_at=datetime(2026, 12, 2, 18, 0, tzinfo=UTC),
        start=None,
        end=None,
        notes=analyzer.notes_frame(entries),
        daily=analyzer.daily_frame(summaries, None, END if summaries else None),
        who5=analyzer.who5_scores(list(who5_responses)),
        messages=[],
        prevention=PreventionService(PreventionConfig(), AnalysisConfig()).info(),
        helplines_stale=False,
    )
    fields.update(overrides)
    return ReportContext(**fields)


@pytest.fixture
def simulated():
    return Ar1Simulator(SimulationConfig(), AppConfig()).simulate(User(name="simulation"), 90, END, 3)


def test_full_report(builder, simulated) -> None:
    html = builder.build(_context(simulated.entries, simulated.questionnaires))
    for needle in (
        'id="chart-timeline"',
        'id="chart-circumplex"',
        'id="chart-who5"',
        "Les 30 derniers jours",
        "Besoin d'aide ?",
        'href="#aide"',
        'href="tel:3114"',
        "Ces chiffres décrivent les moments",
    ):
        assert needle in html
    assert ">nan<" not in html.lower()
    assert html.rstrip().endswith("</html>")


def test_prevention_is_there_even_without_data(builder) -> None:
    context = _context([])
    html = builder.build(context)
    assert "aucune note sur la période" in html
    assert 'id="aide"' in html and context.prevention.footer in html


def test_days_without_notes_are_shown_as_missing(builder, make_entry) -> None:
    entries = [make_entry(date(2026, 11, 28), mood=4), make_entry(END, mood=6)]
    html = builder.build(_context(entries))
    assert html.count("aucune note") == 3  # 29, 30 novembre et 1er décembre


def test_messages_notice_and_escaping(builder, make_entry) -> None:
    context = _context(
        [make_entry(END)],
        user_name="<b>moi</b>",
        notice="Données fictives",
        helplines_stale=True,
        messages=[ContextMessage(level=MessageLevel.SUPPORT, reason="note_basse", text="Message & numéros")],
    )
    html = builder.build(context)
    assert "&lt;b&gt;moi&lt;/b&gt;" in html and "<b>moi</b>" not in html
    assert "Données fictives" in html
    assert "Message &amp; numéros" in html
    assert "n'ont pas été revérifiés" in html


def test_phone_view_opens_on_last_month(builder, simulated) -> None:
    assert "window.innerWidth < 640" in builder.build(_context(simulated.entries))


def test_empty_timeline_still_builds() -> None:
    timeline = PlotlyPlotter(PlotConfig()).timeline_figure(
        pd.DataFrame(columns=["local_time", "mood", "energy", "tension"]), pd.DataFrame()
    )
    assert len(timeline.data) == 2  # sans note : pas de courbe de tension, mais le graphique se construit
