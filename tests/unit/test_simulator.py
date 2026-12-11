"""Simulation : reproductible avec la même graine, dans la bonne période, marquée comme fictive."""

from datetime import date

from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import EntrySource, User
from mentalflow.simulation.domain.models.simulation_config import SimulationConfig
from mentalflow.simulation.server_side.ar1_simulator import Ar1Simulator

END = date(2026, 12, 2)
USER = User(name="simulation")


def _run(seed: int, days: int = 90):
    return Ar1Simulator(SimulationConfig(), AppConfig()).simulate(USER, days, END, seed)


def _signature(report):
    return [(e.local_date, e.occurred_at, e.mood, e.energy, e.tension) for e in report.entries]


def test_same_seed_same_data() -> None:
    assert _signature(_run(7)) == _signature(_run(7))
    assert _signature(_run(7)) != _signature(_run(8))


def test_period_source_and_missing_days() -> None:
    report = _run(42)
    days = {e.local_date for e in report.entries}
    assert min(days) >= date(2026, 9, 4) and max(days) <= END
    assert len(days) < 90  # des jours sans note, comme dans la vraie vie
    assert all(e.source is EntrySource.SIMULATION and e.user_id == USER.id for e in report.entries)
    assert len(report.questionnaires) == 90 // 14
