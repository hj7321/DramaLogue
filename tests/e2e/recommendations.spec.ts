import {test,expect,type Page} from '@playwright/test';

const explorer=(page:Page)=>page.getByRole('dialog',{name:'작품 속 표현 둘러보기',exact:true});
const openButton=(page:Page)=>page.getByRole('button',{name:'작품 속 표현 둘러보기',exact:true});

async function prepareDemo(page:Page,language:'en'|'ja'|'ko'='en'){
  await page.goto('/');
  await page.getByRole('button',{name:'데모 체험',exact:true}).click();
  if(language!=='en')await page.getByRole('group',{name:'학습 언어'}).getByRole('button',{name:language==='ja'?/일본어/:/한국어/}).click();
  await expect(page.locator('.work-selection')).toHaveCount(3);
  await page.locator('.work-selection').first().click();
  await openButton(page).click();
  await expect(explorer(page).locator('.expression-card').first()).toBeVisible({timeout:25000});
}

test('Opening a recommendation reason only grows its own card', async ({page}) => {
  await page.setViewportSize({width:1280,height:900});
  await prepareDemo(page);
  const cards=explorer(page).locator('.expression-card');
  await expect(cards.nth(1)).toBeVisible();
  const heights=()=>cards.evaluateAll(items=>items.map(item=>item.getBoundingClientRect().height));
  const initial=await heights();
  expect((await cards.nth(0).boundingBox())!.y).toBe((await cards.nth(1).boundingBox())!.y);
  for(const [active,neighbor] of [[0,1],[1,0]]){
    const summary=cards.nth(active).getByText('추천·난이도 근거',{exact:true});
    await summary.click();
    const expanded=await heights();
    expect(expanded[active]).toBeGreaterThan(initial[active]);
    expect(expanded[neighbor]).toBe(initial[neighbor]);
    await expect(cards.nth(neighbor).locator('.expression-reason')).toHaveJSProperty('open',false);
    await summary.click();
  }
});

test('Choose everyday words and idioms across levels, confirm meanings, then search and save',async({page})=>{
  await prepareDemo(page);
  const modal=explorer(page);
  await expect(modal).toContainText('데모 표현 — 실제 드라마 대사 아님');
  await expect(modal.getByRole('button',{name:'고른 표현 뜻 확인하기'})).toBeDisabled();
  await modal.getByRole('group',{name:'표현 종류'}).getByRole('button',{name:'숙어',exact:true}).click();
  await expect(modal.locator('.expression-card')).toHaveCount(1);
  await modal.getByRole('button',{name:/^take care —/}).click();
  await modal.getByRole('group',{name:'학습 난이도'}).getByRole('button',{name:/^중/}).click();
  await expect(modal.locator('.expression-chosen')).toContainText('take care');
  await expect(modal.locator('.expression-card')).toContainText('make sense');
  await modal.getByRole('group',{name:'표현 종류'}).getByRole('button',{name:'단어',exact:true}).click();
  await modal.getByRole('button',{name:/^awkward —/}).click();
  await modal.getByRole('group',{name:'학습 난이도'}).getByRole('button',{name:/^상/}).click();
  await modal.getByRole('button',{name:/^considerate —/}).click();
  await expect(modal.locator('.expression-selection-actions')).toContainText('3/10개 선택');
  await expect(modal.locator('.expression-card .expression-evidence a')).toHaveAttribute('href',/\/api\/demo\/demo-en-/);
  await modal.getByRole('button',{name:'고른 표현 뜻 확인하기'}).click();
  await expect(modal).toHaveCount(0);
  await expect(page.getByLabel('학습할 단어',{exact:true})).toHaveValue('take care, awkward, considerate');
  await expect(page.locator('.meaning-item')).toHaveCount(3);
  const search=page.getByRole('button',{name:'확정한 뜻으로 검색하기'});
  await expect(search).toBeDisabled();
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).nth(0).click();
  await expect(search).toBeDisabled();
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).nth(1).click();
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).nth(2).click();
  await search.click();
  const results=page.getByRole('dialog',{name:'검색 결과',exact:true});
  await expect(results.locator('.search-progress')).toHaveCount(0);
  await expect(results.locator('.example-card')).toHaveCount(3);
  await results.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).first().click();
  await expect(results.getByRole('button',{name:'단어장에 저장됨'})).toHaveCount(1);
  await results.getByRole('button',{name:'닫기',exact:true}).click();
  await page.getByRole('button',{name:/^학습장/}).first().click();
  await expect(page.locator('.history-row')).toHaveCount(1);
  await expect(page.locator('.history-row')).toContainText('take care');
  await page.getByRole('button',{name:/^나만의 단어장/}).first().click();
  await expect(page.locator('.vocabulary-entry')).toHaveCount(1);
  await expect(page.locator('.vocabulary-entry')).toContainText('take care');
});

