# Flujo de la conversación: evaluación de repartidores

Mapa de las etapas de la conversación entre el agente y el candidato: en qué orden van y qué ramas tiene cada una. Cubre la **versión 1**: chat web, una vacante concreta de repartidor de Grupo Sazón (México), en inglés y en español.

El candidato llega desde la página de la vacante: al pulsar **Apply now** se abre el chat con el agente, que ya sabe a qué vacante se postula.

## Mapa

```mermaid
flowchart TD
    START([Start]) --> GREET["1 · Greeting<br/>agent intro · position name · est. minutes"]
    GREET --> NAME["2 · Full name"]

    NAME --> LIC{"3 · Driver's license?"}
    LIC -- Yes --> ZONE
    LIC -- No --> LICCONF{"Confirm: no valid license?"}
    LICCONF -- "Corrects to Yes" --> ZONE
    LICCONF -- "Confirms No" --> ENDKO(["Polite close: license required<br/>NOTHING SAVED"])

    ZONE["4 · Colonia and city"] --> ZINT{"Look up zone<br/>in postal catalog"}
    ZINT -- "Not found / several alcaldías" --> ZCP["Ask postal code<br/>(or alcaldía)"]
    ZCP --> ZINT
    ZINT -- "One alcaldía / out of service area" --> ZCONF{"Confirm zone?"}
    ZCONF -- No --> ZONE
    ZCONF -- Yes --> AVAIL

    AVAIL["5 · Availability (pick one)<br/>full-time / part-time / weekends only"] --> SCHED["6 · Preferred schedule (pick one)<br/>morning / afternoon / evening / flexible"]
    SCHED --> EXP{"7 · Prior delivery experience?<br/>if yes: how many years and where"}
    EXP -- "Yes, missing details" --> EXPD["Ask only what's missing"]
    EXP -- "No / Yes, complete" --> START_DATE
    EXPD --> START_DATE

    START_DATE["8 · Start date (open question)<br/>code computes the date · implicit confirmation"] --> SUMMARY

    SUMMARY{"9 · Summary: all correct?"}
    SUMMARY -- "Corrects a field" --> FIX["Update field<br/>(license → No ⇒ go to license confirm)"]
    SUMMARY -- "No, without saying what" --> WHAT["Ask which detail to change"]
    WHAT --> FIX
    FIX --> SUMMARY
    SUMMARY -- Confirms --> CREATE[["10 · Create application (structured JSON)"]]
    CREATE --> CLOSE(["Same closing for everyone:<br/>application sent, a recruiter will contact you"])
```

### Notas sobre las etapas

