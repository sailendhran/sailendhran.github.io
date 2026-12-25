# sailendhran.in — agent-readable resume

Two source files: `resume.json` (your resume, JSON Resume v1) and `portfolio.json`
(headline, company wall, case studies, services). Edit either, then run `python3 build.py`
to regenerate `index.html`, `resume.md`, `llms.txt`, `llms-full.txt` and `sitemap.xml`.

## Adding company logos
Put the official logo file in `images/logos/` using the slug from `portfolio.json`
(`asb`, `bnz`, `internetnz`, `eroad`, `aol`) as `.svg` or `.png`, e.g. `images/logos/asb.svg`,
then rerun `build.py`. Until a file exists, the tile shows the company name as a wordmark.
The same works for certification badges (`certLogos` in `portfolio.json`, e.g. `icagile.png`).

## Deploy (GitHub Pages repo: sailendhran.github.io)
1. Copy these files into the repo root, replacing the old index.html (the old stylesheet.css
   is no longer used).
2. Commit and push.

## Custom domain (recommended)
sailendhran.in currently 302-redirects to sailendhran.github.io, so agents see the
github.io address rather than your domain. To serve the site on sailendhran.in itself:
1. At your DNS provider, remove the URL redirect and add A records for `sailendhran.in` →
   185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153, plus a
   CNAME `www` → `sailendhran.github.io`.
2. In the repo: Settings → Pages → Custom domain → `sailendhran.in`, then tick Enforce HTTPS.
   (This adds a CNAME file to the repo.)

## What agents get
- `/` — HTML with schema.org ProfilePage + Person JSON-LD
- `/resume.json` — JSON Resume v1 (validated against the schema)
- `/resume.md`, `/llms.txt`, `/llms-full.txt` — plain text for LLMs
- `/robots.txt` — allows search and AI crawlers; `/sitemap.xml`
