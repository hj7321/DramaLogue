import {expect, test, type Page} from '@playwright/test';
import type {Work} from '../../frontend/src/types';

const sample: Work = {id:'wd:Q123456',title:'테스트 시리즈',original_title:'Test Series',aliases:['테스트 시리즈','Test Series'],media_type:'tv_series',countries:['US'],original_language:'en',text_languages:[],year:2000,source_id:'wikidata',source_url:'https://www.wikidata.org/wiki/Q123456',status:'text_listed',verified_episode_count:null,declared_episode_count:null,is_demo:false,provenance:{},source_links:[{source_id:'test-index',title:'테스트 대사 색인',url:'https://example.com/transcript-index',note:'목록만 확인했습니다. 앱 대사 제공 권한은 미확인입니다.',checked_at:'2026-11-24'}]};

async function localCatalog(page: Page, works: () => Work[]) {
  await page.route('**/api/catalog?*', async route => {
    const query = new URL(route.request().url()).searchParams;
    const q = query.get('q')?.toLowerCase() ?? '';
    const items = works().filter(work => (!q || [work.title,...work.aliases].join(' ').toLowerCase().includes(q)) && (!query.get('text_language') || work.text_languages.includes(query.get('text_language')!)));
    await route.fulfill({json:{items,total:items.length,next_cursor:null,coverage:[]}});
  });
}

test('Title discovery is manual, shows link-only sources and keeps original language separate from text language',async({page})=>{
  let searches=0;
  let imported=false;
  await localCatalog(page,()=>imported?[sample]:[]);
  await page.route('**/api/catalog/discover',async route=>{
    searches++; expect(route.request().postDataJSON()).toEqual({q:'Test Series',language:'en'}); imported=true;
    await route.fulfill({json:{items:[sample],status:'complete',issues:[],added_count:1}});
  });
  await page.goto('/');
  await page.getByLabel('작품 검색',{exact:true}).fill('Test Series');
  await expect(page.getByRole('heading',{name:'조건에 맞는 작품이 없어요'})).toBeVisible();
  expect(searches).toBe(0);
  await page.getByRole('button',{name:'온라인 작품 검색',exact:true}).click();
  const discovery=page.getByRole('region',{name:'온라인 작품 검색 결과'});
  await expect(discovery).toContainText('온라인에서 1개 작품');
  await expect(page.locator('.work-selection')).toHaveCount(1);
  await expect(discovery).toContainText('TV 시리즈');
  await expect(discovery).toContainText('자료 언어: 미확인');
  await discovery.locator('.work-source-links summary').click();
  await expect(discovery.getByRole('link',{name:'테스트 대사 색인'})).toHaveAttribute('href','https://example.com/transcript-index');
  await discovery.getByRole('button',{name:'테스트 시리즈 선택',exact:true}).click();
  await expect(page.locator('.selected-list')).toContainText('테스트 시리즈');
  await page.getByLabel('자료 언어',{exact:true}).selectOption('en');
  await expect(page.locator('.catalog-filter-note')).toContainText('원어만 확인된 작품은 이 필터에서 제외');
  await expect(discovery).toContainText('현재 필터에 맞는 작품 0개');
  await expect(discovery.locator('.work-card')).toHaveCount(0);
  expect(searches).toBe(1);
});

test('Late online results cannot replace a new query, and provider errors stay distinct from no matches',async({page})=>{
  await localCatalog(page,()=>[]);
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  let started!:()=>void;
  const requested=new Promise<void>(resolve=>{started=resolve;});
  await page.route('**/api/catalog/discover',async route=>{
    if(route.request().postDataJSON().q==='old'){
      started();await pending;
      await route.fulfill({json:{items:[sample],status:'complete',issues:[],added_count:1}}).catch(()=>{});
    }else await route.fulfill({status:503,json:{detail:'공개 메타데이터 제공자가 응답하지 않습니다.'}});
  });
  await page.goto('/');await page.getByLabel('작품 검색',{exact:true}).fill('old');
  await page.getByRole('button',{name:'온라인 작품 검색',exact:true}).click();await requested;
  await page.getByLabel('작품 검색',{exact:true}).fill('new');release();
  await expect(page.getByRole('button',{name:'온라인 작품 검색',exact:true})).toBeEnabled();
  await expect(page.getByRole('region',{name:'온라인 작품 검색 결과'})).toHaveCount(0);
  await page.getByRole('button',{name:'온라인 작품 검색',exact:true}).click();
  const result=page.getByRole('region',{name:'온라인 작품 검색 결과'});
  await expect(result).toContainText('온라인 작품 검색을 완료하지 못했어요.');
  await expect(result).toContainText('제공자가 응답하지 않습니다.');
  await expect(result).not.toContainText('온라인에서도 지원 범위에 맞는 작품을 확인하지 못했어요.');
  await expect(page.getByRole('button',{name:'테스트 시리즈 선택',exact:true})).toHaveCount(0);
});

