/* Mateen web test client. Talks to the local backend (same origin). No external requests. */
"use strict";

const $ = (id) => document.getElementById(id);
const TASHKEEL = /[ؐ-ًؚ-ٰٟۖ-ۭـ]/g;
const DEFAULTS = { lang: "ar", theme: "light", vibrate: false, sound: false, autoreveal: false, strict: false,
  confirm: 2, debug: false, retain: false, tashkeel: true, size: 30 };

const S = {
  token: null, settings: { ...DEFAULTS }, lib: [], matn: null, sel: { a: null, b: null },
  ws: null, wsReady: false, session: null, words: [], states: {}, els: [], current: null,
  mic: { ctx: null, node: null, stream: null, on: false }, paused: false, speaking: false,
  pendingSound: false, finished: false,
};

// ------------------------------------------------------------------ storage helpers
function loadLocal() {
  try {
    const s = JSON.parse(localStorage.getItem("mateen.settings") || "{}");
    S.settings = { ...DEFAULTS, ...s };
    S.token = localStorage.getItem("mateen.token");
  } catch (e) { /* storage unavailable: keep defaults in memory */ }
}
function saveLocal() {
  try {
    localStorage.setItem("mateen.settings", JSON.stringify(S.settings));
    if (S.token) localStorage.setItem("mateen.token", S.token);
  } catch (e) { /* ignore */ }
}

// ------------------------------------------------------------------ i18n
function t(k) { const d = window.I18N[S.settings.lang] || window.I18N.ar; return d[k] ?? window.I18N.ar[k] ?? k; }
function applyLang() {
  const html = document.documentElement;
  html.lang = S.settings.lang; html.dir = S.settings.lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
}
function applyTheme() {
  document.documentElement.dataset.theme = S.settings.theme;
  document.documentElement.style.setProperty("--matn-size", S.settings.size + "px");
}

