import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';

// Never persist an official dialogue excerpt in a failure artifact.
test.use({trace: 'off', screenshot: 'off'});

const title = "Let's Learn English - Level 1";
const lesson = 'https://learningenglish.voanews.com/a/lets-learn-english-lesson-one/3111026.html';

async function findSeries(page: Page) {
  await page.goto(process.env.VOA_TEST_ORIGIN || '/');
  await page.getByRole('button', {name: 'VOA 작품 찾기'}).click();
  await expect(page.getByLabel('작품 검색', {exact: true})).toHaveValue('VOA');
  const card = page.locator('.work-card').filter({hasText: title});
  await expect(card.locator('.work-info summary')).toContainText('영어 전사 · 52개 회차');
  await expect(card.locator('.work-selection')).toHaveAttribute('aria-pressed', 'false');
  return card;
}

test('VOA is discoverable in the real catalog and offers reviewed meanings before a live search', async ({page}) => {
  const card = await findSeries(page);
  await expect(page.locator('.selected-list li')).toHaveCount(0);
  const media = page.getByRole('combobox', {name: '매체 유형'});
  await media.selectOption({label: '영어 학습 시리즈'});
  await page.getByRole('button', {name: '작품 검색어 지우기'}).click();
  await expect(page.locator('.work-selection')).toHaveCount(1);
  await card.locator('.work-info summary').click();
  await expect(card).toContainText('원하는 회차의 대화');
  await card.locator('.work-source-links summary').click();
  await expect(card.locator('.work-source-links a')).toHaveAttribute('href', 'https://learningenglish.voanews.com/p/5644.html');
  await card.locator('.work-selection').click();
  await expect(page.locator('.selected-section')).toContainText('meet');
  await page.getByLabel('학습할 단어', {exact: true}).fill('meet, nice to meet you');
  const lookup = page.waitForRequest('**/api/meanings');
  await page.getByRole('button', {name: '단어별 뜻 확인하기'}).click();
  expect((await lookup).postDataJSON().work_ids).toEqual(['voa:lets-learn-english-level-1']);
  const terms = page.locator('.meaning-item');
  await expect(terms.first().locator('.dictionary-candidates [aria-pressed=true]')).toContainText('만나다');
  await expect(terms.last().locator('.dictionary-candidates [aria-pressed=true]')).toContainText('만나서 반가워요');
  await expect(terms.last().locator('.dictionary-credit a').first()).toHaveAttribute('href', lesson);
  await terms.first().getByRole('button', {name: '이 뜻으로 확인'}).click();
  await expect(page.getByRole('button', {name: '확정한 뜻으로 검색하기'})).toBeDisabled();
  await terms.last().getByRole('button', {name: '이 뜻으로 확인'}).click();
  await expect(page.getByRole('button', {name: '확정한 뜻으로 검색하기'})).toBeEnabled();
  await page.getByRole('combobox', {name: /Interface language/}).selectOption('en');
  await expect(card).toContainText('English transcripts · 52 episodes');
  await expect(card).toContainText('English learning series');
  await expect(terms.last().locator('.dictionary-credit')).toContainText('Meaning in context');
  await card.locator('.work-selection').click();
  await expect(terms.last().locator('.dictionary-credit').filter({hasText: 'Meaning in context'})).toHaveCount(0);
  await page.getByRole('button', {name: 'Find the VOA series'}).click();
  await expect(page.getByRole('combobox', {name: 'Media type'})).toHaveValue('');
  await page.getByRole('button', {name: /Sources/}).first().click();
  await expect(page.locator('.connection-row').filter({hasText: 'VOA Learning English'})).toContainText(/All 52 episodes.*\d+ spoken lines/);
});

test('VOA picker switches lessons on a phone and restores a single selected episode', async ({page}) => {
  await page.setViewportSize({width: 375, height: 780});
  const card = await findSeries(page);
  await card.locator('.work-selection').click();
  const select = page.getByLabel('VOA 회차 선택', {exact: true});
  await expect(select.locator('option')).toHaveCount(52);
  await expect(page.getByRole('button', {name:'이전 회차'})).toBeDisabled();
  await page.getByRole('button', {name:'다음 회차'}).click();
  await expect(select).toHaveValue('2');
  await page.getByLabel('학습할 단어', {exact:true}).fill('roommate');
  const lookup = page.waitForRequest('**/api/meanings');
  await page.getByRole('button', {name:'단어별 뜻 확인하기'}).click();
  expect((await lookup).postDataJSON().voa_episode).toBe(2);
  await expect(page.locator('.meaning-item')).toContainText('룸메이트');
  await page.getByRole('button', {name:'이 뜻으로 확인'}).click();
  await select.selectOption('52');
  await expect(page.locator('.meaning-item')).toHaveCount(0);
  await expect(page.getByRole('button', {name:'확정한 뜻으로 검색하기'})).toBeDisabled();
  await expect(page.getByRole('button', {name:'다음 회차'})).toBeDisabled();
  await expect(page.locator('.lesson-heading a')).toHaveAttribute('href', 'https://learningenglish.voanews.com/a/lets-learn-english-lesson-52-taking-chances/3805454.html');
  await expect(page.locator('.lesson-picker')).toContainText('Taking Chances');
  await expect(page.locator('.lesson-picker')).toContainText('전하다');
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.reload();
  await expect(select).toHaveValue('52');
  await expect(select.locator('option')).toHaveCount(52);
  await page.getByRole('button', {name:'이전 회차'}).click();
  await expect(select).toHaveValue('51');
});

