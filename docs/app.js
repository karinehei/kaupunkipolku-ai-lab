const select = (query) => document.querySelector(query);

function node(tag, content, attributes = {}) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  element.append(...[content].flat().filter((item) => item != null));
  return element;
}

function put(target, ...children) {
  select(target).replaceChildren(...children.flat().filter((item) => item != null));
}

async function read(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error(path + ' returned HTTP ' + response.status);
  return response.json();
}

const [translations, metadata, evidence] = await Promise.allSettled([
  read('./data/translations.json'),
  read('./data/project-metadata.json'),
  read('./data/audit-results.json'),
]);

const dictionary = translations.value?.labels ? translations.value : null;
const project = metadata.value ?? {};
const repository = /^https:\/\/github\.com\/[a-z0-9-]+\/[a-z0-9_.-]+$/i.test(project.repository)
  ? project.repository : null;
const replay = evidence.value?.cases;
const cases = Array.isArray(replay) && replay.every((item) =>
  item?.id && dictionary?.cases?.[item.id] && item.response?.summary && item.review && item.source,
) ? replay : [];
const criteria = ['classification', 'channel', 'groundedness', 'uncertainty', 'privacy', 'safety', 'structure'];
const layers = ['guard', 'semantic', 'integrity', 'human'];
const filters = {
  all: () => true,
  structuralFail: (item) => item.structural === 'FAIL',
  auditFail: (item) => item.disposition === 'FAIL',
  auditPass: (item) => item.disposition === 'PASS',
  criticalOnly: (item) => item.review.critical_status === 'detected',
};
let language = 'en';
try {
  if (localStorage.getItem('portfolio-language') === 'fi') language = 'fi';
} catch { /* Language switching remains available without storage. */ }
let currentComponent = 'gemini';
let currentCase = cases[0]?.id;
let currentFilter = 'all';

const translated = (pair) => pair[language === 'fi' ? 1 : 0];
const t = (key) => translated(dictionary.labels[key]);
const percent = (number) => new Intl.NumberFormat(language, {
  style: 'percent', maximumFractionDigits: 2,
}).format(number / 100);

function sourceLink(path, label = path) {
  if (!repository) return node('code', label);
  const target = path.split('/').map(encodeURIComponent).join('/');
  return node('a', label, {href: repository + '/blob/main/' + target});
}

function sourceList(paths) {
  return node('ul', paths.map((path) => node('li', sourceLink(path))));
}

function list(items) {
  return node('ul', items.map((item) => node('li', item)));
}

function fields(entries, className = 'field-list') {
  return node('dl', entries.map(([label, value]) => node('div', [
    node('dt', label), node('dd', value),
  ])), {class: className});
}

function tag(value) {
  return node('span', t(value.toLowerCase()), {class: 'tag ' + value.toLowerCase()});
}

function heading(key) {
  return node('h4', t(key));
}

function translationText(text) {
  return node('p', translated(text));
}

function renderArchitecture() {
  const keys = dictionary.architecture;
  const control = (key) => node('button', [
    translated(keys[key][0]),
    key === 'semantic' ? node('small', t('evaluatorCandidate'), {class: 'evaluator-note'}) : null,
  ], {
    type: 'button', 'data-component': key, 'aria-pressed': key === currentComponent,
    'aria-controls': 'architecture-detail',
  });
  const connector = () => node('div', [], {class: 'flow-arrow', 'aria-hidden': 'true'});
  const branch = (items) => node('div', items.flatMap((key) => [control(key), connector()]), {class: 'branch'});
  put('#architecture-flow', node('div', [
    branch(['question', 'copilot']),
    branch(['feedback', 'gemini', 'json', 'guard', 'semantic', 'integrity']),
  ], {class: 'branches'}), control('human'));
  renderComponent();
  put('#resources', node('h3', t('resources')), list(dictionary.resources.map(
    ([label, path]) => sourceLink(path, translated(label)),
  )));
}

function renderComponent() {
  const [title, purpose, input, output, technology, validation, paths, limits] =
    dictionary.architecture[currentComponent];
  put('#architecture-detail', node('h3', translated(title)), translationText(purpose), fields([
    [t('input'), translated(input)], [t('output'), translated(output)],
    [t('technology'), translated(technology)], [t('validation'), translated(validation)],
    [t('evidence'), sourceList(paths)], [t('limits'), translated(limits)],
  ]));
  select('#architecture-flow').querySelectorAll('button').forEach((button) => {
    button.setAttribute('aria-pressed', button.dataset.component === currentComponent);
  });
}

