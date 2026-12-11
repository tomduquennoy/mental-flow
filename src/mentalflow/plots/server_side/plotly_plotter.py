"""Graphiques Plotly : une échelle par graphique, des trous pour les jours sans note, survol en français."""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from mentalflow.plots.domain.interfaces.base_plotter import BasePlotter
from mentalflow.plots.domain.models.plot_config import Palette
from mentalflow.shared.domain.models.mood_model import Who5Score

FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
SCALE_RANGE = [-0.5, 10.5]


def _nan_to_none(values: pd.Series) -> list[float | None]:
    return [None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v) for v in values]


def _style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=64, r=24, t=56, b=48),
        paper_bgcolor=Palette.SURFACE,
        plot_bgcolor=Palette.SURFACE,
        font=dict(family=FONT, size=13, color=Palette.TEXT),
        hoverlabel=dict(font=dict(family=FONT, size=13), bgcolor=Palette.SURFACE, bordercolor=Palette.GRID),
        hovermode="closest",
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        showline=True,
        linecolor=Palette.GRID,
        ticks="outside",
        tickcolor=Palette.GRID,
        tickfont=dict(color=Palette.TEXT_SECONDARY),
    )
    fig.update_yaxes(
        gridcolor=Palette.GRID,
        zeroline=False,
        tickfont=dict(color=Palette.TEXT_SECONDARY),
        title_font=dict(color=Palette.TEXT_SECONDARY, size=12),
    )
    return fig


