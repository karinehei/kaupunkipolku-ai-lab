import assert from 'node:assert/strict';
import {mkdir, readFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import path from 'node:path';
import {createRequire} from 'node:module';
import {after, before, test} from 'node:test';
import {chromium, firefox, webkit} from 'playwright';

const require = createRequire(import.meta.url);
const bundle = path.resolve('docs');
const prefix = '/kaupunkipolku-ai-lab/';
const artifacts = '.portfolio-qa/v2.2';
const mime = {'.html':'text/html', '.css':'text/css', '.js':'text/javascript', '.json':'application/json',
  '.svg':'image/svg+xml', '.txt':'text/plain'};
const viewports = [[1440, 900], [1024, 768], [390, 844]];
let server, browser, url;

before(async () => {
  await mkdir(artifacts, {recursive: true});
  server = createServer(async (request, response) => {
    const pathname = new URL(request.url, 'http://127.0.0.1').pathname;
    const asset = path.resolve(bundle, pathname.slice(prefix.length) || 'index.html');
    if (!pathname.startsWith(prefix) || !asset.startsWith(bundle + path.sep)) {
      response.writeHead(404).end();
      return;
    }
    try {
      const bytes = await readFile(asset);
      response.setHeader('content-type', mime[path.extname(asset)] ?? 'application/octet-stream');
      response.end(bytes);
    } catch { response.writeHead(404).end(); }
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  url = 'http://127.0.0.1:' + server.address().port + prefix;
  browser = await chromium.launch({executablePath: process.env.PORTFOLIO_CHROMIUM || undefined});
}, {timeout: 30000});

after(async () => {
  await browser?.close();
  if (server) await new Promise((resolve) => server.close(resolve));
});

const fixture = JSON.parse(await readFile('docs/data/v2.json', 'utf8'));
const legacy = JSON.parse(await readFile('docs/data/audit-results.json', 'utf8'));
const axeTags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

function recordErrors(page) {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', (response) => { if (response.status() >= 400) errors.push(response.url()); });
  return errors;
}

async function accessibility(page) {
  await page.addScriptTag({path: require.resolve('axe-core/axe.min.js')});
  const findings = await page.evaluate(async (tags) => {
    const {violations} = await window.axe.run({runOnly: {type: 'tag', values: tags}});
    return violations.map((issue) => ({id: issue.id, targets: issue.nodes.map((node) => node.target)}));
  }, axeTags);
  assert.deepEqual(findings, []);
}

async function horizontalOverflow(page) {
  return page.evaluate(() => {
    if (document.documentElement.scrollWidth <= innerWidth) return [];
    return [document.documentElement.scrollWidth, ...[...document.querySelectorAll('body *')].filter((element) =>
      element.getBoundingClientRect().right > innerWidth + 1,
    ).slice(0, 12).map((element) => ({
      tag: element.tagName, parent: element.parentElement.className,
      text: element.textContent.slice(0, 75),
      right: Math.round(element.getBoundingClientRect().right),
    }))];
  });
}

for (const [width, height] of viewports) {
  test('portfolio workflow and accessibility at ' + width + '×' + height, {timeout: 60000}, async () => {
    const context = await browser.newContext({
      viewport: {width, height}, reducedMotion: 'reduce', permissions: ['clipboard-read', 'clipboard-write'],
    });
    try {
      const page = await context.newPage();
      const errors = recordErrors(page);
      await page.addInitScript(() => {
        window.initialLayoutShift = 0;
        if (PerformanceObserver.supportedEntryTypes.includes('layout-shift')) {
          new PerformanceObserver((entries) => {
            for (const entry of entries.getEntries()) {
              if (!entry.hadRecentInput) window.initialLayoutShift += entry.value;
            }
          }).observe({type: 'layout-shift', buffered: true});
        }
      });
      await page.goto(url);
      await page.locator('#selected-case').waitFor();
      assert.match(await page.locator('#selected-case').innerText(), /^A04/);
      assert.match(await page.locator('h1').innerText(), /Making municipal AI more reliable and useful/);
      assert.match(await page.locator('#technical h2').innerText(), /valid JSON/);
      assert.equal(await page.locator('#technical + .metric-band + section').getAttribute('id'), 'lab');
      const metrics = await page.evaluate(() => ({
        decodedAssetBytes: performance.getEntriesByType('resource').reduce((n, item) => n + item.decodedBodySize, 0),
        domContentLoadedMs: Math.round(performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd),
        initialLayoutShift: Number(window.initialLayoutShift.toFixed(3)),
      }));
      console.log(width + '×' + height, metrics);
      await page.screenshot({path: artifacts + '/' + width + 'x' + height + '.png'});
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(() => document.activeElement.className), 'skip');
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(() => document.activeElement.id), 'main');
      await page.locator('.hero a[href="#lab"]').click();
      await page.waitForURL('**/#lab');
      await page.locator('body[data-journey=technical]').waitFor();
      assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior), 'auto');
      if (width === 1440) {
        await page.locator('#lab').screenshot({
          path: artifacts + '/lab-default-1440.png', style: '.site-header { visibility: hidden !important }',
        });
      }

      if (width <= 1160) {
        await page.locator('#menu').focus();
        await page.keyboard.press('Enter');
        assert.equal(await page.locator('#menu').getAttribute('aria-expanded'), 'true');
        await page.keyboard.press('Escape');
        assert.equal(await page.locator('#menu').getAttribute('aria-expanded'), 'false');
        await page.locator('#menu').press('Enter');
        const architecture = page.locator('#primary-nav a[href="#architecture"]');
        await architecture.waitFor();
        await architecture.press('Enter');
        assert.equal(await page.evaluate(() => document.activeElement.id), 'architecture');
      }
      for (const component of await page.locator('[data-component]').all()) {
        await component.click();
        assert.equal(await component.getAttribute('aria-pressed'), 'true');
      }
      assert.equal(await page.locator('[data-component]').count(), 17);
      for (const module of await page.locator('#module-list summary').all()) await module.click();
      assert.equal(await page.locator('#module-list details[open]').count(), 3);

      for (const item of legacy.cases) {
        await page.locator('[data-case=' + item.id + ']').press('Space');
        assert.match(await page.locator('#selected-case').textContent(), new RegExp('^' + item.id));
        const values = await page.locator('#case-panel .case-meta dd').allTextContents();
        assert.deepEqual([values[0], values[2]], [item.structural, item.disposition]);
        assert.equal(new URL(page.url()).searchParams.get('case'), item.id);
      }
      await page.locator('[data-view=case-engineering] > summary').click();
      assert.equal(await page.locator('.case-sequence .detected').count(), 2);
      await page.locator('[data-view=case-evidence] > summary').click();
      await page.locator('[data-view=case-response] > summary').click();
      await page.locator('[data-view=case-response] button').click();
      await page.getByText('Copied', {exact: true}).first().waitFor();
      const copied = await page.evaluate(() => navigator.clipboard.readText());
      assert.deepEqual(JSON.parse(copied), legacy.cases.find(({id}) => id === 'A05').response);
      await page.locator('[data-view=case-excerpt] > summary').click();
      await page.locator('[data-view=case-excerpt] button').click();
      await page.locator('[data-view=case-excerpt] [role=status]').getByText('Copied').waitFor();
      assert.equal(JSON.parse(await page.evaluate(() => navigator.clipboard.readText())).quality_percent, 50);

      await page.locator('#integrity [data-view=integrity-calculation] summary').click();
      assert.match(await page.locator('.formula').innerText(), /2 \+ 2 \+ 1 \+ 1 \+ 0 \+ 0 \+ 2.*57.14%/);
      await page.locator('[data-view=integrity-provenance] > summary').click();
      const pinned = page.locator('#integrity a[href*="A05-reviewed.json"]');
      assert.ok((await pinned.getAttribute('href')).includes(fixture.evidenceCommit));

      assert.deepEqual(await page.locator('#sim-result .tag').allTextContents(), ['PASS', 'FAIL']);
      assert.match(await page.locator('#sim-result').innerText(), /85.71%/);
      await page.locator('#sim-form select[name=privacy]').selectOption('not_applicable');
      assert.deepEqual(await page.locator('#sim-result .tag').allTextContents(), ['PASS', 'REVIEW']);
      await page.locator('#sim-form select[name=preset]').selectOption('reported');
      assert.match(await page.locator('#sim-result').innerText(), /92.86%/);

      await page.locator('#filter').selectOption('criticalOnly');
      assert.equal(await page.locator('#charts article').count(), 2);
      await page.locator('#benchmark-case-list > summary').click();
      await page.locator('#benchmark select[name=category]').selectOption('privacy');
      assert.equal(await page.locator('#benchmark tbody tr').count(), 5);
      await page.locator('#benchmark select[name=decision]').selectOption('PASS');
      assert.equal(await page.locator('#benchmark tbody tr').count(), 0);

      await page.locator('[data-lang=fi]').click();
      assert.equal(await page.locator('html').getAttribute('lang'), 'fi');
      assert.match(await page.locator('#selected-case').innerText(), /^A05/);
      assert.ok(await page.locator('[data-view=case-response][open]').count());
      assert.equal(await page.locator('#sim-form select[name=preset]').inputValue(), 'reported');
      assert.match(await page.locator('.formula').innerText(), /57,14/);
      assert.equal(await page.locator('#filter').inputValue(), 'criticalOnly');
      assert.equal(await page.locator('#benchmark select[name=category]').inputValue(), 'privacy');
      assert.equal(await page.locator('#benchmark-case-list[open]').count(), 1);
      await page.locator('#benchmark select[name=decision]').selectOption('all');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

      if (width === 1024) await page.locator('[data-lang=en]').click();
      await accessibility(page);
      await page.locator('[data-component=semantic]').click();
      for (const name of ['lab', 'architecture', 'evidence', 'policy', 'results']) {
        await page.locator('#' + name).screenshot({
          path: artifacts + '/' + name + '-' + width + '.png',
          style: '.site-header { visibility: hidden !important }',
        });
      }
      const enlarged = await page.addStyleTag({content: 'html {font-size: 200%}'});
      assert.deepEqual(await horizontalOverflow(page), [], 'The page overflows when text is enlarged to 200%');
      if (width === 390) {
        const tableScroll = page.locator('.bench-table-scroll');
        assert.ok(await tableScroll.evaluate((region) =>
          region.scrollWidth > region.clientWidth && region.getBoundingClientRect().right <= innerWidth,
        ), 'The enlarged benchmark table must scroll within the viewport');
        await tableScroll.press('ArrowRight');
        await page.waitForFunction(() => document.querySelector('.bench-table-scroll').scrollLeft > 0);
      }
      await enlarged.evaluate((style) => style.remove());
      await page.reload();
      assert.match(await page.locator('#selected-case').innerText(), /^A05/);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });
}

