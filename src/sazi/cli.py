"""Command line: `sazi chat` (chat with Sazi in the terminal), `sazi serve` (the server of the web
chat) and `sazi cases` (run a batch of development cases)."""

import argparse
import json
import os
import sys
import time
from datetime import date, datetime
from pathlib import Path

import uvicorn
from dotenv import dotenv_values

from sazi.applications import add_examples_if_empty, save_application
from sazi.evaluation import (
    REASON_LABELS, Case, CaseError, CaseNumber, Run, batch_directory, run_batch, select_cases,
)
from sazi.interview import Clock, Interview, TurnReply
from sazi.models import (
    ConfigError, ModelClient, ModelError, ModelsConfig, load_models_config, make_clients,
)
from sazi.server import create_app
from sazi.start_date import MEXICO_CITY
from sazi.transcript import Transcript
from sazi.zones import CatalogMissing, ZoneCatalog, load_catalog

ROOT = Path(__file__).resolve().parents[2]
MODELS_TOML = ROOT / "models.toml"
# Secrets such as GROQ_API_KEY, ignored by git.
DOTENV = ROOT / ".env"
RESULTS = ROOT / "results"
CHAT_RESULTS = RESULTS / "chat"
CASES = ROOT / "cases"
# Local copy of the postal code catalog, ignored by git: scripts/update_catalog.py creates it.
CATALOG = ROOT / "data" / "postal-codes-cdmx.csv"
# The applications created by the terminal and web chats, ignored by git: personal data.
APPLICATIONS = ROOT / "data" / "applications"
# Fictional applications, in git, copied into APPLICATIONS by `sazi serve` while it has none.
EXAMPLE_APPLICATIONS = ROOT / "data" / "example-applications"
VACANCY_ID = "grupo-sazon-delivery-driver"

GREY, BOLD, END = "\033[90m", "\033[1m", "\033[0m"


def now() -> datetime:
    return datetime.now(MEXICO_CITY)


def clock_for(today: date | None) -> Clock:
    """The real clock or, with `--today`, that date at the current time of day."""
    if today is None:
        return now
    return lambda: datetime.combine(today, now().timetz())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sazi")
    commands = parser.add_subparsers(dest="command", required=True)
    chat_parser = commands.add_parser("chat", help="conversar con Sazi en la terminal")
    cases_parser = commands.add_parser("cases", help="correr una tanda de casos de desarrollo")
    cases_parser.add_argument(
        "numbers", nargs="*", type=_case_number, metavar="NÚMERO",
        help="los casos que correr (un combinado, por su letra); sin números ni --all, la "
        "primera tanda",
    )
    cases_parser.add_argument("--all", action="store_true", help="todos los casos de cases/")
    cases_parser.add_argument(
        "--runs", type=_positive, default=3, metavar="N", help="ejecuciones por caso (3)"
    )
    serve_parser = commands.add_parser("serve", help="arrancar el servidor del chat web")
    serve_parser.add_argument("--port", type=int, default=8000, help="puerto (8000)")
    for sub in (chat_parser, serve_parser):
        sub.add_argument(
            "--today", metavar="FECHA", type=date.fromisoformat,
            help="simula otra fecha de hoy (AAAA-MM-DD), a la hora actual de Ciudad de México",
        )
    for sub in (chat_parser, cases_parser, serve_parser):
        sub.add_argument("--extraction", metavar="PROVEEDOR:MODELO")
        sub.add_argument("--writing", metavar="PROVEEDOR:MODELO")
    args = parser.parse_args(argv)

    # Both startup checks run, so a missing catalog does not hide a missing Groq key.
    zones = clients = None
    try:
        zones = load_catalog(CATALOG)
    except CatalogMissing as e:
        print(e, file=sys.stderr)
    try:
        config = load_models_config(MODELS_TOML, extraction=args.extraction, writing=args.writing)
        clients = make_clients(config, env={**dotenv_values(DOTENV), **os.environ})
    except ConfigError as e:
        print(e, file=sys.stderr)
    if zones is None or clients is None:
        return 2
    if args.command == "cases":
        return cases(clients, zones, args.numbers, every=args.all, runs=args.runs)
    if args.command == "serve":
        return serve(*clients, zones, clock_for(args.today), port=args.port)
    return chat(*clients, zones, clock_for(args.today))


def _case_number(value: str) -> CaseNumber:
    """`6` for an individual case; `B` (or `b`) for a combined one. Choosing the cases says if
    there is no such case."""
    return int(value) if value.isdigit() else value.upper()


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("debe ser 1 o más")
    return number


