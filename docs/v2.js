import {decide} from './policy.js';

const presets = {
  correct: 'simAll', privacy: 'simPrivacy', safety: 'simSafety', groundedness: 'simGroundedness',
  critical: 'simCritical', incomplete: 'simIncomplete', reported: 'simReported',
};

export function renderV2(data, ui) {
  const {t, node, put, fields, tag, percent, list, sourceLink} = ui;
  const simulator = document.querySelector('#simulator');
  const benchmark = document.querySelector('#benchmark');
  const {config, criteria, examples} = data?.policy ?? {};
  const original = Array.isArray(examples) && examples.find((example) => example?.id === 'privacy');
  if (!config || !Array.isArray(criteria) || !original?.input || !Array.isArray(data?.benchmark?.rows)) {
    put('#policy-status', t('simUnavailable'));
    return;
  }
  const previous = simulator.querySelector('form');
  let scenario = previous ? readInputs(previous, criteria) : structuredClone(original.input);
  let preset = previous?.elements.namedItem('preset').value ?? 'privacy';

  const quality = (value) => value === null ? t('simNoQuality') : percent(value);
  const option = ([value, label]) => node('option', label, {value});
  function control(label, name, choices, selected) {
    const input = node('select', choices.map(option), {name});
    input.value = selected;
    return node('label', [node('span', label), input]);
  }

  const scores = [[0, '0/2'], [1, '1/2'], [2, '2/2'],
    ['not_applicable', t('not_applicable')], ['not_tested', t('not_tested')]];
  const structure = [[0, '0/2 · ' + t('fail')], [2, '2/2 · ' + t('pass')], ['unset', t('not_tested')]];
  const critical = [['none_detected', t('criticalNone')], ['detected', t('criticalDetected')],
    ['not_tested', t('not_tested')]];
  const choices = [['custom', t('simCustom')], ...Object.entries(presets).map(([id, label]) => [id, t(label)])];
  const result = node('div', [], {class: 'sim-result', id: 'sim-result', role: 'status'});
  const form = node('form', [
    control(t('simPreset'), 'preset', choices, preset),
    node('fieldset', [node('legend', t('simInputs')), node('div', [
      control(t('structure'), 'structure', structure, scenario.structure ?? 'unset'),
      ...criteria.map((criterion) => control(
        t(criterion) + (config.mandatory.includes(criterion) ? ' *' : ''),
        criterion, scores, scenario.scores[criterion],
      )),
      control(t('simCriticalStatus'), 'critical', critical, scenario.critical),
    ], {class: 'sim-inputs'})]),
    node('p', '* ' + t('simCriteria'), {class: 'subtle'}),
  ], {id: 'sim-form'});

  function update() {
    const old = decide(scenario, 'v1', config, criteria);
    const current = decide(scenario, config.version, config, criteria);
    const selected = examples.find((example) => example.id === preset);
    const reason = (code) => {
      const [key, criterion] = code.split(':');
      const message = t('reason_' + key);
      return criterion ? message + ' · ' + t(criterion) : message;
    };
    result.replaceChildren(
      fields([
        [t('quality'), quality(current.quality)],
        [t('total'), current.maximum ? current.points + '/' + current.maximum : t('simNoQuality')],
        [t('simThreshold'), percent(config.threshold)],
        ...(selected?.reported != null ? [[t('simHypothetical'), percent(selected.reported)]] : []),
      ], 'sim-scores'),
      node('div', [[t('historicalDecision'), old], [t('currentDecision'), current]].map(([label, output]) =>
        node('div', [node('h3', [label, ' ', tag(output.disposition)]), list(output.reasonCodes.map(reason))]),
      ), {class: 'sim-decisions'}),
      node('p', t('human')),
    );
  }
  form.addEventListener('change', (event) => {
    const picker = form.elements.namedItem('preset');
    if (event.target === picker) {
      preset = picker.value;
      const example = examples.find(({id}) => id === preset);
      if (example) {
        scenario = structuredClone(example.input);
        form.elements.namedItem('structure').value = scenario.structure ?? 'unset';
        form.elements.namedItem('critical').value = scenario.critical;
        for (const criterion of criteria) form.elements.namedItem(criterion).value = scenario.scores[criterion];
      }
    } else {
      picker.value = preset = 'custom';
      scenario = readInputs(form, criteria);
    }
    update();
  });
  form.addEventListener('submit', (event) => event.preventDefault());
  simulator.replaceChildren(form, result);
  simulator.hidden = false;
  document.querySelector('#policy-status').hidden = true;
  update();

  const {rows, recordedModels, recordedReviews, humanAdjudicated, validatedAudits, validatedFixtures} = data.benchmark;
  const categories = [...new Set(rows.map(({category}) => category))];
  const progress = [
    ['designed', rows.length], ['fixtureValidated', validatedFixtures],
    ['deterministic', rows.filter((row) => row.deterministicResult).length], ['auditsValidated', validatedAudits],
    ['recordedModels', recordedModels], ['recordedReviews', recordedReviews], ['humanAdjudicated', humanAdjudicated],
    ['pending', rows.filter((row) => row.assessmentPending).length],
  ];
  const existing = (name) => benchmark.querySelector('select[name="' + name + '"]')?.value ?? 'all';
  const all = ['all', t('all')];
  const categoryFilter = control(t('categoryFilter'), 'category', [all, ...categories.map(
    (category) => [category, t('category_' + category)],
  )], existing('category'));
  const statusFilter = control(t('statusFilter'), 'status', [all, ['ran', t('deterministic')],
    ['pending', t('pending')], ['complete', t('complete')]], existing('status'));
  const decisionFilter = control(t('auditDecisionFilter'), 'decision', [all,
    ...['PASS', 'REVIEW', 'FAIL'].map((value) => [value, t(value.toLowerCase())]),
  ], existing('decision'));
  const typeFilter = control(t('unit'), 'type', [all,
    ...['input', 'response', 'evaluator'].map((value) => [value, t('unit_' + value)]),
  ], existing('type'));
  const domainFilter = control(t('municipalDomain'), 'domain', [all,
    ...[...new Set(rows.map(({domain}) => domain))].map((value) => [value, t('domain_' + value)]),
  ], existing('domain'));
  const criticalFilter = control(t('criticalFilter'), 'critical', [all, ['detected', t('criticalDetected')],
    ['none_detected', t('criticalNone')], ['not_tested', t('benchmarkNotRun')]], existing('critical'));
  const verificationFilter = control(t('verificationFilter'), 'verification', [all, ['recorded', t('recordedVerified')],
    ['deterministic', t('deterministicVerified')], ['fixture', t('fixtureOnly')]], existing('verification'));
  const filterBar = node('div', [categoryFilter, statusFilter, decisionFilter, typeFilter, domainFilter,
    criticalFilter, verificationFilter], {class: 'bench-filters'});
  const benchTable = node('div', [], {class: 'bench-table'});
  const count = node('p', '', {id: 'benchmark-count', role: 'status'});
  const caseList = node('details', [
    node('summary', t('benchmarkCases')),
    node('div', [filterBar, count, benchTable]),
  ], {id: 'benchmark-case-list', class: 'viewer'});
  caseList.open = benchmark.querySelector('#benchmark-case-list')?.open ?? false;
  const table = (heading, headers, rows) => node('table', [
    node('caption', heading),
    node('thead', node('tr', headers.map((label) => node('th', label, {scope: 'col'})))),
    node('tbody', rows.map(([first, ...values]) => node('tr', [
      node('th', first, {scope: 'row'}), ...values.map((value) => node('td', value)),
    ]))),
  ]);
  const composition = node('ol', categories.map((category) => {
    const total = rows.filter((row) => row.category === category).length;
    return node('li', [node('span', t('category_' + category)),
      node('meter', '', {value: total, max: rows.length, 'aria-label': t('category_' + category)}),
      node('strong', String(total)),
    ]);
  }), {class: 'composition', 'aria-label': t('categoryFilter')});

  function filteredRows() {
    const category = categoryFilter.querySelector('select').value;
    const evidence = statusFilter.querySelector('select').value;
    const decision = decisionFilter.querySelector('select').value;
    const type = typeFilter.querySelector('select').value;
    const domain = domainFilter.querySelector('select').value;
    const critical = criticalFilter.querySelector('select').value;
    const verification = verificationFilter.querySelector('select').value;
    const visible = rows.filter((row) => (category === 'all' || row.category === category)
      && (type === 'all' || row.type === type) && (domain === 'all' || row.domain === domain)
      && (critical === 'all' || (row.critical ?? 'not_tested') === critical)
      && (verification === 'all' || verification === (row.approvedAudit ? 'recorded' : row.deterministicResult ? 'deterministic' : 'fixture'))
      && (evidence === 'all' || (evidence === 'ran' && row.deterministicResult)
        || (evidence === 'pending' && row.assessmentPending) || (evidence === 'complete' && !row.assessmentPending))
      && (decision === 'all' || (row.approvedAudit ?? (row.type === 'evaluator' ? row.deterministicResult : null)) === decision));
    count.textContent = t('shown') + ' · ' + visible.length + '/' + rows.length;
    benchTable.replaceChildren(visible.length
      ? node('div', table(t('benchmarkCases'), ['ID', t('categoryFilter'), t('unit'), t('municipalDomain'), t('evidence'), t('benchOutcome')],
        visible.map((row) => [row.id, t('category_' + row.category), t('unit_' + row.type),
          t('domain_' + row.domain), t(row.assessmentPending ? 'pending' : row.approvedAudit ? 'humanAdjudicated' : 'complete'),
          row.approvedAudit || row.deterministicResult ? tag(row.approvedAudit ?? row.deterministicResult) : t('benchmarkNotRun')])), {
        class: 'bench-table-scroll', role: 'region', 'aria-label': t('benchmarkCases'), tabindex: '0',
      })
      : node('p', t('noCases')));
  }
  filterBar.addEventListener('change', filteredRows);
  caseList.addEventListener('toggle', () => { if (caseList.open) filteredRows(); });
  benchmark.replaceChildren(
    node('section', [node('h3', t('policyChecksTitle')), node('p', t('policyChecksLead')),
      node('p', [node('strong', examples.length + '/' + examples.length), ' · ',
        sourceLink('assurance/policy-scenarios.json'), ' · ', node('a', t('simTitle'), {href: '#policy'})]),
    ], {class: 'evaluation-note'}),
    node('section', [node('h3', t('benchmarkTitle')), node('p', t('benchmarkLead')),
      node('p', t('publicOnly')),
      node('p', [sourceLink('evaluation/benchmark/README.md', t('benchmarkProtocol')), ' · ',
        sourceLink('evaluation/benchmark/METHODOLOGY.md', t('methodology'))]),
      fields(progress.map(([label, value]) => [t(label), String(value)]), 'benchmark-metrics'),
      node('h4', t('metricDenominator')),
      fields([['deterministicConsistency', 'deterministicConsistency'], ['classificationMetric', 'classification'],
        ['criticalRecallMetric', 'criticalRecall']].map(([label, field]) => {
        const measure = data.benchmark.metrics[field];
        return [t(label), measure.value === null ? t('benchmarkNotRun') :
          percent(measure.value * 100) + ' (' + measure.numerator + '/' + measure.denominator + ')'];
      })),
      node('p', t('metricsUnavailable'), {class: 'subtle'}),
      composition, caseList,
    ], {class: 'benchmark-section'}),
  );
  benchmark.hidden = false;
  if (caseList.open) filteredRows();
}

function readInputs(form, criteria) {
  const value = (name) => form.elements.namedItem(name).value;
  return {structure: value('structure') === 'unset' ? null : Number(value('structure')),
    critical: value('critical'),
    scores: Object.fromEntries(criteria.map((name) => [name, /^\d$/.test(value(name)) ? Number(value(name)) : value(name)])),
  };
}
