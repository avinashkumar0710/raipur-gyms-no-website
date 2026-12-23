import argparse
import csv
import html
import json
import os
import re
import shutil
from urllib.parse import quote_plus

CSV_PATH = "raipur_gyms_no_website_with_contact.csv"
DETAILS_PATH = "gym_details.json"
STYLE_PATH = "style.css"
APP_PATH = "app.js"
DEFAULT_OUT_DIR = "sites"
SITE_BASE_URL = "https://avinashkumar0710.github.io/raipur-gyms-no-website"


def slugify(name):
    s = name.lower().strip()
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-')


def esc(value):
    return html.escape(str(value or ''), quote=True)


def tel_href(phone):
    return 'tel:' + re.sub(r'[^0-9+]', '', str(phone or ''))


def maps_search_url(name, address):
    q = quote_plus(f"{name}, {address}, Raipur")
    return f"https://www.google.com/maps/search/?api=1&query={q}"


def maps_embed_url(name, address):
    q = quote_plus(f"{name}, {address}, Raipur")
    return f"https://www.google.com/maps?q={q}&output=embed"


DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def open_days_text(hours):
    if not hours:
        return "Not listed"
    open_days = set()
    for days, time in hours:
        if str(time).strip().lower() == "closed":
            continue
        label = str(days).strip()
        if label.lower() in ("daily", "mon–sun", "mon-sun", "all days", "every day"):
            return "daily"
        for part in label.split(","):
            part = part.strip()
            m = re.match(r"^([A-Za-z]{3})[A-Za-z]*\s*[–-]\s*([A-Za-z]{3})", part)
            if m:
                a, b = m.group(1).title(), m.group(2).title()
                if a in DAY_ORDER and b in DAY_ORDER:
                    i, j = DAY_ORDER.index(a), DAY_ORDER.index(b)
                    span = DAY_ORDER[i:j + 1] if i <= j else DAY_ORDER[i:] + DAY_ORDER[:j + 1]
                    open_days.update(span)
                continue
            first = part.split()[0][:3].title() if part else ""
            if first in DAY_ORDER:
                open_days.add(first)
    if not open_days:
        return "Varies by day"
    return f"{len(open_days)} days"


def badge_text(note, hours):
    if note and "permanently" in note.lower():
        return "Permanently closed"
    if note and "temporarily" in note.lower():
        return "Temporarily closed"
    if hours:
        return "Open " + open_days_text(hours)
    return "Raipur gym"


def gym_record(gym, details):
    name = gym['Gym Name']
    address = gym['Address']
    slug = gym['_slug']
    d = details.get(slug, {})
    hours = d.get("hours", [])
    note = d.get("note", "")
    phone = (gym.get('Contact Number') or '').strip() or d.get("phone", "")
    return {
        "slug": slug,
        "name": name,
        "rating": gym['Rating (Google Maps)'],
        "reviews": gym['Reviews'],
        "address": address,
        "status": gym['Website Status'],
        "area": d.get("area", "Raipur"),
        "about": d.get("about") or f"{name} is a gym in Raipur. Address: {address}.",
        "highlights": d.get("highlights", []),
        "hours": hours,
        "phone": phone,
        "price": d.get("price", ""),
        "website": d.get("website", ""),
        "instagram": d.get("instagram", ""),
        "facebook": d.get("facebook", ""),
        "note": note,
        "badge": badge_text(note, hours),
        "mapsUrl": maps_search_url(name, address),
        "embedUrl": maps_embed_url(name, address),
    }