test('Real catalog does not imply verified expressions and offers an explicit demo transition',async({page})=>{
  await page.goto('/');
  await expect(openButton(page)).toBeDisabled();
  await page.locator('.work-selection').first().click();
  await openButton(page).click();
  const modal=explorer(page);
  await expect(modal).toContainText('아직 이 작품의 표현을 확인할 수 없어요.');
  await expect(modal.locator('.expression-card')).toHaveCount(0);
  await expect(modal.getByRole('button',{name:'고른 표현 뜻 확인하기'})).toBeDisabled();
  await modal.getByRole('button',{name:'데모에서 표현 골라보기'}).click();
  await expect(modal).toHaveCount(0);
  await expect(page.locator('.selected-list li')).toHaveCount(0);
  await expect(page.locator('.mode-banner')).toContainText('실제 드라마 대사 아님');
  await expect(page.locator('.work-selection')).toHaveCount(3);
  await page.locator('.work-selection').first().click();
  await openButton(page).click();
  await expect(explorer(page).locator('.expression-card')).toHaveCount(2);
});

test('Korean and Japanese recommendations fit a mobile modal and follow explicit meaning confirmation',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await prepareDemo(page,'ko');
  let modal=explorer(page);
  await expect(modal.getByRole('heading',{name:'작품 속 표현 둘러보기',exact:true})).toBeFocused();
  await expect(modal.locator('.expression-card')).toHaveCount(2);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
  expect(await modal.locator('.modal-body').evaluate(element=>element.scrollWidth<=element.clientWidth+1)).toBe(true);
  await modal.getByRole('button',{name:/^잘 지내다 —/}).click();
  await modal.getByRole('button',{name:'고른 표현 뜻 확인하기'}).click();
  await expect(page.locator('.meaning-item')).toHaveCount(1);
  await expect(page.locator('.meaning-word')).toContainText('잘 지내다');
  await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeDisabled();
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
  await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
  const results=page.getByRole('dialog',{name:'검색 결과',exact:true});
  await expect(results.locator('.example-card')).toHaveCount(1);
  await results.getByRole('button',{name:'닫기',exact:true}).click();
  await page.getByRole('group',{name:'학습 언어'}).getByRole('button',{name:/일본어/}).click();
  await expect(page.locator('.selected-list li')).toHaveCount(0);
  await page.locator('.work-selection').first().click();
  await openButton(page).click();
  modal=explorer(page);
  await modal.getByRole('button',{name:/^気をつける —/}).click();
  await modal.getByRole('button',{name:'고른 표현 뜻 확인하기'}).click();
  await expect(page.locator('.meaning-word')).toContainText('気をつける');
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
  await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
  await expect(results.locator('.example-card')).toHaveCount(1);
});

test('A late recommendation response cannot replace the currently selected difficulty',async({page})=>{
  await prepareDemo(page);
  let releaseMedium=()=>{};
  const gate=new Promise<void>(resolve=>{releaseMedium=resolve;});
  let mediumIntercepted=()=>{};
  const intercepted=new Promise<void>(resolve=>{mediumIntercepted=resolve;});
  let mediumFinished=()=>{};
  const finished=new Promise<void>(resolve=>{mediumFinished=resolve;});
  await page.route('**/api/recommendations',async route=>{
    if(route.request().postDataJSON().difficulty!=='medium'){await route.continue();return;}
    const response=await route.fetch();
    mediumIntercepted();
    await gate;
    try{await route.fulfill({response});}catch{/* The browser may have already aborted this stale request. */}
    finally{mediumFinished();}
  });
  const modal=explorer(page);
  await modal.getByRole('group',{name:'학습 난이도'}).getByRole('button',{name:/^중/}).click();
  await intercepted;
  await modal.getByRole('group',{name:'학습 난이도'}).getByRole('button',{name:/^상/}).click();
  await expect(modal.getByRole('button',{name:/^considerate —/})).toBeVisible();
  releaseMedium();
  await finished;
  await expect(modal.getByRole('button',{name:/^considerate —/})).toBeVisible();
  await expect(modal.getByRole('button',{name:/^awkward —/})).toHaveCount(0);
  await modal.getByRole('button',{name:'닫기',exact:true}).click();
  await expect(openButton(page)).toBeFocused();
});

test('Recommendation network failure supports retry and distinguishes an empty result',async({page})=>{
  let unavailable=true;
  await page.route('**/api/recommendations',route=>{
    return unavailable?route.fulfill({status:503,json:{detail:'추천 자료에 일시적으로 연결하지 못했어요.'}}):route.fulfill({json:{
      status:'empty',items:[],is_demo:true,notice:'검증된 데모 자료만 확인했습니다.',issues:[],
      coverage:{eligible_count:0,returned_count:0,work_ids:['demo-en-1']},
      method:{label:'테스트 자료',description:'현재 조건에 맞는 표현 없음',source_urls:[]},
    }});
  });
  await page.goto('/');
  await page.getByRole('button',{name:'데모 체험',exact:true}).click();
  await expect(page.locator('.work-selection')).toHaveCount(3);
  await page.locator('.work-selection').first().click();
  await openButton(page).click();
  const modal=explorer(page);
  await expect(modal.getByRole('alert')).toContainText('일시적으로 연결하지 못했어요.');
  await expect(modal.locator('.expression-card')).toHaveCount(0);
  unavailable=false;
  await modal.getByRole('button',{name:'다시 불러오기',exact:true}).click();
  await expect(modal.getByRole('alert')).toHaveCount(0);
  await expect(modal).toContainText('이 조건으로 추천할 수 있는 표현이 아직 없어요.');
  await expect(modal.getByRole('button',{name:'고른 표현 뜻 확인하기'})).toBeDisabled();
});
