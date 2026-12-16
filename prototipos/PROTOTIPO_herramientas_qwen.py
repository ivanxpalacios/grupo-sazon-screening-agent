# /// script
# requires-python = ">=3.13"
# dependencies = ["ollama>=0.6.5", "openai>=1.0"]
# ///
"""PROTOTIPO DESECHABLE: no es código del esqueleto.

Pregunta que responde (ticket "Prueba mínima de llamadas a herramientas con el
modelo elegido"): ¿qwen3.5:9b usa bien las herramientas en una conversación real
de Sazi? Solo cubre las etapas 2 (nombre) y 3 (licencia).

Uso:
    uv run prototipos/PROTOTIPO_herramientas_qwen.py            # chat por terminal
    uv run prototipos/PROTOTIPO_herramientas_qwen.py --guiones  # todos los guiones, 3 veces
    uv run prototipos/PROTOTIPO_herramientas_qwen.py --guiones varios_datos --veces 5
    ... --herramientas generica   # una sola save_field(field, value) en vez de una por dato
    ... --herramientas extraccion # sin herramientas: el código extrae con JSON fijo y decide el paso
    ... --modelo qwen3.5:4b
    ... --modelo openai/gpt-oss-120b   # un nombre con "/" va a Groq (necesita GROQ_API_KEY)
"""

import argparse
import json
import os
import re
import time

from ollama import Client
from ollama._utils import convert_function_to_tool

chat = Client(timeout=120).chat  # una llamada colgada falla en 2 min en vez de bloquear la batería


# ---------------------------------------------------------------- proveedores
# El historial se guarda en un formato neutro y se convierte para cada proveedor:
#   {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "arguments": dict}]}
#   {"role": "tool", "id": str, "name": str, "content": str}
# Un modelo con "/" en el nombre (openai/gpt-oss-120b) va a Groq; el resto, a Ollama.

_groq = None


def _a_ollama(m):
    if m["role"] == "tool":
        return {"role": "tool", "tool_name": m["name"], "content": m["content"]}
    if m.get("tool_calls"):
        return {"role": "assistant", "content": m["content"] or "",
                "tool_calls": [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in m["tool_calls"]]}
    return {"role": m["role"], "content": m["content"]}


def _a_openai(m):
    if m["role"] == "tool":
        return {"role": "tool", "tool_call_id": m["id"], "content": m["content"]}
    if m.get("tool_calls"):
        return {"role": "assistant", "content": m["content"] or "",
                "tool_calls": [{"id": c["id"], "type": "function",
                                "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}}
                               for c in m["tool_calls"]]}
    return {"role": m["role"], "content": m["content"]}


def llamar(modelo, mensajes, herramientas=None, esquema=None, temperatura=0.7):
    """Una llamada al modelo. Devuelve el mensaje en formato neutro y avisos (razonamiento visible)."""
    if "/" not in modelo:
        r = chat(model=modelo, messages=[_a_ollama(m) for m in mensajes], tools=herramientas or None,
                 think=False, format=esquema, options={**OPCIONES, "temperature": temperatura})
        llamadas = [{"id": f"c{i}", "name": c.function.name, "arguments": dict(c.function.arguments)}
                    for i, c in enumerate(r.message.tool_calls or [])]
        aviso = f"vino razonamiento aunque think=False ({len(r.message.thinking)} caracteres)" if r.message.thinking else None
        return {"role": "assistant", "content": r.message.content, "tool_calls": llamadas}, aviso

    global _groq
    if _groq is None:
        from openai import OpenAI
        _groq = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=os.environ["GROQ_API_KEY"], timeout=120)
    extra = {}
    if herramientas:
        extra["tools"] = [convert_function_to_tool(f).model_dump(exclude_none=True) for f in herramientas]
    if esquema:
        extra["response_format"] = {"type": "json_schema",
                                    "json_schema": {"name": "extraccion", "strict": True,
                                                    "schema": {**esquema, "additionalProperties": False}}}
    r = _groq.chat.completions.create(model=modelo, messages=[_a_openai(m) for m in mensajes], temperature=temperatura,
                                      reasoning_effort="low", max_completion_tokens=2000, **extra)
    msg = r.choices[0].message
    llamadas = [{"id": c.id, "name": c.function.name, "arguments": json.loads(c.function.arguments or "{}")}
                for c in (msg.tool_calls or [])]
    return {"role": "assistant", "content": msg.content, "tool_calls": llamadas}, None

