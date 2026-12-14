const fromFile = location.protocol === 'file:';
const markdownFields = { description: 'Description', criteria: 'Acceptance criteria', notes: 'Domain notes' };
const repositoryEditFields = { title: 'Task title', scope: 'Effort', ...markdownFields };
const importedFields = { title: 'Title', criteria: 'Acceptance criteria', notes: 'Domain notes', complete: 'Completion' };
const cards = new Map();
let areas = [], waveTitles = [], tasks = [], connections = [];
let byId = new Map(), completed = new Set();
let revision;
let repositoryPlan = false;
let busy = false;
let selected;
const themePreference = window.matchMedia('(prefers-color-scheme: light)');
const themeStorageKey = 'execution-plan-theme';
let savedTheme;
try { savedTheme = localStorage.getItem(themeStorageKey); } catch { savedTheme = null; }
const themeToggle = document.getElementById('theme-toggle');
function applyTheme(theme, persist = false) {
  const selectedTheme = theme === 'light' ? 'light' : 'dark';
  document.documentElement.dataset.theme = selectedTheme;
  const nextTheme = selectedTheme === 'dark' ? 'light' : 'dark';
  if (themeToggle) themeToggle.setAttribute('aria-label', 'Switch to ' + nextTheme + ' theme');
  const themeLabel = document.getElementById('theme-label');
  const themeIcon = document.getElementById('theme-icon');
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeLabel) themeLabel.textContent = nextTheme === 'light' ? 'Light theme' : 'Dark theme';
  if (themeIcon) themeIcon.textContent = nextTheme === 'light' ? '☀' : '☾';
  if (themeColor) themeColor.content = selectedTheme === 'dark' ? '#171717' : '#f3f6f4';
  if (persist) {
    savedTheme = selectedTheme;
    try { localStorage.setItem(themeStorageKey, selectedTheme); } catch { /* Theme still applies for this visit. */ }
  }
}
applyTheme(savedTheme || (themePreference.matches ? 'light' : 'dark'));
if (themeToggle) themeToggle.onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark', true);
themePreference.addEventListener('change', event => {
  if (!savedTheme) applyTheme(event.matches ? 'light' : 'dark');
});
function get(id) {
  const node = document.getElementById(id);
  if (!node) {
    const error = document.createElement('p');
    error.setAttribute('role', 'alert');
    error.textContent = `The board layout is missing the required element #${id}.`;
    document.body.prepend(error);
    throw new Error(error.textContent);
  }
  return node;
}
const board = get('board');
const edges = get('edges');
const drawer = get('drawer');
const editor = get('editor');
const svg = 'http://www.w3.org/2000/svg';
const edgeObserver = new ResizeObserver(drawEdges);

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value) node.textContent = value;
  return node;
}