function toast(msg, ms = 2600) {
  const d = document.createElement("div");
  d.className = "toast"; d.textContent = msg; document.body.appendChild(d);
  setTimeout(() => d.remove(), ms);
}
function esc(s) { return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
function disp(d) { return S.settings.tashkeel ? d : d.replace(TASHKEEL, ""); }

// ------------------------------------------------------------------ API
async function api(path, opts = {}) {
  const r = await fetch(path, { ...opts, headers: { "content-type": "application/json", "x-mateen-token": S.token || "", ...(opts.headers || {}) } });
  if (r.status === 401) throw new Error(t("need_token"));
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
  return r.json();
}
async function ensureToken() {
  if (S.token) {
    try { await api("/api/info"); return true; } catch (e) { S.token = null; }
  }
  try {
    const r = await fetch("/api/bootstrap");
    if (r.ok) { S.token = (await r.json()).token; saveLocal(); return true; }
  } catch (e) { /* not loopback */ }
  return false;
}

async function pollInfo() {
  try {
    const info = await api("/api/info");
    $("conn-dot").className = "dot ok"; $("conn-text").textContent = t("connected");
    const st = info.engine.status;
    $("eng-dot").className = "dot " + (st === "ready" ? "ok" : st === "loading" || st === "not_loaded" ? "warn" : "err");
    $("eng-text").textContent = st === "ready" ? `${t("eng_ready")} · ${info.engine.model} (${info.engine.device || ""})`
      : st === "error" ? t("eng_error") : st === "disabled" ? t("eng_disabled") : t("eng_loading");
    $("s-info").textContent = JSON.stringify(info, null, 2);
  } catch (e) {
    $("conn-dot").className = "dot err"; $("conn-text").textContent = t("disconnected");
  }
}

// ------------------------------------------------------------------ navigation
function show(view) {
  document.querySelectorAll("main > section").forEach((s) => s.classList.toggle("hidden-el", s.id !== "view-" + view));
  document.querySelectorAll(".nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.view === view ? "page" : "false"));
  $("dock").classList.toggle("hidden-el", view !== "recite" || !S.current);
  $("selbar").classList.toggle("hidden-el", !(view === "library" && S.matn && S.sel.a !== null));
  if (view === "history") loadHistory(currentTab);
  if (view === "settings") pollInfo();
}

// ------------------------------------------------------------------ library
const BADGE = { partial: "verified_partial", "digital-source": "verified_digital", "user-provided": "verified_user" };
async function loadLibrary() {
  S.lib = await api("/api/library");
  const ul = $("lib-list"); ul.innerHTML = "";
  const order = [...S.lib].sort((a, b) => (b.id === "risala_jamia") - (a.id === "risala_jamia"));
  for (const m of order) {
    const li = document.createElement("li");
    li.innerHTML = `<button><span class="toc-title">${esc(m.title_ar)}</span>
      <span class="toc-meta">${esc(m.author_ar || "")}${m.subject_ar ? " — " + esc(m.subject_ar) : ""}</span>
      <span class="toc-side">${m.word_count} ${t("words")}<br><span class="badge ${esc(m.verification)}">${t(BADGE[m.verification] || "verified_user")}</span></span></button>`;
    li.querySelector("button").onclick = () => openText(m.id);
    ul.appendChild(li);
  }
}

async function openText(id) {
  S.matn = await api("/api/matn/" + encodeURIComponent(id));
  S.sel = { a: null, b: null };
  $("lib-index").classList.add("hidden-el"); $("text-detail").classList.remove("hidden-el");
  const m = S.matn;
  $("d-title").textContent = m.title_ar;
  $("d-meta").textContent = [m.author_ar, m.author_death_ah ? `ت ${m.author_death_ah}هـ` : null, m.subject_ar].filter(Boolean).join(" — ");
  const v = m.verification || {};
  $("d-badge").innerHTML = `<span class="badge ${esc(v.status)}">${t(BADGE[v.status] || "verified_user")}</span>`;
  $("d-notice").innerHTML = v.status === "partial" ? `<div class="notice">${esc(v.missing || "")}</div>` : "";
  const src = (m.sources || []).map((s) => `• ${esc(s.kind)}${s.edition ? " — " + esc(s.edition) : ""}${s.url ? ` — <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.url).slice(0, 70)}…</a>` : ""}${s.uri ? " — " + esc(s.uri) : ""}`).join("<br>");
  const vars = (m.variants || []).map((x) => `• ${x.word_ids.join(", ")}: ${x.readings.map((r) => `«${esc(r.text)}» (${esc(r.source)})`).join(" / ")}${x.note ? " — " + esc(x.note) : ""}`).join("<br>");
  const rights = m.rights ? `${esc(m.rights.text || "")} ${m.rights.digital_edition ? esc(m.rights.digital_edition.name) : ""}` : "";
  $("d-sources-box").innerHTML = `<b>${t("sources_btn")}</b><br>${src}<br><br>${rights}${vars ? "<br><br><b>Variants</b><br>" + vars : ""}${(m.source_issues || []).length ? "<br><br>" + m.source_issues.map(esc).join("<br>") : ""}`;
  renderReader();
  updateSelbar();
}

function renderReader() {
  const box = $("reader"); box.innerHTML = "";
  for (const ch of S.matn.chapters) {
    if (ch.title_ar) box.insertAdjacentHTML("beforeend", `<div class="chapter-title">${esc(ch.title_ar)}</div>`);
    for (const sec of ch.sections) {
      if (sec.title_ar) box.insertAdjacentHTML("beforeend", `<div class="section-title">${esc(sec.title_ar)}</div>`);
      for (const u of sec.units) box.appendChild(unitEl(u.type, u.words.map((w) => ({ i: w.i, id: w.id, d: w.d, h: w.h })), u.number));
    }
  }
  paintSelection();
}

function unitEl(type, words, number) {
  const div = document.createElement("div");
  div.className = "unit " + (type === "verse" ? "verse" : "para");
  if (type === "verse") {
    const halves = [document.createElement("div"), document.createElement("div")];
    for (const w of words) halves[w.h === 1 ? 1 : 0].append(wordEl(w), " ");
    div.append(...halves);
    if (number) div.insertAdjacentHTML("afterbegin", `<span class="num">${number}</span>`);
  } else {
    for (const w of words) div.append(wordEl(w), " ");
  }
  return div;
}
function wordEl(w) {
  const s = document.createElement("span");
  s.className = "w"; s.dataset.i = w.i; s.dataset.id = w.id; s.title = w.id; s.textContent = disp(w.d);
  return s;
}

