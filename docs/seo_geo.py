#!/usr/bin/env python3
"""SEO + GEO (AI search) layer for realtorvini.com. Idempotent: safe on every publish.
Run from the site root (repo docs/) AFTER build_daily.py / build_hoods.py / patch_site.py and BEFORE gh_pages.py:
    python3 seo_geo.py

What it does
 - Neighborhood pages (EN + PT): short "<Area> Realtor" titles and descriptions, correct county in the
   Place schema (Broward areas were labelled "Miami"), a visible "Your <Area> realtor" block with
   name/address/phone/Google reviews (NAP that matches the Google Business Profile), and a
   RealEstateAgent entity with areaServed = that area. EN block links to /brazilian-realtor-miami.
 - Homepage: shorter title (Miami & Florida), Person + WebSite entities linked to the agent entity,
   hasMap -> Google Business Profile, Florida in areaServed, link to /brazilian-realtor-miami in About.
 - Service schema on /buy, /sell, /homes-for-sale; Blog schema on /blog/ and /journal/.
 - Articles / news: author linked to the Person entity (E-E-A-T for Google and AI answers).
 - Daily + PT weekly posts: title starts with the headline (the part people see in Google), date at the end.
 - noindex on thank-you / 404 / download pages; adds every indexable page missing from sitemap.xml
   (the Journal was missing).
 - /brazilian-realtor-miami (added Dec 1, 2026) is a hand-written page with its own JSON-LD; this script
   only links to it and keeps it in the sitemap.
"""
import glob, html, json, os, re, datetime

SITE = "https://realtorvini.com"
AGENT_ID = SITE + "/#vini"
PERSON_ID = SITE + "/#person"
GBP = "https://www.google.com/maps/place/?q=place_id:ChIJyRvrZsy_2YgRI7-EfpdM9rg"
REVIEW = "https://search.google.com/local/writereview?placeid=ChIJyRvrZsy_2YgRI7-EfpdM9rg"
PHONE = "+1-512-884-7277"
BR_PAGE = "/brazilian-realtor-miami"
ADDR = {"@type": "PostalAddress", "streetAddress": "2550 South Bayshore Drive, Suite 205",
        "addressLocality": "Miami", "addressRegion": "FL", "postalCode": "33133", "addressCountry": "US"}
BROWARD = {"coral-springs", "davie", "fort-lauderdale", "hallandale-beach", "hollywood", "lighthouse-point",
           "miramar", "parkland", "pembroke-pines", "plantation", "pompano-beach", "weston"}
E = html.escape


def ld(obj, marker):
    return (f'<!-- {marker}:START --><script type="application/ld+json">\n'
            f'{json.dumps(obj, ensure_ascii=False, indent=1)}\n</script><!-- {marker}:END -->')


def put_head(s, block, marker):
    s = re.sub(rf"\s*<!-- {marker}:START -->.*?<!-- {marker}:END -->", "", s, flags=re.S)
    return s.replace("</head>", block + "\n</head>", 1) if block else s


def set_title_desc(s, title, desc=None):
    s = re.sub(r"<title>.*?</title>", f"<title>{E(title)}</title>", s, count=1, flags=re.S)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*"', lambda m: m.group(1) + E(title) + '"', s, count=1)
    s = re.sub(r'(<meta name="twitter:title" content=")[^"]*"', lambda m: m.group(1) + E(title) + '"', s, count=1)
    if desc:
        for pat in (r'(<meta name="description" content=")[^"]*"', r'(<meta property="og:description" content=")[^"]*"',
                    r'(<meta name="twitter:description" content=")[^"]*"'):
            s = re.sub(pat, lambda m: m.group(1) + E(desc) + '"', s, count=1)
    return s


def lds(s):
    return list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S))


def edit_ld(s, fn):
    """Apply fn(obj)->obj|None to every JSON-LD block (None = unchanged)."""
    out, last = [], 0
    for m in lds(s):
        try:
            obj = json.loads(m.group(1))
        except Exception:
            continue
        new = fn(obj)
        if new is not None:
            out.append(s[last:m.start(1)] + "\n" + json.dumps(new, ensure_ascii=False, indent=1) + "\n")
            last = m.end(1)
    out.append(s[last:])
    return "".join(out)


def fit(*opts, n=160):
    for o in opts:
        if len(o) <= n:
            return o
    return opts[-1][:n - 1].rsplit(" ", 1)[0] + "…"


