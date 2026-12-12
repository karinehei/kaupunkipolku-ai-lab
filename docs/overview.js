const technicalSections = new Set([
  'technical', 'lab', 'architecture', 'evidence', 'integrity', 'modules', 'policy',
  'results', 'benchmark', 'engineering', 'reports',
]);

export function syncJourney() {
  const technical = technicalSections.has(location.hash.slice(1));
  const journey = technical ? 'technical' : 'overview';
  document.body.dataset.journey = journey;
  document.querySelectorAll('a[data-journey]').forEach((link) => {
    if (link.dataset.journey === journey) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  });
}

let scenarioId;
let perspective = 'resident';
let expanded = false;

export function renderOverview({scenarios, cases, benchmark, t, translated, percent, node, sourceLink, fields}) {
  const get = (id) => document.getElementById(id);
  const a05 = cases.find(({id}) => id === 'A05');
  const score = get('public-score');
  if (Number.isFinite(a05?.rawQuality) && Number.isFinite(a05?.quality)) {
    score.textContent = t('scoreVerified') + ' · ' + percent(a05.rawQuality) + ' → ' + percent(a05.quality);
    score.hidden = false;
  }
  const counts = get('public-test-counts');
  if (Array.isArray(benchmark?.rows) && Number.isInteger(benchmark.validatedFixtures) && cases.length) {
    const values = {
      historical: cases.length, fixtures: benchmark.validatedFixtures,
      checks: benchmark.rows.filter((row) => row.deterministicResult).length,
      pending: benchmark.rows.filter((row) => row.assessmentPending).length,
    };
    counts.textContent = t('testCounts').replace(/\{(\w+)\}/g, (_match, key) => values[key]);
    counts.hidden = false;
  }
  get('executive-summary-link').hash = document.documentElement.lang === 'fi' ? 'summary-fi' : 'summary-en';

  if (!Array.isArray(scenarios)) return;
  const available = scenarios.filter((scenario) => !scenario.recorded || cases.some(({id}) => id === scenario.recorded));
  if (!available.length) return;
  const select = get('citizen-scenario');
  const buttons = [...document.querySelectorAll('[data-perspective]')];
  const toggle = get('citizen-toggle');
  const answer = get('citizen-answer');
  const status = get('citizen-status');
  scenarioId = available.some(({id}) => id === scenarioId) ? scenarioId : available[0].id;
  select.replaceChildren(...available.map(({id, title}) => node('option', translated(title), {value: id})));
  select.value = scenarioId;

  function draw() {
    const scenario = available.find(({id}) => id === scenarioId);
    const value = (key) => translated(scenario[key]);
    const employee = perspective === 'employee';
    get('citizen-input-text').textContent = value('feedback') + ' ' + t('translatedInput');
    buttons.forEach((button) => button.setAttribute('aria-pressed', button.dataset.perspective === perspective));
    toggle.setAttribute('aria-expanded', expanded);
    toggle.firstElementChild.textContent = t(expanded ? 'hideGuidance' : 'showGuidance');
    answer.hidden = !expanded;
    if (!expanded) {
      answer.replaceChildren();
      return;
    }
    const sourcePath = scenario.source === 'municipal'
      ? 'knowledge/municipal-feedback-policy.md' : 'knowledge/classification-rules.md';
    const fixturePath = scenario.fixture === 'benchmark'
      ? 'evaluation/benchmark/fixtures-v1.json' : 'evaluation/synthetic-feedback-cases.json';
    const evidence = scenario.recorded
      ? node('a', t('recordedLink'), {href: '?case=A03#lab'})
      : sourceLink(fixturePath, t(scenario.fixture === 'benchmark' ? 'benchmarkLink' : 'syntheticLink') + ' · ' + scenario.reference);
    const details = [
      ...(!employee ? [['nextAction', value('next')]] : []),
      ['identified', value('topic')],
      ['serviceChannel', value('channel')],
      ['missingDetails', value('missing')],
      ...(employee ? [['possibleRisks', value('risk')]] : []),
      ['humanReview', t('reviewPending')],
    ];
    answer.replaceChildren(
      node('h3', t(employee ? 'employeeTitle' : 'guidanceTitle')),
      employee ? node('p', t('employeeNotice')) : '',
      node('p', t(!employee && scenario.recorded ? 'recordedLabel' : 'illustrativeLabel'), {class: 'evidence-label'}),
      node('p', value(employee ? 'summary' : 'guidance')),
      fields(details.map(([key, text]) => [t(key), text])),
      node('ul', [
        node('li', sourceLink(sourcePath, t('scenarioSources') + (scenario.sourceId ? ' · ' + scenario.sourceId : ''))),
        node('li', evidence),
      ], {class: 'scenario-sources'}),
    );
  }

  select.onchange = () => {
    scenarioId = select.value;
    expanded = false;
    draw();
    status.textContent = t('scenarioChanged') + ' ' + select.selectedOptions[0].textContent;
  };
  toggle.onclick = () => {
    expanded = !expanded;
    draw();
    status.textContent = t(expanded ? 'guidanceShown' : 'guidanceHidden');
  };
  buttons.forEach((button) => {
    button.onclick = () => {
      perspective = button.dataset.perspective;
      draw();
    };
  });
  get('citizen-controls').hidden = false;
  get('citizen-fallback').hidden = true;
  draw();
}
