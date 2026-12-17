# Campos de la solicitud

Qué datos guarda la solicitud (etapa 10 del flujo), en qué forma y qué cuenta como respuesta válida en cada uno. Cubre la **versión 1**.

El orden de las preguntas y sus ramas están en [flujo-conversacion.md](flujo-conversacion.md); las palabras exactas de Sazi, en [personalidad-agente.md](personalidad-agente.md).

## Reglas comunes

- **Valores en inglés:** las opciones cerradas se guardan como códigos fijos en inglés, en minúsculas y con guion bajo (`full_time`), sea cual sea el idioma de la conversación.
- **Todo es obligatorio:** la solicitud no tiene campos vacíos. Las únicas excepciones son los detalles de experiencia cuando el candidato no tiene experiencia, que quedan en `null`.
- **"No sé" no es una respuesta válida:** Sazi vuelve a preguntar, reformulando, sin límite de intentos. Si el candidato no quiere responder, puede salir con "stop".
- **Preguntas de opción cerrada** (disponibilidad, turno y cuándo puede empezar): Sazi dice las opciones dentro de la pregunta, en una sola frase. Una respuesta que no sea una de las opciones, o una combinación de varias, no es válida: Sazi aclara las opciones y pide elegir una. La única excepción es la asignación directa de [cuándo puede empezar](#cuándo-puede-empezar).
- **Correcciones:** el valor nuevo sustituye al anterior; no se guarda historial.

## Resumen

| Campo | Tipo | Valores | Quién lo pone |
|---|---|---|---|
| `application_id` | texto | identificador único | sistema |
| `vacancy_id` | texto | identificador de la vacante | sistema |
| `created_at` | fecha y hora | ISO 8601 con la zona horaria de Ciudad de México | sistema |
| `language` | código | `en` / `es` | sistema |
| `full_name` | texto | | candidato |
| `has_valid_license` | sí/no | siempre `true` | candidato |
| `zone` | código | ver [lista de zonas](#lista-de-zonas-versión-1) o `out_of_service_area` | agente (interpretado) |
| `zone_raw` | texto | | candidato |
| `availability` | código | `full_time` / `part_time` / `weekends_only` | candidato |
| `preferred_shift` | código | `morning` / `afternoon` / `evening` / `flexible` | candidato |
| `has_delivery_experience` | sí/no | | candidato |
| `experience_years` | número o `null` | mayor que 0, un decimal como máximo | candidato |
| `experience_places` | lista de textos o `null` | al menos uno | candidato |
| `start_availability` | código | `immediately` / `within_1_week` / `within_2_weeks` / `within_1_month` / `more_than_1_month` | candidato |

## Datos que pone el sistema

- **`application_id`:** identificador único de la solicitud.
- **`vacancy_id`:** la vacante desde la que el candidato pulsó **Apply now**.
- **`created_at`:** momento en que se crea la solicitud. Es la referencia para interpretar `start_availability`.
- **`language`:** idioma en el que terminó la conversación.

No se guarda la transcripción de la conversación ni el trato (tú o usted).

## Nombre completo

`full_name`

- **Válido:** al menos dos palabras (nombre y un apellido). Se aceptan acentos, ñ, guiones y apóstrofos.
- **Una sola palabra** ("Mario"): Sazi pide el apellido.
- **No parece un nombre** (números, "no sé"): Sazi vuelve a preguntar.
- **Cómo se guarda:** en un solo campo, con la primera letra de cada palabra en mayúscula, salvo partículas como "de", "del", "la" o "y" en medio del nombre ("María de la Cruz").
- Sazi llama al candidato por la primera palabra del nombre.

## Licencia de conducir

`has_valid_license`

Sí o no. Un "No" confirmado cierra la conversación sin guardar nada, así que en toda solicitud guardada vale `true`. Se guarda igualmente para que el JSON sea explícito.

## Zona

`zone` y `zone_raw`

Es el único dato que el agente interpreta: el candidato responde con texto libre y Sazi lo convierte en una zona de la lista o en `out_of_service_area` (fuera de la zona de servicio).

- **`zone`:** identificador de la zona de la lista, o `out_of_service_area` si el lugar no está en ella.
- **`zone_raw`:** el texto del mensaje del que salió la zona confirmada. Cada corrección lo sustituye, también la que se hace en el resumen.

Reglas:

- **Colonia, calle o punto de referencia** ("near Viveros"): Sazi lo convierte en su alcaldía.
- **Solo la ciudad** ("CDMX"): no basta para elegir una zona; Sazi pregunta en qué alcaldía o colonia.
- **Lugar fuera de la lista** (otra alcaldía u otra ciudad): `out_of_service_area`, sin preguntar más detalle.
- **Confirmación:** Sazi confirma siempre el lugar que entendió ("Just to confirm: Coyoacán, Mexico City?"), también cuando queda como `out_of_service_area`. Nunca dice que el lugar está fuera de la zona de servicio: la entrevista sigue igual.
- **Corrección en el resumen:** Sazi actualiza la zona y vuelve a mostrar el resumen, que sirve de confirmación.

### Lista de zonas (versión 1)

Las 5 alcaldías de la Ciudad de México con más habitantes (censo INEGI 2020). Es una lista de prueba; se ajustará más adelante.

| `zone` | Alcaldía |
|---|---|
| `cdmx-iztapalapa` | Iztapalapa |
| `cdmx-gustavo-a-madero` | Gustavo A. Madero |
| `cdmx-alvaro-obregon` | Álvaro Obregón |
| `cdmx-tlalpan` | Tlalpan |
| `cdmx-coyoacan` | Coyoacán |

## Disponibilidad

`availability`

| Código | Inglés | Español |
|---|---|---|
| `full_time` | Full-time | Tiempo completo |
| `part_time` | Part-time | Medio tiempo |
| `weekends_only` | Weekends only | Solo fines de semana |

Se elige una sola. Combinaciones ("medio tiempo, solo fines de semana") u otras respuestas no son válidas: Sazi aclara las opciones y pide elegir una.

## Turno de preferencia

`preferred_shift`

| Código | Inglés | Español |
|---|---|---|
| `morning` | Morning | Mañana |
| `afternoon` | Afternoon | Tarde |
| `evening` | Evening | Noche |
| `flexible` | Flexible | Flexible |

Se elige uno solo. Si el candidato menciona varios turnos, Sazi le pide elegir uno o, si le sirven varios, `flexible`.

## Experiencia previa

`has_delivery_experience`, `experience_years` y `experience_places`

- **Qué cuenta:** cualquier trabajo de reparto o de chofer, con o sin aplicación (por ejemplo, chofer de una distribuidora).
- **La pregunta:** una sola, que habla solo de reparto (delivery) y pide a la vez si tiene experiencia, cuántos años y dónde. Aunque la pregunta no mencione el trabajo de chofer, si el candidato lo cuenta, vale. Si el candidato responde que sí pero sin todos los detalles, Sazi pregunta solo lo que falte.
- **`experience_years`:** número mayor que 0 con un decimal como máximo ("4 años" → 4, "año y medio" → 1.5). Si responde en meses, se convierte a años y se redondea a un decimal ("8 meses" → 0.7). Si dice "menos de un año", Sazi pregunta cuántos meses.
- **`experience_places`:** lista de plataformas o empresas, al menos una. Las plataformas conocidas se escriben siempre igual (Rappi, DiDi Food, Uber Eats); las demás, tal como las escribió el candidato. Se acepta una descripción genérica ("una distribuidora de refrescos").
- **Sin experiencia:** `has_delivery_experience` es `false` y los otros dos campos son `null`.

## Cuándo puede empezar

`start_availability`

Los plazos se cuentan en días naturales desde el día en que se crea la solicitud (`created_at`). "Un mes" son siempre 30 días.

| Código | Inglés | Español | Días desde hoy |
|---|---|---|---|
| `immediately` | Immediately | De inmediato | 0 o 1 (hoy o mañana) |
| `within_1_week` | Within a week | En una semana o menos | 2 a 7 |
| `within_2_weeks` | Within two weeks | En dos semanas o menos | 8 a 14 |
| `within_1_month` | Within a month | En un mes o menos | 15 a 30 |
| `more_than_1_month` | More than a month | En más de un mes | 31 o más |

- **Respuesta que corresponde a la misma opción sea cual sea el día de hoy** ("mañana", "en 10 días", "en tres semanas"): Sazi asigna esa opción sin confirmarla. El resumen sirve de red de seguridad.
- **Respuesta cuyo plazo depende del día de hoy** ("next Monday", "a fin de mes", "el 20 de enero", "en enero"): Sazi no la asigna; aclara las opciones y pide elegir una.
- **Respuesta ambigua** ("cuando me desocupe"): Sazi aclara las opciones y pide elegir una.

## Ejemplo

```json
{
  "application_id": "…",
  "vacancy_id": "…",
  "created_at": "2026-12-15T19:42:10-06:00",
  "language": "en",
  "full_name": "Mario López",
  "has_valid_license": true,
  "zone": "cdmx-coyoacan",
  "zone_raw": "near Viveros",
  "availability": "full_time",
  "preferred_shift": "evening",
  "has_delivery_experience": true,
  "experience_years": 4,
  "experience_places": ["Rappi", "DiDi Food"],
  "start_availability": "within_1_week"
}
```
