from typing import Any, Literal

Language = Literal["en", "es"]
Reference = Literal[
    "full_name", "last_name", "license", "confirm_no_license", "zone", "colonia", "postal_code",
    "confirm_zone", "availability", "shift", "experience", "experience_years", "experience_places",
    "experience_details", "start", "confirm_withdrawal", "correction",
]
Situation = Literal[
    "ask_name", "ask_last_name", "ask_license", "confirm_no_license", "ask_zone", "ask_colonia",
    "ask_postal_code", "confirm_zone", "ask_availability", "ask_schedule", "ask_experience",
    "ask_experience_details", "ask_start", "confirm_withdrawal", "ask_correction",
]
# What Sazi waits for next: the answer to a situation, or the yes or no to the summary.
PendingSituation = Situation | Literal["show_summary"]

# ---------------------------------------------------------------- fixed messages

GREETING = (
    "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery "
    "Driver position. I'll ask you a few questions to create your application; it takes about 3 "
    "minutes. What's your full name?"
)

# ---------------------------------------------------------------- extraction


def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [schema, {"type": "null"}]}


def _options(*values: str) -> dict[str, Any]:
    return _nullable({"type": "string", "enum": [*values, "unclear"]})


def _enum(*values: str) -> dict[str, Any]:
    return _nullable({"type": "string", "enum": list(values)})


# Field order guides the model: language_words must come before language.
_PROPERTIES: dict[str, Any] = {
    "full_name": _nullable({"type": "string"}),
    "has_valid_license": _nullable({"type": "boolean"}),
    "zone_place": _nullable({"type": "string"}),
    "zone_outside_mexico_city": _nullable({"type": "boolean"}),
    "availability": _options("full_time", "part_time", "weekends_only"),
    "preferred_shift": _options("morning", "afternoon", "evening", "flexible"),
    "has_delivery_experience": _nullable({"type": "boolean"}),
    "experience_years": _nullable({"type": "number"}),
    "experience_places": _nullable({"type": "array", "items": {"type": "string"}}),
    "start_form": _enum(
        "immediately", "tomorrow", "amount", "weekday", "day_month", "end_of_month", "month_only", "none"
    ),
    "start_amount": _nullable({"type": "integer"}),
    "start_unit": _enum("day", "week", "month"),
    "start_weekday": _enum(
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
    ),
    "start_day": _nullable({"type": "integer"}),
    "start_month": _nullable({"type": "integer"}),
    "confirmation": _enum("yes", "no"),
    "wants_to_quit": {"type": "boolean"},
    "off_topic_question": {"type": "boolean"},
    "language_words": {"type": "array", "items": {"type": "string"}},
    "language": {"type": "string", "enum": ["en", "es", "unknown"]},
}

EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": _PROPERTIES,
    "required": list(_PROPERTIES),
}

