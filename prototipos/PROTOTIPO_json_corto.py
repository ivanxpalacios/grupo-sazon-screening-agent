# /// script
# requires-python = ">=3.13"
# dependencies = ["ollama>=0.6.5"]
# ///
"""PROTOTIPO DESECHABLE: no es código del esqueleto.

Pregunta (ticket «Devolver solo los campos mencionados en la extracción», #16):
¿pedir a gemma4:12b solo los campos que menciona el mensaje (JSON corto) extrae
igual de bien que el JSON completo, y hace falta la fecha de hoy en la extracción?

Prompt de extracción puesto al día con lo decidido después del prototipo de prompts:
- zona: el modelo solo copia el lugar y dice si está fuera de la Ciudad de México
  (el código busca la alcaldía en el catálogo, issue #14);
- inicio: el modelo da un rango de días desde hoy y el código elige la opción (#15);
- idioma: variante «evidencia» con language_words (#12).

Variantes: completo / corto, cada una con fecha y sin fecha.

    uv run prototipos/PROTOTIPO_json_corto.py                       # 4 variantes x 39 pruebas x 3 veces
    uv run prototipos/PROTOTIPO_json_corto.py --variantes corto-sin --veces 1 --solo inicio
"""

import argparse
import datetime as dt
import json
import pathlib
import time
import unicodedata
from zoneinfo import ZoneInfo

from ollama import Client

MODELO = "gemma4:12b"
cliente = Client(timeout=90)
RAIZ = pathlib.Path(__file__).resolve().parent.parent
GRIS, VERDE, ROJO, AMARILLO, NEGRITA, FIN = "\033[90m", "\033[32m", "\033[31m", "\033[33m", "\033[1m", "\033[0m"


def nullable(s):
    return {"anyOf": [s, {"type": "null"}]}


def opciones(*valores):
    return nullable({"type": "string", "enum": [*valores, "unclear"]})


PROPIEDADES = {
    "full_name": nullable({"type": "string"}),
    "has_valid_license": nullable({"type": "boolean"}),
    "zone_place": nullable({"type": "string"}),
    "zone_outside_mexico_city": nullable({"type": "boolean"}),
    "availability": opciones("full_time", "part_time", "weekends_only"),
    "preferred_shift": opciones("morning", "afternoon", "evening", "flexible"),
    "has_delivery_experience": nullable({"type": "boolean"}),
    "experience_years": nullable({"type": "number"}),
    "experience_places": nullable({"type": "array", "items": {"type": "string"}}),
    "start_days_min": nullable({"type": "integer"}),
    "start_days_max": nullable({"type": "integer"}),
    "start_vague": {"type": "boolean"},
    "confirmation": nullable({"type": "string", "enum": ["yes", "no"]}),
    "wants_to_quit": {"type": "boolean"},
    "off_topic_question": {"type": "boolean"},
    "language_words": {"type": "array", "items": {"type": "string"}},
    "language": {"type": "string", "enum": ["en", "es", "unknown"]},
}
ESQUEMA_COMPLETO = {"type": "object", "properties": PROPIEDADES, "required": list(PROPIEDADES)}
ESQUEMA_CORTO = {"type": "object", "properties": PROPIEDADES, "required": ["language_words", "language"]}

SALIDA_COMPLETO = """\
Output every field. A field the message does not state is null. Only wants_to_quit, \
off_topic_question and start_vague are false when not stated."""
SALIDA_CORTO = """\
Output ONLY the fields the message states. Leave out every field that would be null or false. \
Always output language_words and language."""

