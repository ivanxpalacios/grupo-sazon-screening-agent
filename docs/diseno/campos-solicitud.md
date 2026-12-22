# Campos de la solicitud

Qué datos guarda la solicitud (etapa 10 del flujo), en qué forma y qué cuenta como respuesta válida en cada uno. Cubre la **versión 1**.

El orden de las preguntas y sus ramas están en [flujo-conversacion.md](flujo-conversacion.md); las palabras exactas de Sazi, en [personalidad-agente.md](personalidad-agente.md).

## Reglas comunes

- **Valores en inglés:** las opciones cerradas se guardan como códigos fijos en inglés, en minúsculas y con guion bajo (`full_time`), sea cual sea el idioma de la conversación.
- **Todo es obligatorio:** la solicitud no tiene campos vacíos. Las únicas excepciones son los detalles de experiencia cuando el candidato no tiene experiencia, que quedan en `null`.
- **"No sé" no es una respuesta válida:** Sazi vuelve a preguntar, reformulando, sin límite de intentos. Si el candidato no quiere responder, puede salir con "stop".
- **Preguntas de opción cerrada** (disponibilidad y turno): Sazi dice las opciones dentro de la pregunta, en una sola frase. Una respuesta que no sea una de las opciones, o una combinación de varias, no es válida: Sazi aclara las opciones y pide elegir una.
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
| `start_date` | fecha | ISO 8601 sin hora (`2026-12-21`), de hoy a 365 días | agente (calculado) |

## Datos que pone el sistema

- **`application_id`:** identificador único de la solicitud.
- **`vacancy_id`:** la vacante desde la que el candidato pulsó **Apply now**.
- **`created_at`:** momento en que se crea la solicitud.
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

