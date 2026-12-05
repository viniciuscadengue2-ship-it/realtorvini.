#!/usr/bin/env python3
"""Miami Real Estate Daily — page generator for realtorvini.com.

Usage (from the site root):  python3 build_daily.py post.json
  - writes blog/daily/<slug>.html (NewsArticle + FAQ + Breadcrumb schema, lead box, Portuguese summary)
  - writes images/daily/<date>.jpg share image (needs Pillow + Poppins fonts if available)
  - upserts blog/daily/posts.json, rebuilds blog/daily/index.html, blog/daily/feed.xml,
    the "latest edition" card on blog/index.html, and sitemap.xml
Run  python3 build_daily.py --rebuild  to regenerate indexes/sitemap only.
Weekly Portuguese edition:  python3 build_daily.py --pt post-pt.json  -> /pt/mercado/<slug>.html + /pt/mercado/ index
(same JSON fields, written in Brazilian Portuguese; pt_summary is ignored).

post.json fields: date (YYYY-MM-DD), headline (text after "Miami Real Estate News, <date>: "),
description (<=160 chars), intro, snapshot[{value,label,note}], stories[{tag,headline,body[],take,
sources[{name,url}]}], faq[{q,a}], bottomline, pt_summary[] (paragraphs, Portuguese),
optional rate30 / rate15 / rate_date (latest Freddie Mac PMMS, verified) -> data/market.json for the calculator.
"""
import json, sys, os, re, html, datetime, glob
from email.utils import format_datetime

SITE = "https://realtorvini.com"
E = html.escape
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
ABBR = ["Jan.","Feb.","March","April","May","June","July","Aug.","Sept.","Oct.","Nov.","Dec."]

LBL = {
  "en": dict(base="/blog/daily/", reg="blog/daily/posts.json", series="Miami Real Estate Daily", take="My take:", source="Source:",
             faq="Miami real estate questions people are asking", bottom="Bottom line", all="All editions", by="By Vinicius Cadengue, Miami Realtor &middot; Riley Smith Group at Compass",
             title="Miami Real Estate News, {d}: {h}", blog="Blog", blog_url="/blog/",
             author="Miami realtor with Riley Smith Group at Compass in Coconut Grove &middot; Florida license #36244857. I help local and international buyers, sellers and investors across Miami &mdash; in Portuguese, English and Spanish.",
             written="Written by Vinicius Cadengue", about="About me"),
  "pt": dict(base="/pt/mercado/", reg="pt/mercado/posts.json", series="Mercado Imobiliário de Miami", take="Minha visão:", source="Fonte:",
             faq="Perguntas que brasileiros fazem sobre Miami", bottom="Resumo", all="Todas as edições", by="Por Vinicius Cadengue, corretor em Miami &middot; Riley Smith Group na Compass",
             title="Mercado Imobiliário de Miami, semana de {d}: {h}", blog="Blog em português", blog_url="/pt/mercado/",
             author="Corretor de imóveis em Miami, membro da Riley Smith Group na Compass, em Coconut Grove &middot; licença FL #36244857. Ajudo brasileiros e estrangeiros a comprar, vender e investir em Miami, em português.",
             written="Escrito por Vinicius Cadengue", about="Sobre mim"),
}
PT_MONTHS = ["janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"]

STATIC_PAGES = [("/",1.0,"weekly"),("/pt/",0.9,"monthly"),("/es/",0.9,"monthly"),("/homes-for-sale",0.9,"monthly"),
    ("/sell.html",0.8,"monthly"),("/buy.html",0.8,"monthly"),("/guide.html",0.7,"monthly"),("/blog/",0.8,"daily"),
    ("/blog/daily/",0.9,"daily"),("/blog/buying-real-estate-in-miami-as-an-international-buyer.html",0.7,"yearly"),
    ("/blog/condo-vs-single-family-home-in-miami.html",0.6,"yearly"),("/blog/coconut-grove-real-estate-guide.html",0.6,"yearly"),
    ("/neighborhoods/",0.8,"monthly"),("/pt/bairros/",0.8,"monthly"),("/mortgage-calculator/",0.8,"monthly"),("/pt/calculadora/",0.8,"monthly"),
    ("/pt/guia/",0.8,"monthly"),("/pt/mercado/",0.8,"weekly")] + [("/" + os.path.dirname(f).replace(os.sep, "/") + "/",0.7,"monthly")
    for f in sorted(glob.glob("neighborhoods/*/index.html") + glob.glob("pt/bairros/*/index.html"))]


