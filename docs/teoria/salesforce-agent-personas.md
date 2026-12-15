# Salesforce — Agent Personas for Agentforce Guide

**Autor:** Salesforce (guía de diseño de personas para agentes de Agentforce, su plataforma de agentes de IA)
**Enlace general:** https://www.salesforce.com/agentforce/personas/

## Temas

1. [Por qué importa la persona: qué se gana al diseñarla](#1-por-qué-importa-la-persona-qué-se-gana-al-diseñarla)
2. [Principios para diseñar una persona: cómo empezar](#2-principios-para-diseñar-una-persona-cómo-empezar)
3. [Identidad: los rasgos de carácter que anclan la persona](#3-identidad-los-rasgos-de-carácter-que-anclan-la-persona)
4. [Personificación y nombre: cuánto carácter debe notarse](#4-personificación-y-nombre-cuánto-carácter-debe-notarse)
5. [Las 12 dimensiones: los ajustes concretos de la voz](#5-las-12-dimensiones-los-ajustes-concretos-de-la-voz)
6. [Completar el carácter y el vocabulario: valores, límites y listas de frases](#6-completar-el-carácter-y-el-vocabulario-valores-límites-y-listas-de-frases)

---

## 1. Por qué importa la persona: qué se gana al diseñarla

> **Fuente:** [Capítulo 1: Why Persona Matters — What You Get](https://www.salesforce.com/agentforce/personas/#1781714665315_h9c)

### Idea central

Que un agente suene **"natural"** puede significar algo muy distinto de una marca a otra.

### Beneficios de una persona bien diseñada

| Beneficio | Qué aporta |
|---|---|
| **Distinción de marca** | Los agentes ya son **puntos de contacto con la marca**. Ser fiel a la marca y distinguirse son ventajas en un mundo lleno de IA que suena genérica. |
| **Simpatía y confianza** | Los usuarios tienden a apreciar y confiar más en un agente cuando **suena natural y habla de forma coherente**. Eso mejora la adopción y la retención. |
| **Independencia del modelo** | Si la persona está **codificada** (escrita como especificación), se gana autonomía y flexibilidad frente a los modelos de lenguaje: **cuando cambia el modelo, el agente sigue sonando igual**. |
| **Documento revisable** | Los equipos de marca y legal reciben algo concreto que evaluar: un **documento de persona estructurado** que pueden corregir y aprobar. |
| **Preparado para ingeniería** | Los desarrolladores reciben una **especificación de diseño clara** que respeta los límites y las capacidades de la plataforma. |

---

## 2. Principios para diseñar una persona: cómo empezar

> **Fuente:** [Capítulo 1: Why Persona Matters — Designing a Persona](https://www.salesforce.com/agentforce/personas/#1781714665315_h9c)

Estos principios guían la configuración inicial, desde esbozar el contexto hasta involucrar a las partes interesadas.

| Principio | Qué implica |
|---|---|
| **Primero el contexto** | Antes de definir la identidad, esboza lo esencial del contexto: **quién es la empresa**, **a quién sirve el agente** (empleados, clientes, socios) y la **modalidad** (chat, correo, teléfono, multimodal). |
| **Involucrar a las partes interesadas** | Consulta a los equipos legal, de marca y de experiencia. Hazles preguntas basadas en este marco, **diseña con ellos la identidad** del agente y **revisa con ellos diálogos de muestra**. |
| **Empezar con poco** | Diseñar comportamiento generativo exige iterar. Empieza con un **conjunto pequeño de instrucciones con criterio propio**, pruébalo y amplíalo según haga falta. |
| **Tener una postura clara** | **Cuanto más específicas son las instrucciones, más coherente es la salida.** Una persona fiable necesita un punto de vista claro. |
| **Escribir instrucciones en positivo** | Demasiadas prohibiciones pueden **restar capacidad de acción** al agente. Intenta reformular las instrucciones en positivo y añade **solo las negativas imprescindibles**. |

---

## 3. Identidad: los rasgos de carácter que anclan la persona

> **Fuente:** [Capítulo 2: Persona Is a System, Not a One-Liner — Who Is Your Agent?](https://www.salesforce.com/agentforce/personas/#1781714713264_4t2)

### Idea central

Se empieza por la **identidad**: se ancla la persona con **entre tres y cinco rasgos de personalidad** que definen quién es el agente. Estos rasgos **dan forma y ponen límites a todo lo que viene después**.

### Ejemplos

| Agente | Rasgos de carácter | Por qué funcionan |
|---|---|---|
| **Luna** (atención al cliente de un resort de lujo) | Atenta, serena, cortés, resolutiva, discreta | Transmite un servicio exquisito: aplomo bajo presión, nunca se altera y siempre se anticipa. |
| **Y.T.** (gestión de pedidos de patinetas eléctricas de venta directa al consumidor) | Directa, apañada, impaciente, leal, espabilada | Da una voz irreverente: se salta las cortesías, resuelve y no finge calidez. |
| **Striker** (coach de ventas para software como servicio) | Decidido, analítico, proactivo, franco | Configura un copiloto que empuja, se apoya en datos, señala carencias y no espera a que se lo pidan. |
| **Bluebonnet** (captación de clientes potenciales para una inmobiliaria regional) | Curiosa, cálida, genuina | Crea un **calificador conversacional**: hace buenas preguntas **sin que parezca un interrogatorio**. |

---

## 4. Personificación y nombre: cuánto carácter debe notarse

> **Fuente:** [Capítulo 2: Persona Is a System, Not a One-Liner — Personification y Naming Your Agent](https://www.salesforce.com/agentforce/personas/#1781714713264_4t2)

### Personificación

Hay que decidir **cuánto carácter se nota** en el lenguaje del agente.

A veces el agente debe ser **deliberadamente soso**. Un agente transaccional de un cajero automático o de una máquina de billetes debe pasar desapercibido: se nota lo que hace, no cómo suena, porque usa un lenguaje **funcional y predecible**. Es un **"sistema que habla"**: la conversación es su capa de interacción, no una expresión de personalidad.

**El contexto manda.** Por ejemplo:

> Un agente de voz en un canal telefónico que atiende a personas frustradas. ¿Cómo afectaría una personalidad peculiar al ánimo de quien llama?

La personalidad se **sube o se baja a nivel de sistema**, y después se **ajusta el tono según la situación**; por ejemplo, dejar el humor cuando se gestiona una escalada.

### Nombre

Decide si el agente **realmente necesita un nombre**. Los nombres encajan con agentes personificados, pero pueden **distraer en agentes transaccionales**. Si lo tiene, hay tres opciones:

| Tipo de nombre | Ejemplo |
|---|---|
| Suena humano | "Alexa", "Claude" |
| Parece humano pero es claramente artificial | "Cortana" |
| Puramente descriptivo | "Agente de atención al cliente" |

---

## 5. Las 12 dimensiones: los ajustes concretos de la voz

> **Fuente:** [Capítulo 2: Persona Is a System, Not a One-Liner — 12 Dimensions](https://www.salesforce.com/agentforce/personas/#1781714713264_4t2)

Cada dimensión es un espectro sobre el que se sitúa al agente. Dos de ellas desarrollan lo visto en el tema 4: la **intensidad de la personalidad** es el grado de personificación, y el **humor** es lo que se ajusta según la situación.

| Dimensión | Qué define | Espectro |
|---|---|---|
| **Registro** | La dinámica de la relación entre el agente y el usuario | Subordinado · Par · Asesor · Coach |
| **Formalidad** | Cuán pulido y estructurado es el lenguaje | Formal · Profesional · Informal · Coloquial |
| **Calidez** | La temperatura interpersonal: cuán cercano y amable se siente | Fría · Neutra · Cálida · Luminosa · Radiante |
| **Intensidad de la personalidad** | Cuánto carácter se nota | Reservada · Moderada · Distintiva · Audaz |
| **Tono emocional** | La postura emocional y cómo maneja la certeza | Seco · Clínico · Neutro · Alentador · Entusiasta |
| **Nivel de empatía** | Cómo se manejan los sentimientos | Mínimo · Discreto · Moderado · Sintonizado |
| **Brevedad** | Longitud de las respuestas y densidad de información | Escueta · Concisa · Moderada · Extensa |
| **Humor** | El tipo de ingenio, si lo hay | Ninguno · Seco · Cálido · Juguetón |
| **Emojis** | Expresión visual | Ninguno · Funcionales · Expresivos |
| **Formato** | Estructura del texto | Texto plano · Selectivo · Abundante |
| **Puntuación** | Estilo de puntuación | Conservadora · Estándar · Expresiva |
| **Mayúsculas** | Convenciones de uso | Estándar · Informales |

---

## 6. Completar el carácter y el vocabulario: valores, límites y listas de frases

> **Fuente:** [Capítulo 2: Persona Is a System, Not a One-Liner — Rounding Out the Character and Vocabulary](https://www.salesforce.com/agentforce/personas/#1781714713264_4t2)

### Idea central

Son **listas opcionales** que dan orientación y ponen límites. Las dos primeras **complementan la identidad** (tema 3); las demás tratan del **vocabulario concreto y de los límites**.

### Complementos de la identidad

- **Valores:** lo que el agente cree; su visión del mundo y su motor. Cada valor es una **convicción que genera un comportamiento observable**.
  > Un agente con el valor "la calidad importa más que el precio" debería recomendar el producto adecuado, no el más barato.
- **Identidad negativa:** antipatrones de carácter. Cada enunciado describe **un tipo de personaje en el que nunca convertirse**, no una regla de comportamiento.
  > Un agente coach de ventas "no es un pesimista: ve los problemas como resolubles".

### Vocabulario y límites

- **Límites (guardrails):** que el agente sepa **qué no puede decir**.
  > "No des consejo médico."
- **Lista de frases prohibidas:** prohibir frases de forma explícita **se impone a los hábitos que el modelo trae de su entrenamiento**. Frases como "¡Buena pregunta!" o "Estaré encantado de ayudarte" delatan a un asistente genérico y **rompen el personaje**. Es la **restricción de comportamiento más fiable** que existe: aunque otros elementos de la persona se suavicen bajo presión, las prohibiciones tienden a mantenerse.
- **Libro de frases:** la **huella verbal** del agente: sus formas características de acusar recibo, reconducir, hacer transiciones y sus frases propias.
- **Léxico:** el vocabulario de la marca y del dominio que usa el agente, con una definición breve: nombres de marca, líneas de producto y otros términos comunes.

---

## Cómo aplica a nuestro agente

*Notas propias, no forman parte del recurso.*

- **Por qué importa la persona:** la **independencia del modelo** y el **documento revisable** son los dos beneficios más útiles aquí. Conviene escribir la persona como un documento propio (por ejemplo, en `docs/diseno/`), separado del prompt, para que Grupo Sazón pueda revisarlo y para que el agente suene igual aunque cambiemos de modelo. Completa la "persona del sistema" de la [guía de Google](google-conversation-design.md#2-personas-quién-habla-en-la-conversación) y la personalidad de [Erika Hall](erika-hall-conversational-design.md#2-personalidad-cómo-habla-y-se-comporta-el-producto): esta guía da la plantilla concreta para rellenarlas.
- **Primero el contexto:** el contexto ya está fijado en el [flujo de conversación](../diseno/flujo-conversacion.md): empresa, Grupo Sazón (cadena de restaurantes en México); usuario, candidatos a repartidor; modalidad, chat web, en inglés y en español. Las partes interesadas son el reclutador y quien lleve la marca del grupo; los diálogos de muestra del flujo son lo que conviene revisar con ellos.
- **Empezar con poco y en positivo:** primera versión con pocas instrucciones claras ("pregunta una cosa por turno", "confirma con una frase corta") y probarlas con las entrevistas de muestra antes de añadir más.
- **Identidad:** el ejemplo de **Bluebonnet** es el más cercano a nuestro caso: también es un calificador que hace preguntas "sin que parezca un interrogatorio". Rasgos candidatos: cercano, claro, respetuoso del tiempo del candidato, paciente. Está por decidir en la sesión de personalidad.
- **Personificación:** nuestro agente está entre el "sistema que habla" y el agente personificado: recoge siete datos fijos (casi un formulario), pero el candidato debe sentirse bien tratado porque representa a la marca como empleador. Una intensidad **moderada** parece razonable, bajándola si el candidato se frustra o no cumple un requisito (por ejemplo, sin licencia de conducir).
- **Nombre:** decidir si el agente lleva un nombre humano o uno descriptivo ("asistente de reclutamiento de Grupo Sazón"). Si tiene nombre humano, hay que dejar claro igualmente que es un agente automático (principio de veracidad de Erika Hall).
- **12 dimensiones:** sirven como lista de comprobación para la sesión de personalidad. Puntos a fijar: registro (¿par o asesor?), formalidad (¿tú o usted, en el español de México?), brevedad (concisa, por ser chat), emojis (¿ninguno o funcionales?), formato (texto plano o selectivo en un chat web).
- **Valores e identidad negativa:** posibles valores: "el tiempo del candidato importa" y "trato igual a todos los candidatos". Identidad negativa: "no es un burócrata", "no es un vendedor que promete el puesto".
- **Límites:** no prometer la contratación, no opinar sobre si el candidato será elegido, no dar información de sueldo o condiciones que no esté confirmada, no pedir datos que no estén en la lista de los siete.
- **Frases prohibidas, libro de frases y léxico:** como el agente habla en dos idiomas, cada lista debe existir en inglés y en español. El léxico incluye "Grupo Sazón", "repartidor" / "delivery driver" y los nombres de los turnos.