EXTRACTION_SYSTEM = """\
You read one message from a job candidate and return the facts it states, as JSON.
The candidate is applying for a Delivery Driver job at Grupo Sazón (a restaurant chain in Mexico City) \
and is chatting with Sazi, a virtual hiring assistant. The candidate writes in English or Spanish.

Rules:
- Extract ANY field the message states, not only the one Sazi asked about. One message can answer \
the question, give other data, change data given before and ask something, all at once: extract all \
of it. If they change a piece of data, extract the new value (also when they correct the summary).
- Never guess.
- Output every field. A field the message does not state is null. Only wants_to_quit and \
off_topic_question are false when not stated.
- Only the candidate's message counts. Sazi's last message is there only so you understand short \
answers ("yes", "no", "the second one"). A name, place or option that appears only in Sazi's message \
is NOT stated by the candidate: if Sazi says "Thanks, Mario" and the candidate says "yes", full_name \
is null.
- A yes/no field is false only if the candidate clearly says "no" to it. A message that does not \
answer it (a number, a name, "ok", "no sé") leaves it null.
- For fields with fixed options, "unclear" means: the candidate talked about it, but the answer \
does not match exactly one option (a combination, something vague, "I don't know").

Fields:
- full_name: the candidate's name exactly as they wrote it (even if it is only one word, like a \
last name given on its own). null if what they wrote is not a person's name ("no sé", "3", "ok").
- has_valid_license: true / false only if the message is about their driver's license: an answer \
to Sazi's question about the license, or words about it ("I don't have a license", "my license \
expired", "sí tengo licencia"). When Sazi asks whether they have a valid driver's license, a bare \
"yes" / "sí" is true and a bare "no" is false. A "no" to any other question (a zone to confirm, the summary) is not \
about the license: null. A number, a name or a place alone: null. When Sazi asks to confirm that \
they don't have a license, a bare "yes", "no" or "right" goes only in confirmation (has_valid_license \
null); fill has_valid_license only if they say it in words ("no, I don't have one" → false; "I do \
have one" → true).
- zone_place: where the candidate lives, copied exactly as they wrote it: a neighborhood (colonia), \
a postal code, a borough (alcaldía), a landmark or a city. Don't add or translate anything \
("en la Lindavista" → "Lindavista"). Keep the words that make it a landmark ("near Viveros" → \
"near Viveros"; "por el metro Taxqueña" → "por el metro Taxqueña"). If they correct a place Sazi asked \
to confirm, copy the new place.
- zone_outside_mexico_city: with zone_place. true only if the place is a city or municipality that \
is not Mexico City ("Monterrey", "Ecatepec"); false for anything in Mexico City or for Mexico City \
itself ("CDMX").
- availability: full_time / part_time / weekends_only. Several options ("part-time, weekends \
only") → "unclear". A shift is not availability: "only weekends, evenings" → weekends_only (and \
preferred_shift "evening").
- preferred_shift: morning / afternoon / evening / flexible. Several shifts → "unclear" \
(unless they say any shift works: "flexible").
- has_delivery_experience: true if they have done any delivery or driving work (app delivery, \
courier, driver for a distributor, chofer, taxi...), false if they say they have none. When Sazi \
asks whether they have done delivery work, a bare "yes" / "sí" is true and a bare "no" is false. \
When Sazi asks only how long or where, a bare number or place leaves it null.
- experience_years: how long, converted to years (months / 12, not rounded). null if they don't \
say, or if they only say "less than a year". If Sazi asked how many months, a bare number is \
months ("8" → 8 / 12).
- experience_places: the platforms or companies they worked for. Write known platforms like this: \
Rappi, DiDi Food, Uber Eats, Uber, DiDi. Anything else exactly as the candidate wrote it.
- start_form: the shape of their answer about the day they can start. null if they don't talk about it.
  - "immediately": now or today ("right away", "ya", "hoy").
  - "tomorrow": "tomorrow", "mañana".
  - "amount": in an amount of days, weeks or months; fill start_amount and start_unit \
("in 10 days" → 10 day; "in two weeks" or "within two weeks" → 2 week; "in a month" → 1 month; \
"un par de semanas" → 2 week; "de hoy en ocho" → 1 week; "en quince días" → 2 week).
  - "weekday": a day of the week ("next Monday", "el lunes", "este viernes"); fill start_weekday.
  - "day_month": a day of a month ("January 4", "el 4 de enero"); fill start_day and start_month (1-12).
  - "end_of_month": "end of the month", "a fin de mes".
  - "month_only": only a month ("in January", "en febrero"); fill start_month (1-12).
  - "none": they talk about starting but give no day ("when I'm free", "después de las fiestas").
- start_amount, start_unit, start_weekday, start_day, start_month: only with the start_form that \
uses them; otherwise null.

Signals:
- confirmation: only when Sazi's last message asks the candidate to confirm something \
("Just to confirm: ...?", "Solo para confirmar: ¿...?", "Is everything correct?", or whether \
they want to stop). "yes" if the candidate says what Sazi stated is right, "no" if it is wrong. \
Careful with negative statements: if Sazi asks "Just to confirm: you don't have a valid license?" \
and the candidate answers "no, I don't", what Sazi stated is right, so confirmation is "yes". \
null if Sazi's last message did not ask for a confirmation.
- wants_to_quit: true if the candidate wants to stop the interview ("stop", "ya no quiero", \
"I don't want to continue"). A "no" to one of Sazi's questions is not wanting to stop: false. When \
Sazi asks whether they want to stop, their yes or no goes in confirmation.
- off_topic_question: true if the candidate asks something that is not an answer to the interview \
(pay, benefits, the company...).
- language_words: first, copy the ordinary words from the candidate's message that show which language \
it is written in. Never include names of people or places, numbers, or words that are the same in both \
languages ("no", "ok"). An empty list is a normal answer.
- language: then, "en" or "es" according to language_words. If language_words is empty, "unknown".
"""

