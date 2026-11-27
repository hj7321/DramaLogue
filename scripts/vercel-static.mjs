import {cp, readdir, realpath, unlink} from 'node:fs/promises';
import {join, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

// FastAPI's Vercel preset serves the root public directory from its CDN.
await cp(new URL('../frontend/dist/', import.meta.url), new URL('../public/', import.meta.url), {recursive: true});

if (process.env.VERCEL === '1') {
  // The upstream package ships frequencies for dozens of languages. The app
  // only queries English, Japanese and Korean, so leave the others out of the function.
  const environment = await realpath(fileURLToPath(new URL('../.vercel/python/.venv/', import.meta.url)));
  const frequencies = await realpath(join(environment, 'lib', 'python3.12', 'site-packages', 'wordfreq', 'data'));
  if (!frequencies.startsWith(environment + sep)) throw new Error('Unexpected Vercel wordfreq data path');
  const supported = new Set(['en', 'ja', 'ko']);
  for (const file of await readdir(frequencies)) {
    const language = /^(?:large|small)_([a-z0-9-]+)\.msgpack\.gz$/i.exec(file)?.[1];
    if (language && !supported.has(language)) await unlink(join(frequencies, file));
  }
}
