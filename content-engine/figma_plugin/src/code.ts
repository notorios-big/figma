/**
 * Figma Carousel Generator Plugin
 * Generates Instagram carousels from CarouselSpec JSON
 *
 * Supports both Figma Design and Figma Buzz (FigJam)
 */

// Types for CarouselSpec
interface Slide {
  index: number;
  headline: string;
  body: string;
  note?: string;
  image_prompt?: string;
}

interface TemplateBindings {
  headline_node_name: string;
  body_node_name: string;
  image_node_name?: string;
  slide_root_name: string;
}

interface TemplateConfig {
  file_key?: string;
  page_name: string;
  component_key?: string;
  template_node_name?: string;
  bindings: TemplateBindings;
}

interface RenderConfig {
  width: number;
  height: number;
  safe_margin: number;
  slides_per_carousel: number;
}

interface CarouselSpec {
  id: string;
  version: string;
  created_at: string;
  brand: 'notorios' | 'lejuste';
  editor: 'buzz' | 'design' | 'auto';
  topic: string;
  goal: string;
  slides: Slide[];
  caption: string;
  cta: string;
  hashtags: string[];
  template: TemplateConfig;
  render: RenderConfig;
}

// Plugin state
interface PluginState {
  lastSpec: CarouselSpec | null;
  createdNodeIds: string[];
  errors: string[];
}

const state: PluginState = {
  lastSpec: null,
  createdNodeIds: [],
  errors: [],
};

// Detect editor type
function getEditorType(): 'design' | 'figjam' {
  return figma.editorType === 'figjam' ? 'figjam' : 'design';
}

// Show the plugin UI
figma.showUI(__html__, {
  width: 400,
  height: 600,
  themeColors: true,
});

// Handle messages from UI
figma.ui.onmessage = async (msg: { type: string; [key: string]: unknown }) => {
  try {
    switch (msg.type) {
      case 'fetch-spec':
        await handleFetchSpec(msg.url as string, msg.brand as string);
        break;

      case 'generate-carousel':
        await handleGenerateCarousel(msg.spec as CarouselSpec);
        break;

      case 'parse-json':
        handleParseJson(msg.json as string);
        break;

      case 'get-editor-type':
        figma.ui.postMessage({
          type: 'editor-type',
          editorType: getEditorType(),
        });
        break;

      case 'cancel':
        figma.closePlugin();
        break;

      default:
        console.log('Unknown message type:', msg.type);
    }
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    figma.ui.postMessage({
      type: 'error',
      message: errorMessage,
    });
    figma.notify(`Error: ${errorMessage}`, { error: true });
  }
};

// Fetch spec from bridge server
async function handleFetchSpec(url: string, brand: string): Promise<void> {
  figma.ui.postMessage({ type: 'loading', message: 'Fetching spec from server...' });

  try {
    const fullUrl = brand ? `${url}?brand=${brand}` : url;
    const response = await fetch(fullUrl);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    const data = await response.json();
    const spec = data.spec || data;

    state.lastSpec = spec;

    figma.ui.postMessage({
      type: 'spec-loaded',
      spec: spec,
    });
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    figma.ui.postMessage({
      type: 'fetch-error',
      message: `Failed to fetch spec: ${errorMessage}. Try using "Paste JSON" mode.`,
    });
  }
}

// Parse JSON pasted by user
function handleParseJson(jsonString: string): void {
  try {
    const spec = JSON.parse(jsonString) as CarouselSpec;
    state.lastSpec = spec;

    figma.ui.postMessage({
      type: 'spec-loaded',
      spec: spec,
    });
  } catch {
    figma.ui.postMessage({
      type: 'error',
      message: 'Invalid JSON. Please check the format.',
    });
  }
}

