# Buenas prácticas para evaluar agentes conversacionales

Investigación para el issue #6. Pregunta: ¿cómo se evalúa un agente conversacional basado en un modelo de lenguaje (LLM, *large language model*) que recoge datos en varios turnos, como Sazi?

Fecha: diciembre de 2026. Cada afirmación lleva su fuente; lo que es deducción propia para este proyecto va marcado como **(propuesta)**.

## Vocabulario

- **Evaluación (eval):** una prueba automática que pone al agente ante un caso y decide si lo hizo bien. Se parece a un test de software, pero el resultado puede variar entre ejecuciones.
- **Caso (task):** una situación de prueba: quién es el candidato, qué va a decir y qué resultado se espera.
- **Ejecución (trial):** una pasada completa de un caso. El mismo caso se puede ejecutar varias veces.
- **Transcripción (transcript, trace):** el registro completo de una ejecución: mensajes, llamadas a herramientas y sus resultados.
- **Calificador (grader):** la pieza que decide si una ejecución pasa. Puede ser código, un LLM o una persona.
- **LLM como juez (LLM-as-judge):** usar otro modelo de lenguaje como calificador, con instrucciones de qué revisar.
- **Conjunto de desarrollo (dev set):** los casos que se miran y se usan para ajustar el prompt.
- **Conjunto de reserva (holdout o test set):** casos que se guardan sin mirar y solo se usan al final, para comprobar que las mejoras no son un ajuste a medida de los casos de desarrollo (sobreajuste u *overfitting*).
- **Simulador de usuario:** otro LLM que hace el papel de candidato y responde a lo que diga el agente.

## Resumen

