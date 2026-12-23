import {test,expect,chromium,type Locator,type Page} from '@playwright/test';
import {mkdir,readFile} from 'node:fs/promises';
import {resolve} from 'node:path';

async function demo(page:Page,language:'en'|'ja'|'ko'='en'){
 await page.goto('/');await page.getByRole('button',{name:'데모 체험',exact:true}).click();
 if(language!=='en')await page.getByRole('group',{name:'학습 언어'}).getByRole('button',{name:language==='ja'?/일본어/:/한국어/}).click();
 await expect(page.locator('.work-selection')).toHaveCount(3);await page.locator('.work-selection').first().click();
}
async function closeResults(page:Page){
 const dialog=page.getByRole('dialog',{name:'검색 결과',exact:true});
 if(await dialog.isVisible())await dialog.getByRole('button',{name:'닫기',exact:true}).click();
}
async function lookup(page:Page,word:string){
 await closeResults(page);
 await page.getByLabel('학습할 단어',{exact:true}).fill(word);
 await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();
 await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeDisabled();
 const confirms=page.getByRole('button',{name:'이 뜻으로 확인',exact:true});
 await expect(confirms.first()).toBeVisible();for(const button of await confirms.all())await button.click();
 await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
 await expect(page.getByRole('dialog',{name:'검색 결과',exact:true})).toBeVisible();
 await expect(page.getByRole('dialog',{name:'검색 결과',exact:true}).locator('.search-progress')).toHaveCount(0);
}
function nav(page:Page,label:string){return page.getByRole('button',{name:new RegExp(`^${label}`)}).first();}

async function expectExampleSizes(card: Locator) {
  await expect(card.locator('.example-explanation')).toHaveCSS('font-size', '16px');
  await expect(card.locator('.example-context p')).toHaveCSS('font-size', '14px');
  await expect(card.locator('.example-context strong')).toHaveCSS('font-size', '14px');
  await expect(card.locator('.example-source')).toHaveCSS('font-size', '12px');
}

for (const width of [1280, 390]) {
  test(`Translation and scene context have consistent sizes in both dialogs and vocabulary at ${width}px`, async ({page}) => {
    await page.setViewportSize({width, height: 844});
    await demo(page);
    await lookup(page, 'light');
    const result = page.getByRole('dialog', {name: '검색 결과', exact: true}).locator('.example-card').first();
    await expectExampleSizes(result);
    await result.getByRole('button', {name: '나만의 단어장에 저장', exact: true}).click();
    await expect(result.getByRole('button', {name: '단어장에 저장됨', exact: true})).toBeVisible();
    await closeResults(page);

    const menu = page.getByRole('button', {name: '메뉴 열기'});
    if (await menu.isVisible()) await menu.click();
    await nav(page, '학습장').click();
    await page.locator('.history-open').first().click();
    const history = page.getByRole('dialog', {name: '학습장 검색 기록', exact: true});
    await expectExampleSizes(history.locator('.example-card').first());
    await history.getByRole('button', {name: '닫기', exact: true}).click();

    if (await menu.isVisible()) await menu.click();
    await nav(page, '나만의 단어장').click();
    const vocabulary = page.locator('.vocabulary-entry').first();
    await vocabulary.getByRole('button', {name: '상세 펼치기', exact: true}).click();
    await expectExampleSizes(vocabulary.locator('.example-card').first());
  });
}

