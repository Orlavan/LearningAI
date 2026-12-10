"use strict";
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const B = (label, act, cls = "", attrs = "") =>
  `<button type="button" class="${cls}" data-do="${act}" ${attrs}>${label}</button>`;
const link = (label, url, download = false) =>
  `<a class="btn" href="${esc(url)}" ${download ? "download" : 'target="_blank" rel="noopener"'}>${label}</a>`;

/* Clean minimalist SVG icon kit (24x24, stroke 1.75) shared with editor.js */
const ICONS = {
  play: '<svg class="ic" viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M7.5 5.5v13l11-6.5-11-6.5z"/></svg>',
  pause: '<svg class="ic" viewBox="0 0 24 24" fill="currentColor" stroke="none"><rect x="6" y="5" width="4" height="14" rx="1.2"/><rect x="14" y="5" width="4" height="14" rx="1.2"/></svg>',
  video: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="14" height="14" rx="2"/><path d="M17 10l4-2.5v9L17 14"/></svg>',
  quiz: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.6 2.6 0 0 1 5 .8c0 1.7-2.5 2.1-2.5 3.7"/><circle cx="12" cy="17.2" r=".8" fill="currentColor"/></svg>',
  sparkles: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.7 4.7L18.5 9.5l-4.8 1.8L12 16l-1.7-4.7L5.5 9.5l4.8-1.8L12 3z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z"/></svg>',
  scissors: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="6.5" cy="17.5" r="2.5"/><path d="M8.7 8.2L20 18M20 6L8.7 15.8"/></svg>',
  trash: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3"/></svg>',
  plus: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  check: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  sliders: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>',
  eye: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.8-6.5 10-6.5S22 12 22 12s-3.8 6.5-10 6.5S2 12 2 12z"/><circle cx="12" cy="12" r="2.8"/></svg>',
  download: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m0 0l-4-4m4 4l4-4M4 18.5h16"/></svg>',
  clock: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/></svg>',
  film: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M17 9h4M3 15h4M17 15h4"/></svg>',
  mic: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M9 21h6"/></svg>',
  layers: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l9 4.5-9 4.5-9-4.5L12 3zM3 12l9 4.5 9-4.5M3 16.5L12 21l9-4.5"/></svg>',
  undo: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M9 14L4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></svg>',
  redo: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14l5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/></svg>',
  upload: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V5m0 0l-4 4m4-4l4 4M4 18.5h16"/></svg>',
  award: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="9" r="5.5"/><path d="M8.5 13.8L7 21l5-2.5L17 21l-1.5-7.2"/></svg>',
  doc: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h5M9.5 13h5M9.5 17h3.5"/></svg>',
  edit: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z"/></svg>',
  arrowLeft: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m0 0l6 6m-6-6l6-6"/></svg>',
  arrowRight: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14m0 0l-6-6m6 6l-6 6"/></svg>',
  up: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5m0 0l-6 6m6-6l6 6"/></svg>',
  down: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14m0 0l6-6m-6 6l-6-6"/></svg>',
};
const ic = (name) => ICONS[name] || "";
window.OrOnIcons = ICONS;

const templateVisuals = {
  report: {
    image: "/art/tpl-report.webp",
    pos: "center center",
    badge: "וידאו + תיעוד ומשוב",
    features: ["סרטון הדרכה", "עצירות הבנה בווידאו", "דוח והשוואה עצמית"],
  },
  catalog: {
    image: "/art/tpl-catalog.webp",
    pos: "center center",
    badge: "ספריית פרקי וידאו",
    features: ["ספריית פרקים", "מעקב צפייה", "עצירות הבנה"],
  },
  branch: {
    image: "/art/tpl-branch.webp",
    pos: "center center",
    badge: "וידאו + תרחיש מסתעף",
    features: ["נקודות החלטה", "הסתעפות ותיקון", "וידאו הבנה"],
  },
  process: {
    image: "/art/tpl-process.webp",
    pos: "center center",
    badge: "שלבי עבודה + הבנה",
    features: ["הדרכה שלב אחר שלב", "עצירות הבנה בווידאו", "בדיקת יישום"],
  },
  welcome: {
    image: "/art/tpl-welcome.webp",
    pos: "center center",
    badge: "קליטת עובד + משימות",
    features: ["סיור מודרך", "רשימת משימות", "בדיקת הבנה"],
  },
  dialog: {
    image: "/art/tpl-dialog.webp",
    pos: "center center",
    badge: "סימולציית שיחה",
    features: ["שיחה מצולמת", "בחירת תגובה", "משוב מיידי"],
  },
  demo: {
    image: "/art/tpl-demo.webp",
    pos: "center center",
    badge: "הדגמה חזותית",
    features: ["תקריבי הדגמה", "מעקב ביצוע", "בדיקת הבנה"],
  },
  spot: {
    image: "/art/tpl-spot.webp",
    pos: "center center",
    badge: "וידאו + זיהוי טעות",
    features: ["פריים השוואה", "זיהוי חריגות", "הסבר ותיקון"],
  },
  micro: {
    image: "/art/tpl-micro.webp",
    pos: "center center",
    badge: "מיקרו־למידה",
    features: ["וידאו קצר", "כרטיסי ידע", "בדיקת זיכרון"],
  },
  exam: {
    image: "/art/tpl-exam.webp",
    pos: "center center",
    badge: "וידאו הבנה + מבחן",
    features: ["וידאו הדרכה", "שאלות הבנה וציון", "אישור השלמה"],
  },
  custom: {
    image: "/art/tpl-custom.webp",
    pos: "center center",
    badge: "בנייה מאפס",
    features: ["מבנה חופשי", "וידאו הבנה ושאלות", "עיצוב מותאם"],
  },
};

const names = {
  source: "מקור",
  script: "תסריט",
  character: "בימוי ומודל",
  rendering: "הפקת טייקים",
  takes: "בחירת טייקים",
  assembling: "בניית סרטון",
  editor: "סטודיו עריכה",
  ready: "מוכן לייצוא",
};
const steps = [
  "תבנית",
  "מקור",
  "תסריט",
  "בימוי ווידאו",
  "טייקים",
  "עריכה והבנה",
  "מוכן",
];
const stageIx = {
  source: 1,
  script: 2,
  character: 3,
  rendering: 4,
  takes: 4,
  assembling: 5,
  editor: 5,
  ready: 6,
};
const lookNames = {
  maya: "מאיה · חממה בוטנית",
  noam: "נועם · שולחן חיתוך",
  tal: "טל · מכבש דפוס",
  upload: "ייחוס אישי",
};
const lookRoles = {
  maya: "הדרכה נעימה וברורה",
  noam: "תהליכים ודיוק",
  tal: "שטח וסדנה מעשית",
  upload: "תמונה משלכם",
};

let S,
  P,
  tab = "gallery",
  lastTemplateIdx = 0,
  pendingTemplate = null,
  pendingFileOpen = false,
  brandLogo = "",
  refImage = "",
  look = "maya",
  filmId = null,
  delta = null,
  timer,
  toastTimer,
  navEpoch = 0;

