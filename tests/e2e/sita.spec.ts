import {expect, test, type Page} from '@playwright/test';
import {readFile} from 'node:fs/promises';

async function selectSita(page:Page) {
  await page.goto(process.env.SITA_TEST_ORIGIN || '/');
  await page.getByLabel('작품 검색', {exact:true}).fill('Sita Sings the Blues');
  await page.locator('.work-selection').filter({hasText:'Sita Sings the Blues'}).click();
}

test('Typed Sita idioms show contextual meanings separately from dictionary entries before confirmation', async ({page}) => {
  await selectSita(page);
  await page.getByLabel('학습할 단어', {exact:true}).fill('by the way, right away');
  const lookup = page.waitForRequest('**/api/meanings');
  await page.getByRole('button', {name:'단어별 뜻 확인하기'}).click();
  expect((await lookup).postDataJSON().work_ids).toEqual(['wd:Q739285']);
  const terms = page.locator('.meaning-item');
  const choices = terms.first().locator('.dictionary-candidates button');
  await expect(choices.first()).toContainText('그런데');
  await expect(choices.first()).toContainText('작품 문맥 풀이');
  await expect(choices.first()).toHaveAttribute('aria-pressed', 'true');
  await expect(terms.last().locator('.dictionary-candidates button').first()).toContainText('즉시');
  await expect(terms.last().locator('.dictionary-credit')).toContainText('DramaLogue · 작품 문맥 풀이');
  const search = page.getByRole('button', {name:'확정한 뜻으로 검색하기'});
  await expect(search).toBeDisabled();
  await terms.first().getByRole('button', {name:'이 뜻으로 확인'}).click();
  await expect(search).toBeDisabled();
  await terms.last().getByRole('button', {name:'이 뜻으로 확인'}).click();
  await expect(search).toBeEnabled();
  await choices.filter({hasText:'사전 뜻'}).first().click();
  await expect(search).toBeDisabled();
  await expect(terms.first().locator('.dictionary-credit')).toContainText('사전 풀이');
  await expect(terms.first().locator('.dictionary-credit')).not.toContainText('작품 문맥 풀이');
  await page.getByRole('combobox', {name:/Interface language/}).selectOption('en');
  await expect(terms.last().locator('.dictionary-credit')).toContainText('DramaLogue · Meaning in context');
  await expect(terms.last().locator('.dictionary-credit')).not.toContainText('Dictionary');
  await page.locator('.work-selection').filter({hasText:'Sita Sings the Blues'}).click();
  await expect(terms.first().locator('.dictionary-credit')).toContainText('Dictionary definition');
  await expect(terms.last().locator('.dictionary-credit')).toHaveCount(0);
  await expect(terms.last().getByRole('button', {name:'Confirm this meaning'})).toBeDisabled();
});

test('Official Sita transcript carries the selected sense and licence through local study records', async ({page}) => {
  test.skip(process.env.SITA_LIVE_TEST !== '1', 'Explicit opt-in for the rate-limited official site');
  test.setTimeout(90_000);
  await selectSita(page);
  await page.getByRole('button', {name:'작품 속 표현 둘러보기'}).click();
  const picker = page.getByRole('dialog', {name:'작품 속 표현 둘러보기'});
  await expect(picker.locator('.expression-card').first()).toBeVisible({timeout:50_000});
  await picker.getByRole('group', {name:'학습 난이도'}).getByRole('button', {name:/^중/}).click();
  await picker.getByRole('button', {name:'hire — 고용하다 선택'}).click();
  await picker.getByRole('button', {name:'고른 표현 뜻 확인하기'}).click();
  const candidates = page.locator('.dictionary-candidates button');
  await expect(candidates.first()).toContainText('고용하다');
  await expect(page.getByRole('button', {name:'확정한 뜻으로 검색하기'})).toBeDisabled();
  await page.getByRole('button', {name:'이 뜻으로 확인', exact:true}).click();
  const submit = page.getByRole('button', {name:'확정한 뜻으로 검색하기'});
  let searchRequests = 0;
  page.on('request', request => {
    if (new URL(request.url()).pathname === '/api/search') searchRequests++;
  });
  await submit.click();
  const dialog = page.getByRole('dialog', {name:'검색 결과', exact:true});
  const card = dialog.locator('.example-card');
  await expect(card.locator('mark')).toHaveText('hire', {timeout:50_000});
  await expect(card).toContainText('출처 원문 확인');
  await expect(card.locator('.example-context')).toContainText('새 스튜디오');
  await expect(card).not.toContainText(/타임스탬프|영상 재생 시점/);
  const colors = await card.locator('.example-badges .badge').evaluateAll(badges =>
    badges.map(badge => getComputedStyle(badge).backgroundColor));
  expect(new Set(colors).size).toBe(2);
  await expect(card).toContainText('CC BY-SA 3.0');
  await card.getByRole('button', {name:'나만의 단어장에 저장'}).click();
  await expect(card.getByRole('button', {name:'단어장에 저장됨'})).toBeVisible();
  await dialog.getByRole('button', {name:'닫기'}).click();
  await submit.click();
  await expect(card.locator('mark')).toHaveText('hire');
  expect(searchRequests).toBe(1);
  await dialog.getByRole('button', {name:'닫기'}).click();
  const nav = page.getByRole('navigation', {name:'주 메뉴'});
  await nav.getByRole('button', {name:/학습장/}).click();
  await expect(page.locator('.history-row')).toHaveCount(1);
  await page.locator('.history-open').click();
  await expect(page.getByRole('dialog').locator('.example-card')).toContainText('CC BY-SA 3.0');
  await page.getByRole('dialog').getByRole('button', {name:'닫기'}).click();
  await nav.getByRole('button', {name:'학습하기'}).click();
  await candidates.filter({hasText:'빌리다'}).click();
  await page.getByRole('button', {name:'이 뜻으로 확인', exact:true}).click();
  await submit.click();
  await expect(dialog).toContainText('확인한 범위에서 이 뜻에 맞는 예문을 찾지 못했어요.');
  await expect(dialog.locator('.example-card')).toHaveCount(0);
  expect(searchRequests).toBe(2);
  await dialog.getByRole('button', {name:'닫기'}).click();
  await page.reload();
  await nav.getByRole('button', {name:/학습장/}).click();
  await expect(page.locator('.history-row')).toHaveCount(1);
  await expect(page.locator('.history-open')).toContainText('빌리다');
  await page.locator('.history-open').click();
  await expect(page.getByRole('dialog')).toContainText('확인한 범위에서 이 뜻에 맞는 예문을 찾지 못했어요.');
  await expect(page.getByRole('dialog').locator('.example-card')).toHaveCount(0);
  await page.getByRole('dialog').getByRole('button', {name:'닫기'}).click();
  await nav.getByRole('button', {name:/나만의 단어장/}).click();
  await page.getByRole('button', {name:'상세 펼치기'}).click();
  await expect(page.locator('.vocabulary-entry')).toContainText('한국어 번역 DramaLogue');
  for (const format of ['Markdown','CSV']) {
    const downloadEvent = page.waitForEvent('download');
    await page.getByRole('button', {name:format, exact:true}).click();
    const path = await (await downloadEvent).path();
    const content = await readFile(path!, 'utf8');
    expect(content).toContain('creativecommons.org/licenses/by-sa/3.0/');
    expect(content).toContain('sitasingstheblues.com/transcript/');
    expect(content).toContain('한국어 번역 DramaLogue');
  }
});

