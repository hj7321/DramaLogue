import {cp} from 'node:fs/promises';

// FastAPI's Vercel preset serves the root public directory from its CDN.
await cp(new URL('../frontend/dist/', import.meta.url), new URL('../public/', import.meta.url), {recursive: true});
