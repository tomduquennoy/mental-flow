"""Contrat du rapport : une page autonome avec graphiques, tableau et prévention."""

from __future__ import annotations

from abc import ABC, abstractmethod

from mentalflow.plots.domain.interfaces.base_plotter import BasePlotter
from mentalflow.plots.domain.models.plot_config import PlotConfig
from mentalflow.plots.domain.models.report_model import ReportContext


class BaseReportBuilder(ABC):
    def __init__(self, config: PlotConfig, plotter: BasePlotter) -> None:
        self._config = config
        self._plotter = plotter

    @abstractmethod
    def build(self, context: ReportContext) -> str:
        """Rend le rapport complet (HTML). La prévention y figure toujours."""