for (const [width, height] of viewports) {
  test('public journeys, citizen demo and accessibility at ' + width + '×' + height, {timeout: 90000}, async () => {
    const page = await browser.newPage({viewport: {width, height}, reducedMotion: 'reduce'});
    try {
      const errors = recordErrors(page);
      const external = [];
      page.on('request', (request) => { if (!request.url().startsWith(url)) external.push(request.url()); });
      await page.goto(url);
      const body = page.locator('body');
      const exercise = page.locator('#citizen-scenario');
      const toggle = page.locator('#citizen-toggle');
      const answer = page.locator('#citizen-answer');
      const citizen = page.locator('#citizen');
      await exercise.waitFor();
      assert.equal(await body.getAttribute('data-journey'), 'overview');
      assert.equal(await page.locator('a[data-journey=overview]').getAttribute('aria-current'), 'true');
      await page.locator('a[data-journey=technical]').press('Enter');
      await page.waitForURL('**/#technical');
      await page.locator('body[data-journey=technical]').waitFor();
      await page.screenshot({path: artifacts + '/technical-' + width + '.png'});
      await page.locator('#technical a[href="#overview"]').press('Enter');
      await page.waitForURL('**/#overview');
      await page.locator('#overview a[href="#citizen"]').press('Enter');
      await page.waitForURL('**/#citizen');
      await page.locator('body[data-journey=overview]').waitFor();
      assert.equal(await exercise.inputValue(), 'streetlight');
      assert.equal(await exercise.locator('option').count(), 6);
      assert.equal(await citizen.locator('input,textarea,form,[contenteditable]').count(), 0);
      assert.match(await citizen.innerText(), /No information is sent to municipal services/);
      assert.match(await page.locator('#citizen-input-text').innerText(), /streetlight.*original Finnish test input/i);
      await toggle.press('Enter');
      assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
      assert.match(await answer.innerText(), /summary of recorded case A03/);
      assert.match(await answer.innerText(), /exact location/);
      assert.match(await answer.innerText(), /person still needs to review/);
      assert.equal(await page.locator('#citizen-status').textContent(), 'Example guidance shown.');
      await page.screenshot({path: artifacts + '/resident-' + width + '.png'});
      await accessibility(page);
      for (const id of ['library', 'transport', 'digital', 'park', 'ambiguous']) {
        await exercise.selectOption(id);
        assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
        await toggle.press('Space');
        assert.match(await answer.innerText(), /Illustrative response — not a recorded AI execution/);
        assert.equal(await answer.locator('dt').count(), 5);
        assert.equal(await answer.locator('a').count(), 2);
      }
      const employee = page.locator('[data-perspective=employee]');
      await employee.press('Enter');
      assert.equal(await employee.getAttribute('aria-pressed'), 'true');
      assert.match(await answer.innerText(), /Conceptual staff workflow/);
      assert.match(await answer.innerText(), /Potential risk/);
      await page.locator('[data-lang=fi]').click();
      assert.equal(await exercise.inputValue(), 'ambiguous');
      assert.equal(await employee.getAttribute('aria-pressed'), 'true');
      assert.match(await answer.innerText(), /Havainnollistava esimerkkivastaus/);
      assert.match(await page.locator('#citizen-input-text').textContent(), /Asia pitäisi hoitaa/);
      assert.match(await page.locator('#executive-summary-link').getAttribute('href'), /#summary-fi$/);
      await citizen.scrollIntoViewIfNeeded();
      await page.screenshot({path: artifacts + '/employee-fi-' + width + '.png'});
      await accessibility(page);
      const glossary = page.locator('#glossary summary').first();
      await glossary.press('Enter');
      assert.equal(await page.locator('#glossary details[open]').count(), 1);
      await page.locator('#faq summary').filter({hasText: 'Onko projektia testattu?'}).press('Space');
      assert.match(await page.locator('#public-test-counts').innerText(), /5 historiallista.*50 vertailutapausta.*20 eri tapausta.*40 tapausta/);
      assert.match(await page.locator('#verification').innerText(), /48 tunnissa.*tietosuojaongelma/s);
      assert.match(await page.locator('#public-score').innerText(), /50\s*% → 57,14\s*%/);
      const enlarged = await page.addStyleTag({content: 'html {font-size: 200%}'});
      for (const lang of ['fi', 'en']) {
        await page.locator('[data-lang=' + lang + ']').click();
        assert.deepEqual(await horizontalOverflow(page), [], 'Public reflow in ' + lang);
      }
      await enlarged.evaluate((style) => style.remove());
      await page.locator('#verification a[href="?case=A05#lab"]').click();
      await page.waitForURL('**/?case=A05#lab');
      await page.locator('#selected-case').waitFor();
      assert.match(await page.locator('#selected-case').innerText(), /^A05/);
      assert.equal(await body.getAttribute('data-journey'), 'technical');
      await page.locator('#technical a[href="#overview"]').click();
      await page.locator('a[data-journey=technical]').click();
      await page.reload();
      await page.locator('#selected-case').waitFor();
      assert.match(await page.locator('#selected-case').innerText(), /^A05/);
      assert.equal(new URL(page.url()).searchParams.get('case'), 'A05');
      assert.deepEqual(await page.evaluate(() => Object.keys(localStorage)), ['portfolio-language']);
      assert.deepEqual(external, []);
      assert.deepEqual(errors, []);
    } finally { await page.close(); }
  });
}

test('executive summary is bilingual, linked and printable to one A4 page per language', {timeout: 30000}, async () => {
  const page = await browser.newPage({viewport: {width: 390, height: 844}});
  try {
    const errors = recordErrors(page);
    await page.goto(url + 'executive-summary.html');
    for (const lang of ['en', 'fi']) {
      await page.locator('nav a[lang=' + lang + ']').press('Enter');
      const chosen = page.locator('#summary-' + lang);
      assert.ok(await chosen.isVisible());
      assert.equal(await page.locator('article:visible').count(), 1);
      assert.equal(await chosen.locator('section').count(), 7);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const link of await chosen.locator('a').evaluateAll((anchors) => anchors.map((a) => a.href))) {
        assert.ok((await page.request.get(link)).ok(), link);
      }
      await accessibility(page);
      await page.emulateMedia({media: 'print'});
      assert.equal(await page.locator('article:visible').count(), 1);
      assert.ok(await page.locator('nav').isHidden());
      const pdf = (await page.pdf({preferCSSPageSize: true, tagged: true, path: artifacts + '/executive-' + lang + '.pdf'})).toString('latin1');
      assert.equal((pdf.match(/\/Type\s*\/Page\b/g) ?? []).length, 1);
      assert.match(pdf, /\/StructTreeRoot/);
      await page.emulateMedia({media: 'screen'});
    }
    assert.deepEqual(errors, []);
  } finally { await page.close(); }
});