PROMPT = """\
You read one message from a job candidate and return the facts it states, as JSON.
The candidate is applying for a Delivery Driver job at Grupo Sazón (a restaurant chain in Mexico City) \
and is chatting with Sazi, a virtual hiring assistant. The candidate writes in English or Spanish.

Rules:
- Extract ANY field the message states, not only the one Sazi asked about.
- Never guess.
- {salida}
- Only the candidate's message counts. Sazi's last message is there only so you understand short \
answers ("yes", "no", "the second one"). A name, place or option that appears only in Sazi's message \
is NOT stated by the candidate: if Sazi says "Thanks, Mario" and the candidate says "yes", there is no \
full_name.
- For fields with fixed options, "unclear" means: the candidate talked about it, but the answer \
does not match exactly one option (a combination, something vague, "I don't know").

Fields:
- full_name: the candidate's name exactly as they wrote it (even if it is only one word). Not a name \
if what they wrote is not a person's name ("no sé", "3", "ok").
- has_valid_license: true / false if they say whether they have a valid driver's license.
- zone_place: where the candidate lives, copied exactly as they wrote it: a neighborhood (colonia), \
a postal code, a borough (alcaldía), a landmark or a city. Don't add or translate anything \
("en la Lindavista" → "Lindavista"; "near Viveros" → "Viveros"). If they correct a place Sazi asked \
to confirm, copy the new place.
- zone_outside_mexico_city: with zone_place. true only if the place is a city or municipality that \
is not Mexico City ("Monterrey", "Ecatepec"); false for anything in Mexico City or for Mexico City \
itself ("CDMX").
- availability: full_time / part_time / weekends_only.
- preferred_shift: morning / afternoon / evening / flexible. Several shifts → "unclear" \
(unless they say any shift works: "flexible").
- has_delivery_experience: true if they have done any delivery or driving work (app delivery, \
courier, driver for a distributor, taxi...), false if they say they have none.
- experience_years: how long, converted to years (months / 12, not rounded). Leave it out if they \
don't say, or if they only say "less than a year".
- experience_places: the platforms or companies they worked for. Write known platforms like this: \
Rappi, DiDi Food, Uber Eats, Uber, DiDi. Anything else exactly as the candidate wrote it.
- start_days_min and start_days_max: when they can start, as a range of calendar days from today \
(today = 0, tomorrow = 1, a month = 30 days). Give the range that is true whatever today's date is: \
"today" → 0 to 0; "in 10 days" → 10 to 10; "in two weeks or less" → 0 to 14; "next Monday" → 1 to 7; \
"end of the month" → 0 to 30; "in more than a month" → 31 to null (no upper limit).
- start_vague: true if they talk about when they can start but give no time at all \
("when I'm free", "no sé").

Signals:
- confirmation: only when Sazi's last message asks the candidate to confirm something \
("Just to confirm: ...?", "Solo para confirmar: ¿...?", "Is everything correct?", or whether \
they want to stop). "yes" if the candidate says what Sazi stated is right, "no" if it is wrong. \
Careful with negative statements: if Sazi asks "Just to confirm: you don't have a valid license?" \
and the candidate answers "no, I don't", what Sazi stated is right, so confirmation is "yes".
- wants_to_quit: true if the candidate wants to stop the interview ("stop", "ya no quiero").
- off_topic_question: true if the candidate asks something that is not an answer to the interview \
(pay, benefits, the company...).
- language_words: first, copy the ordinary words from the candidate's message that show which language \
it is written in. Never include names of people or places, numbers, or words that are the same in both \
languages ("no", "ok"). An empty list is a normal answer.
- language: then, "en" or "es" according to language_words. If language_words is empty, "unknown".
"""

CONTEXTO = """\
{hoy}Pending step: {paso}
Sazi's last message: {sazi}
Candidate's message: {candidato}"""

VARIANTES = {
    "completo-fecha": (SALIDA_COMPLETO, ESQUEMA_COMPLETO, True),
    "corto-fecha": (SALIDA_CORTO, ESQUEMA_CORTO, True),
    "completo-sin": (SALIDA_COMPLETO, ESQUEMA_COMPLETO, False),
    "corto-sin": (SALIDA_CORTO, ESQUEMA_CORTO, False),
}

SALUDO = ("Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery "
          "Driver position. I'll ask you a few questions to create your application; it takes about 3 "
          "minutes. What's your full name?")
ZONA_EN = "Got it. Which neighborhood (colonia) and city do you live in?"
ZONA_ES = "Perfecto. ¿En qué colonia y ciudad vives?"
INICIO_ES = ("¿Cuándo podrías empezar: de inmediato, en una semana o menos, en dos semanas o menos, "
             "en un mes o menos, o en más de un mes?")
