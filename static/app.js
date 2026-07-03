// ── Shared utilities ──────────────────────────────────────

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmtNum(n) {
  n = Number(n);
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
  if (n >= 1000)    return (n / 1000).toFixed(1) + 'k';
  return String(Math.round(n));
}

let _toastTimer;
function showToast(msg, type = 'info') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast show' + (type === 'error' ? ' error' : '');
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => t.className = 'toast', 2800);
}

// ── Script modal ──────────────────────────────────────────

window._currentScript = '';
window._currentPost   = null;

function openModal(title, content) {
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('scriptContent').textContent = content;
  document.getElementById('scriptModal').style.display = 'flex';
  // Restore save button visibility
  const saveBtn = document.querySelector('.modal-footer .btn-primary');
  if (saveBtn) saveBtn.style.display = '';
}

function closeModal() {
  document.getElementById('scriptModal').style.display = 'none';
  window._currentScript = '';
  window._currentPost   = null;
}

function copyScript() {
  const text = document.getElementById('scriptContent').textContent;
  navigator.clipboard.writeText(text).then(() => showToast('Script copied to clipboard!'));
}

async function saveScript() {
  const script = document.getElementById('scriptContent').textContent;
  const post   = window._currentPost;
  if (!script || !post) return;

  try {
    const res = await fetch('/api/save-script', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        post_id:    post.id || post.post_id,
        title:      post.title,
        subreddit:  post.subreddit,
        script,
      }),
    });
    if (res.ok) showToast('Script saved!');
    else        showToast('Save failed.', 'error');
  } catch(e) {
    showToast('Save failed.', 'error');
  }
}

// Close modal on backdrop click
document.getElementById('scriptModal').addEventListener('click', function(e) {
  if (e.target === this) closeModal();
});

// ── My Reel modal ─────────────────────────────────────────

let _myReelPost = null;

function openMyReel(post) {
  _myReelPost = post;
  document.getElementById('myReelAngle').value = '';
  document.getElementById('myReelForm').style.display = 'block';
  document.getElementById('myReelResult').style.display = 'none';
  document.getElementById('myReelFooter').style.display = 'none';
  document.getElementById('myReelGenBtn').disabled = false;
  document.getElementById('myReelGenBtn').textContent = 'Generate My Reel Script';
  document.getElementById('myReelContext').textContent =
    `r/${post.subreddit} · ${fmtNum(post.score)} upvotes · ${fmtNum(post.num_comments)} comments\n"${post.title.slice(0, 120)}"`;
  document.getElementById('myReelModal').style.display = 'flex';
  setTimeout(() => document.getElementById('myReelAngle').focus(), 100);
}

function closeMyReelModal() {
  document.getElementById('myReelModal').style.display = 'none';
}

function backToMyReelForm() {
  document.getElementById('myReelResult').style.display = 'none';
  document.getElementById('myReelFooter').style.display = 'none';
  document.getElementById('myReelForm').style.display = 'block';
}

document.getElementById('myReelModal').addEventListener('click', function(e) {
  if (e.target === this) closeMyReelModal();
});

async function runMyReel() {
  const angle = document.getElementById('myReelAngle').value.trim();
  const btn   = document.getElementById('myReelGenBtn');
  btn.disabled = true;
  btn.textContent = 'Writing your script...';

  try {
    const res  = await fetch('/api/my-reel', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ post: _myReelPost, angle }),
    });
    const data = await res.json();
    if (data.error) {
      showToast(data.error, 'error');
      btn.disabled = false;
      btn.textContent = 'Generate My Reel Script';
      return;
    }
    document.getElementById('myReelScript').textContent = data.script;
    document.getElementById('myReelForm').style.display = 'none';
    document.getElementById('myReelResult').style.display = 'block';
    document.getElementById('myReelFooter').style.display = 'flex';
  } catch(e) {
    showToast('Error generating reel. Try again.', 'error');
    btn.disabled = false;
    btn.textContent = 'Generate My Reel Script';
  }
}

function copyMyReel() {
  const text = document.getElementById('myReelScript').textContent;
  navigator.clipboard.writeText(text).then(() => showToast('Script copied!'));
}

// ── Carousel modal ────────────────────────────────────────

let _carouselData = null;

function closeCarouselModal() {
  document.getElementById('carouselModal').style.display = 'none';
}

document.getElementById('carouselModal').addEventListener('click', function(e) {
  if (e.target === this) closeCarouselModal();
});

async function generateCarousel(post) {
  document.getElementById('carouselTitle').textContent = post.title.slice(0, 60) + (post.title.length > 60 ? '...' : '');
  document.getElementById('carouselBody').innerHTML = '<div style="padding:24px;color:var(--muted)">Fetching post + generating carousel slides...</div>';
  document.getElementById('carouselModal').style.display = 'flex';
  _carouselData = null;

  try {
    const res = await fetch('/api/carousel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ post }),
    });
    const data = await res.json();
    if (data.error) {
      document.getElementById('carouselBody').innerHTML = `<div style="padding:24px;color:var(--danger)">${escapeHtml(data.error)}</div>`;
      return;
    }
    _carouselData = data.carousel;
    renderCarousel(data.carousel);
  } catch(e) {
    document.getElementById('carouselBody').innerHTML = '<div style="padding:24px;color:var(--danger)">Error generating carousel. Try again.</div>';
  }
}

