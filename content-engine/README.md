# Figma Carousel Engine

Sistema local-first para generar carruseles virales de Instagram en Figma, diseñado para las marcas **Notorios** (servicios de IA) y **Le Juste** (perfumes/e-commerce).

## Arquitectura

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Content Host   │────▶│   MCP Servers    │────▶│  Figma Bridge   │
│  (CLI/Pipeline) │     │  (Brand/Comply)  │     │   (HTTP API)    │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                          │
                                                          ▼
                                                ┌─────────────────┐
                                                │  Figma Plugin   │
                                                │  (TypeScript)   │
                                                └─────────────────┘
```

## Características

- **Generación de CarouselSpec**: JSON estructurado con guion, copy, caption, CTA, hashtags
- **Validación de compliance**: Verificación de claims, tono y prohibiciones por marca
- **MCP Servers**: Arquitectura modular con servidores especializados
- **Plugin Figma**: Materializa carruseles como frames editables
- **Modo offline**: Opción de pegar JSON sin conexión a servidor

## Requisitos

- Python 3.11+
- Node.js 18+
- Figma Desktop (Dev Mode habilitado)

## Instalación

### 1. Clonar y configurar entorno Python

```bash
cd content-engine

# Crear entorno virtual
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# o: .venv\Scripts\activate  # Windows

# Instalar dependencias
pip install -e .
```

### 2. Configurar variables de entorno

```bash
cp .env.example .env
# Editar .env con tus API keys
```

### 3. Instalar plugin de Figma

```bash
cd figma_plugin
npm install
npm run build
```

En Figma Desktop:
1. Menú → Plugins → Development → Import plugin from manifest
2. Seleccionar `content-engine/figma_plugin/manifest.json`

## Uso

### 1. Levantar MCP Servers

Cada servidor corre en un puerto diferente:

```bash
# Terminal 1: Brand Server (7331)
python -m mcp_servers.brand_server.server --port 7331

# Terminal 2: Compliance Server (7332)
python -m mcp_servers.compliance_server.server --port 7332

# Terminal 3: Performance Server (7333)
python -m mcp_servers.performance_server.server --port 7333

# Terminal 4: Research Server (7334)
python -m mcp_servers.research_server.server --port 7334

# Terminal 5: Figma Bridge (7337)
python -m mcp_servers.figma_bridge_server.server --port 7337
```

O usa el script de conveniencia:

```bash
./scripts/start_servers.sh
```

### 2. Generar Carrusel

```bash
# Generar 3 variantes para Notorios
python -m apps.content_host.main generate \
  --brand notorios \
  --topic "Por qué la automatización falla en el 80% de empresas" \
  --goal viral \
  --n 3

# Ver lista de specs generados
python -m apps.content_host.main list --brand notorios

# Ver detalle de un spec
python -m apps.content_host.main show <spec-id>