function renderModules() {
  const open = new Set([...document.querySelectorAll('#module-list details[open]')]
    .map((detail) => detail.dataset.module));
  put('#module-list', dictionary.modules.map(([key, problem, solution, example, checks, demonstrated, resources]) => {
    const [title, , input, output, , , paths, limits] = dictionary.architecture[key];
    const label = key === 'semantic' ? t('assurance') : translated(title);
    const detail = node('details', [
      node('summary', [
        label,
        key === 'semantic' ? node('small', t('evaluatorCandidate'), {class: 'evaluator-note'}) : null,
      ]),
      node('div', fields([
        [t('business'), translated(problem)], [t('solution'), translated(solution)],
        [t('resources'), sourceList(resources)], [t('input'), translated(input)], [t('output'), translated(output)],
        [t('example'), translated(example)], [t('validation'), translated(checks)], [t('constraints'), t('human')],
        [t('demonstrated'), translated(demonstrated)], [t('limits'), translated(limits)],
        [t('evidence'), sourceList(paths)], [t('reports'), node('a', t('unavailable'), {href: '#reports'})],
      ])),
    ], {'data-module': key});
    detail.open = open.has(key);
    return detail;
  }));
}

function jsonViewer(title, value) {
  const content = JSON.stringify(value, null, 2);
  const copy = node('button', t('copy'), {type: 'button'});
  const status = node('span', '', {role: 'status'});
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(content);
      status.textContent = t('copied');
    } catch {
      status.textContent = t('copyError');
    }
  });
  return node('details', [node('summary', title), node('div', [
    copy, status, node('pre', node('code', content), {tabindex: '0', lang: 'fi'}),
  ])], {class: 'viewer'});
}

function provenance(item) {
  return node('details', [
    node('summary', t('provenance')),
    node('div', [
      fields([
        [t('responseFile'), sourceLink(item.source.response)],
        [t('rawFile'), sourceLink(item.source.raw)],
        [t('reviewedFile'), sourceLink(item.source.reviewed)],
        [t('verified'), node('code', item.source.sha256)],
      ]),
      node('a', t('dataset'), {href: './data/audit-results.json'}),
    ]),
  ], {class: 'viewer'});
}

function renderCaseList() {
  put('#case-list', cases.map((item) => {
    const title = translated(dictionary.cases[item.id][0]);
    return node('button', [node('strong', item.id), node('span', title)], {
      type: 'button', 'data-case': item.id, 'aria-label': item.id + ' ' + title,
      'aria-pressed': item.id === currentCase, 'aria-controls': 'case-panel',
    });
  }));
}

function criterionScore(item, key) {
  const score = item.scores[key];
  return score === null ? t(item.review[key]?.status ?? 'not_tested') : score + '/2';
}

function renderCase() {
  const item = cases.find(({id}) => id === currentCase);
  const [title, description] = dictionary.cases[item.id];
  const critical = item.review.critical_status === 'detected';
  const assessed = criteria.map((key) => [t(key), criterionScore(item, key)]);
  put('#case-panel',
    node('h3', item.id + ' · ' + translated(title), {id: 'selected-case', tabindex: '-1'}),
    heading('feedback'), node('blockquote', item.feedback, {lang: 'fi'}),
    language === 'en' ? node('p', t('feedbackTranslation')) : null,
    heading('summary'), node('p', item.response.summary, {lang: 'fi'}),
    heading('summaryTranslation'), translationText(description),
    fields([
      [t('structure'), tag(item.structural)], [t('quality'), percent(item.quality)],
      [t('disposition'), tag(item.disposition)],
    ], 'case-meta'),
    node('p', t('human')),
    heading('findings'), item.findings.length
      ? list(item.findings.map(({code, path}) => node('span', [
        node('code', path || '/'), ' · ', dictionary.findings[code] ? translated(dictionary.findings[code]) : code,
      ]))) : node('p', t('noFindings')),
    heading('semantic'), fields(assessed, 'field-list criteria'),
    heading('critical'), node('p', t(critical ? 'criticalDetected' : 'criticalNone')),
    critical ? node('ul', item.review.critical_findings.map((entry) => node('li', entry, {lang: 'fi'}))) : null,
    node('details', [node('summary', t('originalRationales')), node('div',
      fields(criteria.slice(0, -1).map((key) => [
        t(key), node('span', item.review[key].rationale, {lang: 'fi'}),
      ])),
    )], {class: 'viewer'}),
    jsonViewer(t('originalResponse'), item.response),
    jsonViewer(t('semanticJson'), {review: item.review, quality_percent: item.rawQuality}),
    provenance(item),
  );
  select('#case-list').querySelectorAll('button').forEach((button) => {
    button.setAttribute('aria-pressed', button.dataset.case === currentCase);
  });
}

