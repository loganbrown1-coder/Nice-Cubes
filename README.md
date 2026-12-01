# Nice Cubes website

Live at https://drinknicecubes.com (GitHub Pages, deployed from `main`).

## Editing the site

`index.html` is the source of truth for every page (the Events page is the exception: its list comes from
`events.json`, see below). The Buy, Events and Become a Member pages each
also live in their own folder (`buy/`, `events/`, `become-a-member/`, `privacy/`) so their addresses work when
pasted into Instagram, WhatsApp or search.

After ANY change to `index.html`, run:

    python3 build_pages.py

That regenerates the three folders, the page titles and social previews, and `sitemap.xml`. Do not edit
the files inside those folders by hand: they are overwritten.

## Events

Every event lives in `events.json`. To add one, copy an entry, change the details, and run
`python3 build_pages.py`. Rules:

- Times are London time (`"start": "2026-12-05T18:30"`). An event whose `end` has passed moves to
  **Past events** automatically on the next build; until then, the visitor's browser also hides its ticket
  buttons as soon as it has finished.
- Set `"sold_out": true` for the sold out stamp, `"members_only": true` for the Members only badge, and
  leave `"tickets_url"` empty if tickets are not on sale yet (it shows "Join the list for tickets").
- Photos: put the images in `images/events/<event id>/` (WebP or JPEG, about 1600px wide, ideally under 300KB
  each). They appear in filename order (`01.webp`, `02.webp`...) as a grid that opens in a photo viewer.
  Optional captions for screen readers go in `"photo_alts": {"01.webp": "Guests at the long table"}`.
- With no upcoming events the page shows a "Nothing booked yet" panel with the join list and membership buttons.
- The page title and social preview text are generic ("Events | Nice Cubes"); the description names the next
  upcoming event automatically.

## Other files

- `style.css`, `script.js`: styles and behaviour (menu routing, forms, easter eggs).
- `404.html`: the "This page has melted" page.
- `images/`: photos, illustrations, favicon and social preview images.
- `fonts/`: Hanken Grotesk, hosted here (no calls to Google). Licence in `fonts/OFL.txt`.
- `CNAME`: tells GitHub Pages to serve the site on drinknicecubes.com.

## Klaviyo

All three forms (waitlist, footer, Become a Member) post to one Klaviyo list. The public API key and list
ID are at the top of the forms section in `script.js`.

## Privacy and contact

- The privacy policy is the `page-privacy` section in `index.html`. It says the site sets no cookies and
  stores nothing on visitors' devices. If analytics, cookies or new tools are added, update the policy first.
- Contact is currently by Instagram message (`https://ig.me/m/drinknicecubes`). When a contact email exists, add
  it to the footer and the privacy page.
- Forms have a hidden trap field and a human-speed check; failed signups show a message with an Instagram
  contact link.
