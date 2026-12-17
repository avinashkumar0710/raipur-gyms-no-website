import csv
import os
import re

CSV_PATH = "raipur_gyms_no_website_with_contact.csv"
OUT_DIR = "sites"

os.makedirs(OUT_DIR, exist_ok=True)

def slugify(name):
    s = name.lower().strip()
    s = re.sub(r'[^a-z0-9]+', '-', s)
    s = s.strip('-')
    return s

def make_page(gym):
    name = gym['Gym Name']
    rating = gym['Rating (Google Maps)']
    reviews = gym['Reviews']
    address = gym['Address']
    contact = gym['Contact Number']
    status = gym['Website Status']
    slug = gym.get('_slug', slugify(name))
    
    contact_html = f'<p><strong>Phone:</strong> <a href="tel:{contact.replace(" ", "").replace("+", "")}">{contact}</a></p>' if contact else '<p><strong>Phone:</strong> Not available</p>'
    
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{name} - Gym in Raipur</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: Arial, sans-serif; background: #f5f5f5; color: #333; }}
    .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
    header {{ background: #2c3e50; color: white; padding: 30px 20px; text-align: center; }}
    header h1 {{ font-size: 2em; margin-bottom: 10px; }}
    .rating {{ font-size: 1.2em; color: #f39c12; }}
    .card {{ background: white; border-radius: 8px; padding: 25px; margin: 20px 0; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
    .card h2 {{ color: #2c3e50; margin-bottom: 15px; border-bottom: 2px solid #3498db; padding-bottom: 8px; }}
    .card p {{ margin: 10px 0; line-height: 1.6; }}
    .badge {{ display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 0.85em; font-weight: bold; }}
    .badge-no {{ background: #e74c3c; color: white; }}
    .badge-fb {{ background: #3b5998; color: white; }}
    .badge-ig {{ background: #e1306c; color: white; }}
    footer {{ text-align: center; padding: 20px; color: #888; font-size: 0.9em; }}
    a {{ color: #3498db; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <header>
    <h1>{name}</h1>
    <p class="rating">Rating: {rating} / 5.0 ({reviews} reviews)</p>
  </header>
  <div class="container">
    <div class="card">
      <h2>About</h2>
      <p><strong>Gym Name:</strong> {name}</p>
      <p><strong>Google Maps Rating:</strong> {rating} / 5.0</p>
      <p><strong>Total Reviews:</strong> {reviews}</p>
      {contact_html}
      <p><strong>Address:</strong> {address}</p>
      <p><strong>Website Status:</strong> <span class="badge badge-{'no' if status=='No website' else 'fb' if 'Facebook' in status else 'ig'}">{status}</span></p>
    </div>
    <div class="card">
      <h2>Location</h2>
      <p>{address}</p>
      <p><a href="https://www.google.com/maps/search/{name.replace(' ', '+')}+Raipur" target="_blank">View on Google Maps</a></p>
    </div>
  </div>
  <footer>
    <p>Data sourced from Google Maps. &copy; 2026</p>
  </footer>
</body>
</html>'''

def make_index(gyms):
    links = ""
    for gym in gyms:
        name = gym['Gym Name']
        rating = gym['Rating (Google Maps)']
        slug = gym.get('_slug', slugify(name))
        links += f'    <li><a href="{slug}.html">{name}</a> - Rating: {rating}</li>\n'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Raipur Gyms Without Website</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: Arial, sans-serif; background: #f5f5f5; color: #333; }}
    .container {{ max-width: 900px; margin: 0 auto; padding: 20px; }}
    header {{ background: #2c3e50; color: white; padding: 30px 20px; text-align: center; }}
    header h1 {{ font-size: 2em; margin-bottom: 10px; }}
    .card {{ background: white; border-radius: 8px; padding: 25px; margin: 20px 0; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
    .card h2 {{ color: #2c3e50; margin-bottom: 15px; }}
    ul {{ list-style: none; padding: 0; }}
    li {{ padding: 10px 15px; border-bottom: 1px solid #eee; }}
    li:hover {{ background: #f9f9f9; }}
    a {{ color: #3498db; text-decoration: none; font-weight: bold; }}
    a:hover {{ text-decoration: underline; }}
    .count {{ color: #888; font-size: 0.9em; margin-top: 10px; }}
  </style>
</head>
<body>
  <header>
    <h1>Raipur Gyms Without Own Website</h1>
    <p>Gyms in Raipur, Chhattisgarh with Google Maps rating above 4.5</p>
  </header>
  <div class="container">
    <div class="card">
      <h2>Gym List</h2>
      <ul>
{links}      </ul>
      <p class="count">Total: {len(gyms)} gyms</p>
    </div>
  </div>
</body>
</html>'''

with open(CSV_PATH, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    fieldnames = list(reader.fieldnames or [])
    rows = list(reader)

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

# Generate individual pages
for gym in gyms:
    slug = gym['_slug']
    html = make_page(gym)
    path = os.path.join(OUT_DIR, f"{slug}.html")
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"Created: {slug}.html")

# Generate index page
index_html = make_index(gyms)
with open(os.path.join(OUT_DIR, "index.html"), 'w', encoding='utf-8') as f:
    f.write(index_html)
print("Created: index.html")

print(f"\nTotal: {len(gyms)} gym pages + 1 index page generated in '{OUT_DIR}/'")
