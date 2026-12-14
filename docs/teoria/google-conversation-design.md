# Google — Conversation Design Guidelines

**Autor:** Google (guías de diseño para Google Assistant / Actions on Google)
**Enlace general:** https://developers.google.com/assistant/conversation-design?hl=es-419

## Temas

1. [El proceso de diseño de conversaciones: el mapa de toda la guía](#1-el-proceso-de-diseño-de-conversaciones-el-mapa-de-toda-la-guía)
2. [Personas: quién habla en la conversación](#2-personas-quién-habla-en-la-conversación)
3. [Recorridos del usuario: qué quiere lograr y en qué situación](#3-recorridos-del-usuario-qué-quiere-lograr-y-en-qué-situación)

---

## 1. El proceso de diseño de conversaciones: el mapa de toda la guía

> **Fuente:** [¿Cómo debo empezar? — Descripción general del proceso de diseño de conversaciones](https://developers.google.com/assistant/conversation-design/how-do-i-get-started?hl=es-419#a-continuacion-se-incluye-una-descripcion-general-del-proceso-de-diseno-de-conversaciones)

### Los pasos

1. **Centrarse en los usuarios** ([recopilar requisitos](https://developers.google.com/assistant/conversation-design/gather-requirements?hl=es-419)). Responde:
   - ¿Quiénes son tus usuarios?
   - ¿Cuáles son sus objetivos?
   - ¿Cuál es su contexto?
   - Teniendo en cuenta las **limitaciones técnicas**, el **nivel de esfuerzo** y el **cronograma**, ¿qué casos de uso puedes cubrir?
2. **Definir la otra mitad de la conversación.** ¿Quién será la voz de tu acción? En este punto puedes [crear una persona](https://developers.google.com/assistant/conversation-design/create-a-persona?hl=es-419) que represente tu marca y tu misión (ver tema 2).
3. **Diseño de alto nivel.** escribe diálogos de muestra y dibuja diagramas de los flujos de alto nivel.
4. **Probar e iterar.** En cuanto tengas algunos diálogos de muestra, empieza a probarlos e iterar.
5. **Diseño detallado.** Asegúrate de que el diseño cubre las muchas formas, menos frecuentes, en que una conversación puede desviarse de los caminos más comunes. Para ello tendrás que tratar los errores y otras situaciones poco frecuentes.

### Diagrama del proceso

<details>
<summary>Imagen original</summary>

![Diagrama de flujo del proceso de diseño de conversaciones](img/google-conversation-design-proceso.png)

</details>

---

## 2. Personas: quién habla en la conversación

> **Fuente:** [¿Qué es el diseño de conversaciones? — Persona del sistema y usuarios](https://developers.google.com/assistant/conversation-design/what-is-conversation-design?hl=es-419)

### Idea central

El diseñador de conversaciones trabaja en parte como un guionista: antes de escribir un diálogo hay que tener claro quiénes son los personajes. Para eso se usan las **personas**.

Una buena persona:

- es lo bastante **específica** como para evocar una voz y una personalidad únicas;
- es lo bastante **breve** como para recordarla con facilidad mientras escribes diálogos;
- permite responder con facilidad: *"¿Qué diría o haría esta persona en esta situación?"*

### Persona del sistema

Es el interlocutor que se crea como cara visible de la tecnología, es decir, aquello con lo que el usuario habla directamente.

Definir una persona del sistema clara es fundamental para que la experiencia sea coherente. Sin ella, cada diseñador sigue su propio estilo de conversación y el resultado se siente desarticulado.

### Usuario persona (arquetipo de usuario)

Es una descripción **específica pero breve** de un usuario individual. Conviene pensar en las personas concretas que esperas que usen el sistema y definir **dos o tres tipos distintos**. Estas personas ayudan a no diseñar solo para ti y tus propios objetivos.

**Ejemplo:**

> Amy, de 32 años, es desarrolladora de Android. Diseña y crea aplicaciones avanzadas para juegos. Es miembro de Women Who Code, vive en Austin y suele viajar por trabajo.

---

## 3. Recorridos del usuario: qué quiere lograr y en qué situación

> **Fuente:** [Recopilar requisitos — Crear perfiles de usuario y recorridos](https://developers.google.com/assistant/conversation-design/gather-requirements?hl=es-419#identify-your-users)

### Las tres preguntas

Un recorrido se arma respondiendo tres preguntas sobre el usuario persona:

| Pregunta | Qué describe |
|---|---|
| **¿Quién es el usuario?** | El usuario persona (ver tema 2). |
| **¿Cuáles son sus objetivos?** | Qué quiere conseguir. |
| **¿Cuál es su contexto?** | Dónde está, qué está haciendo y en qué situación se encuentra en ese momento. |

### Recorrido del usuario

Es la ruta que sigue el usuario para completar un **objetivo** en un **contexto** determinado.

### Recorridos críticos del usuario

Son los recorridos que:

1. ocurren **con mucha frecuencia**, o
2. son **de vital importancia** para el usuario.

Hay que describir cada momento relevante del recorrido e intentar que el usuario pueda completar al menos uno de estos recorridos **de principio a fin**. Enfocarse en ellos permite llegar a un público amplio (los frecuentes) o a uno muy comprometido (los importantes).

### Ejemplo completo

> **¿Quién es el usuario?**
> Anna, de 27 años, es diseñadora de UX y dibujante. Le apasiona crear experiencias de usuario atractivas que ayuden a las personas a resolver tareas de su vida.
>
> **¿Cuáles son sus objetivos?**
> Tiene un cronograma completo para Google I/O y no quiere perderse nada. Quiere aprender a diseñar experiencias con Actions on Google asistiendo a las charlas pertinentes, ver todas las demostraciones nuevas y llevarse algunos artículos promocionales.
>
> **¿Cuál es su contexto?**
> Está en Mountain View para Google I/O. Acaba de empezar el día, sale del hotel y va hacia el Shoreline Amphitheatre.

> **Ejemplo breve (la misma Amy del tema 2):**
> **Objetivo:** está planificando su viaje a Mountain View para Google I/O y quiere aprovecharlo al máximo.
> **Contexto:** está en su salón de té favorito; la reunión cercana no empieza hasta dentro de una hora.

---

## Cómo aplica a nuestro agente

*Notas propias, no forman parte del recurso.*

- **Proceso de diseño:** el orden sirve como plan de trabajo del agente: (1) confirmar que una entrevista conversacional aporta algo frente a un formulario; (2) definir candidatos, reclutadores y qué casos de uso cubrimos con el tiempo disponible; (3) definir al entrevistador; (4) escribir entrevistas de muestra en texto antes de pensar en la interfaz; (5) probarlas pronto con personas reales o simuladas; (6) cubrir la cola larga (respuestas evasivas, candidatos que preguntan por el sueldo, respuestas fuera de tema, abandonos a medias); (7) escalar a otros canales (por ejemplo, voz o WhatsApp) solo al final.
- **Persona del sistema:** hay que definir quién es el entrevistador: su tono (cercano o formal), cómo se presenta y qué nunca diría. Esto evita que cada etapa de la entrevista suene distinta.
- **Usuarios persona:** hay al menos dos tipos de usuario. Uno es el **candidato**, que habla con el agente. El otro es el **reclutador**, que lee la evaluación. Conviene tener dos o tres arquetipos de candidato; por ejemplo, alguien con mucha experiencia frente a alguien que busca su primer empleo.
- **Recorrido crítico:** el candidato completa la entrevista de principio a fin y el reclutador recibe una evaluación que puede usar.
