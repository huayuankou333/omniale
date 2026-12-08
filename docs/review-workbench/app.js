'use strict';
const data = JSON.parse(document.getElementById('review-data').textContent);
const storageKey = 'omniale-pages-human-review-v1:' + data.batch;
const main = document.getElementById('main');
const statusNames = {pending:'待复核', draft:'已暂存', confirmed:'确认', revised:'修正', uncertain:'无法判断', excluded:'排除'};
const done = new Set(['confirmed', 'revised', 'excluded']);
const speakerRosterVersion = 'task-roster-v2';
const priorityNames = {first:'第一批 · 优先复核', second:'第二批 · 内容答案', conditional:'按评分用途复核', official:'沿用官方答案'};
const initialOrder = ['05','03','07','12','09','10','13','06','04','02','01','08','11'];
const isFoley = c => c.id === '07' || c.id === '12';
const reviewItems = c => c.id === '05' ? c.items.filter(i => i.speaker_review) : c.items;
const total = data.cases.reduce((sum, c) => sum + reviewItems(c).length, 0);
const filterByCase = {};
const sessionMedia = new Map();
const localMediaOrigin = 'http://127.0.0.1:8765';
const localMediaConnected = new Set();
let records = {};
let notes = {};
let storageAvailable = true;
let toastTimer;
let routeState;

const html = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[char]);
const keyOf = (c,i) => `${c.id}/${i.id}`;
function legacySpeakerSelection(c, i, record) {
  return c.id === '05' && i.speaker_review && record &&
    record.status !== 'excluded' && record.speaker_roster !== speakerRosterVersion &&
    (record.fields?.role || record.raw?.role);
}
function statusOf(c, i) {
  const record = records[keyOf(c,i)];
  if (isFoley(c)) {
    const decision = foleyDecision(c,i);
    return decision === 'yes' ? 'confirmed' : decision === 'no' ? 'excluded' : 'pending';
  }
  if (c.id==='06' && i.group==='剧情与配乐转折' && done.has(record?.status) && record.fields && !record.fields.emotion_before) return 'pending';
  return legacySpeakerSelection(c, i, record) ? 'pending' : record?.status || 'pending';
}
const resolved = c => reviewItems(c).filter(i => done.has(statusOf(c,i))).length;
const caseHref = (c, role='', id='') => `#case/${c.id}${role ? '/role/' + role : ''}${id ? '/item/' + id : ''}`;
const assetURL = url => url;
const linkMarkup = link => link.url ? `<a href="${html(assetURL(link.url))}" target="_blank" rel="noopener">${html(link.label)} ↗</a>` : '';

try {
  const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
  if (saved && saved.records && saved.notes) {
    for (const [key, value] of Object.entries(saved.records)) {
      if (!records[key] || value.updated_at >= records[key].updated_at) records[key] = value;
    }
    Object.assign(notes, saved.notes);
  }
} catch {
  storageAvailable = false;
}
function indicator() {
  const node = document.getElementById('save-indicator');
  node.classList.toggle('warning', !storageAvailable);
  node.textContent = storageAvailable ? '进度保存在此浏览器' : '浏览器存储不可用，请导出 JSON';
}
function persist() {
  try {
    localStorage.setItem(storageKey, JSON.stringify({records, notes}));
    storageAvailable = true;
  } catch {
    storageAvailable = false;
  }
  indicator();
}
async function importReviews(file) {
  try {
    const payload = JSON.parse(await file.text());
    if (payload.format !== 'omniale.human-review.export.v1' || payload.batch !== data.batch ||
        JSON.stringify(payload.source_sha256) !== JSON.stringify(data.source_sha256) || !Array.isArray(payload.cases)) {
      throw new Error('此文件与当前标注批次不匹配。');
    }
    let imported = 0;
    for (const part of payload.cases) {
      const c = data.cases.find(c => c.id === part.id);
      if (!c || !part.records) continue;
      for (const i of c.items) {
        const key = keyOf(c,i);
        const record = part.records[i.id];
        if (!record || !Object.hasOwn(statusNames, record.status) || typeof record.updated_at !== 'string') continue;
        if (records[key] && records[key].updated_at > record.updated_at) continue;
        records[key] = record;
        imported++;
      }
      if (!notes[c.id] && typeof part.note === 'string') notes[c.id] = part.note;
    }
    persist();
    renderPage();
    toast(`已导入 ${imported} 条复核记录。`);
  } catch (error) { toast(`导入失败。${error.message}`); }
}
function exportReviews() {
  const cases = data.cases.map(c => ({
    format:'omniale.human-review.case.v1', batch:data.batch, source_sha256:data.source_sha256,
    id:c.id, slug:c.slug, title:c.title, repository_number:c.global, note:notes[c.id] || '',
    records:Object.fromEntries(c.items.filter(i => records[keyOf(c,i)]).map(i => [i.id, records[keyOf(c,i)]])),
  }));
  const blob = new Blob([JSON.stringify({format:'omniale.human-review.export.v1', batch:data.batch,
    source_sha256:data.source_sha256, exported_at:new Date().toISOString(), cases}, null, 2) + '\n'], {type:'application/json'});
  const address = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = address;
  link.download = 'omniale-human-review.json';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(address), 30000);
  toast('已导出复核结果。');
}
function toast(message) {
  const node = document.getElementById('toast');
  node.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.textContent=''; }, 4200);
}

function roleCards(c, role='', includeAll=true) {
  return `<section class="roles"><h2>05 跨镜头对白 · 人物卡</h2><div class="role-grid">
    ${includeAll ? `<a class="role-card" href="${caseHref(c)}"${!role?' aria-current="page"':''}>全部人物</a>` : ''}
    ${c.roles.map(r=>`<a class="role-card" href="${caseHref(c,r.label)}"${role===r.label?' aria-current="page"':''} aria-label="人物 ${r.label} ${html(r.name)}" title="${html(r.description)}">${r.image ? `<img src="${html(assetURL(r.image))}" alt="">` : ''}<span>${r.label}</span></a>`).join('')}
  </div></section>`;
}

