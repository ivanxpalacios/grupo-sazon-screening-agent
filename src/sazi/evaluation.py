"""Development cases: loads them, runs a batch with the real model and writes the report."""

import json
import re
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from itertools import chain
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal, Protocol, cast, get_args

import yaml

from sazi.interview import End, Interview, Step, TurnReply
from sazi.models import ModelClient, ModelError, ModelsConfig, RateLimited
from sazi.start_date import MEXICO_CITY
from sazi.transcript import Transcript
from sazi.zones import ZoneCatalog

MAX_TURNS = 25

Outcome = Literal["passed", "failed", "rate_limited"]
Reason = Literal["different_end", "different_fields", "answers_exhausted", "max_turns", "model_error"]
CaseNumber = int | str
"""An individual case has a number (6); a combined case, a capital letter (B)."""


@dataclass(frozen=True)
class Case:
    number: CaseNumber
    title: str
    today: datetime
    answers: dict[Step, tuple[str, ...]]
    """One row of answers per pending step, used in order."""
    expected_end: End
    expected_application: dict[str, Any] | None
    path: Path
    combines: tuple[int, ...] = ()
    """The individual cases a combined case brings together; empty in an individual case."""


class CaseError(Exception):
    pass


DEFAULT_TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=MEXICO_CITY)
_STEPS: frozenset[str] = frozenset(get_args(Step))
_ENDS: frozenset[str] = frozenset(get_args(End))
_CASE_FIELDS = {
    "case", "title", "today", "answers", "expected_end", "expected_application", "combines"
}


def load_case(path: Path) -> Case:
    """Reads a case file, `NN-title.yaml`, and refuses it if anything is off."""
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise CaseError(f"{path.name} is not valid YAML: {e}") from e
    if not isinstance(data, dict):
        raise CaseError(f"{path.name} must be a mapping.")
    unknown = set(data) - _CASE_FIELDS
    if unknown:
        raise CaseError(f"{path.name}: unknown fields {sorted(unknown)}.")
    number = data.get("case")
    combines = data.get("combines", [])
    if isinstance(number, int) and not isinstance(number, bool):
        if not path.name.startswith(f"{number:02d}-"):
            raise CaseError(f"{path.name}: `case` must be the number at the start of the file name.")
        if combines:
            raise CaseError(f"{path.name}: only a combined case, with a letter, has `combines`.")
    elif isinstance(number, str) and re.fullmatch(r"[A-Z]", number):
        if not path.name.startswith(f"{number}-"):
            raise CaseError(f"{path.name}: `case` must be the letter at the start of the file name.")
        if not _is_case_list(combines) or len(combines) < 2:
            raise CaseError(
                f"{path.name}: a combined case lists in `combines` the numbers of at least two "
                "individual cases."
            )
    else:
        raise CaseError(
            f"{path.name}: `case` must be a number (individual case) or a capital letter "
            "(combined case)."
        )
    title = data.get("title")
    if not isinstance(title, str):
        raise CaseError(f"{path.name}: `title` is missing.")
    end = data.get("expected_end")
    if end not in _ENDS:
        raise CaseError(f"{path.name}: `expected_end` must be one of {sorted(_ENDS)}.")
    application = data.get("expected_application")
    if (end == "application_created") != isinstance(application, dict):
        raise CaseError(
            f"{path.name}: `expected_application` goes with application_created, and only with it."
        )
    return Case(
        number=number,
        title=title,
        today=_today(path, data.get("today", DEFAULT_TODAY)),
        answers=_answers(path, data.get("answers")),
        expected_end=cast(End, end),
        expected_application=_dates_as_text(application) if application is not None else None,
        path=path,
        combines=tuple(combines),
    )


def _is_case_list(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(n, int) and not isinstance(n, bool) for n in value
    )


# The first batch of #7; the default when no case is chosen.
FIRST_BATCH = frozenset({1, 2, 3, 4, 6, 8, 9, 12, 14, 18, 19, 21})


