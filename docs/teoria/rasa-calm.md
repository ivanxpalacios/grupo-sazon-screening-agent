# Rasa — CALM: Conversational AI with Language Models

**Autor:** Rasa, empresa que desarrolla un framework para construir asistentes conversacionales. **CALM** es su enfoque actual: un modelo de lenguaje interpreta lo que dice el usuario y la lógica de negocio se define aparte, en flujos.
**Enlace general:** https://rasa.com/docs/learn/concepts/dialogue-management

## Temas

1. [Anatomía de un flujo: los pasos con los que se construye la lógica de la conversación](#1-anatomía-de-un-flujo-los-pasos-con-los-que-se-construye-la-lógica-de-la-conversación)

---

## 1. Anatomía de un flujo: los pasos con los que se construye la lógica de la conversación

> **Fuente:** [Learn — Dialogue Management — Anatomy of a flow](https://rasa.com/docs/learn/concepts/dialogue-management#anatomy-of-a-flow)

### Idea central

Un **flujo** (*flow*) es una **secuencia estructurada de pasos** que guía la conversación hasta completar una **tarea o proceso concreto**.

- Los flujos definen **qué debe pasar en cada etapa** de la interacción. A esto se le llama **lógica de negocio**.
- Cada **paso** decide cómo responde el asistente, cómo recoge información o cómo pasa a la siguiente parte de la conversación.

### Tipos de paso

Un flujo tiene **uno o más pasos**, que son las piezas con las que se construye la lógica de la conversación:

| Paso | Qué hace | Ejemplo |
|---|---|---|
| **Action** (acción) | Ejecuta una tarea. | Enviar una respuesta o llamar a una API. |
| **Collect** (recoger) | Recoge un dato útil que da el usuario y lo guarda en una variable, que en Rasa se llama **slot** (casilla). | — |
| **Set Slots** (asignar slots) | Asigna un valor a un slot **directamente**, sin preguntar al usuario. | — |
| **Link** (enlazar) | Conecta un flujo con otro **cuando el primero termina**. | Llevar al usuario a una encuesta de satisfacción (CSAT) tras completar un flujo con éxito. |
| **Call** (llamar) | Llama a otro flujo **en mitad de la conversación** y **vuelve** al flujo original cuando termina. | Lanzar la autenticación del usuario. |
| **Conditions** (condiciones) | Crea **ramas** en la lógica según el perfil del cliente, la información recogida, el canal y más. | — |

La diferencia entre **Link** y **Call** está en el regreso: con Link el flujo original ya terminó y se pasa a otro; con Call el flujo original queda en pausa y se retoma después.

---

## Cómo aplica a nuestro agente

*Notas propias, no forman parte del recurso.*

- **Flujo como lógica de negocio:** la entrevista se puede describir como un flujo cuya tarea es "obtener la información necesaria para evaluar al candidato". Separar esa lógica (qué preguntar y en qué orden) de cómo se redacta cada pregunta permite que el modelo de lenguaje converse con naturalidad sin saltarse partes obligatorias de la entrevista. Encaja con el flujo de Cathy Pearl (tema 1 de su archivo): allí es el mapa de caminos, aquí son los pasos que lo ejecutan.
- **Collect y slots:** cada dato que el reclutador necesita en la evaluación (experiencia, disponibilidad, pretensiones, etc.) es un slot que la entrevista debe llenar. La lista de slots es, en la práctica, la plantilla de la evaluación que lee el reclutador.
- **Set Slots:** los datos que ya conocemos sin preguntar (el puesto al que se postula, el canal o lo que venga del CV) se asignan directamente, para no hacer al candidato preguntas cuya respuesta ya tenemos.
- **Call:** sirve para los desvíos que vuelven a la entrevista, por ejemplo cuando el candidato pregunta por el sueldo o las condiciones del puesto: se responde y se retoma la pregunta donde se quedó.
- **Link:** sirve para lo que pasa al terminar la entrevista, como el cierre con el candidato, una encuesta sobre su experiencia o generar la evaluación para el reclutador.
- **Conditions:** permiten adaptar la entrevista según el puesto o las respuestas; por ejemplo, profundizar en la experiencia solo si el candidato dice tenerla, o cortar pronto si no cumple un requisito eliminatorio.
- **Action:** las llamadas a sistemas externos (guardar la evaluación, consultar vacantes) son pasos de acción dentro del flujo.