function home() {
  const complete = data.cases.reduce((sum,c) => sum + resolved(c),0);
  const openTop = initialOrder.map(id => data.cases.find(c => c.id === id)).find(c => reviewItems(c).some(i => !done.has(statusOf(c,i))));
  main.innerHTML = `<div class="frame">
    <section class="hero">
      <div><h1>人工标注复核</h1><p>打开题目，对照证据逐条确认或修正。提交时自动保存在此浏览器，可用顶部按钮导出 JSON。</p>
      <div class="actions">${openTop ? `<a class="btn" href="${caseHref(openTop)}">${complete ? '继续复核' : '开始复核'} · ${openTop.id} →</a>` : ''}</div></div>
      <div class="hero-stats"><div><span>题目</span><strong>${data.cases.length}</strong></div><div><span>已处理 / 全部复核记录</span><strong>${complete} / ${total}</strong></div><progress value="${complete}" max="${total}" aria-label="总复核进度"></progress></div>
    </section>
    ${Object.entries(priorityNames).map(([p,label]) => `<section class="group"><h2>${label}</h2><div class="case-grid">
      ${initialOrder.map(id => data.cases.find(c => c.id === id)).filter(c => c.priority === p).map(c => `
        <a class="case-card" href="${caseHref(c)}"><div class="case-meta"><span>题目 ${c.id} · 总编号 ${c.global}</span><span class="arrow" aria-hidden="true">↗</span></div>
        <h3>${html(c.title)}</h3><p>${html(c.blurb)}</p><span class="case-state">${reviewItems(c).length ? `${resolved(c)} / ${reviewItems(c).length} 已处理` : '可记录异常'}</span></a>`).join('')}
    </div></section>${p === 'first' ? roleCards(data.cases.find(c=>c.id==='05'),'',false) : ''}`).join('')}
  </div>`;
}
function caseNav(c) {
  return `<nav class="case-steps" aria-label="题目导航"><a href="#">← 总览</a>${data.cases.map(x=>`<a href="${caseHref(x)}" title="${html(x.title)}"${x.id===c.id ? ' aria-current="page"' : ''}>${x.id}</a>`).join('')}</nav>`;
}

function renderSpeakerReview(c, itemId, role) {
  const lines = reviewItems(c);
  const roles = new Map(c.roles.map(person => [person.label, person]));
  const roleLabel = value => roles.has(value) ? `${value} · ${roles.get(value).name}` : '未确定';
  const conflicts = lines.filter(i => i.speaker_review.conflict).length;
  main.innerHTML = `<div class="frame">
    ${caseNav(c)}
    <section class="case-head">
      <h1>05 · ${html(c.title)}</h1>
      <p>按原片顺序核对 ${lines.length} 句台词，${conflicts} 句曾在旧版标注中出现分歧。选定人物后点「提交」。</p>
      <div class="speaker-tools">
        <label><input id="speaker-conflicts" type="checkbox"> 只看待核分歧或旧提交</label>
        <span id="speaker-progress" role="status"></span>
      </div>
    </section>
    <div class="speaker-layout">
      <aside class="panel speaker-roster" aria-labelledby="speaker-roster-title">
        <h2 id="speaker-roster-title">人物参考</h2>
        <ul class="speaker-portraits">${c.roles.map(person => `<li title="${html(person.description)}">
          <img src="${html(assetURL(person.image))}" alt=""><strong>${html(person.label)}</strong>
          <span>${html(person.name)}</span>
        </li>`).join('')}</ul>
      </aside>
      <div class="speaker-content">
      <div class="speaker-list">${lines.map(i => {
      const annotation = i.speaker_review;
      const clip = i.media[0];
      const record = records[keyOf(c,i)];
      const legacyRole = legacySpeakerSelection(c, i, record);
      const currentRole = legacyRole ? annotation.current_role : record?.fields?.role ?? annotation.current_role;
      const status = statusOf(c,i);
      return `<article class="panel speaker-line" id="speaker-${i.id}">
        <div class="speaker-clip">${clip?.url
          ? `<video controls playsinline preload="none" src="${html(assetURL(clip.url))}" aria-label="${i.id} 原声片段"></video>`
          : '<p class="subtle">未找到原声片段</p>'}</div>
        <div class="speaker-body">
          <div class="speaker-meta"><span>${i.id} · 原片 ${annotation.start_s.toFixed(2)} 秒</span>
          ${annotation.conflict ? '<span class="speaker-conflict">旧版分歧</span>' : ''}</div>
          <h2 lang="en">${html(annotation.transcript)}</h2>
          <p class="speaker-current"><span data-role-source>${done.has(status) ? '当前标注' : '题包暂定'}</span> <strong data-current-role>${html(roleLabel(currentRole))}</strong></p>
          ${legacyRole ? `<p class="speaker-conflict speaker-legacy" data-legacy-role>旧头像下选了 ${html(legacyRole)}，请对照新头像重新确认。</p>` : ''}
          <form data-speaker="${i.id}">
            <label for="role-${i.id}">说话人物</label>
            <div class="speaker-input">
              <select id="role-${i.id}" required><option value="">选择人物</option>${[...roles.keys()].map(value => `<option value="${value}"${currentRole === value ? ' selected' : ''}>${html(roleLabel(value))}</option>`).join('')}</select>
              <button class="btn primary" type="submit">提交</button>
              <span data-speaker-status class="speaker-status" role="status">${done.has(status) ? statusNames[status] : ''}</span>
            </div>
          </form>
        </div>
      </article>`;
    }).join('')}</div>
      <p id="speaker-empty" hidden>优先复核的台词已全部处理。</p>
      </div>
    </div>
  </div>`;

  const filter = document.getElementById('speaker-conflicts');
  const progress = document.getElementById('speaker-progress');
  const empty = document.getElementById('speaker-empty');
  function refreshList() {
    let remaining = 0;
    for (const line of lines) {
      const record = records[keyOf(c,line)];
      const needsPriorityReview = line.speaker_review.conflict || legacySpeakerSelection(c, line, record);
      const pendingConflict = needsPriorityReview && !done.has(statusOf(c,line));
      if (pendingConflict) remaining++;
      const card = document.getElementById(`speaker-${line.id}`);
      card.hidden = filter.checked && !pendingConflict;
      if (card.hidden) card.querySelector('video')?.pause();
    }
    progress.textContent = `${resolved(c)} / ${lines.length} 已处理 · ${remaining} 句优先待核`;
    empty.hidden = !filter.checked || remaining !== 0;
  }
  filter.addEventListener('change', refreshList);
  refreshList();
  const byId = new Map(lines.map(i => [i.id, i]));
  main.querySelector('.speaker-list').addEventListener('submit', event => {
    event.preventDefault();
    const form = event.target;
    const line = byId.get(form.dataset.speaker);
    const selectedRole = form.querySelector('select').value;
    if (!line || !roles.has(selectedRole)) return;
    const key = keyOf(c,line);
    const previous = records[key];
    const status = selectedRole === line.speaker_review.current_role ? 'confirmed' : 'revised';
    records[key] = {
      ...previous,
      status,
      review_scope: 'speaker_role',
      speaker_roster: speakerRosterVersion,
      raw: {...previous?.raw, role:selectedRole},
      fields: {...previous?.fields, role:selectedRole},
      updated_at: new Date().toISOString(),
    };
    delete records[key].requires_speaker_review;
    persist();
    const row = form.closest('article');
    row.querySelector('[data-current-role]').textContent = roleLabel(selectedRole);
    row.querySelector('[data-role-source]').textContent = '当前标注';
    row.querySelector('[data-legacy-role]')?.remove();
    form.querySelector('[data-speaker-status]').textContent = '已提交';
    refreshList();
    toast(`${line.id} 已记录。`);
  });

  const target = itemId ? lines.find(i => i.id === itemId.split('-')[0]) : role ? lines.find(i => i.speaker_review.current_role === role) : null;
  if (target) requestAnimationFrame(() => document.getElementById(`speaker-${target.id}`)?.scrollIntoView());
}

