import {spawn} from 'node:child_process';
import {existsSync} from 'node:fs';
import {root,python,env} from './environment.mjs';
if(!existsSync(root+'/frontend/dist/index.html')){console.error('Run npm run build first.');process.exit(1)}
const p=spawn(python,['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','5173'],{cwd:root,env,stdio:'inherit'});
p.on('error',e=>{console.error(e.message);process.exitCode=1});p.on('exit',c=>process.exitCode=c??1);process.on('SIGINT',()=>p.kill());process.on('SIGTERM',()=>p.kill());
