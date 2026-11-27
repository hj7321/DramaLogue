import {spawn} from 'node:child_process';
import {root,python,env} from './environment.mjs';
const p=spawn(python,['scripts/import_catalog.py',...process.argv.slice(2)],{cwd:root,env,stdio:'inherit'});p.on('exit',c=>process.exitCode=c??1);