# Publicar al bridge
python -m apps.content_host.main publish <spec-id>
```

### 3. Generar en Figma

1. Abre Figma Desktop
2. Crea o abre un archivo con una página "TEMPLATES"
3. Crea un componente "SlideTemplate" (ver sección Template)
4. Ejecuta el plugin: Plugins → Development → Carousel Generator
5. Selecciona modo "Connect to Server" o "Paste JSON"
6. Click "Generate Carousel"

## Estructura del Proyecto

```
content-engine/
├── apps/
│   └── content_host/         # CLI y pipeline principal
│       ├── main.py           # CLI con Typer
│       ├── pipeline.py       # Pipeline de generación
│       ├── schemas.py        # CarouselSpec (Pydantic)
│       ├── storage.py        # Persistencia SQLite + JSON
│       ├── llm_provider.py   # Providers LLM (OpenAI, Anthropic, Dummy)
│       ├── mcp_client.py     # Cliente MCP
│       └── prompts/          # Templates por marca
│
├── mcp_servers/
│   ├── brand_server/         # Contexto de marca
│   ├── compliance_server/    # Validación de compliance
│   ├── performance_server/   # Analytics históricos
│   ├── research_server/      # Ángulos y hooks
│   └── figma_bridge_server/  # Bridge a Figma plugin
│
├── figma_plugin/             # Plugin TypeScript
│   ├── src/
│   │   ├── code.ts          # Lógica principal
│   │   └── ui.html          # UI del plugin
│   └── manifest.json
│
├── tests/                    # Tests unitarios
└── outputs/                  # Specs generados
```

## CarouselSpec Schema

```json
{
  "id": "uuid",
  "version": "1.0.0",
  "brand": "notorios | lejuste",
  "editor": "buzz | design | auto",
  "topic": "Tema del carrusel",
  "goal": "viral | educational | ...",
  "slides": [
    {
      "index": 0,
      "headline": "Título (máx 60 chars)",
      "body": "Cuerpo (máx 300 chars)",
      "note": "Nota para diseñador",
      "image_prompt": "Prompt para imagen (opcional)"
    }
  ],
  "caption": "Caption de Instagram",
  "cta": "Call to action único",
  "hashtags": ["#tag1", "#tag2"],
  "template": {
    "page_name": "TEMPLATES",
    "template_node_name": "SlideTemplate",
    "bindings": {
      "headline_node_name": "txt_headline",
      "body_node_name": "txt_body",
      "image_node_name": "img_main",
      "slide_root_name": "slide"
    }
  },
  "render": {
    "width": 1080,
    "height": 1350,
    "safe_margin": 96,
    "slides_per_carousel": 10
  }
}
```

## Crear Template en Figma

1. Crea una página llamada "TEMPLATES"
2. Crea un Frame de 1080x1350 px
3. Nombra el frame "SlideTemplate"
4. Agrega capas de texto con nombres:
   - `txt_headline` - Para el título
   - `txt_body` - Para el cuerpo
   - `img_main` (opcional) - Para imagen
5. Usa Auto Layout para adaptabilidad
6. (Opcional) Publica como componente para usar `component_key`

## MCP Servers

### Brand Server (7331)
- `GET /resources?uri=brand://notorios/brief`
- `POST /tools/get_brand_context`

### Compliance Server (7332)
- `POST /tools/check_claims`
- `POST /tools/check_spec`
- `POST /tools/rewrite_safe`

### Performance Server (7333)
- `POST /tools/top_patterns`
- `POST /tools/best_hooks`

### Research Server (7334)
- `POST /tools/angle_bank`
- `POST /tools/hook_variants`

### Figma Bridge (7337)
- `POST /spec` - Publicar spec
- `GET /spec/latest?brand=...` - Obtener último spec
- `GET /spec/{id}` - Obtener spec por ID
- `POST /status/{id}` - Actualizar estado

## Modo Offline / Sin Servidor

Si no quieres levantar los servidores:

1. Usa el flag `--offline` en CLI:
   ```bash
   python -m apps.content_host.main generate --offline --dummy-llm ...
   ```

2. En el plugin de Figma, usa el modo "Paste JSON":
   - Abre un spec JSON de `outputs/`
   - Pégalo en el plugin
   - Click "Parse JSON" → "Generate Carousel"

## Tests

```bash
# Correr todos los tests
pytest tests/

# Con cobertura
pytest tests/ --cov=apps --cov=mcp_servers
```

## Troubleshooting

Ver [README_PLUGIN.md](figma_plugin/README_PLUGIN.md) para problemas específicos del plugin.

### El servidor no responde
```bash
# Verificar que los puertos estén libres
lsof -i :7331
lsof -i :7337
```

### Error de API key
```bash
# Verificar .env
cat .env | grep -E "(OPENAI|ANTHROPIC)_API_KEY"
```

### Plugin no aparece en Figma
1. Verifica que construiste: `npm run build`
2. Reimporta el manifest en Figma
3. Reinicia Figma Desktop

## Licencia

MIT