// Main carousel generation logic
async function handleGenerateCarousel(spec: CarouselSpec): Promise<void> {
  state.lastSpec = spec;
  state.createdNodeIds = [];
  state.errors = [];

  figma.ui.postMessage({ type: 'loading', message: 'Generating carousel...' });

  const editorType = getEditorType();
  const { width, height } = spec.render;
  const bindings = spec.template.bindings;

  // Find or create output page/section
  let outputParent: PageNode | SectionNode | FrameNode;

  if (editorType === 'design') {
    // In Figma Design, create or find OUTPUT page
    let outputPage = figma.root.children.find(
      (p) => p.type === 'PAGE' && p.name === 'OUTPUT'
    ) as PageNode | undefined;

    if (!outputPage) {
      outputPage = figma.createPage();
      outputPage.name = 'OUTPUT';
    }

    await figma.setCurrentPageAsync(outputPage);
    outputParent = outputPage;
  } else {
    // In FigJam, create a section
    const section = figma.createSection();
    section.name = `Carousel: ${spec.topic}`;
    section.x = figma.viewport.center.x - (width * spec.slides.length) / 2;
    section.y = figma.viewport.center.y - height / 2;
    outputParent = section;
  }

  // Try to find template
  let templateNode: ComponentNode | FrameNode | null = null;

  // Option 1: Import by component key
  if (spec.template.component_key) {
    try {
      const component = await figma.importComponentByKeyAsync(spec.template.component_key);
      templateNode = component;
      figma.ui.postMessage({ type: 'log', message: 'Loaded template from component key' });
    } catch (e) {
      figma.ui.postMessage({
        type: 'log',
        message: `Could not load component key: ${e}. Trying local template...`,
      });
    }
  }

  // Option 2: Find local template by name
  if (!templateNode && spec.template.template_node_name) {
    const templatePage = figma.root.children.find(
      (p) => p.type === 'PAGE' && p.name === spec.template.page_name
    ) as PageNode | undefined;

    if (templatePage) {
      templateNode = templatePage.findOne(
        (n) => n.name === spec.template.template_node_name && (n.type === 'COMPONENT' || n.type === 'FRAME')
      ) as ComponentNode | FrameNode | null;
    }

    if (!templateNode) {
      // Try current page
      templateNode = figma.currentPage.findOne(
        (n) => n.name === spec.template.template_node_name && (n.type === 'COMPONENT' || n.type === 'FRAME')
      ) as ComponentNode | FrameNode | null;
    }

    if (templateNode) {
      figma.ui.postMessage({ type: 'log', message: `Found local template: ${templateNode.name}` });
    }
  }

  // Generate slides
  const slideNodes: (FrameNode | InstanceNode)[] = [];
  let xOffset = 0;
  const spacing = 40;

  for (const slide of spec.slides) {
    figma.ui.postMessage({
      type: 'progress',
      current: slide.index + 1,
      total: spec.slides.length,
      message: `Creating slide ${slide.index + 1}...`,
    });

    let slideNode: FrameNode | InstanceNode;

    if (templateNode) {
      // Use template
      if (templateNode.type === 'COMPONENT') {
        slideNode = templateNode.createInstance();
      } else {
        slideNode = templateNode.clone() as FrameNode;
      }
    } else {
      // Create from scratch
      slideNode = await createSlideFromScratch(spec, slide);
    }

    // Position
    if (outputParent.type === 'PAGE') {
      slideNode.x = xOffset;
      slideNode.y = 0;
    } else {
      slideNode.x = xOffset;
      slideNode.y = 0;
    }

    // Set slide content
    await setSlideContent(slideNode, slide, bindings);

    // Append to parent
    if (outputParent.type === 'PAGE') {
      outputParent.appendChild(slideNode);
    } else if (outputParent.type === 'SECTION') {
      outputParent.appendChild(slideNode);
    } else {
      outputParent.appendChild(slideNode);
    }

    slideNodes.push(slideNode);
    state.createdNodeIds.push(slideNode.id);

    xOffset += width + spacing;
  }

  // Group slides in a frame (Design mode)
  if (editorType === 'design' && slideNodes.length > 0) {
    const carouselFrame = figma.createFrame();
    carouselFrame.name = `Carousel_${spec.brand}_${spec.id.slice(0, 8)}`;
    carouselFrame.layoutMode = 'HORIZONTAL';
    carouselFrame.itemSpacing = spacing;
    carouselFrame.primaryAxisSizingMode = 'AUTO';
    carouselFrame.counterAxisSizingMode = 'AUTO';
    carouselFrame.fills = [];

    for (const node of slideNodes) {
      carouselFrame.appendChild(node);
    }

    // Center in viewport
    carouselFrame.x = figma.viewport.center.x - carouselFrame.width / 2;
    carouselFrame.y = figma.viewport.center.y - carouselFrame.height / 2;

    figma.currentPage.selection = [carouselFrame];
    figma.viewport.scrollAndZoomIntoView([carouselFrame]);
  }

  // Report success
  figma.ui.postMessage({
    type: 'complete',
    message: `Created ${spec.slides.length} slides!`,
    nodeIds: state.createdNodeIds,
  });

  // Try to report status back to bridge
  await reportStatus(spec.id, 'completed', state.createdNodeIds);

  figma.notify(`Carousel created: ${spec.slides.length} slides`, { timeout: 3000 });
}