$("reader").addEventListener("click", (e) => {
  const el = e.target.closest(".w"); if (!el) return;
  if ($("opt-memo").checked) { el.closest(".unit").classList.toggle("memo-hidden"); return; }
  const i = +el.dataset.i;
  if (S.sel.a === null || S.sel.b !== null) { S.sel = { a: i, b: null }; }
  else { S.sel.b = i; if (S.sel.b < S.sel.a) [S.sel.a, S.sel.b] = [S.sel.b, S.sel.a]; }
  paintSelection(); updateSelbar();
});
function paintSelection() {
  const { a, b } = S.sel;
  document.querySelectorAll("#reader .w").forEach((el) => {
    const i = +el.dataset.i;
    el.classList.toggle("sel", a !== null && b !== null && i > a && i < b);
    el.classList.toggle("sel-edge", i === a || i === b);
  });
}
function wordByIndex(i) { for (const ch of S.matn.chapters) for (const s of ch.sections) for (const u of s.units) for (const w of u.words) if (w.i === i) return w; return null; }
function updateSelbar() {
  const bar = $("selbar");
  if (!S.matn) { bar.classList.add("hidden-el"); return; }
  bar.classList.remove("hidden-el");
  const { a, b } = S.sel;
  if (a === null) { $("sel-range").textContent = t("pick_start"); $("sel-start").disabled = true; return; }
  const wa = wordByIndex(a);
  if (b === null) { $("sel-range").textContent = `${disp(wa.d)} … (${t("pick_end")})`; $("sel-start").disabled = false; return; }
  const wb = wordByIndex(b);
  $("sel-range").textContent = `${disp(wa.d)} … ${disp(wb.d)}  (${b - a + 1} ${t("words")})`;
  $("sel-start").disabled = false;
}
$("sel-clear").onclick = () => { S.sel = { a: null, b: null }; paintSelection(); updateSelbar(); };
$("sel-start").onclick = () => {
  const { a, b } = S.sel; if (a === null) return;
  const wa = wordByIndex(a), wb = wordByIndex(b === null ? a : b);
  startRecitation(S.matn.id, wa.id, wb.id, S.matn.title_ar);
};
$("back-lib").onclick = () => { S.matn = null; $("text-detail").classList.add("hidden-el"); $("lib-index").classList.remove("hidden-el"); $("selbar").classList.add("hidden-el"); };
$("opt-tashkeel").onchange = (e) => { S.settings.tashkeel = e.target.checked; saveLocal(); if (S.matn) renderReader(); if (S.words.length) renderLawh(); };
$("opt-size").oninput = (e) => { S.settings.size = +e.target.value; applyTheme(); saveLocal(); };
$("opt-memo").onchange = (e) => { if (!e.target.checked) document.querySelectorAll(".memo-hidden").forEach((u) => u.classList.remove("memo-hidden")); };
$("d-sources").onclick = () => $("d-sources-box").classList.toggle("hidden-el");