def select_cases(
    directory: Path, numbers: Sequence[CaseNumber] = (), *, every: bool = False
) -> list[Case]:
    """The cases with those numbers (or letters); with `every`, all of them; with neither, the
    first batch's cases that exist. Individual cases first, in order of their number, then the
    combined ones by letter."""
    files = [*directory.glob("[0-9][0-9]-*.yaml"), *directory.glob("[A-Z]-*.yaml")]
    cases: dict[CaseNumber, Case] = {}
    for case in map(load_case, sorted(files)):
        if case.number in cases:
            raise CaseError(f"Two files for case {case.number}: {cases[case.number].path.name}, {case.path.name}.")
        cases[case.number] = case
    for case in cases.values():
        # A combined case only mixes situations already tried one by one.
        if missing_individuals := [n for n in case.combines if n not in cases]:
            raise CaseError(
                f"{case.path.name} combines cases with no file in {directory}: "
                f"{', '.join(map(str, missing_individuals))}. Write them before the combined case."
            )
    if every:
        chosen = set(cases)
    elif numbers:
        chosen = set(numbers)
        missing = chosen - set(cases)
        if missing:
            raise CaseError(
                f"No case file for {', '.join(map(str, sorted(missing, key=_in_order)))} in {directory}."
            )
    else:
        chosen = set(FIRST_BATCH & set(cases))
    return [cases[n] for n in sorted(chosen, key=_in_order)]


def _in_order(number: CaseNumber) -> tuple[int, int, str]:
    """Individual cases first, by number; then the combined ones, by letter."""
    return (0, number, "") if isinstance(number, int) else (1, 0, number)


def _today(path: Path, value: Any) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            pass
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise CaseError(f"{path.name}: `today` must be a date and time with its UTC offset.")
    return value


def _answers(path: Path, value: Any) -> dict[Step, tuple[str, ...]]:
    if not isinstance(value, dict):
        raise CaseError(f"{path.name}: `answers` must map each step to its row of answers.")
    answers: dict[Step, tuple[str, ...]] = {}
    for step, row in value.items():
        if step not in _STEPS:
            raise CaseError(f"{path.name}: unknown step {step!r}.")
        if not isinstance(row, list) or not all(isinstance(a, str) for a in row):
            raise CaseError(f"{path.name}: the answers of {step} must be a list of texts.")
        answers[cast(Step, step)] = tuple(row)
    return answers


