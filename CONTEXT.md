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

**Confirmación pendiente**:
Algo que Sazi preguntó si es correcto y espera un sí o un no: la zona interpretada, el "no" a la licencia, la salida voluntaria o el resumen.

**Resumen**:
La lista de todos los datos que Sazi muestra al final para que el candidato los confirme o los corrija.

**Corrección**:
Un dato que el candidato vuelve a dar con un valor distinto del que ya había dado; sustituye al anterior.

### Solicitud

**Solicitud**:
El registro con los datos del candidato que se crea solo cuando confirma el resumen.
_Avoid_: aplicación, perfil

**Zona**:
La alcaldía de la lista de la vacante en la que vive el candidato, interpretada a partir de lo que escribió.
_Avoid_: ubicación, dirección

**Fuera de la zona de servicio**:
Zona de un candidato que vive en un lugar que no está en la lista de la vacante. No cambia la entrevista.
_Avoid_: otra, other

**Opción cerrada**:
Un dato que se responde eligiendo exactamente una de unas opciones fijas: disponibilidad, turno y cuándo puede empezar.