function renderPage() {
  const parts = location.hash.slice(1).split('/');
  const c = parts[0] === 'case' ? data.cases.find(c => c.id === parts[1]) : null;
  routeState = c ? {c} : null;
  if (!c) {
    home();
    document.title = '人工标注复核 · OmniALE';
    return;
  }
  const role = parts.includes('role') ? parts[parts.indexOf('role')+1] : '';
  const itemId = parts.includes('item') ? parts[parts.indexOf('item')+1] : '';
  document.title = `${c.id} ${c.title} · OmniALE 人工复核`;
  if (c.id === '05') renderSpeakerReview(c, itemId, role);
  else renderCaseReview(c, itemId);
}

function displayValue(f, raw) {
  if (f.type==='select') return f.options[raw] || raw;
  if (f.type==='ranges') return raw.filter(([a,b]) => a || b).map(([a,b])=>`${a || '?'}–${b || '?'}`).join('、');
  if (f.type==='json') {
    try {
      const value = JSON.parse(raw);
      return value?.length ? `${value.length} 项（展开查看）` : '';
    } catch { return '待检查'; }
  }
  return raw;
}
const quickField = f => f.type === 'select' || f.type === 'ranges' || f.schema || f.tags;
function currentMarkup(i, raw) {
  const visible = i.fields.filter(f=>!quickField(f)).map(f => [f.label,displayValue(f,raw[f.key] ?? formValue(f))]).filter(([, value]) => value);
  return visible.length ? `<dl class="current-fields">${visible.map(([label, value]) => `<div><dt>${html(label)}</dt><dd>${html(value)}</dd></div>`).join('')}</dl>` : '';
}

