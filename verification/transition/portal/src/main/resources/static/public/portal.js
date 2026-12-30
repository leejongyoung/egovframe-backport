'use strict';

const byId = id => document.getElementById(id);
const login = byId('login');
const feedback = byId('feedback');
const root = new URL(login ? '../' : './', location.href);
const titles = {home: '업무 홈', board: '게시판', requests: '업무 신청함', users: '사용자 관리'};
const roles = {EDITOR: '신청 담당자', APPROVER: '승인 담당자'};
let profile, sections, requests, csrf, statusNames;
let filter = 'ALL';
let writable = false;

function setAvailability(paused) {
  writable = paused === false;
  const banner = byId('availability');
  if (writable) {
    banner.textContent = '';
  } else {
    const reason = paused === true ? '시스템 전환 중' : '업무 처리 가능 여부를 확인할 수 없습니다.';
    banner.replaceChildren(node('strong', `${reason} · 조회 전용`),
      '조회와 파일 내려받기는 가능합니다. 신청, 승인, 첨부, Excel 올리기와 집계는 중단됩니다. 다시 시도하려면 새로고침하세요.');
  }
  for (const control of document.querySelectorAll('[data-write]')) control.disabled = !writable;
}

function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

async function read(path, form) {
  if (form && !writable) throw new Error('조회 전용 상태에서는 변경할 수 없습니다.');
  const upload = form instanceof FormData;
  const response = await fetch(new URL(path, root), {
    method: form ? 'POST' : 'GET',
    headers: upload ? {'X-CSRF-TOKEN': csrf} : {Accept: 'application/json'},
    body: upload ? form : form && new URLSearchParams({...form, _csrf: csrf}),
    cache: 'no-store'
  });
  if (!login && (response.redirected || response.status === 401)) {
    location.replace(new URL('public/login.html', root));
    throw new Error('다시 로그인해 주세요.');
  }
  if (!response.ok) {
    if (response.status === 503) {
      if (form && response.headers.get('Content-Type')?.includes('json') && (await response.json()).paused === true) {
        setAvailability(true);
        throw new Error('시스템 전환으로 요청이 처리되지 않았습니다. 지금은 조회만 가능합니다. (503)');
      }
      throw new Error('업무 서비스를 일시적으로 사용할 수 없습니다. 복구 후 새로고침해 처리 내역을 확인하세요. (503)');
    }
    const reason = {400: '입력한 내용을 확인하세요.', 403: '이 작업을 수행할 권한이 없습니다.',
      409: '이미 처리된 신청입니다. 새로고침해 현황을 확인하세요.', 413: '파일 크기 또는 신청 건수 제한을 초과했습니다.'};
    throw new Error(reason[response.status] || `요청을 처리하지 못했습니다. (${response.status})`);
  }
  if (upload && response.status === 201 && !response.headers.get('Content-Type')?.includes('json')) return;
  return response.json();
}

async function bindSession() {
  const form = login || byId('logout');
  csrf = (await read('public/csrf')).token;
  if (!csrf) throw new Error('세션을 만들 수 없습니다. 페이지를 새로고침하세요.');
  form.elements._csrf.value = csrf;
  form.querySelector('button').disabled = false;
}

function showAttachment(id, attached, pending) {
  byId('download').href = new URL(`api/requests/${id}/attachment`, root);
  byId('download').hidden = !attached;
  byId('attach').hidden = attached || !pending || profile.role !== 'EDITOR';
  byId('no-attachment').hidden = attached || !byId('attach').hidden;
}

async function openDetail(item) {
  const dialog = byId('detail');
  const timeline = byId('timeline');
  const info = byId('detail-info');
  const form = byId('attach');
  const path = `api/requests/${item.id}`;
  byId('detail-title').textContent = item.title;
  byId('description').textContent = `신청 ${item.id} · ${item.owner} · ${statusNames[item.status]}`;
  form.reset();
  for (const id of ['attach', 'download', 'no-attachment']) byId(id).hidden = true;
  timeline.replaceChildren();
  info.textContent = '이력을 불러오는 중입니다.';
  dialog.showModal();
  const actions = {APPLY: '신청 접수', APPROVE: '승인 완료', ATTACH: '파일 첨부'};
  const refresh = async () => {
    const entries = await read(path + '/audit');
    if (form.dataset.id !== String(item.id)) return;
    timeline.replaceChildren();
    for (const entry of entries) {
      const line = node('li', `${actions[entry.action] || entry.action} · ${entry.actor}`);
      line.append(node('time', entry.createdAt.replace('T', ' ')));
      timeline.append(line);
    }
    if (!entries.length) timeline.append(node('li', '기록된 이력이 없습니다.'));
    showAttachment(item.id, entries.some(e => e.action === 'ATTACH'), item.status === 'PENDING');
    info.textContent = !writable && !form.hidden ? '조회 전용 상태에서는 첨부할 수 없습니다.' : '';
  };
  form.dataset.id = item.id;
  form.onsubmit = event => uploadFile(event, path + '/attachment', info, async () => {
    await refresh();
    info.textContent = '파일을 첨부했습니다.';
  });
  try { await refresh(); } catch (error) { info.textContent = error.message; }
}