async function api(path, body) {
  const r = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok) throw Error(j.error || "הבקשה נכשלה");
  return j;
}
function toast(text) {
  const n = $("#toast");
  n.textContent = text;
  n.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (n.hidden = true), 4800);
}
function modal(title, body) {
  const d = $("#modal");
  $("#dialog-content").innerHTML =
    `<div class="dialog-head"><h2>${title}</h2>${B("×", "close", "quiet icon-close", 'aria-label="סגירה"')}</div>${body}<p id="formError" class="warn" role="alert"></p>`;
  if (!d.open) d.showModal();
}
function close() {
  if ($("#modal").open) $("#modal").close();
}
function error(e) {
  const msg = e.message || "הפעולה נכשלה";
  if ($("#modal").open && $("#formError")) $("#formError").textContent = msg;
  else toast(msg);
}
function theme() {
  const b = S.brand || { accent: "#818cf8", ink: "#ffffff" };
  document.body.style.setProperty("--accent", b.accent);
  document.body.style.setProperty("--ink", b.ink);
}
function navbar() {
  theme();
  $("#global").innerHTML =
    B("תבניות", "gallery", !P && tab === "gallery" ? "active" : "") +
    B("הפרויקטים שלי", "projects", !P && tab === "projects" ? "active" : "");
  $("#account").innerHTML = S.user
    ? B(
        `${S.brand.logo ? `<img class="orgmini" src="${esc(S.brand.logo)}" alt="">` : '<span class="orgdot"></span>'} ${esc(S.brand.name)}`,
        "account",
        "quiet sm",
      )
    : B("כניסה", "login", "sm primary");
  $("#mode").textContent =
    S.mode === "demo" ? "מצב הדגמה מקומי" : "חיבור ספקים חי";
}
function projectVisual(p) {
  if (p?.poster)
    return `<img class="projectPoster" src="${esc(p.poster)}" alt="" loading="lazy">`;
  if (p?.waveform?.length) {
    const peaks = p.waveform;
    const count = Math.min(peaks.length, 72);
    const bars = Array.from({ length: count }, (_, i) => {
      const peak = Math.max(
        ...peaks.slice(
          Math.floor((i * peaks.length) / count),
          Math.floor(((i + 1) * peaks.length) / count),
        ),
      );
      return `<i style="height:${Math.max(4, Math.min(1, peak) * 100)}%"></i>`;
    }).join("");
    return `<div class="projectWave" aria-hidden="true">${bars}</div>`;
  }
  if (p?.previewVideo)
    return `<video aria-hidden="true" tabindex="-1" muted playsinline preload="metadata" class="projectPoster" src="/media/${encodeURIComponent(p.id)}/${encodeURIComponent(p.previewVideo)}#t=0.05"></video>`;
  const vis = templateVisuals[p?.template] || templateVisuals.report;
  return `<img class="projectPoster" src="${vis.image}" style="object-position:${vis.pos}" alt="" loading="lazy">`;
}
function projectCard(p) {
  const metaBits = [
    names[p.stage] || p.stage,
    p.scenesCount ? `${p.scenesCount} סצנות` : null,
    p.questionsCount ? `${p.questionsCount} שאלות` : null,
    `גרסה ${p.version}`,
  ].filter(Boolean);
  return `<button class="projectCard" data-do="openProject" data-id="${esc(p.id)}"><div class="projectMedia">${projectVisual(p)}</div><div class="projectCardBody"><span class="projectTitle">${esc(p.title)}</span><small>${esc(metaBits.join(" · "))}</small></div></button>`;
}