class PlotlyPlotter(BasePlotter):
    def timeline_figure(self, notes: pd.DataFrame, daily: pd.DataFrame) -> go.Figure:
        measures = [
            ("mood", "Bonheur", Palette.MOOD, "mood_mean", True),
            ("energy", "Énergie", Palette.ENERGY, "energy_mean", False),
        ]
        if not notes.empty and notes["tension"].notna().any():
            measures.append(("tension", "Tension", Palette.TENSION, "tension_mean", False))
        fig = make_subplots(
            rows=len(measures),
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.08,
            subplot_titles=[label for _, label, *_ in measures],
        )
        day_x = (daily["local_date"] + pd.Timedelta(hours=12)).tolist() if not daily.empty else []
        for row, (column, label, color, mean_column, with_range) in enumerate(measures, start=1):
            fig.add_trace(
                go.Scatter(
                    x=notes["local_time"].tolist(),
                    y=_nan_to_none(notes[column]),
                    mode="markers",
                    name="Notes",
                    legendgroup="notes",
                    showlegend=row == 1,
                    marker=dict(size=8, color=color, opacity=0.35, line=dict(width=1, color=Palette.SURFACE)),
                    hovertemplate=f"%{{x|%d/%m/%Y %H:%M}}<br>{label} : %{{y}}<extra></extra>",
                ),
                row=row,
                col=1,
            )
            if daily.empty:
                continue
            means = _nan_to_none(daily[mean_column])
            counts = daily["n_notes"].tolist()
            error_y = None
            if with_range:
                lows, highs = _nan_to_none(daily["mood_min"]), _nan_to_none(daily["mood_max"])
                error_y = dict(
                    type="data",
                    symmetric=False,
                    thickness=1.5,
                    width=0,
                    color=color,
                    array=[None if m is None else h - m for m, h in zip(means, highs, strict=True)],
                    arrayminus=[None if m is None else m - lo for m, lo in zip(means, lows, strict=True)],
                )
                customdata = [[lo, h, n] for lo, h, n in zip(lows, highs, counts, strict=True)]
                hover = (
                    "%{x|%d/%m/%Y}<br>Moyenne du jour : %{y:.1f}<br>"
                    "Plus bas – plus haut : %{customdata[0]:.0f} – %{customdata[1]:.0f}<br>"
                    "Notes : %{customdata[2]}<extra></extra>"
                )
            else:
                customdata = [[n] for n in counts]
                hover = f"%{{x|%d/%m/%Y}}<br>{label}, moyenne du jour : %{{y:.1f}}<br>Notes : %{{customdata[0]}}<extra></extra>"
            fig.add_trace(
                go.Scatter(
                    x=day_x,
                    y=means,
                    mode="lines+markers",
                    connectgaps=False,
                    name="Moyenne du jour (barre : plus bas – plus haut)",
                    legendgroup="mean",
                    showlegend=row == 1,
                    line=dict(color=color, width=2),
                    marker=dict(size=8, color=color, line=dict(width=2, color=Palette.SURFACE)),
                    error_y=error_y,
                    customdata=customdata,
                    hovertemplate=hover,
                ),
                row=row,
                col=1,
            )
            fig.update_yaxes(range=SCALE_RANGE, dtick=2, title_text="0 à 10", row=row, col=1)
        fig.update_xaxes(tickformat="%d/%m/%y")
        fig.update_layout(
            xaxis=dict(
                rangeselector=dict(
                    buttons=[
                        dict(count=1, label="1 mois", step="month", stepmode="backward"),
                        dict(count=3, label="3 mois", step="month", stepmode="backward"),
                        dict(count=6, label="6 mois", step="month", stepmode="backward"),
                        dict(step="all", label="Tout"),
                    ],
                    bgcolor="#f2f2f2",
                    activecolor="#d9d9d9",
                    font=dict(color=Palette.TEXT, size=12),
                    x=0,
                    y=1.05,
                    yanchor="bottom",
                ),
            ),
            # légende sur sa propre ligne, au-dessus des boutons : rien ne se chevauche, même sur téléphone
            legend=dict(orientation="h", x=0, xanchor="left", y=1.12, yanchor="bottom", font=dict(size=12)),
        )
        for annotation in fig.layout.annotations:  # titres des petits graphiques, alignés à gauche
            annotation.update(x=0, xanchor="left", font=dict(size=14, color=Palette.TEXT))
        return _style(fig, height=250 * len(measures) + 110)

    def mood_energy_figure(self, notes: pd.DataFrame) -> go.Figure:
        fig = go.Figure()
        if not notes.empty:
            counts = notes.groupby(["mood", "energy"]).size().reset_index(name="n")
            biggest = counts["n"].max()
            sizes = [10 + 30 * math.sqrt(n / biggest) for n in counts["n"]]
            fig.add_trace(
                go.Scatter(
                    x=counts["mood"].tolist(),
                    y=counts["energy"].tolist(),
                    mode="markers",
                    marker=dict(size=sizes, color=Palette.MOOD, opacity=0.6, line=dict(width=2, color=Palette.SURFACE)),
                    customdata=counts["n"].tolist(),
                    hovertemplate="Bonheur %{x}, énergie %{y}<br>Notes : %{customdata}<extra></extra>",
                    showlegend=False,
                )
            )
        for value, axis in ((5, "x"), (5, "y")):
            line = dict(color=Palette.GRID, width=1.5, dash="dash")
            if axis == "x":
                fig.add_shape(type="line", x0=value, x1=value, y0=-0.5, y1=10.5, line=line, layer="below")
            else:
                fig.add_shape(type="line", x0=-0.5, x1=10.5, y0=value, y1=value, line=line, layer="below")
        labels = [
            (10.4, 10.4, "right", "top", "Plaisant,<br>énergie haute"),
            (10.4, -0.4, "right", "bottom", "Plaisant,<br>énergie basse"),
            (-0.4, 10.4, "left", "top", "Déplaisant,<br>énergie haute"),
            (-0.4, -0.4, "left", "bottom", "Déplaisant,<br>énergie basse"),
        ]
        for x, y, xanchor, yanchor, text in labels:
            fig.add_annotation(
                x=x,
                y=y,
                xanchor=xanchor,
                yanchor=yanchor,
                align=xanchor,
                text=text,
                showarrow=False,
                font=dict(size=12, color=Palette.TEXT_SECONDARY),
            )
        fig.update_xaxes(
            range=SCALE_RANGE,
            dtick=1,
            title_text="Bonheur (axe plaisir), 0 à 10",
            showgrid=True,
            gridcolor=Palette.GRID,
            constrain="domain",
        )
        fig.update_yaxes(
            range=SCALE_RANGE, dtick=1, title_text="Énergie, 0 à 10", scaleanchor="x", scaleratio=1, constrain="domain"
        )
        return _style(fig, height=560)

    def who5_figure(self, scores: list[Who5Score]) -> go.Figure:
        fig = go.Figure(
            go.Scatter(
                x=[s.answered_on for s in scores],
                y=[s.percent for s in scores],
                mode="lines+markers",
                line=dict(color=Palette.MOOD, width=2),
                marker=dict(size=9, color=Palette.MOOD, line=dict(width=2, color=Palette.SURFACE)),
                hovertemplate="%{x|%d/%m/%Y}<br>WHO-5 : %{y}/100<extra></extra>",
                showlegend=False,
            )
        )
        fig.add_hline(
            y=50,
            line=dict(color=Palette.REFERENCE_LINE, width=1.5, dash="dash"),
            annotation_text="Repère de l'OMS : 50",
            annotation_position="top left",
            annotation_font=dict(size=12, color=Palette.TEXT_SECONDARY),
        )
        fig.update_yaxes(range=[0, 100], dtick=20, title_text="Score sur 100")
        fig.update_xaxes(tickformat="%d/%m/%y")
        return _style(fig, height=340)