def agent_stub(area=None):
    a = {"@context": "https://schema.org", "@type": "RealEstateAgent", "@id": AGENT_ID, "name": "Vinicius Cadengue",
         "url": SITE + "/", "telephone": PHONE, "address": ADDR, "hasMap": GBP, "image": SITE + "/images/vinicius-headshot.jpg",
         "parentOrganization": {"@type": "Organization", "name": "Riley Smith Group at Compass", "url": "https://rileysmithgroup.com/"}}
    if area:
        a["areaServed"] = area
    return a


# ---------------------------------------------------------------- neighborhoods
def hood(path, lc):
    s = open(path, encoding="utf-8").read()
    slug = path.rstrip("/").split("/")[-2]
    m = re.search(r'"position": 2,\s*"name": "([^"]+)"', s)
    if not m:
        return s
    n = m.group(1)
    county = "Broward County" if slug in BROWARD else "Miami-Dade County"
    if lc == "en":
        title = fit(f"{n} Realtor & Homes Guide | Vini Cadengue", f"{n} Realtor | Vini Cadengue", n=65)
        desc = fit(f"Buying or selling in {n}, FL? Homes, lifestyle, what to check before you buy and FAQs from local realtor Vini Cadengue (Compass). PT/EN/ES.",
                   f"Buying or selling in {n}, FL? Homes, lifestyle, what to check before you buy and FAQs from local realtor Vini Cadengue (Compass).",
                   f"Buying or selling in {n}, FL? Homes, lifestyle and FAQs from local realtor Vini Cadengue (Compass).")
    elif lc == "es":
        title = fit(f"Agente Inmobiliario en {n} | Vini Cadengue", f"Realtor en {n} | Vini Cadengue", n=65)
        desc = fit(f"¿Comprar o vender en {n}, Florida? Propiedades, estilo de vida, qué revisar y preguntas frecuentes con el agente Vini Cadengue (Compass). ES/EN/PT.",
                   f"¿Comprar o vender en {n}? Propiedades, estilo de vida y preguntas frecuentes con el agente Vini Cadengue (Compass).")
    else:
        title = fit(f"Corretor Brasileiro em {n} | Vini Cadengue", f"Corretor em {n} | Vini Cadengue", n=65)
        desc = fit(f"Comprar ou vender em {n}, Flórida? Imóveis, estilo de vida, o que verificar e perguntas frequentes com o corretor brasileiro Vini Cadengue (Compass).",
                   f"Comprar ou vender em {n}? Imóveis, estilo de vida e perguntas frequentes com o corretor brasileiro Vini Cadengue (Compass).")
    s = set_title_desc(s, title, desc)

    def fix_place(o):
        if o.get("@type") == "Place":
            o["name"] = f"{n}, FL"
            o["containedInPlace"] = {"@type": "AdministrativeArea", "name": f"{county}, FL"}
            return o
    s = edit_ld(s, fix_place)
    s = put_head(s, ld(agent_stub({"@type": "Place", "name": f"{n}, FL"}), "AGENTLD"), "AGENTLD")

    # visible NAP / local-expert block, right before the FAQ section
    s = re.sub(r"\s*<!-- AGENT:START -->.*?<!-- AGENT:END -->", "", s, flags=re.S)
    if lc == "en":
        extra = " Kendall is my own neighborhood." if slug == "kendall" else ""
        more = (' <a style="color:#fff;text-decoration:underline" href="/journal/kendall-real-estate-guide-2026">Read my full Kendall buyer&rsquo;s guide &rarr;</a>'
                if slug == "kendall" else "")
        block = f'''<!-- AGENT:START -->
  <section class="section" style="padding-top:0">
    <div class="container blog-post-body">
      <div class="lead-box">
        <h2>Your {E(n)} realtor</h2>
        <p>I&rsquo;m Vinicius (Vini) Cadengue, a Florida-licensed realtor (#36244857) with Riley Smith Group at Compass. I help people buy, sell and invest in {E(n)} and across Miami-Dade and Broward, in Portuguese, English or Spanish, including international buyers purchasing from abroad. Thanks to a strong international network, I also help buyers and sellers around the world.{extra}{more}</p>
        <p>Brazilian or buying from abroad? <a style="color:#fff;text-decoration:underline" href="{BR_PAGE}">See how I help Brazilian and Portuguese-speaking clients in Miami &rarr;</a></p>
        <p>Office: 2550 South Bayshore Drive, Suite 205, Miami, FL 33133 &middot; <a style="color:#fff" href="tel:+15128847277">+1 (512) 884-7277</a></p>
        <div class="lead-actions">
          <a class="btn btn-white" href="/sell">Selling in {E(n)}? Free home value</a>
          <a class="btn btn-outline-white" href="{GBP}" target="_blank" rel="noopener">See my Google reviews</a>
        </div>
      </div>
    </div>
  </section>
  <!-- AGENT:END -->'''
    elif lc == "es":
        extra = " Kendall es mi barrio." if slug == "kendall" else ""
        block = f'''<!-- AGENT:START -->
  <section class="section" style="padding-top:0">
    <div class="container blog-post-body">
      <div class="lead-box">
        <h2>Tu agente inmobiliario en {E(n)}</h2>
        <p>Soy Vinicius (Vini) Cadengue, agente inmobiliario con licencia en la Florida (#36244857) en Riley Smith Group at Compass. Ayudo a compradores, vendedores e inversionistas en {E(n)} y en todo Miami-Dade y Broward, en español, inglés o portugués, incluso a quienes compran desde el exterior. Gracias a una sólida red internacional, también ayudo a compradores y vendedores en todo el mundo.{extra}</p>
        <p>Oficina: 2550 South Bayshore Drive, Suite 205, Miami, FL 33133 &middot; <a style="color:#fff" href="https://wa.me/15128847277">WhatsApp +1 (512) 884-7277</a></p>
        <div class="lead-actions">
          <a class="btn btn-white" href="/sell#home-value-form">¿Vendes en {E(n)}? Valoración gratis</a>
          <a class="btn btn-outline-white" href="{GBP}" target="_blank" rel="noopener">Reseñas en Google</a>
        </div>
      </div>
    </div>
  </section>
  <!-- AGENT:END -->'''
    else:
        extra = " Kendall é o meu bairro." if slug == "kendall" else ""
        block = f'''<!-- AGENT:START -->
  <section class="section" style="padding-top:0">
    <div class="container blog-post-body">
      <div class="lead-box">
        <h2>Seu corretor brasileiro em {E(n)}</h2>
        <p>Sou Vinicius (Vini) Cadengue, corretor licenciado na Flórida (#36244857) na Riley Smith Group at Compass. Ajudo brasileiros e outros compradores, vendedores e investidores em {E(n)} e em toda Miami-Dade e Broward, em português, inglês ou espanhol, inclusive quem compra do Brasil. Com uma forte rede de contatos internacional, também ajudo compradores e vendedores no mundo todo.{extra}</p>
        <p>Escritório: 2550 South Bayshore Drive, Suite 205, Miami, FL 33133 &middot; <a style="color:#fff" href="https://wa.me/15128847277">WhatsApp +1 (512) 884-7277</a></p>
        <div class="lead-actions">
          <a class="btn btn-white" href="/pt/guia/">Guia grátis do comprador brasileiro</a>
          <a class="btn btn-outline-white" href="{GBP}" target="_blank" rel="noopener">Avaliações no Google</a>
        </div>
      </div>
    </div>
  </section>
  <!-- AGENT:END -->'''
    i = s.find('<section class="section section-alt">')
    if i > 0:
        s = s[:i] + block + "\n\n  " + s[i:]
    return add_es_alt(s, slug + "/")


