import csv
import datetime
import hashlib
import html
import json
import os
import re
import shutil
from urllib.parse import quote_plus

CSV_PATH = "raipur_gyms_no_website_with_contact.csv"
DETAILS_PATH = "gym_details.json"
PUBLISHED_REPOS_PATH = "published_repos.json"
STYLE_PATH = "style.css"
APP_PATH = "app.js"
OUT_DIR = "sites"
SITE_BASE_URL = "https://avinashkumar0710.github.io/raipur-gyms-no-website"

DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

THEMES = [
    {"name": "ember", "accent": "#ff6a3d", "accent2": "#ffb347", "cta_text": "#1a0f08", "bg": "#0b0d12", "bg_alt": "#12151d", "card": "#181c26", "border": "#252b3b"},
    {"name": "volt", "accent": "#a3e635", "accent2": "#22c55e", "cta_text": "#091306", "bg": "#090d0b", "bg_alt": "#101713", "card": "#151f19", "border": "#223329"},
    {"name": "cobalt", "accent": "#38bdf8", "accent2": "#6366f1", "cta_text": "#07131d", "bg": "#090d14", "bg_alt": "#101622", "card": "#161e2e", "border": "#253047"},
    {"name": "crimson", "accent": "#fb7185", "accent2": "#f43f5e", "cta_text": "#1c070c", "bg": "#0e0a0d", "bg_alt": "#171116", "card": "#20171e", "border": "#332430"},
    {"name": "gold", "accent": "#fbbf24", "accent2": "#f59e0b", "cta_text": "#1b1203", "bg": "#0c0b09", "bg_alt": "#15130f", "card": "#1d1a14", "border": "#2e2920"},
]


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


def coord_text(coords):
    try:
        return f"{float(coords['lat']):.7f}, {float(coords['lng']):.7f}"
    except (KeyError, TypeError, ValueError):
        return ""


def maps_link(name, address, coords, place_id):
    coord = coord_text(coords)
    if coord:
        q = quote_plus(coord)
        if place_id:
            return f"https://www.google.com/maps/search/?api=1&query={q}&query_place_id={place_id}"
        return f"https://www.google.com/maps/search/?api=1&query={q}"
    return maps_search_url(name, address)


def maps_embed_for(name, address, coords):
    coord = coord_text(coords)
    if coord:
        return f"https://www.google.com/maps?q={quote_plus(coord)}&output=embed"
    return maps_embed_url(name, address)


def normalize_whatsapp_url(phone, whatsapp_status, gym_name):
    if str(whatsapp_status or '').strip().lower() != 'yes':
        return ""
    digits = re.sub(r'\D', '', str(phone or ''))
    if len(digits) == 11 and digits.startswith('0'):
        digits = '91' + digits[1:]
    elif len(digits) == 10:
        digits = '91' + digits
    if len(digits) < 10:
        return ""
    msg = quote_plus(f"Hi {gym_name}, I found your gym website and would like to know about membership plans and timings.")
    return f"https://wa.me/{digits}?text={msg}"


def tel_href(phone):
    cleaned = re.sub(r'[^0-9+]', '', str(phone or ''))
    return f"tel:{cleaned}" if cleaned else ""


def pick_theme(slug):
    digest = hashlib.sha256(slug.encode('utf-8')).hexdigest()
    return THEMES[int(digest[:8], 16) % len(THEMES)]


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


