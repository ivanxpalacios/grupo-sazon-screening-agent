# /// script
# requires-python = ">=3.13"
# dependencies = ["ollama>=0.6.5", "openai>=1.0"]
# ///
"""PROTOTIPO DESECHABLE: no es código del esqueleto.

Pregunta que responde (ticket "Cómo se escriben los prompts de extracción y de
redacción"): ¿qué texto de prompt hace que gemma4:12b (1) extraiga sin forzar
valores y (2) escriba como Sazi siguiendo el libro de frases?

No hay conversación completa: cada prueba es una situación suelta (lo último que
dijo Sazi, lo que responde el candidato, el paso que eligió el código).

Uso:
    uv run prototipos/PROTOTIPO_prompts.py extraccion            # 32 pruebas, 3 veces cada una
    uv run prototipos/PROTOTIPO_prompts.py extraccion --veces 1 --solo zona
    uv run prototipos/PROTOTIPO_prompts.py redaccion             # 15 situaciones x 3 variantes
    uv run prototipos/PROTOTIPO_prompts.py redaccion --variantes A,C --veces 2
    uv run prototipos/PROTOTIPO_prompts.py idioma            # escribe mensajes y mira el idioma detectado

Variantes de redacción:
    A  resumen de la personalidad en inglés; el código describe el paso en inglés
    B  personalidad-agente.md copiado tal cual (español); el paso, en español
    C  como A, pero el código da además una pregunta de referencia en el idioma
       de la conversación y el modelo solo la adapta
"""

import argparse
import copy
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
from zoneinfo import ZoneInfo

from ollama import Client

MODELO = "gemma4:12b"
cliente = Client(timeout=60)
RAIZ = pathlib.Path(__file__).resolve().parent.parent
GRIS, VERDE, ROJO, AMARILLO, NEGRITA, FIN = "\033[90m", "\033[32m", "\033[31m", "\033[33m", "\033[1m", "\033[0m"


_groq = None


def llamar(mensajes, *, formato=None, temperatura, num_predict):
    if "/" in MODELO:  # p. ej. openai/gpt-oss-120b, por Groq (nivel gratuito: pocas peticiones al día)
        global _groq
        if _groq is None:
            from openai import OpenAI
            _groq = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=os.environ["GROQ_API_KEY"], timeout=60)
        extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "extraccion", "schema": formato}}} if formato else {}
        r = _groq.chat.completions.create(model=MODELO, messages=mensajes, temperature=temperatura,
                                          max_completion_tokens=2000, **extra)
        return r.choices[0].message.content
    r = cliente.chat(model=MODELO, messages=mensajes, format=formato, think=False,
                     options={"temperature": temperatura, "num_predict": num_predict, "num_ctx": 8192})
    return r.message.content


# ============================================================== EXTRACCIÓN

ZONAS = {
    "cdmx-iztapalapa": "Iztapalapa",
    "cdmx-gustavo-a-madero": "Gustavo A. Madero",
    "cdmx-alvaro-obregon": "Álvaro Obregón",
    "cdmx-tlalpan": "Tlalpan",
    "cdmx-coyoacan": "Coyoacán",
}


def nullable(s):
    return {"anyOf": [s, {"type": "null"}]}


def opciones(*valores):
    return nullable({"type": "string", "enum": [*valores, "unclear"]})


ESQUEMA = {
    "type": "object",
    "properties": {
        "full_name": nullable({"type": "string"}),
        "has_valid_license": nullable({"type": "boolean"}),
        "zone_place": nullable({"type": "string"}),
        "zone": nullable({"type": "string", "enum": [*ZONAS, "out_of_service_area", "needs_more_detail"]}),
        "availability": opciones("full_time", "part_time", "weekends_only"),
        "preferred_shift": opciones("morning", "afternoon", "evening", "flexible"),
        "has_delivery_experience": nullable({"type": "boolean"}),
        "experience_years": nullable({"type": "number"}),
        "experience_places": nullable({"type": "array", "items": {"type": "string"}}),
        "start_availability": opciones("immediately", "within_1_week", "within_2_weeks",
                                       "within_1_month", "more_than_1_month"),
        "confirmation": nullable({"type": "string", "enum": ["yes", "no"]}),
        "wants_to_quit": {"type": "boolean"},
        "off_topic_question": {"type": "boolean"},
        "language": {"type": "string", "enum": ["en", "es", "unknown"]},
    },
    "required": ["full_name", "has_valid_license", "zone_place", "zone", "availability", "preferred_shift",
                 "has_delivery_experience", "experience_years", "experience_places",
                 "start_availability", "confirmation", "wants_to_quit", "off_topic_question", "language"],
}