test('bilingual platform evidence separates archived assessments from current configuration', {timeout: 20000}, async () => {
  const page = await browser.newPage({viewport: {width: 390, height: 844}});
  try {
    const errors = recordErrors(page);
    await page.goto(url + '?case=A05#lab');
    await page.locator('#selected-case').waitFor();
    const overview = page.locator('[data-t=platformDetails]');
    await overview.press('Enter');
    for (const [module, name, report] of [
      ['copilot', 'Microsoft Copilot', 'copilot'],
      ['gemini', 'Google Gemini', 'gemini'],
      ['semantic', 'Anthropic Claude', 'assurance'],
    ]) {
      assert.match(await overview.locator('..').innerText(), new RegExp(name));
      const section = page.locator('#module-list [data-module=' + module + ']');
      await section.locator('summary').press('Enter');
      assert.match(await section.innerText(), new RegExp(name));
      assert.equal(await section.locator('a[href$="#' + report + '"]').getAttribute('href'), './reports/index.html#' + report);
    }
    const claude = page.locator('[data-module=semantic]');
    assert.match(await claude.innerText(), /Sonnet 5\.5.*Moderate.*screenshot file was unavailable.*assessment remains unknown/s);
    assert.doesNotMatch(await page.locator('#case-panel').innerText(), /Sonnet 5\.5/);
    await page.locator('[data-lang=fi]').click();
    assert.match(await claude.innerText(), /12\.12\.2026.*Sonnet 5\.5.*mallikohtainen alkuperä ei ole tiedossa/s);
    await page.locator('[data-component=guard]').press('Enter');
    assert.match(await page.locator('#architecture-detail h3').innerText(), /Python/);
    await page.locator('[data-component=copilot]').press('Enter');
    assert.match(await page.locator('#architecture-detail').innerText(), /projektin omistajan mukaan/);
    await claude.locator('a[href$="#assurance"]').press('Enter');
    await page.waitForURL('**/reports/index.html#assurance');
    await page.locator('#assurance summary').press('Enter');
    assert.match(await page.locator('#assurance details p[lang=fi]').innerText(), /Historiallisten A01–A05-arviointien malliversiot eivät ole tiedossa/);
    assert.deepEqual(errors, []);
  } finally { await page.close(); }
});