Es uno de los dos datos que se interpretan (el otro es [cuándo puede empezar](#cuándo-puede-empezar)), y el único que se confirma con una pregunta: el candidato responde con texto libre y se convierte en una zona de la lista o en `out_of_service_area` (fuera de la zona de servicio). El modelo no deduce la alcaldía: solo copia el lugar tal como lo escribió el candidato (colonia, código postal o alcaldía) y dice si es una ciudad o un municipio fuera de la Ciudad de México. La alcaldía la busca el código en el catálogo de códigos postales de Correos de México (ver [Catálogo de códigos postales](#catálogo-de-códigos-postales)).

- **`zone`:** identificador de la zona de la lista, o `out_of_service_area` si el lugar no está en ella.
- **`zone_raw`:** el texto del mensaje del que salió la zona confirmada. Cada corrección lo sustituye, también la que se hace en el resumen.

Reglas:

- **Colonia:** se busca por palabras completas, sin distinguir mayúsculas ni acentos y sin artículos ni abreviaturas ("la", "col."). Coinciden las colonias cuyo nombre oficial empieza con lo que escribió el candidato: "Roma" coincide con Roma Norte y Roma Sur. No se toleran errores de escritura.
  - Todas las coincidencias en una sola alcaldía: esa es la zona ("Roma" → Cuauhtémoc).
  - Coincidencias en varias alcaldías ("San Miguel" existe en 5): Sazi pide el código postal.
- **Código postal** (5 cifras): da siempre una sola alcaldía.
  - Fuera del rango 01000–16999 (la Ciudad de México): `out_of_service_area`.
  - Dentro del rango pero inexistente en el catálogo: Sazi vuelve a preguntar.
- **Alcaldía:** se reconocen los nombres de las 16 alcaldías de la Ciudad de México.
- **Lugar que no está en el catálogo** (un punto de referencia como "near Viveros", un error de escritura, "por el metro"): Sazi pide el código postal y, si el candidato no se lo sabe, la alcaldía ("What's your postal code? If you don't know it, which alcaldía do you live in?").
- **Solo la ciudad** ("CDMX"): no basta para elegir una zona; Sazi pregunta en qué colonia.
- **Lugar fuera de la lista** (otra alcaldía de la Ciudad de México, o una ciudad o un municipio fuera de ella, como "Monterrey" o "Ecatepec"): `out_of_service_area`, sin preguntar más detalle.
- **Confirmación:** Sazi confirma siempre el lugar que encontró, también cuando queda como `out_of_service_area`: la colonia y la alcaldía si es una sola colonia ("Just to confirm: Del Carmen, Coyoacán?"), o solo la alcaldía si el nombre o el código postal abarcan varias ("Just to confirm: Cuauhtémoc, Mexico City?"). Nunca dice que el lugar está fuera de la zona de servicio: la entrevista sigue igual.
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

### Catálogo de códigos postales

El Catálogo Nacional de Códigos Postales de Correos de México da, para cada código postal, sus colonias y su alcaldía. Basta con la parte de la Ciudad de México: unos 1 100 códigos postales y 1 500 colonias, y cada código postal pertenece a una sola alcaldía.

- **Copia local:** se usa un extracto (código postal, colonia, alcaldía) guardado en el repo pero ignorado por git, porque el aviso del archivo prohíbe distribuirlo a terceros.
- **Descarga:** un script crea o actualiza la copia a partir del archivo oficial. El agente nunca descarga nada mientras funciona, así que si el archivo oficial cambia de lugar solo se rompe el script.
- **Sin copia local:** el agente no arranca y explica cómo obtener el catálogo (con el script o descargándolo a mano).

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

`start_date`

La fecha de inicio: el día a partir del cual el candidato puede empezar. Se guarda como una fecha concreta, sin hora.

- **Pregunta abierta, sin opciones:** "¿Desde qué día podrías empezar?". Al repreguntar, Sazi reformula; desde el segundo intento da como máximo tres ejemplos ("por ejemplo: de inmediato, el próximo lunes o en dos semanas"; sin fechas concretas, que podrían haber pasado ya).
- **Quién la calcula:** el modelo solo copia la forma de la frase (tabla de abajo); el código calcula la fecha. El modelo no recibe la fecha de hoy.
- **Día de referencia ("hoy"):** el día en que el candidato da la respuesta, en hora de Ciudad de México. La fecha no se recalcula al crear la solicitud, aunque la conversación cruce la medianoche: se guarda la que Sazi confirmó.
- **Confirmación implícita:** el código escribe la fecha en el reconocimiento ("Perfecto, a partir del lunes 21 de diciembre") y Sazi sigue sin esperar un sí. Si está mal, el candidato la corrige en el resumen.

| Forma de la frase | Ejemplos | Fecha que pone el código |
|---|---|---|
| De inmediato | "ya", "hoy", "right away" | hoy |
| Mañana | "mañana", "tomorrow" | hoy + 1 día |
| Cantidad y unidad | "en 10 días", "en dos semanas", "en un mes", "un par de semanas" | hoy + esa cantidad; una semana son 7 días y un mes, 30 |
| Día de la semana | "el lunes", "este lunes", "next Monday" | el próximo lunes después de hoy; si hoy es lunes, el de la semana que viene |
| Día y mes | "el 4 de enero" | ese día, en el año en curso |
| Fin de mes | "a fin de mes" | el último día del mes en curso |
| Solo el mes | "en enero" | el día 1 de ese mes (el próximo enero); si es el mes en curso, Sazi repregunta |
| Ninguna | "cuando me desocupe", "después de las fiestas" | no hay fecha: Sazi repregunta |

- **Expresiones mexicanas:** "de hoy en ocho" es una semana (7 días) y "en quince días" son dos semanas (14 días).
- **Día y mes ya pasado** ("el 10 de diciembre" cuando hoy es 18 de diciembre): no se pasa al año siguiente; Sazi repregunta.
- **Solo el mes, y es el mes en curso** ("en enero" el 13 de enero): el día 1 ya pasó y el del año siguiente está a casi un año, lejos de lo que quiso decir el candidato; Sazi repregunta.
- **Más de 365 días después de hoy:** no es válida; Sazi repregunta.
- **Cómo la escribe Sazi:** en el idioma de la conversación, con día de la semana, día y mes, y el año solo si no es el año en curso ("el lunes 4 de enero de 2027" / "Monday, January 4, 2027"). Si es hoy: "a partir de hoy, viernes 18 de diciembre".

## Dónde se guarda

- **Un archivo por solicitud:** `data/applications/<application_id>.json`, con la solicitud tal cual (como el [ejemplo](#ejemplo)), sin envoltorio y sin transcripción. La carpeta está ignorada por git porque contiene datos personales.
- **Quién guarda:** el servidor del chat web y el chat de terminal, solo cuando se crea la solicitud (el candidato confirmó el resumen). Una conversación cerrada sin licencia, por salida voluntaria o abandonada no guarda nada. Las tandas de casos de prueba nunca guardan.
- **Ejemplos:** `data/example-applications/` tiene solicitudes de candidatos inventados, guardadas en git. Al arrancar, el servidor del chat web las copia a `data/applications/` si allí no hay ninguna solicitud, para que la pantalla de reclutadores nunca empiece vacía. Una vez copiadas son archivos como los demás.
- **Quién la lee:** la pantalla de reclutadores de la web (`/recruiters`), que muestra todas las solicitudes guardadas, la más reciente primero según `created_at`. Un archivo que no se puede leer se salta.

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
  "zone_raw": "04100",
  "availability": "full_time",
  "preferred_shift": "evening",
  "has_delivery_experience": true,
  "experience_years": 4,
  "experience_places": ["Rappi", "DiDi Food"],
  "start_date": "2026-12-21"
}
```
