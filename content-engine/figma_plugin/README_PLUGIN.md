# Figma Carousel Generator Plugin

Plugin para generar carruseles de Instagram desde CarouselSpec JSON.

## Instalación

### Requisitos
- Figma Desktop (no funciona en web por restricciones de localhost)
- Node.js 18+
- Dev Mode habilitado en Figma

### Build

```bash
cd figma_plugin
npm install
npm run build
```

### Importar en Figma

1. Abre Figma Desktop
2. Menú → Plugins → Development → Import plugin from manifest...
3. Navega a `content-engine/figma_plugin/manifest.json`
4. El plugin aparecerá en Plugins → Development → Carousel Generator

## Uso

### Modo 1: Conectar a Servidor

1. Asegúrate de que el Figma Bridge está corriendo en `http://127.0.0.1:7337`
2. Abre el plugin
3. Selecciona la marca (Notorios/Le Juste)
4. Click "Fetch Latest Spec"
5. Verifica el preview
6. Click "Generate Carousel"

### Modo 2: Pegar JSON

1. Copia el contenido de un archivo `outputs/*.json`
2. Abre el plugin
3. Selecciona tab "Paste JSON"
4. Pega el JSON
5. Click "Parse JSON"
6. Click "Generate Carousel"

## Crear Template

El plugin busca un template para clonar. Hay dos opciones:

### Opción A: Template Local

1. Crea una página llamada `TEMPLATES` en tu archivo
2. Crea un Frame de 1080x1350 px
3. Nombra el frame `SlideTemplate`
4. Agrega capas de texto:
   - **txt_headline**: Texto para el título (Inter Bold 48px recomendado)
   - **txt_body**: Texto para el cuerpo (Inter Regular 24px recomendado)
   - **img_main** (opcional): Frame para imagen

Ejemplo de estructura:
```
SlideTemplate (Frame 1080x1350)
├── txt_headline (Text)
├── txt_body (Text)
└── img_main (Frame, opcional)
```

### Opción B: Componente Publicado

1. Crea el template como Componente
2. Publícalo a la librería de tu equipo
3. Copia el `component_key` desde la URL del componente
4. Inclúyelo en el CarouselSpec:
   ```json
   "template": {
     "component_key": "abc123...",
     ...
   }
   ```

### Recomendaciones de Diseño

- **Dimensiones**: 1080x1350 px (ratio 4:5 Instagram)
- **Safe margins**: 96px en todos los lados
- **Usa Auto Layout**: Para que el texto se adapte
- **Colores de fondo**: Oscuros funcionan mejor (#1a1a1a)
- **Tipografía**:
  - Headline: Inter Bold 48-64px
  - Body: Inter Regular 24-32px

## Troubleshooting

### "Fonts no cargan"

**Problema**: El texto aparece con font incorrecta.

**Solución**:
1. El plugin intenta cargar la font del template
2. Si falla, usa Inter como fallback
3. Asegúrate de que Inter está disponible
4. Para otras fonts, instálalas en tu sistema

### "Template bindings no encontrados"

**Problema**: `Node "txt_headline" not found`

**Solución**:
1. Verifica que los nombres de capas coincidan exactamente:
   - `txt_headline` (no `Headline`, no `txt-headline`)
   - `txt_body` (no `Body`, no `txt-body`)
2. Las capas deben ser de tipo Text
3. Deben estar dentro del frame/componente template

### "Fetch a localhost fallando"

**Problema**: No puede conectar al bridge server.

**Solución**:
1. Verifica que el bridge está corriendo:
   ```bash
   curl http://127.0.0.1:7337/health
   ```
2. Usa modo "Paste JSON" como alternativa
3. Verifica que Figma Desktop tiene permisos de red

### "CORS error"

**Problema**: Error de CORS al conectar.

**Solución**:
- El bridge server ya incluye CORS headers
- Asegúrate de usar `127.0.0.1` no `localhost`
- Verifica que el manifest incluye el dominio permitido

### "Plugin no aparece en Figma"

**Problema**: No se ve en el menú de plugins.

**Solución**:
1. Verifica el build: `npm run build`
2. Verifica que `dist/code.js` y `dist/ui.html` existen
3. Reimporta el manifest
4. Reinicia Figma Desktop

### "Network error al reportar status"

**Problema**: No puede enviar status al bridge.

**Solución**:
- Esto es normal si el bridge no está corriendo
- El carousel se genera igualmente
- Es solo para tracking, no afecta funcionalidad

## Desarrollo

### Watch mode

```bash
npm run watch
```

Esto recompila automáticamente cuando cambias archivos.

### Type checking

```bash
npm run typecheck
```

### Estructura del código

```
src/
├── code.ts    # Lógica del plugin (corre en sandbox de Figma)
└── ui.html    # UI del plugin (corre en iframe)
```

### Comunicación UI ↔ Code

```typescript
// Desde UI → Code
parent.postMessage({ pluginMessage: { type: 'generate-carousel', spec: {...} } }, '*');

// Desde Code → UI
figma.ui.postMessage({ type: 'complete', message: 'Done!' });
```

## API del Plugin

### Mensajes UI → Code

| Type | Params | Descripción |
|------|--------|-------------|
| `fetch-spec` | `url`, `brand` | Fetch spec del bridge |
| `parse-json` | `json` | Parsear JSON pegado |
| `generate-carousel` | `spec` | Generar carrusel |
| `get-editor-type` | - | Obtener tipo de editor |
| `cancel` | - | Cerrar plugin |

### Mensajes Code → UI

| Type | Params | Descripción |
|------|--------|-------------|
| `spec-loaded` | `spec` | Spec cargado exitosamente |
| `loading` | `message` | Mostrar estado de carga |
| `progress` | `current`, `total`, `message` | Progreso |
| `complete` | `message`, `nodeIds` | Completado |
| `error` | `message` | Error |
| `warning` | `message` | Advertencia |
| `log` | `message` | Entrada de log |

## Limitaciones

- Solo funciona en Figma Desktop (no web)
- No genera imágenes automáticamente (solo placeholder)
- Máximo 20 slides por carrusel
- Requiere fonts disponibles en el sistema