def render_gym_main(rec):
    phone = rec["phone"] or ""
    hours = rec["hours"] or []
    highlights = rec["highlights"] or []
    note = rec["note"] or ""
    maps_url = rec["mapsUrl"]
    embed_url = rec["embedUrl"]

    if phone:
        call_hero = f'<a class="btn btn-primary" href="{esc(tel_href(phone))}">Call {esc(phone)}</a>'
        call_contact = f'<a class="btn btn-primary" href="{esc(tel_href(phone))}">Call the gym</a>'
        phone_block = f'<a href="{esc(tel_href(phone))}">{esc(phone)}</a>'
    else:
        call_hero = f'<a class="btn btn-primary" target="_blank" rel="noopener" href="{esc(maps_url)}">Open in Google Maps</a>'
        call_contact = ""
        phone_block = '<span class="muted">Phone not listed online</span>'

    notice_html = f'<div class="notice">{esc(note)}</div>' if note else ""

    if highlights:
        items = "".join(f"<li>{esc(h)}</li>" for h in highlights)
        highlights_html = f'<div><h2>Services and facilities</h2><ul class="feature-list">{items}</ul></div>'
    else:
        highlights_html = '<div><h2>Services and facilities</h2><p class="muted">This gym does not list its services online. Call or check Google Maps to ask about membership, equipment and classes.</p></div>'

    if hours:
        rows_html = "".join(f"<tr><th>{esc(r[0])}</th><td>{esc(r[1])}</td></tr>" for r in hours)
        hours_html = f'<table class="hours-table"><tbody>{rows_html}</tbody></table>'
    else:
        hours_html = '<table class="hours-table"><tbody><tr><th>Opening hours</th><td>Not listed</td></tr></tbody></table><p class="muted" style="margin-top:12px;">Call the gym or open Google Maps to check hours before you visit.</p>'

    socials = []
    if rec["website"]:
        socials.append(f'<a class="btn-social website" href="{esc(rec["website"])}" target="_blank" rel="noopener">Website</a>')
    if rec["instagram"]:
        socials.append(f'<a class="btn-social instagram" href="{esc(rec["instagram"])}" target="_blank" rel="noopener">Instagram</a>')
    if rec["facebook"]:
        socials.append(f'<a class="btn-social facebook" href="{esc(rec["facebook"])}" target="_blank" rel="noopener">Facebook</a>')
    social_html = f'<div class="social-row">{"".join(socials)}</div>' if socials else ""

    map_hero_html = ""
    if embed_url:
        map_hero_html = f'<section class="map-hero"><div class="container"><div class="map-box"><iframe title="Map of {esc(rec["name"])}" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="{esc(embed_url)}"></iframe></div></div></section>'

    price = rec["price"] or ""
    price_detail = f'<p class="muted"><strong>Price:</strong> {esc(price)}</p>' if price else ""

    return (
        f'<section class="hero"><div class="container hero-grid"><div>'
        f'<p class="eyebrow">Raipur gym &middot; {esc(rec["area"])}</p>'
        f'<h1>{esc(rec["name"])}</h1>'
        f'<p class="lead">{esc(rec["about"])}</p>'
        f'<div class="hero-actions">{call_hero}'
        f'<a class="btn btn-ghost" target="_blank" rel="noopener" href="{esc(maps_url)}">Get directions</a></div>'
        f'<div class="stats">'
        f'<div><strong>{esc(rec["rating"])}</strong><span>Google rating</span></div>'
        f'<div><strong>{esc(rec["reviews"])}</strong><span>Reviews</span></div>'
        f'<div><strong>{esc(open_days_text(hours))}</strong><span>Opening days</span></div>'
        f'<div class="stat-price"><strong>{esc(price or "Not listed")}</strong><span>Price range</span></div>'
        f'</div>{notice_html}'
        f'</div>'
        f'<div class="hero-card"><div class="badge">{esc(rec["badge"])}</div>'
        f'<h3>{esc(rec["name"])}</h3><p>{esc(rec["address"])}</p><p>{phone_block}</p>'
        f'<a class="map-link" target="_blank" rel="noopener" href="{esc(maps_url)}">Open in Google Maps</a></div>'
        f'</div></section>'
        f'{map_hero_html}'
        f'<section id="about" class="section"><div class="container two-col"><div>'
        f'<h2>About the gym</h2><p>{esc(rec["about"])}</p>'
        f'<p class="muted"><strong>Address:</strong> {esc(rec["address"])}</p>'
        f'<p class="muted"><strong>Website status:</strong> {esc(rec["status"])}</p>'
        f'{price_detail}'
        f'</div>{highlights_html}</div></section>'
        f'<section id="hours" class="section section-alt"><div class="container">'
        f'<h2>Opening hours</h2>{hours_html}'
        f'<p class="muted" style="margin-top:18px;">Hours come from public listings and can change. Confirm with the gym before you visit.</p>'
        f'</div></section>'
        f'<section id="contact" class="section"><div class="container"><div>'
        f'<h2>Visit us</h2>'
        f'<p><strong>Address</strong><br/>{esc(rec["address"])}</p>'
        f'<p><strong>Phone</strong><br/>{phone_block}</p>{social_html}'
        f'<div class="hero-actions" style="margin-top:24px; margin-bottom:0;">{call_contact}'
        f'<a class="btn btn-ghost" target="_blank" rel="noopener" href="{esc(maps_url)}">Directions</a>'
        f'<a class="btn btn-ghost" href="index.html">All gyms</a></div>'
        f'</div></div></section>'
    )