test('English: five examples, automatic history, independent manual vocabulary, reload and export',async({page})=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await demo(page);await lookup(page,'light');
 await expect(page.locator('.results-section .example-card')).toHaveCount(5);
 await expect(page.locator('.results-section .supplement-section')).toHaveCount(0);
 await expect(page.locator('.results-section mark').first()).toHaveText(/light/i);
 await page.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).nth(1).click();
 await expect(page.getByRole('button',{name:'단어장에 저장됨'})).toHaveCount(1);
 await lookup(page,'light');
 await closeResults(page);await nav(page,'학습장').click();
 await expect(page.locator('.history-row')).toHaveCount(1);
 await expect(page.locator('.history-open')).toContainText('빛');
 await page.locator('.history-open').click();
 const history=page.getByRole('dialog',{name:'학습장 검색 기록'});
 await expect(history.locator('.example-card')).toHaveCount(5);
 await history.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).first().click();
 await expect(history.getByRole('button',{name:'단어장에 저장됨',exact:true})).toHaveCount(2);
 await history.getByRole('button',{name:'닫기',exact:true}).click();
 await page.getByRole('button',{name:'전체 삭제',exact:true}).click();await page.getByRole('dialog').getByRole('button',{name:'삭제하기',exact:true}).click();
 await expect(page.locator('.history-row')).toHaveCount(0);
 await closeResults(page);await nav(page,'나만의 단어장').click();
 const vocabulary=page.locator('.vocabulary-entry');
 await expect(vocabulary).toHaveCount(1);
 await expect(vocabulary.getByRole('heading',{name:'light'})).toBeVisible();
 await expect(vocabulary.locator('.example-card')).toHaveCount(0);
 const expand=vocabulary.getByRole('button',{name:'상세 펼치기',exact:true});
 await expect(expand).toHaveAttribute('aria-expanded','false');
 await expand.press('Enter');
 await expect(vocabulary.locator('.example-card')).toHaveCount(2);
 await vocabulary.getByRole('button',{name:'상세 접기',exact:true}).click();
 await expect(vocabulary.locator('.example-card')).toHaveCount(0);
 await page.getByRole('button',{name:'복습 완료 표시',exact:true}).click();await expect(page.getByRole('button',{name:'복습 완료',exact:true})).toHaveAttribute('aria-pressed','true');
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'Markdown',exact:true}).click();const file=await download;const dest=resolve('.cache/test-results/vocabulary.md');await file.saveAs(dest);expect(await readFile(dest,'utf8')).toContain('[ 단어 1 ]');
 await page.reload();await closeResults(page);await nav(page,'나만의 단어장').click();await expect(page.locator('.vocabulary-entry')).toHaveCount(1);await expect(page.getByRole('button',{name:'복습 완료',exact:true})).toHaveAttribute('aria-pressed','true');
 expect(errors).toEqual([]);
});

test('Per-word sense confirmation, inflection, zero-only supplement and language reset',async({page})=>{
 await demo(page);await lookup(page,'run');await expect(page.locator('.results-section .example-card')).toHaveCount(2);await expect(page.locator('.results-section')).toContainText('활용형 일치');
 await lookup(page,'hope');await expect(page.locator('.results-section .supplement-section .example-card')).toHaveCount(3);await expect(page.locator('.supplement-notice')).toContainText('격언으로');
 await closeResults(page);await page.getByLabel('학습할 단어',{exact:true}).fill('light, run');await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).first().click();await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeDisabled();await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).nth(1).click();await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeEnabled();
 await page.locator('.meaning-item').first().getByRole('button',{name:'뜻 직접 입력',exact:true}).click();await page.getByLabel('light의 뜻').fill('가벼운');await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeDisabled();
 await page.getByRole('group',{name:'학습 언어'}).getByRole('button',{name:/일본어/}).click();await expect(page.locator('.selected-list li')).toHaveCount(0);await expect(page.getByLabel('학습할 단어',{exact:true})).toBeDisabled();await expect(page.getByRole('status')).toContainText('언어');
});

for(const [language,word]of [['ja','光'],['ko','빛']]as const)test(`${language}: original-script matching and five results`,async({page})=>{
 await demo(page,language);await lookup(page,word);await expect(page.locator('.results-section .example-card')).toHaveCount(5);await expect(page.locator('.results-section mark').first()).toContainText(word);await expect(page.locator('.results-section')).not.toContainText('타임스탬프');
});

test('Real metadata stays separate: selected works ordered, aliases searched, dialogue blocked',async({page})=>{
 await page.goto('/');await expect(page.locator('.work-selection').first()).toBeVisible();await expect(page.locator('.selected-list li')).toHaveCount(0);
 const cards=page.locator('.work-selection');await cards.nth(0).click();await cards.nth(1).click();const original=await page.locator('.selected-title').allTextContents();await page.getByRole('button',{name:`${original[1]} 순서 위로`,exact:true}).click();expect(await page.locator('.selected-title').allTextContents()).toEqual([original[1],original[0]]);
 await page.getByLabel('학습할 단어',{exact:true}).fill('light');await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();await page.getByRole('button',{name:'뜻 직접 입력',exact:true}).click();await page.getByLabel('light의 뜻').fill('빛');await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
 await expect(page.locator('.results-section')).toContainText('권리 확인 필요');await expect(page.locator('.results-section .example-card')).toHaveCount(0);await expect(page.locator('.supplement-section')).toHaveCount(0);await expect(page.locator('.result-links a')).toHaveCount(2);
 const results=page.getByRole('dialog',{name:'검색 결과',exact:true});
 await results.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).click();
 await expect(results.getByRole('button',{name:'단어와 뜻 저장됨',exact:true})).toBeDisabled();
 await closeResults(page);await nav(page,'나만의 단어장').click();
 const entry=page.locator('.vocabulary-entry');
 await expect(entry.getByRole('heading',{name:'light'})).toBeVisible();
 await expect(entry).toContainText('빛');await expect(entry.locator('.example-card')).toHaveCount(0);
 await entry.getByRole('button',{name:'light 단어장 삭제'}).click();
 await page.getByRole('dialog').getByRole('button',{name:'삭제하기',exact:true}).click();
 await nav(page,'학습장').click();await expect(page.locator('.history-row')).toHaveCount(1);
 await page.locator('.history-open').click();
 const history=page.getByRole('dialog',{name:'학습장 검색 기록'});
 await history.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).click();
 await expect(history.getByRole('button',{name:'단어와 뜻 저장됨',exact:true})).toBeDisabled();
});

