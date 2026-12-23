#!/usr/bin/env python3
"""Generate the privacy policy site from the sources in src/ into docs/.

Sources (src/):
  site.json             address of the site and the defaults every game shares
  services.json         third-party services a game may declare, in page order
  locales/<lang>.json   wording shared by every game
  games/<slug>.json     one game: its facts and its own wording
  assets/               files copied to the site as they are

Site (docs/, committed, served by GitHub Pages; nothing in it is written by hand):
  <slug>/<lang>.html    policy of one game in one language
  <slug>/index.html     redirect to the game's first language
  <old_slug>/...        redirects from the earlier names of a renamed game
  en.html, vi.html, ... redirects for the one game marked "legacy_root"
  index.html            every game
  404.html              shown for any address that has no page
  assets/               copy of src/assets/

Usage:
  python3 build.py          write the site
  python3 build.py --check  write nothing; fail if docs/ differs from what src/ says
"""
from __future__ import annotations

import argparse
import html
import json
import re
import string
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SRC = "src"
OUT = "docs"
# Folders of the site that are not games, so no game may take their name.
RESERVED = {"assets"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
EMAIL = re.compile(r"[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+")

KINDS = ("ads", "crash_reporting", "analytics", "other")
SERVICE_FIELDS = ("summary", "heading", "intro", "items", "closing")
# Only these may come from a game; the heading and the closing paragraph are the same for every game.
GAME_FIELDS = ("summary", "intro", "items")


class ConfigError(Exception):
    """A source file says something the generator cannot publish."""


@dataclass
class Site:
    settings: dict
    services: dict
    locales: dict
    games: list


# ---------------------------------------------------------------- reading

def read_json(path: Path, root: Path):
    def no_repeats(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                raise ConfigError(f"{path.relative_to(root)}: \"{key}\" appears twice")
            seen[key] = value
        return seen

    try:
        return json.loads(path.read_text("utf-8"), object_pairs_hook=no_repeats)
    except FileNotFoundError:
        raise ConfigError(f"{path.relative_to(root)}: file is missing") from None
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path.relative_to(root)}: not valid JSON ({e})") from None


def keys(where: str, data, required=(), optional=()):
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected an object")
    missing = [k for k in required if k not in data]
    if missing:
        raise ConfigError(f"{where}: missing {', '.join(missing)}")
    unknown = [k for k in data if k not in required and k not in optional]
    if unknown:
        raise ConfigError(f"{where}: unknown {', '.join(unknown)}")


def text(where: str, value):
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}: expected some text")


def texts(where: str, value):
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{where}: expected a list of texts")
    for i, item in enumerate(value):
        text(f"{where}[{i}]", item)


def flag(where: str, value):
    if not isinstance(value, bool):
        raise ConfigError(f"{where}: expected true or false")


