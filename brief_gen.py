import json
import re
import anthropic


def suggest_subreddits(topic, api_key=None):
    if not api_key:
        return None  # caller falls back to Reddit search

    client = anthropic.Anthropic(api_key=api_key)
    prompt = f"""List the best Reddit subreddits for the topic: "{topic}"

Return ONLY a JSON array, no extra text:
[
  {{
    "name": "subredditname",
    "title": "Subreddit display name",
    "description": "One sentence on what this community posts about",
    "members": 250000
  }}
]

Rules:
- Only include subreddits that actually exist on Reddit
- Order by member count descending (largest first)
- Include 8-12 subreddits, no duplicates (case-insensitive)
- members should be your best estimate of subscriber count as an integer
- Focus on communities where this topic is CENTRAL, not just occasionally mentioned
- Prefer communities known for discussion posts over link-sharing communities"""

    msg = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=1000,
        messages=[{'role': 'user', 'content': prompt}],
    )
    text = msg.content[0].text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    results = json.loads(text)
    seen, deduped = set(), []
    for r in results:
        r['name'] = re.sub(r'^r/', '', r.get('name', ''), flags=re.IGNORECASE).strip()
        key = r['name'].lower()
        if key not in seen:
            seen.add(key)
            deduped.append(r)
    return deduped


def generate_my_reel(post, comments=None, user_angle='', voice_profile='', api_key=None):
    if not api_key:
        raise ValueError("No API key configured. Add your Anthropic API key in Settings.")

    client = anthropic.Anthropic(api_key=api_key)

    title   = post.get('title', '')
    body    = post.get('selftext', '')[:1500]
    sub     = post.get('subreddit', '')
    score   = post.get('score', 0)
    n_comm  = post.get('num_comments', 0)

    top_comments = ''
    if comments:
        top = sorted(comments, key=lambda x: x.get('score', 0), reverse=True)[:5]
        top_comments = '\n'.join(f"- [{c['score']:,} upvotes] {c['body'][:200]}" for c in top)

    voice_section = f"""YOUR CONTENT VOICE & STYLE:
{voice_profile}

""" if voice_profile else ""

    angle_section = f"""YOUR ANGLE FOR THIS VIDEO:
"{user_angle}"

""" if user_angle else ""

    prompt = f"""You are a viral Instagram Reels scriptwriter. Your job is to write a script that sounds EXACTLY like the creator, not like a Reddit summary.

{voice_section}{angle_section}REDDIT TREND CONTEXT (use as inspiration only — what's resonating with people right now):
Topic: {title}
Community: r/{sub} | {score:,} upvotes | {n_comm:,} comments
What people are saying in comments:
{top_comments}

---

Write a complete 60-second Instagram Reel script.

Rules:
- DO NOT mention Reddit or copy the post
- Sound like the creator's voice throughout
- The hook must stop the scroll in the first 2 seconds — make it visual or provoke a strong reaction
- Use short punchy sentences. No filler words.
- Include delivery notes in [brackets] (pause, emphasis, look at camera, etc.)
- 3-4 content beats, each one adds value or builds tension
- End with a payoff that makes them feel something, then a CTA that feels natural not forced

Format the script EXACTLY like this:

🎬 HOOK (0–3s)
[what you say + delivery note]

📍 SETUP (3–8s)
[context that makes them stay]

💡 BEAT 1 (8–20s)
[first point or tactic]

💡 BEAT 2 (20–35s)
[second point or escalation]

💡 BEAT 3 (35–48s)
[third point or the twist]

🔥 PAYOFF (48–55s)
[the moment that makes them feel something]

📲 CTA (55–60s)
[what to say — natural, not salesy]

---
ON-SCREEN TEXT IDEAS: [3 text overlays to add in editing]
AUDIO SUGGESTION: [vibe/sound suggestion]
HOOK VARIATION: [one alternative hook to test]"""

    msg = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=1500,
        messages=[{'role': 'user', 'content': prompt}],
    )
    return msg.content[0].text.strip()


