# raipur-gyms-no-website

Automated daily website generator and publisher for gyms in Raipur, Chhattisgarh (`raipur_gyms_no_website_with_contact.csv`).

## Live Websites
- **Directory:** https://avinashkumar0710.github.io/raipur-gyms-no-website/
- **All Standalone Gym Websites:** https://avinashkumar0710.github.io/raipur-gyms-no-website/websites/
- **Per-Gym GitHub Repositories:** Every gym also gets its own GitHub repository (`https://github.com/avinashkumar0710/<gym-slug>`) with GitHub Pages enabled (`published_repos.json`).
- Each standalone website includes a Google Maps embed, WhatsApp chat CTA, Call button, opening hours, services, pricing, and SEO JSON-LD schema.

## Daily Automation
- `.github/workflows/rebuild-site.yml` runs automatically **every day at 07:00 AM IST (`01:30 UTC`)**, as well as on every push to `main` or manual `workflow_dispatch`.
- `generate_sites.py` builds:
  - `websites/<slug>/index.html` — a standalone branded website for every single gym in `raipur_gyms_no_website_with_contact.csv`
  - `<slug>.html`, `index.html`, `gyms.json`, `sitemap.xml` — the searchable Raipur Gyms directory
- Any changes are automatically committed and pushed to GitHub (`main`) and deployed to GitHub Pages.

## Separate GitHub Repository Per Gym (Daily Sync)
`publish_gym_repos.py` automatically creates and updates a separate GitHub repository (`https://github.com/avinashkumar0710/<gym-slug>`) with GitHub Pages enabled for every single gym, while preserving any custom app repositories (`package.json`, `styles.css`, `src`, or custom `index.html`).

To enable daily per-gym repository creation and updates in GitHub Actions:
1. Create a GitHub Personal Access Token:
   - **Classic PAT:** select the `repo` scope, **or**
   - **Fine-grained PAT:** grant **All repositories** access with **Administration**, **Contents**, and **Pages** set to **Read and write**.
2. Add it to this repository as a secret named `GH_PAT` in **Settings -> Secrets and variables -> Actions -> New repository secret**.
3. Run locally anytime with `gh` CLI authenticated:
   ```bash
   python3 publish_gym_repos.py
   ```
   (Use `--limit N` to cap new repositories created per day, `--only-missing` to only create missing repositories, `--delay 0.3` to tune pacing, or `--dry-run` to preview.)
