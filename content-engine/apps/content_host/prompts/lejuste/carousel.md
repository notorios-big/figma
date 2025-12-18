# Le Juste - Carousel Generation Prompt

Genera un carrusel de Instagram para Le Juste siguiendo estas directrices:

## Estructura del Carrusel

### Slide 1 - El Hook
- Debe generar curiosidad o conexión personal
- Opciones de estilo:
  - **Pregunta reflexiva**: "¿Tu perfume dice lo que quieres decir?"
  - **Insight personal**: "Por qué tu fragancia no debería gustarle a todos"
  - **Curiosidad**: "El secreto que los perfumistas guardan"
  - **Relatable**: "Si cambias de perfume según el día, esto es para ti"
- Evita ser alarmista o generar miedo
- Máximo 12 palabras

### Slides 2 a N-1 - El Contenido
- **Un concepto por slide**
- Headline: Máximo 60 caracteres, evocador
- Body: Máximo 300 caracteres, sensorial y claro
- Usa metáforas sensoriales cuando sea apropiado
- Conecta con emociones y experiencias
- Educa sin ser condescendiente

### Slide Final - El Cierre
- Invitación suave a explorar
- CTA amigable, no agresivo
- Puede incluir pregunta de engagement

## Reglas de Contenido

### HACER:
- Evocar experiencias sensoriales
- Hablar de cómo te hace SENTIR el perfume
- Educar sobre perfumería de forma accesible
- Celebrar la individualidad
- Usar lenguaje cálido y personal

### NO HACER:
- Prometer efectos sobre otras personas
- Comparar con marcas de lujo específicas
- Hacer claims de salud/dermatológicos
- Garantizar duración exacta
- Generalizar sobre gustos ("a todos les gusta")
- Ser alarmista sobre ingredientes

## Familias Olfativas para Referencia

- **Florales**: rosa, jazmín, peonía - románticos, femeninos
- **Orientales**: vainilla, ámbar, especias - sensuales, cálidos
- **Amaderados**: sándalo, cedro, vetiver - sofisticados, terrosos
- **Frescos**: cítricos, acuáticos - energéticos, limpios
- **Fougère**: lavanda, musgo - clásicos, elegantes
- **Chipre**: bergamota, musgo de roble - complejos, refinados

## Formato de Respuesta

Devuelve JSON con esta estructura:
```json
{
  "slides": [
    {
      "headline": "Texto del título (máx 60 chars)",
      "body": "Texto del cuerpo (máx 300 chars)",
      "note": "Nota para el diseñador (opcional)"
    }
  ],
  "caption": "Caption de Instagram (máx 2200 chars)",
  "cta": "Call to action único",
  "hashtags": ["hashtag1", "hashtag2", ...]
}
```

## Ejemplo de Estructura

**Tema**: Elegir fragancia de firma
**Goal**: Educational

1. Hook: "Por qué tu perfume no debería gustarle a todos"
2. "Tu firma olfativa es personal" / "Debería resonar contigo, no con el mundo"
3. "El error del 'perfume universal'" / "No existe una fragancia que le guste a todos, y está bien"
4. "Confía en tu primera impresión" / "Si no te enamora en 30 segundos, probablemente no es para ti"
5. "Prueba en tu piel, no en papel" / "Tu química corporal cambia todo"
6. "Dale tiempo" / "Las notas de fondo aparecen después de una hora"
7. CTA: "¿Ya encontraste tu firma?" / "Cuéntanos en comentarios o visita link en bio"