# The pending step as the extraction reads it, by situation.
PENDING_STEPS: dict[PendingSituation, str] = {
    "ask_name": "ask full name",
    "ask_last_name": "ask last name",
    "ask_license": "ask driver's license",
    "confirm_no_license": "confirm the candidate has no valid driver's license",
    "ask_zone": "ask colonia and city",
    "ask_colonia": "ask colonia and city",
    "ask_postal_code": "ask postal code or alcaldía",
    "confirm_zone": "confirm zone = {place}",
    "ask_availability": "ask availability",
    "ask_schedule": "ask preferred shift",
    "ask_experience": "ask delivery experience",
    "ask_experience_details": "ask delivery experience details: {missing}",
    "ask_start": "ask start date",
    "confirm_withdrawal": "confirm the candidate wants to stop the interview",
    "show_summary": "confirm summary",
    "ask_correction": "ask which data to correct",
}

# Extraction never receives today's date or the whole conversation.
EXTRACTION_USER = """\
Pending step: {pending}
Sazi's last message: {last_sazi}
Candidate's message: {candidate}"""

# ---------------------------------------------------------------- writing

WRITING_SYSTEM = """\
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
- Spanish: Mexican Spanish. Use "tú" by default, also with a polite candidate. Switch to "usted" only if \
the candidate has addressed you as "usted" at some point ("¿usted me puede decir…?", "si usted gusta"); \
then use "usted" for the rest of the conversation. Opening "¿" and "¡". Sazi has no gender: never use gendered \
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

# Said again at every step: without it, gemma4:12b chose "usted" or "tú" regardless of the candidate.
WRITE_IN: dict[Language, str] = {
    "en": "Write in English.",
    "es": (
        "Write in Spanish. Read the candidate's messages: if any of them uses \"usted\" (for example "
        '"si usted gusta", "¿usted podría…?"), address them as "usted"; otherwise, as "tú".'
    ),
}

WRITING_STEP = """\
Step ({situation}): {instruction}
Candidate's first name: {first_name}.
{write_in}
{wording}
Write only Sazi's next message."""

REFERENCE_WORDING = (
    'Reference wording for the question: "{text}" Use it almost as is; you may add a short '
    'acknowledgement before it and adapt it to the context.'
)

FIXED_WORDING = (
    'Fixed message: "{text}" Write it exactly as given. The only change allowed: in Spanish, if the '
    'candidate has addressed you as "usted", switch every "tú" form to "usted".'
)

# Appended to the instruction when the candidate gave data without being asked: the code writes
# its acknowledgement.
FIXED_ACKNOWLEDGEMENT = (
    ' Begin your message with this acknowledgement, exactly as written: "{text}" It replaces your '
    "own acknowledgement."
)

# Appended to the situation's instruction when the candidate's answer was not valid.
ASK_AGAIN = (
    " What they wrote doesn't answer the question. Ask again, rephrasing the question. "
    "Never say the answer was wrong."
)

# Instead of ASK_AGAIN when the extraction says "unclear": the candidate answered a closed option
# with a combination or something vague.
CLARIFY_OPTIONS: dict[Situation, str] = {
    "ask_availability": (
        " Their answer doesn't match exactly one option (a combination or something vague). "
        "Clarify the three options and ask them to pick only one. Never say the answer was wrong."
    ),
    "ask_schedule": (
        " Their answer doesn't match exactly one option (several shifts or something vague). "
        "Clarify the four options and ask them to pick only one; if several shifts work for them, "
        "they can choose flexible. Never say the answer was wrong."
    ),
}