function buildBoard() {
  edgeObserver.disconnect();
  edgeObserver.observe(board);
  cards.clear();
  get('legend').replaceChildren();
  edges.replaceChildren();
  board.replaceChildren(edges);
  board.style.setProperty('--waves', waveTitles.length);
  areas.forEach(([label, color]) => {
    const item = element('li');
    const badge = element('span', '', label);
    badge.style.setProperty('--area', color);
    item.append(badge);
    get('legend').append(item);
  });

  waveTitles.forEach((title, index) => {
    const lane = element('section', 'lane');
    const waveTasks = tasks.filter(task => task.wave === index + 1);
    const heading = element('div', 'lane-heading');
    const number = element('span', 'wave-number', 'WAVE ' + String(index + 1).padStart(2, '0'));
    const count = element('span', 'wave-count', waveTasks.length + (waveTasks.length === 1 ? ' TASK' : ' TASKS'));
    heading.append(number, count, element('h3', '', title));
    const laneCards = element('div', 'lane-cards');
    lane.append(heading, laneCards);
    waveTasks.forEach(task => {
      const [area, color] = areas[task.area];
      const card = element('article', 'card');
      card.style.setProperty('--area', color);
      const meta = element('div', 'meta');
      const scopeNames = {S: 'Small', M: 'Medium', L: 'Large'};
      const scope = element('span', 'scope', task.scope);
      scope.title = scopeNames[task.scope];
      scope.setAttribute('aria-label', scope.title);
      meta.append(element('span', 'task-id', task.id), scope);
      const badge = element('span', 'area', area);
      badge.style.setProperty('--area', color);
      const button = element('button', 'pick', task.title);
      button.type = 'button';
      const status = element('span', 'state');
      const branch = document.createElementNS(svg, 'svg');
      branch.setAttribute('class', 'icon');
      branch.setAttribute('aria-hidden', 'true');
      const use = document.createElementNS(svg, 'use');
      use.setAttribute('href', '#i-branch');
      branch.append(use);
      const statusLabel = element('span');
      status.append(branch, statusLabel);
      const check = element('input', 'complete');
      check.type = 'checkbox';
      check.onchange = async () => {
        const complete = check.checked;
        check.checked = completed.has(task.id);
        await saveUpdates({ [task.id]: { complete } }, get('plan-message'));
      };
      card.onclick = event => {
        if (button.contains(event.target) || check.contains(event.target)) return;
        selected = selected === task.id ? undefined : task.id;
        render();
      };
      button.onclick = () => {
        selected = task.id;
        render();
        showDetails();
      };
      const footer = element('div', 'card-footer');
      footer.append(status, check);
      const title = element('div', 'card-title');
      title.append(button);
      card.append(meta, title, badge);
      if (task.agent) card.append(element('span', 'area', 'Agent: ' + task.agent));
      card.append(footer);
      cards.set(task.id, { card, button, status, statusLabel, branch, check });
      laneCards.append(card);
      edgeObserver.observe(card);
    });
    board.append(lane);
  });

  connections = tasks.flatMap(task => task.requires.map(from => {
    const path = document.createElementNS(svg, 'path');
    path.classList.add('edge');
    edges.append(path);
    return { from, to: task.id, path };
  }));
}

function drawEdges() {
  const base = board.getBoundingClientRect();
  edges.setAttribute('width', board.scrollWidth);
  edges.setAttribute('height', base.height);
  connections.forEach(({from, to, path}) => {
    const start = cards.get(from).card.getBoundingClientRect();
    const end = cards.get(to).card.getBoundingClientRect();
    const x = start.right - base.left, y = start.top + start.height / 2 - base.top;
    const tx = end.left - base.left, ty = end.top + end.height / 2 - base.top;
    const bend = (tx - x) / 2;
    path.setAttribute('d', 'M ' + x + ' ' + y + ' C ' + (x + bend) + ' ' + y + ', ' + (tx - bend) + ' ' + ty + ', ' + tx + ' ' + ty);
  });
}

function render() {
  const task = byId.get(selected);
  if (!tasks.length) return;
  let ready = 0;
  tasks.forEach(item => {
    const {card, button, status, statusLabel, branch, check} = cards.get(item.id);
    const waiting = item.requires.filter(id => !completed.has(id));
    check.checked = completed.has(item.id);
    const isReady = !check.checked && waiting.length === 0;
    if (isReady) ready++;
    card.dataset.ready = String(isReady);
    card.dataset.done = String(check.checked);
    check.hidden = !isReady && !check.checked;
    button.textContent = item.title;
    check.setAttribute('aria-label', 'Mark ' + item.id + (check.checked ? ' as incomplete: ' : ' as complete: ') + item.title);
    statusLabel.textContent = check.checked ? 'Done' : waiting.length ? waiting.join(', ') : 'Ready';
    status.title = !check.checked && waiting.length ? 'Waiting on ' + waiting.join(', ') : '';
    status.setAttribute('aria-label', status.title || statusLabel.textContent);
    branch.style.display = !check.checked && waiting.length ? '' : 'none';
    button.setAttribute('aria-pressed', String(item.id === selected));
    let highlight = '';
    if (task) {
      if (item.id === selected) highlight = 'selected';
      else if (task.requires.includes(item.id)) highlight = 'prerequisite';
      else if (item.requires.includes(selected)) highlight = 'dependent';
      else highlight = 'unrelated';
    }
    card.dataset.highlight = highlight;
  });
  connections.forEach(({from, to, path}) => {
    path.dataset.highlight = to === selected ? 'prerequisite' : from === selected ? 'dependent' : '';
  });
  get('progress').max = tasks.length;
  get('progress').value = completed.size;
  get('percent').textContent = Math.round(completed.size / tasks.length * 100) + '%';
  get('summary').textContent = completed.size + ' of ' + tasks.length + ' tasks complete';
  get('ready-count').textContent = ready + ' ready';
  get('selection').textContent = task ? task.id + ' · Amber shows prerequisites. Dashed lines show dependents.' : 'Select a task to trace its dependencies.';
  get('reset').disabled = get('details').disabled = !task;
  if (drawer.open) {
    if (task) renderDetails(task);
    else drawer.close();
  }
  drawEdges();
}

