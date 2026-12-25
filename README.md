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

## Separate GitHub Repository Per Gym (Daily Auto-Publish)
`publish_gym_repos.py` automatically creates and updates a separate public GitHub repository (`https://github.com/avinashkumar0710/<gym-slug>`) with GitHub Pages enabled for every gym in the CSV, while preserving any custom-built gym repositories (`power_blaze_gym`, `fit-24-fitness-raipur`, `j7fitnewss`, `P1fitness`, `saicus-fitness-raipur`, `dev-fitness-raipur`, `skyfitgym`, or any repo with `package.json`/custom code).

Because GitHub's default `GITHUB_TOKEN` is restricted to this single repository, creating and updating separate repositories from GitHub Actions requires a Personal Access Token secret:
1. Create a GitHub Personal Access Token:
   - **Classic PAT:** select the `repo` scope, **or**
   - **Fine-grained PAT:** grant **All repositories** access with **Administration (Read and write)**, **Contents (Read and write)**, and **Pages (Read and write)**.
2. Add it as a repository secret named `GH_PAT` in **Settings -> Secrets and variables -> Actions -> New repository secret**.
3. Run the **Daily build & upload gym websites** workflow (or wait for the daily `07:00 AM IST` run), or run locally with `gh` authenticated:
   ```bash
   python3 publish_gym_repos.py
   ```
   (Use `--limit N` to create at most `N` new repositories per day, or `--dry-run` to preview.)

