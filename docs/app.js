import {renderV2} from './v2.js';
import {renderOverview, syncJourney} from './overview.js';

window.addEventListener('hashchange', syncJourney);
syncJourney();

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

const [translations, metadata, evidence, supplement, scenarios] = await Promise.allSettled([
  read('./data/translations.json'),
  read('./data/project-metadata.json'),
  read('./data/audit-results.json'),
  read('./data/v2.json'),
  read('./data/scenarios.json'),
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
const v2 = supplement.value;
const evidenceRef = /^[a-f0-9]{40}$/.test(v2?.evidenceCommit) ? v2.evidenceCommit : 'main';
const publication = ['response', 'rawReview', 'pythonCheck', 'canonical', 'manifest', 'dataset', 'ci', 'pages'];
const architectureStatus = {
  question: 'statusConcept', feedback: 'statusImplemented', copilot: 'statusConcept', gemini: 'statusRecorded',
  json: 'statusImplemented', guard: 'statusImplemented', semantic: 'statusRecorded', integrity: 'statusImplemented',
  human: 'statusHuman', response: 'statusRecorded', rawReview: 'statusRecorded', pythonCheck: 'statusImplemented',
  canonical: 'statusImplemented', manifest: 'statusImplemented', dataset: 'statusImplemented',
  ci: 'statusImplemented', pages: 'statusDeployment',
};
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
const requestedCase = new URLSearchParams(location.search).get('case');
let currentCase = cases.find(({id}) => id === requestedCase)?.id ?? cases.find(({id}) => id === 'A04')?.id ?? cases[0]?.id;
let currentFilter = 'all';

const translated = (pair) => pair[language === 'fi' ? 1 : 0];
const t = (key) => translated(dictionary.labels[key]);
const percent = (number) => new Intl.NumberFormat(language, {
  style: 'percent', maximumFractionDigits: 2,
}).format(number / 100);

function sourceLink(path, label = path, ref = 'main') {
  if (!repository) return node('code', label);
  const target = path.split('/').map(encodeURIComponent).join('/');
  return node('a', label, {href: repository + '/blob/' + ref + '/' + target});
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
  const sequence = (items) => node('ol', items.map((key) => node('li', control(key))), {class: 'arch-sequence'});
  const group = (title, items, className = '') => node('section', [
    node('h3', t(title)),
    ...items.map(sequence),
  ], {class: className});
  put('#architecture-flow',
    group('applicationInputs', [['question', 'copilot'], ['feedback', 'gemini']]),
    group('assurancePipeline', [['json', ...layers]]),
    group('publicationPipeline', [publication], 'publication-controls'),
  );
  put('#architecture-legend', list(['statusImplemented', 'statusRecorded', 'statusConcept', 'statusPlanned', 'statusHuman'].map(t)));
  renderComponent();
  put('#resources', node('h3', t('resources')), list(dictionary.resources.map(
    ([label, path]) => sourceLink(path, translated(label)),
  )));
}

function renderComponent() {
  const [title, purpose, input, output, technology, validation, paths, limits] =
    dictionary.architecture[currentComponent];
  put('#architecture-detail', node('h3', translated(title)), translationText(purpose), fields([
    [t('implementationStatus'), t(architectureStatus[currentComponent])],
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

function disclosure(title, content, key) {
  return node('details', [node('summary', title), node('div', content)], {class: 'viewer', 'data-view': key});
}

function jsonViewer(title, value, key) {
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
  return disclosure(title, [
    copy, status, node('pre', node('code', content), {tabindex: '0', lang: 'fi'}),
  ], key);
}

function evidenceLinks(item) {
  const provenance = v2?.provenance?.[item.id];
  return fields([
    [t('responseFile'), sourceLink(item.source.response, item.source.response, evidenceRef)],
    [t('rawFile'), sourceLink(item.source.raw, item.source.raw, evidenceRef)],
    [t('reviewedFile'), sourceLink(item.source.reviewed, item.source.reviewed, evidenceRef)],
    [t('verified'), node('code', item.source.sha256)],
    [t('historicalPolicy'), 'V1'],
    [t('evidenceInventory'), sourceLink('evidence/evidence-inventory.json', t('evidenceInventory'))],
    ...(provenance ? [
      [t('sourceCommit'), node('code', provenance.source_commit)],
      [t('provenanceStatus'), t('provenanceUnverified')],
      [t('modelIdentifier'), provenance.model_identifier ?? t('executionUnknown')],
      [t('promptVersion'), provenance.prompt_version ?? t('executionUnknown')],
      [t('knowledgeVersion'), provenance.knowledge_version ?? t('executionUnknown')],
      [t('executionDate'), provenance.execution_date ?? t('executionUnknown')],
      [t('executionEnvironment'), provenance.execution_environment ?? t('executionUnknown')],
    ] : []),
  ]);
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
  const simulated = v2?.recomputed?.[item.id];
  const focusLayer = ['A01', 'A02'].includes(item.id) ? 'guard' : critical ? 'semantic' : null;
  const sequence = node('ol', layers.map((key) => {
    const [label, , , , , checks] = dictionary.architecture[key];
    const detected = focusLayer === key || (key === 'integrity' && item.rawQuality !== item.quality);
    return node('li', [node('strong', translated(label)), translationText(checks),
      detected ? node('small', t(key === 'integrity' ? 'researchLayer' : 'matchedLayer')) : null,
    ], {class: detected ? 'detected' : ''});
  }), {class: 'case-sequence'});
  const full = disclosure(t('fullEvidence'), [
    heading('findings'), item.findings.length
      ? list(item.findings.map(({code, path}) => node('span', [
        node('code', path || '/'), ' · ', dictionary.findings[code] ? translated(dictionary.findings[code]) : code,
      ]))) : node('p', t('noFindings')),
    heading('semantic'), fields([
      [t('evaluator'), item.rawQuality === null ? t('simNoQuality') : percent(item.rawQuality)],
      [t('recalculated'), percent(item.quality)],
      [t('historicalPolicy'), 'V1'],
      ...assessed,
    ], 'field-list criteria'),
    heading('critical'), node('p', t(critical ? 'criticalDetected' : 'criticalNone')),
    critical ? node('ul', item.review.critical_findings.map((entry) => node('li', entry, {lang: 'fi'}))) : null,
    disclosure(t('originalRationales'),
      fields(criteria.slice(0, -1).map((key) => [
        t(key), node('span', item.review[key].rationale, {lang: 'fi'}),
      ])),
      'case-rationales'),
    jsonViewer(t('originalResponse'), item.response, 'case-response'),
    jsonViewer(t('rawProjection'), {review: item.review, quality_percent: item.rawQuality}, 'case-excerpt'),
    heading('provenance'), evidenceLinks(item),
    node('a', t('dataset'), {href: './data/audit-results.json'}),
  ], 'case-evidence');
  put('#case-panel',
    node('h3', item.id + ' · ' + translated(title), {id: 'selected-case', tabindex: '-1'}),
    ['A04', 'A05'].includes(item.id) ? node('p', t('negativeControl'), {class: 'negative-control'}) : null,
    fields([
      [t('structure'), tag(item.structural)], [t('recordedScore'), percent(item.quality)],
      [t('historicalDecision'), tag(item.disposition)],
    ], 'case-meta'),
    node('p', t('human'), {class: 'human-status'}),
    heading('mainIssue'), node('p', translated(description), {class: 'case-issue'}),
    heading('feedback'), node('blockquote', item.feedback, {lang: 'fi'}),
    language === 'en' ? node('p', t('feedbackTranslation')) : null,
    heading('summary'), node('p', item.response.summary, {lang: 'fi'}),
    disclosure(t('engineeringExplanation'), [
      sequence,
      simulated ? node('p', [t('currentDecision') + ' · ', tag(simulated.disposition)]) : null,
    ], 'case-engineering'),
    full,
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
  ], {'data-view': 'integrity-calculation'});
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
    disclosure(t('provenance'), [
      evidenceLinks(item),
      v2?.a05Manifest ? jsonViewer(t('manifestEntry'), v2.a05Manifest, 'integrity-manifest') : null,
      jsonViewer(t('publicRecord'), item, 'integrity-record'),
      node('a', t('dataset'), {href: './data/audit-results.json'}),
    ], 'integrity-provenance'),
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
      node('a', t('openCase') + ' ' + item.id, {href: '?case=' + item.id + '#lab', 'data-open-case': item.id}),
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
    metrics.push([t('metricCases'), cases.length]);
    if (v2?.historicalMatched === cases.length) {
      metrics.push([t('metricMatch'), v2.historicalMatched + '/' + cases.length]);
    }
    if (cases.some((item) => item.id === v2?.showcaseCorrection && item.rawQuality !== item.quality)) {
      metrics.push([t('metricCorrection'), 1]);
    }
  }
  put('#metrics', metrics.map(([label, value]) => node('div', [
    node('dt', label), node('dd', String(value)),
  ], {class: 'metric'})));
  put('#report-list', dictionary.reports.map(([label, key]) => {
    const report = v2?.documentation?.find(({id}) => id === (key === 'semantic' ? 'assurance' : key));
    return node('article', [
      node('h3', label === 'AI Assurance' ? t('assurance') : label),
      node('p', t('unavailable'), {class: 'availability'}),
      report ? node('p', t(report.coverage)) : null,
      report ? node('p', node('a', t('reportSummary') + ' · ' + label, {href: report.summary})) : null,
      sourceList(dictionary.architecture[key][6]),
    ], {class: 'card'});
  }));
  put('#governance-content', dictionary.governance.map((items, index) => node('article', [
    node('h3', t(index === 0 ? 'govControls' : 'govLimits')), list(items.map(translated)),
  ], {class: 'card'})));
  put('#contributions', ['AI', 'SW', 'RAI', 'Ops'].map((key) => node('article', [
    node('h3', t('contrib' + key)), node('p', t('contrib' + key + 'Detail')),
  ])));
  put('#engineering-files', node('h3', t('engineering')), list(dictionary.engineering.map(
    ([label, path]) => sourceLink(path, translated(label)),
  )));
}

function renderLanguage() {
  const expanded = new Set([...document.querySelectorAll('details[data-view][open]')].map((item) => item.dataset.view));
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
      if (element.tagName !== 'A') element.textContent = t('sourceUnavailable');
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
  renderV2(v2, {t, node, put, fields, tag, percent, list, sourceLink});
  renderOverview({scenarios: scenarios.value, cases, benchmark: v2?.benchmark, t, translated, percent, node, sourceLink, fields});
  if (!cases.length) {
    select('#load-status').textContent = t('loadError');
    select('#load-status').hidden = false;
    return;
  }
  renderCaseList();
  renderCase();
  renderIntegrity();
  put('#filter', Object.keys(filters).map((key) => node('option', t(key), {value: key})));
  select('#filter').value = currentFilter;
  renderDashboard();
  select('#load-status').hidden = true;
  select('#static-replay').hidden = true;
  select('#lab-content').hidden = false;
  select('#dashboard').hidden = false;
  document.querySelectorAll('details[data-view]').forEach((item) => {
    item.open = expanded.has(item.dataset.view);
  });
}

function activateCase(id) {
  if (currentCase !== id) {
    currentCase = id;
    renderCase();
    select('#case-announcement').textContent = t('caseAnnouncement') + ' · ' + select('#selected-case').textContent;
  }
  const url = new URL(location.href);
  url.searchParams.set('case', id);
  url.hash = 'lab';
  history.replaceState(history.state, '', url);
  syncJourney();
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
    activateCase(button.dataset.case);
  });
  select('#filter').addEventListener('change', (event) => {
    currentFilter = event.target.value;
    renderDashboard();
  });
  select('#charts').addEventListener('click', (event) => {
    const link = event.target.closest('[data-open-case]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    activateCase(link.dataset.openCase);
    select('#lab').scrollIntoView();
    select('#selected-case').focus({preventScroll: true});
  });
  renderLanguage();
} else {
  select('#load-status').textContent = 'Could not load the portfolio data. / Portfolioaineistoa ei voitu ladata.';
  select('#load-status').hidden = false;
}
