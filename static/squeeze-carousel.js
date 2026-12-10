"use strict";

/**
 * Native Vanilla JS port of SqueezeCarousel (21st.dev geometry & easeOutExpo motion),
 * adapted for RTL Hebrew layout, offline assets, hover-grow, and zero-flicker DOM transitions.
 */
window.createSqueezeCarousel = function createSqueezeCarousel(container, options) {
  const slides = options.slides || [];
  const count = slides.length;
  if (!container || !count) return null;

  const SHARES = [-0.06, 0.61, 0.3, 0.15];
  const STRETCHED = [0, 0.71, 0.4, 0.25];
  const SQUEEZED = [-0.12, 0.59, 0.28, 0.13];

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const size = (v) => (typeof v === "number" ? v + "px" : String(v));
  const wrap = (i) => ((i % count) + count) % count;

  const slats = clamp(count - 4, 1, 3);
  const visible = Math.min(count, 4 + slats);
  const height = options.height ?? "clamp(210px, 31cqi, 360px)";
  const slatWidth = options.slatWidth ?? 8;
  const slatGap = options.slatGap ?? 8;
  const gap = options.gap ?? 14;
  const radius = options.radius ?? 6;
  const hoverGrow = options.hoverGrow !== false;
  const controls = options.controls !== false;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ms = reduced ? 0 : (options.duration ?? 900);
  const slatCss = size(slatWidth);

  let seed = 0;
  let cards = Array.from({ length: visible }, (_, p) => ({
    key: seed++,
    slide: wrap((options.defaultIndex || 0) + p),
  }));
  let column = 0;
  let slid = 0;
  let hover = -1;
  let still = false;
  let forward = true;
  let settleTimer = null;
  let rafId = null;

  const nodeMap = new Map();

  const currentOpen = () => cards[-column]?.slide ?? 0;

  function shareOf(col) {
    if (!hoverGrow || hover < 0 || hover > 3 || reduced) return SHARES[col];
    return hover === col ? STRETCHED[col] : SQUEEZED[col];
  }

  function widthOf(col) {
    if (col < 0 || col > 3) return slatCss;
    if (col === 0) return `calc(var(--sq-hero) + var(--sq-room) * ${shareOf(0)})`;
    return `calc(var(--sq-room) * ${shareOf(col)})`;
  }

  // Build root DOM once
  container.innerHTML = "";
  const root = document.createElement("div");
  root.className = "sq-root";
  root.style.setProperty("--sq-h", size(height));
  root.style.setProperty("--sq-gap", size(gap));
  root.style.setProperty("--sq-slat-gap", size(slatGap));
  root.style.setProperty("--sq-radius", size(radius));
  root.style.setProperty("--sq-ms", `${ms}ms`);
  root.style.setProperty("--sq-ease", "cubic-bezier(0.16, 1, 0.3, 1)");
  root.style.setProperty(
    "--sq-hero",
    `min(calc(var(--sq-h) * 16 / 9), calc(100cqi - ${slats} * var(--sq-slat-gap) - 3 * var(--sq-gap) - ${slats} * ${slatCss} - 68px))`,
  );
  root.style.setProperty(
    "--sq-room",
    `max(0px, calc(100cqi - var(--sq-hero) - ${slats} * var(--sq-slat-gap) - 3 * var(--sq-gap) - ${slats} * ${slatCss}))`,
  );

  // Header row with title slot & arrow controls
  if (controls && count > 1) {
    const bar = document.createElement("div");
    bar.className = "sq-controls";
    if (options.headerLeft) {
      const left = document.createElement("div");
      left.className = "sq-head-meta";
      left.innerHTML = options.headerLeft;
      bar.appendChild(left);
    }
    const nav = document.createElement("div");
    nav.className = "sq-arrows";
    const counter = document.createElement("span");
    counter.className = "sq-counter";
    counter.setAttribute("dir", "ltr");
    nav.appendChild(counter);

    const prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "sq-arrow";
    prevBtn.setAttribute("aria-label", "התבנית הקודמת");
    prevBtn.innerHTML =
      '<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M6.4 2.6l4.5 4.5H1.8v1.8h9.1l-4.5 4.5 1.2 1.2 6-6 .6-.6-.6-.6-6-6-1.2 1.2Z"/></svg>';
    prevBtn.addEventListener("click", () => step(-1));

    const nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "sq-arrow";
    nextBtn.setAttribute("aria-label", "התבנית הבאה");
    nextBtn.innerHTML =
      '<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M9.6 2.6 5.1 7.1h9.1v1.8H5.1l4.5 4.5-1.2 1.2-6-6L1.8 8l.6-.6 6-6 1.2 1.2Z"/></svg>';
    nextBtn.addEventListener("click", () => step(1));

    nav.appendChild(prevBtn);
    nav.appendChild(nextBtn);
    bar.appendChild(nav);
    root.appendChild(bar);
    root._counter = counter;
  }

  const viewport = document.createElement("div");
  viewport.className = "sq-viewport";
  const strip = document.createElement("div");
  strip.className = "sq-strip";
  strip.setAttribute("role", "tablist");
  strip.setAttribute("aria-label", options.label || "תבניות לומדה");
  strip.setAttribute("aria-orientation", "horizontal");
  strip.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      step(1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      step(-1);
    }
  });
  viewport.appendChild(strip);
  root.appendChild(viewport);

  // Cross-fading copy + CTA panel underneath
  const panel = document.createElement("div");
  panel.className = "sq-panel";
  panel.setAttribute("role", "tabpanel");
  panel.setAttribute("aria-live", "polite");
  const copyRows = slides.map((s, i) => {
    const row = document.createElement("div");
    row.className = "sq-copy-row";
    const textWrap = document.createElement("div");
    textWrap.className = "sq-copy-text";
    textWrap.innerHTML = `<p class="sq-lead"><span class="sq-title">${esc(s.title)}.</span> ${
      s.description ? `<span class="sq-desc">${esc(s.description)}</span>` : ""
    }</p>${
      s.meta
        ? `<div class="sq-tags">${s.meta.map((m) => `<span>${esc(m)}</span>`).join("")}</div>`
        : ""
    }`;
    row.appendChild(textWrap);

    if (s.action) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sq-cta";
      btn.innerHTML = `<span>${esc(s.action)}</span><svg width="7" height="10" viewBox="0 0 6 9" fill="none" aria-hidden="true"><path d="M4.8 1 1.3 4.5 4.8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
      btn.addEventListener("click", () => s.onAction && s.onAction(s));
      row.appendChild(btn);
      row._btn = btn;
    }
    panel.appendChild(row);
    return row;
  });
  root.appendChild(panel);

  root.addEventListener("mouseleave", () => {
    if (hover !== -1) {
      hover = -1;
      render();
    }
  });

  container.appendChild(root);

  function buildCardNode(card) {
    const slide = slides[card.slide];
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sq-card";
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-label", slide.title);
    btn.dataset.slide = String(card.slide);

    if (slide.image) {
      const img = document.createElement("img");
      img.className = "sq-img";
      img.src = slide.image;
      img.alt = slide.imageAlt || "";
      img.draggable = false;
      if (slide.imagePosition) img.style.objectPosition = slide.imagePosition;
      if (slide.imageFilter) img.style.filter = slide.imageFilter;
      btn.appendChild(img);
    } else {
      const bg = document.createElement("span");
      bg.className = "sq-bg";
      bg.setAttribute("aria-hidden", "true");
      bg.style.background = slide.background || "#18181b";
      btn.appendChild(bg);
    }

    if (slide.tint) {
      const wash = document.createElement("span");
      wash.className = "sq-wash";
      wash.setAttribute("aria-hidden", "true");
      wash.style.background = slide.tint;
      btn.appendChild(wash);
    }

    const overlay = document.createElement("span");
    overlay.className = "sq-overlay";
    overlay.setAttribute("aria-hidden", "true");
    overlay.innerHTML = slide.overlayHtml || `<span class="sq-mark">${esc(slide.title)}</span>`;
    btn.appendChild(overlay);
    btn._overlay = overlay;

    btn.addEventListener("mousemove", () => {
      if (!hoverGrow) return;
      const col = Number(btn.dataset.col);
      if (col >= 0 && col <= 3 && hover !== col) {
        hover = col;
        render();
      }
    });
    btn.addEventListener("click", () => {
      const col = Number(btn.dataset.col);
      if (col > 0) step(col);
      else if (col === 0 && slide.onAction) slide.onAction(slide);
    });

    return btn;
  }

  function render() {
    // Sync strip transform (RTL: positive translateX pushes shrinking card off right edge)
    strip.style.transition = still ? "none" : `transform var(--sq-ms) var(--sq-ease)`;
    strip.style.transform = `translateX(calc(${-slid} * (${slatCss} + var(--sq-gap))))`;

    // Reconcile DOM nodes in order without recreating surviving nodes
    const liveKeys = new Set(cards.map((c) => c.key));
    for (const [k, node] of nodeMap.entries()) {
      if (!liveKeys.has(k)) {
        node.remove();
        nodeMap.delete(k);
      }
    }

    cards.forEach((card, place) => {
      let node = nodeMap.get(card.key);
      if (!node) {
        node = buildCardNode(card);
        nodeMap.set(card.key, node);
      }
      if (strip.children[place] !== node) {
        strip.insertBefore(node, strip.children[place] || null);
      }
      const col = place + column;
      const front = col === 0;
      const w = widthOf(col);
      node.dataset.col = String(col);
      node.setAttribute("aria-selected", String(front));
      node.tabIndex = front ? 0 : -1;
      node.style.width = w;
      node.style.marginInlineStart =
        place === 0 ? "0px" : col < 4 ? "var(--sq-gap)" : "var(--sq-slat-gap)";
      node.style.borderRadius = `min(var(--sq-radius), calc(${w} / 2))`;
      node.style.transitionDuration = still ? "0s" : "var(--sq-ms)";
      if (node._overlay) {
        node._overlay.style.opacity = front ? "1" : "0";
      }
    });

    const open = currentOpen();
    copyRows.forEach((row, i) => {
      const shown = i === open;
      row.classList.toggle("is-shown", shown);
      row.setAttribute("aria-hidden", String(!shown));
      if (row._btn) row._btn.tabIndex = shown ? 0 : -1;
    });
    if (root._counter) {
      root._counter.textContent = `${String(open + 1).padStart(2, "0")} / ${String(count).padStart(2, "0")}`;
    }
    if (options.onIndexChange) options.onIndexChange(open, slides[open]);
  }

  function settle() {
    clearTimeout(settleTimer);
    settleTimer = null;
    if (cards.length === visible && column === 0 && slid === 0) return;
    cards = forward ? cards.slice(-visible) : cards.slice(0, visible);
    column = 0;
    slid = 0;
    still = true;
    render();
    // Force style flush so next transition animates cleanly
    void strip.offsetWidth;
    rafId = requestAnimationFrame(() => {
      still = false;
      render();
    });
  }

  function step(by) {
    if (count < 2 || by === 0) return;
    clearTimeout(settleTimer);
    cancelAnimationFrame(rafId);

    // If reversing mid-flight or stepping backwards, settle instantaneously first
    if ((by < 0 || !forward) && (cards.length !== visible || column !== 0 || slid !== 0)) {
      cards = forward ? cards.slice(-visible) : cards.slice(0, visible);
      column = 0;
      slid = 0;
      still = true;
      render();
      void strip.offsetWidth;
    }

    forward = by > 0;
    if (by > 0) {
      still = false;
      for (let k = 0; k < by; k++) {
        cards.push({
          key: seed++,
          slide: wrap(cards[cards.length - 1].slide + 1),
        });
      }
      column -= by;
      slid -= by;
      render();
    } else {
      const n = -by;
      const prepended = Array.from({ length: n }, (_, k) => ({
        key: seed++,
        slide: wrap(cards[0].slide - (n - k)),
      }));
      cards = [...prepended, ...cards];
      column = -n;
      slid = -n;
      still = true;
      render();
      void strip.offsetWidth;
      still = false;
      column = 0;
      slid = 0;
      render();
    }

    settleTimer = window.setTimeout(settle, ms + 30);
  }

  function goTo(targetIndex) {
    const here = currentOpen();
    const to = wrap(targetIndex);
    if (to === here) return;
    const fwd = wrap(to - here);
    const delta = fwd <= count / 2 ? fwd : fwd - count;
    step(clamp(delta, -3, 3));
  }

  render();
  return {
    step,
    goTo,
    getIndex: currentOpen,
    destroy() {
      clearTimeout(settleTimer);
      cancelAnimationFrame(rafId);
    },
  };
};