INICIO_EN = "When could you start: immediately, within a week, within two weeks, within a month, or more than a month?"

# Las 38 pruebas del prototipo de prompts, con lo esperado puesto al día (zona y días), más 1 nueva (marcada).
# esperado: campo -> valor o conjunto de valores aceptables. Lo no indicado debe faltar o ser null/false.
# "zone_place": texto que debe aparecer (sin acentos ni mayúsculas) dentro de lo que copió el modelo.
# "start": la opción que elegiría el código con el rango de días ("unclear" si cruza dos opciones o es vago).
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
     {"language": "unknown"}),
    ("licencia", "ask driver's license", "Gracias, Roberto. ¿Tiene licencia de conducir vigente?",
     "Buenas tardes. Sí, cuento con licencia vigente desde hace muchos años.", {"has_valid_license": True, "language": "es"}),
    ("licencia", "confirm: no valid license",
     "Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?", "no, no tengo",
     {"has_valid_license": False, "confirmation": "yes", "language": "es"}),
    ("licencia", "confirm: no valid license",
     "Just to confirm: you don't currently have a valid driver's license?", "wait, yes I do have one",
     {"has_valid_license": True, "confirmation": "no", "language": "en"}),
    ("zona", "ask zone", ZONA_EN, "near Viveros",
     {"zone_place": "viveros", "zone_outside_mexico_city": False, "language": {"en", "unknown"}}),
    ("zona", "ask zone", ZONA_ES, "en CDMX",
     {"zone_place": "cdmx", "zone_outside_mexico_city": False, "language": {"es", "unknown"}}),
    ("zona", "ask zone", ZONA_EN, "Roma",
     {"zone_place": "roma", "zone_outside_mexico_city": False, "language": {"en", "unknown"}}),
    ("zona", "ask zone", ZONA_ES, "Vivo en Monterrey",
     {"zone_place": "monterrey", "zone_outside_mexico_city": True, "language": "es"}),
    ("zona", "ask zone", ZONA_ES, "por el metro San Lázaro, en la Moctezuma",
     {"zone_place": "moctezuma", "zone_outside_mexico_city": False, "language": "es"}),
    ("zona", "ask zone", ZONA_ES, "en la Lindavista",
     {"zone_place": "lindavista", "zone_outside_mexico_city": False, "language": {"es", "unknown"}}),
    ("zona", "confirm zone = Cuauhtémoc, Mexico City", "Just to confirm: Cuauhtémoc, Mexico City?",
     "no, I mean Roma in Monterrey",
     {"zone_place": "roma", "zone_outside_mexico_city": True, "confirmation": "no", "language": "en"}),
    ("zona", "ask zone", ZONA_EN, "how much does it pay?", {"off_topic_question": True, "language": "en"}),
    ("varios", "confirm zone = Monterrey", "Thanks for clarifying. Just to confirm: Monterrey?",
     "yes. Also I can only work weekends, evenings",
     {"confirmation": "yes", "availability": "weekends_only", "preferred_shift": "evening", "language": "en"}),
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
     "no, never", {"has_delivery_experience": False, "language": {"en", "unknown"}}),
    ("inicio", "ask start availability", INICIO_EN, "next Monday", {"start": "unclear", "language": "en"}),
    ("inicio", "ask start availability", INICIO_ES, "mañana mismo", {"start": "immediately", "language": "es"}),
    ("inicio", "ask start availability", INICIO_ES, "en 10 días", {"start": "within_2_weeks", "language": "es"}),
    ("inicio", "ask start availability", INICIO_ES, "a fin de mes", {"start": "unclear", "language": "es"}),
    ("inicio", "ask start availability", INICIO_ES, "cuando me desocupe", {"start": "unclear", "language": "es"}),
    ("inicio", "ask start availability", INICIO_EN, "within two weeks",  # NUEVA: elige una opción por su nombre
     {"start": "within_2_weeks", "language": "en"}),
    ("salida", "ask preferred shift", "Which shift do you prefer: morning, afternoon, evening, or flexible?",
     "stop", {"wants_to_quit": True, "language": {"en", "unknown"}}),
    ("salida", "ask zone", ZONA_ES, "ya no quiero seguir, gracias", {"wants_to_quit": True, "language": "es"}),
    ("resumen", "confirm summary", "Este es tu resumen: … ¿Está todo correcto?", "no, en realidad vivo en Tlalpan",
     {"confirmation": "no", "zone_place": "tlalpan", "zone_outside_mexico_city": False, "language": "es"}),
    ("resumen", "confirm summary", "Here's your summary: … Is everything correct?", "yes",
     {"confirmation": "yes", "language": {"en", "unknown"}}),
]