test('Licensed artwork shows attribution; failed and unsafe images keep the existing artwork',async({page})=>{
  const image={role:'still' as const,role_evidence:'Film still for synthetic test',role_evidence_url:'https://commons.wikimedia.org/wiki/File:Test.svg',url:'https://upload.wikimedia.org/wikipedia/commons/test-good.svg',source_url:'https://commons.wikimedia.org/wiki/File:Test.svg',license_name:'CC BY 4.0',license_url:'https://creativecommons.org/licenses/by/4.0/',attribution:'Test artist',kind:'representative_image' as const,checked_at:'2026-11-24'};
  await localCatalog(page,()=>[
    {...sample,title:'이미지 정상',id:'wd:Q1',image},
    {...sample,title:'이미지 오류',id:'wd:Q2',image:{...image,url:'https://upload.wikimedia.org/wikipedia/commons/test-broken.svg'}},
    {...sample,title:'이미지 미확인',id:'wd:Q3',image:{...image,url:'https://example.com/unknown.jpg'}},
  ]);
  await page.route('https://upload.wikimedia.org/**',route=>route.request().url().includes('broken')?route.abort():route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="150"><rect width="100" height="150" fill="#ABCDEF"/></svg>'}));
  await page.goto('/');
  const good=page.locator('.work-card').filter({has:page.getByRole('heading',{name:'이미지 정상',exact:true})});
  // A licensed film still remains available in the credits, but is not a poster.
  await expect(good.locator('.work-scene')).toBeVisible();
  await good.locator('.work-image-credit summary').click();
  await expect(good.getByRole('img',{name:'이미지 정상 대표 이미지'})).toBeVisible();
  await expect(good).toContainText('Test artist');
  await expect(good.getByRole('link',{name:'CC BY 4.0'})).toHaveAttribute('href',image.license_url);
  for(const name of ['이미지 오류','이미지 미확인']){
    const card=page.locator('.work-card').filter({has:page.getByRole('heading',{name,exact:true})});
    if (name === '이미지 오류') await card.locator('.work-image-credit summary').click();
    await expect(card.locator('.work-art-foot')).toHaveText('CATALOG RECORD');
    await expect(card.locator('img')).toHaveCount(0);
  }
});

test('Posters use exact IDs, retain credits, and fall back independently in both layouts', async ({page}) => {
  const requests: string[] = [];
  const image = {
    role: 'poster' as const, role_evidence: 'Film poster', role_evidence_url: 'https://commons.wikimedia.org/wiki/File:Test.jpg',
    url: 'https://upload.wikimedia.org/wikipedia/commons/Example.jpg', source_url: 'https://commons.wikimedia.org/wiki/File:Test.jpg',
    license_name: 'CC BY 4.0', license_url: 'https://creativecommons.org/licenses/by/4.0/', attribution: 'Poster artist',
    kind: 'representative_image' as const, checked_at: '2026-11-24',
  };
  await localCatalog(page, () => [
    {...sample, id: 'wd:Q1', imdb_id: 'tt0000001', image},
    {...sample, id: 'wd:Q2', imdb_id: 'tt0000002', image: {...image, url: image.url + '.missing'}},
    {...sample, id: 'wd:Q3', imdb_id: 'tt0000003'},
    {...sample, id: 'wd:Q4', imdb_id: 'tt0000004/../img'},
    {...sample, id: 'wd:Q5'},
    {...sample, id: 'demo-en-1', is_demo: true, imdb_id: 'tt0000006'},
  ]);
  const poster = {contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="300"><rect width="200" height="300" fill="navy"/></svg>'};
  await page.route('https://upload.wikimedia.org/**', route => route.request().url() === image.url
    ? route.fulfill(poster) : route.abort());
  await page.route('https://images.metahub.space/**', route => {
    const path = new URL(route.request().url()).pathname;
    requests.push(path);
    return path === '/poster/medium/tt0000002/img' ? route.fulfill(poster) : route.fulfill({status:404});
  });
  await page.goto('/');
  const cards = page.locator('.work-card');
  await expect(cards.nth(0).locator('.work-poster')).toHaveAttribute('src', image.url);
  await expect(cards.nth(1).locator('.work-poster')).toHaveAttribute('data-loaded','true');
  await cards.nth(1).locator('.work-info summary').click();
  await expect(cards.nth(1).getByRole('link',{name:'IMDb'})).toHaveAttribute('href','https://www.imdb.com/title/tt0000002/');
  await expect(cards.locator('.work-scene')).toHaveCount(4);
  const posterCards = cards.filter({has:page.locator('.work-poster')});
  await expect(posterCards.locator('.illustration-label')).toHaveCount(0);
  await expect(posterCards.getByRole('tooltip', {includeHidden:true})).toHaveCount(0);
  await expect(cards.filter({has:page.locator('.work-scene')}).locator('.illustration-label')).toHaveCount(4);
  const checkIllustrationTooltip = async () => {
    const badge = cards.nth(2).locator('.illustration-label');
    const tooltip = page.getByRole('tooltip');
    await expect(badge).toContainText('일러스트');
    await expect(tooltip).toBeHidden();
    await badge.hover();
    await expect(tooltip).toBeVisible();
    await expect(tooltip).toHaveText('실제 포스터를 구할 수 없어 일러스트로 대신했어요.');
    await cards.nth(1).locator('.work-poster').hover();
    await expect(tooltip).toBeHidden();
  };
  await checkIllustrationTooltip();
  expect(requests.sort()).toEqual(['/poster/medium/tt0000002/img','/poster/medium/tt0000003/img']);
  await page.getByRole('button',{name:'목록 보기'}).click();
  await expect(cards.locator('.work-poster')).toHaveCount(2);
  await expect(cards.nth(2).locator('.work-scene')).toBeVisible();
  await checkIllustrationTooltip();
  await cards.nth(2).locator('.work-selection').click();
  await expect(cards.nth(2).locator('.work-selection')).toHaveAttribute('aria-pressed','true');
});

test.describe('Touch artwork hints', () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 780 } });

  test('Tapping an illustration never selects or deselects the work in either view', async ({ page }) => {
    await localCatalog(page, () => [sample]);
    await page.goto('/');
    const card = page.locator('.work-card').first();
    const badge = card.getByRole('button', { name: '일러스트', exact: true });
    const selection = card.locator('.work-selection');
    const tip = card.getByRole('tooltip');
    for (const view of ['카드 보기', '목록 보기']) {
      await page.getByRole('button', { name: view }).tap();
      await badge.tap();
      await expect(tip).toBeVisible();
      await expect(badge).toHaveAttribute('aria-expanded', 'true');
      await expect(selection).toHaveAttribute('aria-pressed', 'false');
      await badge.tap();
      await expect(tip).toBeHidden();
      await expect(page.locator('.selected-list li')).toHaveCount(0);

      await selection.tap();
      await badge.tap();
      await expect(tip).toBeVisible();
      await expect(selection).toHaveAttribute('aria-pressed', 'true');
      await page.getByRole('heading', { name: '작품 둘러보기' }).tap();
      await expect(tip).toBeHidden();
      await expect(page.locator('.selected-list li')).toHaveCount(1);
      await selection.tap();
      await expect(selection).toHaveAttribute('aria-pressed', 'false');
    }
  });
});

