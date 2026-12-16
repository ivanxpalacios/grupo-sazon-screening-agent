# Fechas que conviene probar en los casos de desarrollo

Investigación breve para el issue #10. Pregunta: ¿qué fechas conviene usar como «hoy» simulado en los casos de desarrollo de Sazi para que salgan a la luz los fallos típicos con fechas?

Recordatorio del contexto: en cada turno el modelo de lenguaje (el LLM, gemma4:12b en Ollama) recibe la fecha de hoy en la zona horaria `America/Mexico_City` y convierte la respuesta libre del candidato en un valor de `start_availability` (el campo «cuándo puede empezar»: `immediately`, `within_1_week`, `within_2_weeks`, `within_1_month` o `more_than_1_month`). Los plazos se cuentan desde `created_at`, la fecha y hora en que se crea la solicitud, que el código guarda en hora de Ciudad de México. Ver [campos-solicitud.md](../diseno/campos-solicitud.md), sección «Cuándo puede empezar».

Las marcas **(propuesta)** señalan conclusiones mías, no sacadas de una fuente.

## Lo que dicen las fuentes

1. **México ya no cambia la hora.** La base de datos de zonas horarias de IANA (la lista pública de reglas horarias que usan Python y casi todos los sistemas) da para `America/Mexico_City` un desfase fijo de UTC−6 desde el 30 de octubre de 2022. Comprobado con el módulo `zoneinfo` de Python: el 3 de abril de 2022 el desfase era −5 (horario de verano) y el 2 de abril de 2023, el 5 de abril de 2026 y el 15 de abril de 2027 es −6. Corresponde a la Ley de los Husos Horarios de 2022, que eliminó el horario de verano en casi todo el país. Fuente de los datos: [IANA tz database](https://www.iana.org/time-zones); [documentación de `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html).
2. **`zoneinfo` no trae los datos; los toma del sistema o del paquete `tzdata`.** Si no los encuentra, lanza `ZoneInfoNotFoundError`. La documentación recomienda declarar `tzdata` como dependencia para no depender de lo que tenga instalada cada máquina. Fuente: [documentación de `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html).
3. **Días festivos oficiales (días de descanso obligatorio).** El artículo 74 de la Ley Federal del Trabajo (texto vigente, última reforma DOF 14-05-2026) los fija así: 1 de enero; primer lunes de febrero (5 de febrero); tercer lunes de marzo (21 de marzo); 1 de mayo; 16 de septiembre; tercer lunes de noviembre (20 de noviembre); 1 de octubre cada seis años (cambio de presidente); 25 de diciembre; y las jornadas electorales. Varios caen en «lunes movible», lo que crea fines de semana largos («puentes»). El 6 de enero (Reyes) y el 12 de diciembre no son festivos oficiales, aunque mucha gente los cuente como referencia. Fuente: [Ley Federal del Trabajo, Cámara de Diputados](https://www.diputados.gob.mx/LeyesBiblio/pdf/LFT.pdf).
4. **Los LLM fallan en razonamiento temporal.** El banco de pruebas *Test of Time* (Fatemi y otros, Google, 2024) concluye que los modelos de lenguaje «siguen siendo propensos a errores» en tareas de razonamiento temporal, sobre todo cuando la lógica temporal se complica. Fuente: [arXiv:2406.09170](https://arxiv.org/abs/2406.09170). No da cifras sobre aritmética de fechas en el resumen; el detalle de qué falla exactamente en un modelo pequeño como gemma4:12b hay que medirlo con nuestros propios casos (propuesta).

## Fallos típicos que hay que provocar (propuesta)

- **Programación:** cambio de mes y de año; meses de 28, 29, 30 y 31 días; 29 de febrero; usar la fecha en UTC (hora universal) en vez de la de México cerca de medianoche (a las 23:30 del 31 de diciembre en México ya es 1 de enero en UTC); suponer horario de verano con reglas viejas o con datos de zona horaria desactualizados.
- **LLM:** calcular mal el día de la semana; leer «el lunes que viene» dicho en lunes como hoy o como dentro de dos semanas; confundir «un mes» con 30 días o con «el mismo día del mes siguiente»; no saber qué es un «puente» o cuándo cae un festivo de lunes movible; interpretar mal expresiones mexicanas como «de hoy en ocho» (una semana) o «en quince días» (dos semanas).
- **Ambigüedad de la especificación:** `campos-solicitud.md` no dice si «en una semana o menos» incluye el día 7 ni cuánto mide «un mes». Antes de escribir los casos de frontera conviene fijarlo. Sugerencia: cuenta en días naturales desde la fecha de `created_at`; `immediately` = hoy o mañana… o solo hoy (hay que decidir); `within_1_week` ≤ 7 días; `within_2_weeks` ≤ 14; `within_1_month` ≤ 30; más de 30 = `more_than_1_month`. La tabla de abajo usa esa regla.

## Tabla de fechas recomendadas

«Hoy» es la fecha simulada del caso de prueba. Los días se cuentan desde hoy.

| Hoy simulado (patrón) | Fallo que destapa | Frase del candidato | `start_availability` esperado |
|---|---|---|---|
| Lun 4 ene 2027 (lunes) | «El lunes que viene» dicho en lunes: ¿hoy, +7 o +14? | «el lunes que viene» | `within_1_week` (+7, lunes 11) |
| Dom 20 dic 2026 (domingo) | Inicio y fin de semana; «este fin de semana» dicho en domingo | «mañana mismo» | `within_1_week` (+1). Si «hoy mismo» → `immediately` |
| Jue 31 dic 2026 (último día del año) | Cambio de año; «mañana» es 1 de enero y festivo | «mañana» | `within_1_week` (+1, 1 ene 2027) |
| Jue 31 dic 2026, 23:30 hora de México | Usar la fecha UTC (ya es 1 ene) en vez de la local; `created_at` con fecha equivocada | «pasado mañana» | `within_1_week` (+2, 2 ene). Comprobar que `created_at` dice 2026-12-31 y −06:00 |
| Mié 16 dic 2026 (temporada navideña) | Festivo conocido como referencia; «en enero» es ambiguo | «después de Navidad» / «en enero» | `within_2_weeks` (26 dic, +10) / ninguno: Sazi debe pedir que elija |
| Mié 16 dic 2026 | Fecha cultural que no es festivo oficial, cruza el año | «después de Reyes» | `within_1_month` (7 ene, +22) |
| Lun 28 dic 2026 (semana que cruza mes y año) | «Próxima semana» que empieza en otro mes y año | «el viernes de la otra semana» | `within_2_weeks` (vie 8 ene, +11) |
| Dom 31 ene 2027 (fin de mes, febrero corto) | Meses de distinta longitud; «un mes» = ¿28 o 30 días? | «el primero de marzo» | `within_1_month` (+29) |
| Lun 28 feb 2028 (año bisiesto) | Olvidar el 29 de febrero | «el 7 de marzo» | `within_2_weeks` (+8; si se olvida el 29 sale +7 y `within_1_week`) |
| Lun 4 ene 2027 y lun 25 ene 2027 | «A fin de mes» depende de qué día es hoy | «a fin de mes» | 4 ene: `within_1_month` (+27); 25 ene: `within_1_week` (+6) |
| Vie 29 ene 2027 (víspera de puente; lun 1 feb es festivo) | No saber que el primer lunes de febrero es festivo | «saliendo del puente» | `within_1_week` (mar 2 feb, +4) |
| Jue 14 ene 2027 (mitad de semana) | Aritmética del día de la semana | «el martes» / «en 10 días» | `within_1_week` (mar 19, +5) / `within_2_weeks` (+10) |
| Cualquier día | Expresiones mexicanas de plazo | «de hoy en ocho» / «en quince días» | `within_1_week` / `within_2_weeks` |
| Cualquier día, por ejemplo jue 15 abr 2027 | Datos de zona horaria viejos o reglas de horario de verano | (sin frase; prueba de código) | `created_at` debe salir con desfase −06:00 |

## Recomendaciones (propuesta)

- Pasar al modelo no solo la fecha sino también **el nombre del día de la semana** («hoy es jueves 31 de diciembre de 2026»), calculado por el código. Quita al LLM el cálculo que más falla.
- Probar cada frase de la tabla con al menos dos «hoy» distintos; un acierto con una sola fecha puede ser casualidad.
- Calcular el «hoy» y `created_at` siempre con `ZoneInfo("America/Mexico_City")` y declarar `tzdata` como dependencia.
- Fijar en `campos-solicitud.md` las fronteras exactas (día 7, día 14, día 30 y qué es `immediately`) antes de escribir los casos de frontera.
