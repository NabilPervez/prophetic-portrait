"""Build the reading website from portrait/*.md and reflections/*.md.

  python build_site.py

The site is one book. Each chapter opens with a reflection, split into numbered sub-chapters,
and its last sub-chapter is the topic file from portrait/. Reads those, data/corpus.json (hadith text) and data/links.json (from match_links.py),
and writes plain HTML to site/. Stops if any citation has no hadith text or no link.
"""
import html, json, re, shutil, sys
from pathlib import Path

ID = r"\[((?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?)\]"
VERSE = r"\[quran:(\d+):(\d+(?:-\d+)?)\]"
SHORT = {"bukhari": "Bukhari", "muslim": "Muslim", "shamail": "Shama’il", "adab": "Al-Adab"}
FULL = {"bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim", "shamail": "Shama’il Muhammadiyah", "adab": "Al-Adab Al-Mufrad"}
CHAPTERS = {  # the book in order: page (and portrait/ file) -> reflections/ file
    "appearance": "his-face", "dress-grooming": "his-care", "speech-humor": "his-words", "manners": "his-attention",
    "home-family": "his-home", "children": "his-way-with-children", "food-drink": "his-gratitude-for-food",
    "sleep-routine": "his-rest", "worship": "his-steadiness", "dua-dhikr": "his-supplication",
    "generosity-simplicity": "his-open-hand", "mercy-forgiveness": "his-pardon", "leadership-courage": "his-courage",
    "animals": "his-way-with-animals", "likes-dislikes": "what-he-loved", "emotions": "his-tears",
    "hardship-final-days": "his-patience"}
OPENING = {"a-day-with-him": "A day with him"}
CLOSING = {"ten-things": "Ten things that bring him close", "seven-sunnahs": "Seven small sunnahs to live", "sources": "All sources"}
RECORD = "More from the hadith"

corpus = json.loads(Path("data/corpus.json").read_text(encoding="utf-8"))
links = json.loads(Path("data/links.json").read_text(encoding="utf-8"))
for i, l in links.items():
    if "text" in l: corpus[i]["text"] = l["text"]
    if "book" in l: corpus[i]["book"] = l["book"].replace("(pbuh)", "ﷺ")
out = Path("site")
written = {s: Path(f"reflections/{f}.md").read_text(encoding="utf-8") for s, f in CHAPTERS.items()}
heads = {s: re.match(r"# (.+?): (.+)", t).groups() for s, t in written.items()}  # ("His tears", "a heart that ...")
number = {s: n for n, s in enumerate(CHAPTERS, 1)}
order = {**OPENING, **{s: h[0] for s, h in heads.items()}, **CLOSING}  # every page, first to last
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
    t = re.sub(r"\s*((?:\[\w+:[\d.:-]+\]\s*)+)([.,;:])", lambda m: f"{m[2]} {m[1].strip()}", t)  # full stop, then source
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", t)
    t = re.sub(r"(\w)'(?=\w)", "\\1\u2019", t)
    t = re.sub(VERSE, lambda m: f'<a class="cite" href="https://quran.com/{m[1]}/{m[2]}">Qur\u2019an {m[1]}:{m[2].replace("-", "\u2013")}</a>', t)
    return re.sub(ID, cite, t)


def single(t):
    """Straight single quotation marks to curly ones: opening after a space or a double quote, closing elsewhere."""
    return re.sub(r"'", "\u2019", re.sub(r"""(^|[\s"(])'(?=\w)""", "\\1\u2018", t))


def hadith(used):
    d = {i: {"c": f'{FULL[i.split(":")[0]]} {label(i)}', "b": corpus[i]["book"].split(" / ", 1)[-1],
             "t": corpus[i]["text"], **({"g": 1} if i.startswith(("shamail", "adab")) else {})} for i in sorted(used)}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def nav_link(slug, text, here): return f'<a href="{slug}.html"{" aria-current=page" if slug == here else ""}>{text}</a>'


def anchor(t): return re.sub(r"\W+", "-", t.lower()).strip("-")


def subs(slug):
    """The numbered sub-chapters of a chapter: [("4.1", title, anchor)]."""
    titles = re.findall(r"^## (.+)$", written[slug], re.M) + [RECORD]
    return [(f"{number[slug]}.{k}", html.escape(single(t)), anchor(t)) for k, t in enumerate(titles, 1)]


def turn(slug):
    pages = list(order); k = pages.index(slug)
    name = lambda s: f"{number[s]}. {order[s]}" if s in number else order[s]
    out = '<nav class="turn" aria-label="Previous and next">'
    if k: out += f'<a href="{pages[k-1]}.html">Previous<strong>{name(pages[k-1])}</strong></a>'
    if k + 1 < len(pages): out += f'<a href="{pages[k+1]}.html">Next<strong>{name(pages[k+1])}</strong></a>'
    return out + "</nav>"


