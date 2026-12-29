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
GENERATOR_MARKER = "<!-- generated-by: raipur-gyms-publisher -->"

# Existing custom-named repos already created by the owner on GitHub
KNOWN_REPO_ALIASES = {
    "power-blaze-gym": "power_blaze_gym",
    "p1-fitness": "P1fitness",
    "j7-fitness-raipur": "j7fitnewss",
    "saicus-fitness-vip-chowk-branch": "saicus-fitness-raipur",
    "dev-fitness-gym": "dev-fitness-raipur",
    "sky-fit-gym": "skyfitgym",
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


def api_request(method, path, token, payload=None, retries=3):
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

    for attempt in range(retries):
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
            if e.code in (429, 500, 502, 503) and attempt + 1 < retries:
                time.sleep(2 ** attempt)
                continue
            return e.code, parsed
        except urllib.error.URLError:
            if attempt + 1 < retries:
                time.sleep(2 ** attempt)
                continue
            raise


def repo_exists(owner, repo_name, token):
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}", token)
    return status == 200, data


def create_repo(repo_name, description, homepage, token):
    payload = {
        "name": repo_name,
        "description": description[:350],
        "homepage": homepage,
        "private": False,
        "auto_init": True,
    }
    status, data = api_request("POST", "/user/repos", token, payload)
    if status == 422:
        # Handle race condition or case-variant repo that already exists
        owner = (data.get("owner") or {}).get("login") if isinstance(data, dict) else None
        if not owner:
            _, user_data = api_request("GET", "/user", token)
            owner = (user_data or {}).get("login") if isinstance(user_data, dict) else DEFAULT_OWNER
        exists, existing_info = repo_exists(owner or DEFAULT_OWNER, repo_name, token)
        if exists:
            return existing_info
    if status not in (200, 201):
        raise RuntimeError(f"Failed to create repo {repo_name}: HTTP {status} {data}")
    time.sleep(1.0)
    return data


def is_custom_repo(owner, repo_name, token):
    for marker_file in ("package.json", "styles.css", "vite.config.ts", "vercel.json", "src"):
        status, _ = api_request("GET", f"/repos/{owner}/{repo_name}/contents/{marker_file}", token)
        if status == 200:
            return True, f"has {marker_file}"
    idx_status, idx_data = api_request("GET", f"/repos/{owner}/{repo_name}/contents/index.html", token)
    if idx_status == 200 and isinstance(idx_data, dict):
        content_b64 = (idx_data.get("content") or "").replace("\n", "")
        if content_b64:
            decoded = base64.b64decode(content_b64).decode("utf-8", errors="replace")
            if GENERATOR_MARKER not in decoded:
                return True, "has custom index.html"
    return False, ""


def upsert_file(owner, repo_name, path, content_text, message, token):
    encoded = base64.b64encode(content_text.encode("utf-8")).decode("ascii")
    for attempt in range(3):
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
        if put_status in (404, 409) and attempt < 2:
            time.sleep(1.5 * (attempt + 1))
            continue
        raise RuntimeError(f"Failed to upload {path} to {owner}/{repo_name}: HTTP {put_status} {put_data}")
    return False


def ensure_pages(owner, repo_name, branch, token):
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}/pages", token)
    if status == 200:
        return data.get("html_url") or f"https://{owner}.github.io/{repo_name}/"
    payload = {"source": {"branch": branch, "path": "/"}}
    for attempt in range(3):
        post_status, post_data = api_request("POST", f"/repos/{owner}/{repo_name}/pages", token, payload)
        if post_status in (200, 201, 409):
            return (post_data.get("html_url") if isinstance(post_data, dict) else None) or f"https://{owner}.github.io/{repo_name}/"
        if post_status in (404, 422) and attempt < 2:
            time.sleep(1.5 * (attempt + 1))
            continue
        print(f"Warning: could not enable Pages on {owner}/{repo_name}: HTTP {post_status} {post_data}")
        break
    return f"https://{owner}.github.io/{repo_name}/"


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
    )


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def write_step_summary(lines):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    with open(summary_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Create/update standalone GitHub repositories for every gym.")
    parser.add_argument("--owner", default=DEFAULT_OWNER, help="GitHub username/owner")
    parser.add_argument("--limit", type=int, default=0, help="Max new repos to create in one run (0 = unlimited)")
    parser.add_argument("--slug", default="", help="Only publish a single gym slug")
    parser.add_argument("--only-missing", action="store_true", help="Only create repos that do not exist yet")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any gym repo fails to publish")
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
    failed_repos = []
    scope_error = False
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    try:
        for idx, rec in enumerate(records, start=1):
            slug = rec["slug"]
            repo_name = KNOWN_REPO_ALIASES.get(slug, slug)
            pages_url = f"https://{args.owner}.github.io/{repo_name}/"

            if args.dry_run:
                print(f"[DRY RUN] Would sync {rec['name']} -> https://github.com/{args.owner}/{repo_name}")
                continue

            try:
                exists, repo_info = repo_exists(args.owner, repo_name, token)
                if not exists:
                    if args.limit > 0 and created_count >= args.limit:
                        print(f"Reached daily limit ({args.limit} new repos); stopping.")
                        break
                    desc = f"{rec['name']} - Gym website ({rec['area']}, Raipur)"
                    repo_info = create_repo(repo_name, desc, pages_url, token)
                    created_count += 1
                    print(f"Created repo: {args.owner}/{repo_name}")
                elif args.only_missing:
                    state[slug] = {
                        "repo": f"{args.owner}/{repo_name}",
                        "repoUrl": f"https://github.com/{args.owner}/{repo_name}",
                        "pagesUrl": pages_url,
                        "updatedAt": state.get(slug, {}).get("updatedAt", now_iso),
                    }
                    continue

                default_branch = (repo_info or {}).get("default_branch") or "main"
                custom, reason = is_custom_repo(args.owner, repo_name, token)
                if custom:
                    skipped_custom_count += 1
                    print(f"Skipped overwriting custom app repo: {args.owner}/{repo_name} ({reason})")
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
                if idx % 10 == 0:
                    save_state(state)
            except Exception as exc:
                msg = str(exc)
                failed_repos.append((f"{args.owner}/{repo_name}", msg))
                print(f"Error syncing {args.owner}/{repo_name}: {msg}")
                if "Resource not accessible by integration" in msg or "HTTP 403" in msg:
                    scope_error = True
                    print(
                        "Token lacks permission to create/write other repositories. "
                        "Use a classic PAT with 'repo' scope (or fine-grained PAT with Administration + Contents read/write across all repos) as GH_PAT."
                    )
                    break
    finally:
        if not args.dry_run and state:
            save_state(state)
        if not args.dry_run:
            print(
                f"Done. Created {created_count} new repos, updated {updated_count} repos, "
                f"skipped {skipped_custom_count} custom repos, failed {len(failed_repos)} repos."
            )
            summary_lines = [
                "### Individual Gym GitHub Repositories",
                f"- **Created:** {created_count}",
                f"- **Updated:** {updated_count}",
                f"- **Skipped custom repos:** {skipped_custom_count}",
                f"- **Failed:** {len(failed_repos)}",
            ]
            if scope_error:
                summary_lines.append(
                    "- **Action required:** `GH_PAT` lacks permission to create/write other repositories. "
                    "Use a classic PAT with `repo` scope (or fine-grained PAT with **All repositories** + **Administration: Read & write** + **Contents: Read & write**)."
                )
            elif failed_repos:
                summary_lines.append("- **Failures:** " + ", ".join(r for r, _ in failed_repos[:10]))
            write_step_summary(summary_lines)

    if args.strict and failed_repos:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