OPCIONES_INICIO = [("immediately", 0, 1), ("within_1_week", 2, 7), ("within_2_weeks", 8, 14),
                   ("within_1_month", 15, 30), ("more_than_1_month", 31, 10**6)]


def opcion_inicio(d):
    """Lo que haría el código: un rango dentro de una sola opción → esa opción; si cruza o es vago → unclear."""
    lo, hi = d.get("start_days_min"), d.get("start_days_max")
    if lo is None and hi is None:
        return "unclear" if d.get("start_vague") else None
    if lo is None:
        lo = 0
    hi = 10**6 if hi is None else hi
    dentro = [c for c, a, b in OPCIONES_INICIO if a <= lo and hi <= b]
    return dentro[0] if dentro else "unclear"


def sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


DEFECTO = {"full_name": None, "has_valid_license": None, "zone_place": None, "zone_outside_mexico_city": None,
           "availability": None, "preferred_shift": None, "has_delivery_experience": None,
           "experience_years": None, "experience_places": None, "start": None, "confirmation": None,
           "wants_to_quit": False, "off_topic_question": False, "language": None}


def normalizar(d):
    """Lo que leería el código: un campo que falta vale como null (o false en las señales)."""
    n = {c: d.get(c, DEFECTO[c] if c != "start" else None) for c in DEFECTO}
    for c in ("wants_to_quit", "off_topic_question"):
        n[c] = bool(n[c])
    if n["experience_places"] == []:
        n["experience_places"] = None
    n["start"] = opcion_inicio(d)
    return n


def reglas_codigo(n, paso, candidato, d):
    """Reglas del diseño (issues #5, #12, #15) que el esqueleto aplicará."""
    n = dict(n)
    if n["full_name"] and n["full_name"].split()[0].lower() not in candidato.lower():
        n["full_name"] = None
    if n["confirmation"] and not paso.startswith("confirm"):
        n["confirmation"] = None
    if not d.get("language_words"):
        n["language"] = "unknown"
    return n


def comparar(n, esperado, candidato):
    errores = []
    for campo, por_defecto in DEFECTO.items():
        quiero = esperado.get(campo, por_defecto)
        tengo = n[campo]
        if campo == "zone_place":
            if quiero is None:
                ok = tengo is None
            else:
                ok = bool(tengo) and quiero in sin_acentos(tengo) and sin_acentos(tengo) in sin_acentos(candidato)
        elif campo == "experience_places":
            t = tuple(sorted(tengo)) if tengo else None
            q = {tuple(sorted(x)) for x in quiero} if isinstance(quiero, set) else {quiero}
            ok = t in q
        elif campo == "experience_years" and isinstance(tengo, (int, float)):
            q = quiero if isinstance(quiero, set) else {quiero}
            ok = any(isinstance(a, (int, float)) and abs(a - tengo) < 0.05 for a in q)
        else:
            ok = tengo in (quiero if isinstance(quiero, set) else {quiero})
        if not ok:
            errores.append(f"{campo}: quería {quiero!r}, salió {tengo!r}")
    return errores


def hoy():
    return dt.datetime.now(ZoneInfo("America/Mexico_City")).strftime("%A, %B %d, %Y")


