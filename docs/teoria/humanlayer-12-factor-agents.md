# HumanLayer — 12-Factor Agents

**Autor:** Dex Horthy (HumanLayer). Principios para construir aplicaciones con modelos de lenguaje (LLM) que sean fiables, inspirados en [12 Factor Apps](https://12factor.net/).
**Enlace general:** https://github.com/humanlayer/12-factor-agents

## Temas

1. [Del lenguaje natural a llamadas a herramientas (factor 1)](#1-del-lenguaje-natural-a-llamadas-a-herramientas-factor-1)
2. [Las herramientas son solo salidas estructuradas (factor 4)](#2-las-herramientas-son-solo-salidas-estructuradas-factor-4)

---

## 1. Del lenguaje natural a llamadas a herramientas (factor 1)

> **Fuente:** [Factor 1 — Natural Language to Tool Calls](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-01-natural-language-to-tool-calls.md)

### Idea central

Uno de los patrones más comunes al construir agentes es **convertir lenguaje natural en llamadas a herramientas estructuradas**. Es un patrón potente: permite construir agentes que razonan sobre una tarea y la ejecutan.

Aplicado de forma **atómica** (una frase, una llamada), el patrón es simplemente traducir una frase del usuario a un objeto estructurado que describe una llamada a una API.

### Ejemplo: de una frase a una llamada a la API de Stripe

La frase:

> can you create a payment link for $750 to Terri for sponsoring the february AI tinkerers meetup?
>
> *(¿puedes crear un enlace de pago de 750 $ para Terri por patrocinar el meetup de AI Tinkerers de febrero?)*

se traduce en un objeto que describe la llamada:

```json
{
  "function": {
    "name": "create_payment_link",
    "parameters": {
      "amount": 750,
      "customer": "cust_128934ddasf9",
      "product": "prod_8675309",
      "price": "prc_09874329fds",
      "quantity": 1,
      "memo": "Hey Jeff - see below for the payment link for the february ai tinkerers meetup"
    }
  }
}
```

- `name` dice **qué herramienta** llamar.
- `parameters` lleva **los datos** que la herramienta necesita, ya en el formato que espera.

### Después, el código determinista toma el control

El LLM solo decide el siguiente paso. A partir de ahí, **código determinista** (código normal, que siempre hace lo mismo con la misma entrada) recoge el objeto y actúa con él. El autor lo desarrolla en el factor 3.

```python
# El LLM recibe lenguaje natural y devuelve un objeto estructurado
nextStep = await llm.determineNextStep(
  """
  create a payment link for $750 to Jeff
  for sponsoring the february AI tinkerers meetup
  """
  )

# Se maneja la salida estructurada según su función
if nextStep.function == 'create_payment_link':
    stripe.paymentlinks.create(nextStep.parameters)
    return  # o lo que quieras hacer después
elif nextStep.function == 'something_else':
    # ... más casos
    pass
else:  # el modelo llamó a una herramienta que no conocemos
    # hacer otra cosa
    pass
```

Fíjate en las tres ramas:

1. **Herramienta conocida** → el código la ejecuta con los parámetros que dio el modelo.
2. **Otras herramientas conocidas** → un caso por cada una.
3. **Herramienta desconocida** → el modelo devolvió algo que el código no reconoce, y el código decide qué hacer en ese caso.

---

## 2. Las herramientas son solo salidas estructuradas (factor 4)

> **Fuente:** [Factor 4 — Tools are just structured outputs](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-04-tools-are-structured-outputs.md)

### Idea central

Las herramientas no tienen por qué ser complejas. En el fondo son solo **salida estructurada del LLM que dispara código determinista** (el mismo código del tema 1).

Dicho de otra forma: **el LLM nunca ejecuta nada.** Solo escribe un JSON que dice "quiero que se haga X con estos datos"; tu código lee ese JSON y decide qué hacer. Una **herramienta** (*tool*) es justo eso:

- un **JSON que pide algo**, escrito por el modelo;
- una **función tuya que lo hace**.

### Cómo se le pide al modelo ese JSON (en la API de Claude)

> **Nota:** esta parte no viene del texto de 12-Factor Agents, que no entra en proveedores concretos. Es un complemento sobre cómo se aplica la idea con la API de Claude.
>
> **Fuente:** documentación de Anthropic — [Tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview) y [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

| Mecanismo | Cuándo usarlo | Qué garantiza |
|---|---|---|
| **Herramientas nativas** (*tools*) | El modelo tiene que pedir una **acción** | Declaras cada herramienta con un **JSON Schema** (formato estándar para describir qué campos y tipos debe tener un JSON). El modelo está entrenado para devolver la acción como un bloque aparte, de tipo `tool_use`, separado del texto. |
| **`strict: true`** en cada herramienta | Siempre que uses herramientas | La API restringe lo que el modelo puede generar para que la entrada de la herramienta **cumpla el esquema**: campos obligatorios presentes, tipos correctos, valores dentro de un **enum** (lista de valores permitidos) y nada de campos extra. El JSON mal formado deja de ser un riesgo que tengas que vigilar. |
| **Salidas estructuradas** (`output_config.format`) | No es una acción sino un **dato**: quieres que toda la respuesta sea un JSON con forma fija | Le pasas el esquema a la API y te **garantiza que la respuesta lo cumple**. Con el SDK de Python puedes usar un modelo de **Pydantic** y `client.messages.parse()`, que te lo devuelve ya validado. |

Ejemplo del último caso: **extraer los campos de la solicitud de una conversación** es un dato, no una acción, así que encaja con las salidas estructuradas.
