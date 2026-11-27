import { expect, test, type Page } from '@playwright/test';

async function expectNoHorizontalOverflow(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true);
}

test('Desktop floating navigation stays centered and visible while scrolling', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/');
  await expect(page.locator('.work-selection').first()).toBeVisible();

  const header = page.locator('.floating-header');
  const navigation = header.getByRole('navigation', { name: '주 메뉴' });
  await expect(navigation).toBeVisible();
  await expect(navigation.getByRole('button')).toHaveCount(4);
  await expect(header.getByRole('button', { name: '메뉴 열기', exact: true })).toBeHidden();
  await expect(header).toHaveCSS('position', 'fixed');

  const before = await header.boundingBox();
  expect(before).not.toBeNull();
  expect(before!.x).toBeGreaterThan(0);
  expect(before!.y).toBeGreaterThan(0);
  expect(Math.abs(before!.x + before!.width / 2 - 720)).toBeLessThan(2);
  const main = await page.getByRole('main').boundingBox();
  expect(main).not.toBeNull();
  expect(Math.abs(main!.x + main!.width / 2 - 720)).toBeLessThan(2);

  await page.evaluate(() => window.scrollTo(0, 900));
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(100);
  const after = await header.boundingBox();
  expect(after).not.toBeNull();
  expect(Math.abs(after!.y - before!.y)).toBeLessThan(1);
  await navigation.getByRole('button', { name: /^학습장/ }).click();
  await expect(page.getByRole('heading', { name: /학습장$/, level: 1 })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

for (const width of [390, 320]) {
  test(`Mobile ${width}px header exposes logo and hamburger with accessible navigation`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto('/');
    const header = page.locator('.floating-header');
    const navigation = header.getByRole('navigation', { name: '주 메뉴' });
    const toggle = header.getByRole('button', { name: '메뉴 열기', exact: true });

    await expect(header.getByRole('button', { name: 'DramaLogue 학습 홈', exact: true })).toBeVisible();
    await expect(toggle).toBeVisible();
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await expect(navigation).toBeHidden();
    await expect(header.getByRole('button')).toHaveCount(2);
    await expectNoHorizontalOverflow(page);

    await toggle.click();
    await expect(navigation).toBeVisible();
    await expect(header.getByRole('button', { name: '메뉴 닫기', exact: true })).toHaveAttribute('aria-expanded', 'true');
    await expect(navigation.getByRole('button')).toHaveCount(4);
    await page.keyboard.press('Escape');
    await expect(navigation).toBeHidden();
    await expect(toggle).toBeFocused();

    await toggle.click();
    await navigation.getByRole('button', { name: /^나만의 단어장/ }).click();
    await expect(page.getByRole('heading', { name: '나만의 단어장', exact: true })).toBeVisible();
    await expect(navigation).toBeHidden();
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await expectNoHorizontalOverflow(page);

    await toggle.click();
    await navigation.getByRole('button', { name: '출처 · 설정', exact: true }).click();
    await expect(page.getByRole('heading', { name: /KOFA 소장자료 찾기/ })).toBeVisible();
    await expectNoHorizontalOverflow(page);
  });
}

test('Logo uses the supplied bold font while the page has a lighter downward sky gradient', async ({ page }) => {
  await page.goto('/');
  const logo = page.locator('.floating-header .brand-wordmark');
  await expect(logo).toHaveText('DramaLogue');
  await expect(logo).toHaveCSS('font-weight', '700');
  const typography = await logo.evaluate(async (element) => {
    await document.fonts.ready;
    const style = getComputedStyle(element);
    const family = style.fontFamily.split(',')[0].trim().replace(/["']/g, '');
    return {
      family,
      body: getComputedStyle(document.body).fontFamily,
      loaded: [...document.fonts].some(face => face.family.replace(/["']/g, '') === family && face.status === 'loaded'),
    };
  });
  expect(typography.family).toMatch(/PyeongChangPeace/i);
  expect(typography.loaded).toBe(true);
  expect(typography.body).not.toContain(typography.family);

  const gradient = await page.evaluate(() => {
    const elements = [document.querySelector('.app-shell'), document.body, document.documentElement];
    return elements.filter((element): element is Element => !!element)
      .map(element => getComputedStyle(element).backgroundImage)
      .find(background => background.includes('linear-gradient')) ?? '';
  });
  expect(gradient).toContain('linear-gradient');
  // CSSOM omits the default downward direction when serializing 180deg.
  expect(gradient).toMatch(/^linear-gradient\((?:(?:180deg|to bottom),\s*)?rgba?\(/);
  const colors = [...gradient.matchAll(/rgba?\(([^)]+)\)/g)]
    .map(match => match[1].split(/[\s,/]+/).filter(Boolean).map(Number));
  expect(colors.length).toBeGreaterThanOrEqual(2);
  const first = colors[0];
  const last = colors[colors.length - 1];
  expect(first[2]).toBeGreaterThan(first[0]);
  expect(first[1]).toBeGreaterThan(first[0]);
  // The reference uses a brighter cyan instead of the former muted blue.
  expect(first[0]).toBeGreaterThan(100);
  expect(first[1]).toBeGreaterThan(200);
  expect(last.slice(0, 3).reduce((sum, channel) => sum + channel, 0))
    .toBeGreaterThan(first.slice(0, 3).reduce((sum, channel) => sum + channel, 0));
});
