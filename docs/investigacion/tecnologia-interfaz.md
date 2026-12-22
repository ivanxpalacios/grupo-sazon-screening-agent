# Con qué tecnología se construye la interfaz y cómo hablará con Python

Investigación del ticket #41, hijo del mapa #40 («Mapa: interfaz web de la vacante y del chat con Sazi»). Fecha: 22 de diciembre de 2026.

## La pregunta

¿Con qué tecnología se construye la interfaz web (la página de la vacante y el chat con Sazi) y cómo hablará más adelante con el esqueleto en Python (`src/sazi/`)?

Criterios del ticket:

1. Primero para el celular.
2. Fácil de simular sin servidor mientras Sazi no está conectado.
3. Poco mantenimiento: es un proyecto personal.
4. Cada turno del modelo local tarda entre 7 y 20 segundos.
5. Conectar después con Python no debe obligar a rehacer la interfaz.

## Recomendación en corto

- **Interfaz:** React con Vite y TypeScript, en la carpeta `web/`. React es una biblioteca para construir pantallas a partir de piezas llamadas componentes; Vite es la herramienta que arranca el servidor de desarrollo y empaqueta la página en archivos estáticos (HTML, CSS y JavaScript que cualquier servidor puede entregar tal cual). TypeScript es JavaScript con tipos, lo que ayuda a fijar la forma de los mensajes. No usar Next.js.
- **Simulación:** el chat habla con Sazi a través de una sola función, por ejemplo `sendMessage(texto) → respuesta de Sazi`. Hay dos versiones de esa función: una simulada, escrita en TypeScript dentro de `web/`, que espera entre 7 y 20 segundos antes de responder, y otra real que llama a Python. Una variable de entorno de Vite elige cuál se usa. Sin servidor de por medio.
- **Conexión con Python, más adelante:** un servidor pequeño con FastAPI (una biblioteca de Python para crear APIs web) que envuelve la clase `Interview`. **Mensaje a mensaje:** el chat envía el mensaje del candidato con una petición `POST` y recibe la respuesta completa de Sazi en JSON cuando termina el turno. Mientras tanto, el chat muestra «Sazi is typing…». Recibir la respuesta en partes queda como mejora opcional, porque solo acortaría una parte de la espera (ver más abajo).

El resto del documento explica de dónde sale cada punto.

## Qué expone hoy el esqueleto en Python

Leído en `src/sazi/interview.py`, `src/sazi/cli.py` y `src/sazi/models.py` (rama `main`, commit `30ce49f`):

- La entrevista vive en un objeto `Interview`, que guarda en memoria el paso pendiente, los datos ya aceptados y la conversación.
  - `start()` devuelve el saludo fijo, sin llamar al modelo.
  - `respond(mensaje)` procesa un mensaje del candidato y devuelve un `TurnReply` con: `message` (el texto de Sazi), `step` (el paso pendiente, por ejemplo `ask_zone`), `end` (cómo terminó la entrevista, o nada si sigue) y `application` (la solicitud, solo al final). También trae `turn`, con datos para la transcripción, como los segundos de cada llamada.
- Cada turno hace **dos llamadas seguidas al modelo local** (Ollama con `gemma4:12b`, según `models.toml`):
  1. **Extracción:** el modelo lee el mensaje y devuelve un JSON con los datos que encontró. Tiene que terminar entera antes de seguir, porque el código decide el siguiente paso con lo extraído.
  2. **Redacción:** el modelo escribe el mensaje de Sazi. Algunos mensajes, como el resumen, los escribe el código sin modelo.
- Las dos llamadas son **bloqueantes** (el programa se queda esperando a que termine cada una) y la redacción se pide entera, sin partes (`client.chat(...)` sin `stream=True` en `OllamaClient.complete`).
- `sazi chat` (en `cli.py`) es un bucle en la terminal: lee una línea, llama a `respond` y la imprime. Es exactamente lo que hará el chat web, pero con un navegador en lugar de la terminal.
- **No hay** identificador de conversación, botones de respuesta rápida ni nada pensado para la web. Eso pertenece a otro ticket del mapa («La forma de los mensajes entre el chat y Python»).

