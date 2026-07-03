import time
from datetime import datetime
from flask import Flask, render_template, jsonify, request, Response
from database import init_db, get_db, get_setting, set_setting
from scraper import (fetch_viral_posts, fetch_trending_posts, fetch_post_comments, NICHE_SUBREDDITS,
                     search_subreddits, search_posts, IDEA_SEARCHES)
from script_gen import generate_script
from calendar_gen import generate_calendar, export_calendar_csv
from brief_gen import generate_brief, generate_carousel, generate_my_reel, suggest_subreddits

app = Flask(__name__)

# Allow Chrome extension to POST to local Flask server
@app.after_request
def cors_for_extension(response):
    response.headers['Access-Control-Allow-Origin']  = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return response

@app.before_request
def handle_options():
    if request.method == 'OPTIONS':
        from flask import make_response
        r = make_response()
        r.headers['Access-Control-Allow-Origin']  = '*'
        r.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        r.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        return r


@app.template_filter('datetimeformat')
def datetimeformat(ts):
    try:
        return datetime.fromtimestamp(float(ts)).strftime('%b %d, %Y')
    except Exception:
        return ''


@app.before_request
def before_each_request():
    init_db()


@app.route('/')
def index():
    return render_template('viral.html', active='viral')


@app.route('/trends')
def trends():
    return render_template('trends.html', active='trends')


@app.route('/scripts')
def scripts():
    db = get_db()
    saved = db.execute('SELECT * FROM saved_scripts ORDER BY created_at DESC LIMIT 50').fetchall()
    db.close()
    return render_template('scripts.html', active='scripts', saved_scripts=[dict(r) for r in saved])


@app.route('/calendar')
def calendar():
    return render_template('calendar.html', active='calendar', niches=list(NICHE_SUBREDDITS.keys()))


@app.route('/ideas')
def ideas():
    return render_template('ideas.html', active='ideas', searches=IDEA_SEARCHES)


# ── API ───────────────────────────────────────────────────────────────────────

@app.route('/api/viral', methods=['POST'])
def api_viral():
    data = request.json or {}
    posts = fetch_viral_posts(
        subreddits=data.get('subreddits') or None,
        time_filter=data.get('time_filter', 'day'),
    )
    return jsonify({'posts': posts})


@app.route('/api/trends', methods=['GET'])
def api_trends():
    return jsonify({'posts': fetch_trending_posts()})


@app.route('/api/script', methods=['POST'])
def api_script():
    post = (request.json or {}).get('post')
    if not post:
        return jsonify({'error': 'No post provided'}), 400
    comments = fetch_post_comments(post['permalink'], limit=5)
    # selftext comes back as first comment with sentinel author
    real_comments = []
    for c in comments:
        if c.get('author') == '__selftext__':
            post = dict(post, selftext=c['body'])
        else:
            real_comments.append(c)
    script = generate_script(post, real_comments)
    return jsonify({'script': script, 'comments': real_comments})


# In-memory store for extension-imported data (cleared on each import)
_ext_store = {'posts': [], 'subs': [], 'post': None}


@app.route('/api/ingest/posts', methods=['POST'])
def ingest_posts():
    d = request.json or {}
    posts = d.get('posts', [])
    _ext_store['posts'] = posts
    return jsonify({'success': True, 'message': f'{len(posts)} posts imported — check Viral Finder'})


@app.route('/api/ingest/subs', methods=['POST'])
def ingest_subs():
    d = request.json or {}
    subs = d.get('results', [])
    _ext_store['subs'] = subs
    return jsonify({'success': True, 'message': f'{len(subs)} subreddits imported — check Discover'})


@app.route('/api/ingest/post', methods=['POST'])
def ingest_post():
    d = request.json or {}
    _ext_store['post'] = {'post': d.get('post'), 'comments': d.get('comments', [])}
    return jsonify({'success': True, 'ok': True})


@app.route('/api/ingest/get', methods=['GET'])
def ingest_get():
    return jsonify(_ext_store)


@app.route('/api/search-subs', methods=['GET'])
def api_search_subs():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify({'results': [], 'source': 'none'})
    api_key = get_setting('anthropic_api_key')
    # Try Claude first for ranked results with member counts
    if api_key:
        try:
            results = suggest_subreddits(q, api_key=api_key)
            if results:
                return jsonify({'results': results, 'source': 'ai'})
        except Exception:
            pass
    # Fall back to Reddit search
    results = search_subreddits(q, limit=15)
    return jsonify({'results': results, 'source': 'reddit'})


