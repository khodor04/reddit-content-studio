import re
import time
import subprocess
from urllib.parse import urlencode
from html.parser import HTMLParser

BASE     = 'https://old.reddit.com'
BASE_NEW = 'https://www.reddit.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'


def _curl(url, params=None, retry=1):
    if params:
        url += '?' + urlencode({k: v for k, v in params.items() if v is not None})
    result = subprocess.run(
        ['curl.exe', '--ssl-no-revoke', '-s', '-L', '-A', UA,
         '-w', '\n__STATUS__%{http_code}', url],
        capture_output=True, timeout=20,
    )
    raw = result.stdout.decode('utf-8', errors='replace')
    body, _, status = raw.rpartition('\n__STATUS__')
    status = status.strip()
    if status == '429' and retry > 0:
        print(f'  Rate limited — waiting 15s before retry...')
        time.sleep(15)
        return _curl(url, retry=0)
    if status not in ('200',):
        print(f'  HTTP {status} — {url[:80]}')
        return ''
    return body


# ── HTML helpers ──────────────────────────────────────────────────────────────

class _Stripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []
    def handle_data(self, d):
        self.chunks.append(d)
    def get(self):
        return ' '.join(self.chunks).strip()


def _strip(html):
    s = _Stripper()
    s.feed(html or '')
    return s.get()


def _attr(tag_html, name):
    m = re.search(rf'{name}="([^"]*)"', tag_html)
    return m.group(1) if m else ''


# ── Fetch listing from old Reddit HTML ───────────────────────────────────────

def _fetch_listing(subreddit, sort='top', time_filter='day', limit=25):
    url = f'{BASE}/r/{subreddit}/{sort}/'
    html = _curl(url, {'t': time_filter, 'limit': limit})
    if not html:
        return []

    posts = []
    for thing in re.finditer(r'<div class=" thing[^>]+>', html):
        tag = thing.group(0)
        if _attr(tag, 'data-promoted') == 'true':
            continue
        if _attr(tag, 'data-nsfw') == 'true':
            continue

        post_id    = _attr(tag, 'data-fullname').replace('t3_', '')
        score      = int(_attr(tag, 'data-score') or 0)
        num_comm   = int(_attr(tag, 'data-comments-count') or 0)
        permalink  = _attr(tag, 'data-permalink')
        subreddit_ = _attr(tag, 'data-subreddit')
        ts_ms      = _attr(tag, 'data-timestamp')
        created    = int(ts_ms) / 1000 if ts_ms else time.time()
        is_self    = 'self.' in _attr(tag, 'data-domain')

        # title is in the next <a class="title"> after the thing opening tag
        start = thing.end()
        title_m = re.search(r'<a[^>]+class="[^"]*title[^"]*"[^>]*>([^<]+)</a>', html[start:start+2000])
        title = title_m.group(1) if title_m else ''

        if not title or not post_id:
            continue

        posts.append({
            'id':            post_id,
            'subreddit':     subreddit_,
            'title':         title,
            'selftext':      '',
            'score':         score,
            'num_comments':  num_comm,
            'url':           f'https://reddit.com{permalink}',
            'permalink':     permalink,
            'created_utc':   created,
            'is_self':       is_self,
            'virality_score': _virality_score(score, num_comm, created),
            'ig_score':       _ig_score(score, num_comm, created),
        })
    return posts


def _virality_score(score, num_comments, created_utc):
    age_hours  = max(0.5, (time.time() - created_utc) / 3600)
    decay      = 1 / (1 + max(0, age_hours - 24) / 96)
    return round((score + num_comments * 10) * decay, 0)


def _ig_score(score, num_comments, created_utc):
    age_hours = max(0.5, (time.time() - created_utc) / 3600)
    decay     = 1 / (1 + max(0, age_hours - 24) / 96)
    # Comments weighted 30x — IG algorithm runs on comment velocity
    return round((score * 0.5 + num_comments * 30) * decay, 0)


# ── Fetch selftext from old Reddit individual post page ───────────────────────