def d2(datestr):
    d = datetime.date.fromisoformat(datestr)
    return d, f"{MONTHS[d.month-1]} {d.day}, {d.year}", f"{ABBR[d.month-1]} {d.day}, {d.year}"


def slug_for(datestr, lang="en"):
    d = datetime.date.fromisoformat(datestr)
    if lang == "pt":
        m = PT_MONTHS[d.month-1].replace("ç", "c")
        return f"mercado-imobiliario-miami-semana-{d.day}-de-{m}-de-{d.year}"
    return f"miami-real-estate-news-{MONTHS[d.month-1].lower()}-{d.day}-{d.year}"


def pt_date(datestr):
    d = datetime.date.fromisoformat(datestr)
    return f"{d.day} de {PT_MONTHS[d.month-1]} de {d.year}"


def shell():
    """Header and footer copied from an existing daily post, so the design always matches the site."""
    ref = sorted(glob.glob("blog/daily/miami-real-estate-news-*.html"))[0]
    s = open(ref, encoding="utf-8").read()
    header = s[s.index('<header class="site-header"'):s.index("</header>") + 9]
    footer = s[s.index('<footer class="site-footer">'):s.index("</footer>") + 9]
    return header, footer


def og_image(path, kicker, title):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    W, H = 1200, 630
    bg = Image.new("RGB", (W, H)); d = ImageDraw.Draw(bg)
    for x in range(W):
        t = x / W; d.line([(x, 0), (x, H)], fill=tuple(int(a*(1-t)+b*t) for a, b in zip((2, 58, 99), (3, 74, 125))))
    try:
        hs = Image.open("images/vinicius-headshot.jpg"); tw = 360; w, h = hs.size; s = H/(h*0.8)
        hs = hs.resize((int(w*s), int(h*s))); l = (hs.width-tw)//2; bg.paste(hs.crop((l, 0, l+tw, H)), (W-tw, 0))
        fade = Image.new("L", (120, H)); fd = ImageDraw.Draw(fade)
        for i in range(120): fd.line([(i, 0), (i, H)], fill=int(255*(1-i/120)**1.5))
        bg.paste(Image.new("RGB", (120, H), (3, 70, 120)), (W-tw, 0), fade)
    except Exception:
        tw = 0
    def font(name, size):
        for p in [f"/usr/share/fonts/truetype/google-fonts/{name}", f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if 'Bold' in name else ''}.ttf"]:
            if os.path.exists(p): return ImageFont.truetype(p, size)
        return ImageFont.load_default()
    d.text((60, 56), kicker.upper(), font=font("Poppins-Medium.ttf", 22), fill="#c9a45c")
    maxw = W - tw - 110; size = 50
    while size > 30:
        f = font("Poppins-Bold.ttf", size); words = title.split(); lines = [""]
        for wd in words:
            t = (lines[-1] + " " + wd).strip()
            if d.textlength(t, font=f) <= maxw: lines[-1] = t
            else: lines.append(wd)
        if len(lines) <= 5: break
        size -= 4
    y = 104
    for ln in lines[:5]:
        d.text((58, y), ln, font=f, fill="white"); y += int(size*1.25)
    d.line([(60, y+18), (200, y+18)], fill="#c9a45c", width=3)
    d.text((60, H-70), "realtorvini.com  |  Vinicius Cadengue · Riley Smith Group at Compass", font=font("Poppins-Medium.ttf", 20), fill="white")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bg.save(path, quality=84, optimize=True, progressive=True)
    return True