test.describe('Official VOA series', () => {
  test('last lesson drives recommendations, search, and history', async ({page}) => {
    test.skip(process.env.VOA_LIVE_TEST !== '1', 'Opt in to official VOA pages');
    test.setTimeout(90000);
    const card = await findSeries(page);
    await card.locator('.work-selection').click();
    await page.getByLabel('VOA 회차 선택').selectOption('52');
    const rec = page.waitForRequest('**/api/recommendations');
    await page.getByRole('button', {name:'작품 속 표현 둘러보기'}).click();
    expect((await rec).postDataJSON().voa_episode).toBe(52);
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('button', {name:'share — 전하다 선택', exact:true}).click({timeout:35000});
    await dialog.getByRole('button', {name:'고른 표현 뜻 확인하기'}).click();
    await page.getByRole('button', {name:'이 뜻으로 확인'}).click();
    const request = page.waitForRequest('**/api/search');
    await page.getByRole('button', {name:'확정한 뜻으로 검색하기'}).click();
    expect((await request).postDataJSON().voa_episode).toBe(52);
    await expect(dialog.locator('mark')).toHaveText('share');
    await expect(dialog.locator('.example-source')).toContainText('52화 · Taking Chances');
    await expect(dialog.locator('.source-link')).toHaveAttribute('href','https://learningenglish.voanews.com/a/lets-learn-english-lesson-52-taking-chances/3805454.html');
    await dialog.getByRole('button', {name:'닫기'}).click();
    await page.getByLabel('VOA 회차 선택').selectOption('1');
    await page.getByRole('navigation', {name:'주 메뉴'}).getByRole('button', {name:/학습장/}).click();
    await expect(page.locator('.history-open')).toContainText('52화 · Taking Chances');
  });

  test('a recommended phrase displays live examples but retains only the reviewed sense and sources', async ({page}) => {
    test.skip(process.env.VOA_LIVE_TEST !== '1', 'Opt in to requests to the official VOA source');
    test.setTimeout(90_000);
    const card = await findSeries(page);
    await card.locator('.work-selection').click();
    await page.getByRole('button', {name: '작품 속 표현 둘러보기'}).click();
    const picker = page.getByRole('dialog', {name: '작품 속 표현 둘러보기'});
    await expect(picker.getByRole('button', {name: 'meet — 만나다 선택', exact: true})).toBeVisible({timeout: 40_000});
    const phrase = picker.locator('.expression-card').filter({hasText: 'nice to meet you'});
    await expect(phrase.locator('.expression-evidence a')).toHaveAttribute('href', lesson);
    await phrase.getByRole('button', {name: 'nice to meet you — 만나서 반가워요 선택'}).click();
    await picker.getByRole('button', {name: '고른 표현 뜻 확인하기'}).click();
    const submit = page.getByRole('button', {name: '확정한 뜻으로 검색하기'});
    await expect(submit).toBeDisabled();
    await page.getByRole('button', {name: '이 뜻으로 확인', exact: true}).click();
    await submit.click();
    const dialog = page.getByRole('dialog', {name: '검색 결과', exact: true});
    const examples = dialog.locator('.example-card');
    await expect(examples).toHaveCount(2, {timeout: 40_000});
    await expect(examples.locator('mark')).toHaveText([/^nice to meet you$/i, /^nice to meet you$/i]);
    await expect(dialog).toContainText('애나');
    await expect(dialog).toContainText('피트');
    const first = examples.first();
    await expect(first.locator('.example-source')).toContainText('1화 · Welcome!');
    await expect(first.locator('.source-link')).toHaveAttribute('href', lesson);
    await first.getByRole('button', {name: '단어·뜻과 출처 저장'}).click();
    await expect(first.getByRole('button', {name: '단어·뜻과 출처 저장됨'})).toBeDisabled();
    await dialog.getByRole('button', {name: '닫기'}).click();
    await page.reload();
    const nav = page.getByRole('navigation', {name: '주 메뉴'});
    await nav.getByRole('button', {name: /학습장/}).click();
    await page.locator('.history-open').click();
    const history = page.getByRole('dialog', {name: '학습장 검색 기록'});
    await expect(history.locator('.example-card')).toHaveCount(2);
    await expect(history.locator('blockquote, .example-explanation, .example-context')).toHaveCount(0);
    await expect(history.locator('.retention-message').first()).toContainText('단어와 뜻, 출처만');
    await history.getByRole('button', {name: '닫기'}).click();
    const download = page.waitForEvent('download');
    await page.getByRole('button', {name: 'JSON'}).click();
    const file = await (await download).path();
    const saved = JSON.parse(await readFile(file!, 'utf8')).sessions[0];
    expect(saved.terms[0]).toMatchObject({meaning: '만나서 반가워요', meaning_source: {kind: 'reviewed', source_url: lesson}});
    for (const example of saved.results[0].selected_examples) {
      expect(example).toMatchObject({quote: '', segments: [], context: null, explanation: '', meaning: '', source_url: lesson});
    }
    await nav.getByRole('button', {name: /나만의 단어장/}).click();
    await page.getByRole('button', {name: '상세 펼치기'}).click();
    const entry = page.locator('.vocabulary-entry');
    await expect(entry).toContainText('만나서 반가워요');
    await expect(entry.locator('.source-link')).toHaveAttribute('href', lesson);
    await expect(entry.locator('blockquote, .example-explanation, .example-context')).toHaveCount(0);
  });
});