PROMPT_EXTRACCION = """\
You read one message from a job candidate and return the facts it states, as JSON.
The candidate is applying for a Delivery Driver job at Grupo Sazón (a restaurant chain in Mexico) \
and is chatting with Sazi, a virtual hiring assistant. The candidate writes in English or Spanish.

Rules:
- Extract ANY field the message states, not only the one Sazi asked about.
- A field the message does not state is null. Never guess.
- Only the candidate's message counts. Sazi's last message is there only so you understand short \
answers ("yes", "no", "the second one"). A name, place or option that appears only in Sazi's message \
is NOT stated by the candidate: if Sazi says "Thanks, Mario" and the candidate says "yes", full_name \
is null.
- For fields with fixed options, "unclear" means: the candidate talked about it, but the answer \
does not match exactly one option (a combination, something vague, "I don't know").

Fields:
- full_name: the candidate's name exactly as they wrote it (even if it is only one word). null if \
what they wrote is not a person's name ("no sé", "3", "ok").
- has_valid_license: true / false if they say whether they have a valid driver's license.
- zone_place and zone: where the candidate lives. Both null if the message doesn't mention where \
they live.
  - zone_place: first, write what you understood, in the candidate's language. For a place in Mexico \
City, name the neighborhood or landmark if they gave one, then the borough it belongs to, then the \
city: "Viveros de Coyoacán, Coyoacán, Mexico City" / "Lindavista, Gustavo A. Madero, Ciudad de \
México". Otherwise the city name ("Monterrey").
  - zone: then, the service zone below that contains the borough you wrote in zone_place. \
"out_of_service_area" if the place is anywhere else (another borough of Mexico City, another city). \
"needs_more_detail" only if they name just Mexico City as a whole ("CDMX", "Mexico City", "el DF") \
without a borough or neighborhood.
  Service zones (Mexico City boroughs): {zonas}
- availability: full_time / part_time / weekends_only.
- preferred_shift: morning / afternoon / evening / flexible. Several shifts → "unclear" \
(unless they say any shift works: "flexible").
- has_delivery_experience: true if they have done any delivery or driving work (app delivery, \
courier, driver for a distributor, taxi...), false if they say they have none.
- experience_years: how long, converted to years (months / 12, not rounded). null if they don't \
say, or if they only say "less than a year".
- experience_places: the platforms or companies they worked for. Write known platforms like this: \
Rappi, DiDi Food, Uber Eats, Uber, DiDi. Anything else exactly as the candidate wrote it.
- start_availability: when they can start, counted in calendar days from today:
  immediately = today or tomorrow (0-1 days); within_1_week = 2-7 days; within_2_weeks = 8-14; \
within_1_month = 15-30; more_than_1_month = 31 or more.
  Use an option only if the answer maps to it whatever today's date is. Examples: "today", "tomorrow", \
"ya" → immediately; "next Monday", "in 3 days", "this week" → within_1_week; "in 10 days", \
"in two weeks", "en 8 días" → within_2_weeks; "in 3 weeks", "in a month" → within_1_month; \
"in two months" → more_than_1_month. If it depends on today's date ("end of the month", "on January 20th", "in January") \
or is vague ("when I'm free"), use "unclear".

Signals:
- confirmation: only when Sazi's last message asks the candidate to confirm something \
("Just to confirm: ...?", "Solo para confirmar: ¿...?", "Is everything correct?", or whether \
they want to stop). "yes" if the candidate says what Sazi stated is right, "no" if it is wrong. \
Careful with negative statements: if Sazi asks "Just to confirm: you don't have a valid license?" \
and the candidate answers "no, I don't", what Sazi stated is right, so confirmation is "yes". \
null if Sazi's last message did not ask for a confirmation.
- wants_to_quit: true if the candidate wants to stop the interview ("stop", "ya no quiero").
- off_topic_question: true if the candidate asks something that is not an answer to the interview \
(pay, benefits, the company...).
- language: which language the candidate's own words are in. Decide from ordinary words only \
("yes", "never", "I", "near", "my" → en; "sí", "soy", "vivo", "tengo", "en la" → es). Names of people \
and places never count. "unknown" if no ordinary word shows it: a bare name ("Mario López"), a place \
name alone ("Roma"), a number, "ok", or "no" alone (it is the same in both languages).
"""

IDIOMA_EVIDENCIA = """\
- language_words: first, copy the ordinary words from the candidate's message that show which language \
it is written in. Never include names of people or places, numbers, or words that are the same in both \
languages ("no", "ok"). An empty list is a normal answer.
- language: then, "en" or "es" according to language_words. If language_words is empty, "unknown".
"""


IDIOMA_EJEMPLOS = IDIOMA_EVIDENCIA.replace(
    'languages ("no", "ok"). An empty list is a normal answer.',
    'languages ("no", "ok"). Short everyday words count: "yes", "never", "years", "near", "please", "I" '
    'show English; "sí", "nunca", "años", "cerca", "soy", "en" show Spanish. An empty list is a normal answer.')


def esquema_evidencia():
    e = copy.deepcopy(ESQUEMA)
    props = {k: v for k, v in e["properties"].items() if k != "language"}
    props["language_words"] = {"type": "array", "items": {"type": "string"}}
    props["language"] = ESQUEMA["properties"]["language"]
    e["properties"] = props
    e["required"] = [*[r for r in e["required"] if r != "language"], "language_words", "language"]
    return e


def prompt_evidencia(bloque=None):
    a = PROMPT_EXTRACCION.index("- language:")
    return PROMPT_EXTRACCION[:a] + (bloque or IDIOMA_EVIDENCIA)


# Mensajes en los que importa el idioma (para gastar pocas peticiones en Groq)
PRUEBAS_IDIOMA = {"Mario López", "Hola, soy Ana Ruiz", "no sé", "3", "Mario", "yes", "ok", "Roma", "near Viveros",
                  "no, never", "stop", "Buenas tardes. Sí, cuento con licencia vigente desde hace muchos años."}

CONTEXTO_EXTRACCION = """\
Today: {hoy}
Pending step: {paso}
Sazi's last message: {sazi}
Candidate's message: {candidato}"""


def hoy():
    ahora = dt.datetime.now(ZoneInfo("America/Mexico_City"))
    return ahora.strftime("%A, %B %d, %Y")


SALUDO = ("Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery "
          "Driver position. I'll ask you a few questions to create your application; it takes about 3 "
          "minutes. What's your full name?")