def add_es_alt(s, tail):
    """EN/PT neighborhood pages: point to the Spanish version (/es/barrios/) if it exists."""
    if not os.path.exists(f"es/barrios/{tail}index.html"):
        return s
    tag = f'<link rel="alternate" hreflang="es" href="{SITE}/es/barrios/{tail}">'
    if tag in s:
        return s
    return re.sub(r'(<link rel="canonical" href="[^"]+\">\n)', lambda m: m.group(1) + tag + "\n", s, count=1)


# ---------------------------------------------------------------- homepage
BRLINK = (f'<!-- BRLINK:START --><p><strong>Brazilian or Portuguese-speaking?</strong> '
          f'<a href="{BR_PAGE}">See how I help Brazilian buyers, sellers and investors in Miami &rarr;</a></p><!-- BRLINK:END -->')


def home(s):
    s = set_title_desc(s, "Vinicius Cadengue | Miami & Florida Realtor | PT · EN · ES",
                       "Vini Cadengue, Miami realtor at Compass, helps buyers and sellers across Florida and worldwide through his international network. PT · EN · ES.")

    def fix(o):
        if o.get("@type") == "RealEstateAgent" and o.get("@id") == AGENT_ID:
            o["hasMap"] = GBP
            names = [a.get("name") for a in o.get("areaServed", []) if isinstance(a, dict)]
            if "Florida" not in names:
                o.setdefault("areaServed", []).insert(0, {"@type": "State", "name": "Florida"})
            o["employee"] = {"@id": PERSON_ID}
            o["description"] = ("Miami realtor with Riley Smith Group at Compass. Trilingual (Portuguese, English, Spanish) advisor helping "
                                "buyers, sellers and investors across Florida, and clients worldwide through a strong international network, "
                                "with a focus on Brazilian and Latin American clients.")
            return o
    s = edit_ld(s, fix)
    person = {"@context": "https://schema.org", "@graph": [
        {"@type": "Person", "@id": PERSON_ID, "name": "Vinicius Cadengue", "alternateName": ["Vini Cadengue", "Realtor Vini"],
         "jobTitle": "Realtor", "url": SITE + "/", "image": SITE + "/images/vinicius-headshot.jpg",
         "telephone": PHONE, "knowsLanguage": ["pt", "en", "es"],
         "worksFor": {"@type": "Organization", "name": "Compass", "url": "https://www.compass.com/"},
         "memberOf": {"@type": "Organization", "name": "Riley Smith Group", "url": "https://rileysmithgroup.com/"},
         "alumniOf": {"@type": "CollegeOrUniversity", "name": "Fairleigh Dickinson University"},
         "hasCredential": {"@type": "EducationalOccupationalCredential", "credentialCategory": "license",
                           "name": "Florida Real Estate License #36244857"},
         "knowsAbout": ["Miami real estate", "Florida real estate", "Foreign national mortgages", "FIRPTA",
                        "Condo milestone inspections and SIRS", "Brazilian buyers in Miami"],
         "sameAs": ["https://www.instagram.com/vinicadengue/", "https://rileysmithgroup.com/agent/vinicius-cadengue/", GBP]},
        {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "Vinicius Cadengue | Miami Real Estate",
         "inLanguage": ["en", "pt", "es"], "publisher": {"@id": PERSON_ID}}]}
    s = put_head(s, ld(person, "PERSONLD"), "PERSONLD")
    # visible link to the Brazilian page inside the About section
    s = re.sub(r"\s*<!-- BRLINK:START -->.*?<!-- BRLINK:END -->", "", s, flags=re.S)
    a = s.find('id="about"')
    b = s.find('<div class="about-links">', a)
    if a > 0 and b > a:
        s = s[:b] + BRLINK + "\n        " + s[b:]
    return s


