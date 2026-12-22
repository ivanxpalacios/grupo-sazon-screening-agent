# Cómo variar los reconocimientos de Sazi

Investigación del issue [#35](https://github.com/ivanxpalacios/grupo-sazon-screening-agent/issues/35). No decide nada: reúne hechos y alternativas para un ticket posterior.

Un **reconocimiento** es la frase corta con la que Sazi responde a lo que dijo el candidato antes de la siguiente pregunta («Got it.», «Thanks, Iván.»). El **redactor** es la llamada al modelo (`gemma4:12b`, temperatura 0,7) que escribe cada mensaje de Sazi a partir del paso que eligió el código ([ADR 0001](../adr/0001-diseno-de-extraccion-con-modelo-local.md)).

## El problema, en una frase

En la prueba del 21-12-2026, 10 de los 12 mensajes de Sazi entre el saludo y el cierre empiezan con «Got it», también cuando Sazi vuelve a preguntar porque no entendió, y ninguno menciona lo que dijo el candidato.

## 1. Qué dicen las guías de diseño conversacional

### Google Conversation Design

- **Qué son y para qué sirven.** Google llama *acknowledgements* (reconocimientos) a palabras como «Okay», «Sure», «Alright», «Thanks» y «Got it». Sirven para mostrar que el sistema oyó y sigue la conversación: tras aceptar un dato, antes de confirmar, ante un rechazo, una corrección o un cambio de tema. Sin ellos, el diálogo se siente brusco o apresurado. [Fuente: Acknowledgements](https://developers.google.com/assistant/conversation-design/acknowledgements)
- **Cuánta variedad.** La misma página dice, literalmente: «La experiencia se vuelve monótona y robótica enseguida si tu persona empieza cada frase con "Okay"». Recomienda dos remedios: **elegir al azar entre sinónimos** y **saltarse algunos reconocimientos**. [Fuente: Acknowledgements](https://developers.google.com/assistant/conversation-design/acknowledgements)
- **Dónde poner el esfuerzo.** Variar sobre todo los mensajes que el usuario oye muchas veces, para que no cansen. [Fuente: Learn about conversation, «Variation»](https://developers.google.com/assistant/conversation-design/learn-about-conversation)
- **El reconocimiento tiene que encajar con lo que pasó.** Ante un rechazo, Google pide «Okay» u «Okay then» y **evitar reconocimientos que implican aceptación, como «Sure» o «Got it»**. [Fuente: Acknowledgements](https://developers.google.com/assistant/conversation-design/acknowledgements). Por la misma lógica, «Got it» antes de una repregunta dice «entendido» justo cuando no se entendió.
- **Cuándo sobra.** No hace falta confirmar respuestas simples que casi siempre se reconocen bien, como un sí o un no; el ejemplo de lo que no hay que hacer es «Ok, yes.». Tampoco hay que recrearse en lo que el usuario dijo. [Fuente: Confirmations](https://developers.google.com/assistant/conversation-design/confirmations)
- **Confirmación implícita.** Es repetir parte de lo entendido sin pedir respuesta («for 2 people sitting together»); el usuario puede corregir si quiere. [Fuente: Confirmations](https://developers.google.com/assistant/conversation-design/confirmations). Nuestro flujo ya la usa para la fecha de inicio ([flujo-conversacion.md](../diseno/flujo-conversacion.md), etapa 8), y Cathy Pearl la describe igual ([notas](../teoria/cathy-pearl-designing-voice-user-interfaces.md#método-2-solo-confirmación-implícita)).
- **Al repreguntar.** La primera repregunta (*rapid reprompt*) vuelve a pedir el dato de forma corta o de otra manera, sin repetir la pregunta original palabra por palabra (suena robótico) y sin explicar de más el error. Los ejemplos de respuesta ayudan sobre todo después de preguntas abiertas. La página no habla de reconocer antes de repreguntar; sí dice que suele combinarse una disculpa con la pregunta resumida. [Fuente: Errors](https://developers.google.com/assistant/conversation-design/errors)

### Lo que ya dice nuestro diseño

- [personalidad-agente.md](../diseno/personalidad-agente.md): Sazi «agradece datos concretos, no con un "gracias" genérico»; en las preguntas normales hay un «reconocimiento breve»; en la repregunta, «reformula con otras palabras y, si ayuda, da un ejemplo». El libro de frases ofrece tres reconocimientos por idioma y permite variarlos.
- [#8](https://github.com/ivanxpalacios/grupo-sazon-screening-agent/issues/8): los datos que el candidato da sin que se los pidan los reconoce el código, con las etiquetas del resumen, y el modelo recibe ese texto como reconocimiento fijo. Se decidió así porque, al pedírselo al modelo, salían frases robóticas («I've noted your weekend evening availability»).

## 2. Cómo lo hacen los sistemas con flujo llevado por código

- **Rasa (respuestas con variantes).** En Rasa, cada respuesta del asistente puede tener varias variantes escritas a mano y **Rasa elige una al azar**. También hay variantes con condición (según el valor de un dato guardado) y los textos pueden incluir esos datos entre llaves. [Fuente: Rasa, Responses](https://rasa.com/docs/reference/primitives/responses/)
- **Rasa CALM (reescritura con modelo).** CALM es el enfoque de Rasa con modelos de lenguaje ([notas](../teoria/rasa-calm.md)). Su *Contextual Response Rephraser* toma una respuesta escrita a mano y le pide al modelo que la reescriba según la conversación. Está **apagado por defecto** y se activa respuesta por respuesta. Su temperatura por defecto es 0,3, y la documentación avisa de que el modelo puede cambiar el significado del mensaje; temperaturas más altas dan más variedad y más riesgo. [Fuente: Rasa, Contextual Response Rephraser](https://rasa.com/docs/reference/primitives/contextual-response-rephraser/)
- **Paradox (Olivia).** Según su centro de ayuda, en las conversaciones de búsqueda de empleo y solicitud **solo las respuestas a preguntas del candidato (Q&A) las genera la IA**; todo lo demás sigue con su tecnología anterior, de respuestas definidas. [Fuente: Paradox, Contextual Conversation](https://paradox.helpjuice.com/en_US/contextual-conversation). No encontré documentación pública sobre cómo redactan los reconocimientos en el screening (el primer filtro de candidatos).

Patrón común: el código decide qué se dice en cada paso de un formulario, y la variedad viene de varias variantes escritas a mano. El modelo, si interviene, reescribe un texto que ya existe.

## 3. Por qué el modelo repite aunque vea la conversación

- **La repetición se refuerza sola.** Un estudio de NeurIPS 2022 mide que cuantas más veces aparece una frase en el contexto (todo lo que el modelo lee antes de escribir), más probable es que la vuelva a generar, y que el efecto es más fuerte en las frases que ya eran probables de entrada. [Fuente: Xu et al., *Learning to Break the Loop*](https://arxiv.org/abs/2206.02369). Encaja con lo observado: el redactor ve toda la conversación (`_write` en `src/sazi/interview.py`), y cada «Got it» anterior hace más probable el siguiente.
- **El prompt lo empuja.** Casi todas las instrucciones de `SITUATIONS` (`src/sazi/prompts.py`) empiezan con «Acknowledge their answer briefly», y en el libro de frases del prompt «Got it.» es la primera opción. La repregunta (`ASK_AGAIN`) se añade *después* de esa instrucción, así que el modelo reconoce y luego repregunta. Además, `START_ACKNOWLEDGEMENT` («Got it, from {date}.») lo escribe el código.
- **Penalización de repetición en Ollama.** Ollama tiene `repeat_penalty` (castiga los fragmentos de texto ya vistos; por defecto 1,0, es decir, apagado) y `repeat_last_n` (cuánto texto mira hacia atrás). [Fuente: Ollama, Modelfile](https://github.com/ollama/ollama/blob/main/docs/modelfile.mdx). Castiga cualquier palabra repetida, también las de la pregunta de referencia que el modelo debe copiar casi tal cual; en nuestra prueba no cambió nada (ver abajo).

## 4. Prueba pequeña con `gemma4:12b`

Hecha en local el 21-12-2026 con Ollama 0.40.19, `think=False`, temperatura 0,7, `num_predict=120`, 5 intentos por variante. Contexto: la conversación de la transcripción hasta «No I have not» (con sus cinco «Got it» anteriores), paso `ask_start`. Para las repreguntas, el candidato dice «Probably next week». El código de la prueba no está en el repositorio.

| Variante | Qué cambia | Resultado (5 intentos) |
|---|---|---|
| A. Prompt actual | Nada | 5 × «Got it(, Iván). From what day could you start?» |
| B. `repeat_penalty` 1,3 sobre todo el contexto | Solo el parámetro | 5 × «Got it, Iván. …»: sin efecto |
| C. Lista de reconocimientos para evitar | «Your last acknowledgements were "Got it."…: do not use "Got it" again; use a different one that mentions what they said, or none.» | 5 × «Thanks for letting me know, Iván. …»: deja «Got it», pero repite otra frase |
| C bis. Lo mismo en el paso del turno | Igual, tras «Full time please» | 3 × «Thanks for that, Iván», 1 × «Thanks for choosing full-time, Iván», 1 × «Thanks for letting me know about the full-time role» |
| D. Reconocimiento fijo escrito por el código | Sin reconocimientos en el libro de frases; la instrucción da la frase exacta | 5 × la frase dada, tal cual, seguida de la pregunta de referencia |
| E. Repregunta actual | Nada | 5 × «Got it(, Iván). Let me ask it another way: …» |
| F. Repregunta sin reconocer | «Don't acknowledge their answer: start directly with "Let me ask it another way:" and, if it helps, give an example answer.» | 5 × «Let me ask it another way: what is the specific date you're available to start, like next Monday?» (con ejemplo) |

Lo que enseña (con solo 5 intentos por variante, es una muestra pequeña):

- A temperatura 0,7 el modelo es casi determinista en esta parte del mensaje: **subir la variedad por azar del muestreo no funciona**, ni con penalización de repetición.
- **Una lista de frases para evitar cambia la frase, pero dentro de un mismo contexto converge a otra**; entre turnos iría rotando porque la lista cambia. Cuando intenta mencionar el dato, a veces sale raro («Thanks for choosing full-time»), como ya vimos en #8.
- **Las frases fijas las respeta siempre**, igual que el reconocimiento de #8 y los mensajes fijos.
- **La repregunta sin reconocimiento sale bien a la primera** con una instrucción explícita.

## 5. Alternativas de diseño

En todas conviene aplicar dos reglas que no dependen de la alternativa, porque lo piden las guías y nuestro diseño:

1. **En las repreguntas no hay reconocimiento:** el mensaje empieza con «Let me ask it another way: …» / «Te lo pregunto de otra forma: …». Se arregla quitando el «Acknowledge their answer briefly» cuando se añade `ASK_AGAIN` (variante F).
2. **Tras un sí a una confirmación no hace falta reconocer** (Google: no «Ok, yes.»); se pasa directo a la siguiente pregunta o se usa algo que no suene a «entendido» de nuevo.

### A. Solo ajustar el prompt

Quitar «Acknowledge their answer briefly» de las instrucciones de paso, quitar «Got it.» como primera opción del libro de frases y decir que el reconocimiento es opcional y, si lo hay, mencione el dato.

- **Ventajas:** cambio pequeño, solo en `prompts.py`; el modelo sigue adaptando el texto a la conversación.
- **Inconvenientes:** no ataca el refuerzo de la repetición: el modelo encontrará su nueva frase favorita y la repetirá (variante C). El control de la variedad queda fuera del código, contra el espíritu del ADR 0001, y es difícil de comprobar en las tandas.

### B. El código le pasa al modelo sus últimos reconocimientos para que no los repita

El código guarda qué reconocimiento usó Sazi en cada turno (o lo detecta al principio de cada mensaje) y la instrucción del paso dice «tus últimos reconocimientos fueron X e Y: usa otro distinto o ninguno».

- **Ventajas:** rompe la racha entre turnos sin escribir frases nuevas; el modelo sigue pudiendo mencionar el dato.
- **Inconvenientes:** hay que saber qué parte del mensaje es el reconocimiento (frágil si el modelo lo mezcla con la pregunta). Elegir la frase sigue en manos del modelo: a veces sale rara o con un agradecimiento genérico («Thanks for that»). Más texto en la instrucción de cada paso.

### C. El código elige el reconocimiento de una lista y el modelo lo copia

Como las variantes de Rasa: `personalidad-agente.md` define, por idioma, varias variantes por situación (respuesta aceptada, tras un sí, cambio de tema) y, donde ayude, una con el dato usando las etiquetas del resumen («Full-time, noted.» / «Tiempo completo, perfecto.»). El código elige una al azar sin repetir las últimas, a veces ninguna, y se la da al modelo como reconocimiento fijo, igual que en #8 (variante D). `START_ACKNOWLEDGEMENT` entraría en la misma rotación.

- **Ventajas:** variedad garantizada y comprobable con pruebas del código, sin depender del modelo. Encaja con el ADR 0001 (el código decide, el modelo redacta) y con #8, que ya hace exactamente esto para los datos dados sin pedirlos. Permite que el reconocimiento sea concreto, como pide la personalidad, sin las frases robóticas que salían cuando lo escribía el modelo. Saltarse reconocimientos y no reconocer en las repreguntas se vuelven reglas, no peticiones al modelo.
- **Inconvenientes:** hay que escribir y mantener las frases en dos idiomas, y vigilar el «usted» en español (las frases deben ser neutras, como «Perfecto.»). Una lista corta también acaba sonando repetida en una entrevista de unos 10 turnos, así que hacen falta varias variantes por situación. Ante respuestas inusuales, una frase fija puede encajar peor que una escrita por el modelo. Si el reconocimiento repite el dato, ese texto llega a la extracción como «último mensaje de Sazi»; el prompt de extracción ya dice que lo de Sazi no cuenta, pero conviene probarlo.

### D. Mezcla: el código decide el tipo y el modelo redacta con límites

El código decide, por turno, si hay reconocimiento y de qué tipo (ninguno, con el nombre, con el dato) y le pasa la lista de los últimos usados (B). El modelo lo redacta. Es lo que hace el *rephraser* de Rasa CALM, pero partiendo de una instrucción en vez de un texto.

- **Ventajas:** algo de variedad decidida por el código y algo de naturalidad del modelo.
- **Inconvenientes:** reúne la complejidad de B y C; lo que escribe el modelo sigue siendo poco variado y difícil de comprobar.

## 6. Recomendación

La alternativa **C**, junto con las dos reglas comunes (nada de reconocimiento al repreguntar; no reconocer un simple sí). Es la que siguen Rasa y Paradox para los pasos de un formulario, la única que en la prueba dio un resultado fiable con `gemma4:12b`, y prolonga una decisión que ya tomamos en #8. Antes de decidir, valdría la pena escribir unas cinco variantes por situación y por idioma en `personalidad-agente.md` y leerlas en voz alta dentro de una conversación entera, para comprobar que no suenan a lista.

Lo que no recomiendo: depender de la temperatura o de `repeat_penalty` (sin efecto en la prueba y con riesgo de alterar la pregunta de referencia), ni de la alternativa A sola (cambia la frase repetida, no la repetición).
