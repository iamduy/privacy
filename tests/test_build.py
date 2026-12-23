"""Run with: python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(ROOT))

import build  # noqa: E402

PLAIN = {
    "name": "Quiet Game",
    "effective_date": "2026-01-05",
    "languages": ["en", "vi"],
    "services": [],
    "text": {
        "en": {"intro": "Quiet Game is a game.", "local_data": "Your progress and settings"},
        "vi": {"intro": "Quiet Game là một trò chơi.", "local_data": "Tiến độ và cài đặt"},
    },
}
OWN_EVENTS = {
    "en": {"summary": "EN summary.", "intro": "EN intro:", "items": ["EN own event;"]},
    "vi": {"summary": "VI summary.", "intro": "VI intro:", "items": ["VI own event;"]},
}


def with_analytics(game):
    game = json.loads(json.dumps(game))
    game["services"] = ["firebase_analytics", "admob"]
    for lang in game["languages"]:
        game["text"][lang]["services"] = {"firebase_analytics": OWN_EVENTS[lang]}
    return game


class Sandbox(unittest.TestCase):
    """A copy of the shared sources with only the games a test puts in."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.src = self.root / "src"
        shutil.copytree(SRC, self.src, ignore=shutil.ignore_patterns("games"))
        (self.src / "games").mkdir()

    def game(self, slug, data):
        (self.src / "games" / f"{slug}.json").write_text(json.dumps(data), "utf-8")

    def change(self, path, edit):
        file = self.src / path
        data = json.loads(file.read_text("utf-8"))
        edit(data)
        file.write_text(json.dumps(data), "utf-8")

    def pages(self):
        return build.render(build.load(self.root))

    def refused(self, *words):
        with self.assertRaises(build.ConfigError) as caught:
            self.pages()
        for word in words:
            self.assertIn(word, str(caught.exception))


class PublishedSite(unittest.TestCase):
    def test_committed_site_is_what_the_sources_say(self):
        self.assertEqual(build.problems(ROOT, build.outputs(build.load(ROOT), ROOT)), [])

    def test_every_game_has_a_page_in_each_of_its_languages(self):
        site = build.load(ROOT)
        pages = build.render(site)
        for game in site.games:
            for lang in game["languages"]:
                self.assertIn(f'<html lang="{lang}">', pages[f"{game['slug']}/{lang}.html"])


