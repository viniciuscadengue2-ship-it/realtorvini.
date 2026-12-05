#!/usr/bin/env python3
"""Idempotent site-wide fixes for realtorvini.com. Run from the site root:  python3 patch_site.py
Safe to run on every publish (the daily blog task runs it after mirroring the live site).
 - serves team photos + RSG logo from the site's own /images folder (not the team CDN)
 - removes the injected Netlify HUD script (served pages carry it; source must not)
 - restores data-netlify on every form (Netlify strips it from served HTML; without it forms stop working)
 - adds share-preview tags (og:image etc.) where missing
 - floating WhatsApp button + PT/EN/ES language links on every page
"""
import re, glob, html, os

SITE = "https://realtorvini.com"
WA = "15128847277"
GA_ID = "G-5VPX5G7R05"  # Google Analytics 4 measurement ID, e.g. "G-ABC123XYZ". Empty = tracking off.
CDN = "https://cms.idxboostcdn.com/c379d49765a509fa852792ea58d175ea/"
TEAM = {  # team CDN file -> own path
    "2fe5a3c268ea93b844050ca9be949128.svg": "/images/rsg-logo.svg",
    "4bc50efa41027d1cab8a1bfc935a4a0d-2048x1269.jpg": "/images/team/coconut-grove-waterfront.jpg",
    "186c10c83b625a947bc31b98bd4037e6-1200x801.jpg": "/images/team/brickell.jpg",
    "270ac52abf6651fefcefc3b920c978b0-1200x900.jpg": "/images/team/coral-gables.jpg",
    "7810d2703d9565553fd536bfecac2dc6-1200x799.jpg": "/images/team/coconut-grove.jpg",
    "df2d2910836d31ede01ffc032453505a-1200x800.jpg": "/images/team/key-biscayne.jpg",
    "605c6782c1af76dfc7ddb98a2073580b-1200x801.jpg": "/images/team/gated-communities.jpg",
    "8566d3b94a7e89e560248020fb119ed1-2048x753.jpg": "/images/team/miami-band.jpg",
}

WA_MSG = {
    "pt": "Olá Vini! Vi seu site realtorvini.com e quero falar sobre imóveis em Miami.",
    "es": "¡Hola Vini! Vi tu sitio realtorvini.com y quiero hablar sobre propiedades en Miami.",
    "en": "Hi Vini! I found your website realtorvini.com and I'd like to talk about Miami real estate.",
}
WA_LABEL = {"pt": "Fale no WhatsApp", "es": "Escríbeme por WhatsApp", "en": "WhatsApp me"}
WA_ICON = ('<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true"><path fill="#fff" d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.5.7 4.8 1.9 6.8L3 29l6.8-2.1c1.9 1 4 1.6 6.2 1.6 7 0 12.7-5.6 12.7-12.6S23 3 16 3zm0 23.1c-2 0-3.9-.6-5.5-1.6l-.4-.2-4 1.2 1.3-3.9-.3-.4c-1.1-1.7-1.7-3.6-1.7-5.6C5.4 9.8 10.2 5 16 5s10.6 4.8 10.6 10.6S21.9 26.1 16 26.1zm5.8-7.9c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1c-.3-.2-1.3-.5-2.5-1.5-.9-.8-1.5-1.8-1.7-2.1s0-.5.1-.6l.5-.6c.2-.2.2-.4.3-.6.1-.2 0-.4 0-.6s-.7-1.7-1-2.3c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4s-1.2 1.1-1.2 2.7 1.2 3.2 1.4 3.4c.2.2 2.4 3.6 5.7 5 .8.3 1.4.5 1.9.7.8.3 1.5.2 2.1.1.6-.1 1.9-.8 2.2-1.5.3-.7.3-1.4.2-1.5-.1-.2-.3-.3-.6-.4z"/></svg>')

