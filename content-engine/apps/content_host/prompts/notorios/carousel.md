# Notorios - Carousel Generation Prompt

Genera un carrusel de Instagram para Notorios siguiendo estas directrices:

## Estructura del Carrusel

### Slide 1 - El Hook
- Debe captar atención en menos de 2 segundos
- Opciones de estilo:
  - **Contrarian**: "Todo lo que crees sobre [X] está mal"
  - **Curiosidad**: "Por qué el 90% de empresas fallan con [X]"
  - **Provocador**: "Deja de hacer [X] si quieres [Y]"
  - **Directo al dolor**: "[N] errores que están matando tu [X]"
- Máximo 10 palabras
- Sin clickbait vacío - debe cumplir lo que promete

### Slides 2 a N-1 - El Contenido
- **Un concepto por slide**
- Headline: Máximo 60 caracteres, impactante
- Body: Máximo 300 caracteres, explicación clara
- Incluye datos/números cuando sea posible
- Usa ejemplos concretos, no abstractos
- Mantén coherencia narrativa entre slides

### Slide Final - El Cierre
- Resume el valor entregado
- CTA claro y único
- No seas agresivo con la venta

## Reglas de Contenido

### HACER:
- Educar con información práctica
- Desafiar asunciones con evidencia
- Dar frameworks o pasos accionables
- Humanizar la tecnología
- Usar lenguaje conversacional profesional

### NO HACER:
- Prometer resultados específicos garantizados
- Usar superlativos absolutos ("el mejor", "único")
- Hacer claims sobre otras empresas
- Usar jerga técnica sin explicar
- Crear miedo innecesario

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

**Tema**: Automatización de procesos
**Goal**: Educational

1. Hook: "Gastaste en automatización y no viste ROI?"
2. "El problema no es la herramienta" / "Es elegir qué automatizar"
3. "Paso 1: Mapea tu proceso actual" / "No automatices lo que no entiendes"
4. "Paso 2: Identifica cuellos de botella" / "Ahí está el verdadero ahorro"
5. "Paso 3: Empieza pequeño" / "Un proceso bien automatizado > 10 a medias"
6. "El 80% del ROI viene del 20% de procesos" / "Enfoca tu energía"
7. CTA: "Agenda un diagnóstico gratuito" / "Te ayudamos a identificar qué automatizar primero"
