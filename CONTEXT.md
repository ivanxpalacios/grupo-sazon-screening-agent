# Grupo Sazón: screening de repartidores

Primer filtro conversacional de candidatos a repartidor de Grupo Sazón: Sazi entrevista al candidato y, si llega al final, crea su solicitud.

## Language

### Entrevista

**Sazi**:
El asistente virtual de contratación de Grupo Sazón que conduce la entrevista.
_Avoid_: el bot, el agente (en textos para el candidato)

**Candidato**:
La persona que se postula a la vacante de repartidor y conversa con Sazi.
_Avoid_: usuario, aplicante

**Paso**:
Lo que Sazi hace a continuación en la entrevista: preguntar un dato, repreguntarlo, confirmar algo o cerrar.
_Avoid_: estado, turno (turno es un dato de la solicitud)

**Reconocimiento**:
La frase corta con la que Sazi responde a lo que dijo el candidato antes de la siguiente pregunta («Okay.», «Gracias, Ana.»). A veces no hay ninguno.
_Avoid_: acuse, confirmación (confirmar es preguntar si algo es correcto)

**Confirmación pendiente**:
Algo que Sazi preguntó si es correcto y espera un sí o un no: la zona interpretada, el "no" a la licencia, la salida voluntaria o el resumen.

**Botón de respuesta rápida**:
Un botón bajo la pregunta de Sazi que el candidato pulsa en lugar de escribir; envía su texto como si el candidato lo hubiera escrito.
_Avoid_: opción (una opción es uno de los valores de una opción cerrada), sugerencia

**Resumen**:
La lista de todos los datos que Sazi muestra al final para que el candidato los confirme o los corrija.

**Corrección**:
Un dato que el candidato vuelve a dar con un valor distinto del que ya había dado; sustituye al anterior.

### Solicitud

**Solicitud**:
El registro con los datos del candidato que se crea solo cuando confirma el resumen.
_Avoid_: aplicación, perfil

**Zona**:
La alcaldía de la lista de la vacante en la que vive el candidato, buscada en el catálogo de códigos postales a partir de la colonia, el código postal o la alcaldía que escribió.
_Avoid_: ubicación, dirección

**Fuera de la zona de servicio**:
Zona de un candidato que vive en un lugar que no está en la lista de la vacante. No cambia la entrevista.
_Avoid_: otra, other

**Opción cerrada**:
Un dato que se responde eligiendo exactamente una de unas opciones fijas: disponibilidad y turno.

**Fecha de inicio**:
El día a partir del cual el candidato puede empezar a trabajar. Se guarda como una fecha concreta, calculada desde el día en que el candidato responde la pregunta (no el día en que se crea la solicitud); "de inmediato" es ese mismo día.
_Avoid_: plazo, disponibilidad para empezar (disponibilidad es otro dato)

### Evaluación

**Caso de desarrollo**:
Una situación de prueba escrita a mano: qué responde el candidato en cada paso y cómo debe terminar la entrevista.
_Avoid_: test, escenario, guion

**Caso individual**:
Un caso de desarrollo que pone a prueba una sola situación, partiendo del recorrido sin problemas.

**Caso combinado**:
Un caso de desarrollo que junta varias situaciones, cada una de las cuales ya tiene su caso individual.

**Transcripción**:
El registro de una conversación ya hecha, sea de un caso o del chat: cada turno con el paso, los mensajes y lo que se extrajo, y qué modelos se usaron.

**Tanda**:
Una ejecución de varios casos de desarrollo, cada uno varias veces, que termina en un informe de aciertos.
