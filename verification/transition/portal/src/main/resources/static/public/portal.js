'use strict';

const byId = id => document.getElementById(id);
const login = byId('login');
const feedback = byId('feedback');
const root = new URL(login ? '../' : './', location.href);
const titles = {home: '업무 홈', board: '게시판', requests: '업무 신청함', users: '사용자 관리'};
const roles = {EDITOR: '신청 담당자', APPROVER: '승인 담당자'};
const statusNames = {PENDING: '승인 대기', APPROVED: '승인 완료'};
let profile, sections, requests, csrf;
let filter = 'ALL';

function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

async function read(path, form) {
  const response = await fetch(new URL(path, root), {
    method: form ? 'POST' : 'GET',
    headers: {Accept: 'application/json'},
    body: form && new URLSearchParams({...form, _csrf: csrf}),
    cache: 'no-store'
  });
  if (!login && (response.redirected || response.status === 401)) {
    location.replace(new URL('public/login.html', root));
    throw new Error('다시 로그인해 주세요.');
  }
  if (!response.ok) {
    const reason = {400: '입력한 내용을 확인하세요.', 403: '이 작업을 수행할 권한이 없습니다.',
      409: '이미 처리된 신청입니다. 새로고침해 현황을 확인하세요.'};
    throw new Error(reason[response.status] || `요청을 처리하지 못했습니다. (${response.status})`);
  }
  return response.json();
}

async function bindSession() {
  const form = login || byId('logout');
  csrf = (await read('public/csrf')).token;
  if (!csrf) throw new Error('세션을 만들 수 없습니다. 페이지를 새로고침하세요.');
  form.elements._csrf.value = csrf;
  form.querySelector('button').disabled = false;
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
  for (const button of byId('filters').children) {
    button.setAttribute('aria-pressed', String(button.dataset.filter === filter));
  }
  const items = home ? requests.slice(0, 5) : requests.filter(r => filter === 'ALL' || r.status === filter);
  if (!items.length) list.append(node('li', '조건에 맞는 신청이 없습니다.', 'empty'));
  for (const item of items) {
    const row = document.createElement('li');
    const label = node('div', item.title, 'subject');
    label.append(node('small', `신청 ${String(item.id).padStart(3, '0')}  ·  ${item.owner}`));
    row.append(label, node('span', statusNames[item.status], 'tag ' + item.status));
    if (profile.role === 'APPROVER' && item.status === 'PENDING') {
      const button = node('button', '승인', 'approve');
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
          button.disabled = false;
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

async function init() {
  if (login && new URLSearchParams(location.search).has('error')) {
    feedback.textContent = '시험 계정과 비밀번호를 확인하세요.';
  }
  await bindSession();
  if (login) return;
  const [me, menu, rows, posts] = await Promise.all(['me', 'menu', 'requests', 'board'].map(key => read('api/' + key)));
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
  const dialog = byId('entry');
  const form = byId('new-request');
  for (const button of document.querySelectorAll('[data-filter]')) {
    button.onclick = () => showRequests(button.dataset.filter);
  }
  byId('all-requests').onclick = () => { filter = 'ALL'; };
  byId('apply').onclick = () => {
    byId('entry-error').textContent = '';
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
      const item = await read('api/apply', {title});
      requests.unshift(item);
      filter = 'ALL';
      renderRequests(!location.hash || location.hash === '#home');
      form.reset();
      dialog.close();
      feedback.textContent = `‘${item.title}’ 신청을 접수했습니다.`;
    } catch (error) {
      byId('entry-error').textContent = error.message;
    } finally {
      byId('send').disabled = false;
    }
  };
  window.addEventListener('hashchange', navigate);
  navigate();
}

init().catch(error => { feedback.textContent = error.message; });