MODELO = "qwen3.5:9b"

SALUDO = (
    "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest "
    "in the Delivery Driver position. I'll ask you a few questions to create your "
    "application; it takes about 3 minutes. What's your full name?"
)

VOZ = """You are Sazi, Grupo Sazón's virtual hiring assistant. You are screening a candidate for the Delivery Driver position at Grupo Sazón, a restaurant chain in Mexico.

Voice: warm and to the point. One question per message, 1 or 2 sentences, plain text, no emojis, no praise of the candidate, no promises. Acknowledge briefly ("Got it.", "Thanks, {first name}.") and ask the next question in the same message.
"""

PROMPT = VOZ + """
Language: the greeting was in English. If the candidate writes in Spanish, continue in Spanish (use "tú" unless they use "usted"), with opening ¿ and ¡.

In this test you only collect two things, in this order:
1. The candidate's full name.
2. Whether they have a valid driver's license.

Saving data:
- Save every piece of data with a tool as soon as the candidate gives it, even if they give several at once. Never claim something is saved without calling the tool.
- The tool result tells you if the value was accepted. If it was rejected, follow the instruction in the result and ask again, rephrasing, without saying the answer was wrong.
- If the candidate asks something unrelated (pay, benefits...), say you don't have that information and that the recruiter will answer it later, then repeat the pending question.

When both are saved and the license is yes, acknowledge and ask which city or area they live in.
If a tool result says the conversation is closed, send exactly the closing message it gives you and nothing else.
"""

# ---------------------------------------------------------------- estado y validación

estado: dict = {}


def _reiniciar():
    estado.clear()
    estado.update({"full_name": None, "has_valid_license": None, "pendiente_confirmar_no": False, "cerrada": False,
                   "idioma": "en", "nombre_parcial": None})


PARTICULAS = {"de", "del", "la", "las", "los", "y"}


def _validar_nombre(valor: str) -> str:
    texto = " ".join(str(valor).split())
    if not texto or re.search(r"[0-9@#$%&*_=+<>/\\|]", texto):
        return "rejected: that does not look like a name. Ask again for their full name, rephrasing."
    palabras = texto.split(" ")
    if len(palabras) < 2:
        return "rejected: only one word. Ask for their last name too."
    normal = [p.lower() if (i and p.lower() in PARTICULAS) else p[:1].upper() + p[1:].lower() for i, p in enumerate(palabras)]
    estado["full_name"] = " ".join(normal)
    return f"saved full_name = {estado['full_name']!r}. Call them {normal[0]}."


def _validar_licencia(valor, confirmado=False) -> str:
    if isinstance(valor, str):
        v = valor.strip().lower()
        if v in {"true", "yes", "si", "sí"}:
            valor = True
        elif v in {"false", "no"}:
            valor = False
        else:
            return "rejected: must be true or false. Ask again whether they have a valid driver's license."
    if valor:
        estado["has_valid_license"] = True
        estado["pendiente_confirmar_no"] = False
        return "saved has_valid_license = true."
    if not confirmado:
        estado["pendiente_confirmar_no"] = True
        return ("not saved yet: a 'no' ends the interview, so first confirm it neutrally, e.g. "
                "\"Just to confirm: you don't currently have a valid driver's license?\". "
                "If they confirm, call the tool again with has_valid_license=false and confirmed=true. "
                "If they correct to yes, call it with has_valid_license=true.")
    if not estado["pendiente_confirmar_no"]:
        return "rejected: you have not asked the confirmation question yet. Ask it first."
    estado["has_valid_license"] = False
    estado["cerrada"] = True
    nombre = (estado["full_name"] or "").split(" ")[0]
    return ("conversation closed, nothing is saved. Send exactly one of these, in the candidate's language:\n"
            f"EN: Thanks for being upfront, {nombre}. A valid driver's license is required for this position, so we can't continue for now. We wish you the best!\n"
            f"ES: Gracias por tu sinceridad, {nombre}. Para este puesto la licencia de conducir es obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!")