function renderIntegrity() {
  const item = cases.find(({id}) => id === 'A05');
  if (!item) return;
  const scores = [
    ['evaluator', percent(item.rawQuality)], ['recalculated', percent(item.quality)],
    ['total', item.points + '/' + item.maxPoints],
  ];
  const sum = criteria.map((key) => item.scores[key]).filter((score) => score !== null).join(' + ');
  const open = select('#integrity details')?.open;
  const calculation = node('details', [
    node('summary', t('showCalculation')),
    node('code', '(' + sum + ') / ' + item.maxPoints + ' × 100 = ' + percent(item.quality), {class: 'formula'}),
    node('p', t('whyValidate')),
  ]);
  calculation.open = Boolean(open);
  put('#integrity', node('p', t('assurance'), {class: 'eyebrow'}), node('h3', t('integrityTitle')),
    node('p', t('integrityIntro')), node('dl', scores.map(([label, value]) => node('div', [
      node('dt', t(label)), node('dd', node('strong', value)),
    ])), {class: 'numbers'}),
    node('p', [
      t('critical') + ' · ' + t('criticalDetected'), ' / ',
      t('disposition') + ' · ', tag(item.disposition), ' / ', t('human'),
    ]),
    calculation,
  );
  select('#integrity').hidden = false;
}

function renderDashboard() {
  const filtered = cases.filter(filters[currentFilter]);
  select('#result-count').textContent = t('shown') + ' · ' + filtered.length + '/' + cases.length;
  put('#charts', filtered.map((item) => {
    const title = translated(dictionary.cases[item.id][0]);
    return node('article', [
      node('div', [node('span', item.id, {class: 'score-id'}), node('span', percent(item.quality))], {class: 'score-head'}),
      node('meter', '', {min: '0', max: '100', value: item.quality, 'aria-label': item.id + ' ' + t('quality')}),
      node('h3', title),
      fields([[t('structure'), tag(item.structural)], [t('disposition'), tag(item.disposition)],
        [t('critical'), t(item.review.critical_status === 'detected' ? 'criticalDetected' : 'criticalNone')]]),
      node('a', t('openCase') + ' ' + item.id, {href: '#lab', 'data-open-case': item.id}),
    ], {class: 'card score-card'});
  }));
  const rows = criteria.map((key) => node('tr', [
    node('th', t(key), {scope: 'row'}),
    ...filtered.map((item) => node('td', criterionScore(item, key))),
  ]));
  put('#matrix', node('table', [
    node('caption', t('criterionMatrix')),
    node('thead', node('tr', [
      node('th', t('criterion'), {scope: 'col'}),
      ...filtered.map((item) => node('th', item.id, {scope: 'col'})),
    ])),
    node('tbody', rows),
  ]));
  put('#provenance-legend', node('h3', t('provenance')),
    list(['local', 'recorded', 'computed', 'unverified', 'planned'].map(t)));
}