function renderCaseReview(c, itemId) {
  const rows = reviewItems(c);
  const remembered = filterByCase[c.id] ||= {priority:false, todo:false};
  main.innerHTML = `<div class="frame">
    ${caseNav(c)}
    <section class="case-head"><div class="case-overline">题目 ${c.id} · ${priorityNames[c.priority]}</div><h1>${html(c.title)}</h1>
      <p>${html(c.guide)}</p>
      <div class="case-links">${c.links.map(linkMarkup).join('')}</div>
    </section>
    ${data.static_pages && (c.id==='04' || c.id==='13') ? mediaConnectionPanel(c) : ''}
    ${rows.length ? `<div class="review-filters panel" aria-label="条目筛选">
      <label><input id="priority-only" type="checkbox" ${remembered.priority && !itemId ? 'checked' : ''}> 只看优先</label>
      <label><input id="todo-only" type="checkbox" ${remembered.todo && !itemId ? 'checked' : ''}> 只看待核</label>
      <select id="item-jump" aria-label="跳到指定条目"><option value="">跳到条目</option>${rows.map(i=>`<option value="${html(i.id)}">${html(i.id)} · ${html(i.title)}</option>`).join('')}</select>
      <span id="case-progress" role="status"></span>
    </div>
    <div class="review-cards">${rows.map(i => isFoley(c) ? foleyCard(c,i) : reviewCard(c,i)).join('')}</div>
    <p class="panel empty" id="case-empty" hidden>没有符合筛选条件的条目。</p>` : ''}
    <section class="panel editor case-note"><label class="field" for="case-note"><span class="field-label">题目备注</span>
    <textarea id="case-note" placeholder="记录整题共用的口径、素材问题或异常。">${html(notes[c.id] || '')}</textarea></label></section>
  </div>`;
  document.getElementById('case-note').addEventListener('input', event => {
    notes[c.id] = event.target.value;
    persist();
  });
  if (!rows.length) return;
  main.querySelector('#connect-review-media')?.addEventListener('click', event => connectReviewMedia(c, event.currentTarget));
  for (const input of main.querySelectorAll('#media-folder,#media-files')) {
    input.addEventListener('change', () => loadCaseMedia(c, input.files));
  }
  const priorityFilter = document.getElementById('priority-only');
  const todoFilter = document.getElementById('todo-only');
  const jump = document.getElementById('item-jump');
  function refreshCards() {
    let shown = 0;
    for (const i of rows) {
      const card = document.getElementById(`review-${i.id}`);
      card.hidden = (priorityFilter.checked && i.tier!==1) || (todoFilter.checked && done.has(statusOf(c,i)));
      if (!card.hidden) shown++;
      else card.querySelectorAll('video,audio').forEach(player => player.pause());
    }
    document.getElementById('case-empty').hidden = shown > 0;
    document.getElementById('case-progress').textContent = `${resolved(c)} / ${rows.length} 已处理` + (shown < rows.length ? ` · 显示 ${shown} 项` : '');
  }
  for (const [input,key] of [[priorityFilter,'priority'],[todoFilter,'todo']]) {
    input.addEventListener('change', () => { remembered[key] = input.checked; refreshCards(); });
  }
  jump.addEventListener('change', () => {
    if (!jump.value) return;
    const target = document.getElementById(`review-${jump.value}`);
    if (target.hidden) {
      priorityFilter.checked = false;
      todoFilter.checked = false;
      refreshCards();
    }
    target.scrollIntoView({block:'start'});
  });
  for (const i of rows) {
    const card = document.getElementById(`review-${i.id}`);
    if (isFoley(c)) bindFoleyCard(c,i,card,refreshCards);
    else bindReviewCard(c,i,card,refreshCards);
  }
  refreshCards();
  if (itemId && rows.some(i => i.id === itemId)) {
    jump.value = itemId;
    requestAnimationFrame(() => document.getElementById(`review-${itemId}`).scrollIntoView({block:'start'}));
  }
}

function foleyDecision(c, i) {
  const record = records[keyOf(c,i)];
  if (record?.status === 'excluded') return 'no';
  if (!done.has(record?.status)) return '';
  return record.fields?.required || record.raw?.required || '';
}

function foleyStatus(c, i) {
  const decision = foleyDecision(c,i);
  if (decision === 'yes') return '已纳入';
  if (decision === 'no') return '已排除';
  return '待复核';
}

function foleyCard(c, i) {
  const clip = i.media[0];
  const decision = foleyDecision(c,i);
  return `<article class="panel review-card speaker-line foley-line" id="review-${i.id}">
    <div class="speaker-clip">
      ${clip.start != null ? mediaMarkup(c,clip,0) : `<p class="review-meta">${html(clip.label)}</p>
      ${clip.url ? `<video controls playsinline preload="none" src="${html(assetURL(clip.url))}" aria-label="${html(i.id+' 原片片段')}"></video>` : '<p class="subtle">原片片段暂不可用。</p>'}`}
    </div>
    <div class="speaker-body">
      <p class="review-meta"><strong>${html(i.id)}</strong> · ${html(i.group)}${i.tier === 1 ? ' <span>优先</span>' : ''}</p>
      <h2>${html(i.title)}</h2>
      <p class="speaker-current">${html(i.summary)}</p>
      ${evidenceMarkup(i.evidence)}
      <div class="status-choices" role="group" aria-label="是否纳入必做拟音">
        <button type="button" class="btn${decision === 'yes' ? ' primary' : ''}" data-inclusion="yes" aria-pressed="${decision === 'yes'}">纳入</button>
        <button type="button" class="btn${decision === 'no' ? ' primary' : ''}" data-inclusion="no" aria-pressed="${decision === 'no'}">排除</button>
        <span class="speaker-status" data-foley-status aria-live="polite">${foleyStatus(c,i)}</span>
      </div>
    </div>
  </article>`;
}

function bindFoleyCard(c, i, card, refreshCards) {
  if (i.media[0]?.start != null) bindMedia(c,i,card);
  const buttons = [...card.querySelectorAll('[data-inclusion]')];
  for (const button of buttons) {
    button.addEventListener('click', () => {
      const required = button.dataset.inclusion;
      const key = keyOf(c,i);
      records[key] = {
        status: required === 'yes' ? 'confirmed' : 'excluded',
        review_scope: 'event_inclusion',
        raw: {required},
        fields: {required},
        note: records[key]?.note || '',
        updated_at: new Date().toISOString(),
      };
      for (const option of buttons) {
        const selected = option === button;
        option.classList.toggle('primary', selected);
        option.setAttribute('aria-pressed', selected);
      }
      card.querySelector('[data-foley-status]').textContent = foleyStatus(c,i);
      persist();
      refreshCards();
      toast(`${i.id} 已记录。`);
    });
  }
}

