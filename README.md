# prophetic-portrait

A portrait of the Prophet Muhammad ﷺ as a person, drawn only from hadith in Sahih al-Bukhari, Sahih Muslim, Shama'il Muhammadiyah and Al-Adab Al-Mufrad. Every claim carries its citation.

- `portrait/`: the chapters. Begin with `START-HERE.md`.
- `reflections/`: seventeen slower pages, one for each chapter, written from the same hadith. The commentary in them is not part of the sources.
- `findings/`: the hadith-by-hadith notes the chapters are written from.
- `PROMPT.md`: how the chapters were made. `CHAPTERS.md`: how the reflections were made.
- `prepare.py` downloads the hadith, and `verify.py` checks every quote and citation. `chapters.py check` does the same for the reflections.

Shama'il and Al-Adab Al-Mufrad contain some weak narrations, and this data carries no grades. Check the grade on sunnah.com before teaching or sharing from them. This is a study aid, not a scholarly work.

## The website

The site reads as one book: a contents page, an opening, seventeen numbered chapters and a few closing pages. Each chapter opens with its reflection, divided into numbered sub-chapters, and ends with the plain cited list from `portrait/`. The order is set by `CHAPTERS` in `build_site.py`.

The site is live at https://prophetic-portrait.netlify.app. It is built into `site/`: open `site/index.html`, or serve that folder with any static host. Rest on a citation to read the full hadith. Every citation links to sunnah.com.

- `match_links.py` finds each cited hadith on sunnah.com by its wording and saves the exact address in `data/links.json`.
- `build_site.py` writes `site/` from `portrait/`, `reflections/`, `data/links.json` and the files in `web/`. Edit those, not `site/`.

To change something: edit the text, run `python match_links.py` if you cited a new hadith, run `python build_site.py`, then commit and push. Netlify is connected to this repository and publishes `site/` from the `main` branch.
