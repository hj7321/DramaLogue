import {test,expect,type Page} from '@playwright/test';

async function prepare(page:Page,words:string){
 await page.goto('/');await page.locator('.work-selection').first().click();
 await page.getByLabel('학습할 단어',{exact:true}).fill(words);
 await page.getByRole('button',{name:'단어별 뜻 확인하기'}).click();
 await expect(page.locator('.meaning-item').first()).toBeVisible();
}

test('Single dictionary card, separate manual draft and confirmed dictionary attribution survive reload',async({page})=>{
 await prepare(page,'complicated');
 const item=page.locator('.meaning-item');
 const candidate=item.locator('.dictionary-candidates button');
 const manual=page.getByLabel('complicated의 뜻',{exact:true});
 const confirm=item.getByRole('button',{name:'이 뜻으로 확인',exact:true});
 const search=page.getByRole('button',{name:'확정한 뜻으로 검색하기'});
 await expect(candidate).toHaveCount(1);await expect(candidate).toContainText('복잡한.');
 await expect(manual).toHaveCount(0);
 await expect(item).toContainText('풀이 언어: 한국어');await expect(item).toContainText('CC BY-SA 4.0');
 await expect(search).toBeDisabled();await confirm.click();await expect(search).toBeEnabled();
 await item.getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 await expect(manual).toBeVisible();await expect(manual).toBeEmpty();await expect(manual).toBeFocused();
 await expect(candidate).toHaveAttribute('aria-pressed','false');
 await expect(search).toBeDisabled();await expect(confirm).toBeDisabled();
 await manual.fill('이해하기 복잡한');await confirm.click();await expect(search).toBeEnabled();
 await candidate.click();await expect(manual).toHaveCount(0);await expect(search).toBeDisabled();
 await expect(candidate).toHaveAttribute('aria-pressed','true');
 await item.getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 await expect(manual).toHaveValue('이해하기 복잡한');await expect(search).toBeDisabled();
 await item.getByRole('button',{name:'직접 입력 취소',exact:true}).click();await expect(manual).toHaveCount(0);
 await expect(candidate).toHaveAttribute('aria-pressed','true');await expect(search).toBeDisabled();await confirm.click();
 const sent=page.waitForRequest(request=>request.url().endsWith('/api/search')&&request.method()==='POST');
 await search.click();
 const request=await sent;expect(request.postDataJSON().term).toMatchObject({meaning:'복잡한.',meaning_source:{modified:false,original_definition:'복잡한.'}});
 const modal=page.getByRole('dialog',{name:'검색 결과',exact:true});
 await expect(modal).toContainText('복잡한.');await expect(modal).toContainText('CC BY-SA 4.0');
 await expect(modal.locator('.example-card')).toHaveCount(0);
 await modal.getByRole('button',{name:'닫기',exact:true}).click();await page.reload();
 await page.getByRole('button',{name:/^학습장/}).first().click();await page.locator('.history-open').first().click();
 await expect(page.getByRole('dialog')).toContainText('복잡한.');
 await expect(page.getByRole('dialog').getByRole('link',{name:'CC BY-SA 4.0'})).toHaveAttribute('href','https://creativecommons.org/licenses/by-sa/4.0/');
 await page.screenshot({path:'.cache/test-results/korean-dictionary-history.png'});
});