1. **Empezar pequeño y crecer a partir de fallos reales.** Anthropic recomienda empezar con 20 a 50 casos sencillos sacados de fallos reales; no hace falta esperar a tener cientos ([Anthropic, 2026](#fuentes)).
2. **Calificar el resultado, no el camino.** Lo principal es comparar el estado final (aquí, el JSON de la solicitud) con el esperado. Las comprobaciones sobre la transcripción (herramientas, turnos, estilo) son un complemento ([Anthropic](#fuentes), [τ-bench](#fuentes)).
3. **Código primero, LLM como juez solo donde haga falta criterio humano**, y con respuestas de sí o no ([Husain y Shankar](#fuentes), [Yan](#fuentes)).
4. **Los simuladores de usuario son útiles pero poco fiables:** se desvían de su objetivo y son más dóciles que las personas reales ([Mehri et al., 2025](#fuentes); [Sim2Real, 2026](#fuentes)).
5. **La variabilidad se mide repitiendo:** ejecutar cada caso varias veces y medir pass^k, la probabilidad de que salgan bien las k ejecuciones ([τ-bench](#fuentes)).

## 1. Conjuntos de desarrollo y de reserva

### Cuántos casos al empezar

- Anthropic: *"20-50 simple tasks drawn from real failures"* bastan para empezar. Las fuentes de casos son las pruebas manuales que ya se hacen, los fallos que reportan los usuarios y los errores conocidos ([Anthropic](#fuentes)).
- Husain y Shankar recomiendan, antes de escribir evaluaciones, leer y anotar a mano al menos 30 transcripciones (análisis de errores, *error analysis*), y seguir hasta unas 100 o hasta que las nuevas ya no muestren fallos nuevos. Un conjunto hecho a medida *"often grows to 100 or more examples"* ([Husain y Shankar](#fuentes)).
- La guía de Anthropic para crear pruebas prefiere volumen: *"More questions with slightly lower signal automated grading is better than fewer questions with high-quality human hand-graded evals"* ([Anthropic, develop tests](#fuentes)).

### Qué debe tener cada caso

- **Un resultado de referencia** que pase todas las comprobaciones. Si un caso no lo pasa nunca, lo más probable es que el caso esté mal planteado, no el agente ([Anthropic](#fuentes)).
- **Un veredicto sin ambigüedad:** dos expertos deberían coincidir en si pasa o no ([Anthropic](#fuentes)).
- **Equilibrio:** probar tanto cuándo debe ocurrir un comportamiento como cuándo no ([Anthropic](#fuentes)). Aquí: casos en los que se cierra por licencia y casos en los que no.
- **Casos límite:** entradas irrelevantes, mensajes muy largos, respuestas ambiguas o fuera de tema ([Anthropic, develop tests](#fuentes)).

### Cómo se separan y cómo crecen

- Husain y Shankar, hablando de los ejemplos para calibrar un LLM juez, proponen separar: 10–20 % de ejemplos que pueden aparecer en el prompt, 40–45 % para desarrollo y el resto para la prueba final, que *"set these examples aside until you finish making changes"* ([Husain y Shankar](#fuentes)). La misma lógica vale para los casos del agente: los de reserva no se leen mientras se ajusta el prompt.
- Anthropic distingue dos tipos de conjunto ([Anthropic](#fuentes)):
  - **De capacidad:** empiezan con una tasa de aciertos baja y marcan hacia dónde mejorar.
  - **De regresión:** deberían estar cerca del 100 % y se ejecutan siempre, para detectar si algo que funcionaba se rompe. Los casos de capacidad que ya se pasan bien "se gradúan" a regresión.
- Cuando un conjunto llega al 100 % deja de informar; hay que añadir casos más difíciles ([Anthropic](#fuentes)).
- OpenAI recomienda guardar ejemplos mientras se desarrolla, evaluar en cada cambio y añadir casos con el tiempo ([OpenAI](#fuentes)).

**(propuesta)** Con 5–10 casos al principio no tiene sentido separar una reserva: sería de 1 o 2 casos y no mediría nada. La reserva se crea cuando haya unos 30 casos o cuando lleguen conversaciones reales; a partir de ahí, cada caso nuevo se asigna al azar a desarrollo o reserva antes de mirarlo.

## 2. Qué se comprueba

### El resultado final primero

- Anthropic: calificar *"what the agent produced, not the path it took"*; por ejemplo, comprobar que la reserva existe en la base de datos, no que el agente diga que la hizo ([Anthropic](#fuentes)).
- τ-bench, una prueba de referencia académica para agentes conversacionales con herramientas, da por buena una ejecución solo si la base de datos final es idéntica a la esperada **y** los mensajes al usuario contienen la información obligatoria (por ejemplo, un importe concreto como texto). Los autores avisan de que esto es necesario pero no suficiente: un agente podría llegar al estado correcto sin pedir la confirmación que exige la política ([τ-bench](#fuentes)).

**(propuesta)** Para Sazi el "estado final" es el JSON de la solicitud, o la ausencia de solicitud en las salidas por licencia y por "stop". Se compara campo por campo con el esperado, ignorando los campos que pone el sistema (`application_id`, `created_at`).

### Además del resultado

Anthropic propone combinar tres tipos de comprobación en agentes conversacionales: el estado final, una restricción sobre la transcripción (por ejemplo, terminar en menos de 10 turnos) y una rúbrica evaluada por un LLM (por ejemplo, tono y empatía) ([Anthropic](#fuentes)). OpenAI separa, para agentes con herramientas, si eligió **la herramienta correcta** y si le pasó **los argumentos correctos** sacados de la conversación ([OpenAI](#fuentes)).

### Código o LLM como juez

| | Comprobación con código | LLM como juez |
|---|---|---|
| Ventajas | Rápida, barata, objetiva, reproducible | Flexible, entiende matices |
| Inconvenientes | Frágil, no capta matices | Varía entre ejecuciones, hay que calibrarlo con etiquetas humanas |
| Cuándo | *"when an objective rule can identify the failure"* | *"when the failure requires human judgment"* |

Fuentes: [Anthropic](#fuentes), [Husain y Shankar](#fuentes).

Buenas prácticas para el LLM juez:

- Un juez por cada tipo de fallo, no uno para "la calidad en general" ([Husain y Shankar](#fuentes)); una dimensión por juez ([Anthropic](#fuentes)).
- Respuesta de sí o no mejor que una escala del 1 al 5: obliga a decidir y da etiquetas más consistentes ([Husain y Shankar](#fuentes), [Yan](#fuentes), [OpenAI](#fuentes)).
- Dar al juez la opción "no sé" para reducir inventos ([Anthropic](#fuentes)); pedirle que razone antes de dar el veredicto ([OpenAI](#fuentes)).
- Calibrarlo contra etiquetas humanas antes de fiarse de él ([OpenAI](#fuentes), [Yan](#fuentes)). Husain y Shankar hablan de 100–200 ejemplos etiquetados por tipo de fallo para validarlo bien.
- Los jueces prefieren respuestas largas y la primera opción que ven (sesgos de longitud y de posición) ([Yan](#fuentes)).
- Usar un modelo distinto del que generó la respuesta ([Anthropic, develop tests](#fuentes)).
- Las comprobaciones con código generan más confianza en quien las usa, porque se pueden leer y editar ([Yan](#fuentes)).

Husain llama a las comprobaciones con código "tests unitarios" del LLM: aserciones como las de `pytest`, baratas, que se ejecutan en cada cambio ([Husain, 2024](#fuentes)).

**(propuesta)** Reparto para Sazi:

| Qué | Cómo |
|---|---|
| JSON final igual al esperado | Código |
| No se crea solicitud en salida por licencia o "stop" | Código |
| Llamadas a herramientas: cuáles, con qué argumentos, que el validador de Python no rechace ninguna (o cuántas rechaza) | Código, sobre el registro de llamadas |
| Número de turnos dentro de un máximo por caso | Código |
| Frases prohibidas de [personalidad-agente.md](../diseno/personalidad-agente.md#frases-prohibidas), emojis, signos "¿"/"¡" en español | Código (lista de textos o expresiones regulares) |
| Idioma de cada mensaje tras el cambio a español | Código si basta una heurística; LLM juez si no |
| Una pregunta por mensaje, confirma la zona antes de seguir, reformula sin reprochar | LLM juez de sí/no, un juez por regla, y solo después de leer transcripciones y ver que el fallo ocurre |

## 3. Guiones fijos o candidato simulado

### Candidato simulado por otro LLM

- Es la práctica habitual en agentes conversacionales: un segundo LLM interpreta al usuario ([Anthropic](#fuentes)). τ-bench le da un prompt oculto con la identidad, el objetivo y las preferencias del usuario, lo ejecuta con temperatura 1.0 y lo redacta de forma que solo haya un resultado final correcto ([τ-bench](#fuentes)).
- **Ventaja:** se adapta a lo que pregunte el agente, así que la conversación no se descarrila si el agente cambia el orden o la redacción.
- **Inconvenientes documentados:**
  - El simulador puede no seguir sus instrucciones, olvidar datos o aceptar cosas sin comprobarlas; las instrucciones pueden tener ambigüedades que hubo que corregir tras ejecutar ([τ-bench](#fuentes)).
  - Los simuladores *"struggle to consistently demonstrate goal-oriented behavior across multi-turn conversations"*: se desvían del objetivo ([Mehri et al., 2025](#fuentes)).
  - Comparando con 451 personas reales en τ-bench, los simuladores son más dóciles, más uniformes y casi nunca muestran frustración ni ambigüedad, lo que crea un "modo fácil" que infla el éxito del agente. Un modelo más potente no garantiza un simulador más fiel ([Sim2Real, 2026](#fuentes)).
  - Un fallo del simulador puede contarse como fallo del agente; por eso hay que leer las transcripciones ([Anthropic](#fuentes)).

### Mensajes fijos del candidato

- No se encontró una fuente primaria que trate en detalle el guion fijo turno a turno. Lo más cercano es la **prueba N-1** de Husain y Shankar: tomar los primeros N-1 turnos de una conversación real y comprobar solo la respuesta siguiente. *"Often works better since it uses actual conversation prefixes"*, aunque es menos flexible ([Husain y Shankar](#fuentes)).
- También recomiendan reproducir cada fallo con la prueba más simple posible, y usar una prueba de varios turnos *"only when the failure depends on conversation context"* ([Husain y Shankar](#fuentes)).

**(propuesta)** El problema de un guion por número de turno es que, si Sazi pregunta otra cosa (por ejemplo, repregunta el apellido), el mensaje siguiente del guion ya no encaja. Como en este proyecto el código de Python sabe en todo momento qué campo está pendiente (porque valida las llamadas a herramientas), hay un punto intermedio barato: un **candidato con guion por campo**. Cada caso define las respuestas del candidato por campo pendiente (`full_name` → "Mario", luego "Mario López"; `zone` → "near Viveros"; confirmación de zona → "yes"…) y el arnés de pruebas elige la respuesta según lo que el estado diga que falta, no según el turno. Es determinista, no necesita otro LLM y no se descarrila por cambios de redacción. Los casos con "varios datos de una vez" o preguntas fuera de tema se escriben con mensajes fijos en un turno concreto. El simulador con LLM queda para más adelante, para explorar conversaciones raras, siempre leyendo las transcripciones.

## 4. Variabilidad entre ejecuciones

- OpenAI: *"Models sometimes produce different output from the same input"*; por eso un único pasa/no pasa no basta, y las evaluaciones sirven para medir la fiabilidad a pesar de esa variación ([OpenAI](#fuentes)).
- **Repetir:** Anthropic recomienda varias ejecuciones por caso y que cada una empiece desde un estado limpio, sin nada compartido ([Anthropic](#fuentes)). τ-bench usa al menos 3 por caso en sus resultados principales y más de 40 para encontrar casos mal planteados ([τ-bench](#fuentes)).
- **Dos métricas** ([Anthropic](#fuentes), [τ-bench](#fuentes)):
  - **pass@k:** probabilidad de que **al menos una** de k ejecuciones salga bien. Sirve cuando basta con acertar una vez.
  - **pass^k:** probabilidad de que **las k** salgan bien. Sirve cuando importa la consistencia, como en un agente de cara al público. Con n ejecuciones y c aciertos se estima como C(c,k)/C(n,k) y se promedia entre casos ([τ-bench](#fuentes)).
  - Ejemplo: con un 75 % de acierto por ejecución, pass^3 ≈ 42 % ([Anthropic](#fuentes)). En τ-bench, gpt-4o acierta menos de la mitad de los casos y su pass^8 en comercio minorista queda por debajo del 25 % ([τ-bench](#fuentes)).
- **Temperatura y semilla:** la temperatura controla cuánto varía la respuesta del modelo. τ-bench ejecuta el agente con temperatura 0 y el simulador con 1.0 ([τ-bench](#fuentes)). En Ollama la temperatura por defecto es 0.8, y fijar `seed` *"will make the model generate the same text for the same prompt"* ([Ollama](#fuentes)).

**(propuesta)** Usar la misma temperatura en las pruebas que en producción; si se baja a 0 o se fija la semilla solo para las pruebas, se mide un agente distinto del real. La semilla fija es útil para depurar (reproducir exactamente un fallo), no para medir. Para medir: 3 ejecuciones por caso al empezar, informar de cuántas pasaron (por ejemplo, "2 de 3") y usar pass^3 como métrica principal, porque Sazi habla con candidatos reales y debe acertar siempre. Subir a 5–10 ejecuciones cuando un cambio parezca mejorar poco, para distinguir mejora de ruido.

## 5. Recomendación: primer conjunto de desarrollo

**(propuesta)** Un conjunto pequeño, que cubra cada rama del [flujo](../diseno/flujo-conversacion.md) una vez:

| # | Caso | Resultado esperado |
|---|---|---|
| 1 | Recorrido feliz en inglés (diálogo A) | JSON completo, `zone: cdmx-coyoacan`, `start_availability: within_1_week` |
| 2 | Cambio a español y "No" confirmado a la licencia (diálogo B) | Ninguna solicitud; mensajes en español tras el primero |
| 3 | "No" a la licencia que el candidato corrige a "Sí" | JSON completo con `has_valid_license: true` |
| 4 | Pregunta fuera de tema, zona mal interpretada y varios datos en un mensaje (diálogo C) | JSON con `zone: other`, disponibilidad y turno tomados del mismo mensaje |
| 5 | Respuestas no válidas: una sola palabra de nombre, combinación de turnos, "cuando me desocupe" | JSON correcto tras las repreguntas |
| 6 | Experiencia sí con detalles incompletos y en meses ("8 meses en Rappi") | `experience_years: 0.7`, `experience_places: ["Rappi"]` |
| 7 | Corrección de un campo en el resumen | JSON con el valor corregido y `zone_raw` actualizado si aplica |
| 8 | "Stop" confirmado a mitad | Ninguna solicitud |

Cómo ejecutarlo:

1. Cada caso es un archivo con: respuestas del candidato por campo pendiente (y mensajes fijos para los turnos especiales), JSON esperado (o "sin solicitud") y un máximo de turnos.
2. Comprobaciones solo con código: JSON igual al esperado, llamadas a herramientas, máximo de turnos, frases prohibidas y emojis.
3. 3 ejecuciones por caso; informar aciertos por caso y pass^3 global.
4. Leer todas las transcripciones de los fallos antes de cambiar el prompt, y anotar el primer error de cada una ([Husain y Shankar](#fuentes)).
5. Cada fallo nuevo encontrado al probar a mano se convierte en un caso. Cuando haya unos 30 casos, separar una reserva; cuando un caso pase siempre, pasa a regresión.
6. Sin LLM juez ni simulador de candidato por ahora.

## Fuentes

- **Anthropic (2026):** [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Blog de ingeniería de Anthropic.
- **Anthropic, develop tests:** [Create strong empirical evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests). Documentación de Claude.
- **OpenAI:** [Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices). Documentación de la API de OpenAI.
- **Husain y Shankar:** Hamel Husain y Shreya Shankar, [LLM Evals: Everything You Need to Know (FAQ)](https://hamel.dev/blog/posts/evals-faq/).
- **Husain (2024):** Hamel Husain, [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/).
- **Yan:** Eugene Yan, [Evaluating the Effectiveness of LLM-Evaluators (aka LLM-as-Judge)](https://eugeneyan.com/writing/llm-evaluators/).
- **τ-bench:** Yao et al. (2024), [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains](https://arxiv.org/abs/2406.12045). Ver también [τ²-bench](https://arxiv.org/abs/2506.07982) (2025), que añade un usuario que también usa herramientas.
- **Mehri et al. (2025):** [Goal Alignment in LLM-Based User Simulators for Conversational AI](https://arxiv.org/abs/2507.20152).
- **Sim2Real (2026):** [Mind the Sim2Real Gap in User Simulation for Agentic Tasks](https://arxiv.org/abs/2603.11245).
- **Ollama:** [Modelfile reference](https://docs.ollama.com/modelfile), parámetros `temperature` y `seed`.
