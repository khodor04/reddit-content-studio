// Runs on every Reddit page — responds to popup requests

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === 'scrape') {
    scrapeCurrentPage().then(sendResponse);
    return true; // keep channel open for async response
  }
});

async function scrapeCurrentPage() {
  const path   = window.location.pathname;
  const params = new URLSearchParams(window.location.search);
  const base   = 'https://www.reddit.com';

  try {
    // ── Community search: /search?type=sr or type=communities ────
    const pageType = params.get('type') || '';
    if ((pageType === 'sr' || pageType === 'communities') && path.includes('/search')) {
      const q   = params.get('q') || '';
      const res = await fetch(`${base}/search.json?q=${encodeURIComponent(q)}&type=sr&limit=25`);
      const json = await res.json();
      const results = json.data.children.map(c => ({
        name:         c.data.display_name,
        title:        c.data.title,
        description:  c.data.public_description?.slice(0, 150) || '',
        members:      c.data.subscribers,
        active_users: c.data.active_user_count,
      }));
      return { type: 'subreddit_search', query: q, results };
    }

    // ── Individual post: /r/sub/comments/id/... ──────────────────
    const postMatch = path.match(/^\/r\/(\w+)\/comments\/(\w+)/);
    if (postMatch) {
      const res  = await fetch(`${base}${path}.json?limit=15`);
      const json = await res.json();
      const p    = json[0].data.children[0].data;
      const comments = json[1].data.children
        .filter(c => c.kind === 't1' && c.data.body && c.data.body !== '[deleted]')
        .slice(0, 10)
        .map(c => ({ author: c.data.author, body: c.data.body, score: c.data.score }));
      return {
        type: 'post',
        post: {
          id:          p.id,
          title:       p.title,
          subreddit:   p.subreddit,
          score:       p.score,
          num_comments: p.num_comments,
          selftext:    p.selftext || '',
          url:         `https://reddit.com${p.permalink}`,
          permalink:   p.permalink,
          is_self:     p.is_self,
          created_utc: p.created_utc,
        },
        comments,
      };
    }

    // ── Post search: /search?q=... (no type=sr) ──────────────────
    if (path.includes('/search')) {
      const q    = params.get('q') || '';
      const sort = params.get('sort') || 'top';
      const t    = params.get('t') || 'week';
      const res  = await fetch(`${base}/search.json?q=${encodeURIComponent(q)}&sort=${sort}&t=${t}&limit=25`);
      const json = await res.json();
      const posts = json.data.children
        .filter(c => c.data.score > 0 && !c.data.stickied)
        .map(c => postFromData(c.data));
      return { type: 'post_search', query: q, posts };
    }

    // ── Subreddit listing: /r/sub/ or /r/all/ ────────────────────
    const listMatch = path.match(/^\/r\/(\w+)\/?$/);
    if (listMatch) {
      const sub  = listMatch[1];
      const sort = path.includes('/top') ? 'top' : (params.get('sort') || 'top');
      const t    = params.get('t') || 'week';
      const res  = await fetch(`${base}/r/${sub}/${sort}.json?t=${t}&limit=25`);
      const json = await res.json();
      const posts = json.data.children
        .filter(c => c.data.score > 0 && !c.data.stickied)
        .map(c => postFromData(c.data));
      return { type: 'listing', subreddit: sub, posts };
    }

    return { type: 'unknown', url: window.location.href };

  } catch (e) {
    return { type: 'error', message: e.message };
  }
}

function postFromData(d) {
  return {
    id:           d.id,
    title:        d.title,
    subreddit:    d.subreddit,
    score:        d.score,
    num_comments: d.num_comments,
    url:          `https://reddit.com${d.permalink}`,
    permalink:    d.permalink,
    is_self:      d.is_self,
    selftext:     d.selftext || '',
    created_utc:  d.created_utc,
    virality_score: d.score + d.num_comments * 10,
  };
}