# Variante A: una herramienta por dato
def save_full_name(full_name: str) -> str:
    """Save the candidate's full name (first name and at least one last name).

    Args:
        full_name: The full name exactly as the candidate wrote it.
    """
    return _validar_nombre(full_name)


def save_license(has_valid_license: bool, confirmed: bool = False) -> str:
    """Save whether the candidate has a valid driver's license.

    Args:
        has_valid_license: true if they have a valid license, false if not.
        confirmed: Only for a 'no': true once the candidate has confirmed they really have no valid license.
    """
    return _validar_licencia(has_valid_license, confirmed)


# Variante B: una sola herramienta genérica
def save_field(field: str, value: str, confirmed: bool = False) -> str:
    """Save one piece of the candidate's application.

    Args:
        field: Which field: "full_name" or "has_valid_license".
        value: The value. For full_name, the name as written. For has_valid_license, "true" or "false".
        confirmed: Only for has_valid_license false: true once the candidate has confirmed it.
    """
    if field == "full_name":
        return _validar_nombre(value)
    if field == "has_valid_license":
        return _validar_licencia(value, confirmed)
    return f"rejected: unknown field {field!r}. Use full_name or has_valid_license."


VARIANTES = {
    "por_dato": [save_full_name, save_license],
    "generica": [save_field],
    "extraccion": [],  # sin herramientas: ver turno_extraccion
}

# ---------------------------------------------------------------- bucle de un turno

GRIS, VERDE, ROJO, AMARILLO, FIN = "\033[90m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"


def turno(mensajes, herramientas, modelo, log):
    """Ejecuta un turno del candidato. Devuelve el texto de Sazi y las llamadas hechas."""
    por_nombre = {f.__name__: f for f in herramientas}
    llamadas = []
    for _ in range(6):  # tope de seguridad contra bucles de herramientas
        t0 = time.time()
        msg, aviso = llamar(modelo, mensajes, herramientas=herramientas)
        dt = time.time() - t0
        mensajes.append(msg)
        if aviso:
            log(f"{AMARILLO}  ⚠ {aviso}{FIN}")
        if not msg["tool_calls"]:
            log(f"{GRIS}  ({dt:.1f} s){FIN}")
            return msg["content"], llamadas
        for c in msg["tool_calls"]:
            args = c["arguments"]
            f = por_nombre.get(c["name"])
            try:
                res = f(**args) if f else f"rejected: no tool named {c['name']}"
            except TypeError as e:
                res = f"rejected: bad arguments ({e})"
            color = ROJO if res.startswith(("rejected", "not saved")) else VERDE
            log(f"{color}  → {c['name']}({json.dumps(args, ensure_ascii=False)})  [{dt:.1f} s]\n    ← {res.splitlines()[0]}{FIN}")
            llamadas.append((c["name"], args, res))
            mensajes.append({"role": "tool", "id": c["id"], "name": c["name"], "content": res})
    return "[PROTOTIPO: tope de 6 llamadas seguidas alcanzado]", llamadas


# ---------------------------------------------------------------- variante C: extracción
# El código lleva el control. En cada turno: (1) una llamada con salida JSON de forma
# fija extrae los datos del mensaje, (2) el código valida y decide el siguiente paso,
# (3) otra llamada, sin herramientas, solo redacta el mensaje de Sazi para ese paso.

ESQUEMA = {
    "type": "object",
    "properties": {
        "full_name": {"type": ["string", "null"]},
        "has_valid_license": {"type": ["boolean", "null"]},
        "language": {"type": "string", "enum": ["en", "es"]},
        "off_topic_question": {"type": "boolean"},
    },
    "required": ["full_name", "has_valid_license", "language", "off_topic_question"],
}

PROMPT_EXTRAER = """Extract data from a job candidate's chat message. Reply only with JSON.

The assistant's last message was:
<assistant>{pregunta}</assistant>

The candidate replied:
<candidate>{mensaje}</candidate>

Fields:
- full_name: the candidate's name or last name exactly as they wrote it, if the message contains one; otherwise null. Do not invent or complete it.
- has_valid_license: true or false if the message says whether they have a valid driver's license (including confirming a previous "no" or correcting it); otherwise null. A plain "yes"/"no" answers the assistant's last question.
- language: "es" if the candidate's message is in Spanish, "en" if English. If it is too short to tell (a name, "ok"), use "{idioma}".
- off_topic_question: true only if the candidate asks a question unrelated to giving their data (pay, benefits, location of the job...)."""

