---
name: guardar-teoria
description: Guarda fragmentos de un recurso (guía, libro, artículo) como notas de teoría en docs/teoria, agrupadas por tema.
disable-model-invocation: true
---

# Guardar teoría

El usuario pega uno o varios fragmentos de un recurso que está leyendo, cada uno con su enlace. Tu trabajo es convertirlos en notas **fieles**, fáciles de releer, dentro de `docs/teoria/`. Hay un archivo por recurso y `docs/teoria/README.md` sirve de índice.

El ejemplo de referencia del formato y del estilo es [`docs/teoria/google-conversation-design.md`](../../../docs/teoria/google-conversation-design.md).

## Pasos

### 1. Identificar el recurso

Saca del enlace y del texto el título del recurso, su autor u organización, y la página o sección de cada fragmento. Si falta algún dato, o una frase parece una mala traducción, consulta el enlace (y su versión en el idioma original si hace falta).

**Listo cuando** cada fragmento tiene recurso, sección y enlace exacto.

### 2. Decidir si va en un archivo nuevo o en uno existente

Lee `docs/teoria/README.md` y los encabezados de los archivos que contiene. Un recurso es la obra completa: varias páginas de la misma guía o varios capítulos del mismo libro van al **mismo archivo**.

- Si el recurso ya existe, trabaja sobre ese archivo.
- Si no existe, crea `docs/teoria/<autor-u-organizacion>-<titulo-corto>.md` en kebab-case.

**Listo cuando** sabes en qué archivo va cada fragmento.

### 3. Agrupar en temas y ordenarlos

Un **tema** es un concepto, no una página. Junta los fragmentos que tratan el mismo concepto aunque vengan de páginas distintas. Si un fragmento amplía un tema que ya está en el archivo, intégralo en ese tema en lugar de abrir uno nuevo.

Ordena los temas para que cada uno se apoye en los anteriores: los conceptos que otros usan van primero (por ejemplo, "personas" antes que "recorridos del usuario", porque un recorrido parte de una persona). Cuando un ejemplo continúa en otro tema, dilo ("la misma Amy del tema 1").

**Listo cuando** todos los fragmentos están en un tema y el orden se puede justificar en una frase.

### 4. Redactar

Escribe en español, con libertad para corregir, resumir y compactar, siempre que el contenido siga siendo **fiel** al recurso:

- Corrige errores de traducción automática, de género y de concordancia.
- Compacta la prosa en listas cuando enumera criterios, y en tablas cuando son preguntas o conceptos paralelos.
- Resalta en negrita los términos clave y las condiciones.
- Conserva los ejemplos del recurso como citas (`>`), corrigiendo solo la redacción.
- Cuando un fragmento es ininteligible y el original no lo aclara, quítalo y anótalo para el informe del paso 7.

Todo lo que afirma la nota está en el recurso. Tus ideas van solo en la sección del paso 5.

**Listo cuando** cada idea de los fragmentos aparece en la nota o está anotada como eliminada.

### 5. Actualizar "Cómo aplica a nuestro agente"

Esta sección va al final del archivo, con la línea *Notas propias, no forman parte del recurso.* Conecta cada tema con el agente de evaluación de candidatos: el agente entrevista al candidato y el reclutador lee la evaluación. Añade viñetas para los temas nuevos y ajusta las existentes si el nuevo material las cambia.

**Listo cuando** cada tema del archivo tiene al menos una viñeta de aplicación o está claro que no aplica.

### 6. Actualizar los índices

- **El índice de temas del archivo**: numeración y enlaces al día.
- **`docs/teoria/README.md`**: una fila por recurso con su enlace, su tipo (guía web, libro, artículo académico...) y la lista de sus temas.

**Listo cuando** ambos índices coinciden con los encabezados del archivo.

### 7. Informar

Dile al usuario:

- en qué archivo quedó y si se creó o se integró en uno existente;
- los temas y el porqué del orden;
- las correcciones relevantes y lo que eliminaste, con el motivo;
- las dudas que debe comprobar él (por ejemplo, una traducción que no pudiste confirmar).

## Plantilla de un archivo de recurso

```markdown
# <Organización o autor> — <Título del recurso>

**Autor:** <autor u organización, con contexto breve>
**Enlace general:** <url de la obra>

## Temas

1. [<Tema 1>](#1-<ancla>)
2. [<Tema 2>](#2-<ancla>)

---

## 1. <Tema 1: nombre del concepto y una aclaración corta>

> **Fuente:** [<Página — Sección>](<url exacta con ancla>)

### Idea central
...

### <Subconcepto>
...

---

## Cómo aplica a nuestro agente

*Notas propias, no forman parte del recurso.*

- **<Concepto>:** <cómo se traduce al agente de evaluación de candidatos>.
```

Si un tema reúne fragmentos de varias páginas, pon una línea **Fuente** por página.
