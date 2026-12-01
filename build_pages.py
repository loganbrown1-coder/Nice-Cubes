#!/usr/bin/env python3
"""Builds the per-page files from index.html.

index.html is the source of truth. Each page (Buy, Events, Become a Member) also needs its own
file so its address (e.g. drinknicecubes.com/events/) works when pasted into Instagram, WhatsApp
or search, and so each page gets its own title and social preview.

Run after ANY edit to index.html:   python3 build_pages.py
"""
import datetime as dt
import html
import json
import pathlib
import re
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
SITE = 'https://drinknicecubes.com'

# The one place to change the founding membership intake. index.html carries this number inside
# <span class="member-cap">...</span>, and the line below keeps it in sync on every build, however
# many times you run it, so the number in index.html is only ever a display value, never the
# source of truth.
MEMBER_CAP = 100

# The scrolling announcement bar. One copy is the real, readable message; the rest are identical
# but marked aria-hidden, repeated enough times that the strip never shows a gap of bare
# background, even on a very wide monitor. Regenerated fresh on every build, so index.html's copy
# between the markers is only ever a display value, same as MEMBER_CAP above.
ANNOUNCE_REPEATS = 12

PAGES = {
    'home': dict(
        path='/', folder=None,
        title='Nice Cubes | Ice is an ingredient.',
        description='Nice Cubes treats ice as an ingredient, not an afterthought. Four flavours are launching together. Join the waitlist for early access and a launch discount.',
        image='/images/og-home.jpg?v=2',
    ),
    'buy': dict(
        path='/buy/', folder='buy',
        title='Buy Nice Cubes | Coming soon',
        description="Your cubes are still freezing. Nice Cubes isn't for sale just yet, but join the waitlist and we'll email you the moment Chilli & Lime is ready to order.",
        image='/images/og-home.jpg?v=2',
    ),
    'events': dict(
        path='/events/', folder='events',
        title='Events | Nice Cubes',
        description='Nice Cubes suppers and events in London, and photos from past events.',  # replaced by the next event, if any
        image='/images/og-events.jpg?v=2',
    ),
    'apply': dict(
        path='/become-a-member/', folder='become-a-member',
        title='Become a member | Nice Cubes',
        description='Nice Cubes membership is reviewed and limited. Member only suppers, new flavours before anyone else, and a vote on what we freeze next.',
        image='/images/og-home.jpg?v=2',
    ),
    'privacy': dict(
        path='/privacy/', folder='privacy',
        title='Privacy policy | Nice Cubes',
        description='What personal information Nice Cubes collects, why, and your rights.',
        image='/images/og-home.jpg?v=2',
    ),
}


def meta_block(p):
    e = lambda s: html.escape(s, quote=True)
    url = SITE + p['path']
    return (
        '<!-- meta:start -->\n'
        f'<title>{e(p["title"])}</title>\n'
        f'<meta name="description" content="{e(p["description"])}">\n'
        f'<link rel="canonical" href="{url}">\n'
        '<meta property="og:type" content="website">\n'
        '<meta property="og:site_name" content="Nice Cubes">\n'
        f'<meta property="og:title" content="{e(p["title"])}">\n'
        f'<meta property="og:description" content="{e(p["description"])}">\n'
        f'<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{SITE}{p["image"]}">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<!-- meta:end -->'
    )


def announce_block():
    item = (
        f'Become a member <span class="announce__dot">&middot;</span> '
        f'Only <span class="member-cap">{MEMBER_CAP}</span> founding spots '
        f'<span class="announce__dot">&middot;</span> Apply now <span class="announce__dot">&middot;</span>'
    )
    copies = [f'<span class="announce__item">{item}</span>']
    copies += [f'<span class="announce__item" aria-hidden="true">{item}</span>'] * (ANNOUNCE_REPEATS - 1)
    return '<!-- announce:start -->\n' + '\n'.join(copies) + '\n<!-- announce:end -->'


