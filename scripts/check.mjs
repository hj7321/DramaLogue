import {spawnSync} from 'node:child_process';
import {root,python,env} from './environment.mjs';
const checks=[['TypeScript',process.execPath,['node_modules/typescript/bin/tsc','--noEmit']],['ESLint',process.execPath,['node_modules/eslint/bin/eslint.js','frontend/src','tests/frontend','--max-warnings','0']],['Vitest',process.execPath,['node_modules/vitest/vitest.mjs','run']],['Vite build',process.execPath,['node_modules/vite/bin/vite.js','build','--config','frontend/vite.config.ts']],['Ruff',python,['-m','ruff','check','backend','scripts','tests']],['Pytest',python,['-m','pytest','-q']]];
for(const [name,cmd,args]of checks){console.log(`\n${name}`);const p=spawnSync(cmd,args,{cwd:root,env,stdio:'inherit'});if(p.status!==0)process.exit(p.status??1)}
