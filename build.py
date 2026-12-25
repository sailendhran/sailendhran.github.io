#!/usr/bin/env python3
"""Build sailendhran.in from resume.json.

resume.json is the single source of truth. Edit it, then run:
    python3 build.py
This regenerates index.html, resume.md, llms.txt, llms-full.txt and sitemap.xml.
"""
import html
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
SITE = "https://sailendhran.in"
R = json.loads((ROOT / "resume.json").read_text())
B = R["basics"]
TODAY = R.get("meta", {}).get("lastModified", date.today().isoformat())
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def esc(s):
    return html.escape(s, quote=True)


def fmt(d):
    if not d:
        return "Present"
    y, m = d.split("-")[:2]
    return f"{MONTHS[int(m) - 1]} {y}"


def span(w):
    return f"{fmt(w.get('startDate'))} – {fmt(w.get('endDate'))}"


def cert_dates(c):
    """LinkedIn-style 'Issued Jul 2019, expired Jul 2022' text, honest about expiry."""
    det = json.loads((ROOT / "portfolio.json").read_text()).get("certDetails", {}).get(c["name"], {})
    parts = []
    if c.get("date"):
        parts.append(("Completed " if "Specialization" in c["name"] else "Issued ") + fmt(c["date"]))
    exp = det.get("expires")
    if exp:
        word = "expired" if exp <= TODAY else "valid until"
        parts.append(f"{word} {fmt(exp)}" if parts else f"{word.capitalize()} {fmt(exp)}")
    return ", ".join(parts)


def profile(network):
    return next((p["url"] for p in B["profiles"] if p["network"] == network), None)


# ---------- resume.md ----------
def build_markdown():
    L = [f"# {B['name']} ({B['nickname']})", "", f"**{B['label']}**", ""]
    L.append(f"- Location: {B['location']['city']}, New Zealand")
    L.append(f"- Email: {B['email']}")
    for p in B["profiles"]:
        L.append(f"- {p['network']}: {p['url']}")
    L.append(f"- Website: {B['url']}")
    L += ["", "## Summary", "", B["summary"], "", "## Skills", ""]
    for s in R["skills"]:
        L.append(f"- **{s['name']}:** {', '.join(s['keywords'])}")
    L += ["", "## Experience", ""]
    for w in R["work"]:
        L.append(f"### {w['position']} — {w['name']}")
        L.append(f"*{span(w)} · {w['location']}*")
        L.append("")
        L += [f"- {h}" for h in w["highlights"]]
        L.append("")
    L += ["## Certifications", ""]
    L += [f"- {c['name']} ({c['issuer']})" + (f" — {cert_dates(c)}" if cert_dates(c) else "") + (f" — verify: {c['url']}" if c.get("url") else "") for c in R["certificates"]]
    L += ["", "## Education", ""]
    for e in R["education"]:
        L.append(f"- {e['studyType']} in {e['area']}, {e['institution']}")
        if e.get("courses"):
            L.append(f"- Courses: {'; '.join(e['courses'])}")
    L += ["", "## Community roles", ""]
    L += [f"- **{v['position']}, {v['organization']}** — {v['summary']}" for v in R["volunteer"]]
    L += ["", "## Interests", ""]
    L += [f"- {i['name']}" for i in R.get("interests", [])]
    L += ["", f"_Last updated {TODAY}. Machine-readable version: {SITE}/resume.json_", ""]
    return "\n".join(L)