async function uploadFile(event, path, message, onSuccess) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('[type=submit]');
  const file = form.elements.file.files[0];
  if (!file || !file.size || file.size > 1024 * 1024) {
    message.textContent = '1 MiB 이하의 비어 있지 않은 파일을 선택하세요.';
    return;
  }
  button.disabled = true;
  message.textContent = '파일을 확인하고 있습니다.';
  try {
    const result = await read(path, new FormData(form));
    await onSuccess(result);
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = !writable;
  }
}

function bindTools() {
  for (const button of document.querySelectorAll('[data-close]')) {
    button.onclick = () => button.closest('dialog').close();
  }
  byId('import').hidden = profile.role !== 'EDITOR';
  byId('import').onclick = () => {
    byId('sheet').reset();
    byId('sheet-error').textContent = '';
    byId('spreadsheet').showModal();
  };
  byId('sheet').onsubmit = event => uploadFile(event, 'api/requests.xlsx', byId('sheet-error'), async result => {
    byId('spreadsheet').close();
    feedback.textContent = `${result.imported}건을 신청했습니다.`;
    filter = 'ALL';
    try {
      requests = await read('api/requests');
      renderRequests(false);
    } catch (error) {
      feedback.textContent += ' 목록을 새로고침하세요.';
    }
  });
  const aggregate = byId('aggregate');
  aggregate.hidden = profile.role !== 'APPROVER';
  aggregate.onclick = async () => {
    aggregate.disabled = true;
    try {
      const result = await read('api/summary', {});
      feedback.textContent = `${result.day} 집계 · ${statusNames.PENDING} ${result.pending}건 · ${statusNames.APPROVED} ${result.approved}건`;
    } catch (error) {
      feedback.textContent = error.message;
    } finally {
      aggregate.disabled = !writable;
    }
  };
}

function renderRequests(home) {
  const list = byId('request-list');
  list.replaceChildren();
  const pending = requests.filter(item => item.status === 'PENDING').length;
  const done = requests.length - pending;
  const ratio = requests.length ? Math.round(100 * done / requests.length) : 0;
  byId('total').textContent = requests.length;
  byId('pending').textContent = pending;
  byId('approved').textContent = done;
  byId('bar').value = ratio;
  byId('ratio').textContent = `${ratio}%`;
  byId('request-title').textContent = home ? '최근 신청' : '신청 목록';
  byId('all-requests').hidden = !home;
  byId('filters').hidden = home;
  byId('tools').hidden = home;
  for (const button of byId('filters').children) {
    button.setAttribute('aria-pressed', String(button.dataset.filter === filter));
  }
  const items = home ? requests.slice(0, 5) : requests.filter(r => filter === 'ALL' || r.status === filter);
  if (!items.length) list.append(node('li', '조건에 맞는 신청이 없습니다.', 'empty'));
  for (const item of items) {
    const row = document.createElement('li');
    const label = node('button', item.title, 'subject');
    label.setAttribute('aria-haspopup', 'dialog');
    label.onclick = () => openDetail(item);
    label.append(node('small', `신청 ${String(item.id).padStart(3, '0')}  ·  ${item.owner}`));
    row.append(label, node('span', statusNames[item.status], 'tag ' + item.status));
    if (profile.role === 'APPROVER' && item.status === 'PENDING') {
      const button = node('button', '승인', 'approve');
      button.dataset.write = '';
      button.disabled = !writable;
      button.setAttribute('aria-label', `${item.title} 승인`);
      button.onclick = async () => {
        button.disabled = true;
        try {
          const approved = await read('api/approve', {id: item.id});
          Object.assign(item, approved);
          renderRequests(home);
          feedback.textContent = `‘${item.title}’ 신청을 승인했습니다.`;
        } catch (error) {
          feedback.textContent = error.message;
          button.disabled = !writable;
        }
      };
      row.append(button);
    }
    list.append(row);
  }
}