SERVICES = {
    "buy.html": ("Home buyer representation in Miami and South Florida", "Buyer's agent",
                 "Buyer representation from search to closing, in Portuguese, English or Spanish, including international and foreign national buyers."),
    "sell.html": ("Home selling and free home valuation in Miami", "Listing agent",
                  "Free home valuation, pricing strategy, marketing and negotiation for sellers in Miami-Dade and Broward."),
    "homes-for-sale.html": ("Personal home search in Miami and South Florida", "Home search",
                            "Tell Vini what you want and he sends matching listings, including new and off-market homes."),
}


def service(path, s):
    name, typ, desc = SERVICES[path]
    o = {"@context": "https://schema.org", "@type": "Service", "name": name, "serviceType": typ, "description": desc,
         "provider": agent_stub(), "areaServed": [{"@type": "State", "name": "Florida"},
                                                  {"@type": "AdministrativeArea", "name": "Miami-Dade County, FL"},
                                                  {"@type": "AdministrativeArea", "name": "Broward County, FL"}],
         "availableLanguage": ["pt", "en", "es"], "url": SITE + "/" + path.replace(".html", "")}
    return put_head(s, ld(o, "SERVICELD"), "SERVICELD")


def blog_index(path, s, name):
    o = {"@context": "https://schema.org", "@type": "Blog", "name": name, "url": SITE + "/" + path.replace("index.html", ""),
         "author": {"@type": "Person", "@id": PERSON_ID, "name": "Vinicius Cadengue"}, "inLanguage": "en"}
    return put_head(s, ld(o, "BLOGLD"), "BLOGLD")


