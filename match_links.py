"""Find each cited hadith on sunnah.com by its text and save the exact number there.

  python match_links.py

Downloads only the sunnah.com book pages the portrait cites (slowly, once, into data/sunnah-pages/),
compares the wording, and writes data/links.json: {id: {"url", "cite", "score"}}.
"""
import difflib, html, json, re, subprocess, time
from pathlib import Path

ID = r"\[((?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?)\]"
NAMES = {"shamail": "Shama'il Muhammadiyah", "adab": "Al-Adab Al-Mufrad", "bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim"}
corpus = json.loads(Path("data/corpus.json").read_text(encoding="utf-8"))
ids = set()
for p in Path("portrait").glob("*.md"):
    if p.stem not in ("PORTRAIT", "START-HERE"): ids |= set(re.findall(ID, p.read_text(encoding="utf-8")))

book = {}
for src in ("bukhari", "muslim"):
    for h in json.loads(Path(f"data/eng-{src}.json").read_text(encoding="utf-8"))["hadiths"]:
        book[f"{src}:{h['hadithnumber']}"] = h["reference"]["book"]
for i in ids:
    if i not in book: book[i] = int(re.search(r"ch\. (\d+)", corpus[i]["cite"])[1])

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

def entries(src, n):
    out = []
    for block in page(src, n).split('class="actualHadithContainer')[1:]:
        refs = re.findall(rf'(?:href="?/|sunnah\.com/)({src}:\d+[a-z]*)', block)
        eng = re.search(r'class="?english_hadith_full"?>(.*?)<div class=clear>', block, re.S)
        if refs and eng: out.append((refs[0], norm(eng[1])))
    return out

books, links = {}, {}
for i in sorted(ids):
    src = i.split(":")[0]; key = (src, book[i])
    if key not in books: books[key] = entries(*key); print(key, len(books[key]), flush=True)
    want = norm(corpus[i]["text"]); ws = set(want)
    old = (corpus[i]["url"] or "").rsplit("/", 1)[-1]
    best = (0, None)
    ranked = sorted(books[key], key=lambda e: (-len(ws & set(e[1])) / max(1, len(ws | set(e[1])))))[:6]
    ranked += [e for e in books[key] if e[0] == old and e not in ranked]
    for ref, words in ranked:
        s = difflib.SequenceMatcher(None, want, words, autojunk=False).ratio()
        if s > best[0] + 1e-9 or (abs(s - best[0]) < .02 and ref == old): best = (s, ref)
    links[i] = {"score": round(best[0], 3), "ref": best[1], "old": old}
Path("data/links.json").write_text(json.dumps(links, indent=1), encoding="utf-8")
print("done", len(links))
