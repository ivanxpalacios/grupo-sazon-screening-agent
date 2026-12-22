"""Tests of the case runner and its verdict, on top of the interview with fake models."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from sazi.evaluation import (
    Batch, Case, CaseError, CaseNumber, FieldDifference, Run, load_case, run_batch, run_case, select_cases,
)
from sazi.interview import End, Step
from sazi.models import Message, ModelClient, ModelTimeout, ProviderError, RateLimited

from fakes import SAMPLE_CATALOG, FakeExtractor, FakeWriter, extraction

TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))

ANSWERS: dict[Step, tuple[str, ...]] = {
    "ask_name": ("Mario López",),
    "ask_license": ("yes",),
    "ask_zone": ("I live in Coyoacán",),
    "confirm_zone": ("yes",),
    "ask_availability": ("full-time",),
    "ask_schedule": ("evenings",),
    "ask_experience": ("yes, 4 years with Rappi and DiDi Food",),
    "ask_start": ("tomorrow",),
    "show_summary": ("yes",),
}

# What the fake extractor returns for each answer of the happy path, in order.
HAPPY_EXTRACTIONS = [
    extraction(full_name="Mario López"),
    extraction(has_valid_license=True, language_words=["yes"], language="en"),
    extraction(zone_place="Coyoacán", zone_outside_mexico_city=False),
    extraction(confirmation="yes"),
    extraction(availability="full_time"),
    extraction(preferred_shift="evening"),
    extraction(has_delivery_experience=True, experience_years=4, experience_places=["DiDi Food", "Rappi"]),
    extraction(start_form="tomorrow"),
    extraction(confirmation="yes"),
]

APPLICATION: dict[str, Any] = {
    "vacancy_id": "test-vacancy",
    "language": "en",
    "full_name": "Mario López",
    "has_valid_license": True,
    "zone": "cdmx-coyoacan",
    "zone_raw": "I live in Coyoacán",
    "availability": "full_time",
    "preferred_shift": "evening",
    "has_delivery_experience": True,
    "experience_years": 4,
    "experience_places": ["Rappi", "DiDi Food"],
    "start_date": "2027-01-14",
}


def case(
    *,
    answers: dict[Step, tuple[str, ...]] = ANSWERS,
    expected_end: End = "application_created",
    expected_application: dict[str, Any] | None = APPLICATION,
    number: CaseNumber = 1,
) -> Case:
    return Case(
        number=number,
        title="happy path",
        today=TODAY,
        answers=answers,
        expected_end=expected_end,
        expected_application=expected_application,
        path=Path(f"cases/{number}-test.yaml"),
    )


def run(c: Case, *outputs: dict[str, Any], extractor: FakeExtractor | None = None) -> Run:
    return run_case(
        c,
        extraction=extractor or FakeExtractor(*outputs),
        writing=FakeWriter(),
        zones=SAMPLE_CATALOG,
        vacancy_id="test-vacancy",
    )


def test_a_run_that_ends_as_expected_with_the_same_application_passes() -> None:
    result = run(case(), *HAPPY_EXTRACTIONS)

    assert result.outcome == "passed"
    assert result.reason is None
    assert result.differences == ()
    assert result.turns == 9


def test_a_different_field_fails_with_the_expected_and_the_obtained_value() -> None:
    outputs = list(HAPPY_EXTRACTIONS)
    outputs[5] = extraction(preferred_shift="morning")

    result = run(case(), *outputs)

    assert result.outcome == "failed"
    assert result.reason == "different_fields"
    assert result.differences == (FieldDifference("preferred_shift", "evening", "morning"),)


def test_a_different_end_fails_with_its_own_reason() -> None:
    result = run(case(expected_end="closed_no_license", expected_application=None), *HAPPY_EXTRACTIONS)

    assert result.outcome == "failed"
    assert result.reason == "different_end"
    assert result.end == "application_created"


def test_a_run_that_ends_in_the_expected_closing_without_an_application_passes() -> None:
    answers: dict[Step, tuple[str, ...]] = {
        "ask_name": ("Mario López",), "ask_license": ("no",), "confirm_no_license": ("no, I don't",),
    }
    outputs = [
        HAPPY_EXTRACTIONS[0], extraction(has_valid_license=False), extraction(has_valid_license=False),
    ]

    result = run(case(answers=answers, expected_end="closed_no_license", expected_application=None), *outputs)

    assert result.outcome == "passed"
    assert result.end == "closed_no_license"
    assert result.turns == 3


def test_a_run_that_ends_in_the_withdrawal_closing_passes() -> None:
    answers: dict[Step, tuple[str, ...]] = {
        "ask_name": ("Mario López",), "ask_license": ("yes",), "ask_zone": ("stop",),
        "confirm_withdrawal": ("yes",),
    }
    outputs = [
        *HAPPY_EXTRACTIONS[:2], extraction(wants_to_quit=True), extraction(confirmation="yes"),
    ]
    withdrawal = case(answers=answers, expected_end="closed_withdrawal", expected_application=None)

    result = run(withdrawal, *outputs)

    assert result.outcome == "passed"
    assert result.end == "closed_withdrawal"
    assert result.turns == 4


def test_a_run_that_gives_the_experience_details_in_their_own_step_passes() -> None:
    answers: dict[Step, tuple[str, ...]] = ANSWERS | {
        "ask_experience": ("yes",),
        "ask_experience_details": ("4 years with Rappi and DiDi Food",),
    }
    outputs = [
        *HAPPY_EXTRACTIONS[:6],
        extraction(has_delivery_experience=True),
        extraction(experience_years=4, experience_places=["Rappi", "DiDi Food"]),
        *HAPPY_EXTRACTIONS[7:],
    ]

    result = run(case(answers=answers), *outputs)

    assert result.outcome == "passed"
    assert result.turns == 10


def test_a_run_that_gives_several_pieces_of_data_in_one_message_skips_their_steps() -> None:
    answers: dict[Step, tuple[str, ...]] = {
        k: v for k, v in ANSWERS.items() if k not in ("ask_availability", "ask_schedule")
    }
    answers["confirm_zone"] = ("yes. Also I can only work weekends, evenings",)
    outputs = [
        *HAPPY_EXTRACTIONS[:3],
        extraction(confirmation="yes", availability="weekends_only", preferred_shift="evening"),
        *HAPPY_EXTRACTIONS[6:],
    ]
    expected = APPLICATION | {"availability": "weekends_only"}

    result = run(case(answers=answers, expected_application=expected), *outputs)

    assert result.outcome == "passed"
    assert result.turns == 7


def test_a_run_with_an_off_topic_question_uses_the_next_answer_of_the_same_step() -> None:
    answers: dict[Step, tuple[str, ...]] = ANSWERS | {
        "ask_zone": ("how much does it pay?", "I live in Coyoacán")
    }
    outputs = [*HAPPY_EXTRACTIONS[:2], extraction(off_topic_question=True), *HAPPY_EXTRACTIONS[2:]]

    result = run(case(answers=answers), *outputs)

    assert result.outcome == "passed"
    assert result.turns == 10


def test_reaching_a_step_whose_row_has_no_answers_left_fails_with_that_step() -> None:
    # The model misses the shift the first time, so Sazi asks for it again: the row has one answer.
    outputs = list(HAPPY_EXTRACTIONS)
    outputs[5] = extraction(preferred_shift=None)

    result = run(case(), *outputs)

    assert result.outcome == "failed"
    assert result.reason == "answers_exhausted"
    assert result.exhausted_step == "ask_schedule"
    assert result.turns == 6
    assert result.end is None


def _summary_shown(times: int, *, then_yes: bool) -> tuple[Case, list[dict[str, Any]]]:
    """A case whose candidate doesn't confirm the summary `times` times."""
    answers: dict[Step, tuple[str, ...]] = {**ANSWERS, "show_summary": ("hmm",) * times + ("yes",)}
    outputs = [*HAPPY_EXTRACTIONS[:-1], *[extraction(confirmation=None)] * times]
    if then_yes:
        outputs.append(extraction(confirmation="yes"))
    return case(answers=answers), outputs