# For each situation: what Sazi's message must do, and its reference question.
SITUATIONS: dict[Situation, tuple[str, Reference]] = {
    "ask_name": ("Ask for their full name.", "full_name"),
    "ask_last_name": ("You only have their first name. Ask for their last name.", "last_name"),
    "ask_license": (
        "Thank them by their first name, then ask whether they have a valid driver's license.",
        "license",
    ),
    "confirm_no_license": (
        "They said they don't have a valid driver's license. Ask them to confirm it, in a neutral "
        "tone that doesn't suggest the answer is bad.",
        "confirm_no_license",
    ),
    "ask_zone": (
        "Acknowledge their answer briefly, then ask which neighborhood (colonia) and city they "
        "live in.",
        "zone",
    ),
    "ask_colonia": (
        "They told you only the city. Acknowledge it briefly, then ask which neighborhood "
        "(colonia) they live in.",
        "colonia",
    ),
    "ask_postal_code": (
        "Acknowledge their answer briefly, then ask for their postal code and, if they don't know "
        "it, which alcaldía they live in.",
        "postal_code",
    ),
    "confirm_zone": (
        "Acknowledge their answer briefly, then ask them to confirm the place you understood.",
        "confirm_zone",
    ),
    "ask_availability": (
        "Acknowledge their answer briefly, then ask about their availability, saying the three "
        "options inside the question.",
        "availability",
    ),
    "ask_schedule": (
        "Acknowledge their answer briefly, then ask which shift they prefer, saying the four "
        "options inside the question.",
        "shift",
    ),
    "ask_experience": (
        "Acknowledge their answer briefly, then ask in one question whether they have done "
        "delivery work before and, if so, for how many years and where.",
        "experience",
    ),
    "ask_experience_details": (
        "They have delivery experience, but you still need to know {missing}. Ask only for that.",
        "experience_details",  # the interview narrows it to the years or the places
    ),
    "ask_start": (
        "Acknowledge their answer briefly, then ask from what day they could start. It's an open "
        "question: give no options.",
        "start",
    ),
    "confirm_withdrawal": (
        "They said they want to stop the interview. Ask them to confirm it, without pressing them "
        "or trying to convince them to stay.",
        "confirm_withdrawal",
    ),
    "ask_correction": (
        "They said the summary is not correct but not what to change. Ask which detail they want "
        "to change.",
        "correction",
    ),
}

# Put before the situation's instruction when the candidate chose not to stop the interview.
BACK_AFTER_WITHDRAWAL: dict[Language, str] = {
    "en": 'They chose not to stop the interview. Start with "Going back to the previous question:" '
    "and ask the pending question. ",
    "es": 'They chose not to stop the interview. Start with "Volviendo a la pregunta anterior:" '
    "and ask the pending question. ",
}

# The phrasebook's "don't know", sent as is before the summary when the candidate asks something
# off-topic there. Neither version uses "tú".
DONT_KNOW: dict[Language, str] = {
    "en": "I don't have that information right now, but the recruiter will be able to answer that "
    "later.",
    "es": "No tengo esa información en este momento, pero el equipo de reclutamiento podrá "
    "resolver esa duda más adelante.",
}

# Put before the situation's instruction when the candidate asked something off-topic.
OFF_TOPIC: dict[Language, str] = {
    language: "They also asked something unrelated to the interview. Before the question (and after "
    "the acknowledgement, if there is one), answer it in one sentence: you don't have that "
    f'information ("{text}"). '
    for language, text in DONT_KNOW.items()
}
# Added to OFF_TOPIC when Sazi asks the same question again.
BACK_AFTER_OFF_TOPIC: dict[Language, str] = {
    "en": 'Then start the question with "Going back to the previous question:". ',
    "es": 'Then start the question with "Volviendo a la pregunta anterior:". ',
}

# Appended to ASK_AGAIN for the start date from the candidate's second answer without a date.
START_EXAMPLES: dict[Language, str] = {
    "en": ' Add up to three example answers, like these: "right away, next Monday or in two weeks".',
    "es": ' Add up to three example answers, like these: "de inmediato, el próximo lunes o en dos '
    'semanas".',
}

# The interview's ends, each with its fixed closing.
Closing = Literal["application_created", "closed_no_license", "closed_withdrawal"]

# The closings' instruction and fixed message. Source: docs/diseno/personalidad-agente.md.
CLOSINGS: dict[Closing, tuple[str, dict[Language, str]]] = {
    "application_created": (
        "They confirmed the summary and their application was created. Write the fixed closing.",
        {
            "en": "Thanks, {name}! Your application has been sent. A recruiter from Grupo Sazón "
            "will contact you.",
            "es": "¡Gracias, {name}! Tu solicitud fue enviada. Una persona del equipo de "
            "reclutamiento de Grupo Sazón se pondrá en contacto contigo.",
        },
    ),
    "closed_no_license": (
        "They confirmed they don't have a valid driver's license, which this position requires, "
        "so the interview ends here and nothing is saved. Write the fixed closing.",
        {
            "en": "Thanks for being upfront, {name}. A valid driver's license is required for this "
            "position, so we can't continue for now. We wish you the best!",
            "es": "Gracias por tu sinceridad, {name}. Para este puesto la licencia de conducir es "
            "obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!",
        },
    ),
    "closed_withdrawal": (
        "They confirmed they want to stop the interview, so it ends here and nothing is saved. "
        "Write the fixed closing.",
        {"en": "No problem, {name}. Take care!", "es": "Sin problema, {name}. ¡Que te vaya bien!"},
    ),
}