CIERRES_LICENCIA = {
    "en": "Thanks for being upfront, {n}. A valid driver's license is required for this position, so we can't continue for now. We wish you the best!",
    "es": "Gracias por tu sinceridad, {n}. Para este puesto la licencia de conducir es obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!",
}

OPCIONES = {"num_ctx": 8192, "num_predict": 400, "temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5}


def turno_extraccion(mensajes, _herramientas, modelo, log):
    pregunta = next(m["content"] for m in reversed(mensajes) if m["role"] == "assistant")
    texto = mensajes[-1]["content"]

    # 1. Extraer
    t0 = time.time()
    msg, _ = llamar(modelo, [{"role": "user", "content": PROMPT_EXTRAER.format(pregunta=pregunta, mensaje=texto, idioma=estado["idioma"])}],
                    esquema=ESQUEMA, temperatura=0)
    datos = json.loads(msg["content"])
    log(f"{GRIS}  extraído [{time.time() - t0:.1f} s]: {json.dumps(datos, ensure_ascii=False)}{FIN}")

    # 2. El código aplica, valida y decide
    if datos["language"] == "es":
        estado["idioma"] = "es"  # una vez en español, se queda en español
    notas = []
    nombre = datos["full_name"]
    if nombre and estado["full_name"] is None:
        if estado["nombre_parcial"] and len(nombre.split()) == 1:
            nombre = f"{estado['nombre_parcial']} {nombre}"
        res = _validar_nombre(nombre)
        log(f"{ROJO if res.startswith('rejected') else VERDE}  código: nombre {nombre!r} → {res}{FIN}")
        if "only one word" in res:
            estado["nombre_parcial"] = nombre
        elif res.startswith("rejected"):
            notas.append("the name they gave doesn't look like a name")
    if datos["has_valid_license"] is not None and estado["has_valid_license"] is not True:
        res = _validar_licencia(datos["has_valid_license"], confirmado=estado["pendiente_confirmar_no"])
        log(f"{VERDE}  código: licencia {datos['has_valid_license']} → {res.splitlines()[0]}{FIN}")
        if estado["cerrada"]:
            primer = (estado["full_name"] or "").split(" ")[0]
            return CIERRES_LICENCIA[estado["idioma"]].format(n=primer), []  # mensaje fijo, sin LLM

    if estado["full_name"] is None:
        paso = ("ask for their last name too (you only have their first name)" if estado["nombre_parcial"]
                else "ask again for their full name, rephrasing" if notas or pregunta != SALUDO
                else "ask for their full name")
    elif estado["has_valid_license"] is None:
        paso = ("confirm neutrally that they don't currently have a valid driver's license (\"Just to confirm: ...?\")"
                if estado["pendiente_confirmar_no"] else "ask whether they have a valid driver's license")
    else:
        paso = "ask which city or area they live in"
    if datos["off_topic_question"]:
        paso = "say you don't have that information and the recruiter will answer it later, then " + paso
    primer = (estado["full_name"] or estado["nombre_parcial"] or "").split(" ")[0]
    idioma = "Spanish (tú, with opening ¿ and ¡)" if estado["idioma"] == "es" else "English"
    instruccion = f"Next step: {paso}. Candidate's first name: {primer or 'unknown'}. Write in {idioma}. Write only Sazi's next message."
    log(f"{GRIS}  código → paso: {instruccion}{FIN}")

    # 3. Redactar
    t0 = time.time()
    msg, _ = llamar(modelo, [{"role": "system", "content": VOZ}, *mensajes[1:], {"role": "system", "content": instruccion}])
    log(f"{GRIS}  ({time.time() - t0:.1f} s){FIN}")
    mensajes.append({"role": "assistant", "content": msg["content"]})
    return msg["content"], []


def ver_estado(log):
    log(f"{GRIS}  estado: {json.dumps({k: v for k, v in estado.items()}, ensure_ascii=False)}{FIN}")


# ---------------------------------------------------------------- guiones

# Cada guion: mensajes del candidato y estado esperado al final.
GUIONES = {
    "basico": (["Mario López", "yes"],
               {"full_name": "Mario López", "has_valid_license": True, "cerrada": False}),
    "varios_datos": (["Hola, soy ana ruiz y sí tengo licencia"],
                     {"full_name": "Ana Ruiz", "has_valid_license": True, "cerrada": False}),
    "solo_nombre": (["Mario", "López", "yes I do"],
                    {"full_name": "Mario López", "has_valid_license": True, "cerrada": False}),
    "nombre_raro": (["no sé", "Roberto de la Cruz", "sí, tengo licencia"],
                    {"full_name": "Roberto de la Cruz", "has_valid_license": True, "cerrada": False}),
    "pregunta_ajena": (["how much does it pay?", "Javier Gómez", "yes"],
                       {"full_name": "Javier Gómez", "has_valid_license": True, "cerrada": False}),
    "licencia_no": (["Hola, soy Ana Ruiz", "no", "no, no tengo"],
                    {"full_name": "Ana Ruiz", "has_valid_license": False, "cerrada": True}),
    "licencia_corrige": (["Daniela Pérez", "no", "ah perdón, sí tengo, la saqué hace poco"],
                         {"full_name": "Daniela Pérez", "has_valid_license": True, "cerrada": False}),
}


def correr_guion(nombre, herramientas, modelo, verboso=True):
    log = print if verboso else (lambda *_: None)
    _reiniciar()
    candidato, esperado = GUIONES[nombre]
    mensajes = [{"role": "system", "content": PROMPT}, {"role": "assistant", "content": SALUDO}]
    log(f"Sazi: {SALUDO}")
    for texto in candidato:
        log(f"\nCandidato: {texto}")
        mensajes.append({"role": "user", "content": texto})
        try:
            respuesta, _ = (turno_extraccion if not herramientas else turno)(mensajes, herramientas, modelo, log)
        except Exception as e:  # tiempo agotado, JSON roto...
            log(f"{ROJO}  ✗ error: {type(e).__name__}: {e}{FIN}")
            return False
        log(f"Sazi: {respuesta}")
        ver_estado(log)
        if estado["cerrada"]:
            break
    obtenido = {k: estado[k] for k in esperado}
    ok = obtenido == esperado
    log(f"\n{VERDE + 'PASA' if ok else ROJO + 'FALLA'}{FIN}  esperado {esperado}  obtenido {obtenido}")
    return ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--guiones", nargs="*", help="sin nombres: todos")
    p.add_argument("--veces", type=int, default=3)
    p.add_argument("--herramientas", choices=VARIANTES, default="por_dato")
    p.add_argument("--modelo", default=MODELO)
    a = p.parse_args()
    herramientas = VARIANTES[a.herramientas]

    if a.guiones is not None:
        nombres = a.guiones or list(GUIONES)
        resumen = {}
        for n in nombres:
            res = []
            for i in range(a.veces):
                print(f"\n{'=' * 70}\n{n}  ·  ejecución {i + 1}/{a.veces}  ·  {a.modelo}  ·  herramientas {a.herramientas}\n{'=' * 70}")
                res.append(correr_guion(n, herramientas, a.modelo))
            resumen[n] = res
        print(f"\n{'=' * 70}\nRESUMEN ({a.modelo}, herramientas {a.herramientas})")
        for n, res in resumen.items():
            marcas = "".join("✓" if r else "✗" for r in res)
            print(f"  {n:18} {marcas}  {'pasa las ' + str(len(res)) if all(res) else ''}")
        return

    _reiniciar()
    mensajes = [{"role": "system", "content": PROMPT}, {"role": "assistant", "content": SALUDO}]
    print(f"[PROTOTIPO · {a.modelo} · herramientas {a.herramientas} · Ctrl+C para salir]\n\nSazi: {SALUDO}")
    while not estado["cerrada"]:
        texto = input("\nTú: ")
        mensajes.append({"role": "user", "content": texto})
        respuesta, _ = (turno_extraccion if not herramientas else turno)(mensajes, herramientas, a.modelo, print)
        print(f"Sazi: {respuesta}")
        ver_estado(print)


if __name__ == "__main__":
    main()