const taskContext = task => task.id + ' / Wave ' + String(task.wave).padStart(2, '0') + ' / ' + areas[task.area][0];
const prerequisites = task => 'Prerequisites: ' + (task.requires.join(', ') || 'None');
let detailsTrigger;
let editBase;
let editConflict = false;
function showDetails() {
  const task = byId.get(selected);
  if (!task || editor.open) return;
  const trigger = document.activeElement;
  if (!drawer.contains(trigger)) {
    detailsTrigger = trigger === get('details') ? trigger : cards.get(selected).button;
  }
  if (!drawer.open) {
    renderDetails(task);
    drawer.showModal();
  }
  get('close-details').focus({preventScroll: true});
}

function appendInlineMarkdown(node, text) {
  for (const part of text.split(/(`[^`]+\`|\*\*[^*]+\*\*|\*[^*]+\*)/g)) {
    if (!part) continue;
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      node.append(element('code', '', part.slice(1, -1)));
    } else if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      node.append(element('strong', '', part.slice(2, -2)));
    } else if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      node.append(element('em', '', part.slice(1, -1)));
    } else {
      node.append(document.createTextNode(part));
    }
  }
}

function renderMarkdown(node, value) {
  node.replaceChildren();
  for (const block of value.split(/\n\s*\n/)) {
    if (!block) continue;
    const lines = block.split('\n');
    if (lines.every(line => /^[-*] /.test(line))) {
      const list = element('ul');
      for (const line of lines) {
        const item = element('li');
        appendInlineMarkdown(item, line.slice(2));
        list.append(item);
      }
      node.append(list);
    } else {
      const paragraph = element('p');
      appendInlineMarkdown(paragraph, block);
      node.append(paragraph);
    }
  }
}

function renderDetails(task) {
  if (drawer.dataset.task !== task.id) {
    drawer.dataset.task = task.id;
    drawer.scrollTop = 0;
  }
  drawer.style.setProperty('--area', areas[task.area][1]);
  get('detail-context').textContent = taskContext(task);
  get('detail-title').textContent = task.title;
  get('detail-status').textContent = completed.has(task.id) ? 'Done' : task.requires.every(id => completed.has(id)) ? 'Ready' : 'Waiting';
  get('detail-meta').textContent = prerequisites(task);
  for (const key of Object.keys(markdownFields)) {
    const value = task[key] ?? '';
    if (repositoryPlan) renderMarkdown(get(key), value);
    else get(key).replaceChildren(element('p', '', value));
  }
  get('description-section').hidden = !task.description;
  get('notes-section').hidden = !task.notes;
}

get('start-edit').onclick = () => {
  const task = byId.get(selected);
  if (!task) return;
  editBase = task;
  editConflict = false;
  get('edit-conflict').hidden = true;
  get('save-edit').disabled = false;
  editor.style.setProperty('--area', areas[task.area][1]);
  get('edit-context').textContent = taskContext(task);
  get('edit-meta').textContent = prerequisites(task);
  get('task-complete-field').hidden = repositoryPlan;
  get('task-description-field').hidden = !repositoryPlan;
  get('task-description').value = task.description ?? '';
  get('task-title').value = task.title;
  const effort = get('task-scope');
  if (effort) effort.value = task.scope;
  get('task-criteria').value = task.criteria;
  get('task-notes').value = task.notes;
  get('task-complete').checked = completed.has(task.id);
  get('edit-message').hidden = true;
  get('edit-reload').hidden = true;
  drawer.close();
  editor.showModal();
  refreshEditConflict();
};
function returnToDetails() {
  if (busy) return;
  editor.close();
  showDetails();
}
get('close-edit').onclick = get('cancel-edit').onclick = returnToDetails;
editor.addEventListener('cancel', event => {
  event.preventDefault();
  returnToDetails();
});
drawer.addEventListener('close', () => {
  if (editor.open || drawer.open) return;
  if (document.activeElement === document.body || drawer.contains(document.activeElement)) {
    (detailsTrigger?.isConnected ? detailsTrigger : get('track')).focus({preventScroll: true});
  }
  detailsTrigger = undefined;
});
function repositoryDraft() {
  return Object.fromEntries(Object.keys(repositoryEditFields).flatMap(key => {
    const input = get('task-' + key);
    return input ? [[key, input.value.trim()]] : [];
  }));
}

function refreshEditConflict() {
  if (!editor.open || !editBase) return;
  const latest = byId.get(editBase.id);
  const draft = repositoryPlan ? repositoryDraft() : null;
  const fields = repositoryPlan ? repositoryEditFields : { ...importedFields, scope: 'Effort' };
  const conflicts = repositoryPlan && latest
    ? Object.keys(draft).filter(key => draft[key] !== editBase[key] &&
        latest[key] !== editBase[key] && latest[key] !== draft[key])
    : [];
  editConflict = repositoryPlan ? !latest || conflicts.length > 0
    : JSON.stringify(latest) !== JSON.stringify(editBase);
  get('edit-conflict').hidden = !editConflict;
  get('save-edit').disabled = busy || editConflict;
  if (!editConflict) return;
  get('edit-conflict-copy').textContent = latest
    ? 'Review the latest saved values below. Your draft is still in the form above.'
    : 'This task was removed from the saved plan. Copy your draft before closing.';
  const values = get('edit-saved-values');
  values.replaceChildren();
  get('acknowledge-edit').hidden = !latest;
  if (latest) {
    values.append(element('p', '', taskContext(latest)), element('p', '', prerequisites(latest)));
    for (const [field, label] of Object.entries(fields)) {
      if (repositoryPlan ? !conflicts.includes(field) : latest[field] === editBase[field]) continue;
      const value = field === 'complete' ? (latest.complete ? 'Complete' : 'Incomplete') : latest[field];
      values.append(element('h3', '', label), element('p', '', value || '(empty)'));
    }
  }
}

get('acknowledge-edit').onclick = () => {
  const latest = byId.get(editBase?.id);
  if (!latest || busy) return;
  if (repositoryPlan) {
    for (const [key, value] of Object.entries(repositoryDraft())) {
      if (value === editBase[key]) get('task-' + key).value = latest[key];
    }
  }
  editBase = latest;
  refreshEditConflict();
  message(get('edit-message'), 'Saved values reviewed. Your draft is ready to save.');
};

get('edit-form').addEventListener('input', refreshEditConflict);
get('edit-form').onsubmit = async event => {
  event.preventDefault();
  const task = byId.get(editBase?.id);
  if (!task || busy || editConflict) return;
  const title = get('task-title');
  const criteria = get('task-criteria');
  for (const field of [title, criteria]) {
    if (field.value.trim()) continue;
    field.value = '';
    field.reportValidity();
    return;
  }
  if (repositoryPlan) {
    const entries = Object.entries(repositoryDraft()).filter(
      ([key, value]) => value !== editBase[key]
    );
    const metadata = Object.fromEntries(entries.filter(([key]) => !Object.hasOwn(markdownFields, key)));
    const details = Object.fromEntries(entries.filter(([key]) => Object.hasOwn(markdownFields, key)));
    const feedback = get('edit-message');
    if (Object.keys(metadata).length) {
      if (!await saveUpdates({ [task.id]: metadata }, feedback, editBase)) return;
      editBase = { ...editBase, ...metadata };
      refreshEditConflict();
    }
    if (Object.keys(details).length && !await saveUpdates({ [task.id]: details }, feedback, editBase)) {
      if (Object.keys(metadata).length) {
        message(feedback, 'Task metadata saved. Markdown details could not be saved. ' + feedback.textContent, true);
      }
      return;
    }
    returnToDetails();
    return;
  }
  const fields = {
    title: title.value.trim(),
    criteria: criteria.value.trim(),
    notes: get('task-notes').value.trim(),
    complete: get('task-complete').checked
  };
  const effort = get('task-scope');
  if (effort) fields.scope = effort.value;
  if (await saveUpdates({ [task.id]: fields }, get('edit-message'))) returnToDetails();
};

function planStructure(plan) {
  return JSON.stringify([plan.areas, plan.waves, plan.tasks.map(
    ({id, wave, area, scope, requires, agent}) => [id, wave, area, scope, requires, agent]
  )]);
}

function adoptPlan(plan) {
  const rebuild = planStructure(plan) !== planStructure({areas, waves: waveTitles, tasks});
  const focus = rebuild && [...cards].find(([, {button, check}]) =>
    button === document.activeElement || check === document.activeElement
  );
  const focusControl = focus && document.activeElement === focus[1].check ? 'check' : 'button';
  const track = get('track');
  const scroll = track.scrollLeft;
  repositoryPlan = plan.format === 'repository';
  get('start-import').hidden = repositoryPlan;
  ({ areas, tasks, waves: waveTitles, revision } = plan);
  byId = new Map(tasks.map(task => [task.id, task]));
  completed = new Set(tasks.filter(task => task.complete).map(task => task.id));
  if (!byId.has(selected)) selected = undefined;
  if (rebuild) {
    buildBoard();
    track.scrollLeft = scroll;
    if (focus) (cards.get(focus[0])?.[focusControl] ?? track).focus({preventScroll: true});
  }
  get('progress-panel').hidden = get('work-areas').hidden = false;
  render();
  refreshEditConflict();
  refreshImportAvailability();
}

async function loadProject() {
  try {
    const response = await fetch('api/project');
    if (!response.ok) return;
    const project = await response.json();
    document.title = project.title;
    get('project-name').textContent = project.name;
    get('project-title').textContent = project.title;
    for (const [id, value] of [
      ['project-workspace', project.workspace && '/  ' + project.workspace],
      ['project-description', project.description]
    ]) {
      get(id).textContent = value;
      get(id).hidden = !value;
    }
    get('project-overview').hidden = !project.overview;
    const breadcrumb = document.getElementById('plan-breadcrumb');
    if (breadcrumb) {
      breadcrumb.querySelector('[aria-current]').textContent = project.title;
      breadcrumb.hidden = !project.hasPlanPicker;
    }
  } catch {
    // The plan still works with generic labels if project information is unavailable.
  }
}

async function requestPlan(options) {
  const response = await fetch('api/plan', options);
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.error), { status: response.status });
  return result;
}

function message(node, text, error = false) {
  node.textContent = text;
  node.hidden = !text;
  node.dataset.error = error;
}

function setBusy(value) {
  busy = value;
  for (const { check } of cards.values()) check.disabled = value;
  get('start-import').disabled = value || !revision;
  refreshImportAvailability();
  for (const id of ['reload', 'edit-reload', 'close-edit', 'cancel-edit', 'cancel-import', 'acknowledge-edit']) {
    get(id).disabled = value;
  }
  get('save-edit').disabled = value || editConflict;
  if (!busy) refreshLivePlan();
}

async function loadPlan(feedback, keepDraft = false) {
  if (busy) return;
  const initialLoad = get('plan-view').hidden;
  setBusy(true);
  try {
    adoptPlan(await requestPlan());
    if (initialLoad) get('plan-view').hidden = false;
    get('edit-reload').hidden = true;
    if (keepDraft) {
      message(feedback, selected ?
        'Saved plan reloaded. Review your draft before saving again.' :
        'Saved plan reloaded. This task no longer exists. Copy your draft before closing.');
    } else {
      message(feedback, '');
    }
  } catch {
    if (initialLoad) get('plan-view').hidden = false;
    message(feedback, 'Could not load the plan. Check the launcher output and try reloading.', true);
  } finally {
    setBusy(false);
  }
}

async function saveUpdates(updates, feedback, editValues) {
  if (busy) return false;
  setBusy(true);
  message(feedback, 'Saving…');
  try {
    let payload = { revision, updates };
    if (repositoryPlan) {
      const [[taskId, changes]] = Object.entries(updates);
      const task = editValues ?? byId.get(taskId);
      const base = Object.fromEntries(Object.keys(changes).map(key => [key, task[key]]));
      payload = { revision, task_id: taskId, base, changes };
    }
    const plan = await requestPlan({
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    adoptPlan(plan);
    message(get('plan-message'), 'Saved to the project plan.');
    return true;
  } catch (error) {
    if (repositoryPlan && error.status === 409) {
      try {
        adoptPlan(await requestPlan());
      } catch {
        // Live updates and the reload control can fetch the values again.
      }
    }
    const detail = error instanceof TypeError ?
      'Could not reach the plan service. Check the launcher and try again.' : error.message;
    message(feedback, detail, true);
    if (feedback === get('edit-message')) get('edit-reload').hidden = false;
    return false;
  } finally {
    setBusy(false);
  }
}

const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function validImportField(field, value) {
  if (field === 'complete') return typeof value === 'boolean';
  return typeof value === 'string' && [...value].length <= 8192 && !/[\u0000\uD800-\uDFFF]/u.test(value)
    && (field === 'notes' || value.trim());
}

function validateImport(candidate) {
  if (!isObject(candidate) || candidate.version !== 1 || !isObject(candidate.updates)) {
    throw new Error('Choose a version 1 browser progress export.');
  }
  for (const [id, fields] of Object.entries(candidate.updates)) {
    if (!byId.has(id)) throw new Error('Unknown task ID in the import: ' + id + '.');
    if (!isObject(fields) || !Object.keys(fields).length) throw new Error('Invalid changes for ' + id + '.');
    for (const [field, value] of Object.entries(fields)) {
      if (!Object.hasOwn(importedFields, field) || !validImportField(field, value)) {
        throw new Error('Invalid ' + field + ' value for ' + id + '.');
      }
    }
  }
  return candidate.updates;
}

const importDialog = get('import-dialog');
let importRevision;
let importEntries = [];

function openImport(updates) {
  const changes = get('import-changes');
  changes.replaceChildren();
  importEntries = [];
  importRevision = revision;
  const display = value => typeof value === 'boolean' ? (value ? 'Complete' : 'Incomplete') : (value || '(empty)');
  for (const [id, fields] of Object.entries(updates)) {
    const saved = byId.get(id);
    const group = element('fieldset');
    group.append(element('legend', '', id + ' · ' + saved.title));
    for (const [field, value] of Object.entries(fields)) {
      if (value === saved[field]) continue;
      const label = element('label');
      const check = element('input');
      check.type = 'checkbox';
      const difference = element('span');
      difference.append(
        element('strong', '', importedFields[field]),
        element('span', '', 'Saved: ' + display(saved[field])),
        element('span', '', 'Imported: ' + display(value))
      );
      label.append(check, difference);
      group.append(label);
      importEntries.push({ id, field, value, check });
    }
    if (group.querySelector('input')) changes.append(group);
  }
  if (!importEntries.length) {
    message(get('plan-message'), 'The import has no differences from the saved plan.');
    return;
  }
  message(get('import-message'), '');
  get('save-import').disabled = true;
  importDialog.showModal();
}

get('start-import').onclick = () => get('import-file').click();
get('import-file').onchange = async event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file || busy) return;
  const feedback = get('plan-message');
  try {
    if (file.size > 4 * 1024 * 1024) throw new Error('The progress export is too large.');
    let candidate;
    try {
      candidate = JSON.parse(await file.text());
    } catch {
      throw new Error('The progress export is not valid JSON.');
    }
    openImport(validateImport(candidate));
  } catch (error) {
    message(feedback, error.message, true);
  }
};
function refreshImportAvailability() {
  const stale = importRevision !== revision;
  get('save-import').disabled = busy || stale || !importEntries.some(({check}) => check.checked);
  if (importDialog.open && stale) {
    message(get('import-message'), 'The saved plan changed. Close this preview and import the file again.', true);
  }
}
get('import-changes').onchange = refreshImportAvailability;
get('cancel-import').onclick = () => importDialog.close();
importDialog.addEventListener('cancel', event => {
  if (busy) event.preventDefault();
});
get('import-form').onsubmit = async event => {
  event.preventDefault();
  const feedback = get('import-message');
  if (importRevision !== revision) {
    message(feedback, 'The saved plan changed. Close this preview and import the file again.', true);
    return;
  }
  const updates = Object.create(null);
  for (const { id, field, value, check } of importEntries) {
    if (check.checked) (updates[id] ??= {})[field] = value;
  }
  if (Object.keys(updates).length && await saveUpdates(updates, feedback)) importDialog.close();
};

let liveConnected = false;
let snapshotAvailable = false;
let refreshPending = false;
let refreshing = false;
let retryTimer;

async function refreshLivePlan() {
  if (busy || refreshing || !refreshPending || !liveConnected || !snapshotAvailable) return;
  const base = revision;
  refreshPending = false;
  refreshing = true;
  try {
    const plan = await requestPlan();
    if (busy || revision !== base) {
      refreshPending = true;
    } else if (liveConnected && snapshotAvailable) {
      if (plan.revision !== revision) adoptPlan(plan);
      if (!base) message(get('plan-message'), '');
      get('start-import').disabled = false;
      message(get('live-message'), '');
    }
  } catch {
    if (liveConnected && snapshotAvailable) {
      message(get('live-message'), 'Could not refresh the saved plan. Retrying…', true);
      clearTimeout(retryTimer);
      retryTimer = setTimeout(() => {
        refreshPending = true;
        refreshLivePlan();
      }, 750);
    }
  } finally {
    refreshing = false;
    if (refreshPending) refreshLivePlan();
  }
}

function connectLivePlan() {
  const stream = new EventSource('api/plan/events');
  stream.addEventListener('revision', () => {
    liveConnected = snapshotAvailable = true;
    refreshPending = true;
    refreshLivePlan();
  });
  stream.addEventListener('unavailable', event => {
    liveConnected = true;
    snapshotAvailable = false;
    message(get('live-message'), JSON.parse(event.data), true);
  });
  stream.onerror = () => {
    liveConnected = false;
    message(get('live-message'), 'Live updates disconnected. Reconnecting…', true);
  };
}

get('reload').onclick = () => loadPlan(get('plan-message'));
get('edit-reload').onclick = () => loadPlan(get('edit-message'), true);

get('reset').onclick = () => {
  const previous = cards.get(selected);
  selected = undefined;
  render();
  previous?.button.focus();
};
get('details').onclick = () => showDetails();
if (fromFile) {
  get('file-view').hidden = false;
} else {
  loadProject();
  loadPlan(get('plan-message'));
  connectLivePlan();
}