test('Custom meaning is not attributed to the dictionary and editing requires confirmation again',async({page})=>{
 await prepare(page,'complicated');
 const item=page.locator('.meaning-item');
 await item.getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 const manual=page.getByLabel('complicated의 뜻',{exact:true});
 const confirm=item.getByRole('button',{name:'이 뜻으로 확인',exact:true});
 const search=page.getByRole('button',{name:'확정한 뜻으로 검색하기'});
 await manual.fill('이해하기 복잡한');await confirm.click();await expect(search).toBeEnabled();
 await manual.fill('관계가 복잡하게 얽힌');await expect(search).toBeDisabled();await confirm.click();
 const sent=page.waitForRequest(request=>request.url().endsWith('/api/search')&&request.method()==='POST');
 await search.click();
 expect((await sent).postDataJSON().term).toMatchObject({meaning:'관계가 복잡하게 얽힌',meaning_source:null});
 const modal=page.getByRole('dialog',{name:'검색 결과',exact:true});
 await expect(modal).toContainText('직접 입력한 뜻');await expect(modal).toContainText('관계가 복잡하게 얽힌');
 await expect(modal.getByRole('link',{name:'CC BY-SA 4.0'})).toHaveCount(0);
 await modal.getByRole('button',{name:'닫기',exact:true}).click();await page.reload();
 await page.getByRole('button',{name:/^학습장/}).first().click();await page.locator('.history-open').first().click();
 await expect(page.getByRole('dialog')).toContainText('직접 입력한 뜻');
 await expect(page.getByRole('dialog').getByRole('link',{name:'CC BY-SA 4.0'})).toHaveCount(0);
});

test('Multiple words keep independent dictionary selections and reveal missing-word input only on request',async({page})=>{
 await prepare(page,'light, ran, zzzunlistedzzz');
 const items=page.locator('.meaning-item');await expect(items).toHaveCount(3);
 await expect(items.nth(0).locator('.dictionary-candidates button')).not.toHaveCount(0);
 await expect(items.nth(1)).toContainText('표제어: run');
 await expect(items.nth(2)).toContainText('이 사전에서 한국어 뜻을 찾지 못했어요.');
 await expect(items.nth(2).locator('.dictionary-candidates button')).toHaveCount(0);
 await expect(page.getByLabel('zzzunlistedzzz의 뜻',{exact:true})).toHaveCount(0);
 await items.nth(0).locator('.dictionary-candidates button').nth(1).click();
 await items.nth(0).getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
 await items.nth(1).getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
 const search=page.getByRole('button',{name:'확정한 뜻으로 검색하기'});
 await expect(search).toBeDisabled();
 await items.nth(2).getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 const manual=page.getByLabel('zzzunlistedzzz의 뜻',{exact:true});
 await expect(manual).toBeFocused();await expect(manual).toBeEmpty();
 await expect(items.nth(2).getByRole('button',{name:'이 뜻으로 확인',exact:true})).toBeDisabled();
 await manual.fill('직접 지정한 뜻');await items.nth(2).getByRole('button',{name:'이 뜻으로 확인',exact:true}).click();
 await expect(search).toBeEnabled();
 await items.nth(0).getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 await expect(page.getByLabel('light의 뜻',{exact:true})).toBeEmpty();await expect(search).toBeDisabled();
 await expect(manual).toHaveValue('직접 지정한 뜻');
 await expect(items.nth(1).getByRole('button',{name:'이 뜻으로 확인',exact:true})).toBeDisabled();
 await expect(items.nth(2).getByRole('button',{name:'이 뜻으로 확인',exact:true})).toBeDisabled();
});

test('Disconnected dictionary is distinct from missing entries and still offers explicit manual input',async({page})=>{
 await page.route('**/api/meanings',route=>route.fulfill({json:{items:[{word:'complicated',candidates:[],status:'unconnected'}]}}));
 await prepare(page,'complicated');
 const item=page.locator('.meaning-item');
 await expect(item).toContainText(/사전.*(?:연결|불러오)/);
 await expect(item).not.toContainText('이 사전에서 한국어 뜻을 찾지 못했어요.');
 await expect(page.getByLabel('complicated의 뜻',{exact:true})).toHaveCount(0);
 await item.getByRole('button',{name:'뜻 직접 입력',exact:true}).click();
 await expect(page.getByLabel('complicated의 뜻',{exact:true})).toBeFocused();
 await expect(page.getByRole('button',{name:'확정한 뜻으로 검색하기'})).toBeDisabled();
 await page.getByLabel('complicated의 뜻',{exact:true}).fill('임시 뜻');
 await item.getByRole('button',{name:'직접 입력 취소',exact:true}).click();
 await expect(page.getByLabel('complicated의 뜻',{exact:true})).toHaveCount(0);
 await expect(item.getByRole('button',{name:'이 뜻으로 확인',exact:true})).toBeDisabled();
});