def load_published_repos(path=PUBLISHED_REPOS_PATH):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def gym_record(gym, details, published_repos=None):
    name = gym['Gym Name']
    address = gym['Address']
    slug = gym['_slug']
    d = details.get(slug, {})
    hours = d.get("hours", [])
    note = d.get("note", "")
    phone = (gym.get('Contact Number') or '').strip() or d.get("phone", "")
    whatsapp = (gym.get('WhatsApp') or '').strip()
    whatsapp_url = normalize_whatsapp_url(phone, whatsapp, name)
    coords = d.get("coordinates") or {}
    place_id = d.get("placeId", "")
    trainer = d.get("trainer", "")
    record = {
        "slug": slug,
        "name": name,
        "rating": gym['Rating (Google Maps)'],
        "reviews": gym['Reviews'],
        "address": address,
        "status": gym['Website Status'],
        "whatsapp": whatsapp,
        "whatsappUrl": whatsapp_url,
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
        "trainer": trainer,
        "coordinates": coords,
        "placeId": place_id,
        "mapsUrl": maps_link(name, address, coords, place_id),
        "embedUrl": maps_embed_for(name, address, coords),
        "standalonePath": f"websites/{slug}/index.html",
    }
    pub = (published_repos or {}).get(slug)
    if isinstance(pub, dict):
        if pub.get("repoUrl"):
            record["repoUrl"] = pub["repoUrl"]
        if pub.get("pagesUrl"):
            record["pagesUrl"] = pub["pagesUrl"]
    return record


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
        <a href="websites/{esc(rec['slug'])}/">Standalone Site</a>
      </nav>
      <a class="btn btn-primary btn-sm" href="index.html">All gyms</a>
    </div>
  </header>

  <main id="gym-page" data-slug="{esc(rec['slug'])}">
    <section class="section"><div class="container">
      <h1>{esc(name)}</h1>
      <p class="lead">Loading gym details&hellip;</p>
      <noscript><p>Please turn on JavaScript to see this gym page, or open <a href="websites/{esc(rec['slug'])}/">the standalone {esc(name)} website</a>.</p></noscript>
    </div></section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p><strong>{esc(name)}</strong>, Raipur, Chhattisgarh.</p>
      <p>Details from Google Maps and public listings. Confirm rates and timings with the gym.</p>
      <p><a href="websites/{esc(rec['slug'])}/">Open standalone website</a> &middot; <a href="index.html">See all Raipur gyms</a></p>
    </div>
  </footer>

  <script src="app.js"></script>
