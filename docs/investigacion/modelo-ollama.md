# Qué modelo de Ollama usar para Sazi

Investigación para el issue #3. Fecha de consulta de las fuentes: 15 de diciembre de 2026.

## Pregunta

¿Qué modelo local de Ollama usamos para Sazi en el esqueleto? Tiene que:

- **Llamar a herramientas (tool calling)**, es decir, pedirle a nuestro código Python que ejecute funciones como `save_field` o `create_application`, de forma fiable durante una conversación de varios turnos.
- Hablar bien **inglés y español**.
- **Caber en un MacBook Pro M1 Pro con 16 GB de RAM** y responder a una velocidad aceptable para un chat.

## Respuesta corta

**Recomendación: `qwen3.5:9b` (cuantización Q4_K_M, 6.6 GB), con el modo de razonamiento apagado (`think=False`).** Es el modelo que cabe en 16 GB con mejores resultados publicados en llamada a herramientas y en idiomas. Como segunda opción, `gemma4:12b`. Si la velocidad resulta mala en la práctica, bajar a `qwen3.5:4b`.

Los modelos que ya están descargados no sirven: `phi3` no admite herramientas en Ollama, y `llama3.2` (3B) sí las admite pero acierta muy poco en conversaciones de varios turnos (ver la tabla).

Para llamar a herramientas desde Python, usar la **librería oficial `ollama`** (versión 0.6.5), no la API compatible con OpenAI.

## Cómo se eligieron los candidatos

