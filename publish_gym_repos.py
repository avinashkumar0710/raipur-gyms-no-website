import argparse
import base64
import datetime
import json
import os
import re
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


def sanitize_repo_name(slug):
    name = KNOWN_REPO_ALIASES.get(slug, slug).strip()
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip(".-")
    if not name:
        name = "gym-website"
    return name[:100].rstrip(".-") or "gym-website"


def _retry_sleep_seconds(headers, attempt):
    if headers:
        retry_after = headers.get("Retry-After")
        if retry_after:
            try:
                return max(1.0, min(float(retry_after), 120.0))
            except ValueError:
                pass
        remaining = headers.get("X-RateLimit-Remaining")
        reset_at = headers.get("X-RateLimit-Reset")
        if remaining == "0" and reset_at:
            try:
                wait = float(reset_at) - time.time() + 1.0
                if 0 < wait <= 120.0:
                    return wait
            except ValueError:
                pass
    return min(2 ** (attempt + 1), 60)


def api_request(method, path, token, payload=None, retries=5):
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
            msg_lower = str(parsed.get("message", "")).lower()
            is_rate_limit = (
                e.code == 429
                or (
                    e.code == 403
                    and ("rate limit" in msg_lower or "abuse" in msg_lower or (e.headers and e.headers.get("Retry-After")))
                )
            )
            if (is_rate_limit or e.code in (500, 502, 503, 504)) and attempt + 1 < retries:
                delay = _retry_sleep_seconds(e.headers, attempt)
                print(f"GitHub API {e.code} on {method} {path}; retrying in {delay:.1f}s...")
                time.sleep(delay)
                continue
            return e.code, parsed
        except urllib.error.URLError:
            if attempt + 1 < retries:
                time.sleep(min(2 ** (attempt + 1), 30))
                continue
            raise
    return 0, {"message": "Exhausted retries"}


def repo_exists(owner, repo_name, token):
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}", token)
    return status == 200, data


def create_repo(owner, repo_name, description, homepage, token, delay=0.3):
    payload = {
        "name": repo_name,
        "description": description[:350],
        "homepage": homepage,
        "private": False,
        "auto_init": True,
    }
    status, data = api_request("POST", "/user/repos", token, payload)
    if status in (200, 201):
        time.sleep(max(1.0, delay))
        return data, True
    if status == 422:
        exists, existing_info = repo_exists(owner, repo_name, token)
        if exists:
            return existing_info, False
    if status == 403:
        raise RuntimeError(
            f"HTTP 403 creating repo {repo_name}: ensure GH_PAT has 'repo' scope (classic) "
            f"or Administration/Contents/Pages read+write permissions (fine-grained). Details: {data}"
        )
    raise RuntimeError(f"Failed to create repo {repo_name}: HTTP {status} {data}")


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


def upsert_file(owner, repo_name, path, content_text, message, token, delay=0.3):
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
            if delay > 0:
                time.sleep(delay)
            return True
        if put_status in (404, 409, 422) and attempt < 3:
            time.sleep(1.5 * (attempt + 1))
            continue
        if put_status == 403:
            raise RuntimeError(
                f"HTTP 403 uploading {path} to {owner}/{repo_name}: token lacks write access to this repository "
                f"(add a GH_PAT secret with 'repo' scope or Administration/Contents/Pages write access). Details: {put_data}"
            )
        raise RuntimeError(f"Failed to upload {path} to {owner}/{repo_name}: HTTP {put_status} {put_data}")
    return False


def ensure_pages(owner, repo_name, branch, token, has_pages=False, delay=0.3):
    fallback_url = f"https://{owner}.github.io/{repo_name}/"
    if has_pages:
        return fallback_url
    status, data = api_request("GET", f"/repos/{owner}/{repo_name}/pages", token)
    if status == 200 and isinstance(data, dict):
        return data.get("html_url") or fallback_url

    payload = {"source": {"branch": branch, "path": "/"}}
    for attempt in range(2):
        post_status, post_data = api_request("POST", f"/repos/{owner}/{repo_name}/pages", token, payload)
        if post_status in (200, 201, 409):
            if delay > 0 and post_status in (200, 201):
                time.sleep(delay)
            return (post_data.get("html_url") if isinstance(post_data, dict) else None) or fallback_url
        if post_status in (404, 422) and attempt == 0:
            time.sleep(1.5)
            continue
        print(f"Warning: could not enable Pages on {owner}/{repo_name}: HTTP {post_status} {post_data}")
        break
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
    )


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)