def chat(
    extraction: ModelClient, writing: ModelClient, zones: ZoneCatalog, clock: Clock = now
) -> int:
    """Iván plays the candidate. Ends with the interview, an empty line or Ctrl-D."""
    started_at = now()
    interview = Interview(
        extraction=extraction,
        writing=writing,
        zones=zones,
        clock=clock,
        vacancy_id=VACANCY_ID,
    )
    transcript = Transcript(started_at=started_at, extraction=extraction.stage, writing=writing.stage)
    simulated = "" if clock is now else f" Hoy simulado: {clock().date().isoformat()}."
    print(f"{GREY}Extracción: {extraction.stage.label} · redacción: {writing.stage.label}."
          f"{simulated} Línea vacía o Ctrl-D para salir.{END}\n")

    greeting = interview.start()
    transcript.add_greeting(greeting)
    print(f"{BOLD}Sazi:{END} {greeting.message}")
    status = 0
    try:
        end = greeting.end
        while end is None:
            try:
                message = input("\nTú: ").strip()
            except EOFError:
                break
            if not message:
                break
            reply = interview.respond(message)
            transcript.add_turn(message, reply)
            seconds = " · ".join(f"{k} {v:.1f} s" for k, v in reply.turn.seconds.items())
            print(f"{BOLD}Sazi:{END} {reply.message}  {GREY}({reply.step}; {seconds}){END}")
            end = reply.end
            if reply.application is not None:
                application = json.dumps(reply.application, ensure_ascii=False, indent=2)
                try:
                    path = save_application(APPLICATIONS, reply.application)
                    saved = f"guardada en {path.relative_to(ROOT)}"
                except OSError as e:
                    # The transcript below still keeps the application.
                    saved = f"no se pudo guardar: {e}"
                    status = 1
                print(f"\n{GREY}Final: {end}. Solicitud ({saved}):{END}\n{application}")
            elif end is not None:
                print(f"\n{GREY}Final: {end}. No se creó solicitud.{END}")
    except ModelError as e:
        transcript.note_error(f"{type(e).__name__}: {e}")
        print(f"\nError del modelo: {e}", file=sys.stderr)
        status = 1
    except KeyboardInterrupt:
        print()
    finally:
        json_path, md_path = transcript.write(CHAT_RESULTS, started_at.strftime("%Y%m%d_%H%M%S"))
        print(f"{GREY}Transcripción: {json_path.relative_to(ROOT)} y {md_path.relative_to(ROOT)}{END}")
    return status


def serve(
    extraction: ModelClient, writing: ModelClient, zones: ZoneCatalog, clock: Clock, *, port: int
) -> int:
    """The web chat's server, on this computer only. The web app's dev server forwards to it."""

    def new_interview() -> Interview:
        return Interview(
            extraction=extraction, writing=writing, zones=zones, clock=clock, vacancy_id=VACANCY_ID
        )

    add_examples_if_empty(APPLICATIONS, EXAMPLE_APPLICATIONS)
    print(f"{GREY}Extracción: {extraction.stage.label} · redacción: {writing.stage.label}. "
          f"Ctrl-C para parar.{END}\n")
    uvicorn.run(create_app(new_interview, APPLICATIONS), host="127.0.0.1", port=port)
    return 0


def cases(
    clients: tuple[ModelClient, ModelClient],
    zones: ZoneCatalog,
    numbers: list[CaseNumber],
    *,
    every: bool,
    runs: int,
) -> int:
    """Runs a batch of development cases with the real model and writes the report."""
    try:
        chosen = select_cases(CASES, numbers, every=every)
    except CaseError as e:
        print(e, file=sys.stderr)
        return 2
    if not chosen:
        print(f"No hay casos que correr en {CASES.relative_to(ROOT)}.", file=sys.stderr)
        return 2
    config = ModelsConfig(extraction=clients[0].stage, writing=clients[1].stage)
    directory = batch_directory(RESULTS, now(), config)
    print(f"{GREY}Extracción: {config.extraction.label} · redacción: {config.writing.label}. "
          f"{len(chosen)} casos × {runs} ejecuciones. Ctrl-C para parar.{END}\n")
    batch = run_batch(
        chosen,
        runs=runs,
        clients=lambda: clients,
        zones=zones,
        vacancy_id=VACANCY_ID,
        directory=directory,
        progress=_TerminalProgress(),
    )
    if batch.interrupted:
        print(f"\n{BOLD}Tanda interrumpida.{END}")
    k = batch.runs_per_case
    print(f"\n{BOLD}pass^{k}: {batch.pass_k_passed}/{batch.pass_k_complete} casos.{END} "
          f"Informe: {(directory / 'report.md').relative_to(ROOT)}")
    return 0


_OUTCOMES = {"passed": "pasa", "failed": "falla", "rate_limited": "límite agotado (no cuenta)"}


class _TerminalProgress:
    """One line per run, with a dot per turn."""

    def __init__(self) -> None:
        self._started = 0.0

    def run_started(self, case: Case, index: int, runs: int) -> None:
        self._started = time.perf_counter()
        print(f"Caso {case.number} · {case.title} · ejecución {index}/{runs} ", end="", flush=True)

    def turn_done(self, reply: TurnReply) -> None:
        print(".", end="", flush=True)

    def run_finished(self, run: Run) -> None:
        seconds = time.perf_counter() - self._started
        reason = f": {REASON_LABELS[run.reason]}" if run.reason else ""
        print(f" {_OUTCOMES[run.outcome]}{reason} {GREY}({run.turns} turnos, {seconds:.0f} s){END}")
