import {expect, test} from '@playwright/test';
import {readFile} from 'node:fs/promises';

test('Official Sita transcript carries the selected sense and licence through local study records', async ({page}) => {
  test.skip(process.env.SITA_LIVE_TEST !== '1', 'Explicit opt-in for the rate-limited official site');
  test.setTimeout(90_000);
  await page.goto(process.env.SITA_TEST_ORIGIN || '/');
  await page.getByLabel('작품 검색', {exact:true}).fill('Sita Sings the Blues');
  await page.locator('.work-selection').filter({hasText:'Sita Sings the Blues'}).click();
  await page.getByRole('button', {name:'작품 속 표현 둘러보기'}).click();
  const picker = page.getByRole('dialog', {name:'작품 속 표현 둘러보기'});
  await expect(picker.locator('.expression-card')).toHaveCount(2, {timeout:50_000});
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
  await candidates.filter({hasText:'빌리다'}).click();
  await page.getByRole('button', {name:'이 뜻으로 확인', exact:true}).click();
  await submit.click();
  await expect(dialog).toContainText('확인한 범위에서 이 뜻에 맞는 예문을 찾지 못했어요.');
  await expect(dialog.locator('.example-card')).toHaveCount(0);
  expect(searchRequests).toBe(2);
  await dialog.getByRole('button', {name:'닫기'}).click();
  await page.reload();
  const nav = page.getByRole('navigation', {name:'주 메뉴'});
  await nav.getByRole('button', {name:/학습장/}).click();
  await expect(page.locator('.history-row')).toHaveCount(3);
  await page.locator('.history-open').last().click();
  await expect(page.getByRole('dialog').locator('.example-card')).toContainText('CC BY-SA 3.0');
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