</body>
</html>'''


def render_standalone_site(rec, include_directory_link=True):
    name = rec["name"]
    area = rec["area"]
    slug = rec["slug"]
    phone = rec["phone"]
    whatsapp_url = rec.get("whatsappUrl", "")
    hours = rec.get("hours", [])
    highlights = rec.get("highlights", [])
    note = rec.get("note", "")
    price = rec.get("price", "")
    maps_url = rec["mapsUrl"]
    embed_url = rec["embedUrl"]
    coords = rec.get("coordinates") or {}
    place_id = rec.get("placeId", "")
    trainer = rec.get("trainer", "")
    coord_value = coord_text(coords)
    theme = pick_theme(slug)

    title = f"{name} | Fitness & Gym in {area}, Raipur"
    meta_desc = (
        f"{name} in {area}, Raipur. Rated {rec['rating']}/5 on Google Maps "
        f"({rec['reviews']} reviews). Address, timings, contact number and facilities."
    )

    schema_data = {
        "@context": "https://schema.org",
        "@type": "ExerciseGym",
        "name": name,
        "description": rec["about"],
        "address": {
            "@type": "PostalAddress",
            "streetAddress": rec["address"],
            "addressLocality": "Raipur",
            "addressRegion": "Chhattisgarh",
            "addressCountry": "IN",
        },
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": str(rec["rating"]),
            "reviewCount": str(rec["reviews"]),
        },
    }
    if phone:
        schema_data["telephone"] = phone
    if hours:
        schema_data["openingHours"] = [f"{d} {t}" for d, t in hours]
    if coord_value:
        schema_data["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": coords["lat"],
            "longitude": coords["lng"],
        }
        schema_data["hasMap"] = maps_link(name, rec["address"], coords, place_id)
    schema_json = json.dumps(schema_data, ensure_ascii=False).replace("</", "<\\/")

    call_btn = (
        f'<a class="btn btn-primary" href="{esc(tel_href(phone))}">Call {esc(phone)}</a>'
        if phone else
        f'<a class="btn btn-primary" target="_blank" rel="noopener" href="{esc(maps_url)}">Open in Google Maps</a>'
    )
    wa_btn = (
        f'<a class="btn btn-whatsapp" target="_blank" rel="noopener" href="{esc(whatsapp_url)}">WhatsApp Chat</a>'
        if whatsapp_url else ""
    )
    phone_block = (
        f'<a href="{esc(tel_href(phone))}">{esc(phone)}</a>'
        if phone else
        '<span class="muted">Phone not listed online</span>'
    )
    notice_html = f'<div class="notice">{esc(note)}</div>' if note else ""

    if highlights:
        highlights_items = "".join(f"<li>{esc(h)}</li>" for h in highlights)
        highlights_html = f'<ul class="feature-list">{highlights_items}</ul>'
    else:
        highlights_html = (
            '<p class="muted">Strength training, cardio equipment and guided floor support. '
            'Contact the gym directly to confirm current batch timings, equipment and membership packages.</p>'
        )

    if hours:
        hours_rows = "".join(
            f"<tr><th>{esc(d)}</th><td>{esc(t)}</td></tr>"
            for d, t in hours
        )
        hours_html = f'<table class="hours-table"><tbody>{hours_rows}</tbody></table>'
    else:
        hours_html = (
            '<table class="hours-table"><tbody>'
            '<tr><th>Opening hours</th><td>Call or check Google Maps for daily batch timings</td></tr>'
            '</tbody></table>'
        )

    socials = []
    if rec.get("instagram"):
        socials.append(f'<a class="btn-social instagram" href="{esc(rec["instagram"])}" target="_blank" rel="noopener">Instagram</a>')
    if rec.get("facebook"):
        socials.append(f'<a class="btn-social facebook" href="{esc(rec["facebook"])}" target="_blank" rel="noopener">Facebook</a>')
    if rec.get("website"):
        socials.append(f'<a class="btn-social website" href="{esc(rec["website"])}" target="_blank" rel="noopener">Listed Website</a>')
    social_html = f'<div class="social-row">{"".join(socials)}</div>' if socials else ""

    directory_nav = '<a href="../../index.html">All Raipur Gyms</a>' if include_directory_link else ""
    directory_footer = (
        '<p><a href="../../index.html">&larr; Browse all Raipur gyms directory</a></p>'
        if include_directory_link else ""
    )

    year = datetime.datetime.now(datetime.timezone.utc).year
    header_cta = (
        f'<a class="btn btn-primary btn-sm" href="{esc(tel_href(phone))}">Call Now</a>'
        if phone else
        f'<a class="btn btn-primary btn-sm" target="_blank" rel="noopener" href="{esc(maps_url)}">Directions</a>'
    )

    return f'''<!DOCTYPE html>
