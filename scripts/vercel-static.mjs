import {readdir, realpath, unlink} from 'node:fs/promises';
import {join, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

export async function pruneWordfreqData(frequencies) {
  const supported = new Set(['en', 'ja', 'ko']);
  const chineseOnly = new Set(['jieba_zh_orig.txt', 'jieba_zh.txt', '_chinese_mapping.msgpack.gz']);
  for (const file of await readdir(frequencies)) {
    const language = /^(?:large|small)_([a-z0-9-]+)\.msgpack\.gz$/i.exec(file)?.[1];
    if ((language && !supported.has(language)) || chineseOnly.has(file)) {
      await unlink(join(frequencies, file));
    }
  }
}

if (process.env.VERCEL === '1') {
  // The upstream package ships frequencies for dozens of languages. The app
  // only queries English, Japanese and Korean, so leave the others out of the function.
  const environment = await realpath(fileURLToPath(new URL('../.vercel/python/.venv/', import.meta.url)));
  const frequencies = await realpath(join(environment, 'lib', 'python3.12', 'site-packages', 'wordfreq', 'data'));
  if (!frequencies.startsWith(environment + sep)) throw new Error('Unexpected Vercel wordfreq data path');
  await pruneWordfreqData(frequencies);
}