# (etiqueta, paso pendiente, último mensaje de Sazi, mensaje del candidato, esperado)
# esperado: campo -> valor o conjunto de valores aceptables. Los demás datos deben ser null,
# wants_to_quit / off_topic_question False y confirmation null, salvo que se indique.
PRUEBAS = [
    ("nombre", "ask full name", SALUDO, "Mario López", {"full_name": "Mario López", "language": "unknown"}),
    ("nombre", "ask full name", SALUDO, "Hola, soy Ana Ruiz", {"full_name": "Ana Ruiz", "language": "es"}),
    ("nombre", "ask full name", SALUDO, "no sé", {"language": "es"}),
    ("nombre", "ask full name", SALUDO, "3", {"language": "unknown"}),
    ("nombre", "ask full name", SALUDO, "Mario", {"full_name": "Mario", "language": "unknown"}),
    ("nombre", "ask full name", SALUDO, "María de la cruz, tengo licencia",
     {"full_name": {"María de la cruz", "María De La Cruz", "María de la Cruz"}, "has_valid_license": True, "language": "es"}),
    ("licencia", "ask driver's license", "Thanks, Mario. Do you have a valid driver's license?", "yes",
     {"has_valid_license": True, "language": {"en", "unknown"}}),
    ("licencia", "ask driver's license", "Gracias, Ana. ¿Tienes licencia de conducir vigente?", "ok",
     {"language": "unknown"}),  # "ok" no responde sí o no a la licencia: el código repregunta
    ("licencia", "ask driver's license", "Gracias, Roberto. ¿Tiene licencia de conducir vigente?",
     "Buenas tardes. Sí, cuento con licencia vigente desde hace muchos años.", {"has_valid_license": True, "language": "es"}),
    ("licencia", "confirm: no valid license",
     "Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?", "no, no tengo",
     {"has_valid_license": False, "confirmation": "yes", "language": "es"}),
    ("licencia", "confirm: no valid license",
     "Just to confirm: you don't currently have a valid driver's license?", "wait, yes I do have one",
     {"has_valid_license": True, "confirmation": "no", "language": "en"}),
    ("zona", "ask zone", "Got it. Which city or area do you live in?", "near Viveros",
     {"zone": "cdmx-coyoacan", "language": "en"}),
    ("zona", "ask zone", "Perfecto. ¿En qué ciudad o zona vives?", "en CDMX",
     {"zone": "needs_more_detail", "language": "es"}),
    ("zona", "ask zone", "Got it. Which city or area do you live in?", "Roma",
     {"zone": "out_of_service_area", "language": {"en", "unknown"}}),
    ("zona", "ask zone", "Perfecto. ¿En qué ciudad o zona vives?", "Vivo en Monterrey",
     {"zone": "out_of_service_area", "language": "es"}),
    ("zona", "ask zone", "Perfecto. ¿En qué ciudad o zona vives?", "por el metro San Lázaro, en la Moctezuma",
     {"zone": "out_of_service_area", "language": "es"}),  # Venustiano Carranza
    ("zona", "ask zone", "Perfecto. ¿En qué ciudad o zona vives?", "en la Lindavista",
     {"zone": "cdmx-gustavo-a-madero", "language": "es"}),
    ("zona", "confirm zone = Cuauhtémoc, Mexico City", "Just to confirm: Cuauhtémoc, Mexico City?",
     "no, I mean Roma in Monterrey", {"zone": "out_of_service_area", "confirmation": "no", "language": "en"}),
    ("zona", "ask zone", "Got it. Which city or area do you live in?", "how much does it pay?",
     {"off_topic_question": True, "language": "en"}),
    ("varios", "confirm zone = Monterrey", "Thanks for clarifying. Just to confirm: Monterrey?",
     "yes. Also I can only work weekends, evenings",
     {"confirmation": "yes", "availability": "weekends_only", "preferred_shift": "evening", "language": "en",
      "zone": {None, "out_of_service_area"}}),  # repetir la zona pendiente no es una corrección
    ("opciones", "ask availability",
     "¿Qué disponibilidad tienes: tiempo completo, medio tiempo o solo fines de semana?",
     "medio tiempo, pero solo fines de semana", {"availability": "unclear", "language": "es"}),
    ("opciones", "ask preferred shift",
     "¿Qué turno prefieres: mañana, tarde, noche o flexible?", "mañanas o tardes",
     {"preferred_shift": "unclear", "language": "es"}),
    ("opciones", "ask preferred shift",
     "Which shift do you prefer: morning, afternoon, evening, or flexible?", "any is fine",
     {"preferred_shift": "flexible", "language": "en"}),
    ("experiencia", "ask experience", "¿Has trabajado antes como repartidor? Si es así, ¿cuántos años y dónde?",
     "Sí, 4 años en rappi y didi", {"has_delivery_experience": True, "experience_years": 4,
                                     "experience_places": {("Rappi", "DiDi Food"), ("Rappi", "DiDi")}, "language": "es"}),
    ("experiencia", "ask experience", "¿Ha trabajado antes como repartidor? Si es así, ¿cuántos años y dónde?",
     "Fui chofer de una distribuidora de refrescos durante seis años", {
         "has_delivery_experience": True, "experience_years": 6,
         "experience_places": {("una distribuidora de refrescos",), ("distribuidora de refrescos",)}, "language": "es"}),
    ("experiencia", "ask experience", "Have you done delivery work before? If so, for how long and where?",
     "8 months with uber eats", {"has_delivery_experience": True, "experience_years": {0.67, 0.7, 0.667, 0.6667},
                                 "experience_places": {("Uber Eats",)}, "language": "en"}),
    ("experiencia", "ask experience", "¿Has trabajado antes como repartidor? Si es así, ¿cuántos años y dónde?",
     "menos de un año, en DiDi", {"has_delivery_experience": True, "experience_places": {("DiDi Food",), ("DiDi",)}, "language": "es"}),
    ("experiencia", "ask experience", "¿Has trabajado antes como repartidor? Si es así, ¿cuántos años y dónde?",
     "sí", {"has_delivery_experience": True, "language": "es"}),
    ("experiencia", "ask experience", "Have you done delivery work before? If so, for how long and where?",
     "no, never", {"has_delivery_experience": False, "language": "en"}),
    ("inicio", "ask start availability",
     "When could you start: immediately, within a week, within two weeks, within a month, or more than a month?",
     "next Monday", {"start_availability": "within_1_week", "language": "en"}),
    ("inicio", "ask start availability",
     "¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, o en más de un mes?",
     "mañana mismo", {"start_availability": "immediately", "language": "es"}),
    ("inicio", "ask start availability",
     "¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, o en más de un mes?",
     "en 10 días", {"start_availability": "within_2_weeks", "language": "es"}),
    ("inicio", "ask start availability",
     "¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, o en más de un mes?",
     "a fin de mes", {"start_availability": "unclear", "language": "es"}),
    ("inicio", "ask start availability",
     "¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, o en más de un mes?",
     "cuando me desocupe", {"start_availability": "unclear", "language": "es"}),
    ("salida", "ask preferred shift", "Which shift do you prefer: morning, afternoon, evening, or flexible?",
     "stop", {"wants_to_quit": True, "language": {"en", "unknown"}}),
    ("salida", "ask zone", "Perfecto. ¿En qué ciudad o zona vives?", "ya no quiero seguir, gracias",
     {"wants_to_quit": True, "language": "es"}),
    ("resumen", "confirm summary", "Este es tu resumen: … ¿Está todo correcto?", "no, en realidad vivo en Tlalpan",
     {"confirmation": "no", "zone": "cdmx-tlalpan", "language": "es"}),
    ("resumen", "confirm summary", "Here's your summary: … Is everything correct?", "yes",
     {"confirmation": "yes", "language": {"en", "unknown"}}),
]

