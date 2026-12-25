import argparse
import base64
import datetime
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

from generate_sites import load_records, render_standalone_site

STATE_PATH = "published_repos.json"
DEFAULT_OWNER = "avinashkumar0710"
GENERATOR_MARKER = "Gym information compiled from Google Maps and public listings"

# Existing custom-named repos already created by the owner on GitHub
KNOWN_REPO_ALIASES = {
    "power-blaze-gym": "power_blaze_gym",
    "p1-fitness": "P1fitness",
    "j7-fitness-raipur": "j7fitnewss",
    "saicus-fitness-vip-chowk-branch": "saicus-fitness-raipur",
    "dev-fitness-gym": "dev-fitness-raipur",
    "sky-fit-gym": "skyfitgym",
}

CUSTOM_REPO_INDICATORS = {
    "package.json",
    "vite.config.ts",
    "vite.config.js",
    "vercel.json",
    "styles.css",
    "script.js",
    "src",
}


def resolve_token():
    for env_name in ("GH_PAT", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    try:
        out = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
        if out:
            return out
    except Exception:
        pass
    return ""


def api_request(method, path, token, payload=None, retries=4):
    url = f"https://api.github.com{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "raipur-gyms-publisher",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"

    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, (json.loads(body) if body else {})
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body) if body else {}
            except Exception:
                parsed = {"message": body}
            retry_after = e.headers.get("Retry-After") if e.headers else None
            is_rate_limit = e.code == 429 or (
                e.code == 403 and "rate limit" in str(parsed.get("message", "")).lower()
            )
            is_transient = e.code in (500, 502, 503, 504)
            if (is_rate_limit or is_transient) and attempt < retries:
                wait_s = int(retry_after) if (retry_after and retry_after.isdigit()) else (2 ** (attempt + 1))
                time.sleep(min(wait_s, 60))
                continue
            return e.code, parsed
        except urllib.error.URLError:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise
    return 500, {"message": "Exhausted retries"}


def repo_exists(owner, repo_name, token):
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}", token)
    return status == 200, data


def is_custom_repo(owner, repo_name, token):
    if repo_name in KNOWN_REPO_ALIASES.values():
        return True
    status, contents = api_request("GET", f"/repos/{owner}/{repo_name}/contents", token)
    if status == 200 and isinstance(contents, list):
        names = {item.get("name") for item in contents if isinstance(item, dict)}
        if names & CUSTOM_REPO_INDICATORS:
            return True
        if "index.html" in names:
            idx_status, idx_data = api_request("GET", f"/repos/{owner}/{repo_name}/contents/index.html", token)
            if idx_status == 200 and isinstance(idx_data, dict) and idx_data.get("content"):
                try:
                    raw = base64.b64decode(idx_data["content"]).decode("utf-8", errors="replace")
                    if GENERATOR_MARKER not in raw:
                        return True
                except Exception:
                    return True
    return False


def create_repo(repo_name, description, homepage, token):
    payload = {
        "name": repo_name,
        "description": description[:350],
        "homepage": homepage,
        "private": False,
        "auto_init": True,
    }
    status, data = api_request("POST", "/user/repos", token, payload)
    if status not in (200, 201):
        raise RuntimeError(f"Failed to create repo {repo_name}: HTTP {status} {data}")
    return data


def upsert_file(owner, repo_name, path, content_text, message, token):
    encoded = base64.b64encode(content_text.encode("utf-8")).decode("ascii")
    for attempt in range(4):
        get_status, existing = api_request("GET", f"/repos/{owner}/{repo_name}/contents/{path}", token)
        payload = {
            "message": message,
            "content": encoded,
        }
        if get_status == 200 and isinstance(existing, dict) and existing.get("sha"):
            existing_b64 = (existing.get("content") or "").replace("\n", "")
            if existing_b64 == encoded:
                return False
            payload["sha"] = existing["sha"]

        put_status, put_data = api_request("PUT", f"/repos/{owner}/{repo_name}/contents/{path}", token, payload)
        if put_status in (200, 201):
            return True
        if put_status in (404, 409, 422) and attempt < 3:
            time.sleep(1.5 * (attempt + 1))
            continue
        raise RuntimeError(f"Failed to upload {path} to {owner}/{repo_name}: HTTP {put_status} {put_data}")
    return False


def get_pages_url(owner, repo_name, token, fallback_url):
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}/pages", token)
    if status == 200 and isinstance(data, dict):
        return data.get("html_url") or fallback_url
    return None


def ensure_pages(owner, repo_name, branch, token):
    fallback_url = f"https://{owner}.github.io/{repo_name}/"
    existing_url = get_pages_url(owner, repo_name, token, fallback_url)
    if existing_url:
        return existing_url
    payload = {"source": {"branch": branch, "path": "/"}}
    post_status, post_data = api_request("POST", f"/repos/{owner}/{repo_name}/pages", token, payload)
    if post_status in (200, 201) and isinstance(post_data, dict):
        return post_data.get("html_url") or fallback_url
    return fallback_url


