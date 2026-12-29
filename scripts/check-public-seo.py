"""Read-only checks against deployed HTML, not search-engine indexing."""
import concurrent.futures
import json
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urljoin

ORIGIN = 'https://cassette.by'
from pathlib import Path

SITE = json.loads((Path(__file__).resolve().parents[1] / 'src/site/pages.json').read_text(encoding='utf-8'))
PATHS = [f"{language['prefix']}/{page['slug'] + '/' if page['slug'] else ''}"
         for page in SITE['pages'].values() if page['kind'] in ('service', 'blog', 'article') or page is SITE['pages']['home']
         for language in SITE['locales'].values()]
AGENTS = ['Mozilla/5.0', 'Googlebot', 'YandexBot', 'facebookexternalhit/1.1', 'Twitterbot', 'OAI-SearchBot', 'TelegramBot']

class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.canonical = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            self.meta[a.get('property', a.get('name'))] = a.get('content')
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a.get('href')

def get(url, agent):
    with urlopen(Request(url, headers={'User-Agent': agent}), timeout=15) as r:
        return r.status, r.geturl(), r.headers, r.read(2_000_000)

def check(task):
    path, agent = task
    try:
        status, final, headers, body = get(ORIGIN + path, agent)
        p = Head()
        p.feed(body.decode('utf-8'))
        required = ['description', 'og:title', 'og:description', 'og:image', 'twitter:card']
        missing = [key for key in required if not p.meta.get(key)]
        errors = list(missing)
        if status != 200 or p.canonical != ORIGIN + path or final != ORIGIN + path:
            errors.append('status/canonical/redirect')
        if 'noindex' in (str(p.meta.get('robots')) + str(headers.get('X-Robots-Tag'))).lower():
            errors.append('noindex')
        image = p.meta.get('og:image')
        if image:
            if not image.startswith(ORIGIN + '/'):
                errors.append('image origin')
            else:
                code, _, ih, data = get(image, agent)
                if code != 200 or ih.get_content_type() != 'image/jpeg' or not data.startswith(b'\xff\xd8'):
                    errors.append('image response')
        return dict(path=path, agent=agent, errors=errors, title=p.meta.get('og:title'), image=image)
    except Exception as exc:
        return dict(path=path, agent=agent, errors=[str(exc)])

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, [(p, a) for p in PATHS for a in AGENTS]))
    for path in ['/robots.txt', '/sitemap.xml', '/llms.txt']:
        try:
            status, _, headers, data = get(ORIGIN + path, 'Mozilla/5.0')
            results.append(dict(path=path, status=status, content_type=headers.get('Content-Type'), errors=[] if status == 200 and data else ['empty/non-200']))
        except Exception as exc:
            results.append(dict(path=path, errors=[str(exc)]))
    for asset in sorted((Path(__file__).resolve().parents[1] / 'public/media/icons').glob('*')):
        path = '/media/icons/' + asset.name
        try:
            status, final, headers, data = get(ORIGIN + path, 'Mozilla/5.0')
            expected = {'.png': 'image/png', '.svg': 'image/svg+xml'}[asset.suffix]
            errors = [] if status == 200 and final == ORIGIN + path and headers.get_content_type() == expected and data else ['invalid icon response']
            results.append(dict(path=path, status=status, errors=errors))
        except Exception as exc:
            results.append(dict(path=path, errors=[str(exc)]))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    raise SystemExit(any(r['errors'] for r in results))