CSS_BLOCK = r"""
/* LEADGEN:START (added by patch_site.py) */
.wa-float{position:fixed;left:18px;bottom:18px;z-index:9999;display:inline-flex;align-items:center;gap:10px;background:#25D366;color:#fff!important;border-radius:40px;padding:12px 18px 12px 14px;box-shadow:0 6px 22px rgba(0,0,0,.25);font-weight:600;font-size:15px;text-decoration:none!important;transition:transform .15s ease}
.wa-float:hover{transform:translateY(-2px)}
@media (max-width:640px){.wa-float{padding:13px;left:14px;bottom:14px}.wa-float span{display:none}}
.lang-links{display:inline-flex;gap:6px;align-items:center;font-size:12px;letter-spacing:.08em}
.lang-links a{color:inherit;text-decoration:none;opacity:.85}.lang-links a:hover,.lang-links a[aria-current]{opacity:1;text-decoration:underline}
.lead-box{background:var(--rsg-blue);color:#fff;padding:30px 28px;margin:34px 0 8px;box-shadow:0 8px 28px rgba(3,74,125,.25)}
.lead-box h2,.lead-box h3{color:#fff;margin:0 0 8px}.lead-box p{color:rgba(255,255,255,.88);margin:0 0 16px}
.lead-box .lead-actions{display:flex;flex-wrap:wrap;gap:10px}
.lead-box .btn-wa{background:#25D366;border-color:#25D366;color:#fff}
.lead-box .btn-white{background:#fff;color:var(--rsg-blue);border-color:#fff}
.report-signup{background:var(--color-bg-alt)}
.report-signup .report-grid{display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:start}
@media (max-width:820px){.report-signup .report-grid{grid-template-columns:1fr}}
.report-form{background:#fff;padding:28px;box-shadow:0 6px 26px rgba(0,0,0,.08);display:grid;gap:12px}
.report-form label{display:block;font-size:13px;color:var(--color-ink-soft)}
.report-form input,.report-form select{width:100%;height:46px;border:1px solid var(--color-border);padding:0 12px;font:inherit;color:var(--color-ink);margin-top:4px;background:#fff}
.report-form .consent{display:flex;gap:10px;align-items:flex-start;font-size:12.5px;line-height:1.45}
.report-form .consent input{width:18px;height:18px;margin-top:2px;flex:none}
.report-form .two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.hs .search-request details.more{border-top:1px solid var(--color-border,#e5e5e5);padding-top:16px;margin:4px 0 22px}
.hs .search-request details.more summary{cursor:pointer;font-weight:600;color:var(--rsg-blue,#034a7d);list-style:none;margin-bottom:14px}
.hs .search-request details.more summary::before{content:"+ "}.hs .search-request details.more[open] summary::before{content:"– "}
.hs .search-request .quick-note{font-size:13px;color:var(--muted,#727272);margin:-6px 0 18px}
.faq-list{max-width:820px;margin:0 auto}.faq-list details{background:#fff;margin-bottom:10px;padding:18px 22px;box-shadow:0 2px 12px rgba(0,0,0,.05)}
.faq-list summary{cursor:pointer;font-weight:600;color:var(--color-ink)}.faq-list details p{margin:12px 0 0}
.steps{counter-reset:s;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px;margin-top:26px}
.steps li{list-style:none;background:#fff;padding:22px;box-shadow:0 2px 14px rgba(0,0,0,.06);position:relative}
.steps li::before{counter-increment:s;content:counter(s);display:inline-flex;width:34px;height:34px;border-radius:50%;background:var(--rsg-blue);color:#fff;align-items:center;justify-content:center;font-weight:600;margin-bottom:10px}
.daily-pt{background:#fff;border-left:4px solid #c9a45c;padding:20px 24px;margin-top:28px}
.daily-pt h2{margin-top:0!important;font-size:1.2rem}
.site-nav .nav-lang{display:none}
@media (max-width:1240px){.site-header .lang-links.lang-badge{display:none}.site-nav .nav-lang{display:block}}
.blog-post-hero .eyebrow a,.listings-hero .eyebrow a{color:inherit;text-decoration:underline;text-underline-offset:3px}
@media (max-width:640px){body{padding-bottom:76px}}
.hood-tile:not(:has(img)){background:linear-gradient(135deg,#023a63,#034a7d 60%,#648ad2)}
.hood-grid-all{grid-template-columns:repeat(4,1fr)}.hood-grid-all .hood-tile{grid-column:auto;min-height:220px}
@media (max-width:820px){.hood-grid-all{grid-template-columns:1fr 1fr}}
.calc-grid{display:grid;grid-template-columns:1.2fr 1fr;gap:32px;align-items:start}
@media (max-width:820px){.calc-grid{grid-template-columns:1fr}}
.calc-inputs{background:#fff;padding:26px;box-shadow:0 6px 26px rgba(0,0,0,.08);display:grid;gap:14px}
.calc-inputs label{display:block;font-size:13px;color:var(--color-ink-soft)}
.calc-inputs input,.calc-inputs select{width:100%;height:46px;border:1px solid var(--color-border);padding:0 12px;font:inherit;color:var(--color-ink);margin-top:4px;background:#fff}
.calc-inputs small{display:block;font-size:11.5px;margin-top:4px;opacity:.85}
.calc-result{background:var(--rsg-blue);color:#fff;padding:28px;position:sticky;top:96px}
.calc-result .eyebrow{color:rgba(255,255,255,.8)}.calc-total{font-family:var(--font-display);font-size:2.6rem;margin:4px 0 14px;color:#fff}
.calc-lines{list-style:none;padding:0;margin:0 0 16px}.calc-lines li{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid rgba(255,255,255,.18);font-size:15px}
.calc-lines li.sub{opacity:.8;font-size:13.5px}.calc-rate-src{font-size:12px;opacity:.8}
.btn-wa{background:#25D366!important;border-color:#25D366!important;color:#fff!important}
.calc-disclaimer{font-size:12px;color:var(--color-ink-soft);margin-top:18px;max-width:820px}
.hood-region{font-size:1.15rem;letter-spacing:.12em;text-transform:uppercase;color:var(--rsg-blue);margin:38px 0 14px}
.hood-region:first-child{margin-top:0}
.hood-all-list{columns:3;column-gap:28px;margin:18px 0 0;padding:0;list-style:none}.hood-all-list li{margin:0 0 6px}
@media (max-width:820px){.hood-all-list{columns:2}}
/* LEADGEN:END */
"""


