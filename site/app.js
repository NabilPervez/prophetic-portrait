(() => {
  const root = document.documentElement;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const moves = () => window.gsap && !calm.matches;

  /* Reading settings */
  const store = { set(k, v) { try { localStorage.setItem(k, v); } catch {} } };
  $$("#settings input").forEach((i) => {
    i.checked = i.value === (root.dataset[i.name] || "1");
    i.addEventListener("change", () => { root.dataset[i.name] = i.value; store.set(i.name, i.value); window.ScrollTrigger?.refresh(); });
  });

  /* The hadith card. The text ships inside each page, so it needs no network, key or account. */
  const card = $("#card"), data = JSON.parse($("#hadith")?.textContent || "{}");
  let open = null, timer = 0, dismissed = null;
  const later = (fn, ms) => { clearTimeout(timer); timer = setTimeout(fn, ms); };

  function fill(link) {
    const h = data[link.dataset.id];
    $("strong", card).textContent = h.c;
    $(".book", card).textContent = h.b;
    $("footer a", card).href = link.href;
    $(".grade", card).hidden = !h.g;
    const box = $(".text", card); box.textContent = "";
    let at = 0;
    (link.dataset.m || "").split(",").filter(Boolean).forEach((r) => {
      const [a, b] = r.split("-").map(Number);
      const m = document.createElement("mark"); m.textContent = h.t.slice(a, b);
      box.append(h.t.slice(at, a), m); at = b;
    });
    box.append(h.t.slice(at));
  }
  function place(link) {
    const r = [...link.getClientRects()].at(-1), w = card.offsetWidth, h = card.offsetHeight, gap = 6;
    const below = innerHeight - r.bottom, up = below < h + 16 && r.top > below;
    card.style.left = Math.max(12, Math.min(r.left - 16, root.clientWidth - w - 12)) + "px";
    card.style.top = Math.max(8, up ? r.top - h - gap : Math.min(r.bottom + gap, innerHeight - h - 8)) + "px";
    return up;
  }
  function show(link, sheet) {
    clearTimeout(timer);
    if (open === link) return;
    open?.classList.remove("open");
    open = link; link.classList.add("open");
    fill(link);
    card.classList.toggle("sheet", !!sheet);
    card.style.left = card.style.top = "";
    if (!card.matches(":popover-open")) card.showPopover();
    const up = !sheet && place(link);
    const box = $(".text", card), m = $("mark", box);
    const toQuote = () => { box.scrollTop = m ? Math.max(0, m.offsetTop - box.offsetTop - 40) : 0; };
    toQuote();
    requestAnimationFrame(toQuote); /* the very first opening can drop a scroll set before it paints */
    if (moves()) gsap.fromTo(card, { opacity: 0, y: sheet ? 60 : up ? -8 : 8 }, { opacity: 1, y: 0, duration: sheet ? 0.35 : 0.2, ease: "power2.out", overwrite: true });
  }
  function hide() {
    clearTimeout(timer);
    if (!open) return;
    open.classList.remove("open"); open = null;
    window.gsap?.killTweensOf(card);
    card.hidePopover();
  }

  if (card) {
    let touch = false;
    document.addEventListener("pointerdown", (e) => {
      touch = e.pointerType === "touch";
      if (open && !card.contains(e.target) && !e.target.closest(".cite")) hide();
    });
    $$(".cite[data-id]").forEach((a) => {
      a.addEventListener("pointerenter", (e) => { if (e.pointerType !== "touch") later(() => show(a), open ? 220 : 140); });
      a.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") later(hide, 260); });
      a.addEventListener("focus", () => { if (a.matches(":focus-visible") && dismissed !== a) show(a); dismissed = null; });
      a.addEventListener("blur", (e) => { if (!card.contains(e.relatedTarget) && !card.classList.contains("sheet")) later(hide, 120); });
      /* On a touch screen the first tap opens the text; the link to sunnah.com is inside it. */
      a.addEventListener("click", (e) => { if (touch) { e.preventDefault(); show(a, true); } });
    });
    card.addEventListener("pointerenter", () => clearTimeout(timer));
    card.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch" && !card.classList.contains("sheet")) later(hide, 260); });
    $(".close", card).addEventListener("click", hide);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && open) { dismissed = open; hide(); } });
    addEventListener("scroll", () => { if (!open || card.classList.contains("sheet")) return; open.matches(":focus-visible") ? place(open) : hide(); }, { passive: true });
    addEventListener("resize", hide);
  }

  /* Motion: a short entrance, a progress line, and passages settling as they arrive. */
  function motion() {
    const release = () => delete root.dataset.motion;
    if (!window.gsap || !window.ScrollTrigger) return release();
    gsap.registerPlugin(ScrollTrigger);
    const mm = gsap.matchMedia();
    mm.add("all", () => {
      const line = $(".progress");
      if (line) gsap.to(line, { scaleX: 1, ease: "none", scrollTrigger: { start: 0, end: "max", scrub: calm.matches ? true : 0.3 } });
    });
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      if (root.dataset.motion === "pending") gsap.from("[data-intro]", { opacity: 0, y: 26, duration: 0.8, stagger: 0.1, ease: "power3.out", clearProps: "opacity,transform" });
      release();
      const below = $$("[data-reveal]").filter((el) => el.getBoundingClientRect().top > innerHeight * 0.94);
      gsap.set(below, { opacity: 0, y: 18 });
      ScrollTrigger.batch(below, { start: "top 94%", once: true, onEnter: (all) => {
        /* After a jump, show what was skipped at once, so the passage on screen never waits its turn. */
        const els = all.filter((el) => el.getBoundingClientRect().bottom > 0);
        gsap.set(all.filter((el) => !els.includes(el)), { clearProps: "opacity,transform", overwrite: true });
        gsap.to(els, { opacity: 1, y: 0, duration: 0.55, stagger: 0.06, ease: "power2.out", overwrite: true, clearProps: "opacity,transform" });
      } });
      /* Keyboard users never land on something still hidden. */
      const reach = (e) => { const el = e.target.closest?.("[data-reveal]"); if (el) gsap.set(el, { clearProps: "opacity,transform", overwrite: true }); };
      document.addEventListener("focusin", reach);
      return () => document.removeEventListener("focusin", reach);
    });
    release();
    document.fonts?.ready.then(() => ScrollTrigger.refresh());
  }
  try { motion(); } catch (err) { delete root.dataset.motion; console.error(err); }
})();