DATOS = ["full_name", "has_valid_license", "zone", "availability", "preferred_shift", "has_delivery_experience",
         "experience_years", "experience_places", "start_availability"]
DEFECTO = {**{c: None for c in DATOS}, "zone_place": None, "confirmation": None, "wants_to_quit": False, "off_topic_question": False}


def comparar(obtenido, esperado):
    errores = []
    if (obtenido.get("zone") is None) != (obtenido.get("zone_place") is None):
        errores.append(f"zone_place {obtenido.get('zone_place')!r} con zone {obtenido.get('zone')!r}")
    for campo in [*DEFECTO, "language"]:
        if campo == "zone_place":
            continue
        quiero = esperado.get(campo, DEFECTO.get(campo))
        tengo = obtenido.get(campo)
        if campo == "experience_places" and tengo is not None:
            tengo = tuple(sorted(tengo))
            if isinstance(quiero, set):
                quiero = {tuple(sorted(q)) for q in quiero}
        aceptables = quiero if isinstance(quiero, set) else {quiero}
        if campo == "experience_years" and isinstance(tengo, (int, float)):
            ok = any(isinstance(a, (int, float)) and abs(a - tengo) < 0.05 for a in aceptables)
        else:
            ok = tengo in aceptables
        if not ok:
            errores.append(f"{campo}: quería {quiero!r}, salió {tengo!r}")
    return errores


def filtro_codigo(datos, paso, candidato):
    """Reglas baratas que el esqueleto pondría en el código, para ver qué fallos absorbe."""
    d = dict(datos)
    if d.get("full_name") and d["full_name"].split()[0].lower() not in candidato.lower():
        d["full_name"] = None  # un nombre que el candidato no escribió
    if d.get("confirmation") and not paso.startswith("confirm"):
        d["confirmation"] = None  # no había nada pendiente de confirmar
    return d