def generate_carousel(post, comments=None, api_key=None):
    if not api_key:
        raise ValueError("No API key configured. Add your Anthropic API key in Settings.")

    client = anthropic.Anthropic(api_key=api_key)

    title    = post.get('title', '')
    body     = post.get('selftext', '')[:2000]
    sub      = post.get('subreddit', '')
    score    = post.get('score', 0)
    n_comm   = post.get('num_comments', 0)

    top_comments = ''
    if comments:
        top = sorted(comments, key=lambda x: x.get('score', 0), reverse=True)[:5]
        top_comments = '\n'.join(f"- [{c['score']:,} upvotes] {c['body'][:200]}" for c in top)

    prompt = f"""You are an Instagram carousel creator specialising in viral Reddit story content.

Reddit post from r/{sub} — {score:,} upvotes, {n_comm:,} comments:

TITLE: {title}

STORY:
{body}

TOP COMMENTS:
{top_comments}

Create an Instagram carousel script. Rules:
- Each slide must be SHORT — max 30 words of visible text (people skim carousels)
- Slide 1 (Cover): punchy hook that stops the scroll — question or bold statement, NOT the Reddit title verbatim
- Slides 2–6 (Story): break the story into bite-sized chunks, one beat per slide, rewrite in casual IG voice
- Slide 7–8 (Reactions): 2 best comments rewritten as "The internet says..." reactions
- Slide 9 (CTA): one line asking followers to comment their verdict

Return ONLY a JSON object:
{{
  "cover_text": "Short punchy text for the thumbnail (max 8 words)",
  "caption": "Full Instagram caption (150-200 words, engaging, ends with question + 5 relevant hashtags)",
  "slides": [
    {{
      "num": 1,
      "type": "cover",
      "headline": "Main text on slide",
      "subtext": "Optional smaller text (or null)"
    }},
    {{
      "num": 2,
      "type": "story",
      "text": "Story chunk text"
    }}
  ]
}}

Generate all 9 slides."""

    msg = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=2000,
        messages=[{'role': 'user', 'content': prompt}],
    )
    text = msg.content[0].text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    return json.loads(text)


def generate_brief(post, comments=None, api_key=None):
    if not api_key:
        raise ValueError("No API key configured. Add your Anthropic API key in Settings.")

    client = anthropic.Anthropic(api_key=api_key)

    title      = post.get('title', '')
    body       = post.get('selftext', '')[:1500]
    subreddit  = post.get('subreddit', '')
    score      = post.get('score', 0)
    num_comm   = post.get('num_comments', 0)

    comments_text = ''
    if comments:
        top = sorted(comments, key=lambda x: x.get('score', 0), reverse=True)[:5]
        comments_text = '\n'.join(
            f"- [{c['score']:,} upvotes] {c['body'][:200]}" for c in top
        )

    prompt = f"""You are a viral short-form content strategist for TikTok and YouTube Shorts.

A Reddit post just went viral with {score:,} upvotes and {num_comm:,} comments on r/{subreddit}.

POST TITLE: {title}

POST BODY:
{body}

TOP COMMENTS:
{comments_text}

Analyze why this post went viral and generate a content brief for creating ORIGINAL videos INSPIRED by this topic — not reading the Reddit post aloud.

Return ONLY a JSON object, no extra text, with this exact structure:
{{
  "viral_angle": "One sentence: the specific emotional trigger that made this blow up",
  "topic": "The broader theme (e.g. Dating red flags, Workplace revenge, Money boundaries)",
  "concepts": [
    {{
      "title": "Video title in YouTube/TikTok style",
      "hook": "Exact opening line to say in the first 3 seconds",
      "angle": "Your unique POV or take on the topic",
      "talking_points": ["point 1", "point 2", "point 3", "point 4"],
      "format": "One of: POV, Storytime, Hot take, List, Reaction, Advice"
    }}
  ],
  "thumbnail_ideas": ["idea 1", "idea 2", "idea 3"],
  "hashtags": ["hashtag1", "hashtag2", "hashtag3", "hashtag4", "hashtag5"]
}}

Generate exactly 4 video concepts. Make them punchy and creator-native — not Reddit summaries."""

    msg = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=2000,
        messages=[{'role': 'user', 'content': prompt}],
    )

    text = msg.content[0].text.strip()
    # Strip markdown code fences if present
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    return json.loads(text)