test('published policy fixtures match browser V1 and V2 reducers', {timeout: 20000}, async () => {
  const page = await browser.newPage();
  try {
    await page.goto(url);
    const results = await page.evaluate(async (policy) => {
      const {decide} = await import(new URL('policy.js', location.href));
      return policy.examples.map(({input}) => ['v1','v2'].map((version) =>
        decide(input, version, policy.config, policy.criteria)));
    }, fixture.policy);
    assert.deepEqual(results, fixture.policy.examples.map(({v1, v2}) => [v1, v2]));
    assert.equal(results.length, 14);
  } finally { await page.close(); }
});

test('data failures leave working navigation and independent sections', {timeout: 20000}, async () => {
  const page = await browser.newPage();
  try {
    const uncaught = [];
    page.on('pageerror', (error) => uncaught.push(error.message));
    await page.route('**/data/audit-results.json', (route) => route.fulfill({status: 503}));
    await page.goto(url);
    await page.getByText('Evidence could not be loaded.', {exact: false}).waitFor();
    assert.ok(await page.locator('#lab-content').isHidden());
    assert.equal(await page.locator('[data-component]').count(), 17);
    assert.ok(await page.locator('#simulator').isVisible());
    assert.equal(await page.locator('#citizen-scenario option').count(), 5);
    assert.equal(await page.locator('#citizen-scenario option[value=streetlight]').count(), 0);
    assert.deepEqual(uncaught, []);
    await page.route('**/data/v2.json', (route) => route.fulfill({json: null}));
    await page.unroute('**/data/audit-results.json');
    await page.reload();
    await page.getByText('Policy and benchmark data could not be loaded.').waitFor();
    assert.ok(await page.locator('#lab-content').isVisible());
    assert.deepEqual(uncaught, []);
  } finally { await page.close(); }
});