// ------------------------------------------------------------------ recitation
function wsUrl() { return (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws/recite?token=" + encodeURIComponent(S.token || ""); }

function startRecitation(textId, startId, endId, title) {
  S.current = { textId, startId, endId, title };
  S.finished = false; S.states = {}; S.words = [];
  $("recite-empty").classList.add("hidden-el"); $("recite-live").classList.remove("hidden-el");
  $("r-results").classList.add("hidden-el"); $("r-results").innerHTML = "";
  $("lawh").innerHTML = ""; $("r-title").textContent = title || "";
  $("r-sim-warning").classList.add("hidden-el");
  $("debug").classList.toggle("hidden-el", !S.settings.debug);
  show("recite");
  connectAndStart();
}

function connectAndStart() {
  if (S.ws && S.ws.readyState <= 1) { sendStart(); return; }
  const ws = new WebSocket(wsUrl());
  ws.binaryType = "arraybuffer";
  S.ws = ws;
  ws.onopen = () => sendStart();
  ws.onmessage = (ev) => onMessage(JSON.parse(ev.data));
  ws.onclose = (ev) => {
    S.wsReady = false;
    if (ev.code === 4401) { toast(t("need_token")); return; }
    if (S.current && !S.finished) {
      stopMic(); toast(t("reconnecting"));
      setTimeout(() => { if (S.current && !S.finished) connectAndStart(); }, 2000);
    }
  };
}
function sendStart() {
  const c = S.current;
  S.ws.send(JSON.stringify({
    type: "start", text_id: c.textId, start_word_id: c.startId, end_word_id: c.endId,
    sample_rate: 16000, allow_simulated: S.settings.debug,
    settings: { strict: S.settings.strict, confirm_words: S.settings.confirm, retain_audio: S.settings.retain, debug: S.settings.debug },
  }));
}
function send(obj) { if (S.ws && S.ws.readyState === 1) S.ws.send(JSON.stringify(obj)); }

function onMessage(m) {
  if (m.type === "ready") {
    S.session = m.session_id; S.wsReady = true; S.words = m.words; S.states = {};
    const first = m.words[0], last = m.words[m.words.length - 1];
    $("r-range").textContent = `${disp(first.d)} … ${disp(last.d)} · ${m.words.length} ${t("words")}`;
    renderLawh();
    if (m.engine.status !== "ready") {
      $("r-sim-warning").textContent = t("engine_not_ready") + m.engine.status + (S.settings.debug ? " — " + t("sim_title") : "");
      $("r-sim-warning").classList.remove("hidden-el");
    } else toast(t("start_mic"));
  } else if (m.type === "update") applyUpdate(m);
  else if (m.type === "status") {
    if (m.state === "restarted") { S.states = {}; renderLawh(); S.finished = false; $("r-results").classList.add("hidden-el"); }
  } else if (m.type === "results") showResults(m);
  else if (m.type === "error") {
    if (m.code === "engine_not_ready") toast(t("engine_not_ready") + m.message, 6000); else toast(m.message, 5000);
  }
}

function renderLawh() {
  const box = $("lawh"); box.innerHTML = ""; S.els = [];
  let i = 0;
  while (i < S.words.length) {
    const u = S.words[i].u, group = [];
    while (i < S.words.length && S.words[i].u === u) group.push(S.words[i++]);
    const isVerse = group.some((w) => w.h !== null && w.h !== undefined);
    const el = unitEl(isVerse ? "verse" : "para", group, null);
    el.querySelectorAll(".w").forEach((w) => { S.els[+w.dataset.i] = w; });
    box.appendChild(el);
  }
  S.els.forEach((el, k) => paintWord(S.states[k] || { i: k, s: "hidden" }));
}

function paintWord(w) {
  const el = S.els[w.i]; if (!el) return;
  const keepShow = el.classList.contains("show");
  el.className = `w st-${w.s}` + (w.p ? " prov" : "") + (keepShow || (S.settings.autoreveal && w.s === "incorrect") ? " show" : "");
}

function applyUpdate(m) {
  for (const w of m.words) { S.states[w.i] = w; paintWord(w); }
  document.querySelectorAll(".lawh .w.next").forEach((e) => e.classList.remove("next"));
  const nx = S.els[m.frontier + 1];
  if (nx && (!S.states[m.frontier + 1] || S.states[m.frontier + 1].s === "hidden")) nx.classList.add("next");
  $("r-progress").style.width = Math.round(m.progress * 100) + "%";
  const c = m.counts;
  $("m-c").textContent = c.correct + c.self_corrected; $("m-e").textContent = c.incorrect; $("m-u").textContent = c.uncertain;
  S.speaking = !!(m.vad && m.vad.speaking);
  $("b-mic").classList.toggle("speaking", S.speaking && S.mic.on && !S.paused);
  if (m.alerts && m.alerts.length) feedback();
  if (S.pendingSound && !S.speaking) { beep(); S.pendingSound = false; }
  if (m.hint) toast(t("hint_shown") + disp(m.hint.display), 3500);
  if (m.debug) renderDebug(m);
}

function feedback() {
  if (S.settings.vibrate && navigator.vibrate) navigator.vibrate(60);
  if (S.settings.sound) { if (S.speaking) S.pendingSound = true; else beep(); }
}
let beepCtx = null;
function beep() {
  try {
    beepCtx = beepCtx || new AudioContext();
    const o = beepCtx.createOscillator(), g = beepCtx.createGain();
    o.frequency.value = 520; g.gain.value = 0.0001;
    o.connect(g).connect(beepCtx.destination);
    const n = beepCtx.currentTime;
    g.gain.exponentialRampToValueAtTime(0.04, n + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, n + 0.25);
    o.start(n); o.stop(n + 0.3);
  } catch (e) { /* audio output unavailable */ }
}

// mistake popover
let pop = null;
$("lawh").addEventListener("click", (e) => {
  const el = e.target.closest(".w"); closePop();
  if (!el) return;
  const st = S.states[+el.dataset.i]; if (!st || !["incorrect", "uncertain", "self_corrected"].includes(st.s)) return;
  const w = S.words[+el.dataset.i];
  pop = document.createElement("div"); pop.className = "pop";
  const reason = st.err ? t(st.err) : st.unc ? t(st.unc) : t("self_corrected");
  pop.innerHTML = `<div class="small muted">${t("heard")}</div><div class="heard">${esc(st.heard || "—")}</div>
    <dl><dt>${t("type")}</dt><dd>${esc(reason)}</dd>${st.prob !== undefined ? `<dt>ASR</dt><dd>${Math.round(st.prob * 100)}%</dd>` : ""}
    ${el.classList.contains("show") ? `<dt>${t("expected")}</dt><dd>${esc(disp(w.d))}</dd>` : ""}</dl>
    <div class="row"><button class="btn" data-a="show">${t("show_word")}</button><button class="btn" data-a="close">${t("close")}</button></div>`;
  pop.querySelector('[data-a="show"]').onclick = () => { el.classList.add("show"); closePop(); };
  pop.querySelector('[data-a="close"]').onclick = closePop;
  document.body.appendChild(pop);
  const r = el.getBoundingClientRect();
  pop.style.top = window.scrollY + r.bottom + 8 + "px";
  pop.style.left = Math.max(8, Math.min(window.innerWidth - 330, r.left + r.width / 2 - 160)) + "px";
});
function closePop() { if (pop) { pop.remove(); pop = null; } }

// microphone
async function startMic() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    let ctx;
    try { ctx = new AudioContext({ sampleRate: 16000 }); } catch (e) { ctx = new AudioContext(); }
    await ctx.audioWorklet.addModule("/static/audio-worklet.js");
    const src = ctx.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(ctx, "mateen-capture");
    node.port.onmessage = (ev) => { if (S.ws && S.ws.readyState === 1 && S.wsReady && !S.paused && !S.finished) S.ws.send(ev.data); };
    src.connect(node);   // not connected to the speakers
    S.mic = { ctx, node, stream, on: true };
    $("b-mic").classList.add("live");
  } catch (e) {
    toast(t("mic_denied"), 6000);
  }
}
function stopMic() {
  const m = S.mic;
  if (m.stream) m.stream.getTracks().forEach((tr) => tr.stop());
  if (m.ctx) m.ctx.close();
  S.mic = { ctx: null, node: null, stream: null, on: false };
  $("b-mic").classList.remove("live", "speaking");
}
$("b-mic").onclick = async () => {
  if (!S.wsReady) return;
  if (!S.mic.on) { S.paused = false; await startMic(); toast(t("listening")); return; }
  if (!S.paused) { S.paused = true; send({ type: "pause" }); $("b-mic").classList.remove("live"); toast(t("paused")); }
  else { S.paused = false; send({ type: "resume" }); $("b-mic").classList.add("live"); toast(t("listening")); }
};
$("b-hint").onclick = () => send({ type: "hint" });
$("b-reveal").onclick = () => send({ type: "reveal" });
$("b-restart").onclick = () => { S.paused = false; send({ type: "restart" }); };
$("b-finish").onclick = () => send({ type: "stop" });
$("sim-send").onclick = () => { const v = $("sim-text").value.trim(); if (v) { send({ type: "debug_text", text: v }); $("sim-text").value = ""; } };

