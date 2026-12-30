"""Build the reading website from portrait/*.md.

  python build_site.py

Reads the chapters, data/corpus.json (hadith text) and data/links.json (from match_links.py),
and writes plain HTML to site/. Stops if any citation has no hadith text or no link.
"""
import html, json, re, shutil, sys
from pathlib import Path

ID = r"\[((?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?)\]"
SHORT = {"bukhari": "Bukhari", "muslim": "Muslim", "shamail": "Shama’il", "adab": "Al-Adab"}
FULL = {"bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim", "shamail": "Shama’il Muhammadiyah", "adab": "Al-Adab Al-Mufrad"}
TOPICS = {
    "appearance": "His appearance", "dress-grooming": "Dress and grooming", "speech-humor": "Speech and humour",
    "emotions": "Emotions", "manners": "Manners", "home-family": "Home and family", "children": "Children",
    "food-drink": "Food and drink", "sleep-routine": "Sleep and routine", "worship": "Worship",
    "dua-dhikr": "Dua and dhikr", "leadership-courage": "Leadership and courage",
    "generosity-simplicity": "Generosity and simplicity", "mercy-forgiveness": "Mercy and forgiveness",
    "animals": "Animals", "likes-dislikes": "Likes and dislikes", "hardship-final-days": "Hardship and final days"}
STARTS = {"a-day-with-him": "A day with him", "ten-things": "Ten things that bring him close", "seven-sunnahs": "Seven small sunnahs"}

corpus = json.loads(Path("data/corpus.json").read_text(encoding="utf-8"))
links = json.loads(Path("data/links.json").read_text(encoding="utf-8"))
for i, l in links.items():
    if "text" in l: corpus[i]["text"] = l["text"]
    if "book" in l: corpus[i]["book"] = l["book"].replace("(pbuh)", "ﷺ")
out = Path("site")
where, cites = {}, 0


def label(i):
    return links[i]["number"].replace("-", "\u2013")


def words(t): return [(m[0].lower(), m.start(), m.end()) for m in re.finditer(r"[^\W_]+", t)]


def marks(quotes, text):
    """Character ranges in the hadith that the chapter quotes, so the card can highlight them."""
    have, spans = words(text), []
    for q in quotes:
        for part in re.split(r"\.\.\.|…", q):
            want = [w for w, _, _ in words(part)]
            if len(want) < 2: continue
            for k in range(len(have) - len(want) + 1):
                if [w for w, _, _ in have[k:k + len(want)]] == want:
                    spans.append((have[k][1], have[k + len(want) - 1][2])); break
    merged = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]: merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else: merged.append((a, b))
    return ",".join(f"{a}-{b}" for a, b in merged)


def inline(t, page, used):
    """Markdown line to HTML, with each [id] turned into a sunnah.com link."""
    quotes = re.findall(r'"([^"]+)"', t)

    def cite(m):
        global cites
        i = m[1]; cites += 1
        used.add(i); where.setdefault(i, set()).add(page)
        k = marks(quotes, corpus[i]["text"])
        return (f'<a class="cite" href="https://sunnah.com/{links[i]["path"]}" data-id="{i}"'
                + (f' data-m="{k}"' if k else "") + f'>{SHORT[i.split(":")[0]]} {label(i)}</a>')
    t = re.sub(r"\s*((?:\[\w+:[\d.]+\]\s*)+)([.,;:])", lambda m: f"{m[2]} {m[1].strip()}", t)  # full stop, then source
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", t)
    t = re.sub(r"(\w)'(?=\w)", "\\1\u2019", t)
    return re.sub(ID, cite, t)


def hadith(used):
    d = {i: {"c": f'{FULL[i.split(":")[0]]} {label(i)}', "b": corpus[i]["book"].split(" / ", 1)[-1],
             "t": corpus[i]["text"], **({"g": 1} if i.startswith(("shamail", "adab")) else {})} for i in sorted(used)}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def nav_link(slug, text, here): return f'<a href="{slug}.html"{" aria-current=page" if slug == here else ""}>{text}</a>'


