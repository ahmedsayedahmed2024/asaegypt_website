import datetime, json, os, re, shutil, sys, time, importlib
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape
sys.path.insert(0, os.path.dirname(__file__))
import mark, config, content_en, content_ar, content_zh, articles_meta, articles_zh, news, photos, seo
import next as nextdata  # ASA NEXT (aliased: do not shadow the builtin next())

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
SITE = 'https://asaegypt.com'
REL = '--rel' in sys.argv  # relative links for offline preview
V = str(int(time.time()))
ICONS = json.load(open(os.path.join(ROOT, 'src/icons.json')))
# small line icons drawn for the site (not from react-icons)
_LINE = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
ICONS.update({
    'Search': _LINE + '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>',
    'ChevPrev': _LINE + '<path d="m14.5 6-6 6 6 6"/></svg>',
    'ChevNext': _LINE + '<path d="m9.5 6 6 6-6 6"/></svg>',
})
C = {'en': content_en, 'ar': content_ar, 'zh': content_zh}
LANGS = ('en', 'ar', 'zh')
HTML_LANG = {'en': 'en', 'ar': 'ar', 'zh': 'zh-Hans'}  # <html lang> and hreflang
LANG_NAME = {'en': 'English', 'ar': 'العربية', 'zh': '中文'}       # the language switcher (each in its own language)
LANG_SHORT = {'en': 'EN', 'ar': 'عربي', 'zh': '中文'}

# route key -> path (en); ar = '/ar' + path
ROUTES = {'home': '/', 'about': '/about/', 'hexagon': '/hexagon/', 'services': '/services/', 'who': '/who-we-serve/',
          'approach': '/our-approach/', 'people': '/our-people/', 'insights': '/insights/',
          'briefing': '/briefing/', 'next': '/next/', 'contact': '/contact/', 'privacy': '/privacy/',
          'search': '/search/', 'latest': '/latest/', 'china': '/who-we-serve/chinese-companies/'}
NO_SITEMAP = {'search', 'latest'}  # utility pages left out of sitemap.xml
if not config.HEXAGON_PUBLIC:  # ASA Hexagon hidden (config.py): no page, no links, not in the sitemap or the search index
    del ROUTES['hexagon']
for s in content_en.SERVICES:
    ROUTES[s['key']] = f"/services/{s['slug']}/"
for a in articles_meta.ARTICLES:
    ROUTES['art-' + a['slug']] = f"/insights/{a['slug']}/"
for n in news.NEWS:
    ROUTES['news-' + n['slug']] = f"/briefing/{n['slug']}/"
for x in nextdata.NEXT:
    ROUTES['nx-' + x['slug']] = f"/next/{x['slug']}/"

# Simplified Chinese (/zh/): the fixed pages, the China page, the Insights and Briefing lists and every article or
# Briefing item that has Chinese text (articles_zh.ART_ZH; title_zh... in news.py). ASA NEXT, the reference guide,
# /latest/, search and 404 have no Chinese version yet: on Chinese pages, links to them (and to items without Chinese
# text) open the English pages. 中文 in the language switcher of a page without a Chinese version opens the Chinese
# list of its section (an article: /zh/insights/, a Briefing item: /zh/briefing/), else /zh/ (CLAUDE.md, "Chinese (zh-Hans)").
NEWS_ZH = ('title_zh', 'short_zh', 'summary_zh', 'body_zh')  # all four, or none
ZH_ROLES = {'Managing Partner': '管理合伙人',  # a person's job title in a Chinese byline (the name stays in Latin letters)
            'Bookkeeping Manager': '记账部经理', 'Deputy Bookkeeping Manager': '记账部副经理',
            'Vice Chairman of the Board, Nahdet Misr Group': 'Nahdet Misr Group 董事会副主席'}

def zh_news(n):
    """True when a Briefing item has its Chinese text. Some but not all of it stops the build."""
    have = [f for f in NEWS_ZH if n.get(f)]
    if have and len(have) < len(NEWS_ZH):
        sys.exit(f"ERROR: Briefing '{n['slug']}' has {', '.join(have)} but not {', '.join(f for f in NEWS_ZH if f not in have)}")
    if have and n.get('note'):
        for f in ('who_zh', 'accounting_zh', 'auditor_zh'):
            if not n['note'].get(f):
                sys.exit(f"ERROR: Briefing '{n['slug']}' has Chinese text but its note has no {f}")
    return bool(have)

