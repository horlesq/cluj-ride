import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));

export default defineConfig({
  base: './',
  define: { __V__: JSON.stringify(Date.now().toString(36)) }, // stamped on map, texture and model URLs, so an update never mixes with cached files
  plugins: [{ name: 'ez-tree-without-textures', enforce: 'pre', resolveId(id, from) { if (from?.includes('ez-tree/src/lib') && id.endsWith('./textures')) return at('./src/ez-textures.js'); } }],
  resolve: { alias: { 'ez-tree-src': at('./node_modules/@dgreenheck/ez-tree/src/lib/index.js') } },
  optimizeDeps: { exclude: ['ez-tree-src'] },
  build: { target: 'es2022', chunkSizeWarningLimit: 4000, assetsInlineLimit: 0, rollupOptions: { output: { manualChunks: { three: ['three'], rapier: ['@dimforge/rapier3d-compat'] } } } },
  server: { host: true },
});