def age(where: str, value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 < value < 100:
        raise ConfigError(f"{where}: expected an age in years")


def email(where: str, value):
    if not isinstance(value, str) or not EMAIL.fullmatch(value):
        raise ConfigError(f"{where}: expected an email address")


def names(where: str, value, known=None, what="value"):
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ConfigError(f"{where}: expected a list of names")
    if len(set(value)) != len(value):
        raise ConfigError(f"{where}: lists a name twice")
    if known is not None:
        for x in value:
            if x not in known:
                raise ConfigError(f"{where}: unknown {what} \"{x}\" (known: {', '.join(known) or 'none'})")


def load_settings(root: Path) -> dict:
    settings = read_json(root / SRC / "site.json", root)
    keys("src/site.json", settings, required=("base_url", "developer", "contact_email", "min_age"))
    if not re.fullmatch(r"https://\S+/", str(settings["base_url"])):
        raise ConfigError("src/site.json: base_url must start with https:// and end with /")
    text("src/site.json: developer", settings["developer"])
    email("src/site.json: contact_email", settings["contact_email"])
    age("src/site.json: min_age", settings["min_age"])
    return settings


def load_services(root: Path) -> dict:
    services = read_json(root / SRC / "services.json", root)
    keys("src/services.json", services, optional=tuple(services))
    for sid, s in services.items():
        where = f"src/services.json: {sid}"
        if not SLUG.fullmatch(sid.replace("_", "-")):
            raise ConfigError(f"{where}: use lower-case letters, digits and _")
        keys(where, s, required=("kind",), optional=("game_text", "requires_kind"))
        if s["kind"] not in KINDS:
            raise ConfigError(f"{where}: kind must be one of {', '.join(KINDS)}")
        names(f"{where}: game_text", s.setdefault("game_text", []), GAME_FIELDS, "field")
        names(f"{where}: requires_kind", s.setdefault("requires_kind", []), KINDS, "kind")
    return services


def placeholders(value: str) -> set:
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


def same_shape(where: str, reference, other):
    """Every language says the same things: same keys, same list lengths, same {placeholders}."""
    if type(reference) is not type(other):
        raise ConfigError(f"{where}: differs in kind from the first language")
    if isinstance(reference, dict):
        if set(reference) != set(other):
            odd = sorted(set(reference) ^ set(other))
            raise ConfigError(f"{where}: {', '.join(odd)} not present in every language")
        for k in reference:
            same_shape(f"{where}.{k}", reference[k], other[k])
    elif isinstance(reference, list):
        if len(reference) != len(other):
            raise ConfigError(f"{where}: lists differ in length between languages")
        for i, (a, b) in enumerate(zip(reference, other)):
            same_shape(f"{where}[{i}]", a, b)
    elif isinstance(reference, str):
        if placeholders(reference) != placeholders(other):
            raise ConfigError(f"{where}: {{placeholders}} differ between languages")


def load_locales(root: Path, services: dict) -> dict:
    locales = {p.stem: read_json(p, root) for p in sorted((root / SRC / "locales").glob("*.json"))}
    if not locales:
        raise ConfigError("src/locales/: no language found")
    for lang, L in locales.items():
        where = f"src/locales/{lang}.json"
        keys(where, L, required=("lang_name", "date", "page", "summary", "local", "choices", "children", "changes",
                                 "contact", "index", "not_found", "services"))
        keys(f"{where}: date", L["date"], required=("format",), optional=("months",))
        try:
            format_date(L, "2000-01-31")
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise ConfigError(f"{where}: date cannot be written ({e!r})") from None
        names(f"{where}: services", list(L["services"]), list(services), "service")
        for sid, s in services.items():
            if sid not in L["services"]:
                raise ConfigError(f"{where}: services.{sid} has no wording")
            shared = [f for f in SERVICE_FIELDS if f not in s["game_text"] or f == "items"]
            extra = ("local_exception",) if s["kind"] == "analytics" else ()
            keys(f"{where}: services.{sid}", L["services"][sid], required=(*shared, *extra))
            texts(f"{where}: services.{sid}.items", L["services"][sid]["items"])
    first, *rest = locales
    for lang in rest:
        for section in locales[first]:
            if section != "date":
                same_shape(f"src/locales/{lang}.json: {section}", locales[first][section], locales[lang][section])
    return locales


def load_game(path: Path, root: Path, settings: dict, services: dict, locales: dict) -> dict:
    where = f"src/games/{path.name}"
    game = read_json(path, root)
    retired = [k for k in ("ads", "crash_reporting", "analytics") if isinstance(game, dict) and k in game]
    if retired:
        raise ConfigError(f"{where}: {', '.join(retired)} is the old layout; list the services under \"services\"")
    keys(where, game, required=("name", "effective_date", "languages", "services", "text"),
         optional=("developer", "contact_email", "min_age", "privacy_options_in_app", "reset_progress_in_app",
                   "legacy_root", "old_slugs"))
    if not SLUG.fullmatch(path.stem) or path.stem in RESERVED:
        raise ConfigError(f"{where}: the file name becomes the address; use lower-case letters, digits and -")
    game["slug"] = path.stem
    for k in ("developer", "contact_email", "min_age"):
        game.setdefault(k, settings[k])
    for k in ("privacy_options_in_app", "reset_progress_in_app", "legacy_root"):
        flag(f"{where}: {k}", game.setdefault(k, False))
    text(f"{where}: name", game["name"])
    text(f"{where}: developer", game["developer"])
    email(f"{where}: contact_email", game["contact_email"])
    age(f"{where}: min_age", game["min_age"])
    try:
        date.fromisoformat(game["effective_date"])
    except (TypeError, ValueError):
        raise ConfigError(f"{where}: effective_date must look like 2026-12-31") from None

    names(f"{where}: languages", game["languages"], list(locales), "language")
    if not game["languages"]:
        raise ConfigError(f"{where}: languages is empty")
    names(f"{where}: services", game["services"], list(services), "service")
    names(f"{where}: old_slugs", game.setdefault("old_slugs", []))
    for old in game["old_slugs"]:
        if not SLUG.fullmatch(old) or old in RESERVED:
            raise ConfigError(f"{where}: old_slugs \"{old}\" cannot be an address")

    kinds = {services[sid]["kind"] for sid in game["services"]}
    for sid in game["services"]:
        for kind in services[sid]["requires_kind"]:
            if kind not in kinds:
                raise ConfigError(f"{where}: the wording of {sid} refers to a section that only appears with a "
                                  f"service of kind \"{kind}\"; add one or extend the wording first")
    if game["privacy_options_in_app"] and "ads" not in kinds:
        raise ConfigError(f"{where}: privacy_options_in_app is only mentioned next to ads, and the game has none")

    keys(f"{where}: text", game["text"], required=tuple(game["languages"]))
    for lang, t in game["text"].items():
        at = f"{where}: text.{lang}"
        keys(at, t, required=("intro", "local_data"), optional=("reset_label", "services", "extra_sections"))
        text(f"{at}.intro", t["intro"])
        text(f"{at}.local_data", t["local_data"])
        if "reset_label" in t:
            text(f"{at}.reset_label", t["reset_label"])
            if not game["reset_progress_in_app"]:
                raise ConfigError(f"{at}.reset_label: never shown, because reset_progress_in_app is not true")
        own = {sid: services[sid]["game_text"] for sid in game["services"] if services[sid]["game_text"]}
        keys(f"{at}.services", t.get("services", {}), required=tuple(own))
        for sid, fields in own.items():
            keys(f"{at}.services.{sid}", t["services"][sid], required=tuple(fields))
            for f in fields:
                (texts if f == "items" else text)(f"{at}.services.{sid}.{f}", t["services"][sid][f])
        sections = t.get("extra_sections", [])
        if not isinstance(sections, list):
            raise ConfigError(f"{at}.extra_sections: expected a list")
        for i, sec in enumerate(sections):
            keys(f"{at}.extra_sections[{i}]", sec, required=("heading", "html"))
            text(f"{at}.extra_sections[{i}].heading", sec["heading"])
            text(f"{at}.extra_sections[{i}].html", sec["html"])
    counts = {len(t.get("extra_sections", [])) for t in game["text"].values()}
    if len(counts) > 1:
        raise ConfigError(f"{where}: extra_sections differ in number between languages")
    return game


def load(root: Path = ROOT) -> Site:
    settings = load_settings(root)
    services = load_services(root)
    locales = load_locales(root, services)
    games = [load_game(p, root, settings, services, locales) for p in sorted((root / SRC / "games").glob("*.json"))]

    taken = {}
    for g in games:
        for address in (g["slug"], *g["old_slugs"]):
            if address in taken:
                raise ConfigError(f"src/games/{g['slug']}.json: address \"{address}\" is already used by {taken[address]}")
            taken[address] = f"src/games/{g['slug']}.json"
    legacy = [g["slug"] for g in games if g["legacy_root"]]
    if len(legacy) > 1:
        raise ConfigError(f"legacy_root may be set for one game only, found {', '.join(legacy)}")
    return Site(settings, services, locales, games)


# ---------------------------------------------------------------- writing

def format_date(L: dict, iso: str) -> str:
    d = date.fromisoformat(iso)
    months = L["date"].get("months")
    return L["date"]["format"].format(day=d.day, month=d.month, year=d.year,
                                      month_name=months[d.month - 1] if months else d.month)


def head(lang, title, css=None, extra=""):
    link = f'\n  <link rel="stylesheet" href="{css}">' if css else ""
    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>{extra}{link}
</head>
"""


def redirect_page(target, title):
    extra = f'\n  <meta http-equiv="refresh" content="0; url={target}">\n  <link rel="canonical" href="{target}">'
    return head("en", title, extra=extra) + f"""<body>
  <p><a href="{target}">{html.escape(title)}</a></p>
</body>
</html>
"""


def bullet_list(items):
    return ["<ul>", *[f"  <li>{x}</li>" for x in items], "</ul>"]


def policy_page(site: Site, game: dict, lang: str) -> str:
    L = site.locales[lang]
    t = game["text"][lang]
    values = {
        "name": html.escape(game["name"]),
        "developer": html.escape(game["developer"]),
        "email": game["contact_email"],
        "date": format_date(L, game["effective_date"]),
        "min_age": game["min_age"],
        "local_data": t["local_data"],
        "reset_label": t.get("reset_label", L["local"]["reset_label"]),
    }

    def say(section, key):
        return L[section][key].format(**values)

    # The order of services.json is the order on the page, whatever order the game lists them in.
    used = []
    for sid, service in site.services.items():
        if sid not in game["services"]:
            continue
        shared = L["services"][sid]
        own = t.get("services", {}).get(sid, {})
        used.append({
            "kind": service["kind"],
            "summary": own.get("summary") or shared["summary"].format(**values),
            "heading": shared["heading"].format(**values),
            "intro": own.get("intro") or shared["intro"].format(**values),
            "items": [*own.get("items", []), *shared["items"]],
            "closing": shared["closing"].format(**values),
            "local_exception": shared.get("local_exception", "").format(**values),
        })
    ads = [s for s in used if s["kind"] == "ads"]

    others = [o for o in game["languages"] if o != lang]
    switch = " ".join(f'<a href="{o}.html" hreflang="{o}">{site.locales[o]["lang_name"]}</a>' for o in others)

    summary = [say("summary", "no_account"), say("summary", "no_collect")]
    summary += [s["summary"] for s in ads] or [say("summary", "no_ads")]
    summary += [s["summary"] for s in used if s["kind"] != "ads"]

    local = say("local", "body")
    if game["reset_progress_in_app"]:
        local += " " + say("local", "reset")
    for s in used:
        if s["local_exception"]:
            local += " " + s["local_exception"]

    out = [f'<span class="lang">{switch}</span>'] if switch else []
    out += [f"<h1>{say('page', 'h1')}</h1>",
            f'<p class="meta">{say("page", "meta")}</p>',
            "",
            f"<p>{t['intro']}</p>",
            "",
            f"<h2>{say('summary', 'heading')}</h2>",
            '<div class="card">',
            "  <ul>",
            *[f"    <li>{x}</li>" for x in summary],
            "  </ul>",
            "</div>",
            "",
            f"<h2>{say('local', 'heading')}</h2>",
            f"<p>{local}</p>"]

    for s in used:
        out += ["",
                f"<h2>{s['heading']}</h2>",
                f"<p>{s['intro']}</p>",
                *bullet_list(s["items"]),
                f"<p>{s['closing']}</p>"]
        if ads and s is ads[-1]:
            choices = [say("choices", "consent")] if game["privacy_options_in_app"] else []
            choices += [say("choices", "ios"), say("choices", "android")]
            out += ["",
                    f"<h2>{say('choices', 'heading')}</h2>",
                    *bullet_list(choices),
                    f"<p>{say('choices', 'decline')}</p>"]

    for sec in t.get("extra_sections", []):
        out += ["", f"<h2>{sec['heading']}</h2>", sec["html"]]

    children = say("children", "body") + (" " + say("children", "ads") if ads else "")
    out += ["",
            f"<h2>{say('children', 'heading')}</h2>", f"<p>{children}</p>",
            "",
            f"<h2>{say('changes', 'heading')}</h2>", f"<p>{say('changes', 'body')}</p>",
            "",
            f"<h2>{say('contact', 'heading')}</h2>", f"<p>{say('contact', 'body')}</p>"]

    body = "\n".join(f"  {line}" if line else "" for line in out)
    return head(lang, say("page", "title"), "../assets/style.css") + f"<body>\n<main>\n{body}\n</main>\n</body>\n</html>\n"


def game_list(site: Site, base: str = "") -> str:
    items = []
    for g in site.games:
        links = " · ".join(
            f'<a href="{base}{g["slug"]}/{lang}.html" hreflang="{lang}">{site.locales[lang]["lang_name"]}</a>'
            for lang in g["languages"])
        items.append(f"      <li><strong>{html.escape(g['name'])}</strong> — {links}</li>")
    return "\n".join(items)


def index_page(site: Site) -> str:
    L = site.locales["en"] if "en" in site.locales else next(iter(site.locales.values()))
    return head("en", L["index"]["title"], "assets/style.css") + f"""<body>
<main>
  <h1>{L['index']['h1']}</h1>
  <div class="card">
    <ul>
{game_list(site)}
    </ul>
  </div>
</main>
</body>
</html>
"""


def not_found_page(site: Site) -> str:
    # GitHub Pages serves this for any missing address, at any depth, so every link in it is absolute.
    base = site.settings["base_url"]
    title = " · ".join(L["not_found"]["title"] for L in site.locales.values())
    lines = "\n".join(f'  <p lang="{lang}">{L["not_found"]["body"]}</p>' for lang, L in site.locales.items())
    return head("en", title, f"{base}assets/style.css") + f"""<body>
<main>
  <h1>{html.escape(title)}</h1>
{lines}
  <div class="card">
    <ul>
{game_list(site, base)}
    </ul>
  </div>
</main>
</body>
</html>
"""


def render(site: Site) -> dict:
    """Every page of the site, as {path from the repository root: content}."""
    pages = {}
    for g in site.games:
        slug, title = g["slug"], f"{g['name']} Privacy Policy"
        for lang in g["languages"]:
            pages[f"{slug}/{lang}.html"] = policy_page(site, g, lang)
        pages[f"{slug}/index.html"] = redirect_page(f"{g['languages'][0]}.html", title)
        if g["legacy_root"]:
            for lang in g["languages"]:
                pages[f"{lang}.html"] = redirect_page(f"{slug}/{lang}.html", title)
        for old in g["old_slugs"]:
            for page in [*g["languages"], "index"]:
                pages[f"{old}/{page}.html"] = redirect_page(f"../{slug}/{page}.html", title)
    pages["index.html"] = index_page(site)
    pages["404.html"] = not_found_page(site)
    return pages


def outputs(site: Site, root: Path) -> dict:
    """Every file of the site, as {path inside docs/: bytes}."""
    files = {path: content.encode("utf-8") for path, content in render(site).items()}
    files[".nojekyll"] = b""  # the pages are finished HTML; GitHub must not run them through Jekyll
    assets = root / SRC / "assets"
    for file in sorted(assets.rglob("*")):
        if file.is_file() and not file.name.startswith("."):
            files[f"assets/{file.relative_to(assets).as_posix()}"] = file.read_bytes()
    return files


def published(root: Path) -> set:
    out = root / OUT
    return {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file() and p.name != ".DS_Store"}


def problems(root: Path, files: dict) -> list:
    """What makes docs/ differ from what the sources say."""
    found = []
    for path, content in sorted(files.items()):
        file = root / OUT / path
        if not file.is_file():
            found.append(f"{OUT}/{path}: not written yet")
        elif file.read_bytes() != content:
            found.append(f"{OUT}/{path}: out of date")
    for path in sorted(published(root) - set(files)):
        found.append(f"{OUT}/{path}: no source produces this file any more. If it was a published address, "
                     f"keep it alive with \"old_slugs\"; otherwise delete the file")
    return found


def main(argv=None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Generate the privacy policy site into docs/.")
    parser.add_argument("--check", action="store_true", help="write nothing; fail if docs/ is out of date")
    args = parser.parse_args(argv)
    try:
        site = load(root)
        files = outputs(site, root)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if not args.check:
        for path, content in files.items():
            file = root / OUT / path
            if not file.is_file() or file.read_bytes() != content:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(content)
                print("wrote", f"{OUT}/{path}")
    found = problems(root, files)
    for line in found:
        print(f"error: {line}", file=sys.stderr)
    if found and args.check:
        print("Run python3 build.py and commit what it writes.", file=sys.stderr)
    if not found:
        print(f"{len(site.games)} games, {len(files)} files in {OUT}/: up to date")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