def signers(a):
    """The people (or the team) who sign an article, in byline order: the `authors` list when the article has one
    (two or more named staff members), else the single author_en / author_ar / role_en / role_ar."""
    if a.get('authors'):
        for p in a['authors']:
            for f in ('name_en', 'name_ar', 'role_en', 'role_ar'):
                if not p.get(f):
                    sys.exit(f"ERROR: article '{a['slug']}': an author in `authors` has no {f}")
        return a['authors']
    return [dict(name_en=a['author_en'], name_ar=a['author_ar'], role_en=a['role_en'], role_ar=a['role_ar'])]

def zh_article(a):
    """True when an article has its Chinese text (articles_zh.ART_ZH). Reference guides are not translated yet."""
    d = articles_zh.ART_ZH.get(a['slug'])
    if d is None:
        return False
    for f in ('title', 'summary', 'key', 'body'):
        if not d.get(f):
            sys.exit(f"ERROR: articles_zh.ART_ZH['{a['slug']}'] has no {f}")
    for p in signers(a):
        if p['role_en'] and p['role_en'] not in ZH_ROLES:
            sys.exit(f"ERROR: article '{a['slug']}': no Chinese job title for {p['role_en']!r} (build.ZH_ROLES)")
    return True

for x in articles_zh.ART_ZH:
    if not any(a['slug'] == x for a in articles_meta.ARTICLES):
        sys.exit(f"ERROR: articles_zh.ART_ZH['{x}'] is not an article in articles_meta.py")
ZH_ARTICLES = [a['slug'] for a in articles_meta.ARTICLES if zh_article(a)]
ZH_NEWS = [n['slug'] for n in news.NEWS if zh_news(n)]
ZH_KEYS = ({'home', 'about', 'services', 'who', 'china', 'approach', 'people', 'contact', 'privacy', 'insights', 'briefing'}
           | {s['key'] for s in content_en.SERVICES} | {'art-' + s for s in ZH_ARTICLES} | {'news-' + s for s in ZH_NEWS})
if config.HEXAGON_PUBLIC:
    ZH_KEYS.add('hexagon')

def has_lang(key, L):
    return L != 'zh' or key in ZH_KEYS

LX = {'en': 0, 'ar': 1, 'zh': 2}  # index of a language in the (en, ar, zh) category and region names

def path_for(key, L):
    p = ROUTES[key]
    return p if L == 'en' else f'/{L}' + p

def icon(name, cls=None):
    s = ICONS[name]
    if cls:
        s = s.replace('<svg ', f'<svg class="{cls}" ', 1)
    return Markup(s)

MARK = mark.svg('mark')
MARK_BG = mark.svg('mark-bg')
BRIEF_MARK = Markup(mark.svg('brief-mark'))

env = Environment(loader=FileSystemLoader(os.path.join(ROOT, 'src/templates')), autoescape=True)
env.globals['HEXAGON'] = config.HEXAGON_PUBLIC  # menu items and links to the ASA Hexagon page (config.py)
env.globals['TM_NAV'] = Markup(mark.tm_svg(fill='currentColor'))  # the TM after "Hexagon" in the header and mobile menus
env.globals['LINKEDIN'] = seo.LINKEDIN  # footer icon (the same URL is the schema sameAs)

# Arabic text with English words (Excel 2021, IFRS 9, XLOOKUP...): wrap each Latin run in <bdi class="lt">
# so it keeps its own direction and is never split across lines. English pages are returned unchanged.
LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[ .:!/+\-–][A-Za-z0-9]+)*")
def bidi(s, L):
    if L != 'ar':
        return s
    out, last = [], 0
    for m in LATIN_RUN.finditer(s):
        out += [escape(s[last:m.start()]), Markup('<bdi class="lt">'), escape(m.group()), Markup('</bdi>')]
        last = m.end()
    out.append(escape(s[last:]))
    return Markup('').join(out)
env.filters['bidi'] = bidi

def vwidth(s):
    """Visual width of a value without its tags: CJK characters count double (stats and number grids)."""
    t = re.sub(r'<[^>]+>', '', str(s))
    return sum(2 if '\u2e80' <= ch <= '\u9fff' or '\uff00' <= ch <= '\uffef' else 1 for ch in t)
