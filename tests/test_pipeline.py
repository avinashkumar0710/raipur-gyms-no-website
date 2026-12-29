import base64
import json
import os
import tempfile
import unittest
from unittest import mock

import generate_sites
import publish_gym_repos


class TestGenerateSites(unittest.TestCase):
    def test_load_records_unique_slugs_and_details(self):
        gyms, details, records = generate_sites.load_records()
        self.assertGreaterEqual(len(records), 52)
        slugs = [r["slug"] for r in records]
        self.assertEqual(len(slugs), len(set(slugs)), "Duplicate slugs found")
        for g in gyms:
            self.assertIn(g["_slug"], details, f"Missing details for {g['_slug']}")
        for r in records:
            self.assertTrue(r["name"])
            self.assertTrue(r["address"])
            self.assertTrue(r["mapsUrl"].startswith("https://"))

    def test_load_records_enriches_published_repos(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pub_path = os.path.join(tmpdir, "published_repos.json")
            with open(pub_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "mj-fitness": {
                            "repo": "avinashkumar0710/mj-fitness",
                            "repoUrl": "https://github.com/avinashkumar0710/mj-fitness",
                            "pagesUrl": "https://avinashkumar0710.github.io/mj-fitness/",
                        }
                    },
                    f,
                )
            _, _, records = generate_sites.load_records(published_repos_path=pub_path)
        mj = next(r for r in records if r["slug"] == "mj-fitness")
        self.assertEqual(mj["repoUrl"], "https://github.com/avinashkumar0710/mj-fitness")
        self.assertEqual(mj["pagesUrl"], "https://avinashkumar0710.github.io/mj-fitness/")

    def test_render_standalone_site_has_marker_and_json_ld(self):
        _, _, records = generate_sites.load_records()
        rec = records[0]
        html_doc = generate_sites.render_standalone_site(rec, include_directory_link=False)
        self.assertIn(publish_gym_repos.GENERATOR_MARKER, html_doc)
        self.assertIn('<script type="application/ld+json">', html_doc)
        self.assertIn(generate_sites.esc(rec["name"]), html_doc)
        self.assertNotIn("../../index.html", html_doc)

    def test_make_sitemap_contains_all_urls(self):
        _, _, records = generate_sites.load_records()
        sitemap = generate_sites.make_sitemap(records)
        self.assertIn(f"{generate_sites.SITE_BASE_URL}/", sitemap)
        self.assertIn(f"{generate_sites.SITE_BASE_URL}/websites/", sitemap)
        for r in records:
            self.assertIn(f"{generate_sites.SITE_BASE_URL}/{r['slug']}.html", sitemap)
            self.assertIn(f"{generate_sites.SITE_BASE_URL}/websites/{r['slug']}/", sitemap)


class TestPublishGymRepos(unittest.TestCase):
    def test_sanitize_repo_name_uses_aliases_and_strips_invalid_chars(self):
        self.assertEqual(publish_gym_repos.sanitize_repo_name("power-blaze-gym"), "power_blaze_gym")
        self.assertEqual(publish_gym_repos.sanitize_repo_name("p1-fitness"), "P1fitness")
        self.assertEqual(publish_gym_repos.sanitize_repo_name("my gym!@#"), "my-gym")

    def test_is_custom_repo_detects_custom_markers(self):
        def fake_api(method, path, token, payload=None, retries=5):
            if path.endswith("/contents/package.json"):
                return 200, {"name": "package.json"}
            return 404, {}

        with mock.patch.object(publish_gym_repos, "api_request", side_effect=fake_api):
            custom, reason = publish_gym_repos.is_custom_repo("owner", "repo", "tok")
        self.assertTrue(custom)
        self.assertEqual(reason, "has package.json")

    def test_is_custom_repo_allows_generated_or_readme_only_repo(self):
        encoded = base64.b64encode(
            f"<!DOCTYPE html>{publish_gym_repos.GENERATOR_MARKER}<html></html>".encode("utf-8")
        ).decode("ascii")

        def fake_api(method, path, token, payload=None, retries=5):
            if path.endswith("/contents/index.html"):
                return 200, {"content": encoded}
            return 404, {}

        with mock.patch.object(publish_gym_repos, "api_request", side_effect=fake_api):
            custom, reason = publish_gym_repos.is_custom_repo("owner", "repo", "tok")
        self.assertFalse(custom)
        self.assertEqual(reason, "")

    def test_main_continues_after_single_repo_failure_and_preserves_unchanged_timestamp(self):
        sample_records = [
            {
                "slug": "gym-one",
                "name": "Gym One",
                "area": "Raipur",
                "address": "Addr 1",
                "rating": "4.8",
                "reviews": "10",
                "phone": "",
                "price": "",
                "mapsUrl": "https://maps.google.com/?q=1",
                "embedUrl": "https://maps.google.com/?q=1&output=embed",
                "about": "About 1",
                "highlights": [],
                "hours": [],
                "note": "",
                "badge": "Raipur gym",
                "whatsappUrl": "",
            },
            {
                "slug": "gym-two",
                "name": "Gym Two",
                "area": "Raipur",
                "address": "Addr 2",
                "rating": "4.9",
                "reviews": "20",
                "phone": "",
                "price": "",
                "mapsUrl": "https://maps.google.com/?q=2",
                "embedUrl": "https://maps.google.com/?q=2&output=embed",
                "about": "About 2",
                "highlights": [],
                "hours": [],
                "note": "",
                "badge": "Raipur gym",
                "whatsappUrl": "",
            },
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = os.path.join(tmpdir, "published_repos.json")
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "gym-two": {
                            "repo": "owner/gym-two",
                            "repoUrl": "https://github.com/owner/gym-two",
                            "pagesUrl": "https://owner.github.io/gym-two/",
                            "custom": False,
                            "updatedAt": "2026-01-01T00:00:00+00:00",
                        }
                    },
                    f,
                )

            def fake_repo_exists(owner, repo_name, token):
                return True, {"default_branch": "main", "has_pages": True}

            def fake_is_custom(owner, repo_name, token):
                return False, ""

            def fake_upsert(owner, repo_name, path, content_text, message, token, delay=0.3):
                if repo_name == "gym-one":
                    raise RuntimeError("Simulated HTTP 500")
                return False

            with (
                mock.patch.object(publish_gym_repos, "STATE_PATH", state_file),
                mock.patch.object(publish_gym_repos, "resolve_token", return_value="fake-token"),
                mock.patch.object(publish_gym_repos, "load_records", return_value=([], {}, sample_records)),
                mock.patch.object(publish_gym_repos, "repo_exists", side_effect=fake_repo_exists),
                mock.patch.object(publish_gym_repos, "is_custom_repo", side_effect=fake_is_custom),
                mock.patch.object(publish_gym_repos, "upsert_file", side_effect=fake_upsert),
                mock.patch.object(publish_gym_repos, "ensure_pages", return_value="https://owner.github.io/gym-two/"),
                mock.patch("sys.argv", ["publish_gym_repos.py", "--owner", "owner", "--delay", "0"]),
            ):
                with self.assertRaises(SystemExit) as ctx:
                    publish_gym_repos.main()
                self.assertEqual(ctx.exception.code, 1)

            with open(state_file, encoding="utf-8") as f:
                saved = json.load(f)
            self.assertNotIn("gym-one", saved)
            self.assertIn("gym-two", saved)
            self.assertEqual(saved["gym-two"]["updatedAt"], "2026-01-01T00:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