# ---------------------------------------------------------------------------------------------
# Events. events.json is the one place events live: add an entry and run this script. Anything
# that has already ended is shown under "Past events" with its photos (every image in
# images/events/<event id>/, in filename order); anything still to come is shown in full under
# "Coming up". Times are London time. (script.js also checks the end time in the visitor's browser,
# so a ticket button never stays live after an event has finished, even before the next build.)
# ---------------------------------------------------------------------------------------------
LONDON = ZoneInfo('Europe/London')
PHOTO_EXTS = {'.webp', '.jpg', '.jpeg', '.png', '.avif'}


def esc(text):
    return html.escape(text, quote=True)


def ordinal(n):
    return 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')


def long_date(d):
    return f'{d:%A} {d.day}{ordinal(d.day)} {d:%B %Y}'


def short_date(d):
    return f'{d:%a} {d.day} {d:%b %Y}'


def clock(d):
    return f"{d.hour % 12 or 12}:{d:%M}{'am' if d.hour < 12 else 'pm'}"


def parse_event(raw):
    ev = dict(raw)
    if raw.get('start'):
        ev['start_dt'] = dt.datetime.fromisoformat(raw['start']).replace(tzinfo=LONDON)
        ev['end_dt'] = dt.datetime.fromisoformat(raw.get('end') or raw['start']).replace(tzinfo=LONDON)
    else:
        ev['start_dt'] = ev['end_dt'] = None
    return ev