function reviewCard(c, i) {
  const record = records[keyOf(c,i)];
  const current = {...defaultForm(i), ...record?.raw};
  const simple = i.fields.filter(quickField);
  return `<article class="panel review-card" id="review-${i.id}">
    <header><p class="review-meta"><strong>${html(i.id)}</strong> · ${html(i.group)}${i.tier===1?' <span>优先</span>':''} <span data-item-status>${statusNames[statusOf(c,i)]}</span></p>
    <h2>${html(i.title)}</h2>${i.summary?`<p class="subtle">${html(i.summary)}</p>`:''}</header>
    <div class="review-card-body${i.media.length ? ' with-media' : ''}">
      ${i.media.length ? `<div class="review-materials">${i.media.map((m,index)=>mediaMarkup(c,m,index)).join('')}</div>` : ''}
      <div class="review-fields">
        <p class="field-label">当前标注</p><div data-current>${currentMarkup(i,current)}</div>
        ${i.tip?`<p class="subtle review-tip">${html(i.tip)}</p>`:''}
        ${evidenceMarkup(i.evidence)}
        ${simple.length ? `<div class="form-grid quick-fields" data-quick>${simple.map(f=>fieldMarkup(f,current[f.key],`${i.id}-quick`)).join('')}</div>` : ''}
        <details data-edit><summary>${simple.length ? '其他字段与复核说明' : '修改标注或填写说明'}</summary><div data-review-form></div></details>
        <div class="status-choices" aria-label="复核结论">
          <button type="button" class="btn primary" data-submit-review>提交</button>
          <button type="button" class="btn" data-status="uncertain">无法判断</button>
          <button type="button" class="btn" data-status="excluded">排除</button>
        </div>
        <p class="form-error" data-form-error role="alert" hidden></p>
      </div>
    </div>
  </article>`;
}

