import {spawnSync} from 'node:child_process';
import {existsSync,writeFileSync} from 'node:fs';
import {root,python,env} from './environment.mjs';
function run(command,args){const p=spawnSync(command,args,{cwd:root,env,stdio:'inherit'});if(p.status!==0) process.exit(p.status??1);}
if(!existsSync(python))run(process.platform==='win32'?'python':'python3',['-m','venv','.venv']);
const requirementFile=existsSync(root+'/requirements.lock.txt')&&!process.argv.includes('--refresh-lock')?'requirements.lock.txt':'requirements-dev.txt';
run(python,['-m','pip','install','-r',requirementFile]);
const lock=spawnSync(python,['-m','pip','freeze'],{cwd:root,env,encoding:'utf8'});if(lock.status===0)writeFileSync(root+'/requirements.lock.txt',lock.stdout);
console.log('Python dependencies ready. npm install completes the frontend setup.');
