// Bundle the home page's scripts (frontend/) into
// static/otahque/build/: GSAP and the parts of three.js the
// scene uses, minified, with the scene in its own file that
// the home page fetches only when it can show it.
import { build } from 'esbuild';
import { rmSync } from 'node:fs';

const outdir = 'static/otahque/build';
rmSync(outdir, { recursive: true, force: true });

await build({
  entryPoints: ['frontend/home.js'],
  outdir,
  bundle: true,
  splitting: true,
  format: 'esm',
  minify: true,
  target: ['es2022'],
  chunkNames: '[name]-[hash]',
  legalComments: 'linked',
  logLevel: 'info',
});