def page_lang(path, s):
    m = re.search(r'<html lang="([a-z]{2})', s)
    return m.group(1) if m else "en"


def wa_link(lang):
    from urllib.parse import quote
    return f"https://wa.me/{WA}?text={quote(WA_MSG.get(lang, WA_MSG['en']))}"


def meta(s, attr, key):
    m = re.search(rf'<meta {attr}="{re.escape(key)}" content="([^"]*)"', s)
    return m.group(1) if m else None


def patch_html(path):
    s = open(path, encoding="utf-8").read()
    o = s
    lang = page_lang(path, s)
    # 1. team images -> own copies
    for f, local in TEAM.items():
        s = s.replace(CDN + f, local)
    # 2. strip Netlify HUD (served-page injection)
    s = re.sub(r'\s*<script async src="/\.netlify/scripts/hud[^>]*></script>', "", s)
    # 3. forms: restore Netlify markers
    def fix_form(m):
        tag = m.group(0)
        if "name=" not in tag or "data-netlify" in tag:
            return tag
        return tag[:-1] + ' data-netlify="true" netlify-honeypot="bot-field">'
    s = re.sub(r"<form\b[^>]*>", fix_form, s)
    # 4. share tags
    if "noindex" not in s:
        title = re.search(r"<title>(.*?)</title>", s, re.S)
        title = title.group(1).strip() if title else "Vinicius Cadengue | Miami Real Estate"
        desc = meta(s, "name", "description") or ""
        can = re.search(r'<link rel="canonical" href="([^"]+)"', s)
        url = can.group(1) if can else SITE + "/"
        img = meta(s, "property", "og:image") or f"{SITE}/images/og-cover.jpg"
        add = []
        if not meta(s, "property", "og:title"):
            add.append(f'<meta property="og:type" content="website">\n<meta property="og:title" content="{title}">\n<meta property="og:description" content="{desc}">\n<meta property="og:url" content="{url}">')
        if not meta(s, "property", "og:site_name"):
            add.append('<meta property="og:site_name" content="Vinicius Cadengue | Miami Real Estate">')
        if not meta(s, "property", "og:image"):
            add.append(f'<meta property="og:image" content="{img}">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">')
        if not meta(s, "name", "twitter:card"):
            add.append(f'<meta name="twitter:card" content="summary_large_image">')
        if not meta(s, "name", "twitter:image"):
            add.append(f'<meta name="twitter:image" content="{img}">')
        if add:
            block = "\n".join(add) + "\n"
            s = s.replace("</head>", block + "</head>", 1)
    # 5. language links (replace the static PT·EN·ES badge/span)
    links = ('<span class="lang-links"><a href="/pt/" hreflang="pt"%s>PT</a>&middot;<a href="/" hreflang="en"%s>EN</a>&middot;<a href="/es/" hreflang="es"%s>ES</a></span>'
             % tuple(' aria-current="true"' if lang == l else "" for l in ("pt", "en", "es")))
    s = re.sub(r"<a class='lang-badge'[^>]*>PT &middot; EN &middot; ES</a>", links.replace('class="lang-links"', 'class="lang-links lang-badge"'), s)
    s = s.replace("<span>PT &middot; EN &middot; ES</span>", links)
    # 6. floating WhatsApp button
    s = re.sub(r"\s*<!-- WA:START -->.*?<!-- WA:END -->", "", s, flags=re.S)
    btn = (f'\n<!-- WA:START --><a class="wa-float" href="{html.escape(wa_link(lang))}" target="_blank" rel="noopener" '
           f'aria-label="{WA_LABEL[lang]}" data-wa="float">{WA_ICON}<span>{WA_LABEL[lang]}</span></a><!-- WA:END -->')
    if "</body>" in s:
        s = s.replace("</body>", btn + "\n</body>", 1)
    # 6b. Português / Español links inside the mobile menu
    if 'class="nav-lang"' not in s and '<nav class="site-nav" id="site-nav">' in s:
        s = re.sub(r'(<nav class="site-nav" id="site-nav">.*?)(\n\s*</nav>)',
                   lambda m: m.group(1) + '\n      <a class="nav-lang" href="/pt/" hreflang="pt">Português</a>\n      <a class="nav-lang" href="/es/" hreflang="es">Español</a>' + m.group(2), s, count=1, flags=re.S)
    # 6c. tracking loader (js/track.js does nothing until GA_ID is set)
    s = re.sub(r'\s*<!-- TRACK:START -->.*?<!-- TRACK:END -->', "", s, flags=re.S)
    if "</body>" in s:
        s = s.replace("</body>", f'<!-- TRACK:START --><script>window.GA_ID="{GA_ID}";</script><script src="/js/track.js" defer></script><!-- TRACK:END -->\n</body>', 1)
    # 6d. footer: new lead pages
    foot = s.split('<footer', 1)
    if len(foot) == 2 and 'href="/neighborhoods/"' not in foot[1]:
        s = foot[0] + '<footer' + re.sub(r'(<h4>Explore</h4>)', r'\1\n      <p><a href="/neighborhoods/">Neighborhoods</a> &middot; <a href="/mortgage-calculator/">Cost Calculator</a></p>\n      <p><a href="/pt/guia/">Guia grátis (PT)</a> &middot; <a href="/pt/mercado/">Mercado em português</a></p>', foot[1], count=1)
    # 7. footer: language pages
    if "/pt/" not in s.split('<footer', 1)[-1]:
        s = re.sub(r'(<h4>Explore</h4>)', r'\1\n      <p><a href="/pt/">Em Português</a> &middot; <a href="/es/">En Español</a></p>', s, count=1)
    if s != o:
        open(path, "w", encoding="utf-8").write(s)
        return True
    return False


def patch_css():
    p = "css/styles.css"
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"\n?/\* LEADGEN:START.*?LEADGEN:END \*/\n?", "\n", s, flags=re.S)
    s = s.rstrip() + "\n" + CSS_BLOCK
    open(p, "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    pages = [p for p in glob.glob("**/*.html", recursive=True) if not p.startswith(("_", "node_modules"))]
    changed = [p for p in sorted(pages) if patch_html(p)]
    patch_css()
    left = [p for p in pages if "idxboostcdn" in open(p, encoding="utf-8").read()]
    print(f"patched {len(changed)} of {len(pages)} pages; pages still using team CDN: {left or 'none'}")