function renderBoard(posts) {
  byId('posts').replaceChildren();
  for (const post of posts) {
    const detail = document.createElement('details');
    const summary = document.createElement('summary');
    summary.append(node('span', post.category), node('time', post.date), node('strong', post.title));
    detail.append(summary, node('p', post.body));
    byId('posts').append(detail);
  }
}

function navigate() {
  const hash = location.hash.slice(1);
  const page = sections.includes(hash) ? hash : 'home';
  const home = page === 'home';
  document.title = `${titles[page]} · 모아 업무포털`;
  byId('page').textContent = titles[page];
  feedback.textContent = '';
  byId('eyebrow').textContent = profile.role === 'EDITOR' ? '나의 업무' : '승인 담당 업무';
  for (const link of byId('menu').children) {
    if (link.hash === '#' + page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  byId('summary').hidden = !home;
  byId('all-posts').hidden = !home;
  byId('panels').classList.toggle('home', home);
  byId('apply').hidden = profile.role !== 'EDITOR' || !(home || page === 'requests');
  for (const panel of byId('panels').children) {
    panel.hidden = home ? panel.id === 'users' : page !== panel.id;
  }
  if (home || page === 'requests') renderRequests(home);
  window.scrollTo(0, 0);
}

function showRequests(selected) {
  filter = selected;
  if (location.hash === '#requests') navigate();
  else location.hash = 'requests';
}

function showCodes(codes) {
  statusNames = codes.names;
  for (const button of document.querySelectorAll('[data-filter]')) {
    if (button.dataset.filter !== 'ALL') {
      (button.querySelector('span') || button).textContent = statusNames[button.dataset.filter];
    }
  }
  const form = byId('codes');
  form.hidden = !codes.editable;
  if (!codes.editable) return;
  form.elements.pending.value = statusNames.PENDING;
  form.elements.approved.value = statusNames.APPROVED;
  form.onsubmit = async event => {
    event.preventDefault();
    const save = form.querySelector('button');
    save.disabled = true;
    try {
      showCodes(await read('api/codes', Object.fromEntries(new FormData(form))));
      feedback.textContent = '신청 상태 표시명을 저장했습니다.';
    } catch (error) {
      feedback.textContent = error.message;
    } finally {
      save.disabled = !writable;
    }
  };
}

async function init() {
  if (login && new URLSearchParams(location.search).has('error')) {
    feedback.textContent = '시험 계정과 비밀번호를 확인하세요.';
  }
  await bindSession();
  if (login) return;
  const [me, menu, rows, posts, codes, availability] = await Promise.all([
    read('api/me'), read('api/menu'), read('api/requests'), read('api/board'),
    read('api/codes'), read('api/availability').catch(() => null)
  ]);
  setAvailability(availability?.paused);
  showCodes(codes);
  profile = me;
  sections = menu;
  requests = rows;
  byId('identity').textContent = roles[me.role];
  byId('version').textContent = `Spring Boot ${me.boot}`;
  for (const key of sections) {
    const link = node('a', titles[key]);
    link.href = '#' + key;
    byId('menu').append(link);
  }
  if (menu.includes('users')) {
    for (const user of await read('api/users')) {
      const row = node('li', user.username);
      row.append(node('span', roles[user.role], 'tag'));
      byId('user-list').append(row);
    }
  }
  renderBoard(posts);
  bindTools();
  const dialog = byId('entry');
  const form = byId('new-request');
  for (const button of document.querySelectorAll('[data-filter]')) {
    button.onclick = () => showRequests(button.dataset.filter);
  }
  byId('all-requests').onclick = () => { filter = 'ALL'; };
  byId('apply').onclick = () => {
    byId('entry-error').textContent = '';
    form.dataset.key = crypto.randomUUID();
    dialog.showModal();
  };
  byId('cancel').onclick = () => dialog.close();
  form.onsubmit = async event => {
    event.preventDefault();
    const title = form.elements.title.value.trim();
    if (!title) {
      byId('entry-error').textContent = '신청 제목을 입력하세요.';
      return;
    }
    byId('send').disabled = true;
    try {
      const item = await read('api/apply', {title, requestKey: form.dataset.key});
      requests.unshift(item);
      filter = 'ALL';
      renderRequests(!location.hash || location.hash === '#home');
      form.reset();
      dialog.close();
      feedback.textContent = `‘${item.title}’ 신청을 접수했습니다.`;
    } catch (error) {
      byId('entry-error').textContent = error.message;
    } finally {
      byId('send').disabled = !writable;
    }
  };
  window.addEventListener('hashchange', navigate);
  navigate();
}

init().catch(error => { feedback.textContent = error.message; });