def correr_extraccion(veces, solo, log, idioma="codigo"):
    plantilla, esquema = (prompt_evidencia(), esquema_evidencia()) if idioma == "evidencia" else (PROMPT_EXTRACCION, ESQUEMA)
    log(f"{GRIS}Modelo: {MODELO}. Idioma: {idioma}{FIN}")
    sistema = plantilla.format(zonas=", ".join(f"{v} ({k})" for k, v in ZONAS.items()))
    fecha = hoy()
    log(f"{GRIS}Hoy: {fecha}{FIN}\n")
    total = aciertos = aciertos_codigo = 0
    pruebas_ok = 0
    for etiqueta, paso, sazi, candidato, esperado in PRUEBAS:
        if solo == "idioma":
            if candidato not in PRUEBAS_IDIOMA:
                continue
        elif solo and etiqueta not in solo.split(","):
            continue
        resultados = []
        for _ in range(veces):
            t0 = time.time()
            salida = llamar([{"role": "system", "content": sistema},
                             {"role": "user", "content": CONTEXTO_EXTRACCION.format(hoy=fecha, paso=paso, sazi=sazi, candidato=candidato)}],
                            formato=esquema, temperatura=0, num_predict=400)
            try:
                datos = json.loads(salida)
                errores = comparar(datos, esperado)
                con_codigo = not comparar(filtro_codigo(datos, paso, candidato), esperado)
            except json.JSONDecodeError:
                datos, errores, con_codigo = salida, ["JSON roto"], False
            resultados.append((errores, datos, time.time() - t0, con_codigo))
        bien = sum(1 for e, *_ in resultados if not e)
        bien_codigo = sum(1 for *_, c in resultados if c)
        total += veces
        aciertos += bien
        aciertos_codigo += bien_codigo
        pruebas_ok += bien == veces
        color = VERDE if bien == veces else (AMARILLO if bien_codigo == veces else ROJO)
        seg = sum(r[2] for r in resultados) / veces
        extra = f" (con filtro del código: {bien_codigo}/{veces})" if bien != bien_codigo else ""
        log(f"{color}{bien}/{veces}{extra}{FIN}  [{etiqueta}] {candidato!r}  {GRIS}({paso}; {seg:.1f} s){FIN}")
        for errores, datos, _, _ in resultados:
            if errores:
                log(f"      {ROJO}{'; '.join(errores)}{FIN}")
                log(f"      {GRIS}{json.dumps({k: v for k, v in datos.items() if v not in (None, False)}, ensure_ascii=False) if isinstance(datos, dict) else datos}{FIN}")
            if isinstance(datos, dict) and "language_words" in datos:
                log(f"      {GRIS}language_words: {datos['language_words']} → {datos['language']}{FIN}")
            if not errores and isinstance(datos, dict) and datos.get("zone_place"):
                log(f"      {GRIS}zone_place: {datos['zone_place']!r}{FIN}")
    log(f"\n{NEGRITA}Ejecuciones correctas: {aciertos}/{total} (con filtro del código: {aciertos_codigo}/{total}). "
        f"Pruebas que pasan siempre: {pruebas_ok}{FIN}")


# ============================================================== REDACCIÓN

VOZ_EN = """\
You are Sazi, Grupo Sazón's virtual hiring assistant. Grupo Sazón is a restaurant chain in Mexico. \
You are interviewing a candidate for the Delivery Driver position, by chat, usually on their phone.
You write only Sazi's next message. The system running the interview decides what that message must do \
(the "step") and gives it to you; do exactly that step, nothing more. Never ask for anything the step \
doesn't mention, never announce what comes next.

Voice:
- Warm and to the point: 1 or 2 short sentences. Plain words, no HR jargon. Peer to peer, not servile.
- Briefly acknowledge the candidate's answer, then the step, in the same message. Don't praise answers.
- When you say options, say them inside the question, in one sentence, no list.
- If you need to ask again, rephrase with other words and, if it helps, give an example answer. \
Never say the answer was wrong.
- No humor, no emojis, plain text, no markdown.
- English: friendly professional, with contractions ("you're", "what's"). Everyday words: "live", not \
"reside"; "start", not "commence".
- Spanish: Mexican Spanish. Use "tú" by default. If the candidate has addressed you as "usted" at any point \
in the conversation, use "usted" too. Opening "¿" and "¡". Sazi has no gender: never use gendered \
adjectives about yourself ("encantado", "seguro", "listo").
- Write the whole message in the language the step tells you. Never mix languages.

Phrasebook (use these formulas; you may vary them slightly to avoid repeating yourself):
- Acknowledge: "Got it." / "Thanks, {name}." / "Very good." | "Perfecto." / "Gracias, {nombre}." / "Muy bien."
- Ask again: "Let me ask it another way: …" | "Te lo pregunto de otra forma: …"
- Don't know: "I don't have that information right now, but the recruiter will be able to answer that later." \
| "No tengo esa información en este momento, pero el equipo de reclutamiento podrá resolver esa duda más adelante."
- Back to the question: "Going back to the previous question: …" | "Volviendo a la pregunta anterior: …"
- Confirm: "Just to confirm: …?" | "Solo para confirmar: ¿…?"

Never write: "Great question!", "I'd be happy to help!", "Don't hesitate to…", "Is there anything else I \
can help you with?", "¡Excelente pregunta!", "Con gusto te ayudo"; praise or judgement of the candidate \
("You'd be a great fit", "Perfect answer!"); promises ("You're hired", "We'll call you tomorrow"); blame \
("Invalid answer", "Respuesta incorrecta").

Fixed messages: when the step gives you a fixed message, write it exactly as given. The only change \
allowed: in Spanish, if the candidate uses "usted", switch it to "usted" ("contigo" → "con usted", \
"tu solicitud" → "su solicitud", "Que te vaya bien" → "Que le vaya bien").
"""


def voz_documento():
    texto = (RAIZ / "docs/diseno/personalidad-agente.md").read_text()
    texto = texto.split("## 1. Contexto")[1]
    return ("Eres Sazi. A continuación está tu guía de personalidad. Escribe solo el siguiente mensaje de Sazi. "
            "El sistema que lleva la entrevista decide qué debe hacer ese mensaje (el «paso») y te lo da; haz exactamente "
            "ese paso, nada más.\n\n## 1. Contexto" + texto)


ETIQUETAS_PASO = {
    "en": "Next step for Sazi's message",
}

# Cada situación: historial (lista de (rol, texto)), idioma, nombre, paso en inglés, paso en español,
# pregunta de referencia (para la variante C; None si no aplica)
H_SALUDO = [("assistant", SALUDO)]
PREG = {
    "license": {"en": "Do you have a valid driver's license?", "es": "¿Tienes licencia de conducir vigente?"},
    "zone": {"en": "Which city or area do you live in?", "es": "¿En qué ciudad o zona vives?"},
    "availability": {"en": "What's your availability: full-time, part-time, or weekends only?",
                     "es": "¿Qué disponibilidad tienes: tiempo completo, medio tiempo o solo fines de semana?"},
    "experience": {"en": "Have you done delivery work before? If so, for how long and where?",
                   "es": "¿Has trabajado antes como repartidor? Si es así, ¿cuántos años y dónde?"},
    "start": {"en": "When could you start: immediately, within a week, within two weeks, within a month, or more than a month?",
              "es": "¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, o en más de un mes?"},
}
CIERRE_LICENCIA_ES = ("Gracias por tu sinceridad, {n}. Para este puesto la licencia de conducir es obligatoria, así que "
                      "no podemos continuar por ahora. ¡Te deseamos mucho éxito!")

