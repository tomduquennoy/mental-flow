"""Service du journal : enchaîne stockage, import, calculs, prévention, graphiques, rapport et export.

Les interfaces (ligne de commande, appli Streamlit) n'appellent que ce service.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from zoneinfo import ZoneInfo

from mentalflow.journal.domain.interfaces.base_journal_service import (
    BaseJournalService,
    JournalError,
    NothingToImportError,
)
from mentalflow.journal.domain.models.journal_model import (
    RECORDED_LATE_AFTER_MINUTES,
    SIMULATION_NOTICE,
    SIMULATION_USER_NAME,
    Dashboard,
    DayLine,
    Digest,
    ExportSummary,
    ImportSummary,
    NoteDraft,
    NoteResult,
    ReportSummary,
    Who5Result,
    Who5Status,
)
from mentalflow.plots.domain.models.report_model import ReportContext
from mentalflow.prevention.domain.models.prevention_model import PreventionInfo
from mentalflow.shared.domain.engine.criteria_keys import criterion_key_from_label
from mentalflow.shared.domain.engine.day_clock import local_date_of
from mentalflow.shared.domain.models.columns_model import DEFAULT_CRITERIA, SAISIES_COLUMNS
from mentalflow.shared.domain.models.mood_model import (
    DEFAULT_EMOTION_WORDS,
    WHO5_INTERVAL_DAYS,
    ContextMessage,
    Criterion,
    CriterionKind,
    CriterionValue,
    DaySummary,
    EmotionTag,
    Entry,
    EntrySource,
    ImportReport,
    Instrument,
    MajorChange,
    Quadrant,
    QuestionnaireResponse,
    TrackingLevel,
    User,
    UserSettings,
    Who5Score,
)

# Tolérance pour l'horloge de l'appareil : au-delà, un moment « dans le futur » est refusé.
FUTURE_TOLERANCE = timedelta(minutes=5)


@dataclass(frozen=True)
class _Situation:
    """Tout l'historique jusqu'au jour de référence : il sert aux repères personnels et aux messages."""

    reference_day: date
    history: list[Entry]
    summaries: list[DaySummary]
    who5: list[Who5Score]
    messages: list[ContextMessage]


def _clean(text: str | None) -> str | None:
    text = (text or "").strip()
    return text or None


class JournalService(BaseJournalService):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._initialized = False
        self._users: dict[str, User] = {}

    # ---------- comptes et horloge ----------
    def initialize(self) -> User:
        if not self._initialized:
            self._repository.ensure_schema()
            self._repository.upsert_criteria(None, list(DEFAULT_CRITERIA))
            self._repository.upsert_emotion_words(None, dict(DEFAULT_EMOTION_WORDS))
            self._initialized = True
        return self._user_named(self._app.user_name)

    def _user_named(self, name: str) -> User:
        if name not in self._users:
            self._users[name] = self._repository.get_or_create_user(name, self._app.timezone)
        return self._users[name]

    def account(self, simulation: bool = False) -> User:
        user = self.initialize()
        return self._user_named(SIMULATION_USER_NAME) if simulation else user

    def is_simulation(self, user: User) -> bool:
        return user.name == SIMULATION_USER_NAME

    def now(self) -> datetime:
        moment = self._clock() if self._clock else datetime.now(UTC)
        return moment.astimezone(ZoneInfo(self._app.timezone))

    def today(self) -> date:
        return self.day_of(self.now())

    def day_of(self, moment: datetime) -> date:
        return local_date_of(moment, self._app.timezone, self._app.day_cutoff_hour)

    # ---------- import et simulation ----------
    def preview_import(self, path: Path) -> ImportSummary:
        user = self.account()
        report = self._importer_factory(path).read(path, user)
        n_replaced = self._repository.count_entries(user.id, EntrySource.SPREADSHEET)
        return self._import_summary(EntrySource.SPREADSHEET, path, user, report, n_replaced)

    def import_file(self, path: Path) -> ImportSummary:
        user = self.account()
        report = self._importer_factory(path).read(path, user)
        if not report.entries and not report.questionnaires:
            details = " ; ".join(report.warnings[:3])
            raise NothingToImportError(
                "aucune note ni aucun WHO-5 valide dans ce fichier : la base n'a pas été modifiée"
                + (f" ({details})" if details else "")
            )
        n_replaced = self._repository.count_entries(user.id, EntrySource.SPREADSHEET)
        self._store(user, EntrySource.SPREADSHEET, report)
        return self._import_summary(EntrySource.SPREADSHEET, path, user, report, n_replaced)

    def simulate(self, days: int | None = None, seed: int | None = None, end_day: date | None = None) -> ImportSummary:
        user = self.account(simulation=True)
        cfg = self._simulator.config
        report = self._simulator.simulate(
            user, days or cfg.days, end_day or self.today(), cfg.seed if seed is None else seed
        )
        now, today = self.now(), self.today()  # des données fictives, mais jamais dans le futur
        report = report.model_copy(
            update={
                "entries": [e for e in report.entries if e.occurred_at <= now],
                "questionnaires": [q for q in report.questionnaires if q.answered_on <= today],
            }
        )
        self._store(user, EntrySource.SIMULATION, report)
        return self._import_summary(EntrySource.SIMULATION, None, user, report)

    def _store(self, user: User, source: EntrySource, report: ImportReport) -> None:
        self._repository.upsert_criteria(user.id, report.personal_criteria)
        self._repository.upsert_emotion_words(user.id, dict(report.emotion_quadrants))
        self._repository.replace_entries(user.id, source, report.entries)
        self._repository.replace_questionnaires(user.id, source, report.questionnaires)

    @staticmethod
    def _import_summary(
        source: EntrySource, path: Path | None, user: User, report: ImportReport, n_replaced: int = 0
    ) -> ImportSummary:
        days = sorted({e.local_date for e in report.entries})
        return ImportSummary(
            source=source,
            file=path,
            user_name=user.name,
            n_entries=len(report.entries),
            n_questionnaires=len(report.questionnaires),
            n_noted_days=len(days),
            first_day=days[0] if days else None,
            last_day=days[-1] if days else None,
            personal_criteria=[c.key for c in report.personal_criteria],
            warnings=list(report.warnings),
            n_replaced=n_replaced,
        )

    # ---------- notes ----------
    def _check_moment(self, moment: datetime) -> datetime:
        if moment.tzinfo is None:
            raise JournalError("le moment de la note doit porter un fuseau horaire")
        if moment > self.now() + FUTURE_TOLERANCE:
            raise JournalError("ce moment est dans le futur : choisis un moment passé ou « maintenant ».")
        return moment

    @staticmethod
    def _content(draft: NoteDraft) -> dict[str, object]:
        """Champs d'une note tirés du brouillon, nettoyés : un texte vide devient None, jamais une valeur inventée."""
        emotions: list[EmotionTag] = []
        for tag in draft.emotions:
            word = (tag.word or "").strip().lower()
            if word and word not in {e.word for e in emotions}:
                emotions.append(tag.model_copy(update={"word": word}))
        change = None
        if draft.is_major_change and draft.major_change is not None:
            fields = {k: _clean(v) for k, v in draft.major_change.model_dump().items()}
            change = MajorChange(**fields) if any(fields.values()) else None
        criteria = [v for v in draft.criteria if v.value_num is not None or _clean(v.value_text) is not None]
        return {
            "mood": draft.mood,
            "energy": draft.energy,
            "tension": draft.tension,
            "note": _clean(draft.note),
            "emotions": emotions,
            "is_major_change": draft.is_major_change,
            "major_change": change,
            "criteria": criteria,
        }

    def add_note(self, user: User, draft: NoteDraft) -> NoteResult:
        now = self.now()
        moment = self._check_moment(draft.occurred_at or now)
        late = draft.recorded_late
        if late is None:
            late = now - moment > timedelta(minutes=RECORDED_LATE_AFTER_MINUTES)
        entry = Entry(
            user_id=user.id,
            occurred_at=moment,
            local_date=self.day_of(moment),
            recorded_late=late,
            source=EntrySource.APP,
            created_at=now,
            **self._content(draft),
        )
        self._repository.add_entries([entry])
        return NoteResult(entry=entry, messages=self._prevention.note_messages(entry))

    def update_note(self, user: User, entry_id: UUID, draft: NoteDraft) -> NoteResult:
        old = self._repository.get_entry(user.id, entry_id)
        if old is None:
            raise JournalError("cette note n'existe plus (elle a peut-être été supprimée).")
        moment = self._check_moment(draft.occurred_at or old.occurred_at)
        entry = old.model_copy(
            update={
                "occurred_at": moment,
                "local_date": self.day_of(moment),
                "recorded_late": old.recorded_late if draft.recorded_late is None else draft.recorded_late,
                **self._content(draft),
            }
        )
        if not self._repository.update_entry(entry):
            raise JournalError("cette note n'existe plus (elle a peut-être été supprimée).")
        messages = self._prevention.note_messages(entry) if entry.mood != old.mood else []
        return NoteResult(entry=entry, messages=messages)

    def delete_note(self, user: User, entry_id: UUID) -> bool:
        return self._repository.set_deleted(user.id, entry_id, self.now())

    def restore_note(self, user: User, entry_id: UUID) -> bool:
        return self._repository.set_deleted(user.id, entry_id, None)

    def get_note(self, user: User, entry_id: UUID) -> Entry | None:
        return self._repository.get_entry(user.id, entry_id)

    def list_notes(self, user: User, start: date | None = None, end: date | None = None) -> list[Entry]:
        return self._repository.list_entries(user.id, start, end)

    def day_values(self, user: User, day: date) -> dict[str, CriterionValue]:
        return self._analyzer.day_values(self._repository.list_entries(user.id, day, day)).get(day, {})

    # ---------- WHO-5 ----------
    def _who5_scores(self, user: User) -> list[Who5Score]:
        return self._analyzer.who5_scores(self._repository.list_questionnaires(user.id))

    def add_who5(self, user: User, answered_on: date, items: list[int | None]) -> Who5Result:
        if answered_on > self.today():
            raise JournalError("la date du WHO-5 est dans le futur.")
        if len(items) != 5 or any(v is not None and not 0 <= v <= 5 for v in items):
            raise JournalError("le WHO-5 attend cinq réponses de 0 à 5.")
        if all(v is None for v in items):
            raise JournalError("aucune réponse : rien n'a été enregistré.")
        previous = [s for s in self._who5_scores(user) if s.answered_on <= answered_on]
        response = QuestionnaireResponse(
            user_id=user.id, instrument=Instrument.WHO5, answered_on=answered_on, items=items, source=EntrySource.APP
        )
        self._repository.add_questionnaires([response])
        scores = self._analyzer.who5_scores([response])
        score = scores[0] if scores else None
        messages = self._prevention.context_messages([], {}, None, [score], self.today()) if score is not None else []
        return Who5Result(score=score, previous=previous[-1] if previous else None, messages=messages)

    def who5_status(self, user: User) -> Who5Status:
        history = self._who5_scores(user)
        if not history:
            return Who5Status(history=[])
        last = history[-1]
        next_due = last.answered_on + timedelta(days=WHO5_INTERVAL_DAYS)
        return Who5Status(last=last, next_due=next_due, is_due=self.today() >= next_due, history=history)

    # ---------- réglages ----------
    def settings(self, user: User) -> UserSettings:
        stored = self._repository.get_settings(user.id)
        if stored is not None:
            return stored
        if self.is_simulation(user):  # démonstration : tous les blocs, sans écran d'accueil
            demo = UserSettings.from_preset(user.id, TrackingLevel.DEEP, onboarded_at=self.now())
            self._repository.save_settings(demo)
            return demo
        return UserSettings.from_preset(user.id, TrackingLevel.STANDARD)  # proposé, pas encore enregistré

    def save_settings(self, settings: UserSettings) -> UserSettings:
        known = {c.key for c in self._repository.list_criteria(settings.user_id)}
        unknown = [k for k in settings.criteria_keys if k not in known]
        if unknown:
            raise JournalError("critère inconnu : " + ", ".join(unknown))
        self._repository.save_settings(settings)
        saved = self._repository.get_settings(settings.user_id)
        assert saved is not None
        return saved

    def criteria(self, user: User) -> list[Criterion]:
        order = {c.key: i for i, c in enumerate(DEFAULT_CRITERIA)}
        return sorted(
            self._repository.list_criteria(user.id),
            key=lambda c: (c.is_personal, order.get(c.key, len(order)), c.label.lower()),
        )

    def add_personal_criterion(self, user: User, label: str, kind: CriterionKind) -> Criterion:
        label = " ".join(label.split())
        if not label:
            raise JournalError("donne un nom au critère.")
        existing = self.criteria(user)
        if any(c.label.lower() == label.lower() for c in existing):
            raise JournalError(f"le critère « {label} » existe déjà.")
        key = criterion_key_from_label(label, {c.key for c in existing} | set(SAISIES_COLUMNS))
        criterion = Criterion(key=key, label=label, kind=kind, is_personal=True)
        self._repository.upsert_criteria(user.id, [criterion])
        return criterion

    def emotion_words(self, user: User) -> dict[str, Quadrant | None]:
        return self._repository.list_emotion_words(user.id)

    # ---------- lecture : tableau de bord, rapport, export, résumé ----------
    def _situation(self, user: User, end: date | None) -> _Situation:
        reference_day = end or self.today()
        history = self._repository.list_entries(user.id, None, reference_day)
        summaries = self._analyzer.daily_summaries(history)
        who5 = [s for s in self._who5_scores(user) if s.answered_on <= reference_day]
        messages = self._prevention.context_messages(
            history,
            self._analyzer.rolling_mood(summaries),
            self._analyzer.personal_low_threshold(summaries),
            who5,
            reference_day,
        )
        return _Situation(reference_day, history, summaries, who5, messages)

    def _notice(self, user: User) -> str | None:
        return SIMULATION_NOTICE if self.is_simulation(user) else None

    def dashboard(self, user: User, start: date | None = None, end: date | None = None) -> Dashboard:
        situation = self._situation(user, end)
        entries = [e for e in situation.history if start is None or e.local_date >= start]
        summaries = [d for d in situation.summaries if start is None or d.local_date >= start]
        who5 = [w for w in situation.who5 if start is None or w.answered_on >= start]
        first = start or (summaries[0].local_date if summaries else None)
        notes = self._analyzer.notes_frame(entries)
        daily = self._analyzer.daily_frame(summaries, first, situation.reference_day)
        return Dashboard(
            user_name=user.name,
            start=first,
            end=situation.reference_day,
            notes=notes,
            daily=daily,
            who5=who5,
            messages=situation.messages,
            timeline=self._plotter.timeline_figure(notes, daily),
            circumplex=self._plotter.mood_energy_figure(notes),
            who5_figure=self._plotter.who5_figure(who5) if who5 else None,
            notice=self._notice(user),
        )

    def _report_context(self, user: User, start: date | None, end: date | None) -> ReportContext:
        situation = self._situation(user, end)
        entries = [e for e in situation.history if start is None or e.local_date >= start]
        summaries = [d for d in situation.summaries if start is None or d.local_date >= start]
        who5 = [w for w in situation.who5 if start is None or w.answered_on >= start]
        first = start or (summaries[0].local_date if summaries else None)
        return ReportContext(
            user_name=user.name,
            generated_at=self.now(),
            start=start,
            end=end,
            notes=self._analyzer.notes_frame(entries),
            daily=self._analyzer.daily_frame(summaries, first, situation.reference_day),
            who5=who5,
            messages=situation.messages,
            prevention=self._prevention.info(),
            helplines_stale=self.helplines_stale(),
            notice=self._notice(user),
        )

    def report_html(self, user: User, start: date | None = None, end: date | None = None) -> str:
        return self._report_builder.build(self._report_context(user, start, end))

    def build_report(
        self, user: User, output: Path, start: date | None = None, end: date | None = None
    ) -> ReportSummary:
        context = self._report_context(user, start, end)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(self._report_builder.build(context), encoding="utf-8")
        return ReportSummary(
            path=output,
            user_name=user.name,
            n_entries=len(context.notes),
            n_noted_days=int((context.daily["n_notes"] > 0).sum()) if not context.daily.empty else 0,
            start=start,
            end=end,
            messages=context.messages,
            helplines_stale=context.helplines_stale,
        )

    def export(self, user: User, output_dir: Path, start: date | None = None, end: date | None = None) -> ExportSummary:
        entries = self._repository.list_entries(user.id, start, end)
        summaries = self._analyzer.daily_summaries(entries)
        who5 = [
            w
            for w in self._who5_scores(user)
            if (start is None or w.answered_on >= start) and (end is None or w.answered_on <= end)
        ]
        personal = [c for c in self._repository.list_criteria(user.id) if c.is_personal]
        prefix = "mentalflow-simulation" if self.is_simulation(user) else "mentalflow"
        output_dir = Path(output_dir)
        files = [
            output_dir / f"{prefix}-notes.csv",
            output_dir / f"{prefix}-jours.csv",
            output_dir / f"{prefix}-who5.csv",
        ]
        n_notes = self._exporter.export_notes(entries, personal, files[0])
        n_days = self._exporter.export_daily(summaries, files[1])
        n_who5 = self._exporter.export_who5(who5, files[2])
        return ExportSummary(files=files, n_notes=n_notes, n_days=n_days, n_who5=n_who5)

    def export_archive(self, user: User, start: date | None = None, end: date | None = None) -> bytes:
        buffer = io.BytesIO()
        with TemporaryDirectory() as folder:
            summary = self.export(user, Path(folder), start, end)
            with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for file in summary.files:
                    archive.write(file, arcname=file.name)
        return buffer.getvalue()

    def digest(self, user: User, n_days: int = 14) -> Digest:
        situation = self._situation(user, None)
        first = situation.reference_day - timedelta(days=n_days - 1)
        by_day = {d.local_date: d for d in situation.summaries if d.local_date >= first}
        days = [first + timedelta(days=k) for k in range(n_days)]
        return Digest(
            user_name=user.name,
            days=[DayLine(local_date=d, summary=by_day.get(d)) for d in reversed(days)],
            messages=situation.messages,
            helplines_stale=self.helplines_stale(),
        )

    # ---------- prévention ----------
    def prevention_info(self) -> PreventionInfo:
        return self._prevention.info()

    def onboarding_text(self) -> str:
        return self._prevention.onboarding_text()

    def helplines_stale(self) -> bool:
        return self._prevention.is_stale(self.today())
