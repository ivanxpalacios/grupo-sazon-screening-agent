# Por qué cada llamada a gemma4:12b tarda unos 14 segundos y cómo bajarlo

Investigación para el issue #13. Pregunta: ¿por qué Ollama tarda unos 14 s en cada llamada de extracción con `gemma4:12b` en el MacBook Pro M1 Pro (16 GB), y qué se puede cambiar para bajar el tiempo por turno?

Las marcas **(propuesta)** señalan conclusiones mías, no sacadas de una fuente. Lo marcado **(medido)** salió de pruebas en este equipo el 17 de diciembre de 2026, con Ollama 0.40.19, temperatura 0, `num_predict` y tiempo máximo de espera en cada llamada. El código de las pruebas no se guardó en el repo: es una variante del prototipo de la rama `prototype/prompts` que mide tiempos.

## Vocabulario

- **Token:** el trozo de texto con que trabaja el modelo (una palabra corta, parte de una palabra o un signo). El prompt de extracción tiene unos 1 376.
- **Leer el prompt (prefill):** antes de escribir, el modelo procesa todos los tokens de entrada. En este equipo lo hace a unos 140 tokens/s.
- **Escribir (decode):** el modelo genera la respuesta token a token. Aquí, unos 30 tokens/s.
- **Caché del prompt (caché de prefijo):** si una llamada empieza exactamente igual que otra anterior, Ollama puede guardar el estado ya calculado para ese comienzo (el **prefijo**) y leer solo lo que cambia. Ese estado se llama **caché KV** (las «claves» y «valores» de la atención que el modelo calcula para cada token).
- **Motor (engine):** el programa con que Ollama ejecuta el modelo. `gemma4:12b` corre en el motor **`mlx`** (la librería de Apple para sus chips); los modelos en formato GGUF corren en **`llama.cpp`** (Ollama 0.40 lanza `llama-server`).
- **Ventana deslizante (sliding window):** muchas capas de Gemma 4 solo miran los últimos N tokens. Su caché es **rotatoria**: se va sobrescribiendo, así que no se puede «recortar» hasta un punto cualquiera del pasado.
- **Instantánea (snapshot):** copia del estado de la caché en un punto exacto del prompt, para poder volver a ese punto más tarde.
- **Decodificación especulativa:** un modelo auxiliar pequeño propone varios tokens y el grande los verifica de una vez. Gemma 4 en `mlx` ya la usa (en el registro: «speculative decode stats», con un 75–88 % de propuestas aceptadas).

## Resumen

1. **La caché del prompt existe y funciona en `mlx`, pero hoy se borra antes de cada llamada por falta de memoria.** El registro de depuración de Ollama lo muestra: al llegar cada petición, Ollama ve unos 1 GB de RAM libre, reserva unos 1,2–1,5 GB para trabajar y borra lo guardado («evicting interior node … tokens=1372 freed=320 MiB»). Por eso `matched=0` incluso con una llamada idéntica repetida. **(medido)**
2. **Con la caché funcionando, una extracción tarda unos 4 s en vez de 14.** Ya pasó en el prototipo: la llamada de las 17:27:43 del 17 de diciembre leyó 10 tokens nuevos y tardó 4,05 s; el 15 de diciembre (prueba de herramientas, «unos 2 s por llamada») hubo 506 aciertos de caché frente a 98 fallos. **(medido, registro de Ollama)**
3. **El orden de los mensajes del esqueleto ya es el correcto:** todo lo fijo primero, lo que cambia al final. La fecha está en el mensaje del usuario, no en el de sistema. No hay que mover nada.
4. **Acortar el JSON ahorra 1,5–2 s por extracción** (de 133–153 tokens a 52–79) si el prompt pide omitir los campos no mencionados. Hacer los campos opcionales en el esquema sin cambiar el prompt no cambia nada: el modelo los sigue escribiendo como `null`. **(medido)**
5. **Cambiar de motor no compensa:** `llama.cpp` lee el prompt a la misma velocidad en este chip (unos 135 tokens/s estimados para 12B) y escribe más despacio (sin decodificación especulativa). `flash attention` y cuantizar la caché KV son opciones de `llama.cpp` que ahorran memoria, no tiempo, con prompts de este tamaño.
6. **Recomendación:** liberar memoria antes de correr evaluaciones (sobre todo Docker), fijar `keep_alive`, actualizar a Ollama 0.40.23 o posterior y comprobar en el registro que aparecen «cache hit». Tiempo esperado por turno: **unos 7–9 s** (unos 6 s con el JSON corto), frente a unos 20 s hoy. **(propuesta)**