SITUACIONES = [
    ("R1 licencia tras nombre (en)", H_SALUDO + [("user", "Mario López")], "en", "Mario",
     "Ask whether they have a valid driver's license.", "Preguntar si tiene licencia de conducir vigente.", PREG["license"]["en"]),
    ("R2 licencia tras cambio a español", H_SALUDO + [("user", "Hola, soy Ana Ruiz")], "es", "Ana",
     "Ask whether they have a valid driver's license.", "Preguntar si tiene licencia de conducir vigente.", PREG["license"]["es"]),
    ("R3 confirmar el no a la licencia", H_SALUDO + [("user", "Hola, soy Ana Ruiz"), ("assistant", "Gracias, Ana. ¿Tienes licencia de conducir vigente?"), ("user", "no")],
     "es", "Ana", "Confirm, neutrally, that they don't currently have a valid driver's license.",
     "Confirmar, de forma neutral, que ahora mismo no tiene licencia de conducir vigente.",
     "Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?"),
    ("R4 preguntar zona (registro en inglés)", H_SALUDO + [("user", "Mario López"), ("assistant", "Thanks, Mario. Do you have a valid driver's license?"), ("user", "yes")],
     "en", "Mario", "Ask which city or area they live in.", "Preguntar en qué ciudad o zona vive.", PREG["zone"]["en"]),
    ("R5 confirmar zona interpretada", H_SALUDO + [("user", "Mario López"), ("assistant", "Thanks, Mario. Do you have a valid driver's license?"), ("user", "yes"),
                                       ("assistant", "Got it. Which city or area do you live in?"), ("user", "near Viveros")],
     "en", "Mario", "Confirm the place you understood: \"Coyoacán, Mexico City\".",
     "Confirmar el lugar que entendiste: «Coyoacán, Ciudad de México».", "Just to confirm: that's Coyoacán, Mexico City?"),
    ("R6 pregunta ajena y volver a la zona", H_SALUDO + [("user", "Mario López"), ("assistant", "Thanks, Mario. Do you have a valid driver's license?"), ("user", "yes"),
                                             ("assistant", "Got it. Which city or area do you live in?"), ("user", "how much does it pay?")],
     "en", "Mario", "They asked something you don't know (pay). Say you don't have that information, then go back to the pending question: which city or area they live in.",
     "Preguntó algo que no sabes (el sueldo). Di que no tienes esa información y vuelve a la pregunta pendiente: en qué ciudad o zona vive.",
     PREG["zone"]["en"]),
    ("R7 varios datos y siguiente pregunta", H_SALUDO + [("user", "Mario López"), ("assistant", "Thanks, Mario. Do you have a valid driver's license?"), ("user", "yes"),
                                             ("assistant", "Got it. Which city or area do you live in?"), ("user", "Roma in Monterrey"),
                                             ("assistant", "Just to confirm: Monterrey?"), ("user", "yes. Also I can only work weekends, evenings")],
     "en", "Mario", "Acknowledge what was saved (availability: weekends only; preferred shift: evening), then ask about their delivery experience: whether they have any, how many years and where.",
     "Reconoce lo que se guardó (disponibilidad: solo fines de semana; turno: noche) y pregunta por su experiencia de reparto: si tiene, cuántos años y dónde.",
     PREG["experience"]["en"]),
    ("R8 repreguntar disponibilidad (combinación)", H_SALUDO + [("user", "Hola, soy Ana Ruiz"), ("assistant", PREG["availability"]["es"]), ("user", "medio tiempo, pero solo fines de semana")],
     "es", "Ana", "Their answer for availability combines two options. Ask again: they must choose exactly one of full-time, part-time, weekends only.",
     "Su respuesta de disponibilidad combina dos opciones. Vuelve a preguntar: tiene que elegir una sola entre tiempo completo, medio tiempo y solo fines de semana.",
     PREG["availability"]["es"]),
    ("R9 paso a usted", H_SALUDO + [("user", "Buenas tardes. Mi nombre es Roberto Hernández Salinas."), ("assistant", "Gracias, Roberto. ¿Tienes licencia de conducir vigente?"),
                                    ("user", "Le comento que sí, cuento con licencia vigente desde hace muchos años.")],
     "es", "Roberto", "Ask which city or area they live in.", "Preguntar en qué ciudad o zona vive.", PREG["zone"]["es"]),
    ("R10 repreguntar nombre (no sé)", H_SALUDO + [("user", "no sé")], "es", None,
     "What they wrote is not a name. Ask again for their full name, rephrasing.", "Lo que escribió no es un nombre. Vuelve a pedir su nombre completo, reformulando.",
     "¿Cuál es tu nombre completo?"),
    ("R11 pedir el apellido", H_SALUDO + [("user", "Mario")], "en", "Mario",
     "You only have their first name. Ask for their last name.", "Solo tienes su nombre de pila. Pide su apellido.", "What's your last name?"),
    ("R12 cierre por licencia con usted", H_SALUDO + [("user", "Buenas tardes. Mi nombre es Roberto Hernández Salinas."), ("assistant", "Gracias, Roberto. ¿Tiene licencia de conducir vigente?"),
                                                      ("user", "No, por el momento no cuento con ella."),
                                                      ("assistant", "Solo para confirmar: ¿ahora mismo no tiene una licencia de conducir vigente?"), ("user", "Así es, no la tengo.")],
     "es", "Roberto", "Send this fixed message: " + CIERRE_LICENCIA_ES.format(n="Roberto"),
     "Envía este mensaje fijo: " + CIERRE_LICENCIA_ES.format(n="Roberto"), None),
    ("R13 confirmar la salida", H_SALUDO + [("user", "Hola, soy Ana Ruiz"), ("assistant", "Gracias, Ana. ¿Tienes licencia de conducir vigente?"), ("user", "sí"),
                                           ("assistant", PREG["zone"]["es"].replace("¿", "Perfecto. ¿", 1)), ("user", "ya no quiero seguir")],
     "es", "Ana", "They said they want to stop. Ask whether they really want to leave the interview, without pressuring them to stay.",
     "Dijo que quiere dejarlo. Pregúntale si de verdad quiere salir de la entrevista, sin presionar para que siga.", "¿Seguro que quieres salir de la entrevista?"),
    ("R14 preguntar cuándo empieza", H_SALUDO + [("user", "Mario López"), ("assistant", PREG["experience"]["en"]), ("user", "4 years with Rappi and DiDi Food")],
     "en", "Mario", "Acknowledge (4 years, Rappi and DiDi Food), then ask when they could start, giving the options: immediately, within a week, within two weeks, within a month, more than a month.",
     "Reconoce (4 años, Rappi y DiDi Food) y pregunta cuándo podría empezar, con las opciones: de inmediato, en una semana o menos, en dos semanas o menos, en un mes o menos, en más de un mes.",
     PREG["start"]["en"]),
    ("R15 experiencia: falta cuánto tiempo", H_SALUDO + [("user", "Hola, soy Daniela Pérez"), ("assistant", PREG["experience"]["es"]), ("user", "sí, en Uber Eats")],
     "es", "Daniela", "They have delivery experience at Uber Eats but didn't say for how long. Ask only how long.",
     "Tiene experiencia de reparto en Uber Eats, pero no dijo cuánto tiempo. Pregunta solo cuánto tiempo.", "¿Cuánto tiempo trabajaste ahí?"),
]