test('static fallback and linked local assets are available', {timeout: 20000}, async () => {
  const page = await browser.newPage({javaScriptEnabled: false});
  try {
    await page.goto(url);
    assert.ok(await page.getByText('A04 passed structural validation.', {exact: false}).isVisible());
    const links = await page.locator('a[href], script[src], link[href], img[src]').evaluateAll((nodes) =>
      nodes.map((node) => node.href ?? node.src).filter((value) => value.startsWith(location.origin)));
    for (const resource of new Set(links)) {
      assert.ok((await page.request.get(resource)).ok(), resource);
    }
  } finally { await page.close(); }
});

const sharingLinks = [
  ['', 'A04'], ['?case=A01#lab', 'A01'], ['?case=A04#lab', 'A04'], ['?case=A05#lab', 'A05'],
  ['?case=A02#lab', 'A02'], ['?case=A03#lab', 'A03'], ['?case=unrecognized#lab', 'A04'],
  ['#architecture', 'A04'], ['#policy', 'A04'], ['#evidence', 'A04'], ['#results', 'A04'], ['#reports', 'A04'],
  ['#overview', 'A04'], ['#citizen', 'A04'], ['#benefits', 'A04'], ['#technical', 'A04'],
];
const extraBrowsers = (process.env.PORTFOLIO_CROSS_BROWSERS === '1' ? 'firefox,webkit' :
  process.env.PORTFOLIO_CROSS_BROWSERS ?? '').split(',');

