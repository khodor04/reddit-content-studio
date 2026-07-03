import re
import random

HOOKS = [
    "This story has the internet completely divided.",
    "You won't believe how this ended.",
    "Wait until you hear what happened next.",
    "This person came to Reddit for a verdict — and they got one.",
    "Tell me your verdict after you hear this.",
    "This is the story everyone is talking about right now.",
    "I need you to hear this and tell me what you think.",
]

CTAS = [
    "Follow for more stories like this every day.",
    "Comment below — whose side are you on?",
    "Like and follow if you think they made the right call.",
    "Drop your verdict in the comments.",
    "Save this and share it with someone who needs to hear it.",
    "Follow so you never miss a story like this.",
]


def _clean(text):
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    text = re.sub(r'&amp;', '&', text)
    text = re.sub(r'&lt;', '<', text)
    text = re.sub(r'&gt;', '>', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _make_hook(title):
    title = _clean(title)
    title = re.sub(r'^AITA\s+for\s+', 'Am I wrong for ', title, flags=re.IGNORECASE)
    title = re.sub(r'^WIBTA\s+for\s+', 'Would I be wrong for ', title, flags=re.IGNORECASE)
    title = re.sub(r'^TIFU\s+by\s+', 'I completely messed up by ', title, flags=re.IGNORECASE)
    title = re.sub(r'^Update[:\s]+', 'Update — ', title, flags=re.IGNORECASE)
    return f"{random.choice(HOOKS)}\n\n{title}."


def generate_script(post, comments=None):
    title = _clean(post['title'])
    body = _clean(post.get('selftext', ''))

    # Trim long posts — ideal TTS is ~60-90 seconds (~900 words)
    if len(body) > 2000:
        body = body[:2000].rsplit('. ', 1)[0] + '.'

    hook = _make_hook(title)
    cta = random.choice(CTAS)

    comment_section = ''
    if comments:
        top = sorted(comments, key=lambda x: x.get('score', 0), reverse=True)[:3]
        if top:
            comment_section = '\n\n===== TOP COMMENTS =====\n'
            for c in top:
                preview = _clean(c['body'])[:250]
                if len(_clean(c['body'])) > 250:
                    preview += '...'
                comment_section += f"\n[{c['score']:,} upvotes] {preview}\n"

    script = (
        f"===== HOOK =====\n{hook}\n\n"
        f"===== STORY =====\n{body}"
        f"{comment_section}\n\n"
        f"===== CALL TO ACTION =====\n{cta}\n\n"
        f"---\n"
        f"Source: r/{post.get('subreddit', '')} | "
        f"{post.get('score', 0):,} upvotes | "
        f"{post.get('num_comments', 0):,} comments\n"
        f"URL: {post.get('url', '')}"
    )
    return script
