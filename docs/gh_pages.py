#!/usr/bin/env python3
"""GitHub Pages step for realtorvini.com. Run from the site root (the repo's docs/ folder) after
build_daily.py / patch_site.py:   python3 gh_pages.py

 - adds the form relay script (js/form-relay.js) to every page that has a named form, so forms post to
   Netlify Forms even though the pages are hosted on GitHub Pages (leads + hourly alerts keep working)
 - keeps docs/CNAME = realtorvini.com and docs/.nojekyll
 - keeps the redirect stub pages that replace Netlify's _redirects on GitHub Pages
Idempotent: safe to run on every publish.
"""
import glob, os, re, sys

RELAY = '<!-- RELAY:START --><script src="/js/form-relay.js" defer></script><!-- RELAY:END -->'
STUB = '''<!DOCTYPE html><html lang="{l}"><head><meta charset="utf-8"><title>Redirecting…</title>
<meta name="robots" content="noindex"><link rel="canonical" href="https://realtorvini.com{to}">
<meta http-equiv="refresh" content="0; url={to}"><script>location.replace("{to}"+location.search+location.hash)</script>
</head><body><p><a href="{to}">Continue</a></p></body></html>
'''
STUBS = [("listings.html", "/homes-for-sale", "en"), ("listings/index.html", "/homes-for-sale", "en"),
         ("imoveis/index.html", "/pt/", "pt"), ("portugues/index.html", "/pt/", "pt"), ("espanol/index.html", "/es/", "es")]


def main():
    if not os.path.exists("js/form-relay.js"):
        sys.exit("js/form-relay.js missing: run from the repo's docs/ folder")
    n = 0
    for p in glob.glob("**/*.html", recursive=True):
        s = open(p, encoding="utf-8").read()
        o = s
        s = re.sub(r"\s*<!-- RELAY:START -->.*?<!-- RELAY:END -->", "", s, flags=re.S)
        if re.search(r"<form\b[^>]*\bname=", s) and "</body>" in s:
            s = s.replace("</body>", RELAY + "\n</body>", 1)
        if s != o:
            open(p, "w", encoding="utf-8").write(s)
            n += 1
    for path, to, l in STUBS:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        open(path, "w").write(STUB.format(to=to, l=l))
    open("CNAME", "w").write("realtorvini.com\n")
    open(".nojekyll", "w").close()
    missing = [p for p in glob.glob("**/*.html", recursive=True)
               if re.search(r"<form\b[^>]*\bname=", open(p, encoding="utf-8").read()) and "form-relay.js" not in open(p, encoding="utf-8").read()]
    print(f"gh_pages: relay updated on {n} pages; pages with forms but no relay: {missing or 'none'}")
    if missing:
        sys.exit(4)


if __name__ == "__main__":
    main()
