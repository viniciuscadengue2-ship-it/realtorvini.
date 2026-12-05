#!/usr/bin/env python3
"""Pull / manifest helper for realtorvini.com (static site on Netlify, no git repo).

  python3 sync_site.py pull <dir>      download every public file listed in https://realtorvini.com/site-manifest.json
  python3 sync_site.py manifest <dir>  (re)write <dir>/site-manifest.json from the files in <dir>
  python3 sync_site.py check <dir>     verify every file in the manifest exists locally and no page uses the team CDN

Private build files (_redirects, netlify.toml, _build/) are NOT public: copy them from the Project kit
(claude/website-kit/) into <dir> before deploying.
"""
import json, os, sys, hashlib, urllib.request, time

SITE = "https://realtorvini.com"
PRIVATE = ("_redirects", "netlify.toml", "_build/", "site-manifest.json")
SKIP_DIRS = {".git", "node_modules", ".netlify"}


def fetch(url, dest, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "realtorvini-sync/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
            open(dest, "wb").write(data)
            return len(data)
        except Exception as e:
            if i == tries - 1:
                raise RuntimeError(f"failed {url}: {e}")
            time.sleep(2 * (i + 1))


def pull(d):
    os.makedirs(d, exist_ok=True)
    fetch(f"{SITE}/site-manifest.json?t={int(time.time())}", os.path.join(d, "site-manifest.json"))
    man = json.load(open(os.path.join(d, "site-manifest.json")))
    bad = []
    for f in man["files"]:
        dest = os.path.join(d, f["path"])
        n = fetch(f"{SITE}/{f['path']}", dest)
        if f["path"].endswith(".html"):
            continue  # served HTML differs from source (Netlify injects/strips); patch_site.py normalizes it
        if n != f["size"]:
            bad.append((f["path"], f["size"], n))
    print(f"pulled {len(man['files'])} files into {d}; size mismatches: {bad or 'none'}")
    if bad:
        sys.exit(2)


def manifest(d):
    files = []
    for root, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith("_")]
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), d).replace(os.sep, "/")
            if rel.startswith(PRIVATE) or n.startswith("."):
                continue
            p = os.path.join(root, n)
            files.append({"path": rel, "size": os.path.getsize(p), "sha1": hashlib.sha1(open(p, "rb").read()).hexdigest()})
    files.sort(key=lambda x: x["path"])
    json.dump({"site": SITE, "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": files},
              open(os.path.join(d, "site-manifest.json"), "w"), indent=1)
    print(f"manifest: {len(files)} files")


def check(d):
    man = json.load(open(os.path.join(d, "site-manifest.json")))
    missing = [f["path"] for f in man["files"] if not os.path.exists(os.path.join(d, f["path"]))]
    cdn = [f["path"] for f in man["files"] if f["path"].endswith(".html") and "idxboostcdn" in open(os.path.join(d, f["path"]), encoding="utf-8").read()]
    import re
    nonet = []
    for f in man["files"]:
        if f["path"].endswith(".html"):
            html = open(os.path.join(d, f["path"]), encoding="utf-8").read()
            named = [t for t in re.findall(r"<form\b[^>]*>", html) if re.search(r"\bname=", t)]
            if any("data-netlify" not in t for t in named):
                nonet.append(f["path"])
    # Netlify build files live either in the site folder (Netlify deploy) or in the repo's ../netlify/ (GitHub layout)
    for k in ("_redirects", "netlify.toml", "_build/fetch-team-images.sh"):
        if not (os.path.exists(os.path.join(d, k)) or os.path.exists(os.path.join(d, "..", "netlify", k))):
            missing.append(k)
    print("missing:", missing or "none", "| team-CDN pages:", cdn or "none", "| forms without data-netlify:", nonet or "none")
    if missing or cdn or nonet:
        sys.exit(3)


if __name__ == "__main__":
    cmd, d = sys.argv[1], sys.argv[2]
    {"pull": pull, "manifest": manifest, "check": check}[cmd](d)