def shell(slug, title, desc, body, used):
    menu = ('<ul class="start">' + "".join(f"<li>{nav_link(s, t, slug)}</li>" for s, t in STARTS.items())
            + f'<li>{nav_link("sources", "All sources", slug)}</li></ul><ul>'
            + "".join(f"<li>{nav_link(s, t, slug)}</li>" for s, t in TOPICS.items()) + "</ul>")
    top = "".join(nav_link(s, t, slug).replace("<a ", '<a class="top" ') for s, t in
                  {"a-day-with-him": "A day", "ten-things": "Ten things", "seven-sunnahs": "Seven sunnahs", "sources": "Sources"}.items())
    radio = lambda n, opts: "".join(f'<label><input type="radio" name="{n}" value="{v}"><span>{t}</span></label>' for v, t in opts)
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<script>
(function (d) {{
  var get = function (k) {{ try {{ return localStorage.getItem(k); }} catch (e) {{}} }};
  d.dataset.theme = get("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  d.dataset.size = get("size") || "1";
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {{
    setTimeout(function () {{ delete d.dataset.motion; }}, 1200);
    d.dataset.motion = "pending";
  }}
}})(document.documentElement);
</script>
<link rel="preload" href="fonts/literata.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
<script src="gsap.min.js" defer></script>
<script src="ScrollTrigger.min.js" defer></script>
<script src="app.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to the text</a>
<header class="bar"><div class="wrap">
<a class="home" href="index.html">Knowing him ﷺ</a>
{top}
<button type="button" popovertarget="menu">Chapters</button>
<button type="button" popovertarget="settings">Text size</button>
</div><div class="progress"></div></header>
<nav id="menu" class="panel" popover aria-label="All pages">{menu}</nav>
<div id="settings" class="panel" popover>
<fieldset><legend>Text size</legend>{radio("size", [("1", "Normal"), ("2", "Large"), ("3", "Larger")])}</fieldset>
<fieldset><legend>Background</legend>{radio("theme", [("light", "Light"), ("dark", "Dark")])}</fieldset>
</div>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<p>A study aid, not a scholarly work. Best read alongside a teacher.</p>
<p>English translations as carried by <a href="https://sunnah.com">sunnah.com</a>. <a href="sources.html">See every hadith used</a>.</p>
</div></footer>
<div id="card" popover="manual" role="group" aria-label="Hadith text">
<header><strong></strong><span class="book"></span></header>
<div class="text"></div>
<footer><a href="https://sunnah.com">Open on sunnah.com</a><span class="grade">Check the grade before sharing</span><button type="button" class="close">Close</button></footer>
</div>
<script type="application/json" id="hadith">{hadith(used)}</script>
</body>
</html>
"""
    (out / f"{slug}.html").write_text(page, encoding="utf-8", newline="\n")


def chapter(slug, n):
    used, src = set(), Path(f"portrait/{slug}.md").read_text(encoding="utf-8")
    title = re.search(r"^## (.+)$", src, re.M)[1]
    intro, *parts = re.split(r"^### ", src.split("\n", 1)[1] if src.startswith("## ") else src.split(f"## {title}", 1)[1], flags=re.M)
    lead = "".join(f'<p class="lead" data-intro>{inline(p.strip(), slug, used)}</p>' for p in intro.strip().split("\n\n") if p.strip())
    body, toc = "", ""
    for part in parts:
        head, rest = part.split("\n", 1); sid = re.sub(r"\W+", "-", head.strip().lower())
        toc += f'<li><a href="#{sid}">{head.strip()}</a></li>'
        body += f'<section id="{sid}"><h2 data-reveal>{html.escape(head.strip())}</h2>'
        items = []
        def flush():
            nonlocal body
            if items: body += "<ul>" + "".join(f"<li data-reveal>{x}</li>" for x in items) + "</ul>"; items.clear()
        for line in rest.split("\n"):
            line = line.strip()
            if not line: continue
            if line.startswith("- "): items.append(inline(line[2:], slug, used)); continue
            flush()
            alone = re.fullmatch(r"\*\*(.+?)\*\*", line)
            body += f"<h3 data-reveal>{html.escape(alone[1])}</h3>" if alone else f"<p data-reveal>{inline(line, slug, used)}</p>"
        flush(); body += "</section>"
    order = list(TOPICS); k = order.index(slug)
    turn = '<nav class="turn" aria-label="Chapters">'
    if k: turn += f'<a href="{order[k-1]}.html">Previous chapter<strong>{TOPICS[order[k-1]]}</strong></a>'
    turn += (f'<a href="{order[k+1]}.html">Next chapter<strong>{TOPICS[order[k+1]]}</strong></a>' if k + 1 < len(order)
             else '<a href="sources.html">Finish with<strong>All sources</strong></a>') + "</nav>"
    shell(slug, f"{TOPICS[slug]} | Knowing him ﷺ", re.sub(r"<[^>]+>", "", lead)[:155],
          f'<div class="wrap chapter"><aside class="toc"><nav aria-label="On this page"><ul>{toc}</ul></nav></aside>'
          f'<article><h1 data-intro>{html.escape(title)}</h1><p class="name" data-intro>Chapter {n} of {len(TOPICS)}, {TOPICS[slug][0].lower() + TOPICS[slug][1:]}</p>'
          f"{lead}{body}{turn}</article></div>", used)
    return title


def start_pages():
    t = Path("portrait/START-HERE.md").read_text(encoding="utf-8")
    back = {corpus[i]["cite"]: i for i in links}
    t = re.sub(r"\(\[([^\]]+)\]\(https://sunnah\.com/[^)]+\)\)", lambda m: f"[{back[m[1]]}]", t)
    t = re.sub(r"\(((?:Shama'il|Al-Adab)[^()]+\(dataset no\. \d+\))\)", lambda m: f"[{back[m[1]]}]", t)
    assert "dataset no" not in t, "unconverted citation in START-HERE.md"
    sec = {h: b.strip() for h, b in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", t, re.S | re.M)}

    used = set(); note, *paras = sec["A day with him"].split("\n\n")
    paras = paras[:7] + ["\n\n".join(paras[7:])]
    heads = ["Before dawn", "The dawn prayer", "Until sunrise", "At home", "Among people", "Some days", "Supper", "Night"]
    body = (f'<section class="band b1"><div class="wrap"><h1 class="measure day" data-intro>A day with him</h1>'
            f'<p class="measure" data-intro>{inline(note.strip('*'), 'a-day-with-him', used)}</p></div></section>')
    for k, (h, p) in enumerate(zip(heads, paras, strict=True), 1):
        body += (f'<section class="band b{k}"><div class="wrap"><div class="measure" data-reveal><h2>{h}</h2>'
                 + "".join(f"<p>{inline(x, 'a-day-with-him', used)}</p>" for x in p.split("\n\n")) + "</div></div></section>")
    body += '<div class="wrap measure"><nav class="turn" aria-label="Next"><a href="ten-things.html">Next<strong>Ten things that bring him close</strong></a></nav></div>'
    shell("a-day-with-him", "A day with him | Knowing him ﷺ", "One day, assembled from many separate narrations, each linked to its source.", body, used)

    for slug, key, h1, nxt in (("ten-things", "Ten things that bring him close", "Ten things that bring him close", ("seven-sunnahs", "Seven small sunnahs to live")),
                               ("seven-sunnahs", "Seven small sunnahs to live", "Seven small sunnahs to live", ("appearance", "His appearance"))):
        used, lis, lead = set(), "", ""
        for line in sec[key].split("\n"):
            m = re.match(r"\d+\. \*\*(.+?)\*\*(.*)", line)
            if m: lis += f"<li data-reveal><div><h2>{inline(m[1].rstrip('.'), slug, used)}</h2><p>{inline(m[2].strip().lstrip('. '), slug, used)}</p></div></li>"
            elif line.strip(): lead += f'<p class="lead" data-intro>{inline(line.strip(), slug, used)}</p>'
        shell(slug, f"{h1} | Knowing him ﷺ", h1 + ", each linked to its hadith.",
              f'<div class="wrap chapter solo"><article><h1 data-intro>{h1}</h1>{lead}<ol class="items">{lis}</ol>'
              f'<nav class="turn" aria-label="Next"><a href="{nxt[0]}.html">Next<strong>{nxt[1]}</strong></a></nav></article></div>', used)


def home(titles):
    used = set()
    claim = re.search(r"2\. \*\*He waited for a child\.\*\* (.+)", Path("portrait/START-HERE.md").read_text(encoding="utf-8"))[1]
    claim = inline(re.sub(r"\(Al-Adab.*\)\)", "[adab:1142]", claim), "ten-things", used)
    cards = "".join(f'<li data-reveal><a href="{s}.html"><strong>{html.escape(titles[s])}</strong><span>{t}</span></a></li>' for s, t in TOPICS.items())
    shell("index", "Knowing him ﷺ", "The Prophet Muhammad ﷺ as the people around him described him, with every line linked to its hadith.", f"""
<section class="hero"><div class="wrap">
<h1 data-intro>Knowing him ﷺ</h1>
<p data-intro>The Prophet Muhammad as the people around him described him.</p>
<div class="actions" data-intro><a class="button" href="a-day-with-him.html">Read a day with him</a><a class="plain" href="#chapters">Browse the chapters</a></div>
</div></section>
<section class="block"><div class="wrap demo">
<div data-reveal><h2>Every line shows its source</h2>
<p>Rest on a citation, or tap it on a phone, to read the whole hadith. Click it to open sunnah.com. Try it here.</p></div>
<p class="claim" data-reveal>{claim}</p>
</div></section>
<section class="block" id="chapters"><div class="wrap">
<h2 data-reveal>Seventeen chapters</h2>
<ul class="chapters">{cards}</ul>
</div></section>
<section class="block"><div class="wrap"><div class="measure">
<h2 data-reveal>Before you read</h2>
<ul class="notes">
<li data-reveal>Sunni scholars accept Sahih al-Bukhari and Sahih Muslim as sahih collections. Shama’il Muhammadiyah and Al-Adab Al-Mufrad contain some weak narrations, and this site carries no grades. Check the grade on sunnah.com before teaching or sharing anything from those two.</li>
<li data-reveal>These are English translations, and the wording is the translator’s. Don’t build a point on a single English word.</li>
<li data-reveal>This is a study aid and not a scholarly work. It is best read alongside a teacher or a commentary on the Shama’il.</li>
</ul></div></div></section>""", used)


def sources():
    names, body = {**TOPICS, **STARTS}, ""
    key = lambda i: [int(x) if x.isdigit() else x for x in re.findall(r"\d+|[a-z]+", label(i))]
    for src in FULL:
        ids = sorted((i for i in where if i.startswith(src)), key=lambda i: (key(i)[0] if isinstance(key(i)[0], int) else 0, label(i)))
        body += f'<section id="{src}"><h2>{FULL[src]}</h2><ul class="sources">' + "".join(
            f'<li><a class="cite" href="https://sunnah.com/{links[i]["path"]}" data-id="{i}">{SHORT[src]} {label(i)}</a> '
            f'<span>{", ".join(f"<a href={s}.html>{names[s]}</a>" for s in names if s in where[i])}</span></li>' for i in ids) + "</ul></section>"
    toc = "".join(f'<li><a href="#{s}">{n}</a></li>' for s, n in FULL.items())
    shell("sources", "All sources | Knowing him ﷺ", "Every hadith used on this site, with where it is used.",
          f'<div class="wrap chapter"><aside class="toc"><nav aria-label="On this page"><ul>{toc}</ul></nav></aside><article><h1 data-intro>All sources</h1>'
          f'<p class="lead" data-intro>The {len(where)} hadith this site draws on, and the pages that use them.</p>{body}</article></div>', set(where))


if __name__ == "__main__":
    cited = {i for p in TOPICS for i in re.findall(ID, Path(f"portrait/{p}.md").read_text(encoding="utf-8"))}
    lost = [i for i in cited if i not in corpus or not links.get(i, {}).get("path")]
    if lost: sys.exit(f"no text or link for: {lost}")
    out.mkdir(exist_ok=True)
    shutil.copytree("web", out, dirs_exist_ok=True)
    titles = {s: chapter(s, n) for n, s in enumerate(TOPICS, 1)}
    start_pages(); home(titles); sources()
    print(f"{len(list(out.glob('*.html')))} pages, {cites} citations, {len(where)} hadith")