env.filters['vw'] = vwidth
import guide  # reference guides: **bold**, links and Arabic bidi in the guide text
env.filters['rich'] = guide.rich
env.filters['gcell'] = guide.cell

def link(key, L, from_path):
    target = path_for(key, L if has_lang(key, L) else 'en')  # a Chinese page links to the English page when there is no Chinese one
    if not REL:
        return target
    depth = len([x for x in from_path.split('/') if x])
    return '../' * depth + target.lstrip('/') + 'index.html'

def fmt_date(iso, L):
    d = datetime.date.fromisoformat(iso)
    if L == 'zh':
        return f"{d.year}年{d.month}月{d.day}日"
    return f"{d.day} {MONTHS[L][d.month - 1]} {d.year}"

MONTHS = {'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                  'September', 'October', 'November', 'December'],
          'ar': ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس',
                 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']}

def by_date():
    # newest first; articles with the same date keep their order in articles_meta.py
    return sorted(articles_meta.ARTICLES, key=lambda a: a['date'], reverse=True)

def latest(n):
    return [a['slug'] for a in by_date()[:n]]

def people(a, L):
    """[(name, role)] of an article's signers in one language. Chinese: a team article is by "ASA 洞察团队"; a person
    keeps the name in Latin letters with the Chinese job title (ZH_ROLES)."""
    out = []
    for p in signers(a):
        if L != 'zh':
            out.append((p['name_' + L], p['role_' + L]))
        elif not p['role_en']:
            out.append((content_zh.T['team'], ''))
        else:
            out.append((p['name_en'], ZH_ROLES[p['role_en']]))
    return out

def author_of(a, L):
    """(author, role) of an article in one language: the names alone when it has several signers (role ""),
    e.g. on the homepage hexagon (EN "A and B", AR «A وB», ZH "A、B")."""
    ps = people(a, L)
    if len(ps) == 1:
        return ps[0]
    names = [n for n, _ in ps]
    if L == 'zh':
        return '、'.join(names), ''
    if L == 'ar':
        return '، '.join(names[:-1]) + ' و' + names[-1], ''
    return (', ' if len(names) > 2 else ' ').join(names[:-1]) + (',' if len(names) > 2 else '') + ' and ' + names[-1], ''

def byline(ps, L):
    """The byline of an article from people(): one signer as before ("By A, Role" / «بقلم A، Role» / "作者：A，Role");
    several: EN "By A, Role A, and B, Role B", AR «بقلم A، Role A، وB، Role B», ZH "作者：A（Role A）、B（Role B）"."""
    if len(ps) == 1:
        author, role = ps[0]
        if L == 'zh':
            return content_zh.T['by'] + author + ('，' + role if role else '')
        return (f"By {author}" if L == 'en' else f"بقلم {author}") + ((", " if L == 'en' else "، ") + role if role else "")
    if L == 'zh':
        return content_zh.T['by'] + '、'.join(f"{n}（{r}）" if r else n for n, r in ps)
    one = [f"{n}, {r}" if r and L == 'en' else f"{n}، {r}" if r else n for n, r in ps]
    if L == 'ar':
        return "بقلم " + '، '.join(one[:-1]) + '، و' + one[-1]
    return "By " + ', '.join(one[:-1]) + ', and ' + one[-1]

def guest_byline(a, ps, L):
    """The byline under the title of an article by a guest author (external=True in articles_meta.py):
    "By guest author A, Role" / «بقلم الكاتب الضيف A، Role» / "特邀作者：A，Role". Cards, the homepage hexagon and
    /latest/ keep byline(). Other articles: byline()."""
    if not a.get('external'):
        return byline(ps, L)
    if len(ps) != 1 or not ps[0][1]:
        sys.exit(f"ERROR: article '{a['slug']}': external=True needs exactly one author with a job title")
    author, role = ps[0]
    return {'en': f"By guest author {author}, {role}", 'ar': f"بقلم الكاتب الضيف {author}، {role}",
            'zh': f"特邀作者：{author}，{role}"}[L]

def featured(L, slugs, from_path='/'):
    """Article cards and details, newest first. On Chinese pages only the articles that have Chinese text."""
    i = LX[L]
    out = []
    for a in by_date():
        if a['slug'] not in slugs or (L == 'zh' and a['slug'] not in ZH_ARTICLES):
            continue
        if L == 'zh':
            z = articles_zh.ART_ZH[a['slug']]
            title, short, summary = z['title'], z.get('short') or z['title'], z['summary']
            minutes = zh_minutes(a['slug'])
        else:
            title, short, summary = a['title'][i], a.get('short', a['title'])[i], a['summary'][i]
            minutes = guide.minutes(a['slug']) if a['slug'] in guide.GUIDES else a['minutes']
        author, role = author_of(a, L)
        ps = people(a, L)
        out.append(dict(slug=a['slug'], url=link('art-' + a['slug'], L, from_path),
                        cat=a['category'], tag=articles_meta.CATEGORIES[a['category']][i], title=title,
                        card_title=short,
                        reviewed_iso=a.get('reviewed'), reviewed=a.get('reviewed') and fmt_date(a['reviewed'], L),
                        summary=summary, author=author, role=role, byline=byline(ps, L),
                        page_byline=guest_byline(a, ps, L), guest=bool(a.get('external')),
                        people=[dict(name=n, role=r) for n, r in ps],
                        date_iso=a['date'], date=fmt_date(a['date'], L), image=image_for(a, 'article', L),
                        read=read_time(minutes, L)))
    return out

CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')

def zh_minutes(slug):
    """Reading time of a Chinese article: its Chinese characters (plus each Latin word or number) at about 400 a minute."""
    z = articles_zh.ART_ZH[slug]
    parts = [z['title'], z['summary']] + z['key']
    for b in z['body']:
        parts += [str(v) for v in (b[1] if isinstance(b[1], list) else [b[1]])] + [str(v) for v in b[2:]]
    t = ' '.join(parts)
    n = len(CJK.findall(t)) + len(re.findall(r'[A-Za-z0-9][A-Za-z0-9.,%]*', t))
    return max(1, round(n / 400))

def read_time(n, L):
    """Reading time: "7 min read" / «7 دقائق قراءة» / 约 7 分钟阅读. Arabic: 3–10 take «دقائق», 11 and above «دقيقة» («18 دقيقة قراءة»)."""
    if L == 'en':
        return f"{n} min read"
    if L == 'zh':
        return content_zh.T['read'].format(n=n)
    return f"{n} {'دقائق' if 3 <= n <= 10 else 'دقيقة'} قراءة"

# Images (see CLAUDE.md, "Images"). Files live in public/assets/img/content/<section>/:
# photos as <slug>-lg.webp (1600px) + <slug>-card.webp (800px), ASA NEXT illustrations as <slug>.svg.
# A photo from the private library (image=dict(library=<id>, ...)) stays in photo_library/; the build copies it to the
# same two paths in dist/, so only the library photos that items use are published.
IMG_DIR = 'assets/img/content'
IMG_SECTION = {'article': 'articles', 'news': 'briefing', 'next': 'next'}

def image_for(item, kind, L):
    """An item's image for the templates (paths relative to the site root), or None when the item has no
    image or images are switched off (SHOW_IMAGES in config.py). A missing file stops the build."""
    im = item.get('image')
    if not (config.SHOW_IMAGES and im):
        return None
    base = f"{IMG_DIR}/{IMG_SECTION[kind]}/{item['slug']}"
    illustration = im.get('kind') in ('illustration', 'cover')  # drawn images: no photo credit
    if im.get('kind') == 'cover':  # reference guide cover (src/guide_cover.py): SVG band, WebP cards
        lg, card = base + '.svg', base + '-card.webp'
    else:
        lg, card = (base + '.svg', base + '.svg') if illustration else (base + '-lg.webp', base + '-card.webp')
    if im.get('library'):
        for f, src in zip((lg, card), photos.library_files(im['library'])):
            if not os.path.exists(src):
                sys.exit(f"ERROR: {kind} '{item['slug']}' uses library photo {im['library']!r} but {os.path.relpath(src, ROOT)} is missing")
            out = os.path.join(DIST, f)
            if not os.path.exists(out):
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copyfile(src, out)
    else:
        for f in (lg, card):
            if not os.path.exists(os.path.join(ROOT, 'public', f)):
                sys.exit(f"ERROR: {kind} '{item['slug']}' has an image but public/{f} is missing")
    # focus: the image's focal point as CSS object-position ("x% y%"), so the subject stays in view when the
    # image is cropped (image band, cards, homepage hexagon). Optional; the centre is used when it is missing.
    focus = im.get('focus', '50% 50%')
    if not re.fullmatch(r'(100|[1-9]?\d)% (100|[1-9]?\d)%', focus):
        sys.exit(f"ERROR: {kind} '{item['slug']}' has an invalid image focus {focus!r} (expected e.g. \"70% 50%\")")
    w, h = image_size(os.path.join(DIST, lg) if os.path.exists(os.path.join(DIST, lg)) else os.path.join(ROOT, 'public', lg))
    return dict(lg=lg, card=card, alt=image_alt(item, kind, L), illustration=illustration, focus=focus, w=w, h=h,
                photographer=im.get('photographer'), site=im.get('site'), source=im.get('source'))

IMAGE_SIZES = {}

def image_size(path):
    """(width, height) of an image file, for the width/height attributes that let the browser reserve its box
    before it loads (a WebP is read from its header; an SVG from its width/height or viewBox)."""
    if path not in IMAGE_SIZES:
        if path.endswith('.svg'):
            head = open(path, encoding='utf-8').read(2000)
            m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', head)
            IMAGE_SIZES[path] = (round(float(m[1])), round(float(m[2]))) if m else (1600, 900)
        else:
            from PIL import Image
            with Image.open(path) as im:
                IMAGE_SIZES[path] = im.size
    return IMAGE_SIZES[path]

ALT_WARNED = set()

def image_alt(item, kind, L):
    """The image's alt text in the page's language: what the image shows, the same text wherever it appears
    (homepage hexagon, cards, image band). From the item's alt_en / alt_ar, else from the photo library's
    description. Missing: a warning naming the photo (the build goes on, with alt="")."""
    im = item['image']
    alt = (im.get('alt_' + L) or '').strip()
    if not alt and L == 'zh':  # Chinese: an article's alt is in articles_zh.ART_ZH; a Briefing item's in image['alt_zh'] (or alt_zh)
        alt = ((articles_zh.ART_ZH.get(item['slug'], {}).get('alt') if kind == 'article' else item.get('alt_zh')) or '').strip()
    if not alt and im.get('library'):
        p = next((x for x in photos.library() if x['id'] == im['library']), None)
        alt = ((p or {}).get('alt_' + L) or '').strip()
    if not alt and (kind, item['slug'], L) not in ALT_WARNED:
        ALT_WARNED.add((kind, item['slug'], L))
        name = im.get('library') or im.get('source') or f"{IMG_DIR}/{IMG_SECTION[kind]}/{item['slug']}"
        print(f"WARNING: {kind} '{item['slug']}': the image has no alt_{L} (photo: {name}); add a short description of what it shows")
    return alt

def news_by_date():
    # newest first; items with the same date keep their order in news.py
    return sorted(news.NEWS, key=lambda n: n['date'], reverse=True)

def news_items(L, from_path):
    """Briefing items, newest first. On Chinese pages only the items that have Chinese text."""
    i = LX[L]
    out = []
    for n in news_by_date():
        if L == 'zh' and n['slug'] not in ZH_NEWS:
            continue
        out.append(dict(slug=n['slug'], url=link('news-' + n['slug'], L, from_path),
                        cat=n['category'], cat_label=news.CATEGORIES[n['category']][i],
                        region=n['region'], region_label=news.REGIONS[n['region']][i],
                        title=n['title_' + L], short=n['short_' + L], summary=n['summary_' + L],
                        body=n['body_' + L], source_name=n.get('source_name_' + L) or n['source_name'], source_url=n['source_url'],
                        note=n.get('note'), related=n.get('related'), image=image_for(n, 'news', L),
                        date_iso=n['date'], date=fmt_date(n['date'], L)))
    return out

def next_items(L, from_path):
    # newest first; items with the same date keep their order in next.py
    i = 0 if L == 'en' else 1
    out = []
    for x in sorted(nextdata.NEXT, key=lambda x: x['date'], reverse=True):
        out.append(dict(slug=x['slug'], url=link('nx-' + x['slug'], L, from_path), section=x['section'],
                        section_label=nextdata.SECTIONS[x['section']][i], title=x['title_' + L],
                        summary=x['summary_' + L], body=x['body_' + L], byline=x['byline_' + L], image=image_for(x, 'next', L),
                        date_iso=x['date'], date=fmt_date(x['date'], L)))
    return out

BRIEF_COUNT = 8  # items in the homepage hexagon

def added_key(item, kind):
    """Sort key for "newest added to asaegypt.com". `added` is required (CLAUDE.md); if it is missing the
    build warns and falls back to `date`. `added_at` (HH:MM UTC) only orders items added on the same day;
    without it an item counts as added at the end of that day."""
    if not item.get('added'):
        print(f"WARNING: {kind} '{item['slug']}' has no 'added' date; using 'date' ({item['date']}) instead")
    return (item.get('added') or item['date']) + ' ' + item.get('added_at', '24:00')

ITEM_PREFIX = {'article': 'art-', 'news': 'news-', 'next': 'nx-'}

def recently_added(n=BRIEF_COUNT, kinds=('article', 'news', 'next'), L='en'):
    """The n items most recently added to the site, across Insights, Briefing and ASA NEXT (or only `kinds`):
    [(kind, slug)]. Newest first; ties keep the order of the data files (newer items sit higher in each list).
    L='zh': only the items that have Chinese text."""
    data = {'article': articles_meta.ARTICLES, 'news': news.NEWS, 'next': nextdata.NEXT}
    pool = [(added_key(x, kind), kind, x['slug']) for kind in ('article', 'news', 'next') if kind in kinds for x in data[kind]
            if has_lang(ITEM_PREFIX[kind] + x['slug'], L)]
    pool.sort(key=lambda p: p[0], reverse=True)  # stable: same key keeps file order
    return [(kind, slug) for _, kind, slug in pool[:n]]

BRIEF_MIN_ZH = 3  # /zh/: the rotating hexagon needs at least this many Chinese items, else the static mark stays

def brief_slots(L, from_path='/'):
    """The rotating items of the homepage hexagon: the BRIEF_COUNT items most recently added to the site
    (on /zh/, those that have Chinese text)."""
    H = C[L].HOME
    ns = {n['slug']: n for n in news_items(L, from_path)}
    xs = {x['slug']: x for x in next_items(L, from_path)} if L != 'zh' else {}
    items = []
    for kind, slug in recently_added(L=L):
        if kind == 'news':
            n = ns[slug]
            items.append(dict(kind=kind, chip=n['cat_label'], title=n['short'], summary=n['summary'], by=n['source_name'],
                              date_iso=n['date_iso'], date=n['date'], url=n['url'], image=n['image']))
        elif kind == 'article':
            a = featured(L, [slug], from_path)[0]
            items.append(dict(kind=kind, chip=f"{H['brief_insight']} · {a['tag']}", title=a['card_title'], summary=a['summary'],
                              by=a['author'], date_iso=a['date_iso'], date=a['date'], url=a['url'], image=a['image']))
        else:
            x = xs[slug]
            items.append(dict(kind=kind, chip=f"ASA NEXT · {x['section_label']}", title=x['title'], summary=x['summary'],
                              by=x['byline'], date_iso=x['date_iso'], date=x['date'], url=x['url'], image=x['image']))
    return items

def search_cfg(L, R, from_path):
    """Settings and strings for public/assets/js/search.js (passed in the search panel's data-cfg)."""
    other = 'ar' if L == 'en' else 'en'
    S = C[L].T['search']
    nav = C[L].T['nav']
    P = lambda k: link(k, L, from_path)
    return dict(lang=L, other=other, v=V, idx=f"{R}assets/search/{L}.json", idx2=f"{R}assets/search/{other}.json",
                page=P('search'), page2=link('search', other, from_path), months=MONTHS[L], s={k: v for k, v in S.items() if k not in ('title', 'desc', 'kicker', 'h1', 'lead', 'nojs', 'notfound')},
                links=[[nav['insights'], P('insights')], [nav['briefing'], P('briefing')], [nav['contact'], P('contact')]])

def lang_fallback(key):
    """Where 中文 leads from a page that has no Chinese version: the Chinese list of its section, else /zh/."""
    return 'insights' if key.startswith('art-') else 'briefing' if key.startswith('news-') else 'home'

def lang_options(key, L, from_path):
    """The language switcher: [(lang code, name, href, current, same page)] in a fixed order. A language without this page:
    lang_fallback() (an article: /zh/insights/, a Briefing item: /zh/briefing/, else /zh/)."""
    return [(HTML_LANG[x], LANG_NAME[x], link(key if has_lang(key, x) else lang_fallback(key), x, from_path), x == L, has_lang(key, x))
            for x in LANGS]

def render(tpl, key, L, title, desc, section=None, solid=False, schema='', **ctx):
    mod = C[L]
    path = path_for(key, L)
    depth = len([x for x in path.split('/') if x])
    R = ('../' * depth) if REL else '/'
    # sharing card, structured data and the other search / sharing tags of <head> (seo.py)
    HEAD = seo.head(sys.modules[__name__], key, L, title, desc, dict(ctx, schema=schema))
    html = env.get_template(tpl).render(
        L=L, HL=HTML_LANG[L], ZH=L == 'zh', SITE=SITE, V=V, T=mod.T, C=mod, SERVICES=mod.SERVICES, I=icon, P=lambda k: link(k, L, path), R=R,
        MARK=MARK, MARK_BG=MARK_BG, IMAGES=config.SHOW_IMAGES, title=title, desc=desc, path=path,
        SEARCH=None if L == 'zh' else search_cfg(L, R, path),  # no search on Chinese pages yet (the index is EN / AR)
        alt_en=path_for(key, 'en'), alt_ar=path_for(key, 'ar'), alt_zh=path_for(key, 'zh') if key in ZH_KEYS else None,
        LANG_OPTS=lang_options(key, L, path), LANG_SHORT=LANG_SHORT[L],
        section=section, solid=solid, HEAD=HEAD, schema=Markup(HEAD['ld']), **ctx)
    if L == 'zh':
        html = zh_phrases(html)
    out = os.path.join(DIST, path.lstrip('/'), 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(html)
    return path

# Chinese headings: a line may break between any two characters, so a heading can split a phrase ("最 / 常遇到").
# Each phrase of a heading (up to and including , 、 : ; and the like) becomes an inline-block (.zs), so lines break
# between phrases; a phrase wider than the line still wraps inside. Layout only: the text is unchanged.
ZH_HEADING = re.compile(r'(<h[1-4]\b[^>]*>|<p class="hero-sub">|<p class="brief-h">)(.*?)(</h[1-4]>|</p>)', re.S)
ZH_PHRASE = re.compile(r'[^，、：；。！？]+[，、：；。！？]*|[，、：；。！？]+')

def zh_phrases(html):
    def text(t):
        parts = ZH_PHRASE.findall(t)
        if len(parts) < 2 or not re.search(r'[\u4e00-\u9fff]', t):
            return t
        return ''.join(f'<span class="zs">{p}</span>' for p in parts)
    def heading(m):
        return m.group(1) + ''.join(p if p.startswith('<') else text(p) for p in re.split(r'(<[^>]+>)', m.group(2))) + m.group(3)
    return ZH_HEADING.sub(heading, html)

def build(pages=None):
    built = []
    for L in ('en', 'ar'):
        H = C[L].HOME
        built.append(render('home.html', 'home', L, H['title'], H['desc'],
                            FEATURED=featured(L, latest(3), path_for('home', L)),
                            BRIEF=brief_slots(L, path_for('home', L)), BRIEF_MARK=BRIEF_MARK))
        # further pages are registered in pages.py when available
        try:
            import pages
            importlib.reload(pages)
            built += pages.build_all(L, render, featured, path_for, C, ROUTES)
        except ImportError:
            pass
        import briefing
        importlib.reload(briefing)
        built += briefing.build(L, render, featured, news_items, path_for)
        import asanext
        importlib.reload(asanext)
        built += asanext.build(L, render, next_items, path_for, featured)
        if config.HEXAGON_PUBLIC:
            import hexagon
            importlib.reload(hexagon)
            built += hexagon.build(L, render, path_for)
        import search
        importlib.reload(search)
        built += search.build(L, render, C)
        import signature_banner
        importlib.reload(signature_banner)
        built += signature_banner.build_page(L, render, sys.modules[__name__])
    # Simplified Chinese: the home page, the fixed pages, the services, the China page, and the Insights and Briefing
    # items that have Chinese text (no search yet). The home hexagon rotates once there are BRIEF_MIN_ZH Chinese items.
    H = C['zh'].HOME
    brief = brief_slots('zh', path_for('home', 'zh'))
    brief = brief if len(brief) >= BRIEF_MIN_ZH else []
    built.append(render('home_zh.html', 'home', 'zh', H['title'], H['desc'], TAX_CHANGES=config.ZH_TAX_CHANGES_PUBLIC,
                        BRIEF=brief, BRIEF_MARK=BRIEF_MARK))
    built += pages.build_all('zh', render, featured, path_for, C, ROUTES)
    built += briefing.build('zh', render, featured, news_items, path_for)
    if config.HEXAGON_PUBLIC:
        built += hexagon.build('zh', render, path_for)
    import search
    for L, (n_pages, n_passages, size) in search.index_site(sys.modules[__name__]).items():  # after every page is written
        print(f"search index {L}: {n_pages} pages, {n_passages} passages, {size // 1024} KB")
    return built

# Retired pages: old URL (en) -> route key of the page that now covers it. Each old URL (and its /ar/ twin)
# gets a small noindex page that forwards visitors, so links already shared keep working. Not in the sitemap.
REDIRECTS = {'/services/ifrs-9-ecl/': 'svc-ecl'}  # the former IFRS 9 / ECL page: now ASA ECL Solutions
if not config.HEXAGON_PUBLIC:
    REDIRECTS['/hexagon/'] = 'about'  # ASA Hexagon hidden until the trademark is registered (config.py)
# files used only by the ASA Hexagon page: left out of dist/ while the page is hidden (they stay in public/)
HEXAGON_FILES = ['assets/js/hexagon.js', 'assets/img/og-hexagon-en.png', 'assets/img/og-hexagon-ar.png']

def build_redirects():
    for old, key in REDIRECTS.items():
        for L in ('en', 'ar'):  # retired URLs had no Chinese version
            to = path_for(key, L)
            html = (f'<!doctype html><html lang="{L}"><head><meta charset="utf-8"><title>ASA</title>'
                    f'<meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{to}">'
                    f'<meta http-equiv="refresh" content="0; url={to}"></head>'
                    f'<body><p><a href="{to}">{SITE}{to}</a></p></body></html>')
            out = os.path.join(DIST, (old if L == 'en' else '/ar' + old).lstrip('/'), 'index.html')
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'w', encoding='utf-8').write(html)
    if not config.HEXAGON_PUBLIC:
        for f in HEXAGON_FILES:
            if os.path.exists(os.path.join(DIST, f)):
                os.remove(os.path.join(DIST, f))

def build_404():
    html = env.get_template('404.html').render(L='en', SITE=SITE, V=V, T=content_en.T, C=content_en, SERVICES=content_en.SERVICES, I=icon,
        P=lambda k: path_for(k, 'en'), R='/', MARK=MARK, MARK_BG=MARK_BG, title='Page not found | ASA', desc='', path='/404.html',
        SEARCH=search_cfg('en', '/', '/404.html'), S_AR=content_ar.T['search'], noindex=True, HL='en', ZH=False,
        alt_en='/', alt_ar='/ar/', alt_zh='/zh/', LANG_OPTS=lang_options('home', 'en', '/404.html'), LANG_SHORT=LANG_SHORT['en'],
        section=None, solid=False, schema='',
        HEAD=dict(og_title='Page not found | ASA', og_image=SITE + seo.og_image(sys.modules[__name__], 'home', 'en', {}),
                  og_type='website', og_image_type='image/png', locale='en_US', locale_alt=['ar_EG', 'zh_CN'], site_name=seo.FIRM['en']))
    open(os.path.join(DIST, '404.html'), 'w', encoding='utf-8').write(html)

if __name__ == '__main__':
    b = build()
    build_404()
    build_redirects()
    print(len(b), 'pages')
    import signature_banner
    signature_banner.build_banners(DIST, sys.modules[__name__])  # email signature banner; never fails the build