def test_a_conversation_that_ends_in_exactly_25_turns_passes() -> None:
    c, outputs = _summary_shown(16, then_yes=True)

    result = run(c, *outputs)

    assert result.outcome == "passed"
    assert result.turns == 25


def test_a_conversation_that_has_not_ended_after_25_turns_fails() -> None:
    c, outputs = _summary_shown(17, then_yes=False)

    result = run(c, *outputs)

    assert result.outcome == "failed"
    assert result.reason == "max_turns"
    assert result.turns == 25


class FailingExtractor(FakeExtractor):
    """Returns the outputs in order and then raises `error`."""

    def __init__(self, error: BaseException, *outputs: dict[str, Any]) -> None:
        super().__init__(*outputs)
        self._error = error
        self._left = len(outputs)

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        if self._left == 0:
            raise self._error
        self._left -= 1
        return super().complete(messages, schema)


@pytest.mark.parametrize("error", [ModelTimeout("too slow"), ProviderError("broken")])
def test_a_timeout_or_a_provider_error_fails_as_a_model_error(error: Exception) -> None:
    result = run(case(), extractor=FailingExtractor(error, *HAPPY_EXTRACTIONS[:3]))

    assert result.outcome == "failed"
    assert result.reason == "model_error"
    assert result.turns == 3