def _dates_as_text(value: Any) -> Any:
    """YAML reads `2027-01-14` as a date; the application holds it as text."""
    if isinstance(value, dict):
        return {k: _dates_as_text(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_dates_as_text(v) for v in value]
    if isinstance(value, date):
        return value.isoformat()
    return value


@dataclass(frozen=True)
class FieldDifference:
    field: str
    expected: Any
    got: Any


@dataclass(frozen=True, kw_only=True)
class Run:
    case: Case
    outcome: Outcome
    reason: Reason | None = None
    end: End | None = None
    differences: tuple[FieldDifference, ...] = ()
    exhausted_step: Step | None = None
    """The step Sazi reached when the case had no answers left for it."""
    error: str | None = None
    """The model's error, for a model error or the free limit running out."""
    turns: int
    transcript: Transcript


def run_case(
    case: Case,
    *,
    extraction: ModelClient,
    writing: ModelClient,
    zones: ZoneCatalog,
    vacancy_id: str,
    on_turn: Callable[[TurnReply], None] = lambda _: None,
) -> Run:
    """Runs the interview with a clock fixed at the case's `today`, answering each step with the
    next answer of that step's row."""
    interview = Interview(
        extraction=extraction,
        writing=writing,
        zones=zones,
        clock=lambda: case.today,
        vacancy_id=vacancy_id,
    )
    transcript = Transcript(
        started_at=datetime.now(MEXICO_CITY), extraction=extraction.stage, writing=writing.stage
    )
    transcript.note_case(case.number, case.title, case.today)
    reply = interview.start()
    transcript.add_greeting(reply)
    rows = {step: iter(answers) for step, answers in case.answers.items()}
    turns = 0
    while reply.end is None:
        if turns == MAX_TURNS:
            transcript.note_error(f"The conversation did not end in {MAX_TURNS} turns.")
            return Run(
                case=case, outcome="failed", reason="max_turns", turns=turns, transcript=transcript
            )
        answer = next(rows.get(reply.step, iter(())), None)
        if answer is None:
            transcript.note_error(f"The case has no answers left for step {reply.step}.")
            return Run(
                case=case, outcome="failed", reason="answers_exhausted",
                exhausted_step=reply.step, turns=turns, transcript=transcript,
            )
        try:
            turn = interview.respond(answer)
        except ModelError as e:
            transcript.note_error(f"{type(e).__name__}: {e}")
            limited = isinstance(e, RateLimited)
            return Run(
                case=case,
                outcome="rate_limited" if limited else "failed",
                reason=None if limited else "model_error",
                error=str(e),
                turns=turns,
                transcript=transcript,
            )
        transcript.add_turn(answer, turn)
        on_turn(turn)
        reply = turn
        turns += 1
    finished = partial(Run, case=case, end=reply.end, turns=turns, transcript=transcript)
    if reply.end != case.expected_end:
        return finished(outcome="failed", reason="different_end")
    if case.expected_application is None:
        # A closing: no application may have been created.
        if reply.application is not None:
            return finished(outcome="failed", reason="different_end")
        return finished(outcome="passed")
    differences = compare_applications(case.expected_application, reply.application or {})
    if differences:
        return finished(outcome="failed", reason="different_fields", differences=differences)
    return finished(outcome="passed")


_MISSING = "(falta)"
_UNORDERED = frozenset({"experience_places"})


def compare_applications(
    expected: dict[str, Any], got: dict[str, Any]
) -> tuple[FieldDifference, ...]:
    """Field by field. `application_id` and `created_at` are only checked for shape; the order
    of `experience_places` doesn't matter."""
    differences = []
    for field, (description, has_shape) in _SHAPE_ONLY.items():
        value = got.get(field, _MISSING)
        if not has_shape(value):
            differences.append(FieldDifference(field, description, value))
    for field in [*expected, *(f for f in got if f not in expected)]:
        if field in _SHAPE_ONLY:
            continue
        want, value = expected.get(field, _MISSING), got.get(field, _MISSING)
        if field in _UNORDERED and isinstance(want, list) and isinstance(value, list):
            same = sorted(map(str, want)) == sorted(map(str, value))
        else:
            same = want == value
        if not same:
            differences.append(FieldDifference(field, want, value))
    return tuple(differences)


def _is_uuid4(value: Any) -> bool:
    try:
        return isinstance(value, str) and uuid.UUID(value).version == 4 and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def _is_mexico_city_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.endswith("-06:00"):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


_SHAPE_ONLY: dict[str, tuple[str, Callable[[Any], bool]]] = {
    "application_id": ("un UUID4", _is_uuid4),
    "created_at": ("ISO 8601 con -06:00", _is_mexico_city_timestamp),
}


@dataclass(frozen=True)
class CaseResult:
    case: Case
    runs: tuple[Run, ...]
    runs_wanted: int

    @property
    def counted(self) -> int:
        """The runs that count: all but those that ran out of the free limit."""
        return sum(r.outcome != "rate_limited" for r in self.runs)

    @property
    def passed(self) -> int:
        return sum(r.outcome == "passed" for r in self.runs)

    @property
    def pass_k(self) -> bool | None:
        """Whether every run passed; None (incomplete) if runs are missing."""
        if self.counted < self.runs_wanted:
            return None
        return self.passed == self.runs_wanted


@dataclass(frozen=True)
class Batch:
    cases: tuple[CaseResult, ...]
    runs_per_case: int
    models: ModelsConfig
    interrupted: bool

    @property
    def pass_k_complete(self) -> int:
        """The cases with every run done: the only ones pass^k counts."""
        return sum(c.pass_k is not None for c in self.cases)

    @property
    def pass_k_passed(self) -> int:
        return sum(c.pass_k is True for c in self.cases)


Clients = Callable[[], tuple[ModelClient, ModelClient]]


class Progress(Protocol):
    """What the terminal shows while a batch runs."""

    def run_started(self, case: Case, index: int, runs: int) -> None: ...
    def turn_done(self, reply: TurnReply) -> None: ...
    def run_finished(self, run: Run) -> None: ...


class _Silent:
    def run_started(self, case: Case, index: int, runs: int) -> None:
        pass

    def turn_done(self, reply: TurnReply) -> None:
        pass

    def run_finished(self, run: Run) -> None:
        pass


def run_batch(
    cases: list[Case],
    *,
    runs: int,
    clients: Clients,
    zones: ZoneCatalog,
    vacancy_id: str,
    directory: Path,
    progress: Progress | None = None,
) -> Batch:
    """Runs each case `runs` times, one after another, never in parallel. `clients` gives the
    extraction and writing clients for each run. Ctrl-C stops the batch; the report then covers
    the finished runs."""
    progress = progress or _Silent()
    started_at = datetime.now(MEXICO_CITY)
    first = clients()
    models = ModelsConfig(extraction=first[0].stage, writing=first[1].stage)
    pairs = chain([first], iter(clients, None))
    results: list[CaseResult] = []
    interrupted = False
    try:
        for case in cases:
            done: list[Run] = []
            try:
                for index in range(1, runs + 1):
                    extraction, writing = next(pairs)
                    progress.run_started(case, index, runs)
                    run = run_case(
                        case,
                        extraction=extraction,
                        writing=writing,
                        zones=zones,
                        vacancy_id=vacancy_id,
                        on_turn=progress.turn_done,
                    )
                    run.transcript.write(directory / TRANSCRIPTS, transcript_stem(case, index))
                    done.append(run)
                    progress.run_finished(run)
            finally:
                if done:
                    results.append(CaseResult(case, tuple(done), runs))
    except KeyboardInterrupt:
        interrupted = True
    result = Batch(tuple(results), runs, models, interrupted)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "report.md").write_text(report(result, started_at))
    return result