test('Network failure is logged as error, without fabricated supplements',async({page})=>{
 await demo(page);await page.route('**/api/search',route=>route.abort('failed'));await lookup(page,'hope');await expect(page.locator('.results-section')).toContainText('검색 오류');await expect(page.locator('.example-card')).toHaveCount(0);await closeResults(page);await nav(page,'학습장').click();await expect(page.locator('.history-row')).toHaveCount(1);await expect(page.locator('.history-row')).toContainText('일부 출처 확인 불가');
});

test('Mobile layout fits viewport and navigation remains accessible',async({page})=>{
 await page.setViewportSize({width:390,height:844});await demo(page);await lookup(page,'light');await expect(page.locator('.results-section .example-card')).toHaveCount(5);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true);
 await closeResults(page);await page.getByRole('button',{name:'메뉴 열기',exact:true}).click();await closeResults(page);await nav(page,'나만의 단어장').click();await expect(page.getByRole('heading',{name:'나만의 단어장',exact:true})).toBeVisible();
 await mkdir(resolve('.cache/screenshots'),{recursive:true});await page.screenshot({path:'.cache/screenshots/mobile-vocabulary.png',fullPage:true});
});

test('Desktop screenshots and local provenance links',async({page})=>{
 await page.setViewportSize({width:1440,height:1000});await page.goto('/');await expect(page.locator('.work-selection').first()).toBeVisible();await mkdir(resolve('.cache/screenshots'),{recursive:true});await page.screenshot({path:'.cache/screenshots/catalog-desktop.png',fullPage:true});
 await page.getByRole('button',{name:'데모 체험',exact:true}).click();await expect(page.locator('.work-selection')).toHaveCount(3);await page.locator('.work-selection').first().click();await lookup(page,'light');await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:'.cache/screenshots/demo-desktop.png',fullPage:true});await expect(page.locator('.results-section a[href^="/api/demo/"]').first()).toBeVisible();
});

test('Official KOFA material index can be searched without claiming dialogue access',async({page,request})=>{
 const response=await request.get('/api/assets?limit=1');expect(response.ok()).toBe(true);const data=await response.json();expect(data.total).toBeGreaterThan(100000);const asset=data.items[0];
 await page.goto('/');await closeResults(page);await nav(page,'출처 · 설정').click();await expect(page.getByRole('heading',{name:/KOFA 소장자료 찾기/})).toBeVisible();await page.getByLabel('KOFA 소장자료 검색').fill(asset.source_asset_id);const matching=page.locator('.asset-row').filter({hasText:asset.metadata['제목']}).first();await expect(matching).toBeVisible();await expect(matching).toContainText(asset.source_asset_id);await expect(page.locator('.source-assets')).toContainText('작품 수가 아니며');await expect(matching).toContainText('개봉 연도 아님');
});

test('Local records survive closing and reopening the browser',async()=>{
 const profile=resolve('.cache/test-profiles',`persistence-${Date.now()}`);
 const options={channel:'chrome',headless:true,baseURL:'http://127.0.0.1:5173'};
 let context=await chromium.launchPersistentContext(profile,options);
 try{
  const first=await context.newPage();await demo(first);await lookup(first,'light');await first.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).first().click();await expect(first.getByRole('button',{name:'단어장에 저장됨'})).toHaveCount(1);
  await context.close();context=await chromium.launchPersistentContext(profile,options);
  const reopened=await context.newPage();await reopened.goto('/');await expect(reopened.locator('.selected-list li')).toHaveCount(1);await closeResults(reopened);await nav(reopened,'학습장').click();await expect(reopened.locator('.history-row')).toHaveCount(1);await closeResults(reopened);await nav(reopened,'나만의 단어장').click();await expect(reopened.locator('.vocabulary-entry')).toHaveCount(1);
 }finally{await context.close();}
});