test('Search results open in a modal, continue after closing, reopen and save independently',async({page})=>{
  await page.goto('/');await page.getByRole('button',{name:'데모 체험',exact:true}).click();
  await expect(page.locator('.work-selection')).toHaveCount(3);await page.locator('.work-selection').first().click();
  await page.getByLabel('학습할 단어',{exact:true}).fill('light');
  await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();
  await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  let searchRequests = 0;
  await page.route('**/api/search',async route=>{searchRequests++;await pending;await route.continue();});
  await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
  const modal=page.getByRole('dialog',{name:'검색 결과',exact:true});
  await expect(modal).toBeVisible();await expect(modal).toContainText('단어별로 출처를 확인');
  await page.keyboard.press('Tab');
  expect(await modal.evaluate(el=>el.contains(document.activeElement))).toBe(true);
  await page.keyboard.press('Escape');await expect(modal).toHaveCount(0);
  expect(await page.evaluate(()=>document.body.style.overflow)).not.toBe('hidden');
  release();await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeEnabled();
  await page.getByRole('button',{name:'검색 결과 다시 보기'}).click();
  await expect(modal.locator('.example-card')).toHaveCount(5);
  const [first, second] = await modal.locator('.example-card').evaluateAll(cards =>
    cards.slice(0, 2).map(card => card.getBoundingClientRect().toJSON()));
  expect(second.left).toBe(first.left);
  expect(second.top).toBeGreaterThanOrEqual(first.bottom);
  const heading = modal.locator('.result-word-heading h3');
  expect(await heading.locator('.result-meaning').evaluate(el => getComputedStyle(el).fontSize))
    .toBe(await heading.locator('[lang]').evaluate(el => getComputedStyle(el).fontSize));
  await modal.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).first().click();
  await expect(modal.getByRole('button',{name:'단어장에 저장됨'})).toHaveCount(1);
  await expect(modal).toContainText('나만의 단어장에 저장했어요.');
  await modal.screenshot({path:'.cache/test-results/search-modal-desktop.png'});
  await page.mouse.click(1,1);await expect(modal).toHaveCount(0);
  await expect(page.getByRole('button',{name:'검색 결과 다시 보기'})).toBeFocused();
  const panel = page.locator('.learning-panel');
  expect(await panel.evaluate(el => {
    const scroll = el.querySelector('.learning-panel-scroll')!;
    const box = el.getBoundingClientRect(), inner = scroll.getBoundingClientRect();
    return scroll.scrollHeight > scroll.clientHeight && inner.top > box.top && inner.bottom < box.bottom && inner.right < box.right;
  })).toBe(true);
  await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
  await expect(modal.locator('.example-card')).toHaveCount(5);
  expect(searchRequests).toBe(1);
  await modal.getByRole('button',{name:'닫기',exact:true}).click();
  await page.getByRole('button',{name:/^학습장/}).first().click();
  // Repeated searches for the same words share one history row.
  const latest = page.locator('.history-row');
  await expect(latest).toHaveCount(1);
  await expect(latest).toContainText('light');
  await expect(latest).toContainText('5개 예문');
  await page.getByRole('button',{name:/^나만의 단어장/}).first().click();
  await page.getByRole('button',{name:'상세 펼치기',exact:true}).click();
  await expect(page.locator('.vocabulary-entry .example-card')).toHaveCount(1);
});