TRANSCRIPTS = "transcripts"


def batch_directory(results: Path, started_at: datetime, models: ModelsConfig) -> Path:
    """`results/<date-time>_<model>/`; both models if the stages use different ones."""
    names = dict.fromkeys([models.extraction.model, models.writing.model])
    model = re.sub(r"[^\w.-]+", "-", "+".join(names))
    return results / f"{started_at.strftime('%Y%m%d_%H%M%S')}_{model}"


def transcript_stem(case: Case, index: int) -> str:
    number = f"{case.number:02d}" if isinstance(case.number, int) else case.number
    return f"case{number}-run{index}"


REASON_LABELS: dict[Reason, str] = {
    "different_end": "final distinto",
    "different_fields": "campos distintos",
    "answers_exhausted": "fila agotada",
    "max_turns": "máximo de turnos",
    "model_error": "error del modelo",
}


def report(batch: Batch, started_at: datetime) -> str:
    """The batch report, in Markdown, for Iván."""
    k = batch.runs_per_case
    lines = [f"# Tanda del {started_at.strftime('%Y-%m-%d %H:%M')}", ""]
    if batch.interrupted:
        lines += ["**Tanda interrumpida.** El informe solo recoge las ejecuciones terminadas.", ""]
    lines += [
        f"- Extracción: {batch.models.extraction.label}",
        f"- Redacción: {batch.models.writing.label}",
        f"- Ejecuciones por caso: {k}",
        "",
        "## Aciertos",
        "",
        f"| Caso | Título | Aciertos | pass^{k} |",
        "|---|---|---|---|",
    ]
    verdicts = {True: "sí", False: "no", None: "incompleto"}
    for c in batch.cases:
        lines.append(
            f"| {c.case.number} | {c.case.title} | {c.passed}/{len(c.runs)} | {verdicts[c.pass_k]} |"
        )
    complete, passed = batch.pass_k_complete, batch.pass_k_passed
    share = f" ({passed / complete:.0%})".replace("%", " %") if complete else ""
    lines += ["", f"**pass^{k} de la tanda: {passed}/{complete} casos{share}.**"]
    incomplete = len(batch.cases) - complete
    if incomplete:
        lines.append(f"Los casos incompletos ({incomplete}) no cuentan.")
    lines.append("")

    if failed := _runs_with(batch, "failed"):
        lines += ["## Ejecuciones fallidas", ""]
        for index, run in failed:
            lines += _failure_lines(index, run)
    if limited := _runs_with(batch, "rate_limited"):
        lines += ["## Ejecuciones que no cuentan", ""]
        for index, run in limited:
            lines.append(f"- Caso {run.case.number}, ejecución {index}: límite agotado ({run.error}).")
        lines.append("")
    return "\n".join(lines)


def _runs_with(batch: Batch, outcome: Outcome) -> list[tuple[int, Run]]:
    """The runs with that outcome, each with its number within its case."""
    return [(i, r) for c in batch.cases for i, r in enumerate(c.runs, 1) if r.outcome == outcome]


def _failure_lines(index: int, run: Run) -> list[str]:
    assert run.reason is not None
    case = run.case
    lines = [f"### Caso {case.number}, ejecución {index}: {REASON_LABELS[run.reason]}", ""]
    match run.reason:
        case "different_end":
            lines.append(f"Final esperado: `{case.expected_end}`; obtenido: `{run.end}`.")
        case "answers_exhausted":
            lines.append(f"Sazi llegó al paso `{run.exhausted_step}` y el caso no tiene más respuestas.")
        case "max_turns":
            lines.append(f"La conversación no terminó en {MAX_TURNS} turnos.")
        case "model_error":
            lines.append(f"Error: {run.error}")
    if run.differences:
        lines += ["| Campo | Esperado | Obtenido |", "|---|---|---|"]
        for d in run.differences:
            lines.append(f"| {d.field} | `{_show(d.expected)}` | `{_show(d.got)}` |")
    lines += [
        "",
        f"Turnos: {run.turns}. Transcripción: `{TRANSCRIPTS}/{transcript_stem(case, index)}.md`",
        "",
    ]
    return lines


def _show(value: Any) -> str:
    return value if value is _MISSING else json.dumps(value, ensure_ascii=False)
