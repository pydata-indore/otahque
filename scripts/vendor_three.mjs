import { copyFileSync, mkdirSync } from 'node:fs';

const source = 'node_modules/three';
const destination = 'static/otahque/vendor';
const files = [
  'build/three.module.js',
  'build/three.core.js',
  'LICENSE',
];

mkdirSync(destination, { recursive: true });
for (const file of files) {
  copyFileSync(`${source}/${file}`, `${destination}/${file.split('/').at(-1)}`);
}