# The closings that can come before the candidate gives a name: the same texts without it.
# An application always has a name, so its closing is not here.
CLOSINGS_WITHOUT_NAME: dict[Literal["closed_no_license", "closed_withdrawal"], dict[Language, str]] = {
    "closed_no_license": {
        "en": "Thanks for being upfront. A valid driver's license is required for this position, "
        "so we can't continue for now. We wish you the best!",
        "es": "Gracias por tu sinceridad. Para este puesto la licencia de conducir es obligatoria, "
        "así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!",
    },
    "closed_withdrawal": {
        "en": "No problem. Take care!",
        "es": "Sin problema. ¡Que te vaya bien!",
    },
}

# What ask_experience_details says is still missing.
EXPERIENCE_DETAILS = {"years": "for how many years", "places": "where (which apps or companies)"}

# Appended to ask_experience_details when the years are missing: "less than a year" is no number.
LESS_THAN_A_YEAR = " If they said it was less than a year, ask how many months instead."

# Source: docs/diseno/flujo-conversacion.md and docs/diseno/campos-solicitud.md.
REFERENCE_QUESTIONS: dict[Reference, dict[Language, str]] = {
    "full_name": {"en": "What's your full name?", "es": "¿Cuál es tu nombre completo?"},
    "last_name": {"en": "What's your last name?", "es": "¿Cuál es tu apellido?"},
    "license": {
        "en": "Do you have a valid driver's license?",
        "es": "¿Tienes licencia de conducir vigente?",
    },
    "confirm_no_license": {
        "en": "Just to confirm: you don't have a valid driver's license right now?",
        "es": "Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?",
    },
    "zone": {
        "en": "Which neighborhood (colonia) and city do you live in?",
        "es": "¿En qué colonia y ciudad vives?",
    },
    "colonia": {
        "en": "Which neighborhood (colonia) do you live in?",
        "es": "¿En qué colonia vives?",
    },
    "postal_code": {
        "en": "What's your postal code? If you don't know it, which alcaldía do you live in?",
        "es": "¿Cuál es tu código postal? Si no lo sabes, ¿en qué alcaldía vives?",
    },
    "confirm_zone": {"en": "Just to confirm: {place}?", "es": "Solo para confirmar: ¿{place}?"},
    "availability": {
        "en": "Are you looking for full-time, part-time or weekends only?",
        "es": "¿Buscas tiempo completo, medio tiempo o solo fines de semana?",
    },
    "shift": {
        "en": "Which shift do you prefer: morning, afternoon, evening or flexible?",
        "es": "¿Qué turno prefieres: mañana, tarde, noche o flexible?",
    },
    "experience": {
        "en": "Have you done delivery work before? If so, for how many years and where?",
        "es": "¿Has trabajado antes en reparto? Si es así, ¿cuántos años y dónde?",
    },
    "experience_years": {
        "en": "How many years have you done delivery work?",
        "es": "¿Cuántos años has trabajado en reparto?",
    },
    "experience_places": {
        "en": "Where did you do delivery work? For example, which apps or companies?",
        "es": "¿Dónde has trabajado en reparto? Por ejemplo, ¿en qué aplicaciones o empresas?",
    },
    "experience_details": {
        "en": "For how many years, and where?",
        "es": "¿Cuántos años y dónde?",
    },
    "start": {"en": "From what day could you start?", "es": "¿Desde qué día podrías empezar?"},
    "confirm_withdrawal": {
        "en": "Just to confirm: do you want to stop the interview here?",
        "es": "Solo para confirmar: ¿quieres dejar la entrevista aquí?",
    },
    "correction": {
        "en": "Which detail would you like to change?",
        "es": "¿Qué dato quieres cambiar?",
    },
}

# How Sazi names a place made of an alcaldía alone: "Coyoacán, Mexico City".
ALCALDIA_PLACE: dict[Language, str] = {
    "en": "{alcaldia}, Mexico City",
    "es": "{alcaldia}, Ciudad de México",
}