def test_running_out_of_the_free_limit_is_not_a_failure() -> None:
    result = run(case(), extractor=FailingExtractor(RateLimited("limit"), *HAPPY_EXTRACTIONS[:3]))

    assert result.outcome == "rate_limited"
    assert result.reason is None


def clients(*extractors: FakeExtractor) -> Callable[[], tuple[ModelClient, ModelClient]]:
    """Hands out one extractor per run, in order, each with a fresh writer."""
    pending = list(extractors)
    return lambda: (pending.pop(0), FakeWriter())


def happy() -> FakeExtractor:
    return FakeExtractor(*HAPPY_EXTRACTIONS)


def limited() -> FakeExtractor:
    return FailingExtractor(RateLimited("limit"), *HAPPY_EXTRACTIONS[:2])


def wrong_shift() -> FakeExtractor:
    outputs = list(HAPPY_EXTRACTIONS)
    outputs[5] = extraction(preferred_shift="morning")
    return FakeExtractor(*outputs)


def batch(tmp_path: Path, cases: list[Case], *extractors: FakeExtractor, runs: int = 3) -> Batch:
    return run_batch(
        cases,
        runs=runs,
        clients=clients(*extractors),
        zones=SAMPLE_CATALOG,
        vacancy_id="test-vacancy",
        directory=tmp_path,
    )


def test_a_case_missing_runs_because_of_the_free_limit_has_an_incomplete_pass_3(tmp_path: Path) -> None:
    result = batch(
        tmp_path,
        [case(number=1), case(number=6), case(number=8)],
        happy(), happy(), happy(),
        happy(), limited(), happy(),
        happy(), wrong_shift(), happy(),
    )

    assert [(c.case.number, c.passed, c.counted, c.pass_k) for c in result.cases] == [
        (1, 3, 3, True),
        (6, 2, 2, None),
        (8, 2, 3, False),
    ]
    # Only the complete cases count: 1 of 2.
    assert (result.pass_k_passed, result.pass_k_complete) == (1, 2)


def test_ctrl_c_keeps_the_finished_runs_and_marks_the_batch_as_interrupted(tmp_path: Path) -> None:
    ctrl_c = FailingExtractor(KeyboardInterrupt(), *HAPPY_EXTRACTIONS[:4])

    result = batch(tmp_path, [case(number=1), case(number=6)], happy(), ctrl_c)

    assert result.interrupted
    assert [(c.case.number, len(c.runs), c.pass_k) for c in result.cases] == [(1, 1, None)]