1. Se partió del catálogo de Ollama filtrado por la etiqueta `tools` (modelos con soporte de herramientas) ([ollama.com/search?c=tools](https://ollama.com/search?c=tools)).
2. Se descartaron los que no caben en 16 GB. En un Mac con chip M1 la memoria es compartida entre el procesador y la tarjeta gráfica, así que el modelo, la memoria de la conversación (el contexto) y el sistema operativo salen de los mismos 16 GB. En la práctica eso deja sitio para modelos de hasta unos 8–9 GB descargados. Quedan fuera, por ejemplo, `qwen4` (37 GB) ([ficha](https://ollama.com/library/qwen4)), `qwen3.8:27b` (18 GB) ([etiquetas](https://ollama.com/library/qwen3.8/tags)) y `gemma4:26b` (16–19 GB) ([ficha](https://ollama.com/library/gemma4)).
3. Entre los que caben, se compararon los resultados publicados en pruebas de llamada a herramientas y de idiomas.

### Sobre las pruebas (benchmarks) que se citan

- **BFCL** (Berkeley Function Calling Leaderboard): clasificación pública de la Universidad de Berkeley que mide si un modelo llama bien a funciones. Tiene una columna específica para **varios turnos** (multi-turn), que es lo que más se parece a nuestra entrevista. Versión 4, actualizada el 12 de abril de 2026 ([leaderboard](https://gorilla.cs.berkeley.edu/leaderboard.html), [datos](https://gorilla.cs.berkeley.edu/data_overall.csv)).
- **TAU2-Bench**: simula conversaciones de atención al cliente en las que el modelo tiene que usar herramientas a lo largo de varios turnos con un usuario. Es la prueba más parecida a nuestro caso.
- **MMMLU**: preguntas de conocimiento general traducidas a muchos idiomas; sirve como indicador grueso de calidad en idiomas distintos del inglés.

**Cuidado al comparar:** las cifras de Qwen y Gemma las publica cada fabricante con su propia configuración. Qwen, por ejemplo, dice que en TAU2-Bench excluye el dominio de aerolíneas ([ficha de Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)). Sirven para ordenar a grandes rasgos, no para decidir por un punto de diferencia. Ninguna de las dos familias aparece todavía en el CSV de BFCL.

## Candidatos

| Modelo en Ollama | Tamaño descargado (Q4_K_M) | Llamada a herramientas | Idiomas (MMMLU) | Fuente |
|---|---|---|---|---|
| **`qwen3.5:9b`** (Alibaba, Qwen) | 6.6 GB | BFCL-V4 66.1 · TAU2 79.1 | 81.2 | [ficha HF](https://huggingface.co/Qwen/Qwen3.5-9B), [etiquetas Ollama](https://ollama.com/library/qwen3.5/tags) |
| **`gemma4:12b`** (Google DeepMind) | 8.0 GB (7.2 GB en versión QAT) | TAU2 69.0 | 83.4 | [model card](https://gemma.ai/models/gemma-4/model-card/), [etiquetas Ollama](https://ollama.com/library/gemma4/tags) |
| **`qwen3.5:4b`** (Alibaba, Qwen) | 3.3 GB | BFCL-V4 50.3 · TAU2 79.9 | 76.1 | [ficha HF](https://huggingface.co/Qwen/Qwen3.5-9B), [etiquetas Ollama](https://ollama.com/library/qwen3.5/tags) |

Para comparar, los que ya están descargados y otros que se descartaron:

| Modelo | Por qué no | Fuente |
|---|---|---|
| `llama3.2` (3B, ya descargado) | Admite herramientas, pero en BFCL acierta 4.0 % en varios turnos (21.95 % global, puesto 98). Es el punto de partida, no la meta. | [BFCL](https://gorilla.cs.berkeley.edu/data_overall.csv); `ollama show` local: capacidades `completion, tools` |
| `phi3` (ya descargado) | No admite herramientas en Ollama. | `ollama show` local: capacidad solo `completion` |
| `gemma4:e4b` | Cabe (6.6 GB), pero TAU2 42.2: bastante peor que `gemma4:12b`, que ocupa casi lo mismo. | [model card](https://gemma.ai/models/gemma-4/model-card/) |
| `qwen3:8b` (generación anterior) | BFCL 42.57 % global y 41.75 % en varios turnos. Correcto, pero Qwen3.5 lo reemplaza. | [BFCL](https://gorilla.cs.berkeley.edu/data_overall.csv) |
| `ministral-3:8b` (Mistral) | Cabe (6.0 GB), soporta español y herramientas, pero no publica resultados de herramientas. Su generación anterior (Ministral-8B-2410) saca 0 % en varios turnos en BFCL. | [ficha Ollama](https://ollama.com/library/ministral-3), [ficha HF](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512), [BFCL](https://gorilla.cs.berkeley.edu/data_overall.csv) |
| `granite4:3b` (IBM) | Pequeño (2.1 GB) y con español, pero sin resultados publicados de herramientas para ese tamaño. | [ficha Ollama](https://ollama.com/library/granite4) |

### `qwen3.5:9b`: recomendado

**Ventajas**

- El mejor resultado en herramientas de los que caben: BFCL-V4 66.1 y TAU2 79.1.
- Buen nivel en idiomas (201 idiomas y dialectos; MMMLU 81.2, MMLU-ProX 76.3).
- 6.6 GB en Q4_K_M: deja margen en 16 GB para el contexto y para el resto de programas.
- Licencia Apache 2.0 y contexto de hasta 256 000 tokens (unidades de texto, aproximadamente partes de palabra).
- Es la etiqueta `latest` de `qwen3.5` en Ollama.

**Inconvenientes**

- **Piensa por defecto**: antes de responder escribe un razonamiento interno, lo que hace que cada respuesta tarde más. Para un chat hay que apagarlo con `think=False` en Ollama ([docs de thinking](https://docs.ollama.com/capabilities/thinking)). La ficha da parámetros recomendados para el modo sin razonamiento: `temperature=0.7`, `top_p=0.8`, `top_k=20`, `presence_penalty=1.5`.
- Las cifras de herramientas son del propio fabricante.
- Unas tres veces más lento por palabra que `llama3.2` (3B), porque tiene tres veces más parámetros. No se ha medido en este equipo (ver «Qué queda por comprobar»).

### `gemma4:12b`: alternativa

**Ventajas**

- Mejor MMMLU de los tres (83.4); entrenado en más de 140 idiomas.
- TAU2 69.0, muy por encima de los Gemma pequeños.
- Existe una versión QAT (cuantización entrenada para perder menos calidad al comprimir) de 7.2 GB.
- Licencia Apache 2.0.

**Inconvenientes**

- Más grande y más lento que `qwen3.5:9b` (12 000 millones de parámetros frente a 9 000 millones), con menos margen de memoria.
- Su TAU2 queda por debajo del de Qwen3.5 (aunque las configuraciones no son idénticas).
- No publica resultado en BFCL.

### `qwen3.5:4b`: opción rápida

**Ventajas**

- La mitad de tamaño (3.3 GB): bastante más rápido.
- TAU2 79.9, prácticamente igual que el 9B.

**Inconvenientes**

- En BFCL-V4 baja mucho (50.3 frente a 66.1) y en idiomas también (MMMLU 76.1). En una conversación larga con varias herramientas, eso se nota más en errores de parámetros.
- Tiene sentido solo si el 9B resulta demasiado lento.

## Cómo llamar a herramientas desde Python

Hay dos caminos:

| | Librería oficial `ollama` | API compatible con OpenAI (`openai` apuntando a `http://localhost:11434/v1/`) |
|---|---|---|
| Herramientas | Sí. Además acepta **funciones de Python directamente**: lee la firma y el docstring y genera el esquema JSON solo. | Sí, con esquemas JSON escritos a mano. **`tool_choice` no está soportado.** |
| Apagar el razonamiento (`think`) | Sí, parámetro `think=False`. | No hay parámetro equivalente documentado. |
| Tamaño del contexto (`num_ctx`) | Sí, en `options`. | No: hay que crear un modelo propio con un `Modelfile`. |
| Cambiar luego a un proveedor de pago | Habría que cambiar el cliente. | Solo cambia la URL y la clave. |

Fuentes: [tool calling](https://docs.ollama.com/capabilities/tool-calling), [compatibilidad OpenAI](https://docs.ollama.com/api/openai-compatibility), [FAQ](https://docs.ollama.com/faq), [ollama-python](https://github.com/ollama/ollama-python). Versión actual en PyPI: `ollama` 0.6.5 (requiere Python 3.8 o superior).

**Recomendación: librería oficial `ollama`.** El proyecto solo usa modelos locales, así que la portabilidad a OpenAI no compensa perder `think=False` y `num_ctx`, que son justo los dos ajustes que necesitamos.

Instalación con uv:

```bash
uv add ollama
ollama pull qwen3.5:9b
```

Ejemplo mínimo con el bucle de varios turnos que usará Sazi. El modelo decide cuándo llamar a `save_field`; nuestro código ejecuta la función, valida y devuelve el resultado al modelo como un mensaje con rol `tool`:

```python
from ollama import chat

solicitud: dict[str, str] = {}


def save_field(field: str, value: str) -> str:
    """Guarda un dato de la solicitud del candidato.

    Args:
        field: Nombre del campo, por ejemplo "full_name" o "has_license".
        value: Valor que dio el candidato.

    Returns:
        "ok" si se guardó, o el motivo por el que no es válido.
    """
    # Aquí irá la validación real de docs/diseno/campos-solicitud.md
    solicitud[field] = value
    return "ok"


herramientas = {"save_field": save_field}
mensajes = [
    {"role": "system", "content": "You are Sazi, Grupo Sazón's hiring assistant..."},
    {"role": "user", "content": "Hola, me llamo Mario López y sí tengo licencia"},
]

while True:
    respuesta = chat(
        model="qwen3.5:9b",
        messages=mensajes,
        tools=[save_field],  # la librería convierte la función en esquema
        think=False,  # sin razonamiento previo: respuestas más rápidas
        options={"num_ctx": 8192, "temperature": 0.7, "top_p": 0.8, "top_k": 20},
    )
    mensajes.append(respuesta.message)

    if not respuesta.message.tool_calls:
        break  # el modelo ya respondió al candidato

    # Puede pedir varias llamadas en un mismo turno (por ejemplo, nombre y licencia)
    for llamada in respuesta.message.tool_calls:
        funcion = herramientas[llamada.function.name]
        resultado = funcion(**llamada.function.arguments)
        mensajes.append(
            {"role": "tool", "tool_name": llamada.function.name, "content": resultado}
        )

print(respuesta.message.content)
print(solicitud)
```

Notas:

- **Varias llamadas por turno:** la documentación de Ollama advierte que quedarse solo con la primera llamada «solo se recomienda para modelos que devuelven una sola llamada». Como un candidato puede dar varios datos de golpe (regla de `flujo-conversacion.md`), hay que recorrer todas, como en el ejemplo.
- **Contexto:** Ollama usa por defecto un contexto de 4096 tokens ([FAQ](https://docs.ollama.com/faq)). Con el prompt de sistema de Sazi, las herramientas y diez turnos puede quedarse corto; conviene fijar `num_ctx` (8192 es un punto de partida razonable). Si falta memoria, `OLLAMA_KV_CACHE_TYPE=q8_0` reduce a la mitad la memoria del contexto con poca pérdida.
- **Tiempo de carga:** Ollama descarga el modelo de memoria tras 5 minutos sin uso; la primera respuesta después tarda más. Se puede ajustar con `keep_alive`.

## Qué queda por comprobar

Esto no se midió porque el ticket pedía no descargar modelos:

1. **Velocidad real en el M1 Pro.** Descargar `qwen3.5:9b` y probar con `ollama run qwen3.5:9b --verbose` (muestra los tokens por segundo). Si la respuesta tarda demasiado para un chat, probar `qwen3.5:4b`.
2. **Fiabilidad en nuestra conversación.** Las pruebas públicas no usan nuestras herramientas. Conviene pasar los diálogos de muestra de `flujo-conversacion.md` por el modelo elegido y por `gemma4:12b` y ver cuál llama bien a `save_field` en cada turno, incluido el cambio de inglés a español.
3. **Que `think=False` apaga del todo el razonamiento** en `qwen3.5`: se comprueba con `ollama show qwen3.5:9b` o en la respuesta (`message.thinking` debe venir vacío).
