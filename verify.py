#!/usr/bin/env python3
"""Keep the agents honest.

  python3 verify.py findings   # drop any finding whose quote is not word for word in the hadith it cites
  python3 verify.py portrait   # check the [ids] and quotes in portrait/*.md, then write portrait/PORTRAIT.md with real citations
"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

THEMES = ["appearance", "dress-grooming", "speech-humor", "emotions", "manners", "home-family", "children",
          "food-drink", "sleep-routine", "worship", "dua-dhikr", "leadership-courage", "generosity-simplicity",
          "mercy-forgiveness", "animals", "likes-dislikes", "hardship-final-days"]
KINDS = {"habit", "moment", "description", "saying"}
ID = r"(?:shamail|adab|bukhari|muslim):\d+(?:\.\d+)?"

def norm(t):
    t = re.sub(r"\((?:ﷺ|Allah bless him and give him peace|s\.?a\.?w\.?)\)", " ", t)
    return " ".join(re.findall(r"\w+", re.sub(r"[`'’‘]", "", t.lower())))

def found(quote, text):
    q = norm(quote)
    return len(q.split()) >= 3 and f" {q} " in f" {norm(text)} "

def findings(corpus):
    man = json.loads(Path("shards/manifest.json").read_text())
    bad, good, seen = [], defaultdict(list), set()
    for m in man:
        p = Path("findings") / f"{m['shard']}.jsonl"
        if not p.exists():
            print("MISSING", m["shard"]); continue
        ids = set(re.findall(rf"^\[({ID})\]", (Path("shards") / f"{m['shard']}.txt").read_text(encoding="utf-8"), re.M))
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip(): continue
            try: f = json.loads(line)
            except ValueError: bad.append((p.name, n, "not valid JSON", line[:120])); continue
            i = f.get("id") if isinstance(f, dict) else None
            why = ("unknown id" if i not in corpus else "id not in this shard" if i not in ids
                   else "unknown theme" if f.get("theme") not in THEMES
                   else "unknown kind" if f.get("kind") not in KINDS
                   else "no trait" if not f.get("trait")
                   else "quote not in hadith" if not found(str(f.get("quote", "")), corpus[i]["text"]) else None)
            if why: bad.append((p.name, n, why, line[:160])); continue
            key = (i, f["theme"], norm(f["quote"]))
            if key in seen: continue
            seen.add(key); good[f["theme"]].append(f)
    out = Path("findings/themes"); out.mkdir(parents=True, exist_ok=True)
    for t in THEMES:
        (out / f"{t}.jsonl").write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in good[t]), encoding="utf-8")
        print(f"{t:24}{len(good[t])}")
    # Full hadith text for the writers: a real quote can still sit beside a trait that misreads it.
    src = Path("findings/sources"); src.mkdir(parents=True, exist_ok=True)
    for t in THEMES:
        ids = dict.fromkeys(f["id"] for f in good[t])
        (src / f"{t}.txt").write_text("\n".join(f"[{i}] {corpus[i]['text']}" for i in ids), encoding="utf-8")
    Path("findings/rejected.txt").write_text("\n".join(" | ".join(map(str, b)) for b in bad), encoding="utf-8")
    kept = sum(map(len, good.values()))
    print(f"kept {kept}, rejected {len(bad)}", dict(Counter(b[2] for b in bad)))

def portrait(corpus):
    parts, bad, used = [], 0, set()
    for t in THEMES:
        p = Path("portrait") / f"{t}.md"
        if not p.exists(): continue
        src = Path("findings/themes") / f"{t}.jsonl"
        allowed = {json.loads(l)["id"] for l in src.read_text(encoding="utf-8").splitlines() if l.strip()}
        text = p.read_text(encoding="utf-8")
        for para in re.split(r"\n\s*\n|\n(?=[-*] )", text):
            ids = re.findall(ID, para)
            for i in ids:
                if i not in allowed: bad += 1; print(f"{p.name}: [{i}] is not a verified {t} finding")
            for q in re.findall(r'[“"]([^”"]+)[”"]', para):
                if len(q.split()) >= 3 and not any(found(q, corpus[i]["text"]) for i in ids if i in corpus):
                    bad += 1; print(f"{p.name}: quote not in the cited hadith: {q[:90]}")
        used |= set(re.findall(ID, text))
        def link(m):
            r = corpus.get(m[1])
            return m[0] if not r else f"([{r['cite']}]({r['url']}))" if r["url"] else f"({r['cite']})"
        parts.append(re.sub(rf"\[({ID})\]", link, text).strip())
    if bad: sys.exit(f"{bad} problems. Fix them in portrait/<theme>.md, then run this again.")
    Path("portrait/PORTRAIT.md").write_text("# Knowing him ﷺ\n\n" + "\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"portrait/PORTRAIT.md written: {len(parts)} themes, {len(used)} hadith cited")

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("findings", "portrait"): sys.exit(__doc__)
    {"findings": findings, "portrait": portrait}[mode](json.loads(Path("data/corpus.json").read_text(encoding="utf-8")))