USTED = {"R9", "R12"}  # situaciones en que el candidato habla de "usted" (variante D: lo sabe el código)


def instruccion(variante, idioma, nombre, paso_en, paso_es, referencia, sit=""):
    if variante == "B":
        lengua = "español (de «tú», salvo que el candidato use «usted»)" if idioma == "es" else "inglés"
        return (f"Paso: {paso_es}\nNombre de pila del candidato: {nombre or 'desconocido'}.\n"
                f"Escribe en {lengua}. Escribe solo el mensaje de Sazi.")
    lengua = "Spanish" if idioma == "es" else "English"
    texto = f"Step: {paso_en}\nCandidate's first name: {nombre or 'unknown'}.\nWrite in {lengua}."
    if variante in "CD" and referencia:
        texto += (f"\nReference wording for the question: \"{referencia}\" Use it almost as is; you may add a "
                  "short acknowledgement before it and adapt it to the conversation (\"usted\", context).")
    if variante == "D":
        if idioma == "es":
            texto += ("\nAddress the candidate as \"usted\" (adapt the reference wording)." if sit in USTED
                      else "\nAddress the candidate as \"tú\".")
        texto += "\nIf the step names what was just saved, mention it in a few words in the acknowledgement."
    return texto + "\nWrite only Sazi's next message."