@app.route('/api/my-reel', methods=['POST'])
def api_my_reel():
    d    = request.json or {}
    post = d.get('post')
    if not post:
        return jsonify({'error': 'No post provided'}), 400
    comments = fetch_post_comments(post['permalink'], limit=5)
    real_comments = [c for c in comments if c.get('author') != '__selftext__']
    for c in comments:
        if c.get('author') == '__selftext__':
            post = dict(post, selftext=c['body'])
    api_key       = get_setting('anthropic_api_key')
    voice_profile = get_setting('voice_profile', '')
    try:
        script = generate_my_reel(
            post, real_comments,
            user_angle=d.get('angle', ''),
            voice_profile=voice_profile,
            api_key=api_key,
        )
        return jsonify({'script': script})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'AI error: {str(e)}'}), 500


@app.route('/api/carousel', methods=['POST'])
def api_carousel():
    post = (request.json or {}).get('post')
    if not post:
        return jsonify({'error': 'No post provided'}), 400
    comments = fetch_post_comments(post['permalink'], limit=5)
    real_comments = [c for c in comments if c.get('author') != '__selftext__']
    # enrich post with selftext if returned
    for c in comments:
        if c.get('author') == '__selftext__':
            post = dict(post, selftext=c['body'])
    api_key = get_setting('anthropic_api_key')
    try:
        carousel = generate_carousel(post, real_comments, api_key=api_key)
        return jsonify({'carousel': carousel})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'AI error: {str(e)}'}), 500


@app.route('/api/brief', methods=['POST'])
def api_brief():
    post = (request.json or {}).get('post')
    if not post:
        return jsonify({'error': 'No post provided'}), 400
    comments = fetch_post_comments(post['permalink'], limit=5)
    real_comments = [c for c in comments if c.get('author') != '__selftext__']
    api_key = get_setting('anthropic_api_key')
    try:
        brief = generate_brief(post, real_comments, api_key=api_key)
        return jsonify({'brief': brief})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'AI error: {str(e)}'}), 500


@app.route('/api/settings', methods=['GET'])
def api_settings_get():
    key   = get_setting('anthropic_api_key', '')
    voice = get_setting('voice_profile', '')
    return jsonify({'has_key': bool(key), 'key_preview': f"...{key[-6:]}" if key else '', 'voice_profile': voice})


@app.route('/api/settings', methods=['POST'])
def api_settings_set():
    d = request.json or {}
    key   = d.get('anthropic_api_key', '').strip()
    voice = d.get('voice_profile', '').strip()
    if key:
        set_setting('anthropic_api_key', key)
    set_setting('voice_profile', voice)
    return jsonify({'success': True})


@app.route('/api/save-script', methods=['POST'])
def api_save_script():
    d = request.json or {}
    db = get_db()
    db.execute(
        'INSERT INTO saved_scripts (post_id, title, subreddit, script, created_at) VALUES (?,?,?,?,?)',
        (d.get('post_id'), d.get('title'), d.get('subreddit'), d.get('script'), time.time()),
    )
    db.commit()
    db.close()
    return jsonify({'success': True})


@app.route('/api/delete-script/<int:sid>', methods=['DELETE'])
def api_delete_script(sid):
    db = get_db()
    db.execute('DELETE FROM saved_scripts WHERE id = ?', (sid,))
    db.commit()
    db.close()
    return jsonify({'success': True})


@app.route('/api/calendar', methods=['POST'])
def api_calendar():
    d = request.json or {}
    cal = generate_calendar(
        niche=d.get('niche', 'relationships'),
        days=int(d.get('days', 7)),
        custom_subs=d.get('custom_subs') or None,
    )
    return jsonify({'calendar': cal})


@app.route('/api/calendar/export', methods=['POST'])
def api_calendar_export():
    calendar = (request.json or {}).get('calendar', [])
    csv_data = export_calendar_csv(calendar)
    return Response(
        csv_data,
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=content_calendar.csv'},
    )


@app.route('/api/search-ideas', methods=['POST'])
def api_search_ideas():
    d = request.json or {}
    search_key = d.get('search_key', 'missing')
    if search_key not in IDEA_SEARCHES:
        return jsonify({'error': 'Invalid search'}), 400
    query = IDEA_SEARCHES[search_key]['query']
    posts = search_posts(query, limit=25)
    return jsonify({'posts': posts, 'query': query})


if __name__ == '__main__':
    print("\n  Reddit Content Studio running → http://localhost:5000\n")
    app.run(debug=True, port=5000, use_reloader=False)