def write_step_summary(total, created_count, updated_count, skipped_custom, failed):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    lines = [
        "### Individual Gym Repository Sync",
        "",
        f"- **Total gyms processed:** {total}",
        f"- **New repos created:** {created_count}",
        f"- **Existing repos updated:** {updated_count}",
        f"- **Custom app repos preserved:** {skipped_custom}",
        f"- **Failed:** {len(failed)}",
    ]
    if failed:
        lines.append("")
        lines.append("#### Failures")
        for slug, err in failed[:20]:
            lines.append(f"- `{slug}`: {err}")
    with open(summary_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Create/update standalone GitHub repositories for every gym.")
    parser.add_argument("--owner", default=DEFAULT_OWNER, help="GitHub username/owner")
    parser.add_argument("--limit", type=int, default=0, help="Max new repos to create in one run (0 = unlimited)")
    parser.add_argument("--delay", type=float, default=0.3, help="Seconds to pause between GitHub write calls")
    parser.add_argument("--slug", default="", help="Only publish a single gym slug")
    parser.add_argument("--only-missing", action="store_true", help="Only create repos that do not exist yet")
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
    skipped_custom = 0
    failed = []
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    try:
        for idx, rec in enumerate(records, start=1):
            slug = rec["slug"]
            repo_name = sanitize_repo_name(slug)
            pages_url = f"https://{args.owner}.github.io/{repo_name}/"

            if args.dry_run:
                print(f"[DRY RUN] Would sync {rec['name']} -> https://github.com/{args.owner}/{repo_name}")
                continue

            try:
                created = False
                changed = False
                exists, repo_info = repo_exists(args.owner, repo_name, token)
                if not exists:
                    if args.limit > 0 and created_count >= args.limit:
                        print(f"Reached daily limit ({args.limit} new repos); skipping creation for {repo_name}.")
                        continue
                    desc = f"{rec['name']} - Gym website ({rec['area']}, Raipur)"
                    repo_info, created = create_repo(
                        args.owner, repo_name, desc, pages_url, token, delay=args.delay
                    )
                    if created:
                        created_count += 1
                        print(f"Created repo: {args.owner}/{repo_name}")
                elif args.only_missing:
                    prev = state.get(slug, {})
                    state[slug] = {
                        "repo": f"{args.owner}/{repo_name}",
                        "repoUrl": f"https://github.com/{args.owner}/{repo_name}",
                        "pagesUrl": prev.get("pagesUrl", pages_url),
                        "custom": prev.get("custom", False),
                        "updatedAt": prev.get("updatedAt", now_iso),
                    }
                    continue

                default_branch = (repo_info or {}).get("default_branch") or "main"
                has_pages = bool((repo_info or {}).get("has_pages"))
                custom, reason = is_custom_repo(args.owner, repo_name, token)
                if custom:
                    skipped_custom += 1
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
                        delay=args.delay,
                    )
                    changed_readme = upsert_file(
                        args.owner,
                        repo_name,
                        "README.md",
                        make_readme(rec, pages_url),
                        f"Update README for {rec['name']}",
                        token,
                        delay=args.delay,
                    )
                    changed_nojekyll = upsert_file(
                        args.owner,
                        repo_name,
                        ".nojekyll",
                        "",
                        "Add .nojekyll for GitHub Pages",
                        token,
                        delay=args.delay,
                    )
                    pages_url = ensure_pages(
                        args.owner,
                        repo_name,
                        default_branch,
                        token,
                        has_pages=has_pages,
                        delay=args.delay,
                    )
                    changed = changed_html or changed_readme or changed_nojekyll
                    if changed:
                        updated_count += 1
                        print(f"Uploaded website to https://github.com/{args.owner}/{repo_name} ({pages_url})")

                prev = state.get(slug, {})
                new_repo = f"{args.owner}/{repo_name}"
                new_repo_url = f"https://github.com/{args.owner}/{repo_name}"
                meta_unchanged = (
                    prev.get("repo") == new_repo
                    and prev.get("repoUrl") == new_repo_url
                    and prev.get("pagesUrl") == pages_url
                    and prev.get("custom") == custom
                )
                updated_at = prev.get("updatedAt", now_iso) if (not created and not changed and meta_unchanged) else now_iso

                state[slug] = {
                    "repo": new_repo,
                    "repoUrl": new_repo_url,
                    "pagesUrl": pages_url,
                    "custom": custom,
                    "updatedAt": updated_at,
                }
                if idx % 10 == 0:
                    save_state(state)
            except Exception as exc:
                failed.append((slug, str(exc)))
                print(f"Error syncing {slug} ({args.owner}/{repo_name}): {exc}")
    finally:
        if not args.dry_run and state:
            save_state(state)
            print(
                f"Done. Created {created_count} new repos, updated {updated_count} repos, "
                f"preserved {skipped_custom} custom repos, failed {len(failed)}. State saved to {STATE_PATH}."
            )
        if not args.dry_run:
            write_step_summary(len(records), created_count, updated_count, skipped_custom, failed)

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