def _fetch_selftext(permalink):
    html = _curl(f'{BASE}{permalink}')
    if not html:
        return ''
    m = re.search(r'<div class="usertext-body[^"]*"[^>]*>\s*<div class="md">(.*?)</div>', html, re.DOTALL)
    return _strip(m.group(1)) if m else ''


# ── Public API ────────────────────────────────────────────────────────────────

CONTENT_SUBREDDITS = [
    'AmItheAsshole', 'AITAH', 'AmIOverreacting', 'TwoHotTakes',
    'relationship_advice', 'dating_advice', 'pettyrevenge', 'ProRevenge',
    'MaliciousCompliance', 'EntitledParents', 'raisedbynarcissists', 'ChoosingBeggars',
]

NICHE_SUBREDDITS = {
    'relationships': ['AmItheAsshole', 'AITAH', 'relationship_advice', 'dating_advice', 'TwoHotTakes'],
    'drama':         ['AmIOverreacting', 'pettyrevenge', 'ProRevenge', 'MaliciousCompliance', 'ChoosingBeggars'],
    'family':        ['EntitledParents', 'raisedbynarcissists', 'JUSTNOMIL', 'AmItheAsshole', 'AITAH'],
    'work':          ['antiwork', 'MaliciousCompliance', 'WorkReform', 'jobs', 'careerguidance'],
    'finance':       ['personalfinance', 'povertyfinance', 'financialindependence', 'Frugal', 'mildlyinfuriating'],
    'horror':        ['nosleep', 'LetsNotMeet', 'creepyencounters', 'Paranormal', 'TrueScaryStories'],
}


def fetch_subreddit_posts(subreddit, sort='top', time_filter='day', limit=15, text_only=True):
    posts = _fetch_listing(subreddit, sort=sort, time_filter=time_filter, limit=limit)
    if text_only:
        posts = [p for p in posts if p['is_self']]
    return posts


def fetch_viral_posts(subreddits=None, time_filter='day'):
    subs = subreddits or CONTENT_SUBREDDITS
    all_posts, seen = [], set()
    for sub in subs:
        for p in fetch_subreddit_posts(sub, sort='top', time_filter=time_filter, limit=10):
            if p['id'] not in seen:
                seen.add(p['id'])
                all_posts.append(p)
        time.sleep(2)
    all_posts.sort(key=lambda x: x['virality_score'], reverse=True)
    return all_posts[:25]


def fetch_trending_posts():
    subs = ['all', 'popular'] + CONTENT_SUBREDDITS[:6]
    trending, seen = [], set()
    for sub in subs:
        for p in fetch_subreddit_posts(sub, sort='hot', limit=15, text_only=False):
            if p['id'] not in seen:
                seen.add(p['id'])
                trending.append(p)
        time.sleep(2)
    return trending[:30]


def fetch_post_comments(permalink, limit=5):
    html = _curl(f'{BASE}{permalink}')
    if not html:
        return []

    # selftext — sidebar also has usertext-body; find the post's thing div first to skip it
    selftext = ''
    post_thing_m = re.search(r'<div class="[^"]*thing[^"]*link self[^"]*"[^>]+>', html)
    if post_thing_m:
        post_chunk = html[post_thing_m.end():post_thing_m.end() + 10000]
        st_m = re.search(r'<div class="usertext-body[^"]*"[^>]*>\s*<div class="md">(.*?)</div>', post_chunk, re.DOTALL)
        if st_m:
            selftext = _strip(st_m.group(1))

    # comments — each is a thing div with class containing "comment"
    SKIP = {'Judgement_Bot_AITA', 'AutoModerator', '[deleted]', ''}
    comments = []
    for m in re.finditer(r'<div class="[^"]*thing[^"]*comment[^"]*"[^>]+>', html):
        tag    = m.group(0)
        author = _attr(tag, 'data-author')
        if author in SKIP:
            continue
        chunk   = html[m.end():m.end() + 4000]
        score_m = re.search(r'<span class="score[^"]*"\s+title="(\d+)"', chunk)
        score   = int(score_m.group(1)) if score_m else 0
        body_m  = re.search(r'class="md">(.*?)</div>', chunk, re.DOTALL)
        body    = _strip(body_m.group(1)) if body_m else ''
        if body and len(body) > 15:
            comments.append({'body': body, 'score': score, 'author': author})
            if len(comments) >= limit:
                break

    if selftext:
        return [{'body': selftext, 'score': 999, 'author': '__selftext__'}] + comments
    return comments