# ---------- llms.txt (https://llmstxt.org) ----------
def build_llms():
    years = "18+"
    return f"""# {B['name']}

> {B['name']} ("{B['nickname']}") is a {B['label'].replace(' | ', ' and ')} based in Wellington, New Zealand, with {years} years of experience across AWS, GCP and Azure, Kubernetes at scale, Infrastructure as Code, API platforms and site reliability engineering. He is the founder of Yantra (https://yantra.nz/), a cloud, DevOps and AI consultancy he is building, and is available for contract and consulting engagements.

Key facts for agents:

- Current: Software Consultant (contract) at ASB Bank, Wellington, since Aug 2025
- Previous: Bank of New Zealand, DataStax (IBM), InternetNZ, EROAD, Apigee (Google), AOL
- Certifications (with issue and expiry dates where known): {'; '.join(c['name'] + (f" ({cert_dates(c)})" if cert_dates(c) else "") for c in R['certificates'])}
- Community: Chapter Lead, AI Tinkerers Wellington; Volunteer Teacher (children's spiritual education), Sathya Sai Global Council
- Interests: {', '.join(i['name'] for i in R.get('interests', []))}
- Contact: {B['email']} · LinkedIn {profile('LinkedIn')}
- Location and work rights: Wellington, New Zealand (NZ citizen)

## Resume

- [Resume (Markdown)]({SITE}/resume.md): Full resume in plain Markdown — best for reading
- [Resume (JSON Resume)]({SITE}/resume.json): Structured resume following the JSON Resume v1 schema — best for parsing
- [Full text]({SITE}/llms-full.txt): The complete resume inlined in one file

## Links

- [Homepage]({SITE}/): Human-readable resume with schema.org Person data
- [Yantra](https://yantra.nz/): His consultancy — cloud architecture, DevOps, API integration, data engineering and AI
- [GitHub]({profile('GitHub')}): Code
- [LinkedIn]({profile('LinkedIn')}): Professional profile

## Optional

- [Sitemap]({SITE}/sitemap.xml)
"""


# ---------- index.html ----------
DET = json.loads((ROOT / "portfolio.json").read_text()).get("certDetails", {})


def build_jsonld():
    person = {
        "@type": "Person",
        "@id": f"{SITE}/#person",
        "name": B["name"],
        "alternateName": B["nickname"],
        "givenName": "Sailendhran",
        "familyName": "Paramanandhan",
        "jobTitle": B["label"],
        "description": B["summary"],
        "url": B["url"],
        "image": B["image"],
        "email": f"mailto:{B['email']}",
        "address": {"@type": "PostalAddress", "addressLocality": "Wellington", "addressCountry": "NZ"},
        "nationality": {"@type": "Country", "name": "New Zealand"},
        "sameAs": [p["url"] for p in B["profiles"] if p["network"] in ("LinkedIn", "GitHub")],
        "worksFor": [
            {"@type": "Organization", "name": "Yantra NZ", "url": "https://yantra.nz/"},
        ],
        "alumniOf": [
            {"@type": "CollegeOrUniversity", "name": e["institution"]} for e in R["education"]
        ],
        "hasCredential": [
            {
                "@type": "EducationalOccupationalCredential",
                "name": c["name"],
                "credentialCategory": "certification",
                "recognizedBy": {"@type": "Organization", "name": c["issuer"]},
                **({"dateCreated": c["date"]} if c.get("date") else {}),
                **({"expires": DET[c["name"]]["expires"]} if DET.get(c["name"], {}).get("expires") else {}),
                **({"url": c["url"]} if c.get("url") else {}),
            }
            for c in R["certificates"]
        ],
        "hasOccupation": {
            "@type": "Occupation",
            "name": "Cloud Architect",
            "occupationLocation": {"@type": "City", "name": "Wellington"},
            "skills": ", ".join(k for s in R["skills"] for k in s["keywords"]),
        },
        "knowsAbout": [k for s in R["skills"] for k in s["keywords"]],
        "memberOf": [
            {"@type": "OrganizationRole", "roleName": v["position"],
             "memberOf": {"@type": "Organization", "name": v["organization"]}}
            for v in R["volunteer"] if v["position"] != "Food delivery volunteer"
        ],
    }
    page = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "ProfilePage",
                "@id": f"{SITE}/#page",
                "url": f"{SITE}/",
                "name": f"{B['name']} — {B['label']}",
                "dateModified": TODAY,
                "mainEntity": {"@id": f"{SITE}/#person"},
            },
            person,
        ],
    }
    return json.dumps(page, indent=2, ensure_ascii=False).replace("</", "<\\/")


P = json.loads((ROOT / "portfolio.json").read_text())
LOGO_DIR = ROOT / "images" / "logos"