function renderCarousel(c) {
  const slideColors = { cover: 'var(--accent)', story: 'var(--surface-2)', comments: '#1a2a1a', cta: '#1a1a2a' };

  const slidesHtml = (c.slides || []).map(s => {
    const bg   = slideColors[s.type] || 'var(--surface-2)';
    const icon = { cover: '🎯', story: '📖', comments: '💬', cta: '👇' }[s.type] || '▪';
    let content = '';
    if (s.type === 'cover') {
      content = `<div class="cs-headline">${escapeHtml(s.headline)}</div>${s.subtext ? `<div class="cs-subtext">${escapeHtml(s.subtext)}</div>` : ''}`;
    } else {
      content = `<div class="cs-text">${escapeHtml(s.text || s.headline || '')}</div>`;
    }
    return `
      <div class="cs-slide">
        <div class="cs-slide-header">
          <span class="cs-slide-num">${icon} Slide ${s.num}</span>
          <span class="cs-slide-type">${s.type}</span>
        </div>
        <div class="cs-slide-content" style="background:${bg}">${content}</div>
      </div>`;
  }).join('');

  document.getElementById('carouselBody').innerHTML = `
    <div class="cs-caption-box">
      <div class="brief-label" style="padding:16px 20px 8px">Instagram Caption</div>
      <div class="cs-caption">${escapeHtml(c.caption || '')}</div>
    </div>
    <div style="padding:16px 20px">
      <div class="brief-label" style="margin-bottom:14px">Slides (${(c.slides||[]).length})</div>
      <div class="cs-slides">${slidesHtml}</div>
    </div>`;
}

function copyCarousel() {
  if (!_carouselData) return;
  const lines = [`INSTAGRAM CAROUSEL\n${'─'.repeat(40)}`];
  if (_carouselData.caption) lines.push(`\nCAPTION:\n${_carouselData.caption}`);
  lines.push(`\n${'─'.repeat(40)}\nSLIDES:\n`);
  (_carouselData.slides || []).forEach(s => {
    lines.push(`[Slide ${s.num} — ${s.type.toUpperCase()}]`);
    if (s.headline) lines.push(s.headline);
    if (s.subtext)  lines.push(s.subtext);
    if (s.text)     lines.push(s.text);
    lines.push('');
  });
  navigator.clipboard.writeText(lines.join('\n')).then(() => showToast('Carousel copied!'));
}

// ── Subreddit discovery modal ─────────────────────────────

let _discoverTarget = null;

function openDiscover(targetInputId) {
  _discoverTarget = targetInputId;
  document.getElementById('discoverInput').value = '';
  document.getElementById('discoverResults').innerHTML = '';
  document.getElementById('discoverSource').textContent = '';
  document.getElementById('discoverModal').style.display = 'flex';
  document.getElementById('discoverInput').focus();
}

function closeDiscover() {
  document.getElementById('discoverModal').style.display = 'none';
}

document.getElementById('discoverModal').addEventListener('click', function(e) {
  if (e.target === this) closeDiscover();
});

async function runDiscover() {
  const q = document.getElementById('discoverInput').value.trim();
  if (!q) return;
  const btn = document.getElementById('discoverBtn');
  btn.disabled = true;
  btn.textContent = 'Searching...';
  document.getElementById('discoverResults').innerHTML = '<div style="color:var(--muted);font-size:13px;padding:8px 0">Loading...</div>';
  document.getElementById('discoverSource').textContent = '';

  try {
    const res = await fetch(`/api/search-subs?q=${encodeURIComponent(q)}`);
    const { results, source } = await res.json();
    renderDiscoverResults(results, source);
  } catch(e) {
    document.getElementById('discoverResults').innerHTML = '<div style="color:var(--danger)">Error searching. Try again.</div>';
  } finally {
    btn.disabled = false;
    btn.textContent = 'Search';
  }
}