function renderDebug(m) {
  $("dbg-committed").textContent = m.asr.committed;
  $("dbg-partial").textContent = m.asr.partial;
  const d = m.debug, st = d.stream || {};
  $("dbg-stream").innerHTML = `${d.simulated_input ? `<span class="sim-warn">${t("sim_session")}</span> ` : ""}engine=${esc(d.engine.name)}/${esc(d.engine.model)} · buffer=${st.buffer_sec ?? "-"}s · infer=${st.infer_ms ?? "-"}ms · vad=${esc(st.vad || "-")} · silence=${st.trailing_silence ?? "-"}s · audio=${m.latency.audio_sec}s`;
  $("dbg-ops").innerHTML = "<tr><th>#</th><th>heard</th><th>op</th><th>ref</th></tr>" + d.ops.slice(-80).map((o) =>
    `<tr><td>${o.h}${o.c ? "" : "*"}</td><td>${esc(o.heard)}</td><td>${o.k}${o.q && o.q !== "exact" ? " (" + o.q + ")" : ""}${o.m !== null ? " (merge)" : ""}</td><td>${o.r !== null && S.words[o.r] ? esc(S.words[o.r].d) + (o.r2 !== null ? " + " + esc(S.words[o.r2].d) : "") : "—"}</td></tr>`).join("");
  $("dbg-events").textContent = m.events.map((e) => JSON.stringify(e)).join("\n");
}

