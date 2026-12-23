import { defineConfig } from 'vite';

export default defineConfig({
  // Relative addresses: GitHub Pages serves the site from a folder named after the repository.
  base: './',
  // The scraper's files are served and copied as they are: places.json and menus/.
  publicDir: '../data',
  build: { target: 'esnext' },
});