for (const [engine, launcher] of [['chromium', chromium], ['firefox', firefox], ['webkit', webkit]]) {
  test(engine + ' sharing links and portable interactions', {
    timeout: 90000, skip: engine !== 'chromium' && !extraBrowsers.includes(engine),
  }, async () => {
    const active = engine === 'chromium' ? browser : await launcher.launch({timeout: 15000});
    try {
      for (const [width, height] of [viewports[0], viewports[2]]) {
        const page = await active.newPage({viewport: {width, height}, reducedMotion: 'reduce'});
        page.setDefaultTimeout(8000);
        const errors = [];
        page.on('pageerror', (error) => errors.push(error.message));
        try {
          for (const [route, expected] of sharingLinks) {
            await page.goto(url + route);
            await page.waitForFunction((id) => document.querySelector('#selected-case')?.textContent.startsWith(id), expected);
            const fragment = new URL(url + route).hash.slice(1);
            if (fragment) assert.ok(await page.locator('#' + fragment).isVisible());
          }
          await page.goto(url + '?case=A05#lab');
          await page.locator('#selected-case').waitFor();
          await page.waitForFunction(() => {
            const heading = document.querySelector('#lab h2').getBoundingClientRect();
            return heading.top >= 0 && heading.bottom < innerHeight;
          });
          assert.equal(await page.locator('body').getAttribute('data-journey'), 'technical');
          await page.locator('[data-lang=fi]').press('Enter');
          await page.reload();
          assert.match(await page.locator('#selected-case').innerText(), /^A05/);
          assert.equal(await page.locator('html').getAttribute('lang'), 'fi');
          await page.locator('[data-view=case-evidence] > summary').press('Enter');
          await page.locator('[data-view=case-response] > summary').press('Enter');
          const copy = page.locator('[data-view=case-response] button');
          await copy.press('Enter');
          await page.locator('[data-view=case-response] [role=status]').filter({hasText: /Kopioitu|Leikepöytä/}).waitFor();
          assert.deepEqual(await page.locator('#sim-result .tag').allTextContents(), ['LÄPÄISSYT', 'HYLÄTTY']);
          await page.locator('#sim-form select[name=preset]').press('End');
          await page.locator('#sim-form select[name=preset]').press('Tab');
          assert.ok(await page.locator('#sim-result').isVisible());
          await page.locator('#benchmark-case-list > summary').press('Enter');
          await page.locator('#benchmark select[name=type]').selectOption('response');
          assert.equal(await page.locator('#benchmark tbody tr').count(), 15);
          await page.locator('#benchmark select[name=domain]').selectOption('transport');
          assert.equal(await page.locator('#benchmark tbody tr').count(), 0);
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
          assert.equal(await page.locator('#report-list a[href^="./reports/"]').count(), 3);
          const report = page.locator('#report-list a[href$="#copilot"]');
          await report.press('Enter');
          await page.waitForURL('**/reports/index.html#copilot');
          assert.match(await page.locator('#copilot h2').innerText(), /Copilot/);
          await page.screenshot({path: artifacts + '/reports-' + engine + '-' + width + '.png'});
          assert.deepEqual(errors, []);
        } finally { await page.close(); }
      }
    } finally { if (engine !== 'chromium') await active.close(); }
  });
}