<!-- generated-by: raipur-gyms-publisher -->
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(meta_desc)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(meta_desc)}" />
  <meta property="og:type" content="website" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script type="application/ld+json">{schema_json}</script>
  <style>
    :root {{
      --bg: {theme['bg']};
      --bg-alt: {theme['bg_alt']};
      --card: {theme['card']};
      --text: #f4f6fa;
      --muted: #a6adbb;
      --accent: {theme['accent']};
      --accent-2: {theme['accent2']};
      --cta-text: {theme['cta_text']};
      --border: {theme['border']};
      --radius: 16px;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; padding: 0; scroll-behavior: smooth; }}
    body {{
      font-family: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}
    .container {{ max-width: 1120px; margin: 0 auto; padding: 0 24px; }}
    .site-header {{
      position: sticky; top: 0; z-index: 20;
      backdrop-filter: blur(12px);
      background: rgba(11, 13, 18, 0.85);
      border-bottom: 1px solid var(--border);
    }}
    .nav {{ display: flex; align-items: center; justify-content: space-between; height: 70px; gap: 16px; }}
    .brand {{
      font-weight: 800; font-size: 1.08rem; color: var(--text); text-decoration: none;
      letter-spacing: -0.01em; display: inline-flex; align-items: center; gap: 10px;
      min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    }}
    .brand-dot {{
      width: 10px; height: 10px; border-radius: 999px; flex-shrink: 0;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      box-shadow: 0 0 12px var(--accent);
    }}
    .nav-links {{ display: none; gap: 22px; }}
    .nav-links a {{ color: var(--muted); text-decoration: none; font-size: 0.92rem; font-weight: 500; }}
    .nav-links a:hover {{ color: var(--text); }}
    @media (min-width: 820px) {{ .nav-links {{ display: flex; }} }}

    .btn {{
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      padding: 12px 22px; border-radius: 999px; font-weight: 600; font-size: 0.95rem;
      text-decoration: none; border: 1px solid transparent; cursor: pointer;
      transition: transform 0.15s ease, opacity 0.15s ease, border-color 0.15s ease;
      text-align: center;
    }}
    .btn:hover {{ transform: translateY(-1px); }}
    .btn-primary {{ background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: var(--cta-text); }}
    .btn-whatsapp {{ background: #25d366; color: #052010; }}
    .btn-ghost {{ background: transparent; color: var(--text); border-color: var(--border); }}
    .btn-ghost:hover {{ border-color: var(--muted); }}
    .btn-sm {{ padding: 9px 16px; font-size: 0.86rem; flex-shrink: 0; }}

    .hero {{
      padding: 72px 0 56px;
      background:
        radial-gradient(900px 500px at 85% -10%, color-mix(in srgb, var(--accent) 22%, transparent), transparent),
        radial-gradient(700px 380px at 10% 20%, color-mix(in srgb, var(--accent-2) 14%, transparent), transparent);
    }}
    .hero-grid {{ display: grid; grid-template-columns: 1fr; gap: 36px; }}
    @media (min-width: 860px) {{ .hero-grid {{ grid-template-columns: 1.3fr 0.95fr; align-items: center; }} }}
    .eyebrow {{
      text-transform: uppercase; letter-spacing: 2px; font-size: 0.76rem; font-weight: 700;
      color: var(--accent); margin: 0 0 14px;
    }}
    h1 {{ font-size: clamp(2.1rem, 5vw, 3.5rem); line-height: 1.08; margin: 0 0 18px; font-weight: 800; letter-spacing: -0.02em; }}
    .lead {{ color: var(--muted); font-size: 1.06rem; max-width: 580px; margin: 0 0 28px; }}
    .hero-actions {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 34px; }}
    .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 16px; }}
    .stat-pill {{
      background: rgba(255, 255, 255, 0.03); border: 1px solid var(--border);
      border-radius: 14px; padding: 14px 16px;
    }}
    .stat-pill strong {{ display: block; font-size: 1.35rem; font-weight: 800; color: var(--text); }}
    .stat-pill span {{ color: var(--muted); font-size: 0.82rem; }}

    .hero-card {{
      background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 28px; position: relative; box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
    }}
    .badge {{
      display: inline-block;
      background: color-mix(in srgb, var(--accent) 16%, transparent);
      color: var(--accent);
      border: 1px solid color-mix(in srgb, var(--accent) 45%, transparent);
      padding: 4px 12px; border-radius: 999px; font-size: 0.76rem; font-weight: 600;
      margin-bottom: 14px;
    }}
    .hero-card h3 {{ margin: 0 0 10px; font-size: 1.25rem; }}
    .hero-card p {{ color: var(--muted); margin: 0 0 14px; font-size: 0.95rem; }}
    .hero-card a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
    .notice {{
      margin-top: 22px; padding: 14px 18px; border-radius: 12px;
      background: color-mix(in srgb, var(--accent) 14%, transparent);
      border: 1px solid color-mix(in srgb, var(--accent) 45%, transparent);
      color: #ffe3d8; font-size: 0.94rem;
    }}

    .section {{ padding: 64px 0; }}
    .section-alt {{ background: var(--bg-alt); }}
    h2 {{ font-size: 1.85rem; margin: 0 0 20px; font-weight: 700; letter-spacing: -0.01em; }}
    .two-col {{ display: grid; grid-template-columns: 1fr; gap: 36px; }}
    @media (min-width: 860px) {{ .two-col {{ grid-template-columns: 1fr 1fr; }} }}
    .panel {{
      background: var(--card); border: 1px solid var(--border);
      border-radius: var(--radius); padding: 28px;
    }}

    .feature-list {{ list-style: none; padding: 0; margin: 0; }}
    .feature-list li {{
      padding: 12px 0; border-bottom: 1px solid var(--border); color: var(--text);
      display: flex; align-items: flex-start; gap: 10px;
    }}
    .feature-list li:last-child {{ border-bottom: none; }}
    .feature-list li::before {{ content: "✓"; color: var(--accent); font-weight: 800; }}

    .hours-table {{ width: 100%; border-collapse: collapse; }}
    .hours-table th, .hours-table td {{
      text-align: left; padding: 13px 10px; border-bottom: 1px solid var(--border); font-size: 0.96rem;
    }}
    .hours-table tr:last-child th, .hours-table tr:last-child td {{ border-bottom: none; }}
    .hours-table th {{ color: var(--muted); font-weight: 600; width: 38%; }}
    .muted {{ color: var(--muted); }}

    .map-box {{
      border-radius: var(--radius); overflow: hidden; border: 1px solid var(--border);
      height: clamp(260px, 40vw, 400px); background: var(--card);
    }}
    .map-box iframe {{ width: 100%; height: 100%; border: 0; display: block; }}

    .social-row {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }}
    .btn-social {{
      display: inline-flex; align-items: center; padding: 10px 18px; border-radius: 999px;
      text-decoration: none; font-weight: 600; font-size: 0.88rem; border: 1px solid var(--border);
      color: var(--text);
    }}
    .btn-social.instagram {{ background: linear-gradient(135deg, #f58529, #dd2a7b 55%, #8134af); border-color: transparent; color: #fff; }}
    .btn-social.facebook {{ background: #1877f2; border-color: transparent; color: #fff; }}

    .site-footer {{
      border-top: 1px solid var(--border); padding: 32px 0; color: var(--muted); font-size: 0.86rem;
    }}
    .site-footer p {{ margin: 6px 0; }}
    .site-footer a {{ color: var(--accent); text-decoration: none; }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="container nav">
      <a class="brand" href="#top"><span class="brand-dot"></span>{esc(name)}</a>
      <nav class="nav-links">
        <a href="#about">About</a>
        <a href="#facilities">Facilities</a>
        <a href="#hours">Hours</a>
        <a href="#location">Location</a>
        <a href="#contact">Contact</a>
        {directory_nav}
      </nav>
      {header_cta}
    </div>
  </header>

  <main id="top">
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <p class="eyebrow">{esc(area)} &middot; Raipur, Chhattisgarh</p>
          <h1>{esc(name)}</h1>
          <p class="lead">{esc(rec['about'])}</p>
          <div class="hero-actions">
            {call_btn}
            {wa_btn}
            <a class="btn btn-ghost" target="_blank" rel="noopener" href="{esc(maps_url)}">Get directions</a>
          </div>
          <div class="stats">
            <div class="stat-pill"><strong>&#9733; {esc(rec['rating'])}</strong><span>Google rating</span></div>
            <div class="stat-pill"><strong>{esc(rec['reviews'])}+</strong><span>Reviews</span></div>
            <div class="stat-pill"><strong>{esc(open_days_text(hours))}</strong><span>Opening days</span></div>
            {f'<div class="stat-pill"><strong>{esc(price)}</strong><span>Membership</span></div>' if price else ''}
          </div>
          {notice_html}
        </div>
        <aside class="hero-card">
          <div class="badge">{esc(rec['badge'])}</div>
          <h3>{esc(name)}</h3>
          <p>{esc(rec['address'])}</p>
          <p><strong>Phone:</strong> {phone_block}</p>
          <p><a target="_blank" rel="noopener" href="{esc(maps_url)}">Open in Google Maps &rarr;</a></p>
          {social_html}
        </aside>
      </div>
    </section>

    <section id="about" class="section section-alt">
      <div class="container two-col">
        <div class="panel">
          <h2>About {esc(name)}</h2>
          <p>{esc(rec['about'])}</p>
          <p class="muted"><strong>Area:</strong> {esc(area)}, Raipur</p>
          <p class="muted"><strong>Address:</strong> {esc(rec['address'])}</p>
          {f'<p class="muted"><strong>Trainer:</strong> {esc(trainer)}</p>' if trainer else ''}{f'<p class="muted"><strong>Price range:</strong> {esc(price)}</p>' if price else ''}
        </div>
        <div id="facilities" class="panel">
          <h2>Services &amp; Facilities</h2>
          {highlights_html}
        </div>
      </div>
    </section>

    <section id="hours" class="section">
      <div class="container">
        <div class="panel">
          <h2>Opening Hours</h2>
          {hours_html}
          <p class="muted" style="margin-top:16px;">Confirm current batch timings and holiday schedules directly with {esc(name)}.</p>
        </div>
      </div>
    </section>

    <section id="location" class="section section-alt">
      <div class="container">
        <h2>Location Map</h2>
        <div class="map-box">
          <iframe title="Map of {esc(name)}" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="{esc(embed_url)}"></iframe>
        </div>{f'<p class="muted" style="margin-top:16px;"><strong>Coordinates:</strong> {esc(coord_value)} &middot; <strong>Google Place ID:</strong> {esc(place_id)}</p>' if coord_value else ''}
      </div>
    </section>

    <section id="contact" class="section">
      <div class="container">
        <div class="panel">
          <h2>Visit or Contact {esc(name)}</h2>
          <p><strong>Address:</strong><br />{esc(rec['address'])}</p>
          <p><strong>Phone:</strong><br />{phone_block}</p>
          {social_html}
          <div class="hero-actions" style="margin-top:24px; margin-bottom:0;">
            {call_btn}
            {wa_btn}
            <a class="btn btn-ghost" target="_blank" rel="noopener" href="{esc(maps_url)}">Directions on Google Maps</a>
          </div>
        </div>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p><strong>{esc(name)}</strong> &middot; {esc(area)}, Raipur, Chhattisgarh ({year}).</p>
      <p>Gym information compiled from Google Maps and public listings. Confirm membership fees and timings with the gym.</p>
      {directory_footer}
    </div>
  </footer>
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
        <a href="websites/index.html">Standalone sites</a>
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
        <p class="lead">{total} gyms in Raipur with dedicated websites, Google Maps ratings, opening hours, phone numbers, WhatsApp links and services.</p>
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
        <p class="lead" style="max-width:760px;">Every single gym in this directory automatically gets both a directory profile and its own standalone website built and synced to GitHub daily. Confirm rates and timings with the gym before you visit.</p>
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


def make_websites_index(records):
    items = "\n".join(
        f'        <a class="gym-card" href="{esc(r["slug"])}/index.html">'
        f'<div class="top"><h3>{esc(r["name"])}</h3><span class="rating">&#9733; {esc(r["rating"])}</span></div>'
        f'<p class="area">{esc(r["area"])} &middot; {esc(r["reviews"])} reviews</p>'
        f'<p class="addr">{esc(r["address"])}</p>'
        f'<span class="view">Open standalone website &rarr;</span></a>'
        for r in records
    )
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>All Standalone Gym Websites | Raipur Gyms</title>
  <meta name="description" content="Index of all {len(records)} standalone gym websites in Raipur, Chhattisgarh." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="../style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container nav">
      <a class="brand" href="../index.html">Raipur <span>Gyms</span></a>
      <nav>
        <a href="../index.html">Directory</a>
        <a href="#all-websites">Standalone sites</a>
      </nav>
      <a class="btn btn-primary btn-sm" href="../index.html">Main directory</a>
    </div>
  </header>

  <main id="all-websites">
    <section class="hero">
      <div class="container">
        <p class="eyebrow">Auto-generated daily</p>
        <h1>Standalone <span class="accent">gym websites</span> ({len(records)}).</h1>
        <p class="lead">Every gym in the Raipur dataset has its own standalone, self-contained website below.</p>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="gym-cards">
{items}
        </div>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p><strong>Raipur Gyms</strong>, Chhattisgarh.</p>
      <p><a href="../index.html">Back to main directory</a></p>
    </div>
  </footer>
</body>
</html>'''


def make_sitemap(records):
    urls = [f"{SITE_BASE_URL}/", f"{SITE_BASE_URL}/websites/"]
    for r in records:
        urls.append(f"{SITE_BASE_URL}/{r['slug']}.html")
        urls.append(f"{SITE_BASE_URL}/websites/{r['slug']}/")
    entries = "\n".join(f"  <url><loc>{esc(u)}</loc></url>" for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        '</urlset>\n'
    )


def load_records(csv_path=CSV_PATH, details_path=DETAILS_PATH, published_repos_path=PUBLISHED_REPOS_PATH):
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    with open(details_path, 'r', encoding='utf-8') as f:
        details = json.load(f)

    published_repos = load_published_repos(published_repos_path)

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

    records = [gym_record(g, details, published_repos) for g in gyms]
    return gyms, details, records


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    gyms, details, records = load_records()

    # Remove old generated pages so deleted gyms do not linger.
    for entry in os.listdir(OUT_DIR):
        if entry.endswith('.html'):
            os.remove(os.path.join(OUT_DIR, entry))

    websites_out = os.path.join(OUT_DIR, "websites")
    if os.path.exists(websites_out):
        shutil.rmtree(websites_out)
    os.makedirs(websites_out, exist_ok=True)

    # Shared assets
    shutil.copyfile(STYLE_PATH, os.path.join(OUT_DIR, "style.css"))
    shutil.copyfile(APP_PATH, os.path.join(OUT_DIR, "app.js"))

    missing = [g['_slug'] for g in gyms if g['_slug'] not in details]
    if missing:
        print("Missing details for:", ", ".join(missing))

    with open(os.path.join(OUT_DIR, "gyms.json"), 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    print("Created: gyms.json")

    for rec in records:
        with open(os.path.join(OUT_DIR, f"{rec['slug']}.html"), 'w', encoding='utf-8') as f:
            f.write(make_stub(rec))

        gym_site_dir = os.path.join(websites_out, rec['slug'])
        os.makedirs(gym_site_dir, exist_ok=True)
        with open(os.path.join(gym_site_dir, "index.html"), 'w', encoding='utf-8') as f:
            f.write(render_standalone_site(rec, include_directory_link=True))
        print(f"Created: {rec['slug']}.html + websites/{rec['slug']}/index.html")

    with open(os.path.join(websites_out, "index.html"), 'w', encoding='utf-8') as f:
        f.write(make_websites_index(records))
    print("Created: websites/index.html")

    with open(os.path.join(OUT_DIR, "index.html"), 'w', encoding='utf-8') as f:
        f.write(make_index(gyms, details))
    print("Created: index.html")

    with open(os.path.join(OUT_DIR, "sitemap.xml"), 'w', encoding='utf-8') as f:
        f.write(make_sitemap(records))
    print("Created: sitemap.xml")

    print(f"\nTotal: {len(records)} gym pages + {len(records)} standalone gym websites + index & sitemap generated in '{OUT_DIR}/'")


if __name__ == "__main__":
    main()
