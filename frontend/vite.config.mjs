import { defineConfig } from 'vite';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
export default defineConfig({resolve:{dedupe:['react','react-dom'],alias:[
 {find:/^react$/,replacement:require.resolve('react')},
 {find:/^react-dom$/,replacement:require.resolve('react-dom')},
 {find:/^react\/(.+)$/,replacement:require.resolve('react/package.json').replace(/package\.json$/, '')+'$1'},
 {find:/^react-dom\/(.+)$/,replacement:require.resolve('react-dom/package.json').replace(/package\.json$/, '')+'$1'}
]}});
