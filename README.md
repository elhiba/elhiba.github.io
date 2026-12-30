# Elhiba Games site

The public pages that app stores and ad networks ask for, generated from one file.

Every app listed in `apps.json` automatically gets:

| Page | Address |
|---|---|
| App page | `https://elhiba.github.io/<slug>/` |
| Privacy policy | `https://elhiba.github.io/<slug>/privacy/` |
| Support | `https://elhiba.github.io/<slug>/support/` |

The site also publishes `https://elhiba.github.io/app-ads.txt` (once `admob_publisher_id` is
filled in) and `https://elhiba.github.io/links.json`, a list of every generated link.

## Add a new app

1. Copy an entry in the `apps` list of `apps.json` and change its `slug`, `name`, `package`,
   `tagline`, `effective_date`, `stored_on_device`, `offline_note` and `faq`.
2. Commit and push to `main`. GitHub builds and publishes the pages in about a minute.

Set `"ads": false` for an app without ads; the ad sections of the policy are then left out.
Set `"published": true` once the app is live, to show the Google Play link.

## A policy that needs its own wording

Put a full policy at `policies/<slug>/privacy.md`. It replaces the shared template for that app
and may use the same `{{APP}}`, `{{DEV}}`, `{{EMAIL}}`, `{{DATE}}` fields.

## app-ads.txt

Set `admob_publisher_id` in `apps.json` to the id shown in AdMob (`pub-` followed by 16 digits).
The file is generated at the site root, which is where AdMob looks for it when the Play listing's
developer website is `https://elhiba.github.io`.

## Preview on your computer

```bash
python3 build.py dist
python3 -m http.server --directory dist 8000
```