class Pages(Sandbox):
    def test_game_without_services_says_no_ads_and_offers_no_ad_choices(self):
        self.game("quiet-game", PLAIN)
        L = json.loads((SRC / "locales/en.json").read_text("utf-8"))
        page = self.pages()["quiet-game/en.html"]
        self.assertIn(L["summary"]["no_ads"], page)
        self.assertNotIn(L["choices"]["heading"], page)
        self.assertNotIn(L["children"]["ads"], page)
        for service in L["services"].values():
            self.assertNotIn(service["heading"], page)

    def test_defaults_come_from_site_json_and_a_game_may_replace_them(self):
        self.game("quiet-game", PLAIN)
        self.game("other-game", {**PLAIN, "name": "Other", "contact_email": "other@example.com", "min_age": 16})
        pages = self.pages()
        site = json.loads((SRC / "site.json").read_text("utf-8"))
        self.assertIn(f"mailto:{site['contact_email']}", pages["quiet-game/en.html"])
        self.assertIn("mailto:other@example.com", pages["other-game/en.html"])
        self.assertIn("children under 16", pages["other-game/en.html"])

    def test_a_game_tells_its_own_events_before_the_shared_ones(self):
        self.game("busy-game", with_analytics(PLAIN))
        L = json.loads((SRC / "locales/vi.json").read_text("utf-8"))
        page = self.pages()["busy-game/vi.html"]
        shared = L["services"]["firebase_analytics"]["items"][0]
        self.assertIn("VI summary.", page)
        self.assertIn("<p>VI intro:</p>", page)
        self.assertLess(page.index("VI own event;"), page.index(shared))
        self.assertIn(L["services"]["firebase_analytics"]["local_exception"], page)

    def test_services_appear_in_the_order_of_services_json(self):
        self.game("busy-game", with_analytics(PLAIN))
        L = json.loads((SRC / "locales/en.json").read_text("utf-8"))
        page = self.pages()["busy-game/en.html"]
        order = [page.index(f"<h2>{L['services'][s]['heading']}</h2>") for s in ("admob", "firebase_analytics")]
        choices = page.index(f"<h2>{L['choices']['heading']}</h2>")
        self.assertEqual(order, sorted(order))
        self.assertTrue(order[0] < choices < order[1])

    def test_new_service_needs_wording_only(self):
        wording = {"summary": "{name} sells extra levels.", "heading": "Purchases", "intro": "The store receives:",
                   "items": ["what you bought;"], "closing": "The store handles payment."}
        self.change("services.json", lambda s: s.update(store_billing={"kind": "other"}))
        for lang in ("en", "vi"):
            self.change(f"locales/{lang}.json", lambda L: L["services"].update(store_billing=wording))
        self.game("shop-game", {**PLAIN, "services": ["store_billing"]})
        L = json.loads((SRC / "locales/en.json").read_text("utf-8"))
        page = self.pages()["shop-game/en.html"]
        self.assertIn("<li>Quiet Game sells extra levels.</li>", page)
        self.assertIn("<h2>Purchases</h2>", page)
        self.assertIn(L["summary"]["no_ads"], page)
        self.assertNotIn(L["choices"]["heading"], page)

    def test_renamed_game_keeps_its_old_address(self):
        self.game("new-name", {**PLAIN, "old_slugs": ["old-name"], "legacy_root": True})
        pages = self.pages()
        self.assertIn("url=../new-name/vi.html", pages["old-name/vi.html"])
        self.assertIn("url=../new-name/index.html", pages["old-name/index.html"])
        self.assertIn("url=new-name/en.html", pages["en.html"])

    def test_not_found_page_links_by_full_address(self):
        self.game("quiet-game", PLAIN)
        page = self.pages()["404.html"]
        base = json.loads((SRC / "site.json").read_text("utf-8"))["base_url"]
        self.assertIn(f'href="{base}quiet-game/vi.html"', page)
        self.assertIn(f'href="{base}assets/style.css"', page)


class Refusals(Sandbox):
    def test_old_layout(self):
        self.game("quiet-game", {**PLAIN, "ads": None})
        self.refused("old layout")

    def test_unknown_key(self):
        self.game("quiet-game", {**PLAIN, "reset_progres_in_app": True})
        self.refused("unknown reset_progres_in_app")

    def test_unknown_service(self):
        self.game("quiet-game", {**PLAIN, "services": ["unity_ads"]})
        self.refused('unknown service "unity_ads"')

    def test_language_without_text(self):
        game = json.loads(json.dumps(PLAIN))
        del game["text"]["vi"]
        self.game("quiet-game", game)
        self.refused("text: missing vi")

    def test_language_without_shared_wording(self):
        self.game("quiet-game", {**PLAIN, "languages": ["en", "fr"]})
        self.refused('unknown language "fr"')

    def test_analytics_without_the_games_own_events(self):
        game = with_analytics(PLAIN)
        del game["text"]["vi"]["services"]["firebase_analytics"]["items"]
        self.game("busy-game", game)
        self.refused("text.vi.services.firebase_analytics: missing items")

    def test_analytics_wording_needs_the_ad_choices_section(self):
        game = with_analytics(PLAIN)
        game["services"] = ["firebase_analytics"]
        self.game("busy-game", game)
        self.refused("firebase_analytics", '"ads"')

    def test_own_wording_for_a_service_that_takes_none(self):
        game = json.loads(json.dumps(PLAIN))
        game["services"] = ["admob"]
        game["text"]["en"]["services"] = {"admob": {"summary": "We show nice ads."}}
        self.game("busy-game", game)
        self.refused("unknown admob")

    def test_consent_row_without_ads(self):
        self.game("quiet-game", {**PLAIN, "privacy_options_in_app": True})
        self.refused("privacy_options_in_app")

    def test_reset_label_that_would_never_show(self):
        game = json.loads(json.dumps(PLAIN))
        game["text"]["en"]["reset_label"] = "Start over"
        self.game("quiet-game", game)
        self.refused("reset_label: never shown")

    def test_bad_date_email_and_address(self):
        self.game("quiet-game", {**PLAIN, "effective_date": "05/01/2026"})
        self.refused("effective_date")
        self.game("quiet-game", {**PLAIN, "contact_email": "not an address"})
        self.refused("contact_email")
        (self.src / "games/quiet-game.json").unlink()
        self.game("Quiet_Game", PLAIN)
        self.refused("address")
        (self.src / "games/Quiet_Game.json").unlink()
        self.game("assets", PLAIN)
        self.refused("address")

    def test_two_games_on_one_address(self):
        self.game("first", {**PLAIN, "old_slugs": ["second"]})
        self.game("second", PLAIN)
        self.refused('address "second" is already used')

    def test_two_legacy_roots(self):
        self.game("first", {**PLAIN, "legacy_root": True})
        self.game("second", {**PLAIN, "legacy_root": True})
        self.refused("legacy_root")

    def test_key_written_twice(self):
        (self.src / "games/quiet-game.json").write_text('{"name": "A", "name": "B"}', "utf-8")
        self.refused('"name" appears twice')

    def test_languages_that_do_not_say_the_same_things(self):
        self.game("quiet-game", PLAIN)
        self.change("locales/vi.json", lambda L: L["children"].pop("ads"))
        self.refused("locales/vi.json: children", "not present in every language")

    def test_translation_that_lost_a_placeholder(self):
        self.game("quiet-game", PLAIN)
        self.change("locales/vi.json", lambda L: L["children"].update(body="Không hướng tới trẻ em."))
        self.refused("locales/vi.json: children.body", "placeholders")

    def test_service_without_wording(self):
        self.game("quiet-game", PLAIN)
        self.change("services.json", lambda s: s.update(unity_ads={"kind": "ads"}))
        self.refused("services.unity_ads has no wording")


