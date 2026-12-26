#!/usr/bin/env python3
"""Save the text of every public page on the college website for review.

This only collects. Nothing it saves reaches the chatbot until a person has
reviewed it and written it into data/sources/ (see ingest.py for why).

Obeys robots.txt, stays on the college's own host, pauses between requests.
Output (gitignored): data/site_raw/pages.jsonl, pdf/, report.txt
Standard library only.
"""

import argparse
import collections
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser

AGENT = "PunchRobotStudentProject/1.0 (ASIET AI&DS kiosk)"
START = "https://www.adishankara.ac.in/"
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".css", ".js",
            ".mp4", ".mp3", ".zip", ".rar", ".woff", ".woff2", ".ttf",
            ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx")
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe"}
BLOCK_TAGS = {"p", "div", "li", "tr", "br", "section", "article", "table", "ul", "ol",
              "h1", "h2", "h3", "h4", "h5", "h6", "header", "footer", "nav", "main"}
MAX_HTML = 5 * 1024 * 1024
MAX_PDF = 10 * 1024 * 1024
MAX_PDF_TOTAL = 300 * 1024 * 1024


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.title, self.base = [], [], "", None
        self._skip, self._in_title = 0, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "base" and a.get("href"):
            self.base = a["href"]
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        if re.fullmatch(r"h[1-6]", tag):
            self.parts.append("## ")
        if tag in ("td", "th"):
            self.parts.append(" | ")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)

    def text(self):
        lines = (re.sub(r"\s+", " ", l).strip() for l in "".join(self.parts).split("\n"))
        return "\n".join(l for l in lines if l and l not in ("##", "|"))


def normalise(url, base):
    """Absolute URL without fragment, percent-encoded; None if not http(s)."""
    try:
        u = urllib.parse.urlsplit(urllib.parse.urljoin(base, url.strip()))
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    path = urllib.parse.quote(u.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = urllib.parse.quote(u.query, safe="=&%:/?+,;-._~")
    return urllib.parse.urlunsplit((u.scheme, u.netloc.lower(), path, query, ""))


def fetch(url, limit):
    """(final_url, content_type, bytes). Raises on error or oversize."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read(limit + 1)
        if len(body) > limit:
            raise ValueError("too large")
        if resp.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return resp.geturl(), resp.headers.get("Content-Type", ""), body


def main(argv=None):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default=START)
    ap.add_argument("--out", default=os.path.join(here, "data", "site_raw"))
    ap.add_argument("--delay", type=float, default=0.5)
    ap.add_argument("--max-pages", type=int, default=2000)
    args = ap.parse_args(argv)

    start = normalise(args.start, args.start)
    host = urllib.parse.urlsplit(start).netloc
    hosts = {host, host[4:] if host.startswith("www.") else "www." + host}
    root = "%s://%s" % (urllib.parse.urlsplit(start).scheme, host)
    os.makedirs(os.path.join(args.out, "pdf"), exist_ok=True)

    robots = urllib.robotparser.RobotFileParser()
    sitemaps = [root + "/sitemap.xml"]
    try:
        _, _, body = fetch(root + "/robots.txt", MAX_HTML)
        lines = body.decode("utf-8", "replace").splitlines()
        robots.parse(lines)
        sitemaps += [l.split(":", 1)[1].strip() for l in lines if l.lower().startswith("sitemap:")]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print("Cannot read robots.txt (%s). Stopping." % e)
            return 1
        robots.parse([])
    except Exception as e:
        print("Cannot reach the website: %s" % e)
        return 1

    queue, seen = collections.deque(), set()

    def add(url, source):
        url = url and normalise(url, source)
        if not url or url in seen:
            return
        u = urllib.parse.urlsplit(url)
        if u.netloc not in hosts or u.path.lower().endswith(SKIP_EXT):
            return
        seen.add(url)
        if robots.can_fetch(AGENT, url):
            queue.append(url)

    add(start, start)
    done_maps = set()
    while sitemaps:
        sm = sitemaps.pop()
        if sm in done_maps:
            continue
        done_maps.add(sm)
        try:
            _, _, body = fetch(sm, MAX_HTML)
        except Exception as e:
            print("sitemap %s: %s" % (sm, e))
            continue
        for loc in re.findall(r"<loc>\s*(.*?)\s*</loc>", body.decode("utf-8", "replace"), re.S):
            loc = loc.replace("&amp;", "&")
            if loc.lower().endswith(".xml"):
                sitemaps.append(loc)
            else:
                add(loc, sm)
    print("%d addresses from the sitemap" % len(queue))

    pages, pdfs, pdf_bytes, texts, failures, skipped = 0, 0, 0, set(), [], []
    tmp = os.path.join(args.out, "pages.jsonl.part")
    with open(tmp, "w", encoding="utf-8") as out:
        while queue and pages < args.max_pages:
            url = queue.popleft()
            is_pdf = urllib.parse.urlsplit(url).path.lower().endswith(".pdf")
            if is_pdf and pdf_bytes >= MAX_PDF_TOTAL:
                skipped.append(url + "  (PDF total limit reached)")
                continue
            time.sleep(args.delay)
            try:
                final, ctype, body = fetch(url, MAX_PDF if is_pdf else MAX_HTML)
            except Exception as e:
                failures.append("%s  %s" % (url, e))
                continue
            if urllib.parse.urlsplit(final).netloc.lower() not in hosts:
                skipped.append("%s  (moved to another site: %s)" % (url, final))
                continue
            if body[:5] == b"%PDF-":
                name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".pdf"
                with open(os.path.join(args.out, "pdf", name), "wb") as fh:
                    fh.write(body)
                pdfs, pdf_bytes = pdfs + 1, pdf_bytes + len(body)
                out.write(json.dumps({"url": url, "pdf": name}) + "\n")
                continue
            if "html" not in ctype.lower():
                continue
            m = re.search(r"charset=([\w-]+)", ctype)
            try:
                html = body.decode(m.group(1) if m else "utf-8", "replace")
            except LookupError:
                html = body.decode("utf-8", "replace")
            p = PageParser()
            try:
                p.feed(html)
                p.close()
            except Exception as e:
                failures.append("%s  could not read: %s" % (url, e))
                continue
            for link in p.links:
                add(link, urllib.parse.urljoin(final, p.base or ""))
            text = p.text()
            digest = hashlib.sha1(text.encode()).hexdigest()
            if digest in texts:
                continue
            texts.add(digest)
            out.write(json.dumps({"url": url, "title": p.title.strip(), "text": text},
                                 ensure_ascii=False) + "\n")
            out.flush()
            pages += 1
            if pages % 25 == 0:
                print("%d pages saved, %d waiting..." % (pages, len(queue)))
    os.replace(tmp, os.path.join(args.out, "pages.jsonl"))

    report = ["Fetched %s" % time.strftime("%Y-%m-%d %H:%M"),
              "%d pages, %d PDFs (%.0f MB), %d failures, %d skipped, %d left unvisited"
              % (pages, pdfs, pdf_bytes / 1e6, len(failures), len(skipped), len(queue)),
              "", "FAILURES"] + failures + ["", "SKIPPED"] + skipped
    with open(os.path.join(args.out, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(report) + "\n")
    print(report[1])
    return 0 if pages else 1


if __name__ == "__main__":
    sys.exit(main())
