'use strict';

const get = id => document.getElementById(id);
const preview = get('preview');
const decisions = new Map();
let data, activeCase, playing, stopAt, frameRequest;

const caseKey = item => 'omniale-foley-review:' + item.id + ':' + item.sha256;
const caseDecisions = item => decisions.get(item.id);

function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function time(seconds) {
  const milliseconds = Math.round(seconds * 1000);
  const minutes = Math.floor(milliseconds / 60000);
  return String(minutes).padStart(2,'0') + ':' + (milliseconds % 60000 / 1000).toFixed(3).padStart(6,'0');
}

function updateProgress() {
  const records = caseDecisions(activeCase);
  let keep = 0, drop = 0;
  for (const value of records.values()) {
    if (value === 'keep') keep++;
    if (value === 'exclude') drop++;
  }
  const total = activeCase.events.length;
  get('progress').textContent = (keep + drop) + ' / ' + total + ' 已复核 · ' + keep + ' 保留 · ' + drop + ' 排除';
}

function setDecision(event, value, row) {
  const records = caseDecisions(activeCase);
  if (records.get(event.id) === value) records.delete(event.id);
  else records.set(event.id, value);
  for (const button of row.querySelectorAll('[data-decision]')) {
    button.setAttribute('aria-pressed', String(records.get(event.id) === button.dataset.decision));
  }
  try {
    localStorage.setItem(caseKey(activeCase), JSON.stringify(Object.fromEntries(records)));
  } catch {
    get('save-note').textContent = '当前浏览器无法保存草稿，请直接导出 JSON。';
  }
  if (get('pending').checked && records.has(event.id)) row.hidden = true;
  get('empty').hidden = !!get('events').querySelector('tr:not([hidden])');
  updateProgress();
}

function stopPreview() {
  stopAt = undefined;
  if (frameRequest !== undefined && preview.cancelVideoFrameCallback) preview.cancelVideoFrameCallback(frameRequest);
  frameRequest = undefined;
  preview.pause();
}

function watchTime() {
  if (stopAt !== undefined && preview.currentTime >= stopAt) stopPreview();
}

function scheduleStop() {
  if (stopAt === undefined || preview.paused || !preview.requestVideoFrameCallback) return;
  frameRequest = preview.requestVideoFrameCallback(() => {
    frameRequest = undefined;
    watchTime();
    scheduleStop();
  });
}

function play(event, button) {
  stopPreview();
  playing?.removeAttribute('data-playing');
  playing = button.closest('tr');
  playing.dataset.playing = '';
  const start = Math.max(0, event.action[0][0] - 0.55);
  const end = Math.min(activeCase.duration, event.action.at(-1)[1] + 0.65);
  get('preview-caption').textContent = event.name + ' · ' + time(start) + '–' + time(end);
  preview.currentTime = start;
  stopAt = end;
  preview.play().then(scheduleStop).catch(error => {
    if (error.name === 'AbortError') return;
    get('preview-caption').textContent = '片段暂时无法播放，可用播放器重试。';
  });
}

function render() {
  const records = caseDecisions(activeCase);
  const rows = get('events');
  playing = null;
  rows.replaceChildren();
  const pendingOnly = get('pending').checked;
  for (const event of activeCase.events) {
    if (pendingOnly && records.has(event.id)) continue;
    const row = node('tr', '');
    row.dataset.event = event.id;
    const timing = node('td', '');
    timing.append(node('span', event.action.map(([a,b]) => time(a) + '–' + time(b)).join(' / '), 'time'));
    const playback = node('button','播放','play');
    playback.type = 'button';
    playback.setAttribute('aria-label', '播放 ' + event.name);
    playback.addEventListener('click', () => play(event, playback));
    timing.append(playback);
    const description = node('td','');
    description.append(node('strong',event.name), node('span',event.sound,'sound'));
    if (event.continues_after) description.append(node('span','模型未确认结束点','timing-note'));
    const options = node('td','');
    for (const [value,label] of [['keep','保留'],['exclude','排除']]) {
      const button = node('button',label);
      button.type = 'button';
      button.dataset.decision = value;
      button.setAttribute('aria-pressed', String(records.get(event.id) === value));
      button.addEventListener('click', () => setDecision(event,value,row));
      options.append(button);
    }
    row.append(timing,description,options);
    rows.append(row);
  }
  get('empty').hidden = !!rows.children.length;
  updateProgress();
}

function selectCase() {
  stopPreview();
  const selected = location.hash.slice(1);
  activeCase = data.cases.find(item => item.id === selected) || data.cases[0];
  get('case-title').textContent = activeCase.title;
  preview.src = activeCase.video;
  get('preview-caption').textContent = '点击任意事件的「播放」，查看带原声的片段。';
  for (const link of get('case-links').children) {
    if (link.hash === '#' + activeCase.id) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  render();
}

function exportReviews() {
  const result = {
    schema: 'omniale.foley-event-review.v1',
    annotation_stage: data.stage,
    exported_at: new Date().toISOString(),
    cases: data.cases.map(item => ({
      id: item.id,
      annotation_sha256: item.sha256,
      events: item.events.map(event => ({
        id: event.id,
        name: event.name,
        visible_s: event.action,
        decision: caseDecisions(item).get(event.id) ?? null,
      })),
    })),
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(result,null,2) + '\n'],{type:'application/json'}));
  const download = node('a','');
  download.href = url;
  download.download = 'omniale-foley-review-' + new Date().toISOString().slice(0,10) + '.json';
  document.body.append(download);
  download.click();
  download.remove();
  setTimeout(() => URL.revokeObjectURL(url),3000);
}

async function init() {
  const response = await fetch('./events.json',{cache:'no-cache'});
  if (!response.ok) throw new Error('读取事件表失败');
  data = await response.json();
  get('batch').textContent = data.stage === 'open_discovery'
    ? '当前批次为 Gemini 从原片独立发现的拟音事件。'
    : '旧版候选事件预览。Gemini 全片重标尚未生成，这一版的复核结果只对应旧版事件。';
  get('batch').dataset.stage = data.stage;
  for (const item of data.cases) {
    let stored = {};
    try { stored = JSON.parse(localStorage.getItem(caseKey(item)) || '{}') || {}; } catch {}
    decisions.set(item.id, new Map(item.events.map(event => [event.id,stored[event.id]])
      .filter(([,value]) => value === 'keep' || value === 'exclude')));
    const link = node('a',item.id + ' ' + item.title);
    link.href = '#' + item.id;
    get('case-links').append(link);
  }
  selectCase();
  get('review').hidden = false;
  addEventListener('hashchange',selectCase);
  get('pending').addEventListener('change',render);
  get('export').addEventListener('click',exportReviews);
  preview.addEventListener('timeupdate',watchTime);
}

init().catch(() => { get('batch').textContent = '未能载入事件表，请刷新页面重试。'; });
