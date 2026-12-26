#!/usr/bin/env python3
"""Draft data/sources/ files from the list-like pages saved by crawl_site.py.

Faculty profiles, news, bus routes, MoUs and placement drives are too long to
retype safely, so they are copied out by rule. Read the output (and its diff)
before committing it: this drafts, a person approves.

    python3 tools/site_to_sources.py [--news-since 2026-10-01]
"""

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
RAW = os.path.join(HERE, "data", "site_raw", "pages.jsonl")
OUT = os.path.join(HERE, "data", "sources")
CONTACT = re.compile(r"@|\+?\d[\d\s-]{8,}\d")
TITLES = re.compile(r"^(dr|mr|ms|mrs|prof|sri|smt)\.?\s+", re.I)


def pages():
    out = {}
    with open(RAW, encoding="utf-8") as fh:
        for line in fh:
            p = json.loads(line)
            if "text" in p:
                out[re.sub(r"^https?://[^/]+", "", p["url"])] = p["text"].split("\n")
    return out


def key(name):
    name = TITLES.sub("", name.strip())
    return re.sub(r"[^a-z]", "", name.lower())


def sentences(text):
    text = re.sub(r"\b(Dr|Mr|Ms|Mrs|Prof|Sr|No|Sel|Gr|[A-Z])\.\s", r"\1.~", text)
    return [s.replace("~", " ") for s in re.split(r"(?<=[.!?])\s+", text) if s]


def write(name, note, blocks):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("<!-- Drafted by tools/site_to_sources.py from www.adishankara.ac.in. %s -->\n" % note)
        for heading, text in blocks:
            fh.write("# %s\n%s\n\n" % (heading, text))
    print(name, len(blocks))


def current_faculty():
    """Names in the kiosk's own faculty directory, so former staff stay out."""
    import config
    import ingest
    cfg = config.Config() if hasattr(config, "Config") else config.load()
    names = set()
    for c in ingest.build_corpus(cfg):
        if c.kind == "faculty":
            listing = c.text.split("include: ", 1)[-1]
            names.update(key(n) for n in re.findall(r"(?:^|; )([^;(]+?) \(", listing))
    return names


def faculty(P):
    wanted, blocks, seen = current_faculty(), [], set()
    want = re.compile(r"research|interest|speciali[sz]|expertise|ph\.?\s?d|master|m\.?\s?tech|doctorate", re.I)
    skip = re.compile(r"publi|workshop|attended|conference|journal", re.I)
    for url in sorted(P):
        L = P[url]
        if not url.startswith("/department/faculty/") or "People" not in L or "About" not in L:
            continue
        i = L.index("People")
        name = L[i + 1].strip()
        if key(name) not in wanted or key(name) in seen:
            continue
        about = " ".join(L[L.index("About") + 1:][:4])
        keep = [s for s in sentences(about)
                if want.search(s) and not skip.search(s) and not CONTACT.search(s)]
        text = ""
        for s in keep:
            if len(text) + len(s) > 520:
                break
            text += s + " "
        if not text:
            continue
        seen.add(key(name))
        role = L[i + 2].strip()
        blocks.append(("About %s" % name, "%s (%s at ASIET): %s" % (name, role, text.strip())))
    write("website_faculty_profiles.md", "Qualifications and research interests only.", blocks)
    print("  directory names: %d, with a usable profile: %d" % (len(wanted), len(blocks)))


def news(P, since):
    items = []
    for url, L in P.items():
        if not url.startswith("/news-details/"):
            continue
        head = next((i for i, l in enumerate(L) if l.startswith("## ")), None)
        if head is None or head + 1 >= len(L):
            continue
        m = re.match(r"Date\s*:\s*(\d\d)-(\d\d)-(\d{4})", L[head + 1])
        if not m:
            continue
        day = datetime.date(int(m[3]), int(m[2]), int(m[1]))
        if day < since:
            continue
        title = L[head][3:].strip()
        body = " ".join(L[head + 2:head + 6]).split("More News")[0]
        first = " ".join(s for s in sentences(body)[:2] if not CONTACT.search(s))
        items.append((day, title, first[:420]))
    blocks = [("News: %s" % t, "ASIET news dated %s: %s. %s" % (d.strftime("%d %B %Y"), t.rstrip(".!"), b))
              for d, t, b in sorted(items, reverse=True)]
    write("website_news.md", "News since %s." % since, blocks)


def lists(P):
    L = P.get("/campus/facilities/transportation", [])
    routes = [l[2:].strip().title().replace(" Via ", " via ") for l in L if l.startswith("| ") and not l[2:].strip().isdigit()]
    routes = [r for r in routes if r.upper() not in ("SL NO", "BUS NUMBER", "ROUTE", "COLLEGE BUS ROUTE")]
    blocks = []
    if routes:
        blocks.append(("College bus routes", "ASIET college buses run on these routes: %s." % ", ".join(routes)))
    write("website_transport.md", "Page: campus/facilities/transportation.", blocks)

    partners = []
    for l in P.get("/site/mous", []):
        m = re.search(r"between (.+?) and Adi ?[Ss]hankara", l, re.I)
        if m:
            name = m[1].strip()
            name = name.title() if name.isupper() else name
            if name not in partners:
                partners.append(name)
    blocks = [("Industry MoU partners (%d)" % (i // 10 + 1),
               "ASIET has signed memorandums of understanding (MoUs) with: %s." % "; ".join(partners[i:i + 10]))
              for i in range(0, len(partners), 10)]
    write("website_mous.md", "Page: site/mous.", blocks)

    L, names = P.get("/placement/drives", []), []
    for i, l in enumerate(L):
        m = re.match(r"(.+?)\s*\(\s*For .*?(2026|2027) Passout", l)
        when = next((x for x in L[i + 1:i + 5] if x.startswith("Date :")), "")
        if m and when.endswith("2026"):
            names.append(m[1].strip())
    names = list(dict.fromkeys(n for n in names if not n.upper().startswith("GROUP")))
    blocks = [("Companies at campus drives in 2026 (%d)" % (i // 14 + 1),
               "Companies that held placement drives for ASIET students in 2026 include: %s." % ", ".join(names[i:i + 14]))
              for i in range(0, len(names), 14)]
    write("website_drives.md", "Page: placement/drives.", blocks)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--news-since", type=datetime.date.fromisoformat, default=datetime.date(2026, 10, 1))
    args = ap.parse_args()
    P = pages()
    faculty(P)  # first: reads the corpus before this script adds to it
    news(P, args.news_since)
    lists(P)


if __name__ == "__main__":
    main()