def lead_box(lang="en"):
    from urllib.parse import quote
    if lang == "pt":
        wa = "https://wa.me/15128847277?text=" + quote("Olá Vini! Li sua análise do mercado de Miami e quero conversar sobre imóveis.")
        return f'''      <!-- LEADBOX:START -->
      <aside class="lead-box">
        <h3>Pensando em comprar em Miami?</h3>
        <p>Me diga o bairro e o orçamento e eu te envio imóveis que fazem sentido, inclusive oportunidades fora do mercado. Atendimento em português.</p>
        <div class="lead-actions">
          <a class="btn btn-wa" href="{E(wa)}" target="_blank" rel="noopener" data-wa="pt-weekly">Falar no WhatsApp</a>
          <a class="btn btn-white" href="/pt/guia/">Baixar o guia grátis</a>
          <a class="btn btn-outline-white" href="/pt/calculadora/">Calcular custo mensal</a>
        </div>
      </aside>
      <!-- LEADBOX:END -->
'''
    wa = "https://wa.me/15128847277?text=" + quote("Hi Vini! I read your Miami Real Estate Daily and I'd like to talk about Miami real estate.")
    return f'''      <!-- LEADBOX:START -->
      <aside class="lead-box">
        <h3>What does today&rsquo;s news mean for your move?</h3>
        <p>Tell me your neighborhood and budget and I&rsquo;ll send you the homes that match, including new and off-market listings. Português, English or Español.</p>
        <div class="lead-actions">
          <a class="btn btn-wa" href="{E(wa)}" target="_blank" rel="noopener" data-wa="daily">WhatsApp me</a>
          <a class="btn btn-white" href="/homes-for-sale">Get matching homes</a>
          <a class="btn btn-outline-white" href="/#home-value-report">Free home value report</a>
        </div>
      </aside>
      <!-- LEADBOX:END -->
'''


def build_post(p, lang="en"):
    c = LBL[lang]
    d, long_date, short_date = d2(p["date"])
    if lang == "pt":
        long_date = short_date = pt_date(p["date"])
    slug = slug_for(p["date"], lang); url = f"{SITE}{c['base']}{slug}.html"
    title = c["title"].format(d=short_date, h=p["headline"])
    img_rel = f"/images/daily/{'pt-' if lang == 'pt' else ''}{p['date']}.jpg"
    has_img = og_image("." + img_rel, f"{c['series']} · {short_date}", p["headline"])
    img = SITE + (img_rel if has_img else "/images/og-cover.jpg")
    author = {"@type": "Person", "name": "Vinicius Cadengue", "alternateName": "Vini Cadengue", "url": SITE + "/",
              "image": SITE + "/images/vinicius-headshot.jpg", "jobTitle": "Real Estate Advisor",
              "worksFor": {"@type": "RealEstateAgent", "name": "Riley Smith Group at Compass", "address": {"@type": "PostalAddress",
                "streetAddress": "2550 South Bayshore Drive, Suite 205", "addressLocality": "Miami", "addressRegion": "FL", "postalCode": "33133", "addressCountry": "US"}},
              "knowsLanguage": ["pt", "en", "es"], "sameAs": ["https://www.instagram.com/vinicadengue/", "https://rileysmithgroup.com/agent/vinicius-cadengue/"]}
    art = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title[:110], "description": p["description"],
           "image": [img], "datePublished": p["date"], "dateModified": p["date"], "author": author,
           "publisher": {"@type": "Organization", "name": "Vinicius Cadengue | Riley Smith Group at Compass", "logo": {"@type": "ImageObject", "url": SITE + "/images/og-cover.jpg"}},
           "mainEntityOfPage": url, "url": url, "inLanguage": lang, "about": {"@type": "Place", "name": "Miami, Florida"}}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": c["blog"], "item": SITE + c["blog_url"]},
        {"@type": "ListItem", "position": 2, "name": c["series"], "item": SITE + c["base"]},
        {"@type": "ListItem", "position": 3, "name": title, "item": url}]}
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in p.get("faq", [])]}
    ld = "\n".join(f'<script type="application/ld+json">\n{json.dumps(x, indent=2, ensure_ascii=False)}\n</script>' for x in ([art, crumbs] + ([faq] if p.get("faq") else [])))
    snap = "".join(f'<div class="daily-stat"><span class="daily-stat-value">{E(x["value"])}</span><span class="daily-stat-label">{E(x["label"])}</span><span class="daily-stat-note">{E(x.get("note",""))}</span></div>' for x in p.get("snapshot", []))
    stories = ""
    for i, st in enumerate(p["stories"], 1):
        srcs = " &middot; ".join(f'<a href="{E(s["url"])}" target="_blank" rel="noopener">{E(s["name"])}</a>' for s in st["sources"])
        body = "".join(f"<p>{E(x)}</p>" for x in st["body"])
        stories += f'''
      <article class="daily-story">
        <p class="blog-date">{E(st["tag"])}</p>
        <h2>{i}. {E(st["headline"])}</h2>
        {body}
        <p class="daily-take"><strong>{c["take"]}</strong> {E(st["take"])}</p>
        <p class="daily-source">{c["source"]} {srcs}</p>
      </article>
'''
    faqs = "".join(f'<div class="daily-faq"><h3>{E(f["q"])}</h3><p>{E(f["a"])}</p></div>' for f in p.get("faq", []))
    pt = ""
    if lang == "en" and p.get("pt_summary"):
        pt = '<section class="daily-pt" lang="pt-BR"><h2>Resumo em português</h2>' + "".join(f"<p>{E(x)}</p>" for x in p["pt_summary"]) + \
             '<p><a href="/pt/">Corretor brasileiro em Miami &rarr;</a></p></section>'
    header, footer = shell()
    header = header.replace(' aria-current="page"', "").replace('<a href="/blog/">Blog</a>', '<a href="/blog/" aria-current="page">Blog</a>')
    rss = f'<link rel="alternate" type="application/rss+xml" title="Miami Real Estate Daily" href="{SITE}/blog/daily/feed.xml">\n' if lang == "en" else f'<link rel="alternate" hreflang="en" href="{SITE}/blog/daily/">\n'
    out = f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{E(title)} | Vinicius Cadengue</title>