## 1. Cuándo reutiliza Ollama el prefijo de un prompt

### Cómo funciona en el motor `mlx` (Ollama 0.40.19)

Fuente: código de Ollama en la etiqueta `v0.40.19`, carpeta `mlxrunner/`.

- **Guarda las llamadas anteriores en un árbol de prefijos** (un *trie*: cada rama es una secuencia de tokens; dos prompts que empiezan igual comparten tronco). Al llegar una petición, busca la rama que más coincide (`matched`) y continúa desde ahí (`cached`); lo que queda (`left`) se lee de nuevo. Cada petición deja una línea en el registro: `cache hit` o `cache miss` con esos números. Fuente: [`prefix_cache.go`, función `beginAt`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/prefix_cache.go#L112-L194).
- **Gemma 4 usa caché rotatoria en sus capas de ventana deslizante.** Fuente: [`model/gemma4/gemma4.go`, `NewCaches`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/model/gemma4/gemma4.go#L1254-L1273).
- **Con caché rotatoria, solo se puede retomar en un punto donde hay instantánea.** El propio código lo dice: el estado de esas capas «se captura solo mientras la caché está en ese punto y nunca se reconstruye después»; una petición «se retoma en el nodo más profundo, en o por debajo de la coincidencia, que tenga ese estado». Fuente: [invariantes al principio de `prefix_cache.go`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/prefix_cache.go#L1-L27).
- **Dónde se toman instantáneas:** 4 tokens antes del final de cada prompt, cada 8 192 tokens, y en el punto donde una petición se separa de una rama ya guardada (el «punto de bifurcación»). Fuentes: [`pipeline.go`, `prefillSnapshotOffsets`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/pipeline.go#L70-L80); [`prefix_cache.go`, `beginAt`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/prefix_cache.go#L182-L186).
- **Lo guardado se borra si falta memoria.** Antes de admitir cada petición, Ollama mide la RAM libre del Mac y la presión de memoria (cuánta memoria está comprimiendo macOS), y borra historia guardada hasta que lo que queda cabe. Fuente: [`retention.go`, `trimSnapshots` y `trimHistory`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/retention.go#L22-L182).

Consecuencia para la extracción **(propuesta, deducida del código y confirmada por el registro del prototipo)**: con memoria suficiente, la secuencia sería

1. primera extracción: fallo, lee todo (unos 9,6 s);
2. segunda extracción, con otro mensaje del candidato: coincide en el prompt de sistema (`matched` ≈ 1 300), pero no hay instantánea en ese punto, así que vuelve a leer todo (`cached=0`) y deja una instantánea en el punto de bifurcación;
3. de la tercera en adelante: acierto, lee solo el mensaje del usuario (unos 80–100 tokens, menos de 1 s).

Es justo lo que muestra el registro del 17 de diciembre: a las 17:27:29 `cache miss total=1405 matched=1393 cached=0`, y a las 17:27:43 `cache hit matched=1393 cached=1393 left=10`, que tardó 4,05 s.

### Por qué hoy la extracción no acierta nunca (medido)

Con un segundo servidor de Ollama en modo de depuración (`OLLAMA_DEBUG=2`), tres llamadas de extracción **idénticas** seguidas dieron `matched=0` las tres veces (unos 15 s cada una). El registro explica por qué:

```
evicting interior node offset=0 tokens=1372 freed="320.00 MiB"
evicting leaf offset=0 tokens=1509 freed="320.00 MiB"
MLX cache memory available=1030225920 ... reserve=1162554250 target=8215827514 active_before=8348155844
cache miss total=1376 matched=0 cached=0 left=1376
```

- Cada instantánea de unos 1 400 tokens ocupa **320 MiB**.
- Al llegar la petición había unos **1,0 GB libres** y Ollama quería reservar **1,2 GB**, así que borró todo lo guardado.
- En ese momento el Mac tenía 14,5 de 15 GB de swap (memoria en disco) ocupados, unos 9,8 GB de memoria fija («wired», casi toda el modelo) y la máquina virtual de Docker en marcha.

**Por qué la redacción a veces sí acierta (propuesta):** depende de cuánta memoria había libre en el instante de cada petición. El registro tiene 33 aciertos el 16 de diciembre a las 16 h (pruebas de redacción, que repiten el mismo comienzo) y 506 el 15 de diciembre, cuando las llamadas eran más cortas y, probablemente, había menos programas abiertos. No hay nada en el prompt de redacción que lo haga acertar y en el de extracción que lo impida.

### Qué cosas influyen y cuáles no

| Factor | ¿Influye? | Fuente |
|---|---|---|
| **Memoria libre del Mac** | **Sí, es la causa actual.** Hacen falta unos 2–3 GB libres además del modelo (propuesta, según los números del registro: reserva de 1,2–1,5 GB más 320 MiB por instantánea). | Medido; [`retention.go`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/retention.go#L141-L182) |
| **Orden de los mensajes** | Sí. Solo se reutiliza el comienzo idéntico: cualquier cambio (una fecha, un nombre, el historial) antes de las instrucciones fijas obliga a leer desde ahí. El esqueleto ya pone lo fijo primero. | [`prefix_cache.go`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/prefix_cache.go#L112-L194) |
| **Fecha en el prompt de sistema** | Sí la rompería: el texto cambia cada día. Hoy la fecha va en el mensaje del usuario, al final. | (propuesta) |
| **`think`** | Sí, si cambia entre llamadas: con `think=True` la plantilla de Gemma 4 añade `<\|think\|>` al principio del turno de sistema. Mantener siempre `think=False`. | [`model/renderers/gemma4.go`](https://github.com/ollama/ollama/blob/v0.40.19/model/renderers/gemma4.go#L53-L67) |
| **Un mensaje de sistema al final** (el paso de la redacción) | No rompe nada: la plantilla de Gemma 4 respeta el orden y solo pone arriba el primer mensaje de sistema. | [`model/renderers/gemma4.go`](https://github.com/ollama/ollama/blob/v0.40.19/model/renderers/gemma4.go#L42-L67) |
| **`keep_alive`** | Sí: cuando se descarga el modelo (5 minutos sin uso, por defecto) se para el proceso y se pierde la caché en memoria. Desde la 0.40.22 se puede recuperar desde disco. | [FAQ de Ollama](https://docs.ollama.com/faq); [notas de la 0.40.22](https://github.com/ollama/ollama/releases/tag/v0.40.22) |
| **`num_ctx`** | No, en `mlx`: cambiar entre 4 096, 8 192 y 16 384 no recargó el modelo ni cambió los tiempos. El motor usa la longitud máxima del modelo. | Medido; [`runner.go`](https://github.com/ollama/ollama/blob/v0.40.19/mlxrunner/runner.go#L215) |
| **`num_parallel`** | Poco. Sin valor, `mlx` elige uno «conservador» según la memoria; aquí eligió 1. Con más de 1, cada petición puede ir a otra «ranura» con su propia caché y se reparte la memoria. Conviene fijarlo a 1. | [FAQ de Ollama](https://docs.ollama.com/faq); registro (`runner.parallel=1`) |
| **`format` (esquema JSON)** | No impide la caché: con y sin esquema salió `matched=0` por la misma razón. | Medido |
| **Motor `llama.cpp`** | Su caché funciona distinto: recorta hasta cualquier punto. Con `llama3.2` (GGUF) y el mismo prompt de extracción, la primera llamada leyó en 2,9 s y las siguientes en 0,05–0,3 s, sin depender de instantáneas. | Medido |

### Lo nuevo en Ollama 0.40.22–0.40.23

- La 0.40.22 añade **paginado a disco**: Ollama guarda en disco las conversaciones inactivas y las recupera al volver, incluso después de descargar el modelo o reiniciar. Fuente: [notas de la versión 0.40.22](https://github.com/ollama/ollama/releases/tag/v0.40.22).
- La FAQ actual documenta `OLLAMA_KV_CACHE_POLICY` (`balanced` por defecto; `lean` libera memoria antes; `warm` guarda más estado en memoria) y `OLLAMA_KV_CACHE_DISK_SIZE` / `_TTL` / `_DIR`. Fuente: [FAQ, «How do I control the MLX conversation cache?»](https://docs.ollama.com/faq).
- En la 0.40.23, el borrado por presión de memoria trata distinto lo que ya tiene copia en disco. Pero la copia se escribe tras 30 s de pausa en la conversación, así que en llamadas seguidas puede no estar aún en disco. Fuentes: [`cache_policy.go`](https://github.com/ollama/ollama/blob/v0.40.23/mlxrunner/cache_policy.go#L34-L40); [`retention.go` en 0.40.23](https://github.com/ollama/ollama/blob/v0.40.23/mlxrunner/retention.go).
- **(propuesta)** No sé si esto basta para acertar en una evaluación con poca memoria libre; hay que probarlo. Liberar memoria sigue siendo lo seguro.

## 2. Cuánto se gana acortando el JSON o el prompt

### El JSON de salida (medido)

| Variante | Tokens escritos | Tiempo de escritura |
|---|---|---|
| Esquema actual (14 campos, todos obligatorios) | 133–153 | 3,8–6,7 s (unos 4,5 s típicos) |
| Mismos campos opcionales en el esquema, mismo prompt | 133–153 (igual) | igual |
| Campos opcionales y el prompt dice «escribe solo los campos que el mensaje menciona; no escribas los demás como null» | 52–79 | 2,4–3,3 s |

- **Ahorro: unos 1,5–2 s por extracción.** No es lineal: los mensajes cortos van a menos tokens/s (21–24 frente a 30–35), porque la decodificación especulativa rinde menos al principio.
- **Riesgo:** en la prueba corta, «Mario López» salió `language: "en"` en vez de `unknown`. Cambiar la forma de la salida cambia el comportamiento; habría que volver a pasar las 38 pruebas de extracción antes de adoptarlo. **(propuesta)**
- El modelo escribe el JSON con saltos de línea y sangría; también son tokens. Quitar los `null` es lo que más ahorra.

### El prompt de entrada

- Sin caché, cada 100 tokens de prompt cuestan unos 0,7 s (1 376 tokens en 9,6 s). **(medido)**
- **Con caché, el tamaño del prompt de sistema casi no importa**: solo se lee lo que cambia (el mensaje del usuario en la extracción; el último intercambio y el paso en la redacción). Acortar el prompt de sistema solo compensa si la caché no se puede arreglar. **(propuesta)**

## 3. Otras formas de servir el modelo

### La lectura del prompt ya va al límite del chip

- Referencia de `llama.cpp` en Apple Silicon (modelo LLaMA 7B, lectura en lotes de 512): **M1 Pro de 14 núcleos de GPU** (el de este equipo), 232 tokens/s en Q4_0 y 235 en Q8_0; escritura, 35,5 tokens/s en Q4_0. Fuente: [discusión #4167 de llama.cpp, tabla de resultados](https://github.com/ggml-org/llama.cpp/discussions/4167).
- Escalado a 12B (7/12 del ritmo): unos **135 tokens/s de lectura y 21 de escritura** **(propuesta)**. El motor `mlx` de Ollama ya da 143 de lectura y unos 30 de escritura (gracias a la decodificación especulativa). **(medido)**
- Es decir, **ni `llama.cpp` ni LM Studio ni MLX-LM leerán el prompt mucho más rápido en este chip**: el cuello de botella es el cálculo de la GPU. Lo único que baja de verdad la lectura es no repetirla (la caché).

### Opción por opción

| Opción | ¿Compensa? | Por qué |
|---|---|---|
| **`llama.cpp` (`gemma4:12b-it-q4_K_M`, 8,0 GB)** | No como primera medida. | Lectura parecida, escritura más lenta sin especulación. Su ventaja es una caché que no depende de instantáneas (ver la prueba con `llama3.2`), pero también necesita memoria y el modelo pesa más. Sería el plan B si la caché de `mlx` sigue fallando con memoria libre. Etiquetas en [ollama.com/library/gemma4/tags](https://ollama.com/library/gemma4/tags). |
| **LM Studio / MLX-LM** | No. | Usan la misma librería MLX: mismo cálculo, misma memoria. Otro programa más que instalar y configurar. (propuesta) |
| **Otra cuantización** (`gemma4:12b-mlx`, `-it-qat`) | Incierto, poco. | El modelo actual es `nvfp4` (números de 4 bits en un formato pensado para GPU de NVIDIA). El M1 no tiene soporte de hardware para FP4, así que quizá otra versión de 4 bits rinda algo mejor, pero no hay datos publicados para este chip. Probarlo cuesta descargar 7–8 GB. (propuesta) |
| **Modelo más pequeño** (`qwen3.5:4b` u otro de unos 4B) | Más rápido (unas 3 veces en lectura, por tamaño), pero… | …el ticket «Prueba mínima de llamadas a herramientas» eligió Gemma porque escribe mejor como Sazi. Habría que volver a evaluar la calidad. |
| **`flash attention`** | No. | Ollama la usa sola cuando el motor la admite; es una opción de `llama.cpp`. Con prompts de unos 1 400 tokens ahorra memoria, no tiempo apreciable. Fuente: [FAQ de Ollama](https://docs.ollama.com/faq). |
| **Cuantizar la caché KV** (`OLLAMA_KV_CACHE_TYPE`) | No aplica. | La FAQ la liga a `flash attention` (motor `llama.cpp`) y no la menciona para `mlx`. Reduce memoria, no tiempo. Fuente: [FAQ de Ollama](https://docs.ollama.com/faq). |
| **Groq, nivel gratuito (`gpt-oss-120b`)** | Para pruebas sueltas sí; para la evaluación entera, no. | En el prototipo, cada extracción tardó 1–2 s (medido). Pero la página de límites de Groq da para `gpt-oss-120b` 8 000 tokens/min y 200 000 tokens/día (y no aclara si la tabla es del plan gratuito o del de desarrollador). Con unos 3 000 tokens por turno, son unos 65 turnos al día; la tanda de evaluación tiene unos 540. Fuente: [Groq, Rate Limits](https://console.groq.com/docs/rate-limits). |

## 4. Recomendación (propuesta)

### Antes de correr evaluaciones

1. **Liberar memoria:** cerrar Docker Desktop (su máquina virtual) y, si se puede, Chrome. Comprobar con `memory_pressure` o el Monitor de Actividad que hay al menos 2–3 GB libres con el modelo cargado y que el swap no está lleno.
2. **Actualizar Ollama a 0.40.23 o posterior** (paginado a disco de la caché; la 0.40.24, aún en versión candidata, mejora la medición de memoria en macOS).
3. **Comprobar en `~/.ollama/logs/server.log`** que, desde la tercera extracción, aparece `cache hit ... cached≈1300 left≈80`. Si sigue saliendo `matched=0`, falta memoria.

### Opciones de Ollama en el esqueleto

- `keep_alive`: `"30m"` o `-1` en cada llamada (o `OLLAMA_KEEP_ALIVE`), para que el modelo no se descargue entre turnos del chat.
- `OLLAMA_NUM_PARALLEL=1`: una sola ranura y una sola caché para las dos etapas.
- `think=False` siempre, igual en todas las llamadas.
- `num_ctx` 8 192 no estorba; en `mlx` no cambia nada.
- Seguir poniendo `num_predict` y tiempo máximo de espera en todas las llamadas.

### Orden del prompt (ya es el correcto; no cambiarlo)

- **Extracción:** sistema fijo (reglas y campos, sin fecha ni nada que cambie) → mensaje de usuario con fecha, paso, último mensaje de Sazi y mensaje del candidato.
- **Redacción:** sistema fijo (voz de Sazi) → conversación en orden → al final, el mensaje de sistema con el paso. Nunca insertar nada variable antes de la conversación.
- Si se quita la fecha de la extracción (pendiente en el mapa), no cambia la velocidad: ya va al final.

### Opcional: JSON corto

Pedir solo los campos que el mensaje menciona ahorra 1,5–2 s por extracción, pero cambia la salida (en la prueba, un idioma mal). Solo con las 38 pruebas de extracción pasadas de nuevo.

### Tiempo esperado por turno

| Etapa | Hoy (sin caché) | Con caché | Con caché y JSON corto |
|---|---|---|---|
| Extracción | unos 14 s | unos 4–5 s (lee unos 100 tokens; escribe unos 140) | unos 3 s |
| Redacción | unos 7 s | unos 3–4 s (lee el último intercambio y el paso) | igual |
| **Turno** | **unos 20 s** | **unos 7–9 s** | **unos 6 s** |

La primera y la segunda llamada de cada tipo seguirán siendo lentas (sin caché todavía). Para la tanda de evaluación (12 casos × 3 ejecuciones × unos 15 turnos), son unas 1–1,3 horas en vez de unas 3.