def make_readme(rec, pages_url):
    phone_line = f"- **Phone:** {rec['phone']}\n" if rec.get("phone") else ""
    price_line = f"- **Price range:** {rec['price']}\n" if rec.get("price") else ""
    return (
        f"# {rec['name']}\n\n"
        f"Website for **{rec['name']}** in {rec['area']}, Raipur, Chhattisgarh.\n\n"
        f"- **Live Website:** {pages_url}\n"
        f"- **Google Rating:** {rec['rating']} ({rec['reviews']} reviews)\n"
        f"- **Address:** {rec['address']}\n"
        f"{phone_line}"
        f"{price_line}"
        f"- **Google Maps:** {rec['mapsUrl']}\n"
        f"- **Raipur Gyms Directory:** https://avinashkumar0710.github.io/raipur-gyms-no-website/\n"
    )


def main():
    parser = argparse.ArgumentParser(description="Create/update standalone GitHub repositories for every gym.")
    parser.add_argument("--owner", default=DEFAULT_OWNER, help="GitHub username/owner")
    parser.add_argument("--limit", type=int, default=0, help="Max new repos to create in one run (0 = unlimited)")
    parser.add_argument("--slug", default="", help="Only publish a single gym slug")
    parser.add_argument("--only-missing", action="store_true", help="Only create repos that do not exist yet")
    parser.add_argument("--delay", type=float, default=0.5, help="Delay in seconds after creating each new repo")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without calling GitHub API writes")
    args = parser.parse_args()

    token = resolve_token()
    if not token and not args.dry_run:
        print("No GH_PAT / GITHUB_TOKEN / gh auth token found; skipping individual gym repo publishing.")
        return

    _, _, records = load_records()
    if args.slug:
        records = [r for r in records if r["slug"] == args.slug]
        if not records:
            raise SystemExit(f"Unknown gym slug: {args.slug}")

    state = {}
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            state = json.load(f)

    created_count = 0
    updated_count = 0
    skipped_custom_count = 0
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    for rec in records:
        slug = rec["slug"]
        repo_name = KNOWN_REPO_ALIASES.get(slug, slug)
        pages_url = f"https://{args.owner}.github.io/{repo_name}/"

        if args.dry_run:
            print(f"[DRY RUN] Would sync {rec['name']} -> https://github.com/{args.owner}/{repo_name}")
            continue

        exists, repo_info = repo_exists(args.owner, repo_name, token)
        newly_created = False
        if not exists:
            if args.limit > 0 and created_count >= args.limit:
                print(f"Reached daily limit ({args.limit} new repos); stopping.")
                break
            desc = f"{rec['name']} - Gym website ({rec['area']}, Raipur)"
            repo_info = create_repo(repo_name, desc, pages_url, token)
            created_count += 1
            newly_created = True
            print(f"Created repo: {args.owner}/{repo_name}")
            if args.delay > 0:
                time.sleep(args.delay)
        elif args.only_missing:
            existing_pages = get_pages_url(args.owner, repo_name, token, pages_url)
            homepage = (repo_info or {}).get("homepage") or ""
            state[slug] = {
                "repo": f"{args.owner}/{repo_name}",
                "repoUrl": f"https://github.com/{args.owner}/{repo_name}",
                "pagesUrl": existing_pages or homepage or pages_url,
                "updatedAt": state.get(slug, {}).get("updatedAt", now_iso),
            }
            continue

        default_branch = (repo_info or {}).get("default_branch") or "main"
        if not newly_created and is_custom_repo(args.owner, repo_name, token):
            skipped_custom_count += 1
            existing_pages = get_pages_url(args.owner, repo_name, token, pages_url)
            homepage = (repo_info or {}).get("homepage") or ""
            pages_url = existing_pages or homepage or pages_url
            print(f"Skipped overwriting custom repo: {args.owner}/{repo_name}")
        else:
            html_doc = render_standalone_site(rec, include_directory_link=False)
            changed_html = upsert_file(
                args.owner,
                repo_name,
                "index.html",
                html_doc,
                f"Update website for {rec['name']}",
                token,
            )
            changed_readme = upsert_file(
                args.owner,
                repo_name,
                "README.md",
                make_readme(rec, pages_url),
                f"Update README for {rec['name']}",
                token,
            )
            changed_nojekyll = upsert_file(
                args.owner,
                repo_name,
                ".nojekyll",
                "",
                "Add .nojekyll for GitHub Pages",
                token,
            )
            pages_url = ensure_pages(args.owner, repo_name, default_branch, token)
            if changed_html or changed_readme or changed_nojekyll:
                updated_count += 1
                print(f"Uploaded website to https://github.com/{args.owner}/{repo_name} ({pages_url})")

        state[slug] = {
            "repo": f"{args.owner}/{repo_name}",
            "repoUrl": f"https://github.com/{args.owner}/{repo_name}",
            "pagesUrl": pages_url,
            "updatedAt": now_iso,
        }

    if not args.dry_run:
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        print(
            f"Done. Created {created_count} new repos, updated {updated_count} repos, "
            f"preserved {skipped_custom_count} custom repos. State saved to {STATE_PATH}."
        )


if __name__ == "__main__":
    main()

