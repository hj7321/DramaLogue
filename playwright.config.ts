import {defineConfig,devices} from '@playwright/test';
import {resolve} from 'node:path';
const root=process.cwd();
process.env.TEMP=resolve(root,'.cache/tmp');process.env.TMP=resolve(root,'.cache/tmp');process.env.PLAYWRIGHT_BROWSERS_PATH=resolve(root,'.cache/playwright');
export default defineConfig({
 testDir:'tests/e2e',fullyParallel:false,workers:1,timeout:45000,expect:{timeout:10000},outputDir:'.cache/test-results',
 reporter:[['list'],['html',{outputFolder:'.cache/playwright-report',open:'never'}]],
 use:{baseURL:'http://127.0.0.1:5173',channel:'chrome',trace:'retain-on-failure',screenshot:'only-on-failure'},
 projects:[{name:'desktop',use:{...devices['Desktop Chrome'],channel:'chrome'}}],
 webServer:{command:'npm run dev',url:'http://127.0.0.1:5173/api/health',reuseExistingServer:!process.env.CI,timeout:120000}
});