def shell(slug, title, desc, body, used):
    row = lambda pages: "".join(f"<li>{nav_link(s, t, slug)}</li>" for s, t in pages.items())
    menu = (f'<ul class="ends">{row(OPENING)}</ul><ol>'
            + "".join(f'<li><span>{number[s]}</span>{nav_link(s, order[s], slug)}</li>' for s in CHAPTERS)
            + f'</ol><ul class="ends">{row(CLOSING)}</ul>')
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
<button type="button" popovertarget="menu">Contents</button>
<button type="button" popovertarget="settings">Text size</button>
</div><div class="progress"></div></header>
<nav id="menu" class="panel" popover aria-label="Contents">{menu}</nav>
<div id="settings" class="panel" popover>
<fieldset><legend>Text size</legend>{radio("size", [("1", "Normal"), ("2", "Large"), ("3", "Larger")])}</fieldset>
<fieldset><legend>Background</legend>{radio("theme", [("light", "Light"), ("dark", "Dark")])}</fieldset>
</div>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<p>A study aid, not a scholarly work. Best read alongside a teacher.</p>
<p>English translations as carried by <a href="https://sunnah.com">sunnah.com</a>. Verses of the Qur’an are from Mustafa Khattab’s translation. <a href="sources.html">See every hadith used</a>.</p>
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


def reflection(slug, used):
    """The opening of a chapter and its numbered sub-chapters, from reflections/."""
    body, k = "<section>", iter(subs(slug))
    for b in written[slug].strip().split("\n\n")[1:]:
        b = b.strip()
        if b.startswith("### "): body += f"<h3 data-reveal>{html.escape(single(b[4:]))}</h3>"
        elif b.startswith("## "):
            num, title, sid = next(k)
            body += f'</section><section id="{sid}"><h2 data-reveal><span class="num">{num}</span> {title}</h2>'
        elif b.startswith("> "): body += f"<blockquote data-intro>{inline(single(b[2:]), slug, used)}</blockquote>"
        else: body += f"<p data-reveal>{inline(single(b), slug, used)}</p>"
    return body + "</section>"


def record(slug, used):
    """The last sub-chapter: the plain, cited list from portrait/."""
    src = Path(f"portrait/{slug}.md").read_text(encoding="utf-8")
    intro, *parts = re.split(r"^### ", src.split("\n", 1)[1], flags=re.M)
    num, title, sid = subs(slug)[-1]
    body = (f'<section id="{sid}" class="record"><h2 data-reveal><span class="num">{num}</span> {title}</h2>'
            + "".join(f"<p data-reveal>{inline(p.strip(), slug, used)}</p>" for p in intro.strip().split("\n\n") if p.strip()))
    for part in parts:
        head, rest = part.split("\n", 1)
        body += f"<h3 data-reveal>{html.escape(head.strip())}</h3>"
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
            body += f"<h4 data-reveal>{html.escape(alone[1])}</h4>" if alone else f"<p data-reveal>{inline(line, slug, used)}</p>"
        flush()
    return body + "</section>"


def chapter(slug):
    used = set()
    name, gift = heads[slug]; gift = single(gift[0].upper() + gift[1:])
    toc = "".join(f'<li><a href="#{sid}"><span>{num}</span> {title}</a></li>' for num, title, sid in subs(slug))
    shell(slug, f"{number[slug]}. {name} | Knowing him ﷺ", f"Chapter {number[slug]}: {name}. {gift}.",
          f'<div class="wrap chapter book"><header><p class="name" data-intro>Chapter {number[slug]}</p><h1 data-intro>{name}</h1><p class="gift" data-intro>{gift}</p></header>'
          f'<aside class="toc"><nav aria-label="In this chapter"><ul>{toc}</ul></nav></aside><article>'
          f"{reflection(slug, used)}{record(slug, used)}{turn(slug)}</article></div>", used)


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
    body += '<div class="wrap measure">' + turn('a-day-with-him') + '</div>'
    shell("a-day-with-him", "A day with him | Knowing him ﷺ", "One day, assembled from many separate narrations, each linked to its source.", body, used)

    for slug in ("ten-things", "seven-sunnahs"):
        key = h1 = CLOSING[slug]
        used, lis, lead = set(), "", ""
        for line in sec[key].split("\n"):
            m = re.match(r"\d+\. \*\*(.+?)\*\*(.*)", line)
            if m: lis += f"<li data-reveal><div><h2>{inline(m[1].rstrip('.'), slug, used)}</h2><p>{inline(m[2].strip().lstrip('. '), slug, used)}</p></div></li>"
            elif line.strip(): lead += f'<p class="lead" data-intro>{inline(line.strip(), slug, used)}</p>'
        shell(slug, f"{h1} | Knowing him ﷺ", h1 + ", each linked to its hadith.",
              f'<div class="wrap chapter solo"><article><h1 data-intro>{h1}</h1>{lead}<ol class="items">{lis}</ol>'
              f'{turn(slug)}</article></div>', used)


