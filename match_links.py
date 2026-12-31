"""Find each cited hadith on sunnah.com by its text and save the exact number there.

  python match_links.py

Downloads only the sunnah.com book pages the portrait cites (slowly, once, into data/sunnah-pages/),
compares the wording, and writes data/links.json: {id: {"url", "cite", "score"}}.
"""
import difflib, html, json, re, subprocess, sys, time
from pathlib import Path

ID = r"\[((?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?)\]"
NAMES = {"shamail": "Shama'il Muhammadiyah", "adab": "Al-Adab Al-Mufrad", "bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim"}
corpus = json.loads(Path("data/corpus.json").read_text(encoding="utf-8"))
ids = set()
for p in Path("portrait").glob("*.md"):
    if p.stem not in ("PORTRAIT", "START-HERE"): ids |= set(re.findall(ID, p.read_text(encoding="utf-8")))
for p in Path("reflections").glob("*.md"): ids |= set(re.findall(ID, p.read_text(encoding="utf-8")))

book, sections = {}, {}
for src in ("bukhari", "muslim"):
    d = json.loads(Path(f"data/eng-{src}.json").read_text(encoding="utf-8"))
    sections[src], last = d["metadata"]["sections"], 0
    for h in d["hadiths"]:
        # some entries carry no book (0): they sit in the book before them, or open the next one
        n, i = h["reference"]["book"], f"{src}:{h['hadithnumber']}"
        book[i] = [n] if n else [last, last + 1]
        last = n or last
for i in ids:
    if i not in book: book[i] = [int(re.search(r"ch\. (\d+)", corpus[i]["cite"])[1])]

cache = Path("data/sunnah-pages"); cache.mkdir(exist_ok=True)
def page(src, n):
    f = cache / f"{src}-{n}.html"
    if not f.exists():
        # curl uses the Windows certificate store; Python's own bundle can be out of date
        r = subprocess.run(["curl", "-sSf", "-m", "90", "-o", str(f), f"https://sunnah.com/{src}/{n}"], capture_output=True, text=True)
        if r.returncode: print("failed", src, n, r.stderr); return ""
        time.sleep(1.5)
    return f.read_text(encoding="utf-8", errors="replace")

def norm(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).lower()
    return re.findall(r"[a-z0-9]+", re.sub(r"[ʿʾ'’‘`´]", "", t))

raw = {}
def entries(src, n):
    """[(path on sunnah.com, number to cite, words)] for every hadith on a book page."""
    out = []
    for block in page(src, n).split("<!-- Begin hadith -->")[1:]:
        eng = re.search(r'class="?english_hadith_full"?>(.*?)<div class=clear>', block, re.S)
        table = re.search(r"<table class=hadith_reference.*?</table>", block, re.S)
        if not (eng and table): continue
        own = re.search(rf'href="/({src}:\d+[a-z]*(?:-[\da-z]+)?)"', table[0])
        inbook = re.search(r"Sunnah\.com reference</td><td>&nbsp;:&nbsp;Book \d+, Hadith (\d+)", table[0])
        number = re.search(r"Arabic/English book reference</td><td>&nbsp;:&nbsp;Book \d+, Hadith (\d+)", table[0])
        # "598a-b" is one entry covering several numbers and has no page under that name: use its place in the book
        if own and "-" not in own[1]: out.append((own[1], own[1].split(":")[1], norm(eng[1])))
        elif own: out.append((f"{src}/{n}/{re.search(r'In-book reference</td><td>&nbsp;:&nbsp;Book \d+, Hadith (\d+)', table[0])[1]}", own[1].split(":")[1], norm(eng[1])))
        elif inbook and number: out.append((f"{src}/{n}/{inbook[1]}", number[1], norm(eng[1])))
        elif number:  # no page of its own: link to its place on the book page
            out.append((f"{src}/{n}#{re.search(r'<a name=(\d+)>', block)[1]}", number[1], norm(eng[1])))
        else: continue
        raw[out[-1][0]] = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", eng[1]))).strip()
    return out

books, links = {}, {}
for i in sorted(ids):
    src = i.split(":")[0]
    want = norm(corpus[i]["text"]); ws = set(want)
    old = (corpus[i]["url"] or "").rsplit("/", 1)[-1]
    best, path, num, where = 0, None, None, None
    for n in book[i]:
        if best > .8: break
        if (src, n) not in books: books[src, n] = entries(src, n)
        here = books[src, n]
        pool = sorted(here, key=lambda e: -len(ws & set(e[2])) / max(1, len(ws | set(e[2]))))[:6]
        pool += [e for e in here if e[0] == old and e not in pool]
        for ref, number, words in pool:
            s = difflib.SequenceMatcher(None, want, words, autojunk=False).ratio()
            if s > best + .02 or (abs(s - best) <= .02 and ref == old): best, path, num, where = s, ref, number, n
    if best < .6: sys.exit(f"no hadith on sunnah.com matches {i} (best {best:.2f})")
    links[i] = {"score": round(best, 3), "path": path, "number": num, "old": old}
    if i.startswith(("bukhari", "muslim")): links[i]["book"] = sections[src][str(where)].strip()
    if best < .8: links[i]["text"] = raw[path]  # the dataset's copy is cut short; keep sunnah.com's
Path("data/links.json").write_text(json.dumps(links, indent=1), encoding="utf-8")
low = {i: l for i, l in links.items() if l["score"] < .8}
moved = {i: l for i, l in links.items() if l["old"] and l["old"] != l["path"]}
print(len(links), "cited;", len(low), "weak matches;", len(moved), "links that differ from the dataset's number")
for i, l in {**low, **moved}.items(): print(i, l)