function renderDiscoverResults(results, source) {
  const sourceEl = document.getElementById('discoverSource');
  if (source === 'ai') {
    sourceEl.textContent = 'AI-ranked by estimated member count';
    sourceEl.style.color = 'var(--accent)';
  } else if (source === 'reddit') {
    sourceEl.textContent = 'Results from Reddit search · Add Anthropic API key in Settings for ranked results';
  }

  if (!results.length) {
    document.getElementById('discoverResults').innerHTML = '<div style="color:var(--muted);font-size:13px">No subreddits found. Try a different topic.</div>';
    return;
  }

  document.getElementById('discoverResults').innerHTML = results.map(r => {
    const name = r.name.replace(/^r\//i, '');
    return `
    <div class="discover-row" onclick="addSubreddit('${escapeHtml(name)}')">
      <div class="discover-info">
        <span class="discover-name">r/${escapeHtml(name)}</span>
        ${r.members ? `<span class="discover-members">${fmtNum(r.members)} members</span>` : ''}
        <span class="discover-desc">${escapeHtml(r.description || r.title || '')}</span>
      </div>
      <button class="btn btn-ghost btn-sm discover-add">+ Add</button>
    </div>
  `;}).join('');
}

function addSubreddit(name) {
  if (!_discoverTarget) return;
  const input = document.getElementById(_discoverTarget);
  const current = input.value.trim();
  const existing = current.split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
  if (!existing.includes(name.toLowerCase())) {
    input.value = current ? current + ', ' + name : name;
  }
  // highlight the row
  showToast(`r/${name} added`);
}

// ── Brief modal ───────────────────────────────────────────

function closeBriefModal() {
  document.getElementById('briefModal').style.display = 'none';
}

document.getElementById('briefModal').addEventListener('click', function(e) {
  if (e.target === this) closeBriefModal();
});

async function generateBrief(post) {
  document.getElementById('briefModalTitle').textContent = post.title.slice(0, 60) + (post.title.length > 60 ? '...' : '');
  document.getElementById('briefBody').innerHTML = '<div style="padding:24px;color:var(--muted)">Analyzing why this went viral and generating ideas...</div>';
  document.getElementById('briefModal').style.display = 'flex';

  try {
    const res = await fetch('/api/brief', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ post }),
    });
    const data = await res.json();
    if (data.error) {
      document.getElementById('briefBody').innerHTML = `<div style="padding:24px;color:var(--danger)">${escapeHtml(data.error)}</div>`;
      return;
    }
    renderBrief(data.brief, post);
  } catch(e) {
    document.getElementById('briefBody').innerHTML = '<div style="padding:24px;color:var(--danger)">Error generating brief. Try again.</div>';
  }
}

function renderBrief(b, post) {
  const concepts = (b.concepts || []).map((c, i) => `
    <div class="brief-concept">
      <div class="brief-concept-header">
        <span class="brief-format-tag">${escapeHtml(c.format || '')}</span>
        <span class="brief-concept-num">#${i + 1}</span>
      </div>
      <div class="brief-concept-title">${escapeHtml(c.title)}</div>
      <div class="brief-hook">"${escapeHtml(c.hook)}"</div>
      <div class="brief-angle">${escapeHtml(c.angle)}</div>
      <ul class="brief-points">
        ${(c.talking_points || []).map(p => `<li>${escapeHtml(p)}</li>`).join('')}
      </ul>
    </div>
  `).join('');

  const thumbnails = (b.thumbnail_ideas || []).map(t => `<div class="brief-thumb-idea">${escapeHtml(t)}</div>`).join('');
  const hashtags = (b.hashtags || []).map(h => `<span class="brief-tag">#${escapeHtml(h.replace(/^#/, ''))}</span>`).join('');

  document.getElementById('briefBody').innerHTML = `
    <div class="brief-section brief-top">
      <div class="brief-meta">
        <div class="brief-topic">${escapeHtml(b.topic || '')}</div>
        <div class="brief-viral-angle">${escapeHtml(b.viral_angle || '')}</div>
      </div>
      <div class="brief-source">r/${escapeHtml(post.subreddit)} · ${fmtNum(post.score)} upvotes</div>
    </div>
    <div class="brief-section">
      <div class="brief-label">Video Concepts</div>
      <div class="brief-concepts">${concepts}</div>
    </div>
    <div class="brief-section brief-bottom-grid">
      <div>
        <div class="brief-label">Thumbnail Ideas</div>
        <div class="brief-thumbs">${thumbnails}</div>
      </div>
      <div>
        <div class="brief-label">Hashtags</div>
        <div class="brief-hashtags">${hashtags}</div>
      </div>
    </div>
  `;
}

// ── Settings modal ────────────────────────────────────────

async function openSettings() {
  document.getElementById('settingsModal').style.display = 'flex';
  const res  = await fetch('/api/settings');
  const data = await res.json();
  const status = document.getElementById('keyStatus');
  if (data.has_key) {
    status.textContent = `Key saved (${data.key_preview})`;
    status.style.color = '#4caf50';
  } else {
    status.textContent = 'No key saved yet';
  }
  if (data.voice_profile) {
    document.getElementById('voiceInput').value = data.voice_profile;
  }
}

function closeSettings() {
  document.getElementById('settingsModal').style.display = 'none';
  document.getElementById('apiKeyInput').value = '';
}

document.getElementById('settingsModal').addEventListener('click', function(e) {
  if (e.target === this) closeSettings();
});

async function saveSettings() {
  const key   = document.getElementById('apiKeyInput').value.trim();
  const voice = document.getElementById('voiceInput').value.trim();
  if (!key && !voice) { showToast('Nothing to save.', 'error'); return; }
  await fetch('/api/settings', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ anthropic_api_key: key, voice_profile: voice }),
  });
  showToast('Settings saved!');
  closeSettings();
}