def make_gym_page(rec):
    name = rec["name"]
    title = f"{name} | Gym in {rec['area']}, Raipur"
    meta = (
        f"{name} in {rec['area']}, Raipur. Rated {rec['rating']} on Google Maps "
        f"from {rec['reviews']} reviews. Address, phone, opening hours and services."
    )
    body = render_gym_main(rec)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(meta)}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container nav">
      <a class="brand" href="index.html">Raipur <span>Gyms</span></a>
      <nav>
        <a href="#about">About</a>
        <a href="#hours">Hours</a>
        <a href="#contact">Contact</a>
      </nav>
      <a class="btn btn-primary btn-sm" href="index.html">All gyms</a>
    </div>
  </header>

  <main id="gym-page" data-slug="{esc(rec['slug'])}" data-prerendered="true">
    {body}
  </main>

  <footer class="site-footer">
    <div class="container">
      <p><strong>{esc(name)}</strong>, Raipur, Chhattisgarh.</p>
      <p>Details from Google Maps and public listings. Confirm rates and timings with the gym.</p>
      <p><a href="index.html">See all Raipur gyms</a></p>
    </div>
  </footer>

  <script src="app.js"></script>
</body>
</html>'''


def render_index_cards(records):
    cards = []
    for g in records:
        badge = ""
        note_lower = (g.get("note") or "").lower()
        if "permanently" in note_lower:
            badge = '<span class="badge badge-muted">Permanently closed</span>'
        elif "temporarily" in note_lower:
            badge = '<span class="badge badge-muted">Temporarily closed</span>'
        search = f"{g['name']} {g['area']} {g['address']}".lower()
        cards.append(
            f'<a class="gym-card" href="{esc(g["slug"])}.html" data-search="{esc(search)}">'
            f'<div class="top"><h3>{esc(g["name"])}</h3><span class="rating">&#9733; {esc(g["rating"])}</span></div>'
            f'<p class="area">{esc(g["area"])} &middot; {esc(g["reviews"])} reviews</p>'
            f'<p class="addr">{esc(g["address"])}</p>{badge}'
            f'<span class="view">View gym page &rarr;</span></a>'
        )
    return "\n          ".join(cards)


def make_index(gyms, details, records):
    total = len(gyms)
    ratings = []
    for g in gyms:
        try:
            ratings.append(float(g['Rating (Google Maps)']))
        except ValueError:
            pass
    top_rating = max(ratings) if ratings else 0
    with_phone = sum(
        1 for g in gyms
        if ((g.get('Contact Number') or '').strip() or details.get(g['_slug'], {}).get("phone"))
    )
    cards_html = render_index_cards(records)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Raipur Gyms | Gyms in Raipur, Chhattisgarh</title>
  <meta name="description" content="Find a gym in Raipur, Chhattisgarh. {total} gyms with Google Maps ratings, reviews, addresses, phone numbers and opening hours." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container nav">
      <a class="brand" href="index.html">Raipur <span>Gyms</span></a>
      <nav>
        <a href="#gyms">All gyms</a>
        <a href="#about-list">About</a>
      </nav>
      <a class="btn btn-primary btn-sm" href="#gyms">Browse gyms</a>
    </div>
  </header>

  <main id="top">
    <section class="hero">
      <div class="container">
        <p class="eyebrow">Raipur, Chhattisgarh</p>
        <h1>Find your <span class="accent">gym</span> in Raipur.</h1>
        <p class="lead">{total} gyms in Raipur with a Google Maps rating above 4.0 and a strong local following. See hours, phone number, address and services for each gym.</p>
        <div class="stats">
          <div><strong>{total}</strong><span>Gyms listed</span></div>
          <div><strong>{top_rating:.1f}</strong><span>Top Google rating</span></div>
          <div><strong>{with_phone}</strong><span>With phone number</span></div>
        </div>
      </div>
    </section>

    <section id="gyms" class="section">
      <div class="container">
        <h2>Gym list</h2>
        <div class="search-box">
          <input id="gym-search" type="search" placeholder="Search by gym name or area, for example Shankar Nagar" aria-label="Search gyms" />
        </div>
        <div class="gym-cards" id="gym-cards" data-prerendered="true">
          {cards_html}
        </div>
        <p class="no-results" id="no-results">No gym matches your search. Try another name or area.</p>
        <p class="count" id="count-line">Total: {total} gyms</p>
        <noscript><p>Please turn on JavaScript to filter the gym list.</p></noscript>
      </div>
    </section>

    <section id="about-list" class="section section-alt">
      <div class="container">
        <h2>About this list</h2>
        <p class="lead" style="max-width:760px;">Each gym has its own page with its address, phone number, opening hours, services and a Google Maps link. Details come from Google Maps and public listings, so confirm rates and timings with the gym before you visit.</p>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p><strong>Raipur Gyms</strong>, Chhattisgarh.</p>
      <p>Data from Google Maps and public listings. Confirm details with the gym.</p>
    </div>
  </footer>

  <script src="app.js"></script>
</body>
</html>'''


