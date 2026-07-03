import csv
import io
import time
from datetime import datetime, timedelta
from scraper import fetch_subreddit_posts, NICHE_SUBREDDITS


def generate_calendar(niche='relationships', days=7, start_date=None, custom_subs=None):
    if start_date is None:
        start_date = datetime.now().date()
    elif isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()

    if custom_subs:
        subs = custom_subs
    else:
        subs = NICHE_SUBREDDITS.get(niche, NICHE_SUBREDDITS['relationships'])

    all_posts = []
    seen = set()
    for sub in subs:
        for p in fetch_subreddit_posts(sub, sort='top', time_filter='week', limit=15):
            if p['id'] not in seen and p['is_self']:
                seen.add(p['id'])
                all_posts.append(p)
        time.sleep(0.4)

    all_posts.sort(key=lambda x: x['virality_score'], reverse=True)

    calendar = []
    for i in range(min(days, len(all_posts))):
        day = start_date + timedelta(days=i)
        p = all_posts[i]
        preview = p.get('selftext', '')
        if len(preview) > 300:
            preview = preview[:300].rsplit(' ', 1)[0] + '...'
        calendar.append({
            'date':           day.strftime('%Y-%m-%d'),
            'day_label':      day.strftime('%A, %b %d'),
            'day_num':        i + 1,
            'post_id':        p['id'],
            'subreddit':      p['subreddit'],
            'title':          p['title'],
            'score':          p['score'],
            'num_comments':   p['num_comments'],
            'virality_score': p['virality_score'],
            'url':            p['url'],
            'permalink':      p['permalink'],
            'preview':        preview,
            'selftext':       p.get('selftext', ''),
        })

    return calendar


def export_calendar_csv(calendar):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(['Date', 'Day', 'Subreddit', 'Title', 'Upvotes', 'Comments', 'Virality Score', 'URL'])
    for e in calendar:
        w.writerow([
            e['date'], e['day_label'], f"r/{e['subreddit']}",
            e['title'], e['score'], e['num_comments'],
            e['virality_score'], e['url'],
        ])
    return out.getvalue()