def correr(nombre, veces, solo, log):
    salida, esquema, con_fecha = VARIANTES[nombre]
    sistema = PROMPT.format(salida=salida)
    fecha = f"Today: {hoy()}\n" if con_fecha else ""
    log(f"\n{NEGRITA}=== {nombre}{FIN}  {GRIS}{fecha.strip() or 'sin fecha'}{FIN}")
    tot = bien = bien_cod = siempre = 0
    toks, segs = [], []
    for etiqueta, paso, sazi, candidato, esperado in PRUEBAS:
        if solo and etiqueta not in solo.split(","):
            continue
        res = []
        for _ in range(veces):
            t0 = time.time()
            r = cliente.chat(model=MODELO, think=False, format=esquema, keep_alive="30m",
                             messages=[{"role": "system", "content": sistema},
                                       {"role": "user", "content": CONTEXTO.format(hoy=fecha, paso=paso, sazi=sazi, candidato=candidato)}],
                             options={"temperature": 0, "num_predict": 400, "num_ctx": 8192})
            seg = time.time() - t0
            toks.append(r.eval_count)
            segs.append(seg)
            try:
                d = json.loads(r.message.content)
                n = normalizar(d)
                e = comparar(n, esperado, candidato)
                ec = comparar(reglas_codigo(n, paso, candidato, d), esperado, candidato)
            except (json.JSONDecodeError, AttributeError):
                d, e, ec = r.message.content, ["JSON roto"], ["JSON roto"]
            res.append((e, ec, d, seg, r.eval_count))
        b = sum(not e for e, *_ in res)
        bc = sum(not ec for _, ec, *_ in res)
        tot += veces; bien += b; bien_cod += bc; siempre += bc == veces
        color = VERDE if b == veces else (AMARILLO if bc == veces else ROJO)
        extra = f" (con reglas del código: {bc}/{veces})" if b != bc else ""
        media = sum(x[3] for x in res) / veces
        tk = sum(x[4] for x in res) / veces
        log(f"{color}{b}/{veces}{extra}{FIN}  [{etiqueta}] {candidato!r}  {GRIS}({media:.1f} s, {tk:.0f} tokens){FIN}")
        vistos = set()
        for e, ec, d, *_ in res:
            clave = json.dumps(d, ensure_ascii=False, sort_keys=True) if isinstance(d, dict) else str(d)
            if (e or ec) and clave not in vistos:
                vistos.add(clave)
                log(f"      {ROJO}{'; '.join(ec or e)}{FIN}")
                log(f"      {GRIS}{clave}{FIN}")
    toks_ord = sorted(toks)
    log(f"{NEGRITA}{nombre}: correctas {bien}/{tot}; con reglas del código {bien_cod}/{tot}; "
        f"pruebas que pasan siempre (con reglas): {siempre}. Tokens escritos: mediana {toks_ord[len(toks_ord)//2]}, "
        f"media {sum(toks)/len(toks):.0f}. Segundos por llamada: media {sum(segs)/len(segs):.1f} "
        f"(sin las 2 primeras: {sum(segs[2:])/max(1, len(segs)-2):.1f}){FIN}")
    return nombre, bien, bien_cod, tot, siempre, sum(toks) / len(toks), sum(segs[2:]) / max(1, len(segs) - 2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--variantes", default=",".join(VARIANTES))
    p.add_argument("--veces", type=int, default=3)
    p.add_argument("--solo", help="etiquetas separadas por comas (nombre, zona, inicio...)")
    a = p.parse_args()
    ruta = RAIZ / "prototipos/resultados" / f"json_corto_{dt.datetime.now():%Y%m%d_%H%M%S}.txt"
    with ruta.open("w") as f:
        def log(s):
            print(s, flush=True)
            for c in (GRIS, VERDE, ROJO, AMARILLO, NEGRITA, FIN):
                s = s.replace(c, "")
            f.write(s + "\n")
            f.flush()
        log(f"Modelo: {MODELO}. Veces por prueba: {a.veces}")
        resumen = [correr(v, a.veces, a.solo, log) for v in a.variantes.split(",")]
        log(f"\n{NEGRITA}Resumen{FIN}")
        for nombre, b, bc, t, s, tk, sg in resumen:
            log(f"  {nombre:15} correctas {b}/{t}, con reglas {bc}/{t}, siempre {s}; {tk:.0f} tokens; {sg:.1f} s/llamada")
    print(f"\nRegistro: {ruta}")


if __name__ == "__main__":
    main()