def image_size(path):
    """(width, height) of a WebP, JPEG or PNG, read from the file header. None if unknown."""
    b = path.read_bytes()
    try:
        if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
            kind = b[12:16]
            if kind == b'VP8 ':
                return int.from_bytes(b[26:28], 'little') & 0x3FFF, int.from_bytes(b[28:30], 'little') & 0x3FFF
            if kind == b'VP8L':
                bits = int.from_bytes(b[21:25], 'little')
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if kind == b'VP8X':
                return int.from_bytes(b[24:27], 'little') + 1, int.from_bytes(b[27:30], 'little') + 1
        if b[:8] == b'\x89PNG\r\n\x1a\n':
            return int.from_bytes(b[16:20], 'big'), int.from_bytes(b[20:24], 'big')
        if b[:2] == b'\xff\xd8':
            i = 2
            while i < len(b) - 9:
                if b[i] != 0xFF:
                    i += 1
                    continue
                marker = b[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    return int.from_bytes(b[i + 7:i + 9], 'big'), int.from_bytes(b[i + 5:i + 7], 'big')
                i += 2 + int.from_bytes(b[i + 2:i + 4], 'big')
    except (IndexError, ValueError):
        pass
    return None


def event_photos(ev):
    folder = ROOT / 'images' / 'events' / ev['id']
    if not folder.is_dir():
        return []
    files = sorted(f for f in folder.iterdir() if f.suffix.lower() in PHOTO_EXTS and not f.name.startswith(('_', '.')))
    alts = ev.get('photo_alts', {})
    return [
        (f"/images/events/{ev['id']}/{f.name}", alts.get(f.name) or f"{ev['title']}, photo {i}", image_size(f))
        for i, f in enumerate(files, 1)
    ]


def badge_attrs(ev):
    return (' data-sold-out' if ev.get('sold_out') else '') + (' data-members-only' if ev.get('members_only') else '')


def upcoming_html(ev):
    d, e = ev['start_dt'], ev['end_dt']
    when = f'{clock(d)} to {clock(e)}' if d else ''
    if ev.get('venue'):
        place = f"{esc(ev['venue'])}, {esc(ev['address'])}".replace(' E5 0QJ', ' E5&nbsp;0QJ')
    else:
        place = 'To be announced'
    date_text = long_date(d) if d else 'To be announced'
    time_row = f'          <li><span class="event__meta-label">Time</span>{when}</li>\n' if d else ''
    card_when = f'{short_date(d)} &middot; {when}' if d else 'Date to be announced'
    card_place = place if ev.get('venue') else 'Location to be announced'
    data_end = f' data-end="{e.isoformat()}"' if e else ''
    tickets = ev.get('tickets_url')
    title = ev['title'].rstrip('.')
    banner = ''
    if ev.get('banner'):
        banner = (
            '    <div class="event__banner-wrap">\n'
            f'      <img class="event__banner" src="{esc(ev["banner"])}" alt="{esc(ev.get("banner_alt", ev["title"]))}" loading="lazy" decoding="async">\n'
            '      <span class="event__stamp" aria-hidden="true">Sold out</span>\n'
            '    </div>\n\n'
        )
    paras = ''.join(f'        <p class="lede">{esc(t)}</p>\n' for t in ev.get('description', []))
    cue = f'        <p class="event__cue">{esc(ev["cue"])}</p>\n' if ev.get('cue') else ''
    tagline = f'        <p class="event__tagline">{esc(ev["tagline"])}</p>\n' if ev.get('tagline') else ''
    label = esc(ev.get('label', 'Event'))
    if tickets:
        body_btn = f'<a class="btn btn--accent btn--lg" href="{esc(tickets)}" target="_blank" rel="noopener">Get Tickets</a>'
        card_btn = f'<a class="btn btn--accent btn--block" href="{esc(tickets)}" target="_blank" rel="noopener">Buy Tickets</a>'
        note = '\n          <div class="event__card-note">Tickets &amp; booking handled securely by Ticket&nbsp;Tailor.</div>'
        view_btn = f'<a class="btn btn--outline" href="{esc(tickets)}" target="_blank" rel="noopener">View the event page</a>'
        view_btn_light = f'<a class="btn btn--outline-light btn--block" href="{esc(tickets)}" target="_blank" rel="noopener">View the event page</a>'
    else:
        join_text = 'Join the list for tickets' if d else 'Join the list to hear first'
        body_btn = f'<a class="btn btn--accent btn--lg" href="/#join">{join_text}</a>'
        card_btn = f'<a class="btn btn--accent btn--block" href="/#join">{join_text}</a>'
        note_text = 'Tickets are not on sale yet. Join the list and we will tell you first.' if d else 'More details coming soon. Join the list and we will tell you first.'
        note = f'\n          <div class="event__card-note">{note_text}</div>'
        view_btn = view_btn_light = ''
    return f"""<article class="event" id="{esc(ev['id'])}"{data_end}{badge_attrs(ev)}>
{banner}    <div class="event__layout">
      <div class="event__body">
        <p class="eyebrow">{label} <span class="event__members-badge">Members only</span></p>
        <h3 class="display display--event">{esc(title)}.</h3>
{tagline}
        <ul class="event__meta">
          <li><span class="event__meta-label">Date</span>{date_text}</li>
{time_row}          <li><span class="event__meta-label">Location</span>{place}</li>
        </ul>

{paras}{cue}
        <div class="event__tickets">
          {body_btn}
        </div>

        <div class="event__soldout" role="status">
          <p class="event__soldout-title">Sold out. Nice one.</p>
          <p class="event__soldout-copy">Every seat is taken and we&rsquo;re having a bit of a meltdown. Join the list and you&rsquo;ll be first to hear about the next one.</p>
          <div class="event__actions">
            <a class="btn btn--dark" href="/#join">Join the list</a>
            {view_btn}
          </div>
        </div>

        <div class="event__ended">
          <p class="event__soldout-title">That one&rsquo;s done.</p>
          <p class="event__soldout-copy">This event has finished. Join the list and you&rsquo;ll be first to hear about the next one.</p>
          <div class="event__actions"><a class="btn btn--dark" href="/#join">Join the list</a></div>
        </div>
      </div>

      <aside class="event__card">
        <div class="event__card-title">{esc(title)}</div>
        <div class="event__card-row">{card_when}</div>
        <div class="event__card-row">{card_place}</div>
        <div class="event__tickets">
          {card_btn}{note}
        </div>
        <div class="event__card-soldout">
          <span class="event__badge">Sold out</span>
          <a class="btn btn--accent btn--block" href="/#join">Join the list for the next one</a>
          {view_btn_light}
        </div>
        <div class="event__card-ended">
          <span class="event__badge">Finished</span>
          <a class="btn btn--accent btn--block" href="/#join">Join the list for the next one</a>
        </div>
      </aside>
    </div>
  </article>"""


def recap_html(ev):
    d = ev['start_dt']
    photos = event_photos(ev)
    title = ev['title'].rstrip('.')
    label = esc(ev.get('label', 'Past event'))
    paras = ''.join(f'      <p class="lede">{esc(t)}</p>\n' for t in ev.get('recap', ev.get('description', [])))
    video = ev.get('video')
    if photos or video:
        def size_attrs(size):
            return f' width="{size[0]}" height="{size[1]}"' if size else ''
        video_item = ''
        if video:
            vt = esc(video.get('title', ev['title']))
            video_item = (
                '        <li class="gallery__item gallery__item--video"><div class="video-card">'
                f'<video class="video-card__video" controls playsinline preload="none" poster="{esc(video["poster"])}" '
                f'aria-label="{vt}"><source src="{esc(video["src"])}" type="video/mp4"></video>'
                f'<button class="video-card__play" type="button" aria-label="Play video: {vt}">'
                '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5l11 7-11 7z" fill="currentColor"/></svg>'
                '</button></div></li>\n'
            )
        items = video_item + ''.join(
            f'        <li class="gallery__item"><button class="gallery__btn" type="button" data-full="{esc(src)}" data-alt="{esc(alt)}" '
            f'aria-label="View photo {i} of {len(photos)} larger"><img src="{esc(src)}" alt="{esc(alt)}"{size_attrs(size)} loading="lazy" decoding="async"></button></li>\n'
            for i, (src, alt, size) in enumerate(photos, 1)
        )
        media = f'      <ul class="gallery">\n{items}      </ul>'
        if ev.get('banner'):
            media = (f'      <img class="recap__cover recap__cover--above" src="{esc(ev["banner"])}" '
                     f'alt="{esc(ev.get("banner_alt", ev["title"]))}" loading="lazy" decoding="async">\n') + media
    elif ev.get('banner'):
        media = f'      <img class="recap__cover" src="{esc(ev["banner"])}" alt="{esc(ev.get("banner_alt", ev["title"]))}" loading="lazy" decoding="async">'
    else:
        media = ''
    return f"""<article class="recap" id="{esc(ev['id'])}"{' data-members-only' if ev.get('members_only') else ''}>
    <div class="recap__text">
      <p class="eyebrow">{label} <span class="event__members-badge">Members only</span></p>
      <h3 class="recap__title">{esc(title)}</h3>
      <p class="recap__meta">{long_date(d)} &middot; {esc(ev['venue'])}, {esc(ev['address'])}</p>
{paras}    </div>
    <div class="recap__media">
{media}
    </div>
  </article>"""


def last_event_block(past):
    """Home page strip: a few of the latest past event's photos (its home_photos), linking to Events."""
    for ev in past:
        wanted = ev.get('home_photos')
        if not wanted:
            continue
        by_name = {src.rsplit('/', 1)[1]: (src, alt, size) for src, alt, size in event_photos(ev)}
        shots = [by_name[n] for n in wanted if n in by_name]
        if not shots:
            continue
        items = ''
        for src, alt, size in shots:
            ar = f'{size[0] / size[1]:.3f}' if size else '1.333'
            dims = f' width="{size[0]}" height="{size[1]}"' if size else ''
            items += f'        <li class="last-event__item" style="--ar:{ar}"><img src="{esc(src)}" alt="{esc(alt)}"{dims} loading="lazy" decoding="async"></li>\n'
        title = ev['title'].rstrip('.')
        return f"""<!-- last-event:start -->
  <section class="last-event" aria-labelledby="last-event-title">
    <div class="last-event__inner">
      <div class="last-event__head">
        <div>
          <p class="eyebrow">Our last event</p>
          <h2 class="h2" id="last-event-title">{esc(title)}.</h2>
        </div>
        <a class="btn btn--outline" href="/events/#{esc(ev['id'])}">See the photos</a>
      </div>
      <ul class="last-event__strip" tabindex="0" aria-label="Photos from {esc(title)}">
{items}      </ul>
    </div>
  </section>
  <!-- last-event:end -->"""
    return '<!-- last-event:start -->\n  <!-- last-event:end -->'


def defer_video_posters(block):
    """Pages other than /events/ keep the backdrop video posters out of their first load; script.js
    puts them back (data-poster -> poster) the moment the Events page is opened."""
    return re.sub(r'(<video\b[^>]*?)\sposter="', r'\1 data-poster="', block)


def events_block(now=None):
    data = json.loads((ROOT / 'events.json').read_text(encoding='utf-8'))
    now = now or dt.datetime.now(LONDON)
    events = [parse_event(e) for e in data['events']]
    upcoming = sorted((e for e in events if e['end_dt'] is None or e['end_dt'] >= now),
                      key=lambda e: (e['start_dt'] is None, e['start_dt'] or now))
    past = sorted((e for e in events if e['end_dt'] is not None and e['end_dt'] < now),
                  key=lambda e: e['start_dt'], reverse=True)

    backdrop = data.get('backdrop', [])
    videos = ''.join(
        f'      <video class="events-hero__video" data-bg-video{" data-has-audio" if v.get("sound") else ""} muted loop playsinline preload="none" '
        f'disablepictureinpicture disableremoteplayback tabindex="-1" poster="{esc(v["poster"])}"'
        f'{" style=" + chr(34) + "object-position: " + esc(v["position"]) + chr(34) if v.get("position") else ""}>'
        f'<source src="{esc(v["video"])}" type="video/mp4"></video>\n'
        for v in backdrop
    )
    sound_button = ''
    if any(v.get('sound') for v in backdrop):
        sound_button = (
            '    <button class="events-hero__toggle events-hero__toggle--sound" type="button" aria-pressed="false" aria-label="Turn sound on">\n'
            '      <svg class="events-hero__icon events-hero__icon--sound-off" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 9v6h4l5 4V5L8 9H4zM16.5 9.5l5 5M21.5 9.5l-5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
            '      <svg class="events-hero__icon events-hero__icon--sound-on" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 9v6h4l5 4V5L8 9H4zM16 9a4 4 0 010 6M18.5 6.5a8 8 0 010 11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
            '    </button>\n'
        )
    video_layers = (f'    <div class="events-hero__videos" aria-hidden="true">\n{videos}    </div>\n'
                    '    <div class="events-hero__scrim"></div>\n'
                    + sound_button +
                    '    <button class="events-hero__toggle" type="button" aria-pressed="false" aria-label="Pause background video">\n'
                    '      <svg class="events-hero__icon events-hero__icon--pause" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14M16 5v14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>\n'
                    '      <svg class="events-hero__icon events-hero__icon--play" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5l11 7-11 7z" fill="currentColor"/></svg>\n'
                    '    </button>\n') if backdrop else ''
    out = ['<!-- events:start -->',
           f'  <header class="events-hero{" events-hero--video" if backdrop else ""}">',
           video_layers + '    <div class="events-hero__inner">',
           '      <p class="eyebrow">Nice Cubes events</p>',
           '      <h1 class="display display--event">Events.</h1>',
           f'      <p class="lede">{esc(data.get("intro", ""))}</p>',
           '    </div>', '  </header>', '',
           '  <div class="events__inner">', '',
           '    <section class="events__upcoming" aria-labelledby="upcoming-title">',
           '      <h2 class="h2 events__title" id="upcoming-title">Coming up</h2>']
    if upcoming:
        out += ['  ' + upcoming_html(e) for e in upcoming]
    else:
        out.append("""      <div class="events-empty">
        <p class="event__soldout-title">Nothing booked yet.</p>
        <p class="event__soldout-copy">The next one is being planned. Join the list and you&rsquo;ll be first to hear, or apply for membership to get the first invite.</p>
        <div class="event__actions">
          <a class="btn btn--dark" href="/#join">Join the list</a>
          <a class="btn btn--outline" href="/become-a-member/">Become a member</a>
        </div>
      </div>""")
    out.append('    </section>')
    if past:
        out += ['', '    <section class="past-events" aria-labelledby="past-title">',
                '      <h2 class="h2 events__title" id="past-title">Past events</h2>']
        out += ['  ' + recap_html(e) for e in past]
        out.append('    </section>')
    out.append('  </div>')
    out.append('<!-- events:end -->')
    return '\n'.join(out), upcoming, last_event_block(past)


META_RE = re.compile(r'<!-- meta:start -->.*?<!-- meta:end -->', re.S)
CAP_RE = re.compile(r'(<span class="member-cap">)\d+(</span>)')
ANNOUNCE_RE = re.compile(r'<!-- announce:start -->.*?<!-- announce:end -->', re.S)
EVENTS_RE = re.compile(r'<!-- events:start -->.*?<!-- events:end -->', re.S)
LAST_EVENT_RE = re.compile(r'<!-- last-event:start -->.*?<!-- last-event:end -->', re.S)

source = (ROOT / 'index.html').read_text(encoding='utf-8')
assert META_RE.search(source), 'index.html is missing its meta:start / meta:end markers'
assert CAP_RE.search(source), 'index.html is missing its <span class="member-cap">...</span>'
assert ANNOUNCE_RE.search(source), 'index.html is missing its announce:start / announce:end markers'
assert EVENTS_RE.search(source), 'index.html is missing its events:start / events:end markers'
assert LAST_EVENT_RE.search(source), 'index.html is missing its last-event:start / last-event:end markers'

# 1. index.html keeps the home meta, and always shows the current MEMBER_CAP and announcement bar
home = META_RE.sub(lambda m: meta_block(PAGES['home']), source, count=1)
home = ANNOUNCE_RE.sub(lambda m: announce_block(), home, count=1)
events_html, upcoming_events, last_event_html = events_block()
home = EVENTS_RE.sub(lambda m: defer_video_posters(events_html), home, count=1)
home = LAST_EVENT_RE.sub(lambda m: last_event_html, home, count=1)
if upcoming_events:
    nxt = upcoming_events[0]
    when = f"{short_date(nxt['start_dt'])}, {nxt['venue']}, {nxt['address']}" if nxt['start_dt'] else 'details coming soon'
    PAGES['events']['description'] = (
        f"Next up: {nxt['title']}, {when}. "
        'Nice Cubes suppers and events in London, and photos from past events.'
    )
home = CAP_RE.sub(rf'\g<1>{MEMBER_CAP}\g<2>', home)
(ROOT / 'index.html').write_text(home, encoding='utf-8')

# 2. one folder per page: same site, that page's own meta, and that page shown first
for key in ('buy', 'events', 'apply', 'privacy'):
    p = PAGES[key]
    page = META_RE.sub(lambda m: meta_block(p), home, count=1)
    if key == 'events':
        page = EVENTS_RE.sub(lambda m: events_html, page, count=1)
    page, n = re.subn(r'<div id="page-home">', '<div id="page-home" hidden>', page, count=1)
    assert n == 1
    page, n = re.subn(r'(<section[^>]*id="page-%s"[^>]*?) hidden>' % key, r'\1>', page, count=1)
    assert n == 1, f'could not un-hide page-{key}'
    out = ROOT / p['folder']
    out.mkdir(exist_ok=True)
    (out / 'index.html').write_text(page, encoding='utf-8')

# 3. sitemap for search engines
urls = ''.join(f'  <url><loc>{SITE}{p["path"]}</loc></url>\n' for p in PAGES.values())
(ROOT / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n',
    encoding='utf-8')
(ROOT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n', encoding='utf-8')

print('built:', ', '.join(['index.html'] + [PAGES[k]['folder'] + '/index.html' for k in ('buy', 'events', 'apply', 'privacy')]))