function bindReviewCard(c, i, card, refreshCards) {
  bindMedia(c,i,card);
  const key = keyOf(c,i);
  const defaults = defaultForm(i);
  const edit = card.querySelector('[data-edit]');
  const current = card.querySelector('[data-current]');
  const quick = card.querySelector('[data-quick]');
  const advanced = i.fields.filter(f=>!quickField(f));
  const error = card.querySelector('[data-form-error]');
  let form = null;
  function showError(message) {
    error.textContent = message;
    error.hidden = !message;
  }
  function openEditor() {
    if (form) return;
    const entry = records[key];
    const raw = {...defaults, ...entry?.raw};
    form = card.querySelector('[data-review-form]');
    form.className = 'form-grid';
    form.innerHTML = `${advanced.map(f => fieldMarkup(f,raw[f.key],i.id)).join('')}
      <label class="field wide"><span class="field-label">复核说明</span>
      <textarea data-review-note placeholder="填写判断依据或原因。">${html(entry?.note || '')}</textarea></label>`;
    form.addEventListener('input', saveDraft);
  }
  function readRaw() {
    return {...defaults, ...records[key]?.raw, ...(quick ? readFields(quick,i) : {}), ...(form ? readFields(form,i) : {})};
  }
  function readNote() {
    return form ? form.querySelector('[data-review-note]').value : records[key]?.note || '';
  }
  function updateCard(raw,refresh) {
    card.querySelector('[data-item-status]').textContent = statusNames[statusOf(c,i)];
    current.innerHTML = currentMarkup(i,raw);
    if (refresh) refreshCards();
  }
  function saveDraft() {
    const raw = readRaw();
    records[key] = {status:'draft', raw, note:readNote(), updated_at:new Date().toISOString()};
    showError('');
    persist();
    updateCard(raw,false);
  }
  card.addEventListener('input', event => { const widget = event.target.closest('[data-structured-field]'); if (widget) syncStructured(widget); }, true);
  quick?.addEventListener('input', saveDraft);
  edit.addEventListener('toggle', () => { if (edit.open) openEditor(); });
  card.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-remove-option') || button.hasAttribute('data-add-option')) {
      const widget = button.closest('[data-structured-field]');
      const field = i.fields.find(f => f.key === widget.dataset.structuredField);
      const groups = widget.querySelector('[data-option-groups]');
      if (button.hasAttribute('data-add-option')) groups.insertAdjacentHTML('beforeend', optionGroupMarkup(field, {}));
      else button.closest('[data-option-group]').remove();
      syncStructured(widget); saveDraft(); return;
    }
    if (button.hasAttribute('data-remove-range')) {
      button.closest('.range-line').remove();
      saveDraft();
      return;
    }
    if (button.dataset.addRange) {
      const f = i.fields.find(f=>f.key===button.dataset.addRange);
      const ranges = button.parentElement.querySelector('[data-ranges]');
      ranges.insertAdjacentHTML('beforeend',rangeMarkup(['',''],f.frames,f.limit));
      ranges.lastElementChild.querySelector('input').focus();
      saveDraft();
      return;
    }
    if (!button.hasAttribute('data-submit-review') && !button.dataset.status) return;
    const raw = readRaw();
    const note = readNote().trim();
    let status = button.dataset.status;
    let fields = null;
    try {
      if (status) {
        if (!note) throw new Error('请填写复核说明后再提交。');
      } else {
        fields = typedFields(i,raw);
        validateReview(c,i,fields);
        status = JSON.stringify(fields)===JSON.stringify(typedFields(i,defaults)) ? 'confirmed' : 'revised';
      }
      records[key] = {status,raw,fields,note,updated_at:new Date().toISOString()};
      persist();
      showError('');
      edit.open = false;
      updateCard(raw,true);
      toast(`${i.id} 已记录。`);
    } catch (error) {
      edit.open = true;
      openEditor();
      showError(error.message);
    }
  });
}
function formValue(f) {
  if (f.type === 'json') return JSON.stringify(f.value,null,2);
  if (f.type === 'ranges') return f.value.map(row=>row.map(n=>String(n)));
  return String(f.value ?? '');
}
function defaultForm(i) {
  return Object.fromEntries(i.fields.map(f=>[f.key, formValue(f)]));
}
function rangeMarkup(value, frame, limit) {
  const extra = `min="0" ${limit == null ? '' : `max="${limit}"`} step="${frame ? 1 : 'any'}"`;
  return `<div class="range-line"><label>起<input type="number" ${extra} value="${html(value[0])}" data-start></label><label>止<input type="number" ${extra} value="${html(value[1])}" data-end></label><button type="button" class="btn range-add" data-remove-range aria-label="删除此区间">移除</button></div>`;
}
const groupLabels = {who:'涉及角色',from:'转折前剧情',to:'转折后剧情',relation:'因果关系',moods:'音乐情绪',energy:'音乐力度',functions:'音乐用途'};
function optionGroupMarkup(f, group) {
  return `<div class="option-group" data-option-group>${Object.entries(f.schema).map(([key, options]) => {
    const selected = Array.isArray(group[key]) ? group[key] : [group[key]];
    return `<div class="option-line" data-option-key="${key}"><strong>${groupLabels[key] || key}</strong>${f.multiple ? Object.entries(options).map(([code,name])=>`<label class="tag-toggle"><input type="checkbox" value="${html(code)}" ${selected.includes(code)?'checked':''}> ${html(name)}</label>`).join('') : `<select aria-label="${groupLabels[key] || key}">${Object.entries(options).map(([code,name])=>`<option value="${html(code)}" ${selected.includes(code)?'selected':''}>${html(name)}</option>`).join('')}</select>`}</div>`;
  }).join('')}<button type="button" class="btn range-add" data-remove-option>移除此方案</button></div>`;
}
function syncStructured(widget) {
  const output=widget.querySelector('[data-field]');
  if (widget.dataset.tags === 'true') output.value=Array.from(widget.querySelectorAll('input:checked'),x=>x.value).join('\n');
  else output.value=JSON.stringify(Array.from(widget.querySelectorAll('[data-option-group]'), group => Object.fromEntries(Array.from(group.querySelectorAll('[data-option-key]'), line => [line.dataset.optionKey, line.querySelector('select')?.value ?? Array.from(line.querySelectorAll('input:checked'),x=>x.value)]))),null,2);
}
function fieldMarkup(f, value, itemId) {
  const id = `field-${itemId}-${f.key}`;
  if (f.type === 'ranges') {
    return `<fieldset class="field" data-range-field="${f.key}"><legend>${html(f.label)}</legend><div data-ranges>${value.map(pair=>rangeMarkup(pair,f.frames,f.limit)).join('')}</div><button type="button" class="btn range-add" data-add-range="${f.key}">＋ 添加区间</button></fieldset>`;
  }
  if(f.schema) {
    let groups; try { groups=JSON.parse(value); } catch {}
    if (!Array.isArray(groups) || groups.some(group => !group || typeof group !== 'object')) groups=f.value;
    return `<fieldset class="field wide structured-field" data-structured-field="${f.key}"><legend>${html(f.label)}</legend><div data-option-groups>${groups.map(group=>optionGroupMarkup(f,group)).join('')}</div><textarea hidden data-field="${f.key}">${html(value)}</textarea><button type="button" class="btn range-add" data-add-option>＋ 添加可接受方案</button></fieldset>`;
  }
  if(f.tags) {
    const selected=value.split(/\s+/);
    return `<fieldset class="field wide structured-field" data-structured-field="${f.key}" data-tags="true"><legend>${html(f.label)}</legend><div class="option-line">${Object.entries({...f.tags,...Object.fromEntries(selected.filter(v=>v&&!Object.hasOwn(f.tags,v)).map(v=>[v,v]))}).map(([code,name])=>`<label class="tag-toggle"><input type="checkbox" value="${html(code)}" ${selected.includes(code)?'checked':''}> ${html(name)}</label>`).join('')}</div><textarea hidden data-field="${f.key}">${html(value)}</textarea></fieldset>`;
  }
  const common = `id="${id}" data-field="${f.key}"`;
  let control;
  if (f.type === 'select') {
    const options = Object.entries(f.options);
    if (value && !Object.hasOwn(f.options,value)) options.push([value,value]);
    control = `<select ${common}><option value="">请选择</option>${options.map(([k,v])=>`<option value="${html(k)}"${k===value?' selected':''}>${html(v)}</option>`).join('')}</select>`;
  } else if (f.type==='textarea' || f.type==='json') {
    control = `<textarea ${common}${f.type==='json'?' data-json spellcheck="false"':''}>${html(value)}</textarea>`;
  } else {
    control = `<input ${common} type="${f.type}" value="${html(value)}" ${f.type==='number'?`min="0" max="${f.maximum}" step="any"`:''}>`;
  }
  return `<label class="field${f.type==='textarea'||f.type==='json'?' wide':''}" for="${id}"><span class="field-label">${html(f.label)}</span>${control}</label>`;
}
function evidenceMarkup(evidence) {
  const shown = evidence.filter(e=>e.text!==null && e.text!==undefined && e.text!=='' && (!Array.isArray(e.text)||e.text.length));
  if (!shown.length) return '';
  return `<details class="evidence"><summary>标注依据</summary><dl>${shown.map(e=>{
    let value = html(e.text);
    if (e.text?.url) value = linkMarkup(e.text);
    else if (typeof e.text==='object') value=`<pre>${html(JSON.stringify(e.text,null,2))}</pre>`;
    return `<dt>${html(e.label)}</dt><dd>${value}</dd>`;
  }).join('')}</dl></details>`;
}
function mediaKey(c,m) {
  return `${c.id}/${m.filename || m.label}`;
}
function mediaConnectionPanel(c) {
  const connected = localMediaConnected.has(c.id);
  return `<section class="panel media-folder">
    <strong>${connected ? '本机素材已接入' : '复核参考素材'}</strong>
    <p class="subtle">连接本机工作台即可在条目内播放原片和参考声。如果浏览器提示，请允许访问本机网络。</p>
    <button type="button" class="btn primary" id="connect-review-media">${connected ? '重新连接' : '连接本机素材'}</button>
    <a class="btn" href="${localMediaOrigin}/#case/${c.id}" target="_blank" rel="noopener">直接打开本机版</a>
    <details><summary>选择已下载的素材</summary>
      <label class="btn">选择解包后的目录<input id="media-folder" type="file" webkitdirectory multiple hidden></label>
      <label class="btn">批量选择文件<input id="media-files" type="file" multiple accept="audio/*,video/*,image/*" hidden></label>
    </details><p class="subtle" id="media-connection-status" role="status"></p>
  </section>`;
}