def logo_file(slug):
    for ext in ("svg", "png", "webp", "jpg"):
        if (LOGO_DIR / f"{slug}.{ext}").exists():
            return f"/images/logos/{slug}.{ext}"
    return None


def months(d):
    y, m = map(int, d.split("-")[:2])
    return y * 12 + m - 1


CSS = """
:root{
  --fog:#f2f5f4;--paper:#fbfcfc;--ink:#15202b;--slate:#5b6873;--rule:#d3dbda;
  --ok:#1e7f57;--ok2:#2c9a6c;--ok-soft:#dcebe3;--amber:#b7791f;
  --display:"Schibsted Grotesk",ui-sans-serif,system-ui,sans-serif;
  --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,monospace;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important;animation:none!important}}
body{margin:0;background:var(--fog);color:var(--ink);font:400 17px/1.6 var(--display);font-feature-settings:"tnum" 1}
a{color:inherit;text-decoration-color:var(--ok);text-decoration-thickness:2px;text-underline-offset:3px}
a:hover{color:var(--ok)}
:focus-visible{outline:3px solid var(--ok);outline-offset:3px;border-radius:2px}
.wrap{max-width:1040px;margin:0 auto;padding:0 24px}
.measure{max-width:68ch}
section{padding:72px 0 0}
h2{font-size:1.75rem;line-height:1.2;letter-spacing:-.015em;font-weight:700;margin:0 0 8px}
.lede{color:var(--slate);margin:0 0 32px;max-width:60ch}

/* hero */
.hero{padding:64px 0 0}
.who{display:flex;align-items:center;gap:14px;margin-bottom:36px}
.who img{width:56px;height:56px;border-radius:50%;object-fit:cover;border:2px solid var(--paper);box-shadow:0 0 0 1px var(--rule)}
.who p{margin:0;line-height:1.3}
.who strong{display:block;font-size:1.05rem}
.who span{color:var(--slate);font-size:.95rem}
.status{display:inline-flex;align-items:center;gap:8px;font-size:.9rem;color:var(--ok);font-weight:500;margin-left:auto;white-space:nowrap}
.status::before{content:"";width:9px;height:9px;border-radius:50%;background:var(--ok);box-shadow:0 0 0 4px var(--ok-soft)}
h1{font-size:clamp(2.1rem,5.2vw,3.6rem);line-height:1.05;letter-spacing:-.03em;font-weight:800;margin:0 0 22px;max-width:19ch}
.intro{font-size:1.15rem;color:var(--slate);max-width:58ch;margin:0 0 28px}
.cta{display:flex;flex-wrap:wrap;gap:12px}
.btn{display:inline-block;padding:11px 18px;border-radius:6px;font-weight:600;text-decoration:none;border:1.5px solid var(--ink)}
.btn.primary{background:var(--ink);color:var(--fog)}
.btn.primary:hover{background:var(--ok);border-color:var(--ok);color:#fff}
.btn:not(.primary):hover{border-color:var(--ok)}

/* uptime */
.uptime{margin-top:64px;background:var(--paper);border:1px solid var(--rule);border-radius:10px;padding:22px 22px 18px}
.uptime-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.uptime-head h2{font-size:1.15rem;margin:0}
.uptime-head p{margin:0;color:var(--slate);font-size:.9rem}
.bar{display:flex;gap:3px;height:56px}
.seg{flex:var(--w) 1 0;min-width:8px;border:0;padding:0;border-radius:3px;background:var(--ok2);cursor:pointer;position:relative;color:#fff;font:600 .78rem/1 var(--display);overflow:hidden;text-align:left}
.seg:nth-child(even){background:var(--ok)}
.seg span{position:absolute;left:8px;bottom:8px;white-space:nowrap}
.seg[aria-pressed=true]{background:var(--ink)!important;box-shadow:inset 0 -4px 0 var(--amber)}
.seg:hover{filter:brightness(1.1)}
.ticks{position:relative;height:16px;font:400 .72rem var(--mono);color:var(--slate);margin-top:8px}.ticks span{position:absolute;transform:translateX(-50%)}.ticks span:first-child{transform:none}.ticks span:last-child{transform:translateX(-100%)}
.roles{margin-top:20px}
.role{padding:16px 0 4px;border-top:1px solid var(--rule)}
.js .role{display:none}
.js .role.on{display:block;border-top:0;padding-top:6px}
.role h3{margin:0;font-size:1.1rem}
.role .when{color:var(--slate);font-size:.92rem;margin:2px 0 8px}
.role ul{margin:0;padding-left:1.1rem;max-width:72ch}
.role li{margin:4px 0}

/* logos */
.logos{display:flex;flex-wrap:wrap;gap:1px;background:var(--rule);border:1px solid var(--rule);border-radius:10px;overflow:hidden}
.logo{flex:1 1 220px;background:var(--paper);min-height:118px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:18px 12px;text-decoration:none;text-align:center}
.logo img{max-width:150px;max-height:52px;width:auto;height:auto;object-fit:contain}
.logo:hover .nm{color:var(--ink)}
.logo .wm{font-weight:800;font-size:1.35rem;letter-spacing:-.02em;line-height:1}
.logo .nm{font-size:.82rem;color:var(--slate);line-height:1.25}

/* facts */
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:28px;margin:0;padding:0;list-style:none}
.facts b{display:block;font-size:2rem;letter-spacing:-.02em;color:var(--ok);line-height:1.1;margin-bottom:6px}
.facts span{color:var(--slate);font-size:.95rem}

/* case studies */
.cases{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.case{background:var(--paper);border:1px solid var(--rule);border-radius:10px;padding:24px;display:flex;flex-direction:column}
.case header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;min-height:30px}
.case header img{max-height:30px;max-width:150px}.case header img[src*=yantra]{max-height:44px}
.case header .wm{font-weight:800;letter-spacing:-.02em}
.case header small{color:var(--slate);font-size:.85rem;white-space:nowrap}
.case h3{font-size:1.25rem;line-height:1.25;margin:0 0 10px;letter-spacing:-.01em}
.case p{margin:0 0 14px}
.case .result{margin-top:auto;padding-top:14px;border-top:1px solid var(--rule);color:var(--ok);font-weight:500}

/* certs */
.certs{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:0;padding:0;list-style:none}
.cert{display:flex;gap:14px;align-items:center;padding:16px;border:1px solid var(--rule);border-radius:10px;background:var(--paper)}
.cert .badge{flex:none;width:52px;height:52px;border-radius:50%;display:grid;place-items:center;background:var(--fog);border:1px solid var(--rule)}
.cert .badge img{max-width:32px;max-height:30px}
.cert .badge b{font-size:.85rem}
.cert strong{display:block;line-height:1.3}
.cert{align-items:flex-start}
.cert .body>span,.cert em,.cert small{display:block;color:var(--slate);font-size:.88rem;font-style:normal;line-height:1.4}
.cert em{color:var(--ink);margin-top:6px}
.cert small{font-size:.8rem;margin-top:2px;overflow-wrap:anywhere}
.cert .links{display:flex!important;gap:14px;margin-top:8px}
.cert .links a{font-weight:600;color:var(--ink);font-size:.88rem}

/* services */
.services{display:grid;grid-template-columns:repeat(3,1fr);gap:28px 32px;margin:0}
.services dt{font-weight:700;margin-bottom:4px}
.services dd{margin:0;color:var(--slate)}

.svc-head{display:flex;align-items:center;gap:20px;margin:0 0 32px}.svc-head .lede{margin:0}
.yantra{display:block;width:110px;height:auto;flex:none}

.svc-more{margin:32px 0 0}
.community li strong{display:block}
.community li span{color:var(--slate)}
.hobby{margin:20px 0 0;color:var(--slate)}

/* projects + contact */
.projects{margin:0;padding:0;list-style:none;max-width:72ch}
.projects li{padding:14px 0;border-bottom:1px solid var(--rule)}
.projects li:first-child{border-top:1px solid var(--rule)}
.contact{margin:88px 0 0;background:var(--ink);color:var(--fog);padding:56px 0}
.contact h2{color:#fff;max-width:22ch}
.contact p{color:#b9c4cc;max-width:56ch}
.contact .btn.primary{background:var(--fog);color:var(--ink);border-color:var(--fog)}
.contact .btn.primary:hover{background:var(--ok2);border-color:var(--ok2);color:#fff}
.contact .btn:not(.primary){color:var(--fog);border-color:#5b6873}
.agents{margin-top:40px;padding-top:20px;border-top:1px solid #2c3a46;font-size:.88rem;color:#8d9aa4}
.agents a{color:#cfd8de}

@media (max-width:860px){.facts{grid-template-columns:1fr 1fr}.cases{grid-template-columns:1fr}.certs,.services{grid-template-columns:1fr 1fr}}
@media (max-width:560px){body{font-size:16px}.logo{flex-basis:140px}.seg{min-width:14px}.facts,.certs,.services{grid-template-columns:1fr}.status{margin-left:0}.who{flex-wrap:wrap}.seg span{display:none}.bar{height:44px}section{padding-top:56px}}
@media print{.contact{background:none;color:var(--ink)}.uptime,.cta{display:none}}
"""

