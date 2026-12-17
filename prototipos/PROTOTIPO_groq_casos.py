# /// script
# requires-python = ">=3.13"
# dependencies = ["ollama>=0.6.5", "openai>=1.0"]
# ///
"""PROTOTIPO DESECHABLE. Los 6 casos autorizados para Groq (una llamada por caso).

    uv run prototipos/PROTOTIPO_groq_casos.py 1            # solo el caso 1
    uv run prototipos/PROTOTIPO_groq_casos.py 2 3 4 5 6
    uv run prototipos/PROTOTIPO_groq_casos.py 5 6 --modelo gemma4:12b   # lo mismo en local (gratis)
Necesita GROQ_API_KEY en el entorno para un modelo con "/".
"""

import argparse
import datetime as dt
import json
import sys

import PROTOTIPO_prompts as P

SIN_EJEMPLOS = ("  Use an option only if the answer maps to it whatever today's date is (\"tomorrow\", \"next Monday\", "
                "\"in 10 days\"). If it depends on today's date (\"end of the month\", \"on January 20th\", \"in January\") "
                "or is vague (\"when I'm free\"), use \"unclear\".\n")
INICIO = ("¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, "
          "en un mes o menos, o en más de un mes?")

# (paso, último mensaje de Sazi, mensaje del candidato, sin ejemplos de días)
CASOS = {
    1: ("ask driver's license", "Thanks, Mario. Do you have a valid driver's license?", "yes", False),
    2: ("ask driver's license", "Gracias, Roberto. ¿Tiene licencia de conducir vigente?",
        "Buenas tardes. Sí, cuento con licencia vigente desde hace muchos años.", False),
    3: ("confirm: no valid license", "Just to confirm: you don't currently have a valid driver's license?",
        "wait, yes I do have one", False),
    4: ("confirm: no valid license", "Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?",
        "no, no tengo", False),
    5: ("ask start availability", INICIO, "en 10 días", True),
    6: ("ask start availability", INICIO, "en tres semanas", True),
}


def prompt(sin_ejemplos):
    texto = P.PROMPT_EXTRACCION
    if sin_ejemplos:
        a = texto.index("  Use an option only if")
        b = texto.index("If it depends", a)
        fin = texto.index("\n", b) + 1
        texto = texto[:a] + SIN_EJEMPLOS + texto[fin:]
    return texto.format(zonas=", ".join(f"{v} ({k})" for k, v in P.ZONAS.items()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("casos", nargs="+", type=int)
    p.add_argument("--modelo", default="openai/gpt-oss-120b")
    a = p.parse_args()
    P.MODELO = a.modelo
    salida = P.RAIZ / "prototipos/resultados" / f"casos_{a.modelo.replace('/', '_')}_{dt.datetime.now():%Y%m%d_%H%M%S}.txt"
    with salida.open("w") as f:
        for n in a.casos:
            paso, sazi, candidato, sin_ej = CASOS[n]
            mensajes = [{"role": "system", "content": prompt(sin_ej)},
                        {"role": "user", "content": P.CONTEXTO_EXTRACCION.format(hoy=P.hoy(), paso=paso, sazi=sazi, candidato=candidato)}]
            try:
                r = P.llamar(mensajes, formato=P.ESQUEMA, temperatura=0, num_predict=400)
                datos = json.loads(r)
                texto = json.dumps({k: v for k, v in datos.items() if v not in (None, False)}, ensure_ascii=False)
            except Exception as e:  # noqa: BLE001 (prototipo)
                texto = f"ERROR: {e}"
                print(f"Caso {n}: {texto}")
                f.write(f"Caso {n} | {candidato!r}\n  {texto}\n")
                sys.exit(1)
            linea = f"Caso {n} | Sazi: {sazi!r} | candidato: {candidato!r}{' | sin ejemplos de días' if sin_ej else ''}\n  {texto}"
            print(linea)
            f.write(linea + "\n")
    print(f"Registro: {salida.relative_to(P.RAIZ)}")


if __name__ == "__main__":
    main()
