const STUDIO = 'http://localhost:5000';

function fmt(n) {
  n = Number(n);
  if (n >= 1000000) return (n/1000000).toFixed(1) + 'M';
  if (n >= 1000)    return (n/1000).toFixed(1) + 'k';
  return String(Math.round(n));
}

function esc(s) {
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

async function init() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

  if (!tab.url?.includes('reddit.com')) {
    document.getElementById('root').innerHTML = `
      <div class="not-reddit">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
        <div>Navigate to a Reddit page<br>to import content</div>
      </div>`;
    return;
  }

  let data;
  try {
    data = await chrome.tabs.sendMessage(tab.id, { action: 'scrape' });
  } catch(e) {
    // Content script not injected yet — inject it
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['content.js'] });
    data = await chrome.tabs.sendMessage(tab.id, { action: 'scrape' });
  }

  renderData(data);
}

function renderData(data) {
  const root = document.getElementById('root');

  if (!data || data.type === 'error') {
    root.innerHTML = `<div class="status err">Could not read page: ${esc(data?.message || 'Unknown error')}</div>`;
    return;
  }

  if (data.type === 'unknown') {
    root.innerHTML = `<div class="status">Go to a subreddit, post, or search page to import data.</div>`;
    return;
  }

  let typeLabel, summaryHtml, previewHtml, importLabel, importFn;

  if (data.type === 'subreddit_search') {
    typeLabel   = 'Community Search';
    importLabel = `Import ${data.results.length} Subreddits`;
    summaryHtml = `
      <div class="summary-title">Search: "${esc(data.query)}"</div>
      <div class="summary-rows">
        <div class="summary-row"><span>Found</span><span>${data.results.length} communities</span></div>
        ${data.results[0] ? `<div class="summary-row"><span>Largest</span><span>r/${esc(data.results[0].name)} · ${fmt(data.results[0].members)} members</span></div>` : ''}
      </div>`;
    previewHtml = data.results.slice(0, 8).map(r => `
      <div class="preview-item">
        <div class="preview-name">r/${esc(r.name)}</div>
        <div class="preview-meta">${fmt(r.members)} members${r.active_users ? ' · ' + fmt(r.active_users) + ' online' : ''}</div>
      </div>`).join('');
    importFn = () => importSubs(data);

  } else if (data.type === 'post') {
    typeLabel   = 'Post Page';
    importLabel = 'Generate Script';
    const p     = data.post;
    summaryHtml = `
      <div class="summary-title">${esc(p.title.slice(0, 70))}${p.title.length > 70 ? '...' : ''}</div>
      <div class="summary-rows">
        <div class="summary-row"><span>Subreddit</span><span>r/${esc(p.subreddit)}</span></div>
        <div class="summary-row"><span>Upvotes</span><span>${fmt(p.score)}</span></div>
        <div class="summary-row"><span>Comments</span><span>${fmt(p.num_comments)} (${data.comments.length} scraped)</span></div>
      </div>`;
    previewHtml = '';
    importFn = () => importPost(data);

  } else if (data.type === 'listing' || data.type === 'post_search') {
    typeLabel   = data.type === 'listing' ? `r/${data.subreddit}` : `Search: "${esc(data.query)}"`;
    importLabel = `Import ${data.posts.length} Posts`;
    const selfPosts = data.posts.filter(p => p.is_self);
    summaryHtml = `
      <div class="summary-rows">
        <div class="summary-row"><span>Total posts</span><span>${data.posts.length}</span></div>
        <div class="summary-row"><span>Story posts</span><span>${selfPosts.length}</span></div>
        ${data.posts[0] ? `<div class="summary-row"><span>Top score</span><span>${fmt(data.posts[0].score)}</span></div>` : ''}
      </div>`;
    previewHtml = data.posts.slice(0, 6).map(p => `
      <div class="preview-item">
        <div class="preview-title">${esc(p.title.slice(0, 70))}${p.title.length > 70 ? '...' : ''}</div>
        <div class="preview-meta">r/${esc(p.subreddit)} · ${fmt(p.score)} upvotes · ${fmt(p.num_comments)} comments</div>
      </div>`).join('');
    importFn = () => importPosts(data);
  }

  root.innerHTML = `
    <div class="page-type">${esc(typeLabel)}</div>
    <div class="summary">${summaryHtml}</div>
    ${previewHtml ? `<div class="preview">${previewHtml}</div>` : ''}
    <button class="btn btn-primary" id="importBtn">${esc(importLabel)}</button>
    <button class="btn btn-secondary" id="openBtn">Open Content Studio</button>
    <div class="status" id="status"></div>
  `;

  document.getElementById('importBtn').addEventListener('click', importFn);
  document.getElementById('openBtn').addEventListener('click', () => chrome.tabs.create({ url: STUDIO }));
}

async function importPosts(data) {
  await doImport('/api/ingest/posts', { posts: data.posts, source: data.type === 'listing' ? data.subreddit : data.query });
}

async function importSubs(data) {
  await doImport('/api/ingest/subs', { results: data.results, query: data.query });
}

async function importPost(data) {
  // Send post+comments, then open Content Studio with this post loaded
  const res = await doImport('/api/ingest/post', { post: data.post, comments: data.comments });
  if (res?.ok) {
    chrome.tabs.create({ url: `${STUDIO}?import_post=1` });
  }
}

async function doImport(endpoint, payload) {
  const btn    = document.getElementById('importBtn');
  const status = document.getElementById('status');
  btn.disabled = true;
  btn.textContent = 'Importing...';
  status.textContent = '';
  status.className = 'status';

  try {
    const res = await fetch(`${STUDIO}${endpoint}`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload),
    });
    const json = await res.json();
    if (json.success) {
      status.textContent = json.message || 'Imported successfully!';
      status.className = 'status ok';
      btn.textContent = 'Done!';
    } else {
      throw new Error(json.error || 'Import failed');
    }
    return res;
  } catch(e) {
    status.textContent = 'Error: ' + e.message;
    status.className = 'status err';
    btn.disabled = false;
    btn.textContent = 'Retry';
  }
}

init();