function showResults(m) {
  S.finished = true; stopMic();
  const r = m.results;
  if (m.final) applyUpdate(m.final);
  document.querySelectorAll(".lawh .w.st-incorrect, .lawh .w.st-uncertain").forEach((e) => e.classList.add("show"));
  const pct = r.accuracy === null ? "—" : Math.round(r.accuracy * 100) + "%";
  const lo = r.accuracy_range ? Math.round(r.accuracy_range[0] * 100) : null, hi = r.accuracy_range ? Math.round(r.accuracy_range[1] * 100) : null;
  const range = lo !== null && lo !== hi ? ` (${lo}–${hi}%)` : "";
  const stat = (k, v) => `<div class="stat"><b>${v}</b><span>${t(k)}</span></div>`;
  const mistakes = r.mistakes.map((x) => `<tr><td class="ar">${esc(disp(x.expected))}</td><td class="ar">${esc(x.heard || "—")}</td><td>${t(x.state)} ${x.type ? "· " + esc(t(x.type)) : ""}</td></tr>`).join("");
  const el = $("r-results");
  el.innerHTML = `<h2>${t("results")}</h2>
    ${r.simulated_input ? `<div class="notice">${t("sim_session")}</div>` : ""}
    <div class="row" style="align-items:flex-end;gap:20px"><div class="score">${pct}</div><div class="muted small">${t("accuracy")}${range}<br>${t("acc_note")}</div></div>
    <div class="stats">${stat("attempted", r.words_attempted + " / " + r.words_total)}${stat("correct", r.correct)}${stat("self_corrected", r.self_corrected)}
    ${stat("substitutions", r.substitutions)}${stat("omissions", r.omissions)}${stat("insertions", r.insertions)}${stat("hints_used", r.hints_used)}
    ${stat("uncertain_events", r.uncertain_events)}${stat("repetitions", r.repetitions)}${stat("duration", r.duration_sec)}${stat("coverage", Math.round(r.coverage * 100) + "%")}</div>
    ${mistakes ? `<h3>${t("mistakes_list")}</h3><table class="list"><tr><th>${t("expected")}</th><th>${t("heard")}</th><th>${t("type")}</th></tr>${mistakes}</table>` : ""}
    <p class="muted small">${t("acc_note_long")}</p>
    <button class="btn primary" id="again">${t("again")}</button>`;
  el.classList.remove("hidden-el");
  $("again").onclick = () => { const c = S.current; startRecitation(c.textId, c.startId, c.endId, c.title); };
  el.scrollIntoView({ behavior: "smooth" });
}