## Opciones para la interfaz

### HTML y JavaScript sin framework

Un framework es un conjunto de herramientas y convenciones que organiza el código de la interfaz. Sin framework, se escribe HTML y JavaScript a mano.

- A favor: cero dependencias, nada que actualizar.
- En contra: el chat tiene bastantes estados (esperando a Sazi, error, conversación terminada, resumen, quizá botones de respuesta rápida). Sin framework hay que mantener a mano la página al día con cada cambio de estado, y eso es justo lo que React resuelve. Además, sin TypeScript ni un paso de compilación es más difícil fijar la forma de los mensajes.
- Para dos pantallas y un portafolio, se queda corto en orden y gana poco en mantenimiento frente a Vite, que tampoco exige casi configuración.

### React con Vite

- La documentación oficial de React recomienda empezar con un framework como Next.js, pero ofrece Vite como camino «desde cero» para quien no necesita lo que trae un framework. El comando para crear el proyecto es `npm create vite@latest my-app -- --template react-ts`. [react.dev: Build a React app from scratch](https://react.dev/learn/build-a-react-app-from-scratch)
- La misma página avisa del coste: sin framework, la navegación entre pantallas (el «router») y la carga de datos quedan por cuenta propia. Aquí pesa poco: son dos pantallas, y los datos llegan de un único punto (Sazi). [react.dev: Build a React app from scratch](https://react.dev/learn/build-a-react-app-from-scratch)
- Vite trae un servidor de desarrollo con recarga inmediata al guardar (Hot Module Replacement) y `vite build` genera «recursos estáticos optimizados para producción». Requiere Node.js 20.19+ o 22.12+; en este equipo hay Node 26. [vite.dev: Getting Started](https://vite.dev/guide/)
- `server.host: true` hace que el servidor de desarrollo escuche en la red local, así que se puede abrir la página en el celular con la IP de la computadora. Útil para el criterio de «primero para el celular». [vite.dev: Server Options](https://vite.dev/config/server-options)
- `server.proxy` reenvía las peticiones que empiezan por una ruta (por ejemplo `/api`) a otro servidor (por ejemplo `http://localhost:8000`, donde correría FastAPI). Así el chat llama a `/api/...` igual en la simulación y con Python, sin tocar el código de la interfaz. [vite.dev: Server Options](https://vite.dev/config/server-options)
- Las variables de entorno que empiezan por `VITE_` llegan al código del navegador como `import.meta.env.VITE_...`, y se pueden cargar desde archivos `.env` por modo (`vite --mode ...`). Sirven para elegir entre Sazi simulado y Sazi real. [vite.dev: Env Variables and Modes](https://vite.dev/guide/env-and-mode)

### Next.js

Next.js es un framework de React que incluye su propio servidor (en Node.js).

- React lo recomienda en primer lugar para apps nuevas. [react.dev: Creating a React App](https://react.dev/learn/creating-a-react-app)
- Su servidor es lo que no necesitamos: la lógica de Sazi vive en Python. Si se usa sin servidor («static export», `output: 'export'`), Next.js genera archivos estáticos, pero deja fuera las rutas de servidor que leen la petición, las Server Actions, las redirecciones y otras funciones. Es decir, se paga la complejidad del framework para usar una parte. [nextjs.org: Static Exports](https://nextjs.org/docs/app/guides/static-exports)
- Tener dos servidores (Next.js y Python) es más mantenimiento para un proyecto personal.

### Comparación

| Criterio | Sin framework | React + Vite | Next.js |
|---|---|---|---|
| Primero para el celular | Depende del CSS (igual en los tres) | Igual; además se prueba en el celular con `server.host` | Igual |
| Simular sin servidor | Posible | Fácil: un módulo TypeScript y una variable `VITE_` | Posible, con más piezas |
| Mantenimiento | Mínimo en dependencias, alto en código a mano | Bajo: pocas dependencias, convenciones conocidas | Más alto: framework grande y un segundo servidor |
| Esperas de 7 a 20 s | A mano | Un estado de React («esperando») | Igual que React |
| Conectar con Python sin rehacer | Posible | Sí: solo cambia la función que habla con Sazi y el proxy | Sí, pero sobra su servidor |

## Cómo hablará el chat con Python

### Exponer el esqueleto con FastAPI

- Se instala con uv (el gestor de paquetes que ya usa el proyecto) con `uv add fastapi --extra standard` y se arranca con `uv run fastapi dev`. [docs.astral.sh: Using uv with FastAPI](https://docs.astral.sh/uv/guides/integration/fastapi/)
- `Interview.respond` bloquea entre 7 y 20 segundos. En FastAPI, una función de ruta declarada con `def` normal (no `async def`) «se ejecuta en un grupo de hilos externo […] en lugar de llamarse directamente (porque bloquearía el servidor)». Así, un turno largo no congela el servidor. [fastapi.tiangolo.com: Concurrency and async / await](https://fastapi.tiangolo.com/async/)
- Como `Interview` guarda la conversación en memoria, el servidor tendría que guardar un objeto `Interview` por conversación, identificado por un id que el chat envía en cada mensaje. Para una demo basta un diccionario en memoria. Los detalles (qué se envía y qué se recibe) son del otro ticket del mapa.

### Mensaje a mensaje

El chat hace un `POST` con el mensaje y espera la respuesta completa en JSON. Es el mismo bucle que `sazi chat`.

- A favor: lo más simple de construir, probar y simular. La simulación es una promesa (una operación de JavaScript que termina más tarde) que se resuelve tras un retraso de 7 a 20 segundos.
- En contra: el candidato no ve nada de Sazi hasta que termina todo el turno. Lo cubre el indicador «Sazi is typing…», ya decidido en el mapa.
- Para cancelar una petición, por ejemplo si el candidato cierra el chat, `fetch` acepta un `AbortController`. [MDN: AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)

### Respuesta en partes mientras se genera (streaming)

El servidor manda el texto de Sazi poco a poco, a medida que el modelo lo escribe, y el chat lo va mostrando.

- **En Python:** la biblioteca de Ollama devuelve las partes si se le pasa `stream=True` a `chat`. [github.com/ollama/ollama-python](https://github.com/ollama/ollama-python) FastAPI puede reenviarlas con `StreamingResponse` [fastapi.tiangolo.com: Custom Response](https://fastapi.tiangolo.com/advanced/custom-response/) o con Server-Sent Events.
- **Server-Sent Events (SSE)** es un estándar para que el servidor envíe mensajes al navegador por una sola conexión HTTP. Es de una sola dirección: del servidor al navegador. El formato es texto con tipo `text/event-stream`, y cada mensaje termina con una línea en blanco. [MDN: Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- FastAPI trae SSE desde la versión 0.135.0, con `EventSourceResponse` y `ServerSentEvent`. Funciona con cualquier método HTTP, también `POST`, y envía por sí mismo un comentario de «sigo aquí» cada 15 segundos de silencio para que los intermediarios no corten la conexión. Eso importa con turnos de hasta 20 segundos. [fastapi.tiangolo.com: Server-Sent Events](https://fastapi.tiangolo.com/tutorial/server-sent-events/)
- **En el navegador:** el objeto `EventSource`, el que trae el navegador para SSE, solo recibe una URL y la opción `withCredentials`. No permite enviar un cuerpo ni elegir el método, así que no sirve para mandar el mensaje del candidato en un `POST`. [MDN: EventSource() constructor](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource) La alternativa es leer la respuesta de `fetch` por partes con `response.body.getReader()` o `for await`. [MDN: Using readable streams](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API/Using_readable_streams)
- **Cuánto ayuda aquí:** poco. La extracción tiene que terminar entera antes de redactar, así que el candidato espera lo mismo hasta ver la primera palabra; solo se adelanta la parte de la redacción. Algunos mensajes, como el resumen, los escribe el código y llegan enteros de todas formas. Además, habría que cambiar `OllamaClient.complete` y `Interview.respond`, que hoy devuelven el texto completo y lo recortan con `.strip()`.

### Conclusión sobre la conexión

Empezar **mensaje a mensaje**. Para que el streaming se pueda añadir después sin rehacer la interfaz, la frontera entre el chat y Sazi tiene que ser una sola función o interfaz de TypeScript (por ejemplo `SaziClient`, con `start()` y `send(texto)`). Los componentes de React solo conocen esa interfaz, no saben si detrás hay una simulación, un `POST` simple o un `POST` con SSE. Si un día se añade el streaming, se le añade a esa interfaz un aviso opcional de «texto parcial» y el componente del mensaje lo muestra; el resto del chat no cambia.

## Recomendación

1. **Frontend:** React + Vite + TypeScript en `web/`, creado con la plantilla `react-ts`. Sin Next.js y sin biblioteca de rutas: con dos pantallas basta un estado que diga cuál se muestra (o el ticket de diseño decidirá si hace falta que cada una tenga su URL). El CSS se escribe primero para el ancho del celular y se amplía con media queries (reglas de CSS que se aplican según el ancho de la pantalla) para tableta y computadora. Se prueba en el celular con `vite --host`.
2. **Simulación sin servidor:** una implementación `fakeSazi` de la interfaz `SaziClient`, en TypeScript dentro de `web/`, que responde tras un retraso aleatorio de 7 a 20 segundos. El retraso se puede acortar con una variable `VITE_` para no esperar mientras se desarrolla. Una variable como `VITE_SAZI=fake|api` elige la implementación. Si la simulación sigue un guion fijo o las ramas del flujo lo decide el ticket del mapa sobre eso; esta elección de tecnología sirve para los dos.
3. **Conexión con Python, más adelante:** un servidor FastAPI (instalado con `uv add fastapi --extra standard`) con rutas declaradas con `def` normal, que guarda un `Interview` por conversación y expone algo como `POST /api/conversations` (devuelve el saludo y el id) y `POST /api/conversations/{id}/messages` (devuelve la respuesta de Sazi). **Mensaje a mensaje**, con JSON. En desarrollo, el proxy de Vite manda `/api` al puerto de FastAPI. La implementación real de `SaziClient` es un `fetch` a esas rutas. La espera de 7 a 20 segundos se cubre con «Sazi is typing…» y un `AbortController`. El streaming con SSE sobre `POST` queda como mejora opcional, sin tocar los componentes.

## Fuentes

- [react.dev: Creating a React App](https://react.dev/learn/creating-a-react-app)
- [react.dev: Build a React app from scratch](https://react.dev/learn/build-a-react-app-from-scratch)
- [vite.dev: Getting Started](https://vite.dev/guide/)
- [vite.dev: Server Options](https://vite.dev/config/server-options)
- [vite.dev: Env Variables and Modes](https://vite.dev/guide/env-and-mode)
- [nextjs.org: Static Exports](https://nextjs.org/docs/app/guides/static-exports)
- [fastapi.tiangolo.com: Concurrency and async / await](https://fastapi.tiangolo.com/async/)
- [fastapi.tiangolo.com: Custom Response](https://fastapi.tiangolo.com/advanced/custom-response/)
- [fastapi.tiangolo.com: Server-Sent Events](https://fastapi.tiangolo.com/tutorial/server-sent-events/)
- [docs.astral.sh: Using uv with FastAPI](https://docs.astral.sh/uv/guides/integration/fastapi/)
- [MDN: Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [MDN: EventSource() constructor](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource)
- [MDN: Using readable streams](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API/Using_readable_streams)
- [MDN: AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [github.com/ollama/ollama-python](https://github.com/ollama/ollama-python)
- Código del repo: `src/sazi/interview.py`, `src/sazi/cli.py`, `src/sazi/models.py`, `models.toml` (commit `30ce49f`).
