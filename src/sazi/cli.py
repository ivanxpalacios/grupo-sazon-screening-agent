"""Línea de comandos: `sazi chat` (conversar con Sazi en la terminal)."""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sazi.interview import IMPLEMENTED_STEPS, Interview
from sazi.models import ConfigError, ModelClient, ModelError, load_models_config, make_client
from sazi.transcript import Transcript
from sazi.zones import ZoneCatalog

ROOT = Path(__file__).resolve().parents[2]
MODELS_TOML = ROOT / "models.toml"
CHAT_RESULTS = ROOT / "results" / "chat"
VACANCY_ID = "grupo-sazon-delivery-driver"
MEXICO_CITY = ZoneInfo("America/Mexico_City")

GREY, BOLD, END = "\033[90m", "\033[1m", "\033[0m"


def now() -> datetime:
    return datetime.now(MEXICO_CITY)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sazi")
    commands = parser.add_subparsers(dest="command", required=True)
    chat_parser = commands.add_parser("chat", help="conversar con Sazi en la terminal")
    chat_parser.add_argument("--extraction", metavar="PROVEEDOR:MODELO")
    chat_parser.add_argument("--writing", metavar="PROVEEDOR:MODELO")
    args = parser.parse_args(argv)

    try:
        config = load_models_config(MODELS_TOML, extraction=args.extraction, writing=args.writing)
    except ConfigError as e:
        print(e, file=sys.stderr)
        return 2
    return chat(make_client(config.extraction), make_client(config.writing))


def chat(extraction: ModelClient, writing: ModelClient) -> int:
    """Iván hace de candidato. Termina al llegar a un paso que aún no está implementado."""
    started_at = now()
    interview = Interview(
        extraction=extraction,
        writing=writing,
        zones=ZoneCatalog(),
        clock=now,
        vacancy_id=VACANCY_ID,
    )
    transcript = Transcript(started_at=started_at, extraction=extraction.stage, writing=writing.stage)
    print(f"{GREY}Extracción: {extraction.stage.provider}:{extraction.stage.model} · "
          f"redacción: {writing.stage.provider}:{writing.stage.model}. "
          f"Línea vacía o Ctrl-D para salir.{END}\n")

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
