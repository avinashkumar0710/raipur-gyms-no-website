# raipur-gyms-no-website

Automated daily website generator and publisher for gyms in Raipur, Chhattisgarh (`raipur_gyms_no_website_with_contact.csv`).

## Live Websites
- **Directory:** https://avinashkumar0710.github.io/raipur-gyms-no-website/
- **All Standalone Gym Websites:** https://avinashkumar0710.github.io/raipur-gyms-no-website/websites/
- Each gym gets its own standalone self-contained website at `websites/<gym-slug>/index.html` (with Google Maps embed, WhatsApp chat CTA, Call button, opening hours, services, pricing, and SEO JSON-LD schema).

## Daily Automation
- `.github/workflows/rebuild-site.yml` runs automatically **every day at 07:00 AM IST (`01:30 UTC`)**, as well as on every push to `main` or manual `workflow_dispatch`.
- `generate_sites.py` builds:
  - `websites/<slug>/index.html` — a standalone branded website for every single gym in `raipur_gyms_no_website_with_contact.csv`
  - `<slug>.html`, `index.html`, `gyms.json`, `sitemap.xml` — the searchable Raipur Gyms directory
- Any changes are automatically committed and pushed to GitHub (`main`) and deployed to GitHub Pages.

## Optional: Separate GitHub Repository Per Gym
If you also want `publish_gym_repos.py` to automatically create/update a separate GitHub repository (`https://github.com/avinashkumar0710/<gym-slug>`) with GitHub Pages enabled for every single gym every day:
1. Create a GitHub Personal Access Token:
   - **Classic PAT:** select the `repo` scope, **or**
   - **Fine-grained PAT:** set Repository access to **All repositories** and grant **Administration (Read and write)** + **Contents (Read and write)**.
2. Add it as a repository secret named `GH_PAT` in **Settings -> Secrets and variables -> Actions** (GitHub Actions' built-in `GITHUB_TOKEN` only has permission for this single repository).
3. Or run locally with `gh` CLI authenticated:
   ```bash
   gh auth login
   python3 publish_gym_repos.py
   ```
   (Use `--limit N` to create at most `N` new repositories per day, `--only-missing` to only create missing repos, or `--dry-run` to preview.)