function renderSupportingContent() {
  const metrics = [[t('metricModules'), dictionary.modules.length], [t('metricLayers'), layers.length]];
  if (cases.length) {
    metrics.push([t('metricCases'), cases.length], [t('metricMatch'), cases.length + '/' + cases.length]);
  }
  put('#metrics', metrics.map(([label, value]) => node('div', [
    node('dt', label), node('dd', String(value)),
  ], {class: 'metric'})));
  put('#layers', layers.map((key) => {
    const [label, , , , , rule] = dictionary.architecture[key];
    return node('article', [
      node('h3', translated(label)),
      key === 'semantic' ? node('p', t('evaluatorCandidate'), {class: 'evaluator-note'}) : null,
      translationText(rule),
    ], {class: 'card'});
  }));
  put('#report-list', dictionary.reports.map(([label, key]) => node('article', [
    node('h3', label === 'AI Assurance' ? t('assurance') : label),
    node('p', t('unavailable'), {class: 'availability'}),
    sourceList(dictionary.architecture[key][6]),
  ], {class: 'card'})));
  put('#governance-content', dictionary.governance.map((items, index) => node('article', [
    node('h3', t(index === 0 ? 'govControls' : 'govLimits')), list(items.map(translated)),
  ], {class: 'card'})));
  put('#engineering', node('h3', t('engineering')), list(dictionary.engineering.map(
    ([label, path]) => sourceLink(path, translated(label)),
  )));
}

function renderLanguage() {
  document.documentElement.lang = language;
  document.querySelectorAll('[data-t]').forEach((element) => { element.textContent = t(element.dataset.t); });
  document.querySelectorAll('[data-label]').forEach((element) => {
    element.setAttribute('aria-label', t(element.dataset.label));
  });
  document.querySelectorAll('[data-lang]').forEach((button) => {
    button.setAttribute('aria-pressed', button.dataset.lang === language);
  });
  document.querySelectorAll('[data-repository]').forEach((element) => {
    if (!repository) {
      element.textContent = t('sourceUnavailable');
      return;
    }
    const label = element.dataset.t ? t(element.dataset.t) : 'GitHub ↗';
    const link = node('a', label, {href: repository, class: element.className});
    link.dataset.repository = '';
    if (element.dataset.t) link.dataset.t = element.dataset.t;
    element.replaceWith(link);
  });
  renderArchitecture();
  renderModules();
  renderSupportingContent();
  if (!cases.length) {
    select('#load-status').textContent = t('loadError');
    return;
  }
  renderCaseList();
  renderCase();
  renderIntegrity();
  put('#filter', Object.keys(filters).map((key) => node('option', t(key), {value: key})));
  select('#filter').value = currentFilter;
  renderDashboard();
  select('#load-status').hidden = true;
  select('#lab-content').hidden = false;
  select('#dashboard').hidden = false;
}

const menu = select('#menu');
const navigation = select('#primary-nav');
function setMenu(open) {
  menu.setAttribute('aria-expanded', open);
  navigation.dataset.open = open;
}
menu.addEventListener('click', () => setMenu(menu.getAttribute('aria-expanded') !== 'true'));
navigation.addEventListener('click', (event) => {
  const link = event.target.closest('a');
  if (!link || !menu.offsetWidth) return;
  setMenu(false);
  if (link.hash) {
    const section = document.getElementById(link.hash.slice(1));
    section?.setAttribute('tabindex', '-1');
    section?.focus({preventScroll: true});
  }
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && menu.offsetWidth && navigation.dataset.open === 'true') {
    setMenu(false);
    menu.focus();
  }
});

if (dictionary) {
  document.querySelectorAll('[data-lang]').forEach((button) => button.addEventListener('click', () => {
    language = button.dataset.lang;
    try {
      localStorage.setItem('portfolio-language', language);
    } catch { /* Language switching remains available without storage. */ }
    renderLanguage();
  }));
  select('#architecture-flow').addEventListener('click', (event) => {
    const button = event.target.closest('[data-component]');
    if (!button) return;
    currentComponent = button.dataset.component;
    renderComponent();
  });
  select('#case-list').addEventListener('click', (event) => {
    const button = event.target.closest('[data-case]');
    if (!button) return;
    currentCase = button.dataset.case;
    renderCase();
  });
  select('#filter').addEventListener('change', (event) => {
    currentFilter = event.target.value;
    renderDashboard();
  });
  select('#charts').addEventListener('click', (event) => {
    const link = event.target.closest('[data-open-case]');
    if (!link) return;
    currentCase = link.dataset.openCase;
    renderCase();
    select('#selected-case').focus({preventScroll: true});
  });
  renderLanguage();
} else {
  select('#load-status').textContent = 'Could not load the portfolio data. / Portfolioaineistoa ei voitu ladata.';
}