class Check(Sandbox):
    def run_build(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build.main(list(args), root=self.root)

    def test_check_fails_until_the_pages_are_written_then_passes(self):
        self.game("quiet-game", PLAIN)
        self.assertEqual(self.run_build("--check"), 1)
        self.assertEqual(self.run_build(), 0)
        self.assertEqual(self.run_build("--check"), 0)

    def test_check_notices_a_hand_edited_page(self):
        self.game("quiet-game", PLAIN)
        self.run_build()
        (self.root / "docs/quiet-game/en.html").write_text("edited by hand", "utf-8")
        self.assertEqual(self.run_build("--check"), 1)

    def test_page_left_behind_by_a_removed_game_is_reported_not_deleted(self):
        self.game("quiet-game", PLAIN)
        self.game("gone-game", PLAIN)
        self.run_build()
        (self.src / "games/gone-game.json").unlink()
        self.assertEqual(self.run_build(), 1)
        self.assertTrue((self.root / "docs/gone-game/en.html").is_file())
        files = build.outputs(build.load(self.root), self.root)
        self.assertIn("docs/gone-game/en.html: no source", "\n".join(build.problems(self.root, files)))

    def test_assets_are_copied_and_a_changed_stylesheet_is_noticed(self):
        self.game("quiet-game", PLAIN)
        self.run_build()
        css = self.src / "assets/style.css"
        self.assertEqual((self.root / "docs/assets/style.css").read_bytes(), css.read_bytes())
        self.assertTrue((self.root / "docs/.nojekyll").is_file())
        css.write_text(css.read_text("utf-8") + "\nbody { margin: 0; }\n", "utf-8")
        self.assertEqual(self.run_build("--check"), 1)

    def test_stray_file_anywhere_in_the_site_is_reported(self):
        self.game("quiet-game", PLAIN)
        self.run_build()
        (self.root / "docs/quiet-game/notes.txt").write_text("left here by hand", "utf-8")
        self.assertEqual(self.run_build("--check"), 1)

    def test_broken_source_fails_without_writing(self):
        self.game("quiet-game", {**PLAIN, "services": ["nope"]})
        self.assertEqual(self.run_build(), 1)
        self.assertFalse((self.root / "docs").exists())


if __name__ == "__main__":
    unittest.main()