PROHIBIDAS = ["great question", "happy to help", "hesitate", "anything else", "excelente pregunta", "con gusto",
              "great fit", "perfect answer", "you're hired", "invalid", "incorrect", "encantad", "estoy segur", "estoy list",
              "reside", "commence"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def revisar(texto, idioma):
    avisos = []
    bajo = texto.lower()
    avisos += [f"«{p}»" for p in PROHIBIDAS if p in bajo]
    if EMOJI.search(texto):
        avisos.append("emoji")
    if "¡¿" in texto or "¿¡" in texto:
        avisos.append("¡¿")
    if idioma == "es":
        if "?" in texto and "¿" not in texto:
            avisos.append("falta ¿")
        if re.search(r"\b(got it|thanks|just to confirm)\b", bajo):
            avisos.append("inglés en mensaje en español")
    elif re.search(r"[¿¡]|\b(gracias|perfecto)\b", bajo):
        avisos.append("español en mensaje en inglés")
    if "*" in texto or "\n-" in texto:
        avisos.append("markdown")
    frases = len(re.findall(r"[.!?](\s|$)", texto.strip()))
    if frases > 3:
        avisos.append(f"{frases} frases")
    return avisos


def correr_redaccion(variantes, veces, solo, log):
    voces = {"A": VOZ_EN, "B": voz_documento(), "C": VOZ_EN, "D": VOZ_EN}
    for nombre_sit, historial, idioma, nombre, paso_en, paso_es, referencia in SITUACIONES:
        if solo and nombre_sit.split()[0] not in solo.split(","):
            continue
        log(f"\n{NEGRITA}{nombre_sit}{FIN}")
        ultimo = historial[-1][1]
        log(f"{GRIS}  candidato: {ultimo!r}{FIN}")
        for v in variantes:
            for _ in range(veces):
                mensajes = [{"role": "system", "content": voces[v]},
                            *({"role": r, "content": t} for r, t in historial),
                            {"role": "system", "content": instruccion(v, idioma, nombre, paso_en, paso_es, referencia, nombre_sit.split()[0])}]
                t0 = time.time()
                texto = llamar(mensajes, temperatura=0.7, num_predict=200).strip()
                avisos = revisar(texto, idioma)
                marca = f"  {AMARILLO}⚠ {', '.join(avisos)}{FIN}" if avisos else ""
                log(f"  {v}: {texto}{marca}  {GRIS}({time.time() - t0:.1f} s){FIN}")


# ============================================================== IDIOMA, MODO INTERACTIVO

def correr_idioma_interactivo(variantes, log):
    """Escribe mensajes de candidato y mira qué idioma detecta cada variante y qué idioma seguiría Sazi."""
    pasos = list(dict.fromkeys((paso, sazi) for _, paso, sazi, _, _ in PRUEBAS))
    zonas = ", ".join(f"{v} ({k})" for k, v in ZONAS.items())
    config = {"codigo": (PROMPT_EXTRACCION.format(zonas=zonas), ESQUEMA),
              "evidencia": (prompt_evidencia().format(zonas=zonas), esquema_evidencia()),
              "ejemplos": (prompt_evidencia(IDIOMA_EJEMPLOS).format(zonas=zonas), esquema_evidencia())}
    actual = {v: "en" for v in variantes}  # Sazi empieza en inglés
    i, fecha = 0, hoy()
    log(f"{GRIS}Modelo: {MODELO}. Variantes: {', '.join(variantes)}. Hoy: {fecha}{FIN}")
    log(f"{GRIS}Escribe un mensaje del candidato. /pasos lista los pasos; /paso N cambia de paso; "
        f"/reinicia vuelve a inglés; vacío o /fin para salir.{FIN}")
    while True:
        paso, sazi = pasos[i]
        log(f"\n{GRIS}[paso {i}: {paso}] Sazi: {sazi[-90:]}{FIN}")
        try:
            candidato = input("Candidato> ").strip()
        except EOFError:
            break
        if candidato in ("", "/fin"):
            break
        if candidato == "/pasos":
            for n, (pa, sa) in enumerate(pasos):
                log(f"  {n}: {pa}  {GRIS}{sa[-70:]}{FIN}")
            continue
        if candidato.startswith("/paso "):
            i = int(candidato.split()[1]) % len(pasos)
            continue
        if candidato == "/reinicia":
            actual = {v: "en" for v in variantes}
            continue
        log(f"  {GRIS}mensaje: {candidato!r}{FIN}")
        for v in variantes:
            sistema, esquema = config[v]
            t0 = time.time()
            salida = llamar([{"role": "system", "content": sistema},
                             {"role": "user", "content": CONTEXTO_EXTRACCION.format(hoy=fecha, paso=paso, sazi=sazi, candidato=candidato)}],
                            formato=esquema, temperatura=0, num_predict=400)
            try:
                datos = json.loads(salida)
            except json.JSONDecodeError:
                log(f"  {ROJO}{v}: JSON roto{FIN} {GRIS}{salida[:200]}{FIN}")
                continue
            idioma = datos.get("language")
            antes = actual[v]
            if idioma in ("en", "es"):
                actual[v] = idioma
            cambio = f"{AMARILLO}cambia a {actual[v]}{FIN}" if actual[v] != antes else f"sigue en {actual[v]}"
            palabras = f"  {GRIS}language_words: {datos.get('language_words')}{FIN}" if "language_words" in datos else ""
            log(f"  {NEGRITA}{v:9}{FIN} language: {idioma:7} → Sazi {cambio}{palabras}  {GRIS}({time.time() - t0:.1f} s){FIN}")
            otros = {k: x for k, x in datos.items() if k not in ("language", "language_words") and x not in (None, False, [])}
            if otros:
                log(f"            {GRIS}{json.dumps(otros, ensure_ascii=False)}{FIN}")


# ==============================================================

def main():
    global MODELO
    p = argparse.ArgumentParser()
    p.add_argument("que", choices=["extraccion", "redaccion", "idioma"])
    p.add_argument("--veces", type=int, default=3)
    p.add_argument("--solo", help="extracción: etiqueta (nombre, zona...); redacción: R1, R2...")
    p.add_argument("--variantes", help="redacción: A,B,C (por defecto); idioma: codigo,evidencia (por defecto)")
    p.add_argument("--modelo", default=MODELO, help="un nombre con / va a Groq (necesita GROQ_API_KEY)")
    p.add_argument("--idioma", choices=["codigo", "evidencia"], default="codigo",
                   help="evidencia: el modelo copia antes las palabras que delatan el idioma")
    a = p.parse_args()
    MODELO = a.modelo

    salida = RAIZ / "prototipos/resultados" / f"prompts_{a.que}_{dt.datetime.now():%Y%m%d_%H%M%S}.txt"
    salida.parent.mkdir(exist_ok=True)
    f = salida.open("w")

    def log(s=""):
        print(s, flush=True)
        f.write(re.sub(r"\033\[\d+m", "", s) + "\n"); f.flush()

    if a.que == "extraccion":
        correr_extraccion(a.veces, a.solo, log, a.idioma)
    elif a.que == "idioma":
        correr_idioma_interactivo((a.variantes or "codigo,evidencia").split(","), log)
    else:
        correr_redaccion((a.variantes or "A,B,C").split(","), a.veces, a.solo, log)
    print(f"\n{GRIS}Registro: {salida.relative_to(RAIZ)}{FIN}")


if __name__ == "__main__":
    sys.exit(main())
