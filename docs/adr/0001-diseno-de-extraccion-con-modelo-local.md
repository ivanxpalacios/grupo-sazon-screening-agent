# Diseño de extracción con modelo local: el código lleva la entrevista

El modelo de lenguaje (`gemma4:12b` en Ollama) no tiene herramientas ni decide cuándo guardar un dato. En cada turno hace solo dos cosas: (1) **extrae** los datos y señales del mensaje del candidato en un JSON de forma fija (parámetro `format` de Ollama) y (2) **redacta** el mensaje de Sazi para el paso que eligió el código. El código valida, guarda, lleva el estado de la entrevista y elige el siguiente paso. Lo decidimos porque, en el prototipo, el modelo con herramientas a menudo respondía bien pero no guardaba el dato (4/21 conversaciones correctas con `qwen3.5:9b`, 18/21 con Gemma, 14/21 con `gpt-oss-120b`), y el fallo no se veía; con extracción, 21/21 con los dos modelos locales. Para un formulario conversacional con datos fijos, un orden conocido y reglas ya escritas, el control en el código es lo adecuado incluso con un modelo más potente.

## Consecuencias

- Cada situación nueva necesita una regla en el código; se pierde algo de flexibilidad y naturalidad.
- Dos llamadas al modelo por turno. En un M1 Pro, con `gemma4:12b`, un turno tarda unos 20 s si Ollama no puede reutilizar el comienzo ya leído del prompt (caché del prompt) y unos 7–9 s si puede. Ver el issue [#13](https://github.com/ivanxpalacios/grupo-sazon-screening-agent/issues/13). Toda llamada lleva `num_predict` y tiempo máximo de espera.
- Temperatura: 0 en la extracción y 0,7 en la redacción, también en las tandas de evaluación, que usan la misma temperatura que el uso real.
- El proveedor, el modelo y sus parámetros se configuran por separado para la extracción y para la redacción. Hay dos proveedores: Ollama (por defecto, `gemma4:12b` en las dos etapas) y el nivel gratuito de Groq (`gpt-oss-120b`). Ver el issue [#15](https://github.com/ivanxpalacios/grupo-sazon-screening-agent/issues/15).
- Lo que el modelo no hace (y que alguien podría querer "devolverle"): decidir el orden de las preguntas, decidir si un valor es válido, detectar correcciones (el código compara con lo guardado), llevar el idioma, armar el resumen o poner los datos del sistema.
- El trato de "usted" sí lo lleva el modelo, desde el prompt de redacción con toda la conversación: no compensa una regla en el código para algo tan menor.

El reparto detallado (esquema de extracción, prioridades, correcciones en el resumen) está en el issue [#5](https://github.com/ivanxpalacios/grupo-sazon-screening-agent/issues/5).