def author_link(s):
    def fix(o):
        if o.get("@type") in ("Article", "NewsArticle", "BlogPosting") and isinstance(o.get("author"), dict):
            if o["author"].get("@id") == PERSON_ID:
                return None
            o["author"] = {"@type": "Person", "@id": PERSON_ID, "name": "Vinicius Cadengue", "url": SITE + "/", "jobTitle": "Realtor"}
            return o
    return edit_ld(s, fix)


def news_title(s, suffix_en=True):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    if not m:
        return s
    h1 = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    if ": " not in h1:
        return s
    lead, head_ = h1.split(": ", 1)
    if suffix_en:
        d = lead.replace("Miami Real Estate News, ", "")
        return set_title_desc(s, f"{head_} | Miami Real Estate News {d}")
    d = lead.replace("Mercado Imobiliário de Miami, ", "")
    return set_title_desc(s, f"{head_} | Mercado de Miami, {d}")


NOINDEX = ["thank-you.html", "404.html", "pt/guia/obrigado/index.html"]


def noindex(s):
    if 'name="robots"' in s:
        return s
    return s.replace("<head>", '<head>\n<meta name="robots" content="noindex, follow">', 1)


def sitemap():
    p = "sitemap.xml"
    sm = open(p, encoding="utf-8").read()
    have = set(re.findall(r"<loc>(.*?)</loc>", sm))
    add = []
    for f in sorted(glob.glob("**/*.html", recursive=True)):
        h = open(f, encoding="utf-8").read()
        if "http-equiv=\"refresh\"" in h or 'content="noindex' in h:
            continue
        c = re.search(r'<link rel="canonical" href="([^"]+)"', h)
        if c and c.group(1) not in have:
            m = re.search(r'"datePublished": "(\d{4}-\d\d-\d\d)', h)
            lm = m.group(1) if m else datetime.date.today().isoformat()
            add.append(f'  <url><loc>{c.group(1)}</loc><lastmod>{lm}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>')
            have.add(c.group(1))
    # drop noindex pages that slipped in
    for f in NOINDEX:
        sm = re.sub(rf"\s*<url><loc>{re.escape(SITE)}/{re.escape(f.replace('index.html', '').replace('.html', ''))}</loc>.*?</url>", "", sm)
    if add:
        sm = sm.replace("</urlset>", "\n".join(add) + "\n</urlset>")
    open(p, "w", encoding="utf-8").write(sm)
    return len(add)


def main():
    changed = 0
    for path in sorted(glob.glob("**/*.html", recursive=True)):
        s = open(path, encoding="utf-8").read()
        o = s
        if 'http-equiv="refresh"' in s:
            continue
        if re.match(r"neighborhoods/[^/]+/index\.html$", path):
            s = hood(path, "en")
        elif re.match(r"pt/bairros/[^/]+/index\.html$", path):
            s = hood(path, "pt")
        elif re.match(r"es/barrios/[^/]+/index\.html$", path):
            s = hood(path, "es")
        elif path in ("neighborhoods/index.html", "pt/bairros/index.html"):
            s = add_es_alt(s, "")
        elif path == "index.html":
            s = home(s)
        elif path in SERVICES:
            s = service(path, s)
        elif path == "blog/index.html":
            s = blog_index(path, s, "Miami Real Estate Blog by Vinicius Cadengue")
        elif path == "journal/index.html":
            s = blog_index(path, s, "The Journal: Buying, Selling and Living in Miami")
        if re.match(r"blog/daily/miami-real-estate-news-.*\.html$", path):
            s = news_title(s, True)
        elif re.match(r"pt/mercado/mercado-imobiliario-.*\.html$", path):
            s = news_title(s, False)
        if path in NOINDEX:
            s = noindex(s)
        s = author_link(s)
        if s != o:
            open(path, "w", encoding="utf-8").write(s)
            changed += 1
    added = sitemap()
    bad = []
    for path in glob.glob("**/*.html", recursive=True):
        for m in lds(open(path, encoding="utf-8").read()):
            try:
                json.loads(m.group(1))
            except Exception:
                bad.append(path)
    print(f"seo_geo: updated {changed} pages; added {added} URLs to sitemap; invalid JSON-LD: {bad or 'none'}")
    if bad:
        raise SystemExit(5)


if __name__ == "__main__":
    main()