def home():
    used = set()
    claim = re.search(r"2\. \*\*He waited for a child\.\*\* (.+)", Path("portrait/START-HERE.md").read_text(encoding="utf-8"))[1]
    claim = inline(re.sub(r"\(Al-Adab.*\)\)", "[adab:1142]", claim), "ten-things", used)
    line = lambda s, t: f'<li><a class="title" href="{s}.html">{t}</a></li>'
    contents = "".join(
        f'<li><span class="n">{number[s]}</span><div><a class="title" href="{s}.html">{order[s]}</a><ol>'
        + "".join(f'<li><span>{num}</span><a href="{s}.html#{sid}">{t}</a></li>' for num, t, sid in subs(s)) + "</ol></div></li>" for s in CHAPTERS)
    shell("index", "Knowing him ﷺ", "The Prophet Muhammad ﷺ as the people around him described him, with every line linked to its hadith.", f"""
<section class="hero"><div class="wrap">
<h1 data-intro>Knowing him ﷺ</h1>
<p data-intro>The Prophet Muhammad as the people around him described him.</p>
<div class="actions" data-intro><a class="button" href="a-day-with-him.html">Start reading</a><a class="plain" href="#contents">See the contents</a></div>
</div></section>
<section class="block" id="contents"><div class="wrap">
<h2>Contents</h2>
<h3>To begin</h3>
<ul class="ends">{"".join(line(s, t) for s, t in OPENING.items())}</ul>
<h3>Chapters</h3>
<ol class="contents">{contents}</ol>
<h3>To finish</h3>
<ul class="ends">{"".join(line(s, t) for s, t in CLOSING.items())}</ul>
</div></section>
<section class="block"><div class="wrap demo">
<div data-reveal><h2>Every line shows its source</h2>
<p>Rest on a citation, or tap it on a phone, to read the whole hadith. Click it to open sunnah.com. Try it here.</p></div>
<p class="claim" data-reveal>{claim}</p>
</div></section>
<section class="block"><div class="wrap"><div class="measure">
<h2 data-reveal>Before you read</h2>
<ul class="notes">
<li data-reveal>Sunni scholars accept Sahih al-Bukhari and Sahih Muslim as sahih collections. Shama’il Muhammadiyah and Al-Adab Al-Mufrad contain some weak narrations, and this site carries no grades. Check the grade on sunnah.com before teaching or sharing anything from those two.</li>
<li data-reveal>These are English translations, and the wording is the translator’s. Don’t build a point on a single English word.</li>
<li data-reveal>Each chapter mixes hadith with commentary. The stories and quotations come from the sources linked beside them. The thoughts around them are only thoughts. The last part of every chapter, “More from the hadith”, is a plain list without commentary.</li>
<li data-reveal>This is a study aid and not a scholarly work. It is best read alongside a teacher or a commentary on the Shama’il.</li>
</ul></div></div></section>""", used)


def sources():
    body = ""
    key = lambda i: [int(x) if x.isdigit() else x for x in re.findall(r"\d+|[a-z]+", label(i))]
    for src in FULL:
        ids = sorted((i for i in where if i.startswith(src)), key=lambda i: (key(i)[0] if isinstance(key(i)[0], int) else 0, label(i)))
        body += f'<section id="{src}"><h2>{FULL[src]}</h2><ul class="sources">' + "".join(
            f'<li><a class="cite" href="https://sunnah.com/{links[i]["path"]}" data-id="{i}">{SHORT[src]} {label(i)}</a> '
            f'<span>{", ".join(f"<a href={s}.html>{order[s]}</a>" for s in order if s in where[i])}</span></li>' for i in ids) + "</ul></section>"
    toc = "".join(f'<li><a href="#{s}">{n}</a></li>' for s, n in FULL.items())
    shell("sources", "All sources | Knowing him ﷺ", "Every hadith used on this site, with where it is used.",
          f'<div class="wrap chapter"><aside class="toc"><nav aria-label="On this page"><ul>{toc}</ul></nav></aside><article><h1 data-intro>All sources</h1>'
          f'<p class="lead" data-intro>The {len(where)} hadith this site draws on, and the pages that use them.</p>{body}{turn("sources")}</article></div>', set(where))


if __name__ == "__main__":
    cited = {i for p in CHAPTERS for i in re.findall(ID, Path(f"portrait/{p}.md").read_text(encoding="utf-8"))}
    cited |= {i for t in written.values() for i in re.findall(ID, t)}
    lost = [i for i in cited if i not in corpus or not links.get(i, {}).get("path")]
    if lost: sys.exit(f"no text or link for: {lost}")
    out.mkdir(exist_ok=True)
    shutil.copytree("web", out, dirs_exist_ok=True)
    for s in CHAPTERS: chapter(s)
    start_pages(); home(); sources()
    # the reflections once had pages of their own
    (out / "_redirects").write_text("".join(f"/reflection-{f} /{s} 301\n/reflection-{f}.html /{s}.html 301\n" for s, f in CHAPTERS.items()), encoding="utf-8", newline="\n")
    print(f"{len(list(out.glob('*.html')))} pages, {cites} citations, {len(where)} hadith")
