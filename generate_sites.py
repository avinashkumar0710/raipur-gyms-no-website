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
OUT_DIR = "sites"

os.makedirs(OUT_DIR, exist_ok=True)


def slugify(name):
    s = name.lower().strip()
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-')


def esc(value):
    return html.escape(str(value or ''), quote=True)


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


def make_stub(rec):
    name = rec["name"]
    title = f"{name} | Gym in {rec['area']}, Raipur"
    meta = (
        f"{name} in {rec['area']}, Raipur. Rated {rec['rating']} on Google Maps "
        f"from {rec['reviews']} reviews. Address, phone, opening hours and services."
    )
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

  <main id="gym-page" data-slug="{esc(rec['slug'])}">
    <section class="section"><div class="container">
      <h1>{esc(name)}</h1>
      <p class="lead">Loading gym details&hellip;</p>
      <noscript><p>Please turn on JavaScript to see this gym page, or open <a href="index.html">the gym list</a>.</p></noscript>
    </div></section>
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


def make_index(gyms, details):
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
        <div class="gym-cards" id="gym-cards">
          <p class="muted">Loading gyms&hellip;</p>
        </div>
        <p class="no-results" id="no-results">No gym matches your search. Try another name or area.</p>
        <p class="count" id="count-line">Total: {total} gyms</p>
        <noscript><p>Please turn on JavaScript to see the gym list.</p></noscript>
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
for entry in os.listdir(OUT_DIR):
    if entry.endswith('.html'):
        os.remove(os.path.join(OUT_DIR, entry))

# Shared assets
shutil.copyfile(STYLE_PATH, os.path.join(OUT_DIR, "style.css"))
shutil.copyfile(APP_PATH, os.path.join(OUT_DIR, "app.js"))

records = [gym_record(g, details) for g in gyms]

missing = [g['_slug'] for g in gyms if g['_slug'] not in details]
if missing:
    print("Missing details for:", ", ".join(missing))

with open(os.path.join(OUT_DIR, "gyms.json"), 'w', encoding='utf-8') as f:
    json.dump(records, f, ensure_ascii=False, indent=1)
print("Created: gyms.json")

for rec in records:
    with open(os.path.join(OUT_DIR, f"{rec['slug']}.html"), 'w', encoding='utf-8') as f:
        f.write(make_stub(rec))
    print(f"Created: {rec['slug']}.html")

with open(os.path.join(OUT_DIR, "index.html"), 'w', encoding='utf-8') as f:
    f.write(make_index(gyms, details))
print("Created: index.html")

print(f"\nTotal: {len(records)} gym pages + 1 index page generated in '{OUT_DIR}/'")