def make_sitemap(records):
    urls = [f"{SITE_BASE_URL}/"] + [f"{SITE_BASE_URL}/{rec['slug']}.html" for rec in records]
    entries = "\n".join(f"  <url><loc>{esc(u)}</loc></url>" for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'{entries}\n'
        '</urlset>\n'
    )


def main():
    parser = argparse.ArgumentParser(description="Generate static websites for every Raipur gym.")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Output directory (default: sites)")
    args = parser.parse_args()

    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)

    with open(CSV_PATH, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    with open(DETAILS_PATH, 'r', encoding='utf-8') as f:
        details = json.load(f)

    # Drop exact duplicate rows (same name and same details); keep the first one.
    seen = set()
    gyms = []
    for row in rows:
        if not (row.get('Gym Name') or '').strip():
            continue
        key = tuple(row.get(k, '') for k in fieldnames if k != '_slug')
        if key in seen:
            continue
        seen.add(key)
        gyms.append(row)

    # Assign a unique slug to each gym (append a number on collision)
    used_slugs = set()
    for gym in gyms:
        base = slugify(gym['Gym Name'])
        slug = base
        n = 2
        while slug in used_slugs:
            slug = f"{base}-{n}"
            n += 1
        used_slugs.add(slug)
        gym['_slug'] = slug

    # Remove old generated pages so deleted gyms do not linger.
    for entry in os.listdir(out_dir):
        if entry.endswith('.html'):
            os.remove(os.path.join(out_dir, entry))

    # Shared assets (skip copy when building directly in repository root)
    if os.path.abspath(out_dir) != os.path.abspath('.'):
        shutil.copyfile(STYLE_PATH, os.path.join(out_dir, "style.css"))
        shutil.copyfile(APP_PATH, os.path.join(out_dir, "app.js"))

    records = [gym_record(g, details) for g in gyms]

    missing = [g['_slug'] for g in gyms if g['_slug'] not in details]
    if missing:
        print("Missing details for:", ", ".join(missing))

    with open(os.path.join(out_dir, "gyms.json"), 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    print("Created: gyms.json")

    for rec in records:
        with open(os.path.join(out_dir, f"{rec['slug']}.html"), 'w', encoding='utf-8') as f:
            f.write(make_gym_page(rec))
        print(f"Created: {rec['slug']}.html")

    with open(os.path.join(out_dir, "index.html"), 'w', encoding='utf-8') as f:
        f.write(make_index(gyms, details, records))
    print("Created: index.html")

    with open(os.path.join(out_dir, "sitemap.xml"), 'w', encoding='utf-8') as f:
        f.write(make_sitemap(records))
    print("Created: sitemap.xml")

    # Verify every unique gym has a generated HTML file
    missing_pages = [
        rec['slug'] for rec in records
        if not os.path.isfile(os.path.join(out_dir, f"{rec['slug']}.html"))
    ]
    if missing_pages:
        raise RuntimeError(f"Missing generated pages for: {', '.join(missing_pages)}")

    print(f"\nTotal: {len(records)} gym pages + 1 index page + sitemap.xml generated in '{out_dir}/'")


if __name__ == "__main__":
    main()
