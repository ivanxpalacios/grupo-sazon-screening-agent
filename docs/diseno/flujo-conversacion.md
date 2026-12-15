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

    ZONE["4 · City / zone"] --> ZINT["Interpret zone"]
    ZINT --> ZCONF{"Confirm interpreted zone?"}
    ZCONF -- No --> ZONE
    ZCONF -- Yes --> AVAIL

    AVAIL["5 · Availability<br/>full-time / part-time / weekends"] --> SCHED["6 · Preferred schedule<br/>morning / afternoon / evening / flexible"]
    SCHED --> EXP{"7 · Prior delivery experience?"}
    EXP -- Yes --> EXPD["Years + platforms"]
    EXP -- No --> START_DATE
    EXPD --> START_DATE

    START_DATE["8 · Start date"] --> DINT["Interpret date"]
    DINT --> DCONF{"Confirm interpreted date?"}
    DCONF -- No --> START_DATE
    DCONF -- Yes --> SUMMARY

    SUMMARY{"9 · Summary: all correct?"}
    SUMMARY -- "Corrects a field" --> FIX["Update field<br/>(license → No ⇒ go to license confirm)"]
    FIX --> SUMMARY
    SUMMARY -- Confirms --> CREATE[["10 · Create application (structured JSON)"]]
    CREATE --> CLOSE(["Same closing for everyone:<br/>application sent, a recruiter will contact you"])
```

### Notas sobre las etapas

- **1 · Saludo:** presenta al agente, agradece el interés en la vacante (por su nombre) y dice cuántos minutos dura la entrevista. Pasa directamente a pedir el nombre.
- **3 · Licencia de conducir:** es la **única pregunta eliminatoria**. Antes de cerrar por un "No", el agente lo confirma, porque esa salida no tiene vuelta atrás.
- **4 · Ciudad o zona:** el candidato responde con texto libre y el agente lo interpreta como una zona de servicio de la lista de la vacante, o como "otra" si no coincide con ninguna. Después confirma con el candidato que la zona interpretada es correcta. Estar fuera de las zonas de servicio **no** cambia la conversación: la entrevista sigue igual.
- **7 · Experiencia previa:** si la tiene, el agente pide años y plataformas en una sola pregunta y luego pregunta solo lo que falte.
- **8 · Fecha de inicio:** el agente convierte expresiones como "next Monday" en una fecha concreta y la confirma.
- **Qué se confirma:** solo las respuestas que el agente **interpreta** (zona y fecha). Las respuestas literales se aceptan sin preguntar, y el resumen final (etapa 9) hace de red de seguridad.
- **10 · Crear solicitud:** es la **única salida que guarda datos**. Solo se guarda lo que dijo el candidato. Las etiquetas y el ranking no se calculan en la conversación.
- **Cierre:** todos los candidatos que llegan al final reciben el mismo mensaje. El candidato nunca ve ninguna evaluación.

## Reglas que valen en cualquier etapa

| Situación | Qué hace el agente |
|---|---|
| El candidato escribe en español | El saludo es en inglés; si el candidato escribe en español, el agente cambia a español durante el resto de la conversación. |
| La respuesta no es válida o no se entiende | Vuelve a preguntar, reformulando la pregunta, hasta obtener una respuesta válida. No hay límite de intentos. |
| El candidato da varios datos de una vez | Los guarda todos y solo pregunta lo que falta, siguiendo el orden del mapa. |
| El candidato pregunta algo ajeno a la entrevista (versión 1) | Aclara que no tiene esa información y vuelve a la pregunta pendiente. |
| El candidato corrige un dato | Lo actualiza y vuelve a la pregunta en la que estaba. Corregir la licencia a "No" lleva a la confirmación de la etapa 3. |
| El candidato dice "stop" o "ya no quiero" | Le pregunta si de verdad quiere salir. Si lo confirma, cierra **sin guardar nada**. |
| El candidato cierra la pestaña | No se guarda nada. |

## Diálogos de muestra

El tono de estos diálogos todavía no es el definitivo. La personalidad del agente se diseñará en otra sesión.

**A. Recorrido sin problemas, con una fecha interpretada**

> **Agent:** Hi! I'm the Grupo Sazón hiring assistant. Thanks for your interest in the Delivery Driver position. This takes about 3 minutes. Let's start: what's your full name?
> **Candidate:** Mario López
> **Agent:** Thanks, Mario. Do you have a valid driver's license?
> **Candidate:** yes
> **Agent:** Great. Which city or area do you live in?
> **Candidate:** near Parque Hundido
> **Agent:** Got it: that's Benito Juárez, Mexico City. Is that right?
> **Candidate:** yes
> … *(availability, schedule, experience)* …
> **Agent:** When could you start?
> **Candidate:** next Monday
> **Agent:** That would be Monday, December 21. Is that right?
> **Candidate:** yep
> **Agent:** Here's your summary: … Is everything correct?
> **Candidate:** yes
> **Agent:** Your application has been sent. A recruiter will contact you.

**B. Cambio a español y salida por la licencia**

> **Agent:** Hi! I'm the Grupo Sazón hiring assistant… what's your full name?
> **Candidate:** Hola, soy Ana Ruiz
> **Agent:** ¡Gracias, Ana! ¿Tienes licencia de conducir vigente?
> **Candidate:** no
> **Agent:** Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?
> **Candidate:** no, no tengo
> **Agent:** Gracias por tu sinceridad, Ana. Para este puesto la licencia es obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!

**C. Pregunta ajena a la entrevista, zona mal interpretada y varios datos de una vez**

> **Agent:** Which city or area do you live in?
> **Candidate:** how much does it pay?
> **Agent:** I don't have that information, but the recruiter can tell you. Which city or area do you live in?
> **Candidate:** Roma
> **Agent:** Got it: Cuauhtémoc, Mexico City. Is that right?
> **Candidate:** no, I mean Roma in Monterrey
> **Agent:** Thanks for clarifying! So that's Monterrey. Is that right?
> **Candidate:** yes. Also I can only work weekends, evenings
> **Agent:** Noted: weekends, evening shift. Have you done delivery work before?
