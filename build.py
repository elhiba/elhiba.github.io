#!/usr/bin/env python3
"""Builds the developer site from apps.json.

For every app in apps.json it writes:
    /<slug>/            app page with all its links
    /<slug>/privacy/    privacy policy (templates/privacy.md, or policies/<slug>/privacy.md if present)
    /<slug>/support/    support page with contact and FAQ
and for the whole site:
    /                   list of apps
    /app-ads.txt        only when admob_publisher_id is set
    /links.json         every generated link, for copying into store listings

Usage:  python3 build.py [output_dir]     (default: dist)
No dependencies beyond the Python standard library.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"

CSS = """
:root{color-scheme:light dark;--bg:#fffdf7;--fg:#10212b;--muted:#51636d;--accent:#b4442f;--card:#f4efe2;--line:#e2dccb}
@media(prefers-color-scheme:dark){:root{--bg:#0f2a33;--fg:#f6f1e3;--muted:#a9bcc4;--accent:#ffc22e;--card:#183a45;--line:#27505c}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:44rem;margin:0 auto;padding:2rem 1.25rem 4rem}
h1{font-size:1.9rem;line-height:1.2;margin:0 0 1rem}
h2{font-size:1.25rem;margin:2.2rem 0 .5rem}
a{color:var(--accent)}
nav{font-size:.95rem;margin-bottom:2rem}
nav a{margin-right:1rem}
ul{padding-left:1.3rem}
li{margin:.3rem 0}
.card{display:block;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:1rem 1.2rem;margin:1rem 0;text-decoration:none;color:inherit}
.card strong{display:block;font-size:1.15rem}
.muted{color:var(--muted)}
footer{margin-top:3rem;padding-top:1rem;border-top:1px solid var(--line);font-size:.9rem;color:var(--muted)}
"""


def esc(text):
    return html.escape(str(text), quote=True)


def inline(text):
    """Escapes text, then applies **bold**, mail addresses and bare links."""
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(https?://[^\s<]+[^\s<.,;:)])", r'<a href="\1">\1</a>', out)
    out = re.sub(r"(?<![\w/\">])([\w.+-]+@[\w-]+\.[\w.-]+\w)", r'<a href="mailto:\1">\1</a>', out)
    return out


def markdown(text):
    """A small subset of Markdown: #/## headings, - lists, paragraphs."""
    parts, items = [], []

    def flush():
        if items:
            parts.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items.clear()

    for block in re.split(r"\n\s*\n", text.strip()):
        for line in block.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("- "):
                items.append(inline(line[2:]))
                continue
            flush()
            if line.startswith("## "):
                parts.append(f"<h2>{inline(line[3:])}</h2>")
            elif line.startswith("# "):
                parts.append(f"<h1>{inline(line[2:])}</h1>")
            else:
                parts.append(f"<p>{inline(line)}</p>")
        flush()
    return "\n".join(parts)


def fill(template, values, flags):
    """{{NAME}} values and {{#FLAG}}...{{/FLAG}} sections kept only when the flag is true."""
    for flag, on in flags.items():
        pattern = re.compile(r"\{\{#" + flag + r"\}\}(.*?)\{\{/" + flag + r"\}\}", re.S)
        template = pattern.sub((lambda m: m.group(1)) if on else "", template)
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))
    left = re.findall(r"\{\{[#/]?\w+\}\}", template)
    if left:
        raise SystemExit(f"Unfilled template fields: {sorted(set(left))}")
    return template


def page(title, body, nav, dev):
    links = "".join(f'<a href="{esc(href)}">{esc(label)}</a>' for label, href in nav)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
<nav>{links}</nav>
{body}
<footer>{esc(dev["name"])} · <a href="mailto:{esc(dev["email"])}">{esc(dev["email"])}</a></footer>
</main>
</body>
</html>
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def check(config):
    dev = config["developer"]
    for key in ("name", "email", "site"):
        if not dev.get(key):
            raise SystemExit(f"developer.{key} is missing in apps.json")
    seen = set()
    for app in config["apps"]:
        for key in ("slug", "name", "package", "effective_date", "min_age"):
            if not app.get(key):
                raise SystemExit(f"App is missing '{key}': {app.get('name') or app}")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", app["slug"]):
            raise SystemExit(f"Bad slug '{app['slug']}': use lower-case letters, digits and dashes")
        if app["slug"] in seen:
            raise SystemExit(f"Duplicate slug '{app['slug']}'")
        seen.add(app["slug"])
    pub = config.get("admob_publisher_id", "")
    if pub and not re.fullmatch(r"pub-\d{16}", pub):
        raise SystemExit("admob_publisher_id must look like pub-1234567890123456")


def build():
    config = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    check(config)
    dev = config["developer"]
    site = dev["site"].rstrip("/")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    write(OUT / ".nojekyll", "")

    links = {"site": site + "/", "apps": {}}
    cards = []
    for app in config["apps"]:
        slug, name = app["slug"], app["name"]
        base = f"{site}/{slug}/"
        nav = [("All apps", "/"), (name, f"/{slug}/"), ("Privacy", f"/{slug}/privacy/"), ("Support", f"/{slug}/support/")]

        custom = ROOT / "policies" / slug / "privacy.md"
        template = (custom if custom.exists() else ROOT / "templates" / "privacy.md").read_text(encoding="utf-8")
        policy = fill(
            template,
            {
                "APP": name,
                "DATE": app["effective_date"],
                "PLATFORM": app.get("platform", "Android"),
                "DEV": dev["name"],
                "EMAIL": dev["email"],
                "AGE": app["min_age"],
                "STORED": "\n".join("- " + item for item in app.get("stored_on_device", ["your settings"])),
                "OFFLINE": app.get("offline_note", "Ads are not loaded while you are offline."),
            },
            {"ADS": bool(app.get("ads"))},
        )
        write(OUT / slug / "privacy" / "index.html", page(f"Privacy Policy · {name}", markdown(policy), nav, dev))

        faq = "".join(f"<h2>{esc(q)}</h2><p>{inline(a)}</p>" for q, a in app.get("faq", []))
        support = (
            f"<h1>{esc(name)} support</h1>"
            f'<p>Need help or found a problem? Write to <a href="mailto:{esc(dev["email"])}">{esc(dev["email"])}</a>'
            " and include your phone model and Android version.</p>" + faq
        )
        write(OUT / slug / "support" / "index.html", page(f"Support · {name}", support, nav, dev))

        store = f"https://play.google.com/store/apps/details?id={app['package']}"
        get_it = f'<p><a href="{esc(store)}">Get it on Google Play</a></p>' if app.get("published") else ""
        home = (
            f"<h1>{esc(name)}</h1><p>{esc(app.get('tagline', ''))}</p>{get_it}"
            f'<a class="card" href="/{slug}/privacy/"><strong>Privacy policy</strong>'
            '<span class="muted">What the app stores and what is collected for ads</span></a>'
            f'<a class="card" href="/{slug}/support/"><strong>Support</strong>'
            '<span class="muted">Contact and common questions</span></a>'
        )
        write(OUT / slug / "index.html", page(name, home, nav, dev))

        cards.append(
            f'<a class="card" href="/{slug}/"><strong>{esc(name)}</strong>'
            f'<span class="muted">{esc(app.get("tagline", ""))}</span></a>'
        )
        links["apps"][slug] = {
            "name": name,
            "package": app["package"],
            "app_page": base,
            "privacy_policy": base + "privacy/",
            "support": base + "support/",
            "google_play": store,
        }

    index = f"<h1>{esc(dev['name'])}</h1><p>Apps and games by {esc(dev['name'])}.</p>" + "".join(cards)
    write(OUT / "index.html", page(dev["name"], index, [("All apps", "/")], dev))
    write(OUT / "404.html", page("Page not found", '<h1>Page not found</h1><p><a href="/">See all apps</a></p>', [("All apps", "/")], dev))

    pub = config.get("admob_publisher_id", "")
    if pub:
        write(OUT / "app-ads.txt", f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
        links["app_ads_txt"] = site + "/app-ads.txt"
    else:
        links["app_ads_txt"] = None

    write(OUT / "links.json", json.dumps(links, indent=2) + "\n")
    print(json.dumps(links, indent=2))
    if not pub:
        print("\nNote: admob_publisher_id is empty, so app-ads.txt was not generated.", file=sys.stderr)


if __name__ == "__main__":
    build()
