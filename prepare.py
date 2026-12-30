#!/usr/bin/env python3
"""Download the hadith collections and split them into shards for the reader agents.

  python3 prepare.py core   # Shama'il + Adab al-Mufrad + the most personal books of Bukhari and Muslim
  python3 prepare.py full   # everything in core, plus every other book of Bukhari and Muslim

Writes data/corpus.json (used by verify.py), shards/<tier>-NNN.txt and shards/manifest.json.
Core and full never overlap: "full" adds deep-NNN shards after the core-NNN ones.
"""
import json, re, sys, urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/"
API = RAW + "fawazahmed0/hadith-api/1/editions/eng-{}.min.json"
OTHER = RAW + "AhmedBaset/hadith-json/main/db/by_book/other_books/{}.json"
WORDS = 18000  # per shard, roughly 25-30k tokens: small enough that nothing gets skimmed

# Books where his person, habits and home life are concentrated (section numbers in the dataset).
CORE = {
    "bukhari": {1, 19, 30, 61, 67, 69, 70, 74, 77, 78, 79, 80, 81},
    "muslim": {6, 13, 36, 37, 38, 39, 43, 48, 55},
}

def get(url, path):
    if not path.exists():
        print("downloading", path.name)
        path.write_bytes(urllib.request.urlopen(url, timeout=120).read())
    return json.loads(path.read_text(encoding="utf-8"))

def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()

def muslim_cite(h):
    """The dataset's running number is NOT the number people cite. 6710 here is Sahih Muslim 2639a."""
    m = re.fullmatch(r"(\d+)(?:\.(\d+))?", str(h.get("arabicnumber", "")))
    if not m: return f"Sahih Muslim (dataset no. {h['hadithnumber']})", None
    n = int(m[2] or 0)
    num = m[1] + (chr(96 + n) if 0 < n <= 26 else "")
    return f"Sahih Muslim {num}", f"https://sunnah.com/muslim:{num}" if n <= 26 else None

def load(data):
    rows, blank = [], 0
    for src, name, slug in (("shamail", "Shama'il Muhammadiyah", "shamail_muhammadiyah"),
                            ("adab", "Al-Adab Al-Mufrad", "aladab_almufrad")):
        d = get(OTHER.format(slug), data / f"{slug}.json")
        ch = {c["id"]: c["english"] for c in d["chapters"]}
        for h in d["hadiths"]:
            text = clean(h["english"].get("narrator", "") + " " + h["english"]["text"])
            if not text: blank += 1; continue
            # These numbers drift from sunnah.com by a few, so cite the chapter and do not link.
            rows.append(dict(id=f"{src}:{h['idInBook']}", cite=f"{name}, ch. {h['chapterId']} (dataset no. {h['idInBook']})", url=None, core=True, book=f"{name} / {ch.get(h['chapterId'], '')}", text=text))
    for src, name in (("bukhari", "Sahih al-Bukhari"), ("muslim", "Sahih Muslim")):
        d = get(API.format(src), data / f"eng-{src}.json")
        for h in d["hadiths"]:
            text, ref = clean(h["text"]), h["reference"]
            if not text: blank += 1; continue
            num = h["hadithnumber"]
            cite, url = muslim_cite(h) if src == "muslim" else (f"{name} {int(num)}", f"https://sunnah.com/bukhari:{int(num)}")  # 3562.2 is a second wording of 3562
            rows.append(dict(id=f"{src}:{num}", cite=cite, url=url,
                             core=ref["book"] in CORE[src],
                             book=f"{name} / {d['metadata']['sections'].get(str(ref['book']), '')}", text=text))
    return rows, blank

def shard(rows, tier, out):
    made, cur, n = [], [], 0
    def flush():
        nonlocal cur, n
        if not cur: return
        sid = f"{tier}-{len(made)+1:03d}"
        (out / f"{sid}.txt").write_text("\n".join(f"[{r['id']}] ({r['book']}) {r['text']}" for r in cur), encoding="utf-8")
        made.append(dict(shard=sid, hadith=len(cur), words=n, first=cur[0]["id"], last=cur[-1]["id"]))
        cur, n = [], 0
    for r in rows:
        w = len(r["text"].split())
        if cur and n + w > WORDS: flush()
        cur.append(r); n += w
    flush()
    return made

if __name__ == "__main__":
    tier = sys.argv[1] if len(sys.argv) > 1 else "core"
    if tier not in ("core", "full"): sys.exit(__doc__)
    data, out = Path("data"), Path("shards")
    data.mkdir(exist_ok=True); out.mkdir(exist_ok=True); Path("findings").mkdir(exist_ok=True)
    rows, blank = load(data)
    (data / "corpus.json").write_text(json.dumps({r["id"]: r for r in rows}, ensure_ascii=False), encoding="utf-8")
    man = shard([r for r in rows if r["core"]], "core", out)
    if tier == "full": man += shard([r for r in rows if not r["core"]], "deep", out)
    (out / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"{tier}: {len(man)} shards, {sum(m['hadith'] for m in man):,} hadith, {sum(m['words'] for m in man):,} words; {blank} blank entries skipped")