<meta name="description" content="{E(p["description"])}">
<link rel="canonical" href="{url}">
{rss}<meta property="og:type" content="article">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(p["description"])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="article:published_time" content="{p["date"]}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{img}">
<link rel="icon" type="image/svg+xml" href="/images/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500&family=Open+Sans:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/styles.css">
{ld}
</head>
<body>

{header}

<main>
  <section class="section blog-post-hero">
    <div class="container">
      <p class="eyebrow"><a href="{c['blog_url']}">{c['blog']}</a> &middot; <a href="{c['base']}">{c['series']}</a></p>
      <h1>{E(title)}</h1>
      <p class="section-lede">{c['by']} &middot; <time datetime="{p["date"]}">{long_date}</time></p>
    </div>
  </section>

  <section class="section section-alt">
    <div class="container blog-post-body daily-body">
      <p class="daily-intro">{E(p["intro"])}</p>
      <div class="daily-snapshot" aria-label="Market snapshot">{snap}</div>
{stories}
      <h2>{c["faq"]}</h2>
      {faqs}

      <div class="daily-bottomline"><p class="eyebrow">{c["bottom"]}</p><p>{E(p["bottomline"])}</p></div>
      {pt}
{lead_box(lang)}
      <aside class="daily-author">
        <img src="/images/vinicius-headshot.jpg" alt="Vinicius Cadengue, Miami realtor" width="88" height="88" loading="lazy">
        <div>
          <p class="daily-author-name">{c["written"]}</p>
          <p>{c["author"]}</p>
          <p><a href="{"/pt/" if lang == "pt" else "/#about"}">{c["about"]}</a> &middot; <a href="https://www.instagram.com/vinicadengue/" target="_blank" rel="noopener">@vinicadengue</a> &middot; <a href="tel:+15128847277">(512) 884-7277</a></p>
        </div>
      </aside>
      <p class="daily-nav"><a href="{c['base']}">{c["all"]}</a></p>
    </div>
  </section>
</main>

{footer}

