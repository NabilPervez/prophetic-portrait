#!/usr/bin/env python3
"""Helper for CHAPTERS.md. Run it in the prophetic-portrait repo, on Windows with PYTHONUTF8=1.

  python3 chapters.py fetch   # get 3 style chapters (needs `gh auth login`) and a Qur'an translation
  python3 chapters.py check   # check the quotes, citations and originality of reflections/*.md
"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

REPO = "NabilPervez/reflecting-on-the-names-of-allah-book"
STYLE = ["al-wadud-the-loving-the-affectionate", "al-shakur-appreciation-and-giving",
         "al-jabbar-the-compeller-mending-the-broken"]
QURAN = "https://raw.githubusercontent.com/fawazahmed0/quran-api/1/editions/eng-mustafakhattaba.json"
HID = r"(?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?"
QID = r"quran:\d+:\d+(?:-\d+)?"
RUN = 9  # this many words in a row shared with the book, outside quotations, counts as copying

def words(t):
    t = re.sub(r"\((?:ﷺ|Allah bless him and give him peace|s\.?a\.?w\.?)\)|ﷺ", " ", t)
    return re.findall(r"\w+", re.sub(r"[`'’‘]", "", t.lower()))

def found(q, text):
    return f" {' '.join(words(q))} " in f" {' '.join(words(text))} "

def fetch():
    Path("style").mkdir(exist_ok=True); Path("data").mkdir(exist_ok=True)
    # The book is copyrighted and this repo is public, so style/ must never be committed.
    ig = Path(".gitignore"); have = ig.read_text(encoding="utf-8") if ig.exists() else ""
    if "style/" not in have.split(): ig.write_text(have.rstrip("\n") + "\nstyle/\n", encoding="utf-8")
    for s in STYLE:
        r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                            f"repos/{REPO}/contents/reflecting-app/public/text/{s}.json"], capture_output=True)
        if r.returncode: sys.exit(f"Could not fetch {s}: {r.stderr.decode()[:300]}\nRun `gh auth login`, or copy the file into style/ yourself.")
        save_style(s, json.loads(r.stdout))
    p = Path("data/quran.json")
    if not p.exists(): p.write_bytes(urllib.request.urlopen(QURAN, timeout=120).read())
    print("ready:", ", ".join(x.name for x in sorted(Path("style").glob("al-*.md"))), "+ data/quran.json")

def save_style(s, d):
    pre = {"h2": "## ", "h3": "### ", "quote": "> ", "li": "- "}
    Path(f"style/{s}.md").write_text(f"# {d['title']}\n\n" + "\n\n".join(pre.get(b["t"], "") + b["text"] for b in d["blocks"] if b.get("text")), encoding="utf-8")

def check():
    corpus = json.loads(Path("data/corpus.json").read_text(encoding="utf-8"))
    quran = {(v["chapter"], v["verse"]): v["text"] for v in json.loads(Path("data/quran.json").read_text(encoding="utf-8"))["quran"]}
    ok_ids = {json.loads(l)["id"] for f in Path("findings/themes").glob("*.jsonl") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
    book = set()
    for f in Path("style").glob("al-*.md"):
        w = words(f.read_text(encoding="utf-8")); book |= {tuple(w[i:i+RUN]) for i in range(len(w)-RUN+1)}
    if not book: sys.exit("No style chapters found. Run: python3 chapters.py fetch")

    def text(i):
        if not i.startswith("quran:"): return corpus.get(i, {}).get("text", "")
        _, s, v = i.split(":"); a, _, b = v.partition("-")
        return " ".join(quran.get((int(s), n), "") for n in range(int(a), int(b or a) + 1))
    if not ok_ids: sys.exit("No findings/themes/. Run: prepare.py full, then verify.py findings")
    files, total = sorted(Path("reflections").glob("*.md")), 0
    if not files: sys.exit("Nothing in reflections/ to check yet.")
    for p in files:
        t, bad = p.read_text(encoding="utf-8"), []
        for para in re.split(r"\n\s*\n", t):
            ids = re.findall(rf"\[({HID}|{QID})\]", para)
            for i in ids:
                if not text(i): bad.append(f"[{i}] does not exist")
                elif not i.startswith("quran:") and i not in ok_ids: bad.append(f"[{i}] is not a verified finding")
            for q in re.findall(r'[“"]([^”"]+)[”"]', para):
                if len(words(q)) >= 3 and not any(found(q, text(i)) for i in ids): bad.append(f"quote does not match a source cited in its paragraph: {q[:90]}")
            for x in re.findall(r"\[[^\]]*\d[^\]]*\](?!\()", para):
                if not re.fullmatch(rf"\[(?:{HID}|{QID})\]", x): bad.append(f"unreadable citation: {x[:60]}")
            w = words(re.sub(r'[“"][^”"]+[”"]', " | ", para))
            hit = next((w[i:i+RUN] for i in range(len(w)-RUN+1) if tuple(w[i:i+RUN]) in book), None)
            if hit: bad.append(f"copied from the book: {' '.join(hit)}")
        used = sorted(set(re.findall(rf"\[({HID})\]", t)))
        ungraded = [i for i in used if i[0] in "sa"]
        print(f"{p.name}: {len(words(t))} words, {len(used)} hadith, {'OK' if not bad else str(len(bad)) + ' problems'}")
        for b in bad: print("  -", b)
        if ungraded: print("  check the grade by hand:", ", ".join(ungraded))
        total += len(bad)
    if total: sys.exit(f"{total} problems. Fix them and run this again.")

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("fetch", "check"): sys.exit(__doc__)
    {"fetch": fetch, "check": check}[mode]()