// ------------------------------------------------------------------ history
let currentTab = "revision";
document.querySelectorAll(".tabs button").forEach((b) => b.onclick = () => {
  currentTab = b.dataset.tab;
  document.querySelectorAll(".tabs button").forEach((x) => x.setAttribute("aria-selected", x === b));
  loadHistory(currentTab);
});
function titleOf(id) { const m = S.lib.find((x) => x.id === id); return m ? m.title_ar : id; }
async function loadHistory(tab) {
  const body = $("hist-body"); body.innerHTML = "…";
  try {
    if (tab === "revision") {
      const rows = (await api("/api/revision")).filter((r) => r.preview);
      const due = rows.filter((r) => r.is_due);
      body.innerHTML = due.length ? `<table class="list"><tr><th>${t("text")}</th><th></th><th>${t("due")}</th><th></th></tr>${due.map((r, k) =>
        `<tr><td>${esc(r.title_ar)}</td><td class="ar">${esc(r.preview)}…</td><td class="small">${new Date(r.due * 1000).toLocaleString()}</td><td><button class="btn" data-k="${k}">${t("review_now")}</button></td></tr>`).join("")}</table>`
        : `<p class="muted">${t("no_due")}</p>`;
      body.querySelectorAll("button[data-k]").forEach((b) => b.onclick = () => { const r = due[+b.dataset.k]; startRecitation(r.text_id, r.start_word, r.end_word, r.title_ar); });
    } else if (tab === "sessions") {
      const rows = await api("/api/sessions");
      body.innerHTML = rows.length ? `<table class="list"><tr><th>${t("date")}</th><th>${t("text")}</th><th>${t("accuracy")}</th><th>${t("attempted")}</th><th></th></tr>${rows.map((s) =>
        `<tr><td class="small">${new Date(s.started * 1000).toLocaleString()}${s.simulated ? " ⚠" : ""}</td><td>${esc(titleOf(s.text_id))}</td><td>${s.results.accuracy === null ? "—" : Math.round(s.results.accuracy * 100) + "%"}</td><td>${s.results.words_attempted ?? ""}</td><td><button class="btn danger" data-del="${esc(s.id)}">${t("delete")}</button></td></tr>`).join("")}</table>` : `<p class="muted">${t("no_sessions")}</p>`;
      body.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => { await api("/api/sessions/" + b.dataset.del, { method: "DELETE" }); loadHistory("sessions"); });
    } else if (tab === "mistakes") {
      const rows = await api("/api/mistakes");
      body.innerHTML = rows.length ? `<table class="list"><tr><th>${t("date")}</th><th>${t("text")}</th><th>${t("expected")}</th><th>${t("heard")}</th><th>${t("type")}</th></tr>${rows.map((x) =>
        `<tr><td class="small">${new Date(x.ts * 1000).toLocaleDateString()}</td><td>${esc(titleOf(x.text_id))}</td><td class="ar">${esc(disp(x.expected))}</td><td class="ar">${esc(x.heard || "—")}</td><td>${t(x.state)} ${x.type ? "· " + esc(t(x.type)) : ""}</td></tr>`).join("")}</table>` : `<p class="muted">${t("no_mistakes")}</p>`;
    } else {
      const rows = await api("/api/progress");
      body.innerHTML = rows.length ? `<table class="list"><tr><th>${t("text")}</th><th>${t("sessions_n")}</th><th>${t("words_recited")}</th><th>${t("recent_acc")}</th></tr>${rows.map((p) =>
        `<tr><td>${esc(titleOf(p.text_id))}</td><td>${p.sessions}</td><td>${p.words_recited}</td><td>${p.recent_accuracy.map((a) => Math.round(a * 100) + "%").join(" · ")}</td></tr>`).join("")}</table>` : `<p class="muted">${t("no_sessions")}</p>`;
    }
  } catch (e) { body.innerHTML = `<p class="notice">${esc(e.message)}</p>`; }
}