test('A Sita idiom selected from the picker requires confirmation and retains contextual credit', async ({page}) => {
  test.skip(process.env.SITA_LIVE_TEST !== '1', 'Explicit opt-in for the rate-limited official site');
  test.setTimeout(90_000);
  await selectSita(page);
  await page.getByRole('button', {name:'작품 속 표현 둘러보기'}).click();
  const picker = page.getByRole('dialog', {name:'작품 속 표현 둘러보기'});
  await expect(picker.getByRole('button', {name:'right away — 즉시 선택'})).toBeVisible({timeout:50_000});
  const year = picker.locator('.expression-card').filter({has:page.getByRole('button', {name:'year — 해 선택'})});
  await expect(year.locator('.expression-evidence a')).toHaveCount(1);
  await expect(year.locator('.expression-evidence a')).toContainText('5개 예문');
  await picker.getByRole('group', {name:'표현 종류'}).getByRole('button', {name:'숙어', exact:true}).click();
  await picker.getByRole('group', {name:'학습 난이도'}).getByRole('button', {name:/^중/}).click();
  await picker.getByRole('button', {name:'by the way — 그런데 선택'}).click();
  await picker.getByRole('button', {name:'고른 표현 뜻 확인하기'}).click();
  await expect(page.locator('.dictionary-candidates button[aria-pressed="true"]')).toContainText('그런데');
  const submit = page.getByRole('button', {name:'확정한 뜻으로 검색하기'});
  await expect(submit).toBeDisabled();
  await page.getByRole('button', {name:'이 뜻으로 확인', exact:true}).click();
  await submit.click();
  const results = page.getByRole('dialog', {name:'검색 결과', exact:true});
  await expect(results.locator('.example-card mark').first()).toHaveText(/by the way/i, {timeout:50_000});
  await expect(results.locator('.dictionary-credit')).toContainText('DramaLogue · 작품 문맥 풀이');
  await expect(results.locator('.dictionary-credit')).toContainText('CC BY-SA 3.0');
  await results.getByRole('button', {name:'닫기'}).click();
  await page.getByRole('navigation', {name:'주 메뉴'}).getByRole('button', {name:/학습장/}).click();
  await page.locator('.history-open').click();
  const credit = page.getByRole('dialog').locator('.dictionary-credit');
  await expect(credit).toContainText('DramaLogue · 작품 문맥 풀이');
  await expect(credit).not.toContainText('사전 풀이');
});

test('Sita returns five year examples and highlights the inflected phrase as a unit', async ({page}) => {
  test.skip(process.env.SITA_LIVE_TEST !== '1', 'Explicit opt-in for the rate-limited official site');
  test.setTimeout(90_000);
  await selectSita(page);
  await page.getByLabel('학습할 단어', {exact:true}).fill('year, take care of');
  await page.getByRole('button', {name:'단어별 뜻 확인하기'}).click();
  const terms = page.locator('.meaning-item');
  await expect(terms.last().locator('.dictionary-candidates button').first()).toContainText('돌보다');
  await terms.first().getByRole('button', {name:'이 뜻으로 확인'}).click();
  await terms.last().getByRole('button', {name:'이 뜻으로 확인'}).click();
  await page.getByRole('button', {name:'확정한 뜻으로 검색하기'}).click();
  const blocks = page.getByRole('dialog', {name:'검색 결과', exact:true}).locator('.result-block');
  // The modal publishes each word as soon as its response arrives.
  await expect(blocks).toHaveCount(2, {timeout:50_000});
  await expect(blocks.first().locator('.example-card')).toHaveCount(5);
  await expect(blocks.last().locator('.example-card mark')).toHaveText('taken care of');
  await expect(blocks.last().locator('.example-badges')).toContainText('활용형 일치');
  await expect(blocks.last().locator('.example-context')).toContainText('카이케이');
});