test('Mobile result modal scrolls within the screen',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');await page.getByRole('button',{name:'데모 체험',exact:true}).click();await expect(page.locator('.work-selection')).toHaveCount(3);await page.locator('.work-selection').first().click();
  await page.getByLabel('학습할 단어',{exact:true}).fill('light, run');await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();
  await expect(page.getByRole('button',{name:'이 뜻으로 확인',exact:true})).toHaveCount(2);
  for(const button of await page.getByRole('button',{name:'이 뜻으로 확인',exact:true}).all())await button.click();
  await page.getByRole('button',{name:'확정한 뜻으로 검색하기'}).click();
  const modal=page.getByRole('dialog',{name:'검색 결과',exact:true});await expect(modal.locator('.example-card')).toHaveCount(7);
  expect(await modal.evaluate(el=>{const r=el.getBoundingClientRect();const body=el.querySelector('.modal-body')!;return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&body.scrollHeight>body.clientHeight&&el.scrollHeight<=el.clientHeight+1;})).toBe(true);
  const pageScroll=await page.evaluate(()=>scrollY);
  const headingTop=await modal.locator('.modal-heading').evaluate(el=>el.getBoundingClientRect().top);
  await modal.locator('.modal-body').hover();await page.mouse.wheel(0,700);
  expect(await modal.evaluate(el => {
    const inner = el.querySelector('.modal-body')!.getBoundingClientRect(), box = el.getBoundingClientRect();
    return inner.bottom < box.bottom - 6 && inner.right < box.right - 3;
  })).toBe(true);
  await expect.poll(()=>modal.locator('.modal-body').evaluate(el=>el.scrollTop)).toBeGreaterThan(0);
  expect(await page.evaluate(()=>scrollY)).toBe(pageScroll);
  expect(await modal.locator('.modal-heading').evaluate(el=>el.getBoundingClientRect().top)).toBe(headingTop);
  expect(await page.evaluate(()=>[getComputedStyle(document.body).overflowY,getComputedStyle(document.documentElement).overflowY])).toEqual(['hidden','hidden']);
  expect(await modal.evaluate(el=>[el,...el.querySelectorAll('*')].filter(node=>{const style=getComputedStyle(node);return ['auto','scroll'].includes(style.overflowY)&&node.scrollHeight>node.clientHeight;}).length)).toBe(1);
  await modal.screenshot({path:'.cache/test-results/search-modal-mobile.png'});
  await modal.getByRole('button',{name:'나만의 단어장에 저장',exact:true}).last().click();await expect(modal.getByRole('button',{name:'단어장에 저장됨'})).toHaveCount(1);
  await modal.getByRole('button',{name:'닫기',exact:true}).click();await expect(modal).toHaveCount(0);
});
