# Cathy Pearl — Designing Voice User Interfaces

**Autor:** Cathy Pearl, diseñadora de interfaces de voz (trabajó en sistemas telefónicos automáticos y en asistentes de voz). Libro publicado por O'Reilly (2016), con el subtítulo *Principles of Conversational Experiences*.
**Enlace general:** https://www.oreilly.com/library/view/designing-voice-user/9781491955406/

En estas notas, **VUI** (*voice user interface*) significa interfaz de voz: un sistema con el que el usuario interactúa hablando.

## Temas

1. [Flujo: el mapa de todos los caminos de la conversación](#1-flujo-el-mapa-de-todos-los-caminos-de-la-conversación)
2. [Toma de turnos: comando y control frente a conversacional](#2-toma-de-turnos-comando-y-control-frente-a-conversacional)
3. [Marcadores conversacionales: decir dónde está el usuario y que se le entiende](#3-marcadores-conversacionales-decir-dónde-está-el-usuario-y-que-se-le-entiende)
4. [Confirmaciones: cómo demostrar que el sistema entendió](#4-confirmaciones-cómo-demostrar-que-el-sistema-entendió)
5. [Manejo de errores: cuando no se detecta voz](#5-manejo-de-errores-cuando-no-se-detecta-voz)

---

## 1. Flujo: el mapa de todos los caminos de la conversación

> **Fuente:** [Libro, capítulo 2 "Basic Voice User Interface Design Principles" — Flow](https://www.oreilly.com/library/view/designing-voice-user/9781491955406/)

### Idea central

Un **flujo** es un diagrama que muestra **todos los caminos posibles** a través de la VUI. Conviene bocetarlo pronto.

- Debe incluir **todas las ramas** por las que puede ir el usuario.
- En **cada turno** de la conversación, el flujo enumera las distintas formas en que el usuario puede pasar al siguiente estado. Esto vale tanto para estados simples, que solo admiten respuestas del tipo "sí" o "no", como para otros más complejos.
- **No hace falta listar cada frase** que alguien puede decir, pero sí **agruparlas** de forma adecuada (por ejemplo, todas las maneras de pedir un vuelo van en la rama "flight").

---

## 2. Toma de turnos: comando y control frente a conversacional

> **Fuente:** [Libro, capítulo 2 "Basic Voice User Interface Design Principles" — Command-and-Control Versus Conversational](https://www.oreilly.com/library/view/designing-voice-user/9781491955406/)

### Idea central

Hay dos formas de que el usuario sepa cuándo le toca hablar.

### Comando y control

El usuario tiene que hacer **algo explícito para indicar que va a hablar** (por ejemplo, pulsar un botón o decir una palabra de activación).

1. El sistema responde con **audio no verbal** (el sonido "bonk") o con **señales visuales** (una línea ondulada, puntos animados, una luz en el dispositivo). Así el usuario sabe que el sistema escucha y puede hablar.
2. Cuando el sistema decide que el usuario **terminó de hablar**, lo indica de alguna forma, a menudo con otro sonido no verbal (el sonido ascendente de Siri), y responde.

Detectar cuándo el usuario dejó de hablar se llama **detección de fin de habla** (*endpoint detection*).

### Conversacional

Cuando va a haber un **intercambio largo** entre el usuario y la VUI, obligarle a indicar cada vez que va a hablar **no es necesario** y puede resultar **pesado y poco natural**. En su lugar se usan **técnicas naturales de toma de turnos**, como **hacer una pregunta**: la pregunta deja claro que ahora le toca al usuario.

---

## 3. Confirmaciones: cómo demostrar que el sistema entendió

> **Fuente:** [Libro, capítulo 2 "Basic Voice User Interface Design Principles" — Confirmations](https://www.oreilly.com/library/view/designing-voice-user/9781491955406/)

### Idea central

Cuando el audio es la **vía principal de retroalimentación**, hay que diseñar las confirmaciones con cuidado. Una forma de hacerlo es con **umbrales de confianza**.

El **umbral de confianza** es la forma en que el motor de reconocimiento de voz indica **qué tan bien cree que ha reconocido** lo que dijo el usuario.

Hay muchas formas de confirmar información; aquí solo se recogen dos.

### Método 1: confianza en tres niveles

| Confianza del reconocimiento | Qué hace el sistema |
|---|---|
| **Alta** (más del 80 %) | **Confirma de forma implícita** y sigue adelante. |
| **Media** (entre 45 y 79 %) | **Confirma de forma explícita**: pregunta si entendió bien. |
| **Baja** (menos del 45 %) | **Rechaza** la respuesta y vuelve a preguntar. |

Los porcentajes son un ejemplo. Confirmar de forma explícita es **especialmente importante cuando el coste de un reconocimiento erróneo es alto**.

> **Usuario:** Compra más papel de cocina.
>
> **VUI** [más del 80 %, confirmación implícita]: De acuerdo, pido más papel de cocina…
>
> **VUI** [entre 45 y 79 %, confirmación explícita]: Me pareció entender que quieres pedir más papel de cocina. ¿Es correcto?
>
> **VUI** [menos del 45 %]: Perdona, no te entendí. ¿Qué quieres comprar?

### Método 2: solo confirmación implícita

El sistema confirma **sin pedir al usuario que haga nada**: responde directamente e incluye en la respuesta **una parte de la pregunta original**, para que el usuario sepa que se le entendió.

> **Usuario:** ¿Cuál es la montaña más alta del mundo?
>
> **VUI:** La montaña más alta del mundo es el Everest.

---

## 5. Manejo de errores: cuando no se detecta voz

> **Fuente:** [Libro, capítulo 2 "Basic Voice User Interface Design Principles" — Error Handling](https://www.oreilly.com/library/view/designing-voice-user/9781491955406/)

### Idea central

Los motores de reconocimiento de voz tienen un **modo de escucha** en el que intentan captar la voz. Si se espera que el usuario hable y no se detecta nada, devuelven una respuesta de **"sin voz"** (*no speech*). Un caso parecido es cuando **se detecta voz pero no se reconoce nada**.

### Dos formas de tratar el "sin voz"

1. **Señalarlo de forma explícita:**
   > Perdona, no te he oído. ¿Cuál es tu número de cuenta?
2. **No hacer nada.**

### Cuándo señalarlo de forma explícita

Entre otras condiciones, deben cumplirse estas:

- El sistema es **solo de audio** (por ejemplo, un sistema telefónico automático o IVR, *interactive voice response*).
- El usuario **no tiene otra forma de responder** (por ejemplo, tocar botones en el móvil).