// Create a slide from scratch (no template)
async function createSlideFromScratch(spec: CarouselSpec, slide: Slide): Promise<FrameNode> {
  const { width, height, safe_margin } = spec.render;

  const frame = figma.createFrame();
  frame.name = `Slide_${slide.index + 1}`;
  frame.resize(width, height);

  // Background
  frame.fills = [{ type: 'SOLID', color: { r: 0.1, g: 0.1, b: 0.12 } }];

  // Layout
  frame.layoutMode = 'VERTICAL';
  frame.primaryAxisAlignItems = 'CENTER';
  frame.counterAxisAlignItems = 'CENTER';
  frame.paddingTop = safe_margin;
  frame.paddingBottom = safe_margin;
  frame.paddingLeft = safe_margin;
  frame.paddingRight = safe_margin;
  frame.itemSpacing = 32;

  // Load font
  await figma.loadFontAsync({ family: 'Inter', style: 'Bold' });
  await figma.loadFontAsync({ family: 'Inter', style: 'Regular' });

  // Headline
  const headlineNode = figma.createText();
  headlineNode.name = spec.template.bindings.headline_node_name || 'txt_headline';
  headlineNode.fontName = { family: 'Inter', style: 'Bold' };
  headlineNode.fontSize = 48;
  headlineNode.fills = [{ type: 'SOLID', color: { r: 1, g: 1, b: 1 } }];
  headlineNode.textAlignHorizontal = 'CENTER';
  headlineNode.textAutoResize = 'WIDTH_AND_HEIGHT';
  headlineNode.characters = slide.headline;
  headlineNode.layoutSizingHorizontal = 'FILL';

  // Body
  const bodyNode = figma.createText();
  bodyNode.name = spec.template.bindings.body_node_name || 'txt_body';
  bodyNode.fontName = { family: 'Inter', style: 'Regular' };
  bodyNode.fontSize = 24;
  bodyNode.fills = [{ type: 'SOLID', color: { r: 0.8, g: 0.8, b: 0.8 } }];
  bodyNode.textAlignHorizontal = 'CENTER';
  bodyNode.textAutoResize = 'WIDTH_AND_HEIGHT';
  bodyNode.characters = slide.body;
  bodyNode.layoutSizingHorizontal = 'FILL';

  frame.appendChild(headlineNode);
  frame.appendChild(bodyNode);

  return frame;
}

// Set content on a slide (template or created)
async function setSlideContent(
  node: FrameNode | InstanceNode,
  slide: Slide,
  bindings: TemplateBindings
): Promise<void> {
  // Find headline node
  const headlineNode = node.findOne(
    (n) => n.name === bindings.headline_node_name && n.type === 'TEXT'
  ) as TextNode | null;

  if (headlineNode) {
    await loadFontForTextNode(headlineNode);
    headlineNode.characters = slide.headline;
  } else {
    state.errors.push(`Headline node "${bindings.headline_node_name}" not found in slide ${slide.index + 1}`);
    figma.ui.postMessage({
      type: 'warning',
      message: `Node "${bindings.headline_node_name}" not found. Check template bindings.`,
    });
  }

  // Find body node
  const bodyNode = node.findOne(
    (n) => n.name === bindings.body_node_name && n.type === 'TEXT'
  ) as TextNode | null;

  if (bodyNode) {
    await loadFontForTextNode(bodyNode);
    bodyNode.characters = slide.body;
  } else {
    state.errors.push(`Body node "${bindings.body_node_name}" not found in slide ${slide.index + 1}`);
    figma.ui.postMessage({
      type: 'warning',
      message: `Node "${bindings.body_node_name}" not found. Check template bindings.`,
    });
  }

  // Handle image node if specified
  if (bindings.image_node_name && slide.image_prompt) {
    const imageNode = node.findOne(
      (n) => n.name === bindings.image_node_name && (n.type === 'RECTANGLE' || n.type === 'FRAME')
    );

    if (imageNode) {
      // Note: Actual image generation would require external service
      // For now, we just log that an image was requested
      figma.ui.postMessage({
        type: 'log',
        message: `Image placeholder for slide ${slide.index + 1}: ${slide.image_prompt}`,
      });
    }
  }
}

// Load font for a text node
async function loadFontForTextNode(textNode: TextNode): Promise<void> {
  const fontName = textNode.fontName;

  if (fontName !== figma.mixed) {
    try {
      await figma.loadFontAsync(fontName);
    } catch {
      // Fallback to Inter
      await figma.loadFontAsync({ family: 'Inter', style: 'Regular' });
      textNode.fontName = { family: 'Inter', style: 'Regular' };
    }
  } else {
    // Mixed fonts - load Inter as fallback
    await figma.loadFontAsync({ family: 'Inter', style: 'Regular' });
  }
}

// Report status back to bridge server
async function reportStatus(
  specId: string,
  status: string,
  nodeIds: string[],
  error?: string
): Promise<void> {
  try {
    await fetch(`http://127.0.0.1:7337/status/${specId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status,
        figma_node_ids: nodeIds,
        error_message: error,
      }),
    });
  } catch {
    // Silent fail - bridge might not be running
    console.log('Could not report status to bridge');
  }
}