def test_the_report_gives_hits_per_case_failures_with_their_fields_and_pass_3(tmp_path: Path) -> None:
    batch(
        tmp_path,
        [case(number=1), case(number=6), case(number=8)],
        happy(), happy(), happy(),
        happy(), limited(), happy(),
        happy(), wrong_shift(), happy(),
    )

    report = (tmp_path / "report.md").read_text()
    assert "- Extracción: fake:fake-model\n- Redacción: fake:fake-model\n" in report
    assert "| 1 | happy path | 3/3 | sí |" in report
    assert "| 6 | happy path | 2/3 | incompleto |" in report
    assert "| 8 | happy path | 2/3 | no |" in report
    assert "pass^3 de la tanda: 1/2 casos (50 %)" in report
    assert "### Caso 8, ejecución 2: campos distintos" in report
    assert "| preferred_shift | `\"evening\"` | `\"morning\"` |" in report
    assert "Transcripción: `transcripts/case08-run2.md`" in report
    assert "Caso 6, ejecución 2: límite agotado" in report
    assert "interrumpida" not in report
    assert (tmp_path / "transcripts" / "case08-run2.md").exists()
    assert (tmp_path / "transcripts" / "case08-run2.json").exists()


def test_an_interrupted_batch_still_writes_the_report_of_what_finished(tmp_path: Path) -> None:
    ctrl_c = FailingExtractor(KeyboardInterrupt(), *HAPPY_EXTRACTIONS[:4])

    batch(tmp_path, [case(number=1), case(number=6)], happy(), ctrl_c)

    report = (tmp_path / "report.md").read_text()
    assert "**Tanda interrumpida.**" in report
    assert "| 1 | happy path | 1/1 | incompleto |" in report


CASE_YAML = """\
case: 6
title: single-word name
answers:
  ask_name: [Mario, López]
  ask_license: ["yes"]
expected_end: application_created
expected_application:
  full_name: Mario López
  start_date: 2027-01-14
"""


def test_a_case_file_loads_with_the_default_today(tmp_path: Path) -> None:
    path = tmp_path / "06-single-word-name.yaml"
    path.write_text(CASE_YAML)

    loaded = load_case(path)

    assert loaded.number == 6
    assert loaded.title == "single-word name"
    assert loaded.today == TODAY
    assert loaded.answers == {"ask_name": ("Mario", "López"), "ask_license": ("yes",)}
    assert loaded.expected_end == "application_created"
    assert loaded.expected_application == {"full_name": "Mario López", "start_date": "2027-01-14"}


def test_a_case_can_fix_its_own_today(tmp_path: Path) -> None:
    path = tmp_path / "06-single-word-name.yaml"
    path.write_text(CASE_YAML + "today: 2027-12-31T23:30:00-06:00\n")

    assert load_case(path).today == datetime(2027, 12, 31, 23, 30, tzinfo=ZoneInfo("America/Mexico_City"))


@pytest.mark.parametrize(
    "broken",
    [
        CASE_YAML.replace("ask_license", "ask_licence"),
        CASE_YAML.replace("application_created", "created"),
        CASE_YAML.replace("case: 6", "case: 7"),
        CASE_YAML + "unexpected: 1\n",
        CASE_YAML.split("expected_application")[0],
        CASE_YAML + "today: 2027-01-13T10:00:00\n",
    ],
    ids=["unknown step", "unknown end", "number unlike the file's", "unknown field",
         "application missing", "today without offset"],
)
def test_a_broken_case_file_is_refused(tmp_path: Path, broken: str) -> None:
    path = tmp_path / "06-single-word-name.yaml"
    path.write_text(broken)

    with pytest.raises(CaseError):
        load_case(path)


def _case_files(directory: Path, *numbers: int) -> Path:
    for n in numbers:
        (directory / f"{n:02d}-case.yaml").write_text(CASE_YAML.replace("case: 6", f"case: {n}"))
    return directory


def test_without_numbers_the_first_batch_cases_that_exist_are_chosen(tmp_path: Path) -> None:
    directory = _case_files(tmp_path, 6, 1, 5)

    assert [c.number for c in select_cases(directory)] == [1, 6]


def test_all_chooses_every_case(tmp_path: Path) -> None:
    directory = _case_files(tmp_path, 6, 1, 5)

    assert [c.number for c in select_cases(directory, every=True)] == [1, 5, 6]


