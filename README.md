# prophetic-portrait

A portrait of the Prophet Muhammad ﷺ as a person, drawn only from hadith in Sahih al-Bukhari, Sahih Muslim, Shama'il Muhammadiyah and Al-Adab Al-Mufrad. Every claim carries its citation.

- `portrait/`: the chapters. Begin with `START-HERE.md`.
- `findings/`: the hadith-by-hadith notes the chapters are written from.
- `PROMPT.md`: how it was made.
- `prepare.py` downloads the hadith, and `verify.py` checks every quote and citation.

Shama'il and Al-Adab Al-Mufrad contain some weak narrations, and this data carries no grades. Check the grade on sunnah.com before teaching or sharing from them. This is a study aid, not a scholarly work.

## The website

The reading site is in `site/`: open `site/index.html`, or serve that folder with any static host. Rest on a citation to read the full hadith. Every citation links to sunnah.com.

- `match_links.py` finds each cited hadith on sunnah.com by its wording and saves the exact address in `data/links.json`.
- `build_site.py` writes `site/` from `portrait/`, `data/links.json` and the files in `web/`. Edit those, not `site/`.
