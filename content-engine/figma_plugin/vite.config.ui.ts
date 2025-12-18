import { defineConfig } from 'vite';
import { resolve } from 'path';

export default defineConfig({
  build: {
    outDir: 'dist',
    emptyOutDir: false,
    rollupOptions: {
      input: resolve(__dirname, 'src/ui.html'),
      output: {
        entryFileNames: 'ui.js',
        assetFileNames: (assetInfo) => {
          if (assetInfo.name === 'ui.html') {
            return 'ui.html';
          }
          return '[name][extname]';
        },
      },
    },
    target: 'es2020',
    minify: false,
  },
  plugins: [
    {
      name: 'inline-html',
      transformIndexHtml(html) {
        return html;
      },
      generateBundle(_, bundle) {
        // Inline JS into HTML
        const htmlFile = Object.keys(bundle).find(k => k.endsWith('.html'));
        const jsFile = Object.keys(bundle).find(k => k.endsWith('.js'));

        if (htmlFile && jsFile && bundle[htmlFile].type === 'asset' && bundle[jsFile].type === 'chunk') {
          const htmlAsset = bundle[htmlFile] as { source: string };
          const jsChunk = bundle[jsFile] as { code: string };

          htmlAsset.source = (htmlAsset.source as string).replace(
            '</body>',
            `<script>${jsChunk.code}</script></body>`
          );

          delete bundle[jsFile];
        }
      },
    },
  ],
});