async function connectReviewMedia(c, button) {
  button.disabled = true;
  const status = main.querySelector('#media-connection-status');
  status.textContent = '正在连接本机工作台…';
  try {
    const response = await fetch(localMediaOrigin+'/review-media-list?case='+c.id, {
      credentials: 'omit', cache: 'no-store', signal: AbortSignal.timeout(25000),
    });
    if (!response.ok) throw new Error('素材服务不可用');
    const manifest = await response.json();
    const names = new Set(manifest.files);
    if (!names.size) throw new Error('本机没有找到对应题包素材');
    for (const item of c.items) for (const m of item.media) {
      if (!names.has(m.filename)) continue;
      const key = mediaKey(c,m);
      if (sessionMedia.has(key) && !sessionMedia.get(key).local) continue;
      const url = localMediaOrigin+'/review-media?'+new URLSearchParams({case:c.id,name:m.filename});
      sessionMedia.set(key,{url, name:m.filename, local:true});
    }
    localMediaConnected.add(c.id);
    if (routeState?.c.id === c.id) renderPage();
    toast(`已接入 ${names.size} 个本机素材。`);
  } catch {
    status.textContent = '网页连接未成功。请使用「直接打开本机版」或选择解包后的素材目录。';
  } finally {
    button.disabled = false;
  }
}