// ------------------------------------------------------------------ import
let importDraft = null, importFormat = "text";
$("imp-file").onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  if (f.size > 2_000_000) { toast("> 2 MB"); return; }
  const txt = await f.text();
  importFormat = f.name.toLowerCase().endsWith(".json") ? "json" : "text";
  $("imp-text").value = txt;
  if (!$("imp-title").value) $("imp-title").value = f.name.replace(/\.(txt|json)$/i, "");
};
$("imp-text").oninput = () => { importFormat = $("imp-text").value.trim().startsWith("{") ? "json" : "text"; $("imp-confirm").disabled = true; };
$("imp-preview").onclick = async () => {
  try {
    const r = await api("/api/import/preview", { method: "POST", body: JSON.stringify({
      format: importFormat, content: $("imp-text").value, title: $("imp-title").value, author: $("imp-author").value || null, mode: $("imp-mode").value }) });
    importDraft = r.matn;
    const out = $("imp-out");
    out.innerHTML = `<p class="muted">${r.summary.word_count} ${t("words")} · ${r.summary.form}</p><div class="reader" id="imp-reader" style="font-size:24px"></div>`;
    const box = $("imp-reader");
    for (const ch of r.preview.chapters) {
      if (ch.title_ar) box.insertAdjacentHTML("beforeend", `<div class="chapter-title">${esc(ch.title_ar)}</div>`);
      for (const sec of ch.sections) {
        if (sec.title_ar) box.insertAdjacentHTML("beforeend", `<div class="section-title">${esc(sec.title_ar)}</div>`);
        for (const u of sec.units) box.appendChild(unitEl(u.type, u.words.map((w) => ({ i: w.i, id: w.id, d: w.d, h: w.h })), u.number));
      }
    }
    $("imp-confirm").disabled = false;
  } catch (e) { $("imp-out").innerHTML = `<p class="notice">${esc(e.message)}</p>`; }
};
$("imp-confirm").onclick = async () => {
  if (!importDraft) return;
  try {
    const r = await api("/api/import/confirm", { method: "POST", body: JSON.stringify({ matn: importDraft }) });
    toast(t("imported")); importDraft = null; $("imp-confirm").disabled = true;
    await loadLibrary(); show("library"); openText(r.id);
  } catch (e) { toast(e.message, 5000); }
};

// ------------------------------------------------------------------ settings
function bindSettings() {
  const s = S.settings;
  const map = { "s-lang": "lang", "s-theme": "theme" };
  for (const [id, k] of Object.entries(map)) { $(id).value = s[k]; $(id).onchange = (e) => { s[k] = e.target.value; saveLocal(); applyLang(); applyTheme(); }; }
  const checks = { "s-vibrate": "vibrate", "s-sound": "sound", "s-autoreveal": "autoreveal", "s-strict": "strict", "s-debug": "debug", "s-retain": "retain" };
  for (const [id, k] of Object.entries(checks)) { $(id).checked = !!s[k]; $(id).onchange = (e) => { s[k] = e.target.checked; saveLocal(); if (k === "debug") $("debug").classList.toggle("hidden-el", !s.debug); }; }
  $("s-confirm").value = s.confirm; $("s-confirm").onchange = (e) => { s.confirm = Math.max(0, Math.min(6, +e.target.value)); saveLocal(); };
  $("opt-tashkeel").checked = s.tashkeel; $("opt-size").value = s.size;
  $("s-token").value = S.token || "";
  $("s-save-token").onclick = async () => { S.token = $("s-token").value.trim(); saveLocal(); await init(); };
  $("s-delete").onclick = async () => { if (!confirm(t("confirm_delete"))) return; await api("/api/sessions", { method: "DELETE" }); toast(t("deleted")); };
}

document.querySelectorAll(".nav button").forEach((b) => b.onclick = () => show(b.dataset.view));

async function init() {
  const ok = await ensureToken();
  if (!ok) { toast(t("need_token"), 6000); show("settings"); return; }
  $("s-token").value = S.token;
  await pollInfo();
  await loadLibrary();
}

loadLocal(); applyLang(); applyTheme(); bindSettings();
init();
setInterval(pollInfo, 4000);