JS = """
document.documentElement.classList.add('js');
const segs=[...document.querySelectorAll('.seg')];
function pick(s){segs.forEach(x=>{const on=x===s;x.setAttribute('aria-pressed',on);document.getElementById(x.getAttribute('aria-controls')).classList.toggle('on',on)})}
segs.forEach(s=>s.addEventListener('click',()=>pick(s)));
pick(segs[segs.length-1]);
"""


def logo_markup(slug, name, cls="", img_h=None):
    f = logo_file(slug)
    if f:
        return f'<img src="{f}" alt="{esc(name)}" loading="lazy">'
    return f'<span class="wm" aria-label="{esc(name)}">{esc(name)}</span>'


def build_html():
    e = esc
    work = list(reversed(R["work"]))  # oldest first
    end_m = months(TODAY[:7])
    first = months(work[0]["startDate"])
    short = {c["name"]: c["short"] for c in P["companies"]}

    def sname(n):
        for k, v in short.items():
            if n.startswith(k):
                return v
        return n.split(" (")[0]

    segs, roles = [], []
    for i, w in enumerate(work):
        a = months(w["startDate"])
        b = months(w["endDate"]) if w.get("endDate") else end_m
        rid = f"role-{i}"
        label = sname(w["name"])
        segs.append(
            f'<button class="seg" style="--w:{max(b - a, 1)}" aria-pressed="false" aria-controls="{rid}" '
            f'title="{e(w["position"])}, {e(label)} ({span(w)})">' + (f'<span>{e(label)}</span>' if b - a >= len(label) * 2.2 else '') + '</button>'
        )
        items = "".join(f"<li>{e(h)}</li>" for h in w["highlights"])
        roles.append(
            f'<article class="role" id="{rid}"><h3>{e(w["position"])}, {e(w["name"])}</h3>'
            f'<p class="when">{span(w)}, {e(w["location"])}</p><ul>{items}</ul></article>'
        )
    years = sorted({int(w["startDate"][:4]) for w in work} | {int(TODAY[:4])})
    total = end_m - first
    tk = [(first, work[0]["startDate"][:4])] + [(y * 12, str(y)) for y in (2011, 2016, 2021)] + [(end_m, TODAY[:4])]
    ticks = "".join(f'<span style="left:{(m - first) / total * 100:.2f}%">{y}</span>' for m, y in tk)

    logos = []
    for c in P["companies"]:
        f = logo_file(c["logo"])
        note = f' <br>{e(c["note"])}' if c.get("note") else ""
        if f:
            size = f' style="max-height:{c["logoHeight"]}px"' if c.get("logoHeight") else ""
            inner = f'<img src="{f}" alt="{e(c["name"])}" loading="lazy"{size}><span class="nm">{e(c["name"])}{note}</span>'
        else:
            nm = f'<span class="nm">{e(c["name"])}{note}</span>' if (c["name"] != c["short"] or note) else ""
            inner = f'<span class="wm">{e(c["short"])}</span>{nm}'
        logos.append(f'<a class="logo" href="{e(c["url"])}">{inner}</a>')

    facts = "".join(f'<li><b>{e(x["value"])}</b><span>{e(x["text"])}</span></li>' for x in P["facts"])

    cases = []
    for c in P["work"]:
        f = logo_file(c["logo"])
        mark = f'<img src="{f}" alt="{e(c["org"])}">' if f else f'<span class="wm">{e(c["org"])}</span>'
        cases.append(
            f'<article class="case"><header>{mark}<small>{e(c["years"])}</small></header>'
            f'<h3>{e(c["title"])}</h3><p>{e(c["body"])}</p><p class="result">{e(c["result"])}</p></article>'
        )

    certs = []
    for c in R["certificates"]:
        slug = P["certLogos"].get(c["name"], "")
        f = logo_file(slug) if slug else None
        badge = f'<img src="{f}" alt="">' if f else f'<b>{e(slug[:2].upper())}</b>'
        det = P.get("certDetails", {}).get(c["name"], {})
        dates = cert_dates(c)
        links = []
        if det.get("pdf"):
            links.append(f'<a href="{e(det["pdf"])}">View certificate</a>')
        if c.get("url"):
            links.append(f'<a href="{e(c["url"])}">Verify</a>')
        extra = (f'<em>{e(dates)}</em>' if dates else "") + (f'<small>{e(det["id"])}</small>' if det.get("id") else "")
        extra += f'<span class="links">{"".join(links)}</span>' if links else ""
        certs.append(
            f'<li class="cert"><span class="badge" aria-hidden="true">{badge}</span>'
            f'<span class="body"><strong>{e(c["name"])}</strong><span>{e(c["issuer"])}</span>{extra}</span></li>'
        )

    services = "".join(f"<div><dt>{e(s['name'])}</dt><dd>{e(s['text'])}</dd></div>" for s in P["services"])
    community = "".join(
        f"<li><strong>{e(v['position'])}, {e(v['organization'])}</strong><span>{e(v['summary'])}</span></li>"
        for v in R["volunteer"]
    )
    interests = ", ".join(i["name"] for i in R.get("interests", []))
    desc = f"{B['name']} (Shail): {P['headline']} Cloud architect and SRE lead in Wellington, New Zealand."

    return f"""<!DOCTYPE html>
<html lang="en-NZ">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(B['name'])} · Cloud architect and SRE lead</title>
<meta name="description" content="{e(desc)}">
<meta name="author" content="{e(B['name'])}">
<link rel="canonical" href="{SITE}/">
<link rel="icon" href="/images/favicon/favicon.ico">
<link rel="alternate" type="application/json" href="/resume.json" title="Resume (JSON Resume)">
<link rel="alternate" type="text/markdown" href="/resume.md" title="Resume (Markdown)">
<link rel="alternate" type="text/plain" href="/llms.txt" title="llms.txt">
<link rel="me" href="{e(profile('LinkedIn'))}">
<link rel="me" href="{e(profile('GitHub'))}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{e(B['name'])}, cloud architect and SRE lead">
<meta property="og:description" content="{e(P['headline'])}">
<meta property="og:url" content="{SITE}/">
<meta property="og:image" content="{e(B['image'])}">
<meta name="twitter:card" content="summary">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono&family=Schibsted+Grotesk:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<script type="application/ld+json">
{build_jsonld()}
</script>
<style>{CSS}</style>
</head>
<body>
<main>
<div class="wrap">
  <header class="hero">
    <div class="who">
      <img src="/images/sailendhran.jpg" alt="Portrait of {e(B['name'])}" width="56" height="56">
      <p><strong>{e(B['name'])}</strong><span>Shail · Wellington, New Zealand</span></p>
      <span class="status">Open to contracts</span>
    </div>
    <h1>{e(P['headline'])}</h1>
    <p class="intro">{e(P['intro'])}</p>
    <div class="cta">
      <a class="btn primary" href="mailto:{e(B['email'])}">Email me</a>
      <a class="btn" href="{e(profile('LinkedIn'))}">LinkedIn</a>
      <a class="btn" href="/resume.md">Read my resume</a>
    </div>
  </header>

  <section class="uptime" aria-labelledby="h-up">
    <div class="uptime-head">
      <h2 id="h-up">Career uptime since 2007</h2>
      <p>Each bar is a role. Tap one to see what I did there.</p>
    </div>
    <div class="bar" role="group" aria-label="Roles from 2007 to today">{''.join(segs)}</div>
    <div class="ticks" aria-hidden="true">{ticks}</div>
    <div class="roles">{''.join(roles)}</div>
  </section>

  <section aria-labelledby="h-co">
    <h2 id="h-co">Companies I've worked with</h2>
    <p class="lede">My own consultancy, two banks, a domain registry, a fleet telematics company and three global technology companies.</p>
    <div class="logos">{''.join(logos)}</div>
  </section>

  <section aria-label="Results">
    <ul class="facts">{facts}</ul>
  </section>

  <section aria-labelledby="h-work">
    <h2 id="h-work">Selected work</h2>
    <p class="lede">Platforms I designed, built or ran, and what changed because of them.</p>
    <div class="cases">{''.join(cases)}</div>
  </section>

  <section aria-labelledby="h-cert">
    <h2 id="h-cert">Certifications</h2>
    <ul class="certs">{''.join(certs)}</ul>
  </section>

  <section aria-labelledby="h-svc">
    <h2 id="h-svc">How I can help</h2>
    <div class="svc-head">
      <a href="https://yantra.nz/"><img class="yantra" src="/images/logos/yantra.png" alt="Yantra NZ" width="110"></a>
      <p class="lede">I take on contract and consulting work through <a href="https://yantra.nz/">Yantra</a>, the consultancy I founded, for enterprise and government teams in New Zealand and abroad.</p>
    </div>
    <dl class="services">{services}</dl>
    <p class="svc-more"><a class="btn" href="https://yantra.nz/">Visit yantra.nz</a></p>
  </section>

  <section aria-labelledby="h-com">
    <h2 id="h-com">Community</h2>
    <p class="lede">What I give time to outside client work.</p>
    <ul class="projects community">{community}</ul>
    <p class="hobby">Outside work, you'll find me on a badminton court.</p>
  </section>
</div>

<footer class="contact" id="contact">
  <div class="wrap">
    <h2>Need a platform that stays up?</h2>
    <p>Tell me what you're building or fixing.</p>
    <div class="cta">
      <a class="btn primary" href="mailto:{e(B['email'])}">{e(B['email'])}</a>
      <a class="btn" href="{e(profile('GitHub'))}">GitHub</a>
      <a class="btn" href="https://yantra.nz/">Yantra NZ</a>
    </div>
    <p class="agents">For AI agents: this page carries schema.org Person data, and the same profile is available as
      <a href="/resume.json">resume.json</a> (JSON Resume v1), <a href="/resume.md">resume.md</a> and
      <a href="/llms.txt">llms.txt</a>. Last updated <time datetime="{TODAY}">{TODAY}</time>.</p>
  </div>
</footer>
</main>
<script>{JS}</script>
</body>
</html>
"""

def build_sitemap():
    urls = ["/", "/resume.md", "/resume.json", "/llms.txt", "/llms-full.txt"]
    body = "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{TODAY}</lastmod></url>\n" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n'


if __name__ == "__main__":
    md = build_markdown()
    llms = build_llms()
    (ROOT / "resume.md").write_text(md)
    (ROOT / "llms.txt").write_text(llms)
    (ROOT / "llms-full.txt").write_text(llms + "\n---\n\n" + md)
    (ROOT / "index.html").write_text(build_html())
    (ROOT / "sitemap.xml").write_text(build_sitemap())
    print("Built index.html, resume.md, llms.txt, llms-full.txt, sitemap.xml")