- **1 · Saludo:** presenta al agente, agradece el interés en la vacante (por su nombre), explica que hará unas preguntas para crear la solicitud y dice cuántos minutos dura. El texto exacto está en [personalidad-agente.md](personalidad-agente.md#6-mensajes-fijos). Pasa directamente a pedir el nombre.
- **2 · Nombre completo:** el saludo ya termina pidiendo el nombre completo. Si el candidato da una sola palabra, el agente la guarda como nombre de pila y pide el apellido (qué cuenta como nombre válido está en [campos-solicitud.md](campos-solicitud.md#nombre-completo)). Preguntas de referencia, para cuando hay que volver a pedirlas:
  - nombre completo: "What's your full name?" / "¿Cuál es tu nombre completo?"
  - apellido: "What's your last name?" / "¿Cuál es tu apellido?"
- **3 · Licencia de conducir:** es la **única pregunta eliminatoria**. Antes de cerrar por un "No", el agente lo confirma, porque esa salida no tiene vuelta atrás.
- **4 · Colonia y ciudad:** el agente pregunta en qué colonia y ciudad vive el candidato. La alcaldía no la deduce el modelo: se busca en el catálogo de códigos postales de Correos de México, que da la alcaldía de cada colonia y de cada código postal. El resultado es una zona de servicio de la lista de la vacante, o fuera de la zona de servicio si no coincide con ninguna (la lista y las reglas de búsqueda están en [campos-solicitud.md](campos-solicitud.md#zona)).
  - Si el candidato solo dice la ciudad ("CDMX"), el agente pregunta la colonia.
  - Si la colonia no está en el catálogo (un punto de referencia como "near Viveros", un error de escritura) o su nombre existe en varias alcaldías, el agente pide el código postal y, si el candidato no se lo sabe, la alcaldía. No hay límite de intentos.
  - Si dice una ciudad o un municipio fuera de la Ciudad de México, queda como fuera de la zona de servicio sin preguntar más.
  - Después confirma con el candidato el lugar que encontró, también cuando queda fuera de la zona de servicio. Estar fuera de las zonas de servicio **no** cambia la conversación: la entrevista sigue igual.
- **5 y 6 · Disponibilidad y turno:** el agente dice las opciones dentro de la pregunta, aunque el chat las muestre también como [botones de respuesta rápida](#botones-de-respuesta-rápida). Se elige una sola; una respuesta distinta o una combinación no es válida, así que el agente aclara las opciones y pide elegir. En el turno, quien prefiera varios elige "flexible".
- **7 · Experiencia previa:** cuenta cualquier trabajo de reparto o de chofer, con o sin aplicación. La pregunta habla solo de reparto (delivery), pero si el candidato menciona trabajo de chofer, también cuenta. El agente pregunta en un solo mensaje si tiene experiencia de reparto, cuántos años y dónde; si el candidato dice que sí sin todos los detalles, pregunta solo lo que falte.
- **8 · Cuándo puede empezar:** pregunta abierta, sin opciones. El código calcula una fecha concreta a partir de la respuesta ("next Monday", "a fin de mes", "en enero") y Sazi la repite al pasar al resumen (confirmación implícita), sin esperar un sí. Si la respuesta no tiene forma de fecha ("cuando me desocupe"), es un día ya pasado, es solo el mes en curso ("en enero" en enero) o está a más de un año, repregunta. Las reglas del cálculo están en [campos-solicitud.md](campos-solicitud.md#cuándo-puede-empezar).
- **Qué se confirma:** la zona se confirma con una pregunta, porque el agente la **interpreta** y un error cambia la zona de servicio. La fecha de inicio también se interpreta, pero se confirma de forma implícita: Sazi la repite y sigue. Las demás respuestas se aceptan sin preguntar, y el resumen final (etapa 9) hace de red de seguridad.
- **9 · Resumen:** si el candidato dice que algo está mal sin decir qué (un "no" o el botón "I need to change something"), Sazi pregunta qué dato quiere cambiar ("Which detail would you like to change?" / "¿Qué dato quieres cambiar?") y, con la respuesta, actualiza el dato y vuelve a mostrar el resumen.
- **10 · Crear solicitud:** es la **única salida que guarda datos**. Solo se guarda lo que dijo el candidato. Las etiquetas y el ranking no se calculan en la conversación.
- **Cierre:** todos los candidatos que llegan al final reciben el mismo mensaje. El candidato nunca ve ninguna evaluación.

## Reglas que valen en cualquier etapa

| Situación | Qué hace el agente |
|---|---|
| El candidato escribe en español | El saludo es en inglés; si el candidato escribe en español, el agente cambia a español. Después sigue el idioma del último mensaje del candidato en el que el idioma esté claro, en los dos sentidos. Un mensaje sin palabras que muestren el idioma (un nombre suelto, un lugar, un número, "ok") no lo cambia. Si el modelo no encuentra ninguna palabra que muestre el idioma, el mensaje cuenta como sin idioma claro aunque el modelo diga un idioma. |
| La respuesta no es válida o no se entiende | Vuelve a preguntar, reformulando la pregunta, hasta obtener una respuesta válida. No hay límite de intentos. Qué cuenta como válido en cada dato está en [campos-solicitud.md](campos-solicitud.md). |
| El candidato da varios datos de una vez | Los guarda todos y solo pregunta lo que falta, siguiendo el orden del mapa. |
| El candidato pregunta algo ajeno a la entrevista (versión 1) | Aclara que no tiene esa información y vuelve a la pregunta pendiente. |
| El candidato corrige un dato | Lo actualiza y vuelve a la pregunta en la que estaba. Corregir la licencia a "No" lleva a la confirmación de la etapa 3. |
| El candidato dice "stop" o "ya no quiero" | Le pregunta si de verdad quiere salir. Si lo confirma, cierra **sin guardar nada**. |
| El candidato cierra la pestaña | No se guarda nada. |

## Botones de respuesta rápida

En el chat web, bajo algunas preguntas de Sazi aparecen botones que el candidato puede pulsar en lugar de escribir. Son un atajo: no cambian el flujo ni lo que Sazi dice.

- **Dónde hay botones:** solo en las preguntas con un conjunto fijo y corto de respuestas: la licencia, la disponibilidad, el turno y las cuatro confirmaciones pendientes (la zona, el "no" a la licencia, la salida voluntaria y el resumen). El nombre, la colonia, la experiencia y la fecha de inicio van sin botones.
- **Qué botones:** son fijos para cada paso pendiente y los define el código; el modelo nunca los escribe. Los textos están en [personalidad-agente.md](personalidad-agente.md#textos-de-los-botones).
- **Idioma:** el de la conversación en ese momento. Pulsar un botón no cambia el idioma.
- **Escribir sigue siendo posible:** el campo de texto está siempre activo, así que valen las reglas de arriba (corregir un dato, una pregunta ajena, "stop", varios datos de una vez).
- **Qué recibe Sazi:** el texto visible del botón, como si el candidato lo hubiera escrito. Pasa por la extracción igual que cualquier otro mensaje.
- **En pantalla:** los botones se muestran solo bajo el último mensaje de Sazi y desaparecen en cuanto el candidato responde, pulsando o escribiendo. El botón pulsado aparece como un mensaje del candidato.
- **Sazi no depende de los botones:** sigue diciendo las opciones dentro de la pregunta, para que la conversación funcione igual sin ellos (en la línea de comandos, en los casos de desarrollo o si no llegan a mostrarse).

## Diálogos de muestra

Escritos con la voz de Sazi, definida en [personalidad-agente.md](personalidad-agente.md).

**A. Recorrido sin problemas, con la zona por código postal**

> **Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?
> **Candidate:** Mario López
> **Sazi:** Thanks, Mario. Do you have a valid driver's license?
> **Candidate:** yes
> **Sazi:** Got it. Which neighborhood (colonia) and city do you live in?
> **Candidate:** near Viveros
> **Sazi:** Thanks. What's your postal code? If you don't know it, which alcaldía do you live in?
> **Candidate:** 04100
> **Sazi:** Just to confirm: Del Carmen, Coyoacán?
> **Candidate:** yes
> … *(availability, schedule, experience)* …
> **Sazi:** From what day could you start?
> **Candidate:** next Monday
> **Sazi:** Got it, from Monday, December 21. Here's your summary: … Is everything correct?
> **Candidate:** yes
> **Sazi:** Thanks, Mario! Your application has been sent. A recruiter from Grupo Sazón will contact you.

**B. Cambio a español y salida por la licencia**

> **Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant… What's your full name?
> **Candidate:** Hola, soy Ana Ruiz
> **Sazi:** Gracias, Ana. ¿Tienes licencia de conducir vigente?
> **Candidate:** no
> **Sazi:** Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?
> **Candidate:** no, no tengo
> **Sazi:** Gracias por tu sinceridad, Ana. Para este puesto la licencia de conducir es obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!

**C. Pregunta ajena a la entrevista, zona mal interpretada y varios datos de una vez**

> **Sazi:** Which neighborhood (colonia) and city do you live in?
> **Candidate:** how much does it pay?
> **Sazi:** I don't have that information right now, but the recruiter will be able to answer that later. Going back to the previous question: which neighborhood (colonia) and city do you live in?
> **Candidate:** Roma
> **Sazi:** Just to confirm: Cuauhtémoc, Mexico City?
> **Candidate:** no, I mean Roma in Monterrey
> **Sazi:** Thanks for clarifying. Just to confirm: Monterrey?
> **Candidate:** yes. Also I can only work weekends, evenings
> **Sazi:** Very good: weekends, evening shift. Have you done delivery work before?
