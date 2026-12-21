import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// SITE_URL (for example https://org.github.io/favoris-travaux/) makes the share image URL absolute,
// which LinkedIn requires. Without it the tags stay relative.
const siteUrl = (process.env.SITE_URL ?? '').replace(/\/?$/, '/');

export default defineConfig({
  base: './',
  plugins: [
    react(),
    {
      name: 'absolute-og-url',
      transformIndexHtml: (html) => html.replaceAll('%SITE_URL%', siteUrl === '/' ? './' : siteUrl),
    },
  ],
  build: { target: 'es2020', assetsInlineLimit: 0 },
  // public/data holds about 51,000 files: watching them exhausts inotify.
  server: { watch: { ignored: ['**/public/data/**'] } },
});