def test_numbers_choose_those_cases_and_a_missing_one_is_refused(tmp_path: Path) -> None:
    directory = _case_files(tmp_path, 6, 1, 5)

    assert [c.number for c in select_cases(directory, [5, 1])] == [1, 5]
    with pytest.raises(CaseError, match="12"):
        select_cases(directory, [1, 12])


COMBINED_YAML = """\
case: B
title: Spanish and license "no" confirmed
combines: [4, 2]
answers:
  ask_name: ["Hola, soy Ana Ruiz"]
  ask_license: ["no"]
  confirm_no_license: ["no, no tengo"]
expected_end: closed_no_license
"""


def _combined_file(directory: Path, text: str = COMBINED_YAML) -> Path:
    (directory / "B-combined.yaml").write_text(text)
    return directory


def test_a_combined_case_is_chosen_by_its_letter_and_lists_the_cases_it_combines(
    tmp_path: Path,
) -> None:
    directory = _combined_file(_case_files(tmp_path, 2, 4))

    [combined] = select_cases(directory, ["B"])

    assert combined.number == "B"
    assert combined.combines == (4, 2)
    assert combined.expected_end == "closed_no_license"


def test_combined_cases_are_left_out_of_the_first_batch_but_go_in_with_all(tmp_path: Path) -> None:
    directory = _combined_file(_case_files(tmp_path, 4, 2))

    assert [c.number for c in select_cases(directory)] == [2, 4]
    assert [c.number for c in select_cases(directory, every=True)] == [2, 4, "B"]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("B-combined.yaml", COMBINED_YAML.replace("combines: [4, 2]\n", "")),
        ("B-combined.yaml", COMBINED_YAML.replace("[4, 2]", "[4]")),
        ("B-combined.yaml", COMBINED_YAML.replace("[4, 2]", "[4, B]")),
        ("B-combined.yaml", COMBINED_YAML.replace("case: B", "case: C")),
        ("B-combined.yaml", COMBINED_YAML.replace("case: B", "case: b")),
        ("02-combined.yaml", COMBINED_YAML.replace("case: B", "case: 2")),
    ],
    ids=["no list of cases", "a single case", "a letter in the list", "letter unlike the file's",
         "small letter", "individual case with a list"],
)
def test_a_broken_combined_case_file_is_refused(tmp_path: Path, name: str, text: str) -> None:
    path = tmp_path / name
    path.write_text(text)

    with pytest.raises(CaseError):
        load_case(path)


def test_a_combined_case_runs_in_a_batch_under_its_letter(tmp_path: Path) -> None:
    batch(tmp_path, [case(number="C")], wrong_shift(), runs=1)

    assert (tmp_path / "transcripts" / "caseC-run1.md").exists()
    report = (tmp_path / "report.md").read_text()
    assert "| C | happy path | 0/1 | no |" in report
    assert "transcripts/caseC-run1.md" in report


def test_asking_for_a_missing_number_and_a_missing_letter_is_refused_naming_both(
    tmp_path: Path,
) -> None:
    directory = _case_files(tmp_path, 1)

    with pytest.raises(CaseError, match="5, D"):
        select_cases(directory, ["D", 5])


def test_a_combined_case_whose_individual_case_is_missing_is_refused(tmp_path: Path) -> None:
    directory = _combined_file(_case_files(tmp_path, 2))

    with pytest.raises(CaseError, match=r"B-combined\.yaml.*\b4\b"):
        select_cases(directory, ["B"])


def test_the_repo_cases_load() -> None:
    cases = select_cases(Path(__file__).resolve().parents[1] / "cases", every=True)

    assert {1, 6, "B", "C"} <= {c.number for c in cases}


def test_ctrl_c_during_the_first_run_still_writes_the_report(tmp_path: Path) -> None:
    ctrl_c = FailingExtractor(KeyboardInterrupt(), *HAPPY_EXTRACTIONS[:2])
    directory = tmp_path / "batch"

    batch(directory, [case(number=1)], ctrl_c)

    assert "**Tanda interrumpida.**" in (directory / "report.md").read_text()
