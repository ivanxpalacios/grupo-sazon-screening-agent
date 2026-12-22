"""Transcript of a finished conversation, in JSON and Markdown."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sazi.interview import Reply, TurnReply
from sazi.models import StageConfig


class Transcript:
    def __init__(self, *, started_at: datetime, extraction: StageConfig, writing: StageConfig) -> None:
        self._stages = {"extraction": extraction, "writing": writing}
        self._data: dict[str, Any] = {
            "started_at": started_at.isoformat(timespec="seconds"),
            "stages": {"extraction": extraction.as_dict(), "writing": writing.as_dict()},
            "greeting": None,
            "turns": [],
            "end": None,
            "application": None,
        }

    def add_greeting(self, reply: Reply) -> None:
        self._data["greeting"] = reply.message

    def add_turn(self, candidate: str, reply: TurnReply) -> None:
        turn = reply.turn
        self._data["turns"].append(
            {
                "step": turn.pending_step,
                "candidate": candidate,
                "sazi": reply.message,
                "writing_instruction": turn.writing_instruction,
                "extraction_raw": turn.extraction_raw,
                "accepted": turn.accepted,
                "language": turn.language,
                "seconds": turn.seconds,
                "next_step": reply.step,
            }
        )
        self._data["end"] = reply.end
        self._data["application"] = reply.application

    def note_case(self, number: int | str, title: str, today: datetime) -> None:
        self._data["case"] = {"number": number, "title": title, "today": today.isoformat()}

    def note_error(self, error: str) -> None:
        self._data["error"] = error

    def write(self, directory: Path, stem: str) -> tuple[Path, Path]:
        directory.mkdir(parents=True, exist_ok=True)
        json_path = directory / f"{stem}.json"
        md_path = directory / f"{stem}.md"
        json_path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2) + "\n")
        md_path.write_text(self._markdown())
        return json_path, md_path

    def _markdown(self) -> str:
        d = self._data
        lines = [f"# Transcripción del {d['started_at']}", ""]
        if case := d.get("case"):
            lines += [f"Caso {case['number']}: {case['title']}. Hoy simulado: {case['today']}.", ""]
        lines += ["## Modelos", ""]
        for name, stage in self._stages.items():
            params = ", ".join(
                f"{k}={v}" for k, v in stage.as_dict().items() if k not in ("provider", "model")
            )
            lines.append(f"- **{name}:** {stage.label} ({params})")
        lines += ["", "## Conversación", ""]
        if d["greeting"]:
            lines += [f"**Sazi:** {d['greeting']}", ""]
        for i, t in enumerate(d["turns"], 1):
            seconds = ", ".join(f"{k} {v:.1f} s" for k, v in t["seconds"].items())
            lines += [
                f"### Turno {i} · paso `{t['step']}` → `{t['next_step']}`",
                "",
                f"**Candidato:** {t['candidate']}",
                "",
                f"**Sazi:** {t['sazi']}",
                "",
                f"- Aceptado: `{json.dumps(t['accepted'], ensure_ascii=False)}`",
                f"- Idioma: `{t['language']}`",
                f"- Tiempo: {seconds}",
                "",
                *self._instruction_lines(t["writing_instruction"]),
                "Extracción (JSON crudo):",
                "",
                "```json",
                t["extraction_raw"].strip(),
                "```",
                "",
            ]
        if d.get("error"):
            lines += [f"**Error:** {d['error']}", ""]
        if d["end"]:
            lines += [f"**Final:** `{d['end']}`", ""]
        if d["application"]:
            app = json.dumps(d["application"], ensure_ascii=False, indent=2)
            lines += ["## Solicitud", "", "```json", app, "```", ""]
        return "\n".join(lines)

    @staticmethod
    def _instruction_lines(instruction: str | None) -> list[str]:
        if instruction is None:
            return ["Sin redacción: el mensaje lo escribió el código.", ""]
        return ["Instrucción para la redacción:", "", "```text", instruction, "```", ""]
