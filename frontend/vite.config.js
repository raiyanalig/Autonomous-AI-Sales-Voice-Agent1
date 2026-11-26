import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  css: {
    // Isolate Vite from any ancestor postcss.config.js outside this project;
    // @tailwindcss/vite processes Tailwind v4 directly.
    postcss: {
      plugins: [],
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
  },
});
