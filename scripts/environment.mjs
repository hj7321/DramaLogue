import {mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
export const root=resolve(fileURLToPath(new URL('..',import.meta.url)));
export const python=resolve(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python');
for(const dir of ['.cache/tmp','.cache/pip','.cache/npm','.cache/playwright','.cache/pycache']) mkdirSync(resolve(root,dir),{recursive:true});
export const env={...process.env,PIP_CACHE_DIR:resolve(root,'.cache/pip'),npm_config_cache:resolve(root,'.cache/npm'),TEMP:resolve(root,'.cache/tmp'),TMP:resolve(root,'.cache/tmp'),TMPDIR:resolve(root,'.cache/tmp'),PLAYWRIGHT_BROWSERS_PATH:resolve(root,'.cache/playwright'),PYTHONPYCACHEPREFIX:resolve(root,'.cache/pycache'),PYTHONUTF8:'1'};