function setActiveTemplate(index, scrollStrip = true) {
  if (!S?.templates?.length) return;
  const total = S.templates.length;
  const idx = ((index % total) + total) % total;
  lastTemplateIdx = idx;
  const [id, name, , desc] = S.templates[idx];
  const vis = templateVisuals[id] || templateVisuals.custom;
  const img = $("#tplStageImg");
  if (img) {
    img.classList.add("is-swapping");
    img.src = vis.image;
    img.alt = name;
    requestAnimationFrame(() => img.classList.remove("is-swapping"));
  }
  const numStr = `${String(idx + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;
  if ($("#tplStageCounter")) $("#tplStageCounter").textContent = numStr;
  if ($("#tplStageBadge")) $("#tplStageBadge").textContent = vis.badge;
  if ($("#tplStageTitle")) $("#tplStageTitle").textContent = name;
  if ($("#tplStageDesc")) $("#tplStageDesc").textContent = desc;
  if ($("#tplStageChips")) {
    $("#tplStageChips").innerHTML = (vis.features || [])
      .map((f) => `<span class="tpl-chip">${ic("check")}${esc(f)}</span>`)
      .join("");
  }
  const cta = $("#tplStageLaunch");
  if (cta) cta.dataset.id = id;
  all(".tpl-dot").forEach((d, i) => {
    d.classList.toggle("is-active", i === idx);
    d.setAttribute("aria-selected", String(i === idx));
  });
  all(".tpl-strip .template").forEach((el, i) => {
    const active = i === idx;
    el.classList.toggle("is-current", active);
    el.setAttribute("aria-current", active ? "true" : "false");
    if (active && scrollStrip) {
      el.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
        inline: "center",
      });
    }
  });
}

function pageTemplateStrip(dir) {
  const strip = $("#tplStrip");
  if (!strip) return;
  const deltaPx = Math.max(300, Math.round(strip.clientWidth * 0.72));
  strip.scrollBy({ left: dir * deltaPx, behavior: "smooth" });
}

function home() {
  P = null;
  navbar();
  const app = $("#app");
  const projects = S.projects || [];
  if (tab === "projects") {
    const recent =
      projects.find((p) => p.id === S.resume?.project) || projects[0];
    app.innerHTML = `<section class="desk-section">
        <div class="desk-head">
          <div>
            <span class="kicker">${esc(S.brand?.name || "OrOn Studio")}</span>
            <h1>הפרויקטים שלי</h1>
            <p class="dim">${recent ? `פרויקט אחרון: ${esc(recent.title)} · שלב ${esc(names[recent.stage] || recent.stage)}` : "התחילו לומדה חדשה מתבנית או פתחו קובץ מדיה לעריכה."}</p>
          </div>
          <div class="row">
            ${recent ? B(`${ic("play")} המשך עריכה`, "openProject", "primary", `data-id="${esc(recent.id)}"`) : B(`${ic("plus")} יצירת לומדה`, "gallery", "primary")}
            ${B("תבניות לומדה", "gallery", "quiet")}
            ${B(`${ic("upload")} פתיחת קובץ לעריכה`, "newEdit", "quiet")}
          </div>
        </div>
        ${projects.length ? `<div class="projectGrid">${projects.map(projectCard).join("")}</div>` : '<div class="empty">עדיין אין פרויקטים. בחרו תבנית כדי ליצור את הלומדה הראשונה שלכם.</div>'}
      </section>`;
    return;
  }

  const total = S.templates.length;
  const curIdx = ((lastTemplateIdx % total) + total) % total;
  const [curId, curName, , curDesc] = S.templates[curIdx];
  const curVis = templateVisuals[curId] || templateVisuals.custom;
  const numStr = `${String(curIdx + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;

  const dotsHtml = S.templates
    .map(
      ([, name], i) =>
        `<button type="button" class="tpl-dot ${i === curIdx ? "is-active" : ""}" data-do="tplDot" data-id="${i}" role="tab" aria-selected="${i === curIdx}" aria-label="${esc(name)}"></button>`,
    )
    .join("");

  const stripCards = S.templates
    .map(([id, name], i) => {
      const vis = templateVisuals[id] || templateVisuals.custom;
      const cur = i === curIdx;
      return `<button type="button" class="template ${cur ? "is-current" : ""}" data-do="template" data-id="${id}" data-tidx="${i}" aria-current="${cur ? "true" : "false"}">
          <div class="tpl-card-thumb">
            <img src="${vis.image}" alt="${esc(name)}" loading="lazy" />
            <span class="tpl-card-num">${String(i + 1).padStart(2, "0")}</span>
          </div>
          <div class="tpl-card-meta">
            <b>${esc(name)}</b>
            <span>${esc(vis.badge)}</span>
          </div>
        </button>`;
    })
    .join("");

  app.innerHTML = `<section class="home-showcase" id="gallery">
      <div class="home-head">
        <div>
          <span class="kicker">סטודיו לומדות · 2027</span>
          <h1>בחרו תבנית ללומדה</h1>
          <p class="dim">דפדפו בקלות בין ${total} תבניות מעוצבות בעברית — כל תבנית כוללת וידאו הדרכה, עצירות הבנה ותרגול אינטראקטיבי.</p>
        </div>
        <div class="row">
          ${B(`${ic("upload")} פתיחת קובץ מדיה לעריכה`, "newEdit", "quiet")}
        </div>
      </div>

      <div class="tpl-stage glass-panel">
        <div class="tpl-stage-frame">
          <img id="tplStageImg" src="${curVis.image}" alt="${esc(curName)}" />
          <div class="tpl-stage-hud">
            <span class="tpl-pill" id="tplStageBadge">${esc(curVis.badge)}</span>
            <span class="tpl-counter" id="tplStageCounter">${numStr}</span>
          </div>
          <button type="button" class="tpl-nav tpl-nav-prev" data-do="tplPrev" aria-label="התבנית הקודמת" title="התבנית הקודמת">${ic("arrowRight")}</button>
          <button type="button" class="tpl-nav tpl-nav-next" data-do="tplNext" aria-label="התבנית הבאה" title="התבנית הבאה">${ic("arrowLeft")}</button>
        </div>

        <div class="tpl-stage-info">
          <div class="tpl-info-top">
            <span class="kicker">תצוגה מקדימה של התבנית</span>
            <h2 id="tplStageTitle">${esc(curName)}</h2>
            <p class="tpl-stage-desc" id="tplStageDesc">${esc(curDesc)}</p>
            <div class="tpl-chips" id="tplStageChips">
              ${(curVis.features || []).map((f) => `<span class="tpl-chip">${ic("check")}${esc(f)}</span>`).join("")}
            </div>
          </div>

          <div class="tpl-info-foot">
            <button type="button" id="tplStageLaunch" class="primary lg tpl-launch-btn" data-do="tplLaunch" data-id="${curId}">
              <span>התחלת לומדה מתבנית זו</span>${ic("arrowLeft")}
            </button>
            <div class="tpl-pager">
              ${B(`${ic("arrowRight")} הקודמת`, "tplPrev", "quiet sm")}
              <div class="tpl-dots" role="tablist" aria-label="בחירת תבנית">${dotsHtml}</div>
              ${B(`הבאה ${ic("arrowLeft")}`, "tplNext", "quiet sm")}
            </div>
          </div>
        </div>
      </div>

      <div class="tpl-deck glass-panel">
        <div class="tpl-deck-head">
          <div>
            <b>כל תבניות הלומדה (${total})</b>
            <span class="dim">רחפו לתצוגה מוגדלת, דפדפו בחצים או לחצו על תבנית להתחלה מיידית</span>
          </div>
          <div class="tpl-deck-arrows">
            ${B(`${ic("arrowRight")} דפדוף ימינה`, "deckPrev", "quiet sm")}
            ${B(`דפדוף שמאלה ${ic("arrowLeft")}`, "deckNext", "quiet sm")}
          </div>
        </div>
        <div class="tpl-strip" id="tplStrip">${stripCards}</div>
      </div>
    </section>`;
}

function brandForm(edit = false) {
  let b = edit ? S.brand : { name: "", accent: "#818cf8", logo: "" };
  brandLogo = b.logo;
  modal(
    edit ? "מיתוג הארגון" : "פתיחת סביבת עבודה",
    `<form id="branding"><div class="grid2"><div><label for="orgName">שם הארגון</label><input id="orgName" required maxlength="70" value="${esc(b.name)}" placeholder="למשל, סדנת שקד"></div><div><label for="logo">לוגו הארגון</label><input id="logo" type="file" accept="image/png,image/jpeg,image/webp"></div></div><label for="accent">צבע המותג</label><div class="row"><input id="accent" type="color" value="${b.accent}"><small id="paletteHelp">אפשר לבחור צבע או לחלץ הצעה מהלוגו.</small></div><div class="brandpreview" id="brandpreview"></div>${edit ? "" : `<div class="grid2"><div><label for="loginName">שם משתמש</label><input id="loginName" autocomplete="username" required></div><div><label for="pw">סיסמה · לפחות 10 תווים</label><input id="pw" type="password" minlength="10" autocomplete="new-password" required></div></div>`}<div class="actions"><button class="primary" type="submit">${edit ? "שמירת המיתוג" : "פתיחת סביבת עבודה"}</button>${edit ? "" : B("כבר יש לי חשבון", "login", "quiet")}</div></form>`,
  );
  previewBrand();
}
function previewBrand() {
  let b = $("#brandpreview");
  if (!b) return;
  b.style.setProperty("--preview", $("#accent").value);
  b.innerHTML = `<div class="row">${brandLogo ? `<img src="${esc(brandLogo)}" alt="תצוגת הלוגו">` : '<span class="orgdot"></span>'}<b>${esc($("#orgName").value || "שם הארגון")}</b></div><small>תצוגה מקדימה של צבע המותג בסטודיו ובלומדה</small>`;
}
function loginForm() {
  modal(
    "כניסה לסטודיו",
    `<form id="signin"><label for="loginName">שם משתמש</label><input id="loginName" autocomplete="username" required><label for="pw">סיסמה</label><input id="pw" type="password" autocomplete="current-password" required><div class="actions"><button class="primary">כניסה</button>${B("פתיחת ארגון חדש", "register", "quiet")}</div></form>`,
  );
}
function selectedStyle(id) {
  return S.styles.find((style) => style.id === id) || S.styles[0];
}
function styleSpec(p) {
  return `<p class="style-one-liner"><b>${esc(p.name)}</b> · ${esc(p.purpose)} <span class="dim">(${esc(p.camera)} · ${esc(p.caption)})</span></p>`;
}
function styleField(id, fieldId) {
  return `<label for="${fieldId}">סגנון הצילום והווידאו</label><select id="${fieldId}">${S.styles.map((p) => `<option value="${esc(p.id)}" ${p.id === id ? "selected" : ""}>${esc(p.name)} — ${esc(p.camera)}</option>`).join("")}</select><div class="styleSheet" id="styleSpec">${styleSpec(selectedStyle(id))}</div>`;
}
function sceneShot(scene) {
  const rows = P.scenes.filter((s) => s.selected);
  const i = rows.findIndex((s) => s.id === scene.id);
  if (i < 0) return "";
  const style = selectedStyle(P.style || P.template);
  const beat = rows.length === 1 ? 1 : i === 0 ? 0 : i === rows.length - 1 ? 2 : 1;
  return esc(style.shots[beat]);
}
function projectForm(id) {
  if (!S.user) {
    pendingTemplate = id;
    if (S.needsSetup) brandForm();
    else loginForm();
    return;
  }
  pendingTemplate = null;
  const t = S.templates.find((t) => t[0] === id);
  const vis = templateVisuals[id] || templateVisuals.custom;
  modal(
    t[1],
    `<div class="modal-tpl-preview"><img src="${vis.image}" alt="${esc(t[1])}"></div><p class="modal-lead">${esc(t[3])} · <span class="dim">${esc(vis.badge)}</span></p><form id="newproject" data-template="${id}"><label for="title">שם הלומדה</label><input id="title" required maxlength="120" autofocus placeholder="למשל, פתיחת סדנת הדפס">${
      id === "custom"
        ? `<label for="activity">מבנה התרגול</label><select id="activity">${S.templates
            .filter((t) => t[0] !== "custom")
            .map((t) => `<option value="${t[2]}">${t[1]}</option>`)
            .join("")}</select>`
        : ""
    }${styleField(id === "custom" ? "report" : id, "projectStyle")}<div class="actions"><button class="primary" type="submit">המשך לחומר המקור ←</button>${B("ביטול", "close", "quiet")}</div></form>`,
  );
  requestAnimationFrame(() => $("#title")?.focus());
}
function heroHead(title, sub = "") {
  const tpl = S?.templates?.find((t) => t[0] === P.template);
  const tplLabel = tpl ? ` · ${esc(tpl[1])}` : "";
  return `<div class="sectionHead"><div class="crumb">${esc(P.title)}${tplLabel} · גרסה ${P.version}</div><h1>${title}</h1><p>${sub}</p></div>`;
}
function parseSourceLines(text) {
  const cleaned = String(text || "").trim();
  if (!cleaned) return [];
  let rows = cleaned.split(/\n\s*\n|\n/).map((x) => x.trim()).filter(Boolean);
  if (rows.length === 1) {
    rows = rows[0].split(/(?<=[.!?])\s+/).map((x) => x.trim()).filter(Boolean);
  }
  return rows;
}
function updateSourcePreview() {
  const box = $("#sourcePreview");
  const area = $("#src");
  if (!box || !area) return;
  const rows = parseSourceLines(area.value);
  box.innerHTML = rows.length
    ? `<span>זוהו <b>${rows.length}</b> סצנות · משך וידאו משוער ~${rows.length * 4} שניות</span>`
    : `<span class="dim">כל פסקה תהפוך לסצנה בסרטון ולשאלת הבנה.</span>`;
}
function sourceView() {
  requestAnimationFrame(updateSourcePreview);
  return (
    heroHead(
      "חומר המקור",
      "הדביקו טקסט או העלו קובץ PDF / TXT. כל פסקה תהפוך לסצנה.",
    ) +
    `<section class="panel">
      <div class="row between source-top-row">
        <label for="src" style="margin:0">טקסט המקור</label>
        <div class="row">
          <label class="btn quiet sm file-trigger" for="srcfile">${ic("upload")} העלאת PDF / TXT</label>
          <input id="srcfile" class="sr-file" type="file" accept=".pdf,.txt">
          ${B("מילוי דוגמה", "sample", "quiet sm")}
        </div>
      </div>
      <textarea id="src" rows="7" placeholder="פסקה אחת לכל שלב או רעיון מרכזי…"></textarea>
      <div class="row between source-meta-row">
        <div id="sourcePreview" class="dim"></div>
        <small id="sourceName">טקסט שהוזן</small>
      </div>
      <div class="actions">${B("הצגת התסריט המוצע ←", "source", "primary")}</div>
    </section>`
  );
}
function scriptView() {
  const chosen = P.scenes.filter((s) => s.selected);
  const approvedCount = chosen.filter((s) => s.approved).length;
  const matchingPending = chosen.filter(
    (s) => !s.approved && (similar(s.script, s.source) || s.override),
  ).length;
  const allApproved = chosen.length > 0 && approvedCount === chosen.length;
  return (
    heroHead(
      "אישור התסריט",
      "בדקו את הטקסט של כל סצנה ואשרו להפקת הווידאו.",
    ) +
    `<div class="stage-summary-bar">
      <span class="badge ${allApproved ? "badge-ok" : ""}">אושרו ${approvedCount} מתוך ${chosen.length} סצנות</span>
      <div class="row">
        ${matchingPending ? B(`${ic("check")} אישור כל הסצנות (${matchingPending})`, "approveAll", "sm primary") : ""}
        ${B(`${ic("plus")} הוספת סצנה`, "addSceneOpen", "sm quiet")}
      </div>
    </div>` +
    P.scenes
      .map(
        (s, i) =>
          `<section class="panel scene-panel ${s.approved ? "scene-approved" : ""} ${s.selected ? "" : "scene-muted"}" data-scene="${s.id}">
            <div class="scene-top">
              <div class="row">
                <span class="idx">${String(i + 1).padStart(2, "0")}</span>
                <h3>סצנה ${i + 1}</h3>
                <span class="badge status ${s.approved ? "badge-ok" : ""}">${s.approved ? "אושרה ✓" : "ממתינה לאישור"}</span>
              </div>
              <div class="row scene-tools">
                <label class="inline-check"><input class="include" type="checkbox" ${s.selected ? "checked" : ""}> לכלול</label>
                ${i > 0 ? B(ic("up"), "moveSceneUp", "quiet sm icon-btn", 'aria-label="הזזה למעלה"') : ""}
                ${i < P.scenes.length - 1 ? B(ic("down"), "moveSceneDown", "quiet sm icon-btn", 'aria-label="הזזה למטה"') : ""}
                ${P.scenes.length > 1 ? B(ic("trash"), "deleteScene", "quiet sm icon-btn", 'aria-label="מחיקת סצנה"') : ""}
              </div>
            </div>
            <textarea class="scriptText" rows="2" aria-label="תסריט לסצנה ${i + 1}">${esc(s.script)}</textarea>
            <div class="source-quote"><small>מקור:</small> <span>${esc(s.source)}</span></div>
            <div class="notice mismatch" ${similar(s.script, s.source) ? "hidden" : ""}><b>נדרשת בדיקה מול המקור</b><p class="warningReason">הניסוח שונה ועלול לסתור את ההנחיה. יש להשוות למקור לפני האישור.</p><label class="inline-check"><input type="checkbox" class="override" ${s.override ? "checked" : ""}> בדקתי את ההבדל ואני מאשר/ת את הנוסח</label></div>
            <div class="actions compact-actions">${B("אישור סצנה", "sceneApprove", s.approved ? "sm quiet" : "primary sm")}${B("שמירת שינוי", "sceneSave", "sm quiet")}</div>
          </section>`,
      )
      .join("") +
    `<div class="stage-footer-cta"><span class="dim">${allApproved ? "התסריט מאושר ומוכן לבימוי הווידאו." : "אשרו את כל הסצנות שנבחרו כדי להמשיך."}</span>${B("אישור התסריט והמשך לדמות ←", "scriptDone", "primary")}</div>`
  );
}
const similar = (a, b) =>
  a.replace(/[^\p{L}\p{N}]+/gu, " ").trim() ===
  b.replace(/[^\p{L}\p{N}]+/gu, " ").trim();
let briefEpoch = 0;
function supportsLook(model) {
  return (
    S.mode !== "live" ||
    look !== "upload" ||
    model.referenceImages ||
    model.frameImages?.includes("first_frame")
  );
}
function modelOptions(models, selected) {
  const legacy = {
    seedance: "bytedance/seedance-2.5",
    mini: "bytedance/seedance-2.0-mini",
  };
  const saved =
    S.mode === "live" && Object.hasOwn(legacy, selected)
      ? legacy[selected]
      : selected;
  const matched = models.some((m) => m.id === saved);
  const placeholder =
    !matched && selected && models.length
      ? "בחרו מודל זמין במקום " + selected
      : "בחרו מודל וידאו";
  return (
    `<option value="" ${matched ? "" : "selected"}>${esc(placeholder)}</option>` +
    models
      .map(
        (m) =>
          `<option value="${esc(m.id)}" ${saved === m.id ? "selected" : ""}>${esc(m.name)}</option>`,
      )
      .join("")
  );
}
async function loadProductionModels() {
  const page = $("#shootStyle"),
    notice = $("#catalogNotice");
  if (!page || !notice || notice.dataset.busy === "true") return;
  notice.dataset.busy = "true";
  notice.textContent = "טוען את מודלי הווידאו מ־OpenRouter…";
  try {
    const result = await api("models?type=video");
    if (page !== $("#shootStyle")) return;
    S.models = result.models || [];
    S.modelError = result.error || "";
    for (const select of all("[data-model]")) {
      const previous =
        select.value ||
        P.scenes.find((s) => s.id === select.dataset.model)?.model;
      select.innerHTML = modelOptions(S.models, previous);
    }
    const bulk = $("#bulkModel");
    if (bulk) bulk.innerHTML = modelOptions(S.models, S.models[0]?.id || "");
    const acceptImage = S.models.some(
      (m) => m.referenceImages || m.frameImages?.includes("first_frame"),
    );
    $("#referenceBox").hidden = !acceptImage;
    updateLookModels();
    if (!S.models.length) throw Error(S.modelError || "קטלוג המודלים אינו זמין");
    notice.textContent = "";
  } catch (e) {
    if (page === $("#shootStyle"))
      notice.innerHTML = `${esc(e.message)} ${B("טעינת הקטלוג מחדש", "reloadModels", "sm")}`;
  } finally {
    delete notice.dataset.busy;
  }
}
function updateLookModels() {
  const selects = all("[data-model], #bulkModel");
  for (const select of selects) {
    for (const option of select.options) {
      const model = S.models.find((m) => m.id === option.value);
      option.disabled = model ? !supportsLook(model) : false;
    }
    if (select.selectedOptions[0]?.disabled) select.value = "";
  }
  const unavailable = all("[data-model]").some((n) => !n.value);
  const generate = $('[data-do="generate"]');
  if (generate) generate.disabled = unavailable;
}
function updateVideoMockPreview() {
  const box = $("#framePreview");
  if (!box || !P) return;
  const styleId = $("#shootStyle")?.value || P.style || P.template;
  const style = selectedStyle(styleId);
  const scenes = P.scenes.filter((s) => s.selected);
  const firstScene = scenes[0] || P.scenes[0];
  const bgSrc =
    look === "upload" && refImage
      ? refImage
      : `/art/${look === "upload" ? "hero" : look}.webp`;
  const showPortrait = look !== "upload";
  const captionText = firstScene?.script || "תצוגה מקדימה של הכתוביות";
  const capStyle = style.caption.includes("פס")
    ? "bar"
    : style.caption.includes("שורות")
      ? "line"
      : "box";
  box.innerHTML = `<div class="mock-screen">
      <img class="mock-bg" src="${esc(bgSrc)}" alt="">
      <div class="mock-scrim"></div>
      <div class="mock-progress"><i style="width:${Math.round(100 / Math.max(1, scenes.length))}%"></i></div>
      <div class="mock-top">
        <span class="mock-pill">${S.brand?.logo ? `<img src="${esc(S.brand.logo)}" alt="">` : '<i class="mock-bar"></i>'}${esc(S.brand?.name || "OrOn Studio")}</span>
        <span class="mock-pill">${esc(P.title.slice(0, 22))} · 01/${String(Math.max(1, scenes.length)).padStart(2, "0")}</span>
      </div>
      ${showPortrait ? `<div class="mock-presenter"><img src="/art/portrait-${look}.webp" alt=""><span>${esc(lookNames[look].split("·")[0].trim())}</span></div>` : ""}
      <div class="mock-caption mock-cap-${capStyle}">${esc(captionText.slice(0, 88))}${captionText.length > 88 ? "…" : ""}</div>
    </div>`;
}
function characterView() {
  const live = S.mode === "live",
    models = S.models || [];
  look = P.character || "maya";
  refImage = P.reference || "";
  const scenes = P.scenes.filter((s) => s.selected);
  const choices = Object.entries(lookNames)
    .filter(([id]) => id !== "upload")
    .map(
      ([id, n]) =>
        `<button type="button" class="photoChoice ${look === id ? "selected" : ""}" aria-pressed="${look === id}" data-do="look" data-id="${id}"><div class="lookPhoto"><img src="/art/${id}.webp" alt=""><img class="portrait" src="/art/portrait-${id}.webp" alt=""></div><div class="lookMeta"><b>${esc(n.split("·")[0].trim())}</b><small>${esc(lookRoles[id])}</small></div></button>`,
    )
    .join("");
  const defaultModel = scenes[0]?.model || models[0]?.id || "";
  const rows = scenes
    .map(
      (s, i) => `<div class="directionRow">
        <div class="storyboard-head">
          <div class="row"><span class="idx">${String(i + 1).padStart(2, "0")}</span><span class="storyboard-inline-script">${esc(s.script)}</span></div>
          <select class="compact-select" aria-label="מודל לסצנה ${i + 1}" data-model="${s.id}">${modelOptions(models, s.model)}</select>
        </div>
        <details class="directionDetails"><summary>הנחיה חזותית מותאמת (אופציונלי)</summary>
          <textarea rows="2" maxlength="1800" data-prompt="${s.id}" dir="auto" placeholder="ברירת המחדל היא התסריט המאושר">${esc(s.visualPrompt || "")}</textarea>
          <div data-briefs="${s.id}"></div>
        </details>
      </div>`,
    )
    .join("");
  requestAnimationFrame(() => {
    if ($("#shootStyle")) {
      updateLookModels();
      updateVideoMockPreview();
      previewBriefs().catch(error);
      if (live && !models.length) loadProductionModels();
    }
  });
  const canUpload =
    !live ||
    models.some(
      (m) => m.referenceImages || m.frameImages?.includes("first_frame"),
    );
  return (
    heroHead(
      "דמות וייחוס חזותי",
      "בחרו מנחה, סגנון ומודל — ולחצו ליצירת טייקים.",
    ) +
    `<div class="video-setup-grid">
      <section class="panel">
        <div class="row between"><h3>מנחה וסביבה</h3><span class="badge" id="chosenLook">${esc(lookNames[look])}</span></div>
        <div class="grid3 photoGrid">${choices}</div>
        <div id="referenceBox" class="ref-upload-row" ${canUpload ? "" : "hidden"}>
          <label for="reference" class="btn quiet sm file-trigger">${ic("upload")} העלאת תמונת ייחוס אישית</label>
          <input id="reference" class="sr-file" type="file" accept="image/png,image/jpeg,image/webp">
        </div>
        <div class="setup-divider"></div>
        ${styleField(P.style || P.template, "shootStyle")}
      </section>
      <section class="panel preview-card-panel">
        <h3>תצוגה מקדימה</h3>
        <div id="framePreview"></div>
        <div class="bulk-model-wrap">
          <label for="bulkModel">מודל וידאו לכל הסצנות</label>
          <select id="bulkModel">${modelOptions(models, defaultModel)}</select>
        </div>
      </section>
    </div>
    <section class="panel">
      <div class="row between"><h3>סצנות להפקה (${scenes.length})</h3><small>יופקו 2 טייקים לכל סצנה</small></div>
      <div class="warn" id="catalogNotice" role="status"></div>
      <div class="storyboard-list">${rows}</div>
      ${live ? '<label class="consent-box"><input id="consent" type="checkbox"> אישרתי את עלויות ההפקה ואת שליחת תדריכי הצילום ותמונת הייחוס שבחרתי</label>' : ""}
      <div class="actions">${B("אישור ויצירת טייקים ←", "generate", "primary", models.length ? "" : "disabled")}</div>
    </section>`
  );
}
function shotData() {
  const promptOverrides = {};
  all("[data-briefs]").forEach((panel) => {
    if (panel.dataset.loaded !== "true") return;
    const custom = {};
    panel.querySelectorAll("[data-variant]").forEach((input) => {
      if (input.value.trim() !== input.basePrompt)
        custom[input.dataset.variant] = input.value.trim();
    });
    promptOverrides[panel.dataset.briefs] = custom;
  });
  return {
    style: $("#shootStyle").value,
    character: look,
    prompts: Object.fromEntries(
      all("[data-prompt]").map((n) => [n.dataset.prompt, n.value]),
    ),
    promptOverrides,
  };
}
async function previewBriefs() {
  const epoch = ++briefEpoch,
    panel = $("#shootStyle"),
    projectId = P.id;
  const result = await api("project/" + projectId, {
    action: "briefs",
    rev: P.rev,
    ...shotData(),
  });
  if (epoch !== briefEpoch || panel !== $("#shootStyle")) return;
  for (const s of result.briefs) {
    const target = $('[data-briefs="' + s.id + '"]');
    if (!target || target.dataset.loaded === "true") continue;
    target.dataset.loaded = "true";
    target.innerHTML = s.takes
      .map(
        (t, i) =>
          `<label>${i < 2 ? "זווית " + (i + 1) : "זווית חלופית"} · ${esc(t.shot)}<textarea data-variant="${i}" maxlength="5000" dir="auto">${esc(t.prompt)}</textarea></label>`,
      )
      .join("");
    target
      .querySelectorAll("[data-variant]")
      .forEach((n, i) => (n.basePrompt = s.takes[i].defaultPrompt));
  }
}
function clearBriefs(id) {
  briefEpoch++;
  if ($("#consent")) $("#consent").checked = false;
  const targets = id ? [$('[data-briefs="' + id + '"]')] : all("[data-briefs]");
  targets.filter(Boolean).forEach((p) => {
    p.dataset.loaded = "";
    p.innerHTML = B("טעינת תדריכי צילום", "previewBriefs", "sm quiet");
  });
}
const media = (f) => `/media/${P.id}/${f}`;
function takesView() {
  const scenes = P.scenes.filter((s) => s.selected);
  const pickedCount = scenes.filter((s) => s.chosen).length;
  const ready = scenes.length > 0 && pickedCount === scenes.length;
  return (
    heroHead(
      "גלריית הטייקים",
      "בחרו טייק אחד לכל סצנה והמשיכו לסטודיו העריכה.",
    ) +
    `<div class="stage-summary-bar">
      <span class="badge ${ready ? "badge-ok" : ""}">נבחרו ${pickedCount} מתוך ${scenes.length} סצנות</span>
      <div class="row">
        ${pickedCount < scenes.length ? B("בחירה מהירה (טייק 1 לכל סצנה)", "chooseDefaults", "sm primary") : ""}
        ${B("שינוי סגנון או מודל", "configure", "quiet sm")}
      </div>
    </div>` +
    scenes
      .map(
        (s, i) =>
          `<section class="panel" data-scene="${s.id}">
            <div class="row between take-scene-head">
              <div><div class="row"><span class="idx">${String(i + 1).padStart(2, "0")}</span><h3>סצנה ${i + 1}</h3></div><small>${esc(s.script)}</small></div>
              ${B("＋ טייק נוסף", "regen", "sm quiet")}
            </div>
            <div class="grid3 takes">${s.takes
              .map(
                (t) =>
                  `<div class="take ${t.id === s.chosen ? "selected" : ""}">
                    <video controls muted playsinline preload="metadata" src="${media(t.file)}#t=0.05"></video>
                    <div class="take-footer">
                      <div class="row between"><b>טייק ${t.number}</b><small>גרסה ${t.version}</small></div>
                      ${B(t.id === s.chosen ? "נבחר ✓" : "בחירת טייק", "choose", t.id === s.chosen ? "sm primary full-w" : "sm full-w", `data-id="${t.id}"`)}
                    </div>
                  </div>`,
              )
              .join("")}</div>
          </section>`,
      )
      .join("") +
    `<div class="stage-footer-cta"><span class="dim">${ready ? "כל הטייקים נבחרו." : "בחרו טייק לכל סצנה כדי להמשיך."}</span>${B("המשך לסטודיו עריכה ←", "assemble", "primary")}</div>`
  );
}
function editorView() {
  const f = P.films.find((item) => item.id === filmId) || P.films[0];
  filmId = f.id;
  return cutRoom.view(f);
}
function editionHistory() {
  const active = P.activeVersion
    ? '<div class="panel history-bar">' +
      link(
        "מהדורה מקומית מאושרת · גרסה " + P.activeVersion,
        "/lesson/" + P.id + "/active",
      ) +
      "</div>"
    : "";
  return (
    active +
    (P.history.length
      ? `<details class="panel"><summary>גרסאות קודמות (${P.history.length})</summary>${P.history.map((h) => `<div class="listItem"><span>גרסה ${h.version} · ${esc(h.sourceName)}</span>${link("צפייה בגרסה השמורה", "/lesson/" + P.id + "/preview?version=" + h.version)}</div>`).join("")}</details>`
      : "")
  );
}
function work() {
  navbar();
  let ix = stageIx[P.stage];
  let h =
    P.stage === "source"
      ? sourceView()
      : P.stage === "script"
        ? scriptView()
        : P.stage === "character"
          ? characterView()
          : P.stage === "takes"
            ? takesView()
            : ["editor", "ready"].includes(P.stage)
              ? editorView()
              : heroHead(
                  names[P.stage],
                  "ההפקה רצה ברקע ונשמרת אוטומטית.",
                ) +
                `<section class="panel render-wait"><h3>${esc(P.progress || "מתחילים בהפקה…")}</h3><div class="progress"></div></section>`;
  const editing = ["editor", "ready"].includes(P.stage);
  const stepper =
    P.template === "media"
      ? ""
      : `<div class="top-stepper" aria-label="שלבי היצירה">${steps.map((step, i) => `<div class="step ${i === ix ? "on" : i < ix ? "past" : ""}"><i>${i < ix ? "✓" : i + 1}</i><span>${step}</span></div>`).join("")}</div>`;
  const revisionButton =
    editing && P.template !== "media"
      ? B("השוואת גרסת נוהל", "revision", "quiet sm")
      : "";
  let recovery = "";
  if (P.job?.paused) {
    const voiceJob = P.job.type === "narration";
    let check = "";
    if (P.job.uncertain || voiceJob) {
      const guidance = voiceJob
        ? "בדקו את בקשת הקריינות בחשבון OpenRouter. אפשר לסגור את הניסיון ולחזור לסרטונים הקיימים."
        : `בדקו בחשבון OpenRouter אם נוצרה משימה. למפעיל השרת ניתן למסור את מזהה המעקב <bdi>${esc(P.job.token)}</bdi>.`;
      const confirmation = voiceJob
        ? "בדקתי את הבקשה ואני רוצה לסגור את הניסיון"
        : "בדקתי בחשבון ואומת שלא נוצרה משימה";
      check = `<p>${guidance}</p><label><input id="verifiedMissing" type="checkbox">${confirmation}</label>${B("חזרה להפקה", "dismissJob")}`;
    }
    recovery = `<div class="notice">${check}${P.job.uncertain && voiceJob ? "" : B("בדיקת המשימה והמשך", "resumeJob")}</div>`;
  }
  $("#app").innerHTML = `<div class="workspace ${editing ? "wide-work" : "focused-work"}"><div class="work-content"><div class="project-crumb">${B("הפרויקטים שלי", "projects", "quiet sm")}<span>/</span><b>${esc(P.title)}</b>${revisionButton}</div>${stepper}${P.error ? `<div class="notice warn">${esc(P.error)}</div>` : ""}${h}${recovery}${editionHistory()}</div></div>`;
  if (editing) cutRoom.bind();
  if (["rendering", "assembling"].includes(P.stage) && !P.job?.paused) {
    clearTimeout(timer);
    timer = setTimeout(() => refresh().catch(error), 650);
  }
}
async function refresh() {
  let id = P?.id,
    epoch = navEpoch;
  if (!id) return;
  let doc = await api("project/" + id);
  if (epoch !== navEpoch || P?.id !== id) return;
  P = doc;
  work();
}
async function op(data) {
  await cutRoom.flush();
  const id = P.id,
    epoch = navEpoch;
  try {
    const updated = await api("project/" + id, { ...data, rev: P.rev });
    if (epoch === navEpoch) {
      P = updated;
      work();
    }
  } catch (e) {
    if (e.message.includes("חלון אחר")) await refresh();
    throw e;
  }
}
async function rememberPosition() {
  if (!P || !S.user) return;
  const place = { project: P.id, film: filmId || null };
  if (S.resume?.project === place.project && S.resume?.film === place.film) return;
  await api("resume", place);
  if (S.user) S.resume = place;
}
async function route() {
  let epoch = ++navEpoch;
  clearTimeout(timer);
  await cutRoom.flush();
  let s = await api("state");
  if (epoch !== navEpoch) return;
  S = s;
  const hash = location.hash.slice(1);
  let id = hash.startsWith("p/") ? hash.slice(2) : "";
  if (!hash && S.user)
    id = S.resume?.project || (S.projects.length === 1 ? S.projects[0].id : "");
  if (id && S.user) {
    const doc = await api("project/" + encodeURIComponent(id));
    if (epoch !== navEpoch) return;
    if (!hash) window.history.replaceState(null, "", "#p/" + doc.id);
    filmId = S.resume?.project === doc.id ? S.resume.film : null;
    P = doc;
    work();
    await rememberPosition();
  } else {
    cutRoom.leave();
    filmId = null;
    tab = hash === "projects" || (!hash && S.user) ? "projects" : "gallery";
    home();
    if (!S.user && !S.needsSetup && (!hash || id)) loginForm();
  }
}
async function goto(hash) {
  await cutRoom.flush();
  close();
  if (location.hash === "#" + hash) await route();
  else location.hash = hash;
  window.scrollTo({ top: 0, behavior: "instant" });
}
function afterLogin() {
  if (pendingFileOpen) {
    pendingFileOpen = false;
    return cutRoom.openFile();
  }
  if (pendingTemplate) return projectForm(pendingTemplate);
}
async function speechSettings() {
  if (S.mode !== "live") {
    return modal(
      "קריינות",
      "<p>ההדגמה משתמשת בצליל מקומי. בבחירת הפקה חיה תוכלו לבחור כאן מודל וקול מחשבון OpenRouter של הפלטפורמה.</p>",
    );
  }
  const result = await api("models?type=speech");
  if (!result.models.length)
    throw Error(result.error || "קטלוג הקריינות אינו זמין");
  const chosen =
    result.models.find((m) => m.id === S.speech?.model) || result.models[0];
  modal(
    "קריינות הארגון",
    `<form id="speechPrefs"><label>מודל קריינות<select id="speechModel">${result.models.map((m) => `<option value="${esc(m.id)}" ${m.id === chosen.id ? "selected" : ""}>${esc(m.name)}</option>`).join("")}</select></label><div id="speechVoices"></div><button type="submit" class="primary" disabled>שמירת הקול להפקות הבאות</button></form>`,
  );
  await loadVoices();
}
async function loadVoices() {
  const form = $("#speechPrefs");
  if (!form) return;
  const id = $("#speechModel").value;
  form.querySelector("button").disabled = true;
  $("#speechVoices").textContent = "טוען קולות…";
  const result = await api("models?type=speech&model=" + encodeURIComponent(id));
  if (form !== $("#speechPrefs") || id !== $("#speechModel").value) return;
  const model = result.models[0];
  if (!model) throw Error(result.error || "הקולות לא נטענו");
  const voice = S.speech?.model === id ? S.speech.voice : "";
  const voices = model.voices || [];
  $("#speechVoices").innerHTML = voices.length
    ? `<label>קול<select id="speechVoice">${voices.map((v) => `<option ${v === voice ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`
    : `<label>מזהה קול של המודל<input dir="ltr" required id="speechVoice" value="${esc(voice)}"></label>`;
  form.querySelector("button").disabled = false;
}
function revision() {
  delta = null;
  modal(
    "השוואת גרסת נוהל",
    `<p class="dim">המקור החדש מושווה לסצנות הקיימות. תוכלו לבחור אילו רכיבים לעדכן בגרסת עבודה חדשה.</p><label>קובץ חדש<input id="srcfile" type="file" accept=".pdf,.txt"></label><label>מקור חדש<textarea id="src" rows="6">${esc(P.source)}</textarea></label><small id="sourceName">נוהל מעודכן</small><div class="actions">${B("השוואת השינויים", "compare", "primary")}</div><div id="diff"></div>`,
  );
}
const reason = {
  script: "תסריט וקריינות · להתאים את המילים להנחיה",
  caption: "כתוביות · לעדכן את הטקסט שעל המסך",
  knowledge: "תרגול · לעדכן את התשובה המצופה",
  visual: "הפקת טייק חדש · אם השינוי נראה בתמונה",
};
async function compare() {
  let src = $("#src").value,
    n = $("#sourceName").textContent;
  let v = await api("project/" + P.id, {
    rev: P.rev,
    action: "compare",
    source: src,
  });
  delta = { source: src, name: n, diff: v.diff };
  $("#diff").innerHTML = v.diff.length
    ? v.diff
        .map(
          (d) =>
            `<div class="sceneCard" data-change="${d.key}"><label><input class="pickChange" type="checkbox" checked> ${{ edit: "החלפת הנחיה", move: "שינוי סדר", remove: "הסרת סצנה", add: "הוספת סצנה" }[d.kind]} · ${d.idx + 1}</label>${d.before ? `<p class="dim">קודם: ${esc(d.before)}</p>` : ""}${d.after ? `<p>חדש: ${esc(d.after)}</p>` : ""}${
              d.kind === "edit"
                ? Object.entries(reason)
                    .map(
                      ([k, n]) =>
                        `<label><input type="checkbox" data-field="${k}" ${k !== "visual" ? "checked" : ""}>${n}</label>`,
                    )
                    .join("")
                : "<small>השינוי משפיע על מבנה המסלול.</small>"
            }</div>`,
        )
        .join("") +
      `<div class="actions">${B("עדכון הבחירה", "apply", "primary")}${B("עדכון כל הרכיבים", "applyAll")}${B("ללא שינוי", "close")}</div>`
    : "<p class='ok'>לא נמצאו שינויים.</p>";
}
async function onSubmit(e) {
  e.preventDefault();
  let f = e.target;
  if (f.id === "speechPrefs") {
    await api("speech", {
      model: $("#speechModel").value,
      voice: $("#speechVoice").value.trim(),
    });
    S = await api("state");
    close();
    return toast("קול הקריינות נשמר");
  }
  if (f.id === "addSceneForm") {
    await op({ action: "addScene", text: $("#newSceneText").value });
    close();
    return toast("נוספה סצנה חדשה");
  }
  if (f.id === "questionForm") {
    return cutRoom.saveQuestionForm(f);
  }
  if (f.id === "branding") {
    let b = {
      name: $("#orgName").value,
      accent: $("#accent").value,
      logo: brandLogo,
    };
    if (S.user) await api("brand", b);
    else
      await api("register", {
        ...b,
        login: $("#loginName").value,
        password: $("#pw").value,
        newWorkspace: true,
      });
    S = await api("state");
    close();
    if (P) work();
    else home();
    afterLogin();
  }
  if (f.id === "signin") {
    await api("login", {
      login: $("#loginName").value,
      password: $("#pw").value,
    });
    if (
      !pendingTemplate &&
      !pendingFileOpen &&
      !location.hash.startsWith("#p/")
    ) {
      window.history.replaceState(null, "", location.pathname + location.search);
    }
    await route();
    close();
    afterLogin();
  }
  if (f.id === "newproject") {
    let p = await api("projects", {
      template: f.dataset.template,
      title: $("#title").value,
      activity: $("#activity")?.value,
      style: $("#projectStyle")?.value,
    });
    await goto("p/" + p.id);
  }
  if (f.id === "team") {
    await api("team", {
      login: $("#member").value,
      password: $("#memberPw").value,
    });
    close();
    toast("נוסף משתמש לארגון");
  }
}
async function action(b) {
  let a = b.dataset.do,
    id = b.dataset.id,
    card = b.closest("[data-scene]"),
    sid = card?.dataset.scene;
  switch (a) {
    case "home":
      return goto(S.user ? "projects" : "gallery");
    case "gallery":
    case "projects":
      pendingTemplate = null;
      return goto(a === "projects" ? "projects" : "gallery");
    case "newEdit":
      if (S.user) return cutRoom.openFile();
      pendingFileOpen = true;
      return S.needsSetup ? brandForm() : loginForm();
    case "close":
      pendingFileOpen = false;
      pendingTemplate = null;
      return close();
    case "login":
      return loginForm();
    case "register":
    case "brand":
      return brandForm(!!S.user);
    case "account":
      return modal(
        esc(S.brand.name),
        `<p class="dim">${esc(S.user.login)} · ${S.user.role === "admin" ? "מנהל/ת ארגון" : "מדריך/ה"}</p><div class="actions">${S.user.role === "admin" ? B("עריכת מיתוג", "brand") + B("הוספת מדריך", "team") + B("מודל וקול לקריינות", "speechSettings") : ""}${B("יציאה מהחשבון", "logout", "quiet")}</div>`,
      );
    case "speechSettings":
      return speechSettings();
    case "team":
      return modal(
        "הוספת מדריך לארגון",
        `<form id="team"><label>שם משתמש<input id="member" required></label><label>סיסמה<input id="memberPw" type="password" minlength="10" required></label><button class="primary">הוספה</button></form>`,
      );
    case "logout":
      await cutRoom.flush();
      cutRoom.leave();
      await api("logout", {});
      pendingTemplate = null;
      return goto("gallery");
    case "template":
      if (b.dataset.tidx !== undefined) {
        setActiveTemplate(Number(b.dataset.tidx), false);
      }
      return projectForm(id);
    case "tplPrev":
      return setActiveTemplate(lastTemplateIdx - 1, true);
    case "tplNext":
      return setActiveTemplate(lastTemplateIdx + 1, true);
    case "tplDot":
      return setActiveTemplate(Number(id), true);
    case "tplLaunch":
      return projectForm(id || S.templates[lastTemplateIdx]?.[0]);
    case "deckPrev":
      return pageTemplateStrip(1);
    case "deckNext":
      return pageTemplateStrip(-1);
    case "openProject":
      return goto("p/" + id);
    case "sample":
      $("#src").value = S.sample;
      $("#sourceName").textContent = "סדנת הדפס · מקור בדיוני";
      updateSourcePreview();
      return;
    case "source":
      return op({
        action: "source",
        text: $("#src").value,
        name: $("#sourceName").textContent,
      });
    case "addSceneOpen":
      return modal(
        "הוספת סצנה חדשה",
        `<form id="addSceneForm"><label for="newSceneText">טקסט הסצנה</label><textarea id="newSceneText" rows="4" required maxlength="2000" placeholder="תארו את שלב ההדרכה…"></textarea><div class="actions"><button class="primary" type="submit">הוספה</button>${B("ביטול", "close", "quiet")}</div></form>`,
      );
    case "approveAll":
      await op({ action: "approveAll" });
      return toast("כל הסצנות התואמות אושרו");
    case "deleteScene":
      return op({ action: "deleteScene", id: sid });
    case "moveSceneUp":
      return op({ action: "moveScene", id: sid, direction: "up" });
    case "moveSceneDown":
      return op({ action: "moveScene", id: sid, direction: "down" });
    case "sceneApprove":
    case "sceneSave": {
      let payload = {
        id: sid,
        action: "scene",
        selected: card.querySelector(".include").checked,
        script: card.querySelector(".scriptText").value,
        approved: a === "sceneApprove",
        override: card.querySelector(".override").checked,
      };
      let oldEdits = all("[data-scene]")
        .filter((n) => n !== card)
        .map((n) => [
          n.dataset.scene,
          n.querySelector("textarea").value,
          n.querySelector(".include").checked,
          n.querySelector(".override").checked,
        ]);
      await op(payload);
      for (let [id, text, inc, over] of oldEdits) {
        let n = $('[data-scene="' + id + '"]');
        if (!n) continue;
        n.querySelector("textarea").value = text;
        n.querySelector(".include").checked = inc;
        n.querySelector(".override").checked = over;
        updateWarning(n);
      }
      return;
    }
    case "scriptDone": {
      for (const n of all("[data-scene]")) {
        let s = P.scenes.find((s) => s.id === n.dataset.scene);
        if (
          n.querySelector("textarea").value !== s.script ||
          n.querySelector(".include").checked !== s.selected
        )
          throw Error("יש לשמור את השינויים בסצנה לפני המשך");
      }
      return op({ action: "approve" });
    }
    case "look":
      if (id !== look) clearBriefs();
      look = id;
      refImage = "";
      updateLookModels();
      all(".photoChoice").forEach((n) =>
        n.classList.toggle("selected", n.dataset.id === id),
      );
      all(".photoChoice").forEach((n) =>
        n.setAttribute("aria-pressed", String(n.dataset.id === id)),
      );
      $("#chosenLook").textContent = lookNames[id];
      updateVideoMockPreview();
      return;
    case "reloadModels":
      return loadProductionModels();
    case "previewBriefs":
      return previewBriefs();
    case "generate":
      return op({
        action: a,
        ...shotData(),
        reference: refImage,
        models: Object.fromEntries(
          all("[data-model]").map((n) => [n.dataset.model, n.value]),
        ),
        consent: $("#consent")?.checked,
      });
    case "configure":
      return op({ action: "configure" });
    case "regen":
      return op({ action: "regenerate", id: sid });
    case "choose":
      return op({ action: a, id: sid, take: id });
    case "chooseDefaults":
      await op({ action: "chooseDefaults" });
      return toast("נבחר טייק ברירת מחדל לכל הסצנות");
    case "assemble":
      return op({ action: a });
    case "resumeJob":
      return op({ action: "resumeJob" });
    case "dismissJob":
      return op({
        action: "dismissJob",
        confirmed: $("#verifiedMissing")?.checked === true,
      });
    case "filmTab":
      await cutRoom.flush();
      filmId = id;
      work();
      return rememberPosition();
    case "playhead":
      $("#noteTime").value = cutRoom.position().toFixed(2);
      return;
    case "comment":
      return op({
        action: a,
        id: filmId,
        time: Number($("#noteTime").value),
        text: $("#note").value,
      });
    case "uncomment":
      return op({ action: a, id: filmId, note: id });
    case "saveFilm":
      return cutRoom.publish();
    case "freeze":
      return op({ action: "freeze" });
    case "check":
      return op({ action: "preflight" });
    case "revision":
      return revision();
    case "compare":
      return compare();
    case "apply":
    case "applyAll": {
      if (!delta || $("#src").value !== delta.source)
        throw Error("יש להשוות שוב לאחר עריכת המקור");
      let picks = {};
      all("[data-change]").forEach((n) => {
        if (n.querySelector(".pickChange").checked || a === "applyAll") {
          let fields = [...n.querySelectorAll("[data-field]")];
          picks[n.dataset.change] = fields.length
            ? fields
                .filter((x) => x.checked || a === "applyAll")
                .map((x) => x.dataset.field)
            : ["script"];
        }
      });
      await op({
        action: "version",
        picks,
        source: delta.source,
        name: delta.name,
      });
      close();
      return;
    }
  }
}
function updateWarning(n) {
  const s = P.scenes.find((s) => s.id === n.dataset.scene);
  n.querySelector(".mismatch").hidden = similar(
    n.querySelector("textarea").value,
    s.source,
  );
  const edit = n.querySelector("textarea").value;
  const neg = (t) => /(^|\s)(אין|אסור|לא|לעולם)(\s|$)/u.test(t);
  const nums = (t) => (t.match(/\d+(?:[.,]\d+)?/g) || []).join(",");
  n.querySelector(".warningReason").textContent =
    neg(edit) !== neg(s.source)
      ? "זוהה שינוי במילת שלילה או איסור. ודאו שכיוון ההנחיה נשמר."
      : nums(edit) !== nums(s.source)
        ? "הערכים המספריים השתנו. בדקו כמות, מידה או מועד מול המקור."
        : "הנוסח שונה ועלול לסתור את ההנחיה. יש להשוות למקור לפני האישור.";
  if (n.querySelector("textarea").value !== s.script)
    n.querySelector(".status").textContent = "שינוי ממתין לשמירה";
}
function dataURL(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.onerror = () => reject(Error("קריאת הקובץ נכשלה"));
    r.readAsDataURL(file);
  });
}
async function change(e) {
  let id = e.target.id,
    f = e.target.files?.[0];
  if (id === "speechModel") return loadVoices();
  if (id === "bulkModel") {
    const val = e.target.value;
    if (!val) return;
    all("[data-model]").forEach((sel) => {
      if (![...sel.options].find((o) => o.value === val)?.disabled)
        sel.value = val;
    });
    if ($("#consent")) $("#consent").checked = false;
    updateLookModels();
    return toast("המודל הוחל על כל הסצנות");
  }
  if (!f) return;
  if (id === "srcfile") {
    if (f.size > 4 * 1024 * 1024) throw Error("קובץ המקור מוגבל ל־4 מ״ב");
    let d = await api("import", {
      name: f.name,
      data: (await dataURL(f)).split(",")[1],
    });
    $("#src").value = d.text;
    $("#sourceName").textContent = d.name;
    updateSourcePreview();
    return;
  }
  if (id !== "reference" && id !== "logo") return;
  if (f.size > 8 * 1024 * 1024) throw Error("התמונה מוגבלת ל־8 מ״ב");
  const img = await createImageBitmap(f);
  let c = document.createElement("canvas");
  let ratio = Math.min(1, 500 / Math.max(img.width, img.height));
  c.width = Math.max(1, Math.round(img.width * ratio));
  c.height = Math.max(1, Math.round(img.height * ratio));
  let ctx = c.getContext("2d");
  ctx.drawImage(img, 0, 0, c.width, c.height);
  img.close();
  let url = c.toDataURL("image/png");
  if (id === "reference") {
    clearBriefs();
    refImage = url;
    look = "upload";
    updateLookModels();
    all(".photoChoice").forEach((n) => n.setAttribute("aria-pressed", "false"));
    all(".photoChoice").forEach((n) => n.classList.remove("selected"));
    $("#chosenLook").innerHTML =
      `<img class="orgmini" alt="" src="${url}"> ייחוס אישי נבחר`;
    updateVideoMockPreview();
    return;
  }
  brandLogo = url;
  let pix = ctx.getImageData(0, 0, c.width, c.height).data,
    bins = new Map();
  for (let i = 0; i < pix.length; i += 4) {
    let rgb = [...pix.slice(i, i + 3)];
    if (pix[i + 3] < 160 || Math.max(...rgb) < 25 || Math.min(...rgb) > 236)
      continue;
    let k = rgb.map((v) => Math.min(255, Math.round(v / 24) * 24)).join(",");
    bins.set(k, (bins.get(k) || 0) + 1);
  }
  let dom = [...bins].sort((a, b) => b[1] - a[1])[0];
  if (dom) {
    $("#accent").value =
      "#" +
      dom[0]
        .split(",")
        .map((v) => Number(v).toString(16).padStart(2, "0"))
        .join("");
    $("#paletteHelp").textContent =
      "הצבע המוביל חולץ מהלוגו. אפשר לשנות אותו לפני האישור.";
  }
  previewBrand();
}

// Hover over thumbnail cards in the template strip to preview cleanly in the hero stage
let hoverGlideTimer = null;
document.addEventListener("pointerenter", (e) => {
  const card = e.target.closest?.(".tpl-strip .template[data-tidx]");
  if (!card) return;
  const targetIdx = Number(card.dataset.tidx);
  if (targetIdx === lastTemplateIdx) return;
  clearTimeout(hoverGlideTimer);
  hoverGlideTimer = setTimeout(() => {
    setActiveTemplate(targetIdx, false);
  }, 85);
}, true);

// Keyboard ArrowLeft / ArrowRight paging on the home template showcase (RTL-aware)
document.addEventListener("keydown", (e) => {
  if (P || tab !== "gallery" || $("#modal")?.open) return;
  if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "")) return;
  if (e.key === "ArrowLeft") {
    e.preventDefault();
    setActiveTemplate(lastTemplateIdx + 1, true);
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    setActiveTemplate(lastTemplateIdx - 1, true);
  }
});

document.addEventListener("click", (e) => {
  let b = e.target.closest("[data-do]");
  if (!b) return;
  b.disabled = true;
  Promise.resolve(action(b))
    .catch(error)
    .finally(() => (b.disabled = false));
});
document.addEventListener("submit", (e) => onSubmit(e).catch(error));
$("#modal").addEventListener("cancel", () => {
  pendingFileOpen = false;
  pendingTemplate = null;
});
document.addEventListener("input", (e) => {
  if (e.target.id === "src") updateSourcePreview();
  if (e.target.matches("[data-prompt]")) clearBriefs(e.target.dataset.prompt);
  if (e.target.matches("[data-variant]") && $("#consent"))
    $("#consent").checked = false;
  if (["accent", "orgName"].includes(e.target.id)) previewBrand();
  if (e.target.classList.contains("scriptText"))
    updateWarning(e.target.closest("[data-scene]"));
});
document.addEventListener("change", (e) => {
  if (e.target.matches("[data-model]")) {
    if ($("#consent")) $("#consent").checked = false;
    updateLookModels();
  }
  if (["projectStyle", "shootStyle"].includes(e.target.id)) {
    const val = e.target.value;
    $("#styleSpec").innerHTML = styleSpec(selectedStyle(val));
    if (e.target.id === "shootStyle") {
      clearBriefs();
      updateVideoMockPreview();
      previewBriefs().catch(error);
    }
  }
  change(e).catch(error);
});
window.addEventListener("hashchange", () => route().catch(error));
route().catch(error);