function loadCaseMedia(c, files) {
  const byName=new Map();
  for(const file of files) if(!byName.has(file.name.toLowerCase())) byName.set(file.name.toLowerCase(),file);
  const matched=new Set();
  for(const item of c.items) for(const m of item.media) {
    const filename=(m.filename || '').split('/').pop().toLowerCase();
    const file=byName.get(filename);
    if(!file) continue;
    const key=mediaKey(c,m);
    if(matched.has(key)) continue;
    const old=sessionMedia.get(key); if(old) URL.revokeObjectURL(old.url);
    sessionMedia.set(key,{url:URL.createObjectURL(file),name:file.name}); matched.add(key);
  }
  if(matched.size) renderPage();
  toast(matched.size ? `已匹配 ${matched.size} 个素材文件。` : '找不到匹配文件，请选择解包后的题目目录。');
}
function mediaMarkup(c,m,index) {
  const linked = sessionMedia.get(mediaKey(c,m));
  const url = linked?.url || assetURL(m.url);
  const source = url ? `${linked?.local?' crossorigin="anonymous"':''} src="${html(url)}"` : ' hidden';
  const isImage = m.kind==='image';
  const upstream = m.online_source ? ` <a href="${html(m.online_source)}" target="_blank" rel="noopener">原视频 · 对应时间 ↗</a>` : '';
  const player = isImage ? `<img alt="${html(m.label)}"${source}>` : `<${m.kind} controls preload="none"${m.kind==='video'?' playsinline':''}${source}></${m.kind}>`;
  const controls = !isImage ? `<div class="media-buttons"${url?'':' hidden'} data-media-controls>
    ${m.start != null?'<button type="button" class="btn" data-play-window>播放此处</button>':''}
    ${m.fps?'<button type="button" class="btn" data-step="-1" aria-label="后退一帧">−1 帧</button><button type="button" class="btn" data-step="1" aria-label="前进一帧">+1 帧</button>':''}
    <small data-player-time></small></div>`:'';
  const timestamp = m.start==null?'':` · ${m.start.toFixed(2)}${m.end==null?'':'–'+m.end.toFixed(2)} 秒`;
  return `<div class="media-card" data-media="${index}"><p>${html(m.label)}${timestamp}</p>
    <small data-media-status>${html(m.filename || '')}${url?'':' · 可载入本地素材'}</small>${player}${controls}
    ${!url && m.embed_url ? `<div class="online-video"><button type="button" class="btn" data-online-play>播放官方教程</button><a href="${html(m.online_source)}" target="_blank" rel="noopener">官方播放器 ↗</a><div data-online-frame></div></div>`:''}
    <details${url?'':' open'}><summary>${url?'更换本地文件':'载入本地文件'}</summary><input aria-label="选择${html(m.label)}文件" data-media-input type="file" accept="${m.kind}/*"></details></div>`;
}
function bindMedia(c,i,editor) {
  for (const [index,m] of i.media.entries()) {
    const card = editor.querySelector(`[data-media="${index}"]`);
    const player = card.querySelector('video,audio,img');
    const online = card.querySelector('[data-online-play]');
    online?.addEventListener('click', () => {
      const frame=card.querySelector('[data-online-frame]');
      if(frame.firstElementChild) { frame.replaceChildren(); online.textContent='播放官方教程 · 对应时间'; return; }
      const iframe=document.createElement('iframe'); iframe.src=m.embed_url; iframe.title=m.label; iframe.allow='autoplay; encrypted-media; picture-in-picture'; iframe.allowFullscreen=true; iframe.referrerPolicy='strict-origin-when-cross-origin'; frame.append(iframe);
      online.textContent='关闭官方播放器';
    });
    if (m.kind === 'image') player.loading = 'lazy';
    const file = card.querySelector('[data-media-input]');
    const controls = card.querySelector('[data-media-controls]');
    const readout = card.querySelector('[data-player-time]');
    const label = card.querySelector('[data-media-status]');
    let stopAt = null;
    let pendingPlay = false;
    file.addEventListener('change', () => {
      const selected = file.files[0];
      if (!selected) return;
      const previous = sessionMedia.get(mediaKey(c,m));
      if (previous) URL.revokeObjectURL(previous.url);
      const url = URL.createObjectURL(selected);
      sessionMedia.set(mediaKey(c,m),{url, name:selected.name});
      label.textContent = selected.name;
      player.removeAttribute('crossorigin');
      player.src = url;
      player.hidden = false;
      if (controls) controls.hidden = false;
    });
    player.addEventListener('error',()=>{
      label.textContent='无法读取此素材。可通过下方入口选择同一素材的本地文件。';
      card.querySelector('details').open=true;
    });
    if (m.kind==='image') continue;
    const readTime = () => {
      readout.textContent = `${player.currentTime.toFixed(3)} 秒${m.fps ? `｜第 ${Math.max(0,Math.floor(player.currentTime*m.fps+1e-5))} 帧` : ''}`;
    };
    player.addEventListener('loadedmetadata',()=>{
      stopAt = null;
      if (m.start != null) player.currentTime = Math.min(m.start,player.duration);
      if (pendingPlay) {
        pendingPlay = false;
        playWindow();
      }
      readTime();
    });
    player.addEventListener('timeupdate',()=>{
      if (stopAt !== null && player.currentTime >= stopAt) {
        player.pause();
        stopAt = null;
      }
      readTime();
    });
    function playWindow() {
      stopAt = m.end == null ? null : Math.min(m.end,player.duration);
      player.currentTime = Math.min(m.start,player.duration);
      player.play().catch(()=>toast('请用播放器的播放按钮重试。'));
    }
    card.querySelector('[data-play-window]')?.addEventListener('click',()=>{
      if (Number.isFinite(player.duration)) playWindow();
      else {
        pendingPlay = true;
        player.load();
      }
    });
    card.querySelectorAll('[data-step]').forEach(button => button.addEventListener('click',()=>{
      if (!Number.isFinite(player.duration)) return;
      player.pause();
      stopAt = null;
      const frame = Math.floor(player.currentTime*m.fps+1e-5)+Number(button.dataset.step);
      player.currentTime = Math.min(Math.max(0,player.duration-0.001),Math.max(0,(frame+0.02)/m.fps));
    }));
  }
}
function readFields(form,i) {
  const values = {};
  for (const f of i.fields) {
    if (f.type==='ranges') {
      if (!form.querySelector(`[data-range-field="${f.key}"]`)) continue;
      values[f.key] = Array.from(form.querySelectorAll(`[data-range-field="${f.key}"] .range-line`), row=>[row.querySelector('[data-start]').value, row.querySelector('[data-end]').value]);
    } else {
      const input = form.querySelector(`[data-field="${f.key}"]`);
      if (input) values[f.key] = input.value;
    }
  }
  return values;
}
function typedFields(i, raw) {
  const values = {};
  for (const f of i.fields) {
    const value = raw[f.key];
    if (f.type === 'ranges') {
      values[f.key] = value.filter(pair=>pair[0]!=='' || pair[1]!=='').map(pair=>{
        const [a,b] = pair.map(Number);
        if (pair.includes('') || !Number.isFinite(a) || !Number.isFinite(b) || a<0 || (f.frames ? a>b || !Number.isInteger(a) || !Number.isInteger(b):a>=b) || (f.limit!=null && b>f.limit+1e-7)) {
          throw new Error(`请检查「${f.label}」的起止${f.frames?'帧':'时间'}。`);
        }
        return [a,b];
      });
    } else if (f.type === 'number') {
      const n = value === '' ? null : Number(value);
      if (n!==null && (!Number.isFinite(n) || n<0 || n>f.maximum)) throw new Error(`「${f.label}」超出范围。`);
      values[f.key] = n;
    } else if (f.type === 'json') {
      try { values[f.key] = value.trim() ? JSON.parse(value) : null; }
      catch { throw new Error(`「${f.label}」里的结构有误。请保留方括号、引号和逗号。`); }
      if (value.trim() && Array.isArray(f.value) && !Array.isArray(values[f.key])) throw new Error(`「${f.label}」需要保留列表结构。`);
    } else values[f.key]=value.trim();
  }
  return values;
}
function validateReview(c, i, values) {
  const required = [];
  if (i.group==='音画锚点') required.push('phonetic_event','reference_audio_s','lip_frames');
  if (c.id==='05' && i.group==='逐句角色与可见性') {
    required.push('role','visibility','voice_s');
    if (values.role==='unknown') throw new Error('角色仍无法确认时，请选「无法判断」。');
  }
  if (c.id==='06' && i.group==='剧情与配乐转折') {
    required.push('emotion_before','emotion_after','emotion_shift','plot','music_options','timing_s','actions');
    if(values.music_options?.some(option => !option?.moods?.length || !option.energy?.length || !option.functions?.length)) throw new Error('每组配乐方案都需要情绪、力度和用途。');
  }
  if (c.id==='13' && i.group==='落针定位') required.push('target','episode_s');
  if (c.id==='04' && i.group==='听评校准') required.push('sample','guide_unchanged','similarity_score','quality_score','calibration_reason');
  for (const key of required) {
    const value = values[key];
    if (value==null || value==='' || (Array.isArray(value) && !value.length)) {
      throw new Error(`请补齐「${i.fields.find(f=>f.key===key).label}」，或选「无法判断」并说明原因。`);
    }
  }
}
document.getElementById('save-button').addEventListener('click', exportReviews);
window.addEventListener('hashchange', () => {
  if (location.hash==='#main') return;
  const previous = routeState?.c.id;
  renderPage();
  if (previous !== routeState?.c.id) window.scrollTo(0,0);
});
indicator();
renderPage();
const importFile = document.getElementById('import-file');
 document.getElementById('import-button').addEventListener('click', () => importFile.click());
 importFile.addEventListener('change', () => {
   const file = importFile.files[0];
   if (file) importReviews(file);
   importFile.value = '';
 });
