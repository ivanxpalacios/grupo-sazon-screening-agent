"""Command line: `sazi chat` (chat with Sazi in the terminal)."""

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from sazi.interview import IMPLEMENTED_STEPS, Clock, Interview
from sazi.models import ConfigError, ModelClient, ModelError, load_models_config, make_client
from sazi.start_date import MEXICO_CITY
from sazi.transcript import Transcript
from sazi.zones import ZoneCatalog

ROOT = Path(__file__).resolve().parents[2]
MODELS_TOML = ROOT / "models.toml"
CHAT_RESULTS = ROOT / "results" / "chat"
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
    chat_parser.add_argument("--extraction", metavar="PROVEEDOR:MODELO")
    chat_parser.add_argument("--writing", metavar="PROVEEDOR:MODELO")
    chat_parser.add_argument(
        "--today", metavar="FECHA", type=date.fromisoformat,
        help="simula otra fecha de hoy (AAAA-MM-DD), a la hora actual de Ciudad de México",
    )
    args = parser.parse_args(argv)

    try:
        config = load_models_config(MODELS_TOML, extraction=args.extraction, writing=args.writing)
    except ConfigError as e:
        print(e, file=sys.stderr)
        return 2
    return chat(make_client(config.extraction), make_client(config.writing), clock_for(args.today))


def chat(extraction: ModelClient, writing: ModelClient, clock: Clock = now) -> int:
    """Iván plays the candidate. Ends with the interview or on reaching a step that isn't
    implemented yet."""
    started_at = now()
    interview = Interview(
        extraction=extraction,
        writing=writing,
        zones=ZoneCatalog(),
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
        step, end = greeting.step, greeting.end
        while end is None and step in IMPLEMENTED_STEPS:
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
            step, end = reply.step, reply.end
            if reply.application is not None:
                application = json.dumps(reply.application, ensure_ascii=False, indent=2)
                print(f"\n{GREY}Final: {end}. Solicitud:{END}\n{application}")
        if end is None and step not in IMPLEMENTED_STEPS:
            print(f"\n{GREY}El paso {step} llega en el ticket siguiente: el chat termina aquí.{END}")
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
