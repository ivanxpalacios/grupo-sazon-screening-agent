# Grupo Sazón: agente de screening de candidatos

Construimos un agente conversacional de IA que hace el primer filtro (screening) de candidatos para Grupo Sazón, una cadena de restaurantes. La vacante es siempre la misma: repartidor (delivery driver). No hay otras vacantes ni otros clientes.

El agente recolecta, por conversación:

- nombre
- si tiene licencia de conducir
- ubicación
- disponibilidad
- turno de preferencia
- experiencia previa
- cuándo puede empezar

## Documentos

- [docs/diseno/flujo-conversacion.md](docs/diseno/flujo-conversacion.md): fuente de verdad de las etapas de la conversación, su orden y las ramificaciones. Léelo antes de diseñar o cambiar cualquier parte del flujo.
- [docs/diseno/personalidad-agente.md](docs/diseno/personalidad-agente.md): fuente de verdad de la personalidad del agente (Sazi): voz, tono, frases y mensajes fijos. Léelo antes de escribir cualquier texto que diga el agente o su prompt.
- [docs/diseno/campos-solicitud.md](docs/diseno/campos-solicitud.md): fuente de verdad de los datos de la solicitud: nombres en el JSON, valores permitidos y qué cuenta como respuesta válida. Léelo antes de cambiar qué se pregunta o cómo se guarda.

## Agent skills

### Issue tracker

Los issues viven en GitHub Issues de este repo (CLI `gh`). Ver `docs/agents/issue-tracker.md`.

### Domain docs

Un solo contexto: `CONTEXT.md` y `docs/adr/` en la raíz. Ver `docs/agents/domain.md`.