<script src="/js/main.js"></script>
</body>
</html>
'''
    os.makedirs("." + c["base"], exist_ok=True)
    open(f".{c['base']}{slug}.html", "w", encoding="utf-8").write(out)
    if p.get("rate30") and p.get("rate_date"):  # feeds the calculator's default rate
        os.makedirs("data", exist_ok=True)
        json.dump({"rate30": p["rate30"], "rate15": p.get("rate15"), "rate_date": p["rate_date"], "source": "Freddie Mac PMMS"}, open("data/market.json", "w"))
    reg = load_registry(lang)
    reg = [r for r in reg if r["date"] != p["date"]]
    reg.append({"date": p["date"], "slug": slug, "title": title, "description": p["description"], "image": img})
    save_registry(reg, lang)
    return slug


def load_registry(lang="en"):
    path = LBL[lang]["reg"]
    if lang != "en":
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    # bootstrap from existing post files
    reg = []
    for f in glob.glob("blog/daily/miami-real-estate-news-*.html"):
        s = open(f, encoding="utf-8").read()
        dt = re.search(r'"datePublished": "([\d-]+)"', s).group(1)
        t = html.unescape(re.search(r"<h1>(.*?)</h1>", s, re.S).group(1)).strip()
        ds = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', s).group(1))
        reg.append({"date": dt, "slug": os.path.basename(f)[:-5], "title": t, "description": ds, "image": SITE + "/images/og-cover.jpg"})
    return reg


def save_registry(reg, lang="en"):
    reg.sort(key=lambda r: r["date"], reverse=True)
    os.makedirs(os.path.dirname(LBL[lang]["reg"]), exist_ok=True)
    json.dump(reg, open(LBL[lang]["reg"], "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def rebuild():
    reg = sorted(load_registry(), key=lambda r: r["date"], reverse=True)
    save_registry(reg)
    latest = reg[0]
    _, ld, _ = d2(latest["date"])
    # daily index
    p = "blog/daily/index.html"; s = open(p, encoding="utf-8").read()
    cards = []
    for i, r in enumerate(reg):
        _, lo, _ = d2(r["date"])
        badge = '<span class="daily-badge">Latest</span> ' if i == 0 else ""
        cards.append(f'''      <article class="blog-card">
        <a href='/blog/daily/{r["slug"]}'>
          <p class="blog-date">{badge}{lo}</p>
          <h2>{E(r["title"])}</h2>
          <p>{E(r["description"])}</p>
          <span class="blog-readmore">{"Read the Latest Edition" if i == 0 else "Read Edition"} &rarr;</span>
        </a>
      </article>''')
    s = re.sub(r'(<section class="section section-alt">\s*<div class="container blog-grid">).*?(</div>\s*</section>)',
               lambda m: m.group(1) + "\n" + "\n".join(cards) + "\n    " + m.group(2), s, count=1, flags=re.S)
    parts = [{"@type": "NewsArticle", "headline": r["title"][:110], "url": f"{SITE}/blog/daily/{r['slug']}.html", "datePublished": r["date"]} for r in reg[:30]]
    s = re.sub(r'("hasPart": )\[.*?\n  \]', lambda m: m.group(1) + json.dumps(parts, indent=2, ensure_ascii=False).replace("\n", "\n  "), s, count=1, flags=re.S)
    if "feed.xml" not in s:
        s = s.replace('<link rel="canonical"', f'<link rel="alternate" type="application/rss+xml" title="Miami Real Estate Daily" href="{SITE}/blog/daily/feed.xml">\n<link rel="canonical"', 1)
    open(p, "w", encoding="utf-8").write(s)
    # blog index card
    p = "blog/index.html"; s = open(p, encoding="utf-8").read()
    card = f'''<!-- DAILY:START -->
      <article class="blog-card daily-feature">
        <a href='/blog/daily/{latest["slug"]}'>
          <p class="blog-date"><span class="daily-badge">Latest</span> Miami Real Estate Daily &middot; {ld}</p>
          <h2>{E(latest["title"])}</h2>
          <p>{E(latest["description"])}</p>
          <span class="blog-readmore">Read the Latest Edition &rarr;</span>
        </a>
      </article>
      <!-- DAILY:END -->'''
    s = re.sub(r"<!-- DAILY:START -->.*?<!-- DAILY:END -->", card, s, count=1, flags=re.S)
    open(p, "w", encoding="utf-8").write(s)
    # RSS
    items = ""
    for r in reg[:30]:
        dt = datetime.datetime.fromisoformat(r["date"] + "T07:00:00-05:00")
        items += f'''  <item><title>{E(r["title"])}</title><link>{SITE}/blog/daily/{r["slug"]}.html</link><guid>{SITE}/blog/daily/{r["slug"]}.html</guid><pubDate>{format_datetime(dt)}</pubDate><description>{E(r["description"])}</description></item>\n'''
    open("blog/daily/feed.xml", "w", encoding="utf-8").write(f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Miami Real Estate Daily — Vinicius Cadengue</title>
  <link>{SITE}/blog/daily/</link>
  <description>Daily Miami real estate news — mortgage rates, Miami-Dade prices, condos and local deals — explained by Miami realtor Vinicius Cadengue (Riley Smith Group at Compass).</description>
  <language>en-us</language>
{items}</channel></rss>
''')
    # sitemap
    today = datetime.date.today().isoformat()
    urls = [f"  <url><loc>{SITE}{u}</loc><lastmod>{latest['date'] if u in ('/blog/','/blog/daily/') else today}</lastmod><changefreq>{c}</changefreq><priority>{pr}</priority></url>" for u, pr, c in STATIC_PAGES]
    urls += [f"  <url><loc>{SITE}/blog/daily/{r['slug']}.html</loc><lastmod>{r['date']}</lastmod><changefreq>never</changefreq><priority>0.6</priority></url>" for r in reg]
    ptreg = load_registry("pt")
    urls += [f"  <url><loc>{SITE}/pt/mercado/{r['slug']}.html</loc><lastmod>{r['date']}</lastmod><changefreq>never</changefreq><priority>0.6</priority></url>" for r in ptreg]
    if ptreg:
        pt_index(ptreg)
    open("sitemap.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
    print(f"rebuilt indexes: {len(reg)} editions, latest {latest['date']}")


def pt_index(reg):
    header, footer = shell()
    reg = sorted(reg, key=lambda r: r["date"], reverse=True)
    cards = ""
    for i, r in enumerate(reg):
        badge = '<span class="daily-badge">Mais recente</span> ' if i == 0 else ""
        cards += f'''      <article class="blog-card">
        <a href='/pt/mercado/{r["slug"]}'>
          <p class="blog-date">{badge}Semana de {pt_date(r["date"])}</p>
          <h2>{E(r["title"])}</h2>
          <p>{E(r["description"])}</p>
          <span class="blog-readmore">Ler edição &rarr;</span>
        </a>
      </article>
'''
    coll = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Mercado Imobiliário de Miami", "inLanguage": "pt", "url": SITE + "/pt/mercado/",
            "hasPart": [{"@type": "NewsArticle", "headline": r["title"][:110], "url": f"{SITE}/pt/mercado/{r['slug']}.html", "datePublished": r["date"]} for r in reg[:30]]}
    desc = "Toda semana, o mercado imobiliário de Miami explicado em português: juros, preços em Miami-Dade, condomínios e o que muda para brasileiros que compram, vendem ou investem."
    out = f'''<!DOCTYPE html>
<html lang="pt">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Mercado Imobiliário de Miami em Português (Toda Semana) | Vinicius Cadengue</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{SITE}/pt/mercado/">
<link rel="alternate" hreflang="en" href="{SITE}/blog/daily/">
<meta property="og:type" content="website">
<meta property="og:title" content="Mercado Imobiliário de Miami em Português">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{SITE}/pt/mercado/">
<meta property="og:image" content="{SITE}/images/og-cover-pt.jpg">
<link rel="icon" type="image/svg+xml" href="/images/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500&family=Open+Sans:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/styles.css">
<script type="application/ld+json">
{json.dumps(coll, indent=1, ensure_ascii=False)}
</script>
</head>
<body>

{header}

<main>
  <section class="section listings-hero">
    <div class="container">
      <p class="eyebrow"><a href="/pt/">Português</a> &middot; Toda semana</p>
      <h1>Mercado Imobiliário de Miami</h1>
      <p class="section-lede">{desc}</p>
    </div>
  </section>
  <section class="section section-alt">
    <div class="container blog-grid">
{cards}    </div>
  </section>
</main>

{footer}

<script src="/js/main.js"></script>
</body>
</html>
'''
    os.makedirs("pt/mercado", exist_ok=True)
    open("pt/mercado/index.html", "w", encoding="utf-8").write(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    lang = "pt" if args[:1] == ["--pt"] else "en"
    if lang == "pt":
        args = args[1:]
    if args and args[0] != "--rebuild":
        post = json.load(open(args[0], encoding="utf-8"))
        for k in ("date", "headline", "description", "intro", "stories", "bottomline"):
            assert post.get(k), f"post.json missing {k}"
        print("wrote", build_post(post, lang))
    rebuild()