# ---------------------------------------------------------------- written by the code

# Acknowledgement of the start date (implicit confirmation): Sazi doesn't wait for a yes.
START_ACKNOWLEDGEMENT: dict[Language, str] = {
    "en": "Got it, from {date}.",
    "es": "Perfecto, a partir del {date}.",
}
START_TODAY_ACKNOWLEDGEMENT: dict[Language, str] = {
    "en": "Got it, from today, {date}.",
    "es": "Perfecto, a partir de hoy, {date}.",
}

# Sent as is, so the Spanish one avoids "tú": the model can't switch it to "usted".
SUMMARY_INTRO: dict[Language, str] = {"en": "Here's your summary:", "es": "Este es el resumen:"}
SUMMARY_QUESTION: dict[Language, str] = {
    "en": "Is everything correct?",
    "es": "¿Está todo correcto?",
}

SummaryField = Literal[
    "full_name", "license", "zone", "availability", "preferred_shift", "experience", "start_date"
]
SUMMARY_LABELS: dict[SummaryField, dict[Language, str]] = {
    "full_name": {"en": "Name", "es": "Nombre"},
    "license": {"en": "Driver's license", "es": "Licencia de conducir"},
    "zone": {"en": "Zone", "es": "Zona"},
    "availability": {"en": "Availability", "es": "Disponibilidad"},
    "preferred_shift": {"en": "Preferred shift", "es": "Turno de preferencia"},
    "experience": {"en": "Delivery experience", "es": "Experiencia en reparto"},
    "start_date": {"en": "Start date", "es": "Fecha de inicio"},
}

# How the acknowledgement of the data given without being asked begins.
ACKNOWLEDGEMENT_OPENING: dict[Language, str] = {"en": "Very good.", "es": "Muy bien."}

YES: dict[Language, str] = {"en": "Yes", "es": "Sí"}
NO: dict[Language, str] = {"en": "No", "es": "No"}

# Source: docs/diseno/campos-solicitud.md.
OPTION_NAMES: dict[str, dict[Language, str]] = {
    "full_time": {"en": "Full-time", "es": "Tiempo completo"},
    "part_time": {"en": "Part-time", "es": "Medio tiempo"},
    "weekends_only": {"en": "Weekends only", "es": "Solo fines de semana"},
    "morning": {"en": "Morning", "es": "Mañana"},
    "afternoon": {"en": "Afternoon", "es": "Tarde"},
    "evening": {"en": "Evening", "es": "Noche"},
    "flexible": {"en": "Flexible", "es": "Flexible"},
}

# "Yes, 4 years (Rappi, DiDi Food)"
EXPERIENCE_VALUE: dict[Language, str] = {
    "en": "Yes, {years} ({places})",
    "es": "Sí, {years} ({places})",
}
YEARS: dict[Language, tuple[str, str]] = {
    "en": ("{n} year", "{n} years"),
    "es": ("{n} año", "{n} años"),
}

# ---------------------------------------------------------------- quick replies

# The web chat's buttons under Sazi's question, by situation; a situation not here has none. They
# speak with the candidate's voice and use neither "tú" nor "usted". The model never writes them.
# Source: docs/diseno/personalidad-agente.md, «Textos de los botones».
QUICK_REPLIES: dict[PendingSituation, dict[Language, tuple[str, ...]]] = {
    "ask_license": {"en": ("Yes", "No"), "es": ("Sí", "No")},
    "confirm_no_license": {
        "en": ("I don't have one", "I do have one"),
        "es": ("No tengo", "Sí tengo"),
    },
    "confirm_zone": {"en": ("Yes", "No"), "es": ("Sí", "No")},
    "ask_availability": {
        "en": ("Full-time", "Part-time", "Weekends only"),
        "es": ("Tiempo completo", "Medio tiempo", "Solo fines de semana"),
    },
    "ask_schedule": {
        "en": ("Morning", "Afternoon", "Evening", "Flexible"),
        "es": ("Mañana", "Tarde", "Noche", "Flexible"),
    },
    "confirm_withdrawal": {"en": ("Yes, leave", "No, continue"), "es": ("Sí, salir", "No, seguir")},
    "show_summary": {
        "en": ("Yes, all good", "I need to change something"),
        "es": ("Sí, todo bien", "Quiero cambiar algo"),
    },
}