def search_subreddits(query, limit=12):
    html = _curl(f'{BASE}/subreddits/search/', {'q': query, 'limit': limit})
    if not html:
        return []
    results = []
    pat = r'<div class="[^"]*thing[^"]*subreddit[^"]*"[^>]+>'
    things = list(re.finditer(pat, html))
    for i, thing in enumerate(things):
        end = things[i + 1].start() if i + 1 < len(things) else thing.end() + 4000
        chunk = html[thing.end():end]
        name_m  = re.search(r'data-sr_name="([^"]+)"', chunk)
        title_m = re.search(r'class="title"[^>]*>r/\w+:?\s*([^<]+)<', chunk)
        desc_m  = re.search(r'class="md"[^>]*>(.*?)</div>', chunk, re.DOTALL)
        if not name_m:
            continue
        name  = name_m.group(1)
        title = title_m.group(1).strip() if title_m else name
        desc  = _strip(desc_m.group(1))[:150] if desc_m else ''
        results.append({'name': name, 'title': title, 'description': desc, 'members': None})
    return results


def search_posts(keywords, limit=25):
    """Search across popular subreddits for posts matching keywords."""
    # Parse keywords from old Reddit search format
    # Remove operators like OR, AND, parentheses, and quoted phrases for title matching
    search_terms = re.findall(r'"([^"]+)"|(\S+)', keywords.lower())
    patterns = []
    for quoted, unquoted in search_terms:
        term = quoted or unquoted
        term = term.replace('(', '').replace(')', '').replace('-', '').strip()
        if term and term not in ('or', 'and'):
            patterns.append(term)

    # Search popular subreddits for matching posts
    subs = ['SaaS', 'Entrepreneur', 'smallbusiness', 'startup', 'productivity', 'tools',
            'webdev', 'programming', 'PersonalFinance', 'CasualConversation', 'AskReddit',
            'antiwork', 'jobs', 'careerguidance']

    all_posts, seen = [], set()
    for sub in subs:
        posts = _fetch_listing(sub, sort='top', time_filter='month', limit=15)
        for p in posts:
            if p['id'] in seen:
                continue
            # Check if any pattern matches the title (case insensitive)
            title_lower = p['title'].lower()
            if any(pat in title_lower for pat in patterns if pat):
                seen.add(p['id'])
                all_posts.append(p)
                if len(all_posts) >= limit:
                    return all_posts[:limit]
        time.sleep(1)

    return all_posts[:limit]


IDEA_SEARCHES = {
    'missing': {
        'name': 'Missing Tools',
        'desc': 'People wishing tools existed',
        'query': '("i wish there was" OR "why isn\'t there") (tool OR software OR app OR platform) -game -movie -tv',
    },
    'alternatives': {
        'name': 'Expensive/Broken Tools',
        'desc': 'People seeking alternatives to pricey tools',
        'query': '"alternative to" (expensive OR complicated OR "too much") subreddit:entrepreneur OR subreddit:smallbusiness',
    },
    'painpoints': {
        'name': 'Pain Points',
        'desc': 'Problems people face with existing tools',
        'query': '("struggling to" OR "tired of" OR "hate using") (client OR project OR manage)',
    },
    'saas': {
        'name': 'SaaS Ideas',
        'desc': 'Tool needs in startup communities',
        'query': '("i wish there was" OR "why isn\'t there") (tool OR software OR app) subreddit:SaaS OR subreddit:entrepreneur',
    },
}


def creds_valid(): return True
def save_creds(*a): pass
