"""Harvest tungsten price reports from CTIA (China Tungsten Industry Association).

ctia.com.cn/en is a WordPress site (the English edition of Chinatungsten
Online); its public REST API lists every article, including daily/weekly
price reports ("Ammonium Paratungstate (APT) Prices Test RMB 500,000/ton",
"Tungsten Concentrate Back to RMB 300,000/standard ton", etc.).

Optimized for fast incremental refresh:
  Paginates latest posts in reverse chronological order and stops once it
  overlaps the newest cached post by a week, however long ago that was.
"""
import argparse
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data' / 'raw'
RAW.mkdir(parents=True, exist_ok=True)

from common import log, http_json

BASE = 'https://www.ctia.com.cn/en/wp-json/wp/v2/posts'
CACHE = RAW / 'ctia_posts.jsonl'
OVERLAP_DAYS = 7

TITLE_RE = re.compile(
    r'(tungsten|APT|ammonium paratungstate|scheelite|wolframite|ferro-?tungsten|carbide|'
    r'quota|export control|vietnam|futures)', re.I)
SKIP_RE = re.compile(
    r'(stranded|heating element|crucible|how to|what is|why does|how does|how are|'
    r'what are|effect of|factors affecting|requirements of)', re.I)

def clean(htm):
    t = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', htm, flags=re.S | re.I)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', html.unescape(t)).strip()

def load_cache():
    out = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding='utf-8').splitlines():
            if line.strip():
                try:
                    p = json.loads(line)
                    out[p['id']] = p
                except Exception:
                    pass
    return out

def fetch_posts(max_pages=60, since=None):
    """Page backwards until we overlap what is already cached.

    Returns True on success. Nothing is saved if a page fails before the overlap is
    reached: a partial save would move the newest cached date forward and hide the
    hole from every later run.
    """
    cache = load_cache()
    newest = max((p['date'] for p in cache.values()), default='2025-01-01')
    # A few days of overlap catches posts that were published late or back-dated.
    stop = since or (date.fromisoformat(newest) - timedelta(days=OVERLAP_DAYS)).isoformat()
    new_count = 0
    reached = False

    for page in range(1, max_pages + 1):
        url = f'{BASE}?per_page=50&page={page}&_fields=id,date,title,link,content'
        try:
            posts = http_json(url, tries=4, timeout=30, backoff=3.0)
        except Exception as e:
            log(f'ctia: page {page} fetch failed: {str(e)[:80]}', 'ERROR')
            return False
        if not isinstance(posts, list) or not posts:
            log(f'ctia: page {page} returned no posts', 'ERROR')
            return False

        for p in posts:
            pid = p['id']
            if pid in cache:
                continue
            title = clean(p['title']['rendered'])
            if SKIP_RE.search(title) or not TITLE_RE.search(title):
                continue
            cache[pid] = {
                'id': pid,
                'date': p['date'][:10],
                'title': title,
                'link': p['link'],
                'text': clean(p['content']['rendered'])
            }
            new_count += 1

        if min(p['date'][:10] for p in posts) < stop:
            reached = True
            break

    if not reached:
        log(f'ctia: did not reach {stop} within {max_pages} pages; raise --pages', 'ERROR')
        return False

    tmp = CACHE.with_suffix('.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        for p in sorted(cache.values(), key=lambda x: x['date']):
            f.write(json.dumps(p, ensure_ascii=False) + '\n')
    tmp.replace(CACHE)
    log(f'ctia: {len(cache)} cached posts ({new_count} new, {page} page(s) read)')
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', type=int, default=60, help='safety limit on pages read')
    ap.add_argument('--since', help='re-read back to this date (YYYY-MM-DD) instead of the newest cached post')
    a = ap.parse_args()
    return 0 if fetch_posts(max_pages=a.pages, since=a.since) else 1

if __name__ == '__main__':
    sys.exit(main())
