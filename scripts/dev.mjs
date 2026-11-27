import {spawn} from 'node:child_process';
import {root,python,env} from './environment.mjs';
const children=[spawn(python,['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8000'],{cwd:root,env,stdio:'inherit'}),spawn(process.execPath,['node_modules/vite/bin/vite.js','--config','frontend/vite.config.ts'],{cwd:root,env,stdio:'inherit'})];
let stopping=false;function stop(code=0){if(stopping)return;stopping=true;for(const p of children)p.kill();process.exitCode=code;}
for(const p of children){p.on('error',e=>{console.error(e.message);stop(1)});p.on('exit',code=>stop(code??1));}
process.on('SIGINT',()=>stop());process.on('SIGTERM',()=>stop());
