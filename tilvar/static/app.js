"use strict";
var ICONS = {"search": "<circle cx=\"11\" cy=\"11\" r=\"7\"/><path d=\"M21 21l-4.3-4.3\"/>", "plus": "<path d=\"M12 5v14M5 12h14\"/>", "up": "<path d=\"M12 19V5M5 12l7-7 7 7\"/>", "sliders": "<path d=\"M4 6h9M19 6h1M4 12h3M13 12h7M4 18h11M21 18h-1\"/><circle cx=\"16\" cy=\"6\" r=\"2.2\"/><circle cx=\"10\" cy=\"12\" r=\"2.2\"/><circle cx=\"18\" cy=\"18\" r=\"2.2\"/>", "trash": "<path d=\"M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 002 2h6a2 2 0 002-2l1-12M9 7V4h6v3\"/>", "chev": "<path d=\"M9 6l6 6-6 6\"/>", "tool": "<path d=\"M14.7 6.3a1 1 0 000 1.4l1.6 1.6a1 1 0 001.4 0l3.77-3.77a6 6 0 01-7.94 7.94l-6.91 6.91a2.12 2.12 0 01-3-3l6.91-6.91a6 6 0 017.94-7.94l-3.76 3.76z\"/>", "check": "<path d=\"M5 12.5l4.5 4.5L19 7.5\"/>", "x": "<path d=\"M6 6l12 12M18 6L6 18\"/>", "link": "<path d=\"M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1\"/>", "panel": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"3\"/><path d=\"M15 4v16\"/>", "menu": "<path d=\"M4 7h16M4 12h16M4 17h16\"/>", "refresh": "<path d=\"M20 11a8 8 0 00-14.5-4M4 5v4h4M4 13a8 8 0 0014.5 4M20 19v-4h-4\"/>", "user": "<circle cx=\"12\" cy=\"8\" r=\"4\"/><path d=\"M4 21c0-4 4-6 8-6s8 2 8 6\"/>", "chat": "<path d=\"M21 12a8 8 0 01-11.6 7.1L4 20l1-4.6A8 8 0 1121 12z\"/>", "calc": "<rect x=\"5\" y=\"3\" width=\"14\" height=\"18\" rx=\"2\"/><path d=\"M8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01\"/>", "clock": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M12 7v5l3 2\"/>", "globe": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M3 12h18M12 3a14 14 0 010 18M12 3a14 14 0 000 18\"/>", "file": "<path d=\"M6 3h9l4 4v14H6z\"/><path d=\"M14 3v5h5M9 13h7M9 17h7\"/>", "book": "<path d=\"M5 4h11a3 3 0 013 3v13H8a3 3 0 01-3-3z\"/><path d=\"M5 17a3 3 0 013-3h11\"/>", "key": "<circle cx=\"8\" cy=\"15\" r=\"4\"/><path d=\"M11 12l9-9M16 7l3 3\"/>", "server": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"7\" rx=\"2\"/><rect x=\"3\" y=\"13\" width=\"18\" height=\"7\" rx=\"2\"/><path d=\"M7 7.5h.01M7 16.5h.01\"/>", "shield": "<path d=\"M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z\"/>", "cpu": "<rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/><path d=\"M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4\"/>", "alert": "<path d=\"M12 4l9 16H3z\"/><path d=\"M12 10v4M12 17h.01\"/>", "plug": "<path d=\"M9 2v6M15 2v6M6 8h12v4a6 6 0 01-12 0zM12 18v4\"/>", "info": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M12 11v5M12 8h.01\"/>", "stop": "<rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/>", "paperclip": "<path d=\"M21 11.5l-8.5 8.5a5 5 0 01-7-7L14 4.5a3.5 3.5 0 015 5L10.5 18a2 2 0 01-3-3L15 7.5\"/>", "image": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><circle cx=\"9\" cy=\"10\" r=\"1.5\"/><path d=\"M21 16l-5-5-9 9\"/>", "bulb": "<path d=\"M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0012 3z\"/>", "copy": "<rect x=\"9\" y=\"9\" width=\"11\" height=\"11\" rx=\"2\"/><path d=\"M5 15V6a2 2 0 012-2h9\"/>", "brain": "<path d=\"M9 4a3 3 0 00-3 3 3 3 0 00-2 5 3 3 0 002 5 3 3 0 003 3 2 2 0 002-2V6a2 2 0 00-2-2zM15 4a3 3 0 013 3 3 3 0 012 5 3 3 0 01-2 5 3 3 0 01-3 3 2 2 0 01-2-2V6a2 2 0 012-2z\"/>", "folder": "<path d=\"M3 6a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z\"/>", "branch": "<circle cx=\"6\" cy=\"5\" r=\"2\"/><circle cx=\"6\" cy=\"19\" r=\"2\"/><circle cx=\"18\" cy=\"8\" r=\"2\"/><path d=\"M6 7v10M18 10c0 4-6 3-12 7\"/>", "browser": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M3 9h18M7 6.5h.01M10 6.5h.01\"/>", "github": "<path d=\"M9 19c-4 1-4-2-6-2m12 4v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 00-1.3-3.2 4.2 4.2 0 00-.1-3.2s-1-.3-3.3 1.2a11.5 11.5 0 00-6 0C6.9 3.7 5.9 4 5.9 4a4.2 4.2 0 00-.1 3.2A4.6 4.6 0 004.5 10.4c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21\"/>", "summary": "<path d=\"M4 6h16M4 12h10M4 18h6\"/>", "bolt": "<path d=\"M13 2L4 14h7l-1 8 9-12h-7z\"/>", "eye": "<path d=\"M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>", "timer": "<circle cx=\"12\" cy=\"13\" r=\"8\"/><path d=\"M12 9v4l2.5 2M9 2h6\"/>", "arrowUp": "<path d=\"M12 19V5M6 11l6-6 6 6\"/>", "arrowDown": "<path d=\"M12 5v14M6 13l6 6 6-6\"/>", "download": "<path d=\"M12 3v12M7 10l5 5 5-5M4 21h16\"/>", "layers": "<path d=\"M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5\"/>", "keyboard": "<rect x=\"2\" y=\"6\" width=\"20\" height=\"12\" rx=\"2\"/><path d=\"M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10\"/>", "database": "<ellipse cx=\"12\" cy=\"6\" rx=\"8\" ry=\"3\"/><path d=\"M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6\"/>", "table": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M3 10h18M3 15h18M9 4v16\"/>", "lock": "<rect x=\"5\" y=\"11\" width=\"14\" height=\"10\" rx=\"2\"/><path d=\"M8 11V7a4 4 0 0 1 8 0v4\"/>", "undo": "<path d=\"M9 14L4 9l5-5\"/><path d=\"M4 9h10a6 6 0 0 1 0 12h-3\"/>", "terminal": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M7 9l3 3-3 3M12 15h5\"/>"};

var BT = String.fromCharCode(96);
var $ = function (s) { return document.querySelector(s); };
var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
var state = { conv: null, busy: false, abort: null, settings: null, app: { name: document.title, tagline: "" }, convs: [], history: false, divided: false,
  models: null, att: { files: [], images: [] }, think: null, numCtx: null, model: "", runId: null, stats: null, convData: null };
var MAX_TEXT = 200 * 1024, MAX_ATT = 10, IMG_MAX_SIDE = 1568, IMG_KEEP_BYTES = 1500 * 1024;

function ico(name, cls) {
  return '<svg class="' + (cls || "ico") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || ICONS.plug) + "</svg>";
}
function toolIco(name) {
  var m = { calculator: "calc", datetime: "clock", web_search: "globe", url_reader: "file", personal_notes: "book" };
  if (m[name]) return m[name];
  return name.indexOf("__") > 0 ? "plug" : "tool";
}
async function api(path, opts) {
  opts = opts || {};
  var h = Object.assign({ "Content-Type": "application/json", "X-Tilvar-UI": "1" }, opts.headers || {});
  var r = await fetch("/ui/api" + path, Object.assign({}, opts, { headers: h }));
  if (!r.ok) { var m = "Hata " + r.status; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
  return r.json();
}
function toast(t) { var el = $("#toast"); el.textContent = t; el.classList.remove("hidden"); clearTimeout(toast.t); toast.t = setTimeout(function () { el.classList.add("hidden"); }, 4000); }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
function domain(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return u; } }
function prettyJson(s) { try { return JSON.stringify(JSON.parse(s), null, 2); } catch (e) { return s; } }
function fmtK(n) { n = +n || 0; if (n >= 1024 && n % 1024 === 0) return (n / 1024) + "K"; return n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(".", ",") + "k" : String(n); }
function fmtSize(b) { return b < 1024 ? b + " B" : b < 1048576 ? (b / 1024).toFixed(1).replace(".", ",") + " KB" : (b / 1048576).toFixed(1).replace(".", ",") + " MB"; }
function modelId() { return state.model || (state.models && state.models.default) || ""; }
function curModel() { var id = modelId(); return ((state.models && state.models.models) || []).filter(function (m) { return m.id === id; })[0] || null; }
function fmtN(n, d) { return Number(n).toLocaleString("tr-TR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
function cleanName(id) { return String(id || "").replace(/:latest$/, "").replace(/ \(ollama\)$/, ""); }
function anyPopOpen() { return $$(".popover:not(.hidden)").length > 0 || !$("#palette").classList.contains("hidden") || !$("#mcpModal").classList.contains("hidden"); }

// ---------- markdown: marked (GFM) + DOMPurify, local vendor files, no CDN ----------
// Small models often put blank lines between table rows; join them into one table before rendering.
function normalizeMd(src) {
  var lines = String(src || "").split("\n"), out = [], fence = false;
  var isRow = function (l) { return /^\s*\|.*\|\s*$/.test(l); };
  for (var i = 0; i < lines.length; i++) {
    var l = lines[i];
    if (l.trim().indexOf(BT + BT + BT) === 0) fence = !fence;
    if (!fence && l.trim() === "") {
      var j = i; while (j < lines.length && lines[j].trim() === "") j++;
      var k = out.length - 1; while (k >= 0 && out[k].trim() === "") k--;
      if (k >= 0 && isRow(out[k]) && j < lines.length && isRow(lines[j])) { i = j - 1; continue; }
    }
    if (!fence && isRow(l) && out.length && out[out.length - 1].trim() !== "" && !isRow(out[out.length - 1])) out.push("");
    out.push(l);
  }
  return out.join("\n");
}
if (window.DOMPurify) {
  DOMPurify.addHook("afterSanitizeAttributes", function (n) {
    if (n.tagName === "A" && n.getAttribute("href")) { n.setAttribute("target", "_blank"); n.setAttribute("rel", "noopener noreferrer"); }
  });
}
function renderHtml(src) {
  if (!window.marked || !window.DOMPurify) return "<p>" + esc(src).replace(/\n/g, "<br>") + "</p>";
  var html = window.marked.parse(normalizeMd(String(src || "").replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{1F000}-\u{1F2FF}\u{FE0F}\u{200D}]/gu, "")), { gfm: true, breaks: false });
  return DOMPurify.sanitize(html, { USE_PROFILES: { html: true }, FORBID_TAGS: ["style", "form", "input", "button", "textarea", "select"], ADD_ATTR: ["target", "rel"] });
}
// Pictures in answers: proxied through /ui/api/img (local only), lazy, grouped into a gallery, lightbox on click.
function mdImages(root) {
  var imgs = Array.prototype.slice.call(root.querySelectorAll("img")).filter(function (im) { return !im.closest("pre, .codebox, figure"); });
  if (!imgs.length) return;
  imgs.forEach(function (im) {
    var src = im.getAttribute("src") || "", alt = im.getAttribute("alt") || "";
    if (!/^https?:\/\//i.test(src)) {
      // never hide an image the model wrote: show the fallback box with the original link
      var fb0 = document.createElement("a"); fb0.className = "md-broken"; fb0.href = src || "#"; fb0.target = "_blank"; fb0.rel = "noopener noreferrer";
      fb0.innerHTML = ico("image") + "<span>Görsel yüklenemedi</span><small>" + esc(src) + "</small>";
      im.replaceWith(fb0); return;
    }
    var a = im.parentNode && im.parentNode.tagName === "A" ? im.parentNode : null, page = a ? a.getAttribute("href") : src;
    var fig = document.createElement("figure"); fig.className = "md-fig";
    var n = document.createElement("img");
    n.className = "md-im"; n.setAttribute("src", "/ui/api/img?u=" + encodeURIComponent(src)); n.setAttribute("data-orig", src);
    n.setAttribute("alt", alt); n.setAttribute("loading", "lazy"); n.setAttribute("decoding", "async"); n.setAttribute("referrerpolicy", "no-referrer");
    fig.appendChild(n);
    var cap = document.createElement("figcaption");
    var dom = domain(page), label = alt && alt.trim() ? alt.trim() : dom;
    cap.innerHTML = '<a href="' + esc(page) + '" target="_blank" rel="noopener noreferrer" title="' + esc(label === dom ? dom : label + " · " + dom) + '">' + esc(label) + '<small>' + esc(label === dom ? "" : " · " + dom) + "</small></a>";
    fig.appendChild(cap);
    (a || im).replaceWith(fig);
  });
  // a paragraph holding only pictures becomes a gallery; neighbouring galleries are merged
  Array.prototype.slice.call(root.querySelectorAll("p")).forEach(function (p) {
    var figs = p.querySelectorAll("figure.md-fig"); if (!figs.length) return;
    var rest = p.cloneNode(true); rest.querySelectorAll("figure, br").forEach(function (x) { x.remove(); });
    var g = document.createElement("div"); g.className = "md-gallery";
    if (rest.textContent.trim()) { p.after(g); } else { p.replaceWith(g); }
    figs.forEach(function (f) { g.appendChild(f); });
  });
  Array.prototype.slice.call(root.querySelectorAll(".md-gallery")).forEach(function (g) {
    var prev = g.previousElementSibling;
    if (prev && prev.classList.contains("md-gallery")) { while (g.firstChild) prev.appendChild(g.firstChild); g.remove(); }
  });
  // figures left inside list items / other containers become block galleries too
  Array.prototype.slice.call(root.querySelectorAll("figure.md-fig")).forEach(function (f) {
    if (f.parentNode && f.parentNode.classList.contains("md-gallery")) return;
    var g = document.createElement("div"); g.className = "md-gallery";
    var prev = f.previousElementSibling;
    if (prev && prev.classList.contains("md-gallery")) { prev.appendChild(f); return; }
    f.replaceWith(g); g.appendChild(f);
  });
  Array.prototype.slice.call(root.querySelectorAll(".md-gallery")).forEach(function (g) {
    var prev = g.previousElementSibling;
    if (prev && prev.classList.contains("md-gallery")) { while (g.firstChild) prev.appendChild(g.firstChild); g.remove(); }
  });
  root.querySelectorAll(".md-gallery").forEach(function (g) { g.classList.toggle("single", g.children.length === 1); g.dataset.n = Math.min(g.children.length, 3); });
  root.querySelectorAll("img.md-im").forEach(function (im) { im.addEventListener("error", function () { imgFallback(im); }); if (im.complete && im.naturalWidth === 0 && im.getAttribute("src")) imgFallback(im); });
}
function imgFallback(im) {
  var fig = im.closest("figure"); if (!fig || fig.classList.contains("broken")) return;
  fig.classList.add("broken");
  var orig = im.getAttribute("data-orig") || "";
  var fb = document.createElement("a"); fb.className = "md-broken"; fb.href = orig; fb.target = "_blank"; fb.rel = "noopener noreferrer";
  fb.innerHTML = ico("image") + "<span>Görsel yüklenemedi</span><small>" + esc(domain(orig)) + "</small>";
  im.replaceWith(fb);
}
document.addEventListener("error", function (e) {
  var im = e.target; if (!im || im.tagName !== "IMG" || !im.classList.contains("md-im")) return;
  imgFallback(im);
}, true);
function enhance(root) {
  mdImages(root);
  Array.prototype.slice.call(root.querySelectorAll("table")).forEach(function (t) {
    var w = document.createElement("div"); w.className = "table-wrap"; t.replaceWith(w); w.appendChild(t);
  });
  Array.prototype.slice.call(root.querySelectorAll("pre")).forEach(function (pre) {
    var code = pre.querySelector("code"), cls = code ? (code.className || "") : "", m = cls.match(/language-([\w+#-]+)/);
    var box = document.createElement("div"); box.className = "codebox";
    var txt = (code ? code.textContent : pre.textContent).replace(/\n$/, ""), lines = txt ? txt.split("\n").length : 0;
    box.innerHTML = '<div class="code-head"><span class="code-lang">' + esc(m ? m[1] : "kod") + '</span><span class="code-lines">' + lines + ' satır</span>' +
      '<button type="button" class="copy-btn" aria-label="Kodu kopyala">' + ico("copy") + "<b>Kopyala</b></button></div>";
    pre.replaceWith(box); box.appendChild(pre);
    box.dataset.lines = lines;
  });
}
var CODE_COLLAPSE_LINES = 25;
// Collapse long code blocks (> ~25 lines) once the message is finished; never while streaming.
function collapseCodeBlocks(root) {
  if (!root) return;
  root.querySelectorAll(".codebox").forEach(function (box) {
    var n = +box.dataset.lines || 0;
    if (n <= CODE_COLLAPSE_LINES || box.querySelector(".code-more")) return;
    box.classList.add("collapsed");
    var b = document.createElement("button");
    b.type = "button"; b.className = "code-more"; b.setAttribute("aria-expanded", "false");
    b.innerHTML = ico("arrowDown") + "<span>Tamamını göster (" + n + " satır)</span>";
    box.appendChild(b);
  });
}
function patchChildren(el, tmp) {
  var b = tmp.children, i;
  for (i = 0; i < b.length; i++) {
    if (i < el.children.length) { if (el.children[i].outerHTML !== b[i].outerHTML) el.children[i].replaceWith(b[i].cloneNode(true)); }
    else el.appendChild(b[i].cloneNode(true));
  }
  while (el.children.length > b.length) el.lastElementChild.remove();
}
function setMd(el, src) { var tmp = document.createElement("div"); tmp.innerHTML = renderHtml(src); enhance(tmp); patchChildren(el, tmp); }
var pendingRender = new WeakMap();
function scheduleMd(el, getText) {
  if (pendingRender.get(el)) return;
  pendingRender.set(el, requestAnimationFrame(function () { pendingRender.delete(el); setMd(el, getText()); scrollDown(); }));
}
document.addEventListener("click", function (e) {
  var more = e.target.closest(".code-more");
  if (more) {
    var bx = more.closest(".codebox"), open;
    keepAnchor(more, function () {
      open = bx.classList.toggle("collapsed") === false;
      more.setAttribute("aria-expanded", String(open));
      more.innerHTML = open ? ico("arrowUp") + "<span>Daralt</span>" : ico("arrowDown") + "<span>Tamamını göster (" + (+bx.dataset.lines || 0) + " satır)</span>";
    });
    return;
  }
  var b = e.target.closest(".copy-btn"); if (!b) return;
  var code = b.closest(".codebox").querySelector("code"), txt = code ? code.textContent : "";
  var done = function () {
    var l = b.querySelector("b"), ic = b.querySelector("svg");
    l.textContent = "Kopyalandı"; if (ic) ic.outerHTML = ico("check"); b.classList.add("done");
    clearTimeout(b._t);
    b._t = setTimeout(function () { b.querySelector("b").textContent = "Kopyala"; var i2 = b.querySelector("svg"); if (i2) i2.outerHTML = ico("copy"); b.classList.remove("done"); }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, done);
  else { var ta = document.createElement("textarea"); ta.value = txt; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); } catch (x) {} ta.remove(); done(); }
});

// ---------- branding ----------
function applyApp(a) { state.app = a; document.title = a.name; $("#infoName").textContent = a.name; $("#infoTagline").textContent = a.tagline || ""; }

// ---------- messages ----------
var SUGGESTIONS = [
  { icon: "calc", t: "Hesap yap", d: "(17+3)*4 hesapla" },
  { icon: "clock", t: "Tarih ve saat", d: "Bugün günlerden ne, saat kaç?" },
  { icon: "globe", t: "Webde ara", d: "internette ara: Türkiye'nin başkenti neresi" },
  { icon: "file", t: "Sayfa oku", d: "Şu sayfayı özetle: https://example.com" }
];
function col() { var c = $("#messages .col"); if (!c) { $("#messages").innerHTML = '<div class="col"></div>'; c = $("#messages .col"); } return c; }
function showEmpty() {
  state.history = false; state.divided = false;
  var tv = tilvarInfo(), tvHtml = (tv && (!tv.installed || tv.installing || tv.runtime_needed)) ? '<div class="empty-tv">' + tilvarCardHtml(true) + "</div>" : "";
  var epSt = (state.models && state.models.endpoint_status) || {};
  var ollDown = epSt.ollama && epSt.ollama !== "ok" && !((state.models && state.models.models) || []).length;
  var ollHint = ollDown ? '<p class="muted" style="font-size:13px">Ollama çalışmıyor. Ollama modellerini kullanmak için Ollama\'yı başlatın veya yukarıdan Tilvar\'ı tek tıkla indirin.</p>' : "";
  $("#messages").innerHTML = '<div class="empty"><img class="empty-logo" src="/static/cayadev-logo.svg" alt="CaYaDev"><h1>' + esc(state.app.name) + "</h1><p>" + esc(state.app.tagline || "") + "</p><p>" +
    'Genel sorular, yazı, kod ve dosya analizi için yardımcı olur; web araması, sayfa okuma, hesaplama ve tarih-saat araçlarını sunucuda kendisi çalıştırır.</p>' + tvHtml + ollHint + '<div class="suggest">' +
    SUGGESTIONS.map(function (s, i) { return '<button class="sg" data-i="' + i + '">' + ico(s.icon) + "<div><b>" + esc(s.t) + "</b><span>" + esc(s.d) + "</span></div></button>"; }).join("") + "</div></div>";
  $(".sg").forEach(function (b) { b.onclick = function () { send(SUGGESTIONS[+b.dataset.i].d); }; });
  wireTilvarCard($("#messages"));
}
// ---------- stick-to-bottom scrolling ----------
// follow is disabled by real user intent (wheel up, touch drag, keys, scrollbar drag) and
// re-enabled when the user reaches the bottom again or presses the "en alta in" button.
var scrollState = { follow: true, raf: 0, fresh: false, lastTop: 0, touchY: null, dragging: false };
function distBottom() { var m = $("#messages"); return m.scrollHeight - m.scrollTop - m.clientHeight; }
function nearBottom() { return distBottom() < 80; }
function updateJump() {
  var btn = $("#jumpBtn"); if (!btn) return;
  var show = distBottom() > 80;
  btn.classList.toggle("hidden", !show);
  btn.classList.toggle("fresh", show && scrollState.fresh && !!state.abort);
  if (!show) scrollState.fresh = false;
}
function doScrollBottom() {
  var m = $("#messages");
  m.scrollTop = m.scrollHeight; scrollState.lastTop = m.scrollTop; updateJump();
}
function scrollDown(force) {
  if (force) scrollState.follow = true;
  if (!scrollState.follow) { if (state.abort) scrollState.fresh = true; updateJump(); return; }
  if (scrollState.raf) return;
  scrollState.raf = requestAnimationFrame(function () { scrollState.raf = 0; if (scrollState.follow) doScrollBottom(); });
}
function userScrollUp() { if (scrollState.follow && !nearBottom() || true) { scrollState.follow = false; updateJump(); } }
function initScrollFollow() {
  var m = $("#messages");
  m.addEventListener("wheel", function (e) { if (e.deltaY < 0) { scrollState.follow = false; } }, { passive: true });
  m.addEventListener("touchstart", function (e) { scrollState.touchY = e.touches[0].clientY; }, { passive: true });
  m.addEventListener("touchmove", function (e) { var y = e.touches[0].clientY; if (scrollState.touchY != null && y > scrollState.touchY + 2) scrollState.follow = false; scrollState.touchY = y; }, { passive: true });
  m.addEventListener("keydown", function (e) { if (["ArrowUp", "PageUp", "Home"].indexOf(e.key) >= 0) scrollState.follow = false; });
  // scrollbar drag: pointer down on the scrollbar gutter
  m.addEventListener("pointerdown", function (e) { if (e.offsetX >= m.clientWidth) scrollState.dragging = true; });
  window.addEventListener("pointerup", function () { scrollState.dragging = false; });
  m.addEventListener("scroll", function () {
    var top = m.scrollTop, up = top < scrollState.lastTop - 1;
    scrollState.lastTop = top;
    if (scrollState.dragging && up) scrollState.follow = false;
    if (nearBottom() && !scrollState.follow && !up) scrollState.follow = true;  // reached the bottom manually (moving down)
    if (nearBottom() && up === false && distBottom() < 4) scrollState.follow = true;
    updateJump();
  }, { passive: true });
  var btn = $("#jumpBtn");
  if (btn) btn.onclick = function () {
    scrollState.follow = true; scrollState.fresh = false;
    $("#messages").scrollTo({ top: $("#messages").scrollHeight, behavior: "smooth" });
    setTimeout(updateJump, 400);
  };
}
// Keep an element visually fixed while a toggle changes layout above/below it.
function keepAnchor(node, fn) {
  var m = $("#messages"), before = node.getBoundingClientRect().top, follow = scrollState.follow;
  fn();
  var after = node.getBoundingClientRect().top;
  if (Math.abs(after - before) > 0.5) m.scrollTop += after - before;
  scrollState.lastTop = m.scrollTop;
  scrollState.follow = follow && nearBottom();
  updateJump();
}
// ---------- interleaved timeline: [step text] [tool cards] [step text] ... [final text] ----------
function curTools(el) { var all = el.querySelectorAll(".stack > .tools"); return all[all.length - 1]; }
function answerText(el) {
  var parts = [];
  el.querySelectorAll(".stack .bubble").forEach(function (b) { var t = b._raw != null ? b._raw : b.innerText; if (t && t.trim()) parts.push(t.trim()); });
  return parts.join("\n\n");
}
function sealStep(el, bubble, acc) {
  // keep the text written before a tool call in place, then open a new tool group + text bubble after it
  var stack = el.querySelector(".stack"), extra = stack.querySelector(".extra");
  bubble.classList.remove("cursor");
  if ((acc || "").trim()) { bubble._raw = acc; bubble.classList.add("step-text"); }
  else if (!bubble.textContent.trim()) bubble.remove();
  var tg = document.createElement("div"); tg.className = "tools";
  var nb = document.createElement("div"); nb.className = "bubble";
  stack.insertBefore(tg, extra); stack.insertBefore(nb, extra);
  return nb;
}
function addMsg(role) {
  var empty = $("#messages .empty"); if (empty) empty.remove();
  var el = document.createElement("div"); el.className = "msg " + role;
  var _bb = (typeof bm !== "undefined" && bm.mode === "bots" && bm.sel) ? botById(bm.sel) : null;
  if (role === "assistant") el.innerHTML = _bb ? botAv(_bb, "md avatar") : '<img class="avatar md" src="/static/cayadev-mark.svg" alt="">';
  el.insertAdjacentHTML("beforeend", '<div class="stack"><div class="tools"></div><div class="bubble"></div><div class="extra"></div><div class="foot"></div></div>');
  col().appendChild(el); scrollDown(true); return el;
}
function addDivider(text) { var d = document.createElement("div"); d.className = "divider"; d.textContent = text; col().appendChild(d); }
function addSummaryMarker(text, before) {
  var d = document.createElement("details"); d.className = "summary-marker";
  d.innerHTML = "<summary>" + ico("summary") + "<span>Önceki konuşma özetlendi</span>" + ico("chev", "ico chev") + '</summary><div class="summary-body"></div>';
  d.querySelector(".summary-body").textContent = text;
  if (before) before.parentNode.insertBefore(d, before); else col().appendChild(d);
  return d;
}
function setWorking(el, text) {
  var ex = el.querySelector(".extra"), w = ex.querySelector(".working");
  if (!text) { if (w) w.remove(); return; }
  if (!w) { ex.insertAdjacentHTML("afterbegin", '<div class="working"><span class="spin"></span><span class="wtxt"></span></div>'); w = ex.querySelector(".working"); }
  w.querySelector(".wtxt").textContent = text;
}
function fmtBytes(n) { n = n || 0; if (n < 1024) return n + " B"; var kb = n / 1024; if (kb < 1024) return kb.toFixed(1).replace(".", ",") + " KB"; return (kb / 1024).toFixed(1).replace(".", ",") + " MB"; }
function toolPrep(el, ev) {
  var box = curTools(el); if (!box) return;
  var d = box.querySelector('.tool.prep[data-idx="' + ev.index + '"]');
  if (!d) {
    d = document.createElement("details"); d.className = "tool prep"; d.dataset.idx = ev.index;
    d.innerHTML = '<summary><span class="t-ico">' + ico(toolIco(ev.name)) + '</span><span class="t-name">' + esc(ev.name || "araç") + '</span><span class="badge">Hazırlanıyor</span>' +
      '<span class="t-state"><span class="spin"></span><span class="t-prog"></span></span>' + ico("chev", "ico chev") + "</summary>" +
      '<div class="tool-body"><h4>Yazılıyor</h4><pre class="t-preview"></pre></div>';
    box.appendChild(d);
  }
  if (ev.name) d.querySelector(".t-name").textContent = ev.name;
  var size = fmtBytes(ev.bytes) + (ev.lines > 1 ? " · " + ev.lines + " satır" : "") + " yazılıyor";
  d.querySelector(".t-prog").textContent = size;
  if (ev.preview) { var pre = d.querySelector(".t-preview"); pre.textContent = ev.preview; d.open = true; }
  setWorking(el, (ev.name || "araç") + " · " + fmtBytes(ev.bytes) + " yazılıyor");
}
function clearPrep(el) { if (el) el.querySelectorAll(".tool.prep").forEach(function (d) { d.remove(); }); }
function modelWorking(el, secs) { setWorking(el, "Model çalışıyor… " + (secs || 0) + " sn"); }
function toolBox(el, ev) {
  var d = document.createElement("details"); d.className = "tool"; d.dataset.id = ev.id;
  var client = ev.executor === "client";
  d.innerHTML = '<summary><span class="t-ico">' + ico(toolIco(ev.name)) + '</span><span class="t-name">' + esc(ev.name) + '</span><span class="badge">' + (client ? "istemci aracı" : "sunucu aracı") + "</span>" +
    '<span class="t-state">' + (client ? ico("info") + "İstemciye döndü" : '<span class="spin"></span>Çalışıyor') + "</span>" + ico("chev", "ico chev") + "</summary>" +
    '<div class="tool-body"><h4>Girdi</h4><pre>' + esc(prettyJson(ev.arguments)) + '</pre><h4>Sonuç</h4><pre class="result">' + (client ? "Bu araç istemci tarafından çalıştırılacak." : "Bekleniyor") + "</pre></div>";
  curTools(el).appendChild(d); return d;
}

var approvalsWaiting = {};
function cmdCard(el, id) { return el.querySelector('.tool[data-id="' + CSS.escape(id) + '"]'); }
function showApproval(el, ev) {
  var d = cmdCard(el, ev.id); if (!d) return;
  d.open = true;
  var old = d.querySelector(".approval"); if (old) old.remove();
  var box = document.createElement("div"); box.className = "approval"; box.dataset.aid = ev.approval_id;
  box.innerHTML = '<div class="ap-title">Komut çalıştırma onayı</div><pre class="ap-cmd">' + esc(ev.command) + '</pre>' +
    (ev.reason ? '<div class="ap-reason">Dikkat: ' + esc(ev.reason) + '</div>' : '') +
    '<div class="ap-btns"><button type="button" class="btn primary ap-ok">Çalıştır</button><button type="button" class="btn ap-no">Reddet</button></div>';
  d.querySelector(".tool-body").insertAdjacentElement("afterbegin", box);
  var st = d.querySelector(".t-state"); st.className = "t-state wait"; st.textContent = "Onay bekliyor";
  box.querySelectorAll("button").forEach(function (b) { b.onclick = async function () {
    box.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    try { await api("/approvals/" + ev.approval_id, { method: "POST", body: JSON.stringify({ approve: b.classList.contains("ap-ok") }) }); }
    catch (x) { box.querySelectorAll("button").forEach(function (y) { y.disabled = false; }); }
  }; });
  setWorking(el, "Komut onayı bekleniyor");
}
function approvalDone(el, ev) {
  var d = cmdCard(el, ev.id); if (!d) return;
  var box = d.querySelector(".approval"); if (box) { box.classList.add("done"); box.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    box.insertAdjacentHTML("beforeend", '<div class="ap-done">' + (ev.approved ? "Onaylandı" : ev.cancelled ? "İptal edildi" : "Reddedildi") + "</div>"); }
  var st = d.querySelector(".t-state"); if (ev.approved) { st.className = "t-state"; st.innerHTML = '<span class="spin"></span>Çalışıyor'; }
}
function cmdOutput(el, ev) {
  var d = cmdCard(el, ev.id); if (!d) return;
  var pre = d.querySelector(".cmd-live");
  if (!pre) { pre = document.createElement("pre"); pre.className = "cmd-live"; d.querySelector(".result").insertAdjacentElement("beforebegin", pre); d.open = true; }
  var span = document.createElement("span"); if (ev.stream === "stderr") span.className = "stderr"; span.textContent = ev.text; pre.appendChild(span);
  if (pre.textContent.length > 60000) pre.textContent = pre.textContent.slice(-40000);
  pre.scrollTop = pre.scrollHeight;
}
function cmdEnd(el, ev) {
  var d = cmdCard(el, ev.id); if (!d) return;
  var b = document.createElement("span"); b.className = "badge t-exit" + (ev.exit_code === 0 && !ev.timed_out ? "" : " err");
  b.textContent = ev.timed_out ? "Zaman aşımı" : "Çıkış kodu: " + ev.exit_code;
  d.querySelector(".t-state").insertAdjacentElement("beforebegin", b);
}
function handleCmdEvent(el, ev) {
  if (ev.type === "approval_request") { showApproval(el, ev); return true; }
  if (ev.type === "approval_done") { approvalDone(el, ev); return true; }
  if (ev.type === "command_output") { cmdOutput(el, ev); return true; }
  if (ev.type === "command_end") { cmdEnd(el, ev); return true; }
  return false;
}
function toolResult(el, ev) {
  var d = el.querySelector('.tool[data-id="' + CSS.escape(ev.id) + '"]'); if (!d) return;
  d.querySelector(".result").textContent = ev.content;
  if (ev.thumb && /^data:image\/(jpeg|png|webp);base64,/.test(ev.thumb) && !d.querySelector(".t-thumb")) {
    var im = document.createElement("img"); im.className = "t-thumb"; im.alt = "Açılan resim"; im.src = ev.thumb;
    d.querySelector(".result").insertAdjacentElement("beforebegin", im);
  }
  if (ev.saved_path && !d.querySelector(".t-saved")) {
    var sp = document.createElement("div"); sp.className = "t-saved"; sp.textContent = "Kaydedildi: " + ev.saved_path;
    d.querySelector(".result").insertAdjacentElement("beforebegin", sp);
  }
  var st = d.querySelector(".t-state"); st.className = "t-state " + (ev.is_error ? "err" : "ok");
  st.innerHTML = ev.is_error ? ico("x") + "Hata" : ico("check") + "Tamam";
  var pm = /^Arama sağlayıcısı:\s*([^\n(]+)/.exec(ev.content || "");
  if (pm && !d.querySelector(".t-prov")) {
    var pb = document.createElement("span"); pb.className = "badge t-prov"; pb.textContent = pm[1].trim(); pb.title = "Sonuç veren arama sağlayıcısı";
    d.querySelector(".t-name").insertAdjacentElement("afterend", pb);
  }
}
function thinkBox(el, step) {
  var key = String(step == null ? 0 : step), d = el.querySelector('.think[data-step="' + key + '"]');
  if (!d) {
    d = document.createElement("details"); d.className = "think live"; d.dataset.step = key; d.open = true; d.dataset.t0 = String(Date.now());
    d.innerHTML = "<summary>" + ico("bulb") + '<span class="th-label">Düşünüyor…</span><span class="th-dot" aria-hidden="true"></span>' + ico("chev", "ico chev") + '</summary><div class="think-body"></div>';
    d.querySelector("summary").addEventListener("click", function () { d.dataset.manual = "1"; });
    d.querySelector("summary").addEventListener("pointerdown", function () { d._anchorTop = d.getBoundingClientRect().top; d._anchorFollow = scrollState.follow; });
    d.querySelector("summary").addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { d._anchorTop = d.getBoundingClientRect().top; d._anchorFollow = scrollState.follow; } });
    d.addEventListener("toggle", function () {
      if (d._anchorTop == null) return;
      var m = $("#messages"), diff = d.getBoundingClientRect().top - d._anchorTop;
      if (Math.abs(diff) > 0.5) m.scrollTop += diff;
      scrollState.lastTop = m.scrollTop; scrollState.follow = !!d._anchorFollow && nearBottom();
      d._anchorTop = null; updateJump();
    });
    var tb0 = curTools(el), nb0 = tb0.nextElementSibling; if (nb0 && nb0.classList.contains("bubble")) tb0.parentNode.insertBefore(d, nb0); else tb0.appendChild(d);
  }
  return d;
}
function finishThinks(el) {
  Array.prototype.forEach.call(el.querySelectorAll(".think.live"), function (d) {
    var s = Math.max(1, Math.round((Date.now() - (+d.dataset.t0 || Date.now())) / 1000));
    d.classList.remove("live"); d.querySelector(".th-label").textContent = s + " sn düşündü";
    var dot = d.querySelector(".th-dot"); if (dot) dot.remove();
    if (!d.dataset.manual) d.open = false;  // auto-collapse once the answer starts
  });
}
function addThinkDone(el, text, secs) {
  var d = thinkBox(el, "h" + el.querySelectorAll(".think").length); d.classList.remove("live"); d.open = false;
  d.querySelector(".th-label").textContent = secs ? fmtN(secs, 0) + " sn düşündü" : "Düşünce süreci";
  var dot = d.querySelector(".th-dot"); if (dot) dot.remove(); d.querySelector(".think-body").textContent = text; return d;
}
function renderFoot(el, m) {
  var f = el.querySelector(".foot"), p = [];
  var it = function (icon, text, title) { p.push('<span class="fi" title="' + esc(title) + '">' + ico(icon) + esc(text) + "</span>"); };
  if (!m) { f.innerHTML = ""; return; }
  if (m.gen_tok_s) it("bolt", fmtN(m.gen_tok_s, 1) + " tok/sn", "Üretim hızı (eval_count / eval_duration)");
  if (m.gen_tokens) it("arrowUp", fmtN(m.gen_tokens) + " çıktı", "Üretilen (çıktı) token sayısı");
  if (m.prompt_tokens) it("arrowDown", fmtN(m.prompt_tokens) + " istem" + (m.prompt_tok_s ? " · " + fmtN(m.prompt_tok_s, 0) + " tok/sn" : ""), "İstem token sayısı ve istem işleme hızı");
  if (m.ttft_s != null) it("timer", "İlk token " + fmtN(m.ttft_s, 1) + " sn", "İlk tokena kadar geçen süre");
  if (m.total_s != null) it("clock", fmtN(m.total_s, 1) + " sn", "Toplam süre");
  if (m.load_s) it("download", "Model " + fmtN(m.load_s, 1) + " sn'de yüklendi", "Modelin belleğe yüklenme süresi");
  if (m.steps > 1) it("layers", m.steps + " adım", "Ajan adımı sayısı (üretimler toplandı)");
  f.innerHTML = p.join("");
}
var srcOpen = {};  // session-only expanded state per message
function srcNorm(u) {
  try {
    var x = new URL(u), path = x.pathname.replace(/\/+$/, "");
    path = path.replace(/^\/(en|tr)(?=\/|$)/i, "").replace(/\/(en|tr)$/i, "");
    var q = []; x.searchParams.forEach(function (v, k) { if (!/^(lang|hl|locale|utm_\w+|fbclid|ref)$/i.test(k)) q.push(k + "=" + v); });
    return (x.hostname.replace(/^www\./, "") + path + (q.length ? "?" + q.sort().join("&") : "")).toLowerCase();
  } catch (e) { return String(u || "").replace(/\/+$/, "").toLowerCase(); }
}
function srcTitleKey(t) { return String(t || "").toLowerCase().replace(/[^\wçğıöşü]+/g, " ").trim().slice(0, 60); }
function dedupeSources(list) {
  var seen = {}, titles = {}, out = [];
  (list || []).forEach(function (s) {
    if (!s || !s.url || !/^https?:/i.test(s.url)) return;
    var k = srcNorm(s.url), tk = srcTitleKey(s.title);
    if (seen[k]) return;
    if (tk && tk.length > 12 && titles[tk] && domain(titles[tk].url) === domain(s.url)) return;  // near-duplicate on the same site
    seen[k] = 1; if (tk) titles[tk] = s;
    out.push(s);
  });
  return out;
}
function favHtml(u, cls) {
  var d = domain(u), letter = esc((d || "?").charAt(0).toUpperCase());
  var fav = "";
  try { var x = new URL(u); fav = x.protocol + "//" + x.host + "/favicon.ico"; } catch (e) {}
  return '<span class="fav ' + (cls || "") + '"><b>' + letter + "</b>" + (fav ? '<img src="/ui/api/img?u=' + encodeURIComponent(fav) + '" alt="" loading="lazy" decoding="async">' : "") + "</span>";
}
document.addEventListener("error", function (e) { var im = e.target; if (im && im.tagName === "IMG" && im.parentNode && im.parentNode.classList && im.parentNode.classList.contains("fav")) im.remove(); }, true);
function srcRow(s) {
  return '<a class="src-row" href="' + esc(s.url) + '" target="_blank" rel="noopener noreferrer" title="' + esc(s.title || s.url) + '">' + favHtml(s.url) +
    '<span class="src-t">' + esc(s.title || s.url) + '</span><small>' + esc(domain(s.url)) + "</small></a>";
}
function renderSources(el, sources) {
  if (!sources || !sources.length) return;
  var old = el.querySelector(".sources"); if (old) old.remove();
  var all = dedupeSources(sources), bubble = el.querySelector(".bubble");
  var linked = {};
  el.querySelectorAll(".stack .bubble a[href]").forEach(function (a) { linked[srcNorm(a.getAttribute("href"))] = 1; });
  var text = Array.prototype.map.call(el.querySelectorAll(".stack .bubble"), function (b) { return b.textContent; }).join(" ").toLowerCase();
  var cited = [], rest = [];
  all.forEach(function (s) { (linked[srcNorm(s.url)] || (text && text.indexOf(domain(s.url).toLowerCase()) >= 0) ? cited : rest).push(s); });
  var key = el.dataset.mid || (el.dataset.srckey = el.dataset.srckey || "k" + Math.random().toString(36).slice(2));
  var open = !!srcOpen[key];
  var favs = all.slice(0, 4).map(function (s) { return favHtml(s.url, "fav-stack"); }).join("");
  var body = (cited.length ? cited : rest).map(srcRow).join("") +
    (cited.length && rest.length ? '<div class="src-div"><span>Diğer sonuçlar</span></div>' + rest.map(srcRow).join("") : "");
  var html = '<div class="sources' + (open ? " open" : "") + '" data-key="' + esc(key) + '"><button type="button" class="src-toggle" aria-expanded="' + open + '">' +
    '<span class="src-lbl">Kaynaklar</span><span class="src-n">' + all.length + '</span><span class="src-favs">' + favs + "</span>" + ico("chev", "ico src-chev") + "</button>" +
    '<div class="src-body"' + (open ? "" : " hidden") + ">" + body + "</div></div>";
  el.querySelector(".extra").insertAdjacentHTML("beforeend", html);
}
document.addEventListener("click", function (e) {
  var b = e.target.closest(".src-toggle"); if (!b) return;
  var box = b.closest(".sources"), body = box.querySelector(".src-body"), open = !box.classList.contains("open");
  box.classList.toggle("open", open); body.hidden = !open; b.setAttribute("aria-expanded", String(open));
  srcOpen[box.dataset.key] = open;
});
function errLine(m) { return '<div class="err-line">' + ico("alert") + "<span>" + esc(m) + "</span></div>"; }
function addCompaction(el, detail) {
  var extra = el.querySelector(".extra"); if (!extra) return;
  var box = extra.querySelector(".compaction-sum");
  if (!box) { extra.insertAdjacentHTML("beforeend", '<details class="compaction-sum"><summary></summary><ul class="compaction-list"></ul></details>'); box = extra.querySelector(".compaction-sum"); box._n = 0; }
  box._n = (box._n || 0) + 1;
  box.querySelector("summary").textContent = box._n === 1 ? "Bağlam 1 kez sıkıştırıldı" : "Bağlam " + box._n + " kez sıkıştırıldı";
  box.querySelector(".compaction-list").insertAdjacentHTML("beforeend", "<li>" + esc(box._n + ". adım: " + detail) + "</li>");
}
function addNote(el, text, cls) { el.querySelector(".extra").insertAdjacentHTML("beforeend", '<div class="notice ' + (cls || "") + '">' + ico("info") + "<span>" + esc(text) + "</span></div>"); }
function chipHtml(a) {
  if (a.kind === "image") return '<span class="chip img" title="' + esc(a.name) + '"><img src="' + esc(a.data_url || a.url || a.preview || "") + '" alt="' + esc(a.name) + '"><span class="chip-name">' + esc(a.name) + "</span></span>";
  return '<span class="chip" title="' + esc(a.name) + '">' + ico("file") + '<span class="chip-name">' + esc(a.name) + "</span><small>" + fmtSize(a.size || 0) + "</small></span>";
}

// ---------- stats bar (tok/s + context occupancy) ----------
function setStats(patch) {
  state.stats = Object.assign(state.stats || {}, patch);
  var s = state.stats, bar = $("#statbar"), parts = [];
  if (!s || (!s.tok_s && !s.ctx_total)) { bar.classList.add("hidden"); return; }
  if (s.tok_s) parts.push('<span class="st" title="Üretim hızı (ilk tokenden itibaren ölçülür)">' + ico("bolt") + s.tok_s.toFixed(1).replace(".", ",") + " tok/sn</span>");
  if (s.ctx_total) {
    var used = Math.min(s.ctx_used || 0, s.ctx_total), pct = Math.round(used / s.ctx_total * 100), lvl = pct >= 90 ? "bad" : pct >= 75 ? "warn" : "";
    parts.push('<span class="st ctx ' + lvl + '" title="Bağlam doluluğu (tahmini). %75 üzerinde eski konuşma otomatik özetlenir.">Bağlam ' + fmtK(used) + " / " + fmtK(s.ctx_total) + '<i class="bar"><b style="width:' + pct + '%"></b></i>%' + pct + "</span>");
  }
  bar.innerHTML = parts.join(""); bar.classList.remove("hidden");
}
function setBusy(b) {
  state.busy = b;
  var btn = $("#send");
  btn.classList.toggle("stop", b);
  btn.innerHTML = ico(b ? "stop" : "up");
  btn.title = b ? "Durdur (Esc)" : "Gönder (Enter)"; btn.setAttribute("aria-label", b ? "Durdur" : "Gönder");
  if (b) btn.disabled = false; else updateSendLock();
}

// ---------- conversations ----------
function hue(id) { var h = 0; for (var i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 360; return h; }
function renderConvList() {
  var ul = $("#convList"); ul.innerHTML = "";
  var list = state.convs;
  if (!list.length) { ul.innerHTML = '<li class="side-empty">Henüz sohbet yok.</li>'; return; }
  list.forEach(function (c) {
    var li = document.createElement("li"); li.className = "conv" + (c.id === state.conv ? " active" : ""); li.tabIndex = 0;
    var rs = runs.active[c.id], unread = c.id !== state.conv && unreadSet().indexOf(c.id) >= 0;
    li.innerHTML = '<span class="conv-av" style="background:hsl(' + hue(c.id) + ',38%,34%)">' + esc((c.title || "?").trim().charAt(0).toUpperCase()) + '</span><div class="conv-txt"><div class="conv-title">' + esc(c.title) +
      '</div><div class="conv-prev" title="' + esc((c.preview || "").replace(/\s+/g, " ")) + '">' + esc(cleanName(c.model || "")) + '</div></div>' + (approvalsWaiting[c.id] ? '<span class="conv-q conv-approve" title="Onay bekliyor">Onay bekliyor</span>' : rs === "queued" ? '<span class="conv-q" title="Sırada">Sırada</span>' : rs ? '<span class="conv-run" title="Yanıt hazırlanıyor"><span class="spin"></span></span>' : unread ? '<span class="conv-unread" title="Yeni yanıt" aria-label="Okunmamış yanıt"></span>' : "") + '<button class="conv-del" title="Sohbeti sil" aria-label="Sohbeti sil">' + ico("trash") + "</button>";
    li.onclick = function () { openConversation(c.id); closeSide(); };
    li.onkeydown = function (e) { if (e.key === "Enter") openConversation(c.id); };
    li.querySelector(".conv-del").onclick = async function (e) {
      e.stopPropagation(); if (!confirm("Bu sohbet silinsin mi?")) return;
      await api("/conversations/" + c.id, { method: "DELETE" }); if (state.conv === c.id) newChat(); loadConversations();
    };
    ul.appendChild(li);
  });
}
function skelHtml(kind, n) {
  var out = "";
  if (kind === "list") for (var i = 0; i < (n || 6); i++) out += '<li class="skel-row"><span class="skel sk-av"></span><span class="sk-lines"><span class="skel sk-l1"></span><span class="skel sk-l2"></span></span></li>';
  else if (kind === "msgs") out = '<div class="skel-msgs"><div class="skel sk-b r"></div><div class="skel sk-b l"></div><div class="skel sk-b l s"></div><div class="skel sk-b r s"></div></div>';
  else if (kind === "rows") for (var j = 0; j < (n || 5); j++) out += '<div class="skel-task"><span class="skel sk-av"></span><span class="sk-lines"><span class="skel sk-l1"></span><span class="skel sk-l2"></span></span></div>';
  return out;
}
function delayedSkel(el, kind, n) { var t = setTimeout(function () { if (el) { el.dataset.skel = "1"; el.innerHTML = skelHtml(kind, n); } }, 150); return function () { clearTimeout(t); if (el) delete el.dataset.skel; }; }
function errorState(el, msg, retry, tag) {
  el.innerHTML = (tag === "li" ? '<li class="err-state">' : '<div class="err-state">') + ico("alert") + "<span>" + esc(msg) + '</span><button type="button" class="btn small">Tekrar dene</button>' + (tag === "li" ? "</li>" : "</div>");
  el.querySelector(".err-state button").onclick = retry;
}
async function loadConversations() {
  var ul = $("#convList"), first = !state.convs || !state.convs.length;
  var stop = first ? delayedSkel(ul, "list", 7) : function () {};
  try { state.convs = await api("/conversations"); stop(); renderConvList(); }
  catch (e) { stop(); if (first) errorState(ul, "Sohbetler yüklenemedi: " + e.message, loadConversations, "li"); else toast(e.message); }
}
function newChat() { if (bm.mode === "bots") { $("#input").focus(); return; } state.conv = null; state.history = false; proj = { path: null, locked: false, browse: "", pending: null }; renderProjectPill(); state.stats = null; resetSettingsForNewChat(); setStats({}); var e = effCtx(); if (e) setStats({ ctx_total: e }); showEmpty(); renderProjectPill(); renderConvList(); $("#input").focus(); }
function convAtStart2(p) { return state.conv; }
// ---------- answers running on the server: re-attach, sidebar status, unread dots ----------
var runs = { active: {}, timer: null };
function unreadSet() { try { return JSON.parse(localStorage.getItem("tilvar.unread") || "[]"); } catch (x) { return []; } }
function unreadAdd(id) { var s = unreadSet(); if (s.indexOf(id) < 0) { s.push(id); localStorage.setItem("tilvar.unread", JSON.stringify(s.slice(-200))); } }
function unreadDel(id) { var s = unreadSet(), i = s.indexOf(id); if (i >= 0) { s.splice(i, 1); localStorage.setItem("tilvar.unread", JSON.stringify(s)); } }
async function pollRuns() {
  clearTimeout(runs.timer);
  try {
    var d = await api("/runs"), now = {};
    (d.runs || []).forEach(function (r) { if (!r.bot) now[r.conversation_id] = r.status; });
    var changed = false;
    Object.keys(runs.active).forEach(function (cid) { if (!now[cid]) { changed = true; if (cid !== state.conv || document.hidden) unreadAdd(cid); } });
    Object.keys(now).forEach(function (cid) { if (runs.active[cid] !== now[cid]) changed = true; });
    var aw = {}; (d.approvals || []).forEach(function (cid) { aw[cid] = true; if (!approvalsWaiting[cid] && cid !== state.conv) unreadAdd(cid); });
    if (Object.keys(aw).join() !== Object.keys(approvalsWaiting).join()) changed = true;
    approvalsWaiting = aw;
    runs.active = now;
    if (changed) { if (Object.keys(now).length === 0) loadConversations(); else renderConvList(); }
  } catch (x) {}
  runs.timer = setTimeout(pollRuns, Object.keys(runs.active).length ? 2000 : 6000);
}
setTimeout(pollRuns, 1500);
async function attachRun(r) {
  var el = addMsg("assistant"), bubble = el.querySelector(".bubble"), acc = "", cid = r.conversation_id;
  setWorking(el, r.status === "queued" ? "Sırada — önceki yanıt bitince başlayacak" : "Yanıt sunucuda devam ediyor…");
  try {
    var res = await fetch("/ui/api/runs/" + r.run_id + "/events?after=0", { headers: { "X-Tilvar-UI": "1" } });
    if (!res.ok) throw new Error("bitti");
    var reader = res.body.getReader(), dec = new TextDecoder(), buf = "";
    while (true) {
      var ch = await reader.read(); if (ch.done) break;
      if (state.conv !== cid) { try { reader.cancel(); } catch (x) {} return; }
      buf += dec.decode(ch.value, { stream: true }); var i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        var line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
        if (line.indexOf("data:") !== 0) continue;
        var ev = JSON.parse(line.slice(5));
        if (ev.type === "queued") setWorking(el, "Sırada — önceki yanıt bitince başlayacak");
        else if (ev.type === "delta") { setWorking(el, null); acc += ev.text; scheduleMd(bubble, function () { return acc; }); }
        else if (ev.type === "reset") { acc = ""; bubble.innerHTML = ""; }
        else if (ev.type === "tool_progress") { toolPrep(el, ev); }
        else if (ev.type === "working") { modelWorking(el, ev.seconds); }
        else if (ev.type === "tool_call") { clearPrep(el); bubble = sealStep(el, bubble, acc); acc = ""; toolBox(el, ev); setWorking(el, ev.name + " aracı çalışıyor"); }
        else if (handleCmdEvent(el, ev)) {}
        else if (ev.type === "tool_result") { toolResult(el, ev); setWorking(el, "Cevap hazırlanıyor"); }
      }
    }
  } catch (x) {}
  if (state.conv === cid) openConversation(cid).catch(function () {});
}
function initOlderLoad() {
  $("#messages").addEventListener("scroll", function () {
    var m = $("#messages");
    if (bm.mode !== "bots" || !older.more || older.loading || state.busy || !state.conv || m.scrollTop > 80) return;
    var first = m.querySelector(".msg[data-mid]"); if (!first) return;
    older.loading = true; older.limit += 60;
    var ol = m.querySelector(".older-load span"); if (ol) ol.textContent = "Eski mesajlar yükleniyor…";
    openConversation(state.conv, { keep: { mid: first.dataset.mid, top: first.getBoundingClientRect().top } }).finally(function () { older.loading = false; });
  }, { passive: true });
}
document.addEventListener("DOMContentLoaded", initOlderLoad);
if (document.readyState !== "loading") setTimeout(initOlderLoad, 0);
if (!ICONS.pen) ICONS.pen = "<path d=\"M4 20h4L19 9l-4-4L4 16v4z\"/><path d=\"M13.5 6.5l4 4\"/>";
// ---------- message actions: copy / edit & resend / regenerate ----------
function msgActions(el, role, mid, raw) {
  var stack = el.querySelector(".stack") || el; if (stack.querySelector(".msg-act")) return;
  el._raw = raw;
  if (mid != null) el.dataset.mid = mid;
  var h = '<div class="msg-act">';
  if (role === "user" && mid != null) h += '<button type="button" class="ma-btn" data-act="edit" title="Düzenle" aria-label="Düzenle">' + ico("pen") + "<span>Düzenle</span></button>";
  h += '<button type="button" class="ma-btn" data-act="copy" title="Kopyala" aria-label="Kopyala">' + ico("copy") + "<span>Kopyala</span></button>";
  if (role === "assistant" && mid != null) h += '<button type="button" class="ma-btn" data-act="regen" title="Yeniden oluştur" aria-label="Yeniden oluştur">' + ico("refresh") + "<span>Yeniden oluştur</span></button>";
  stack.insertAdjacentHTML("beforeend", h + "</div>");
}
function dropFrom(node) { while (node) { var n = node.nextElementSibling; node.remove(); node = n; } }
async function rewindStop() { if (state.busy) { stopGeneration(); var t = Date.now(); while (state.busy && Date.now() - t < 6000) await new Promise(function (r) { setTimeout(r, 60); }); } }
function openEditor(u) {
  if (u.classList.contains("editing")) return;
  u.classList.add("editing");
  var b = u.querySelector(".bubble"), old = u._raw != null ? u._raw : b.textContent;
  var box = document.createElement("div"); box.className = "edit-box";
  box.innerHTML = '<textarea class="edit-ta" rows="3" aria-label="Mesajı düzenle"></textarea><div class="edit-foot"><span class="edit-hint">Enter gönderir, Shift+Enter yeni satır, Esc iptal</span><button type="button" class="btn small" data-e="cancel">İptal</button><button type="button" class="btn small primary" data-e="send">Gönder</button></div>';
  var ta = box.querySelector("textarea"); ta.value = old;
  b.style.display = "none"; b.after(box);
  var grow = function () { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight, window.innerHeight * 0.4) + "px"; };
  grow(); ta.addEventListener("input", grow); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
  var close = function () { box.remove(); b.style.display = ""; u.classList.remove("editing"); };
  var go = async function () {
    var t = ta.value.trim(); if (!t) { ta.focus(); return; }
    await rewindStop();
    var att = u.querySelector(".att-row"), attHtml = att ? att.outerHTML : "";
    var mid = +u.dataset.mid; dropFrom(u);
    send(t, { edit_of: mid, att: attHtml });
  };
  box.addEventListener("click", function (e) { var x = e.target.closest("[data-e]"); if (!x) return; if (x.dataset.e === "cancel") close(); else go(); });
  ta.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); go(); }
  });
}
document.addEventListener("click", async function (e) {
  var btn = e.target.closest(".ma-btn"); if (!btn) return;
  var el = btn.closest(".msg"), act = btn.dataset.act;
  if (act === "copy") {
    var txt = el.classList.contains("assistant") && el.querySelectorAll(".stack .bubble").length > 1 ? answerText(el) : (el._raw != null ? el._raw : (el.querySelector(".bubble") || el).innerText);
    var ok = function () { btn.classList.add("done"); btn.querySelector("span").textContent = "Kopyalandı"; setTimeout(function () { btn.classList.remove("done"); btn.querySelector("span").textContent = "Kopyala"; }, 1400); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(ok, function () { toast("Kopyalanamadı."); }); else toast("Pano kullanılamıyor.");
  } else if (act === "edit") openEditor(el);
  else if (act === "regen") {
    await rewindStop();
    var mid = +el.dataset.mid, u = el.previousElementSibling;
    while (u && !u.classList.contains("user")) u = u.previousElementSibling;
    if (!u) return;
    dropFrom(u.nextElementSibling);
    send("", { regenerate_of: mid, userEl: u });
  }
});
var older = { limit: 60, loading: false, more: false };
async function openConversation(id, opts) {
  opts = opts || {};
  if (state.busy && state.conv && state.conv !== id && state.abort) { state.detached = true; try { state.abort.abort(); } catch (x) {} state.abort = null; state.runId = null; setBusy(false); }
  unreadDel(id);
  if (state.conv !== id && !opts.keep) older.limit = 60;
  var _m = $("#messages"), _stop = state.conv === id ? function () {} : delayedSkel(_m, "msgs"), data;
  var lim = bm.mode === "bots" ? "?limit=" + older.limit : "";
  try { data = await api("/conversations/" + id + lim); } catch (e) { _stop(); errorState(_m, "Sohbet açılamadı: " + e.message, function () { openConversation(id); }); throw e; }
  _stop(); state.conv = id; restoreSettings(data.conversation); $("#messages").innerHTML = ""; state.history = true; state.divided = false; state.stats = null;
  var cur = null, results = {}, upto = data.conversation.summary_upto || 0, lastMeta = null;
  data.messages.forEach(function (m) { if (m.role === "tool") results[m.tool_call_id] = m; });
  data.messages.forEach(function (m) {
    if (m.role === "user") {
      var u = addMsg("user"); u.querySelector(".bubble").textContent = m.content; cur = null; msgActions(u, "user", m.meta && m.meta.from_bot ? null : m.id, m.content);
      if (m.meta && m.meta.from_bot) { u.classList.add("from-bot"); u.style.setProperty("--fbc", m.meta.from_color || "#71717a"); u.querySelector(".stack").insertAdjacentHTML("afterbegin", '<div class="fb-label">' + botAv(botById(m.meta.from_bot) || { color: m.meta.from_color, icon: m.meta.from_icon }, "sm") + "<b>" + esc(m.meta.from_name) + "</b>" + (m.meta.report ? "botundan rapor" : "botundan mesaj") + "</div>"); var av0 = u.querySelector(".avatar"); if (av0) av0.style.display = "none"; }
      var att = ((m.meta || {}).attachments || []).map(function (a) { return chipHtml(a); }).join("");
      if (att) u.querySelector(".stack").insertAdjacentHTML("afterbegin", '<div class="att-row">' + att + "</div>");
    } else if (m.role !== "tool") {
      if (!cur) { cur = addMsg("assistant"); cur._mid = m.id; }
      cur.dataset.mid = m.id;
      if (m.meta && m.meta.thinking) addThinkDone(cur, m.meta.thinking, m.meta.think_s);
      if (m.content) {
        var hb = cur.querySelector(".stack > .bubble:last-of-type") || cur.querySelector(".bubble");
        var bs = cur.querySelectorAll(".stack > .bubble"); hb = bs[bs.length - 1];
        if (hb._used) { var nbh = document.createElement("div"); nbh.className = "bubble"; hb.parentNode.insertBefore(nbh, cur.querySelector(".extra")); hb = nbh; }
        hb._used = true; hb._raw = m.content;
        setMd(hb, m.content); collapseCodeBlocks(hb);
        if ((m.tool_calls || []).length) hb.classList.add("step-text");
        cur._last = cur._last ? cur._last + "\n\n" + m.content : m.content;
      }
      if ((m.tool_calls || []).length) {
        var stk = cur.querySelector(".stack"), lt = curTools(cur);
        if (lt && (lt.children.length || lt.nextElementSibling !== stk.querySelector(".extra"))) {
          var tg2 = document.createElement("div"); tg2.className = "tools"; stk.insertBefore(tg2, stk.querySelector(".extra"));
          var nb2 = document.createElement("div"); nb2.className = "bubble"; stk.insertBefore(nb2, stk.querySelector(".extra"));
        }
      }
      (m.tool_calls || []).forEach(function (tc) {
        toolBox(cur, { id: tc.id, name: tc.function.name, arguments: tc.function.arguments, executor: "server" });
        var r = results[tc.id]; if (!r) { var d0 = cur.querySelector('.tool[data-id="' + CSS.escape(tc.id) + '"] .t-state'); if (d0) { d0.className = "t-state"; d0.innerHTML = ico("info") + "Sonuç yok"; } }
        if (r) { toolResult(cur, { id: tc.id, thumb: r.meta && r.meta.thumb, saved_path: r.meta && r.meta.saved_path, content: r.content, is_error: (r.content || "").indexOf("Hata:") === 0 }); if (r.meta && r.meta.file_change) renderFileChange(cur.querySelector('.tool[data-id="' + CSS.escape(tc.id) + '"]'), r.meta.file_change); }
      });
      if (m.meta && m.meta.stopped) addNote(cur, "Durduruldu", "muted");
      if (m.meta && m.meta.finish_reason === "length") addNote(cur, "Cevap uzunluk sınırında kesildi.");
      else if (m.meta && m.meta.stop_reason === "step_limit") addNote(cur, "Adım sınırına ulaşıldı.", "muted");
      else if (m.meta && m.meta.stop_reason === "time_limit") addNote(cur, "Süre sınırına ulaşıldı.", "muted");
      else if (m.meta && m.meta.stop_reason === "loop_limit") addNote(cur, "Aynı araç çağrısı tekrarlandığı için durduruldu.", "muted");
      if (m.meta && (m.meta.metrics || m.meta.tok_s)) renderFoot(cur, m.meta.metrics || { gen_tok_s: m.meta.tok_s });
      if (m.sources) renderSources(cur, m.sources);
      if (m.meta && m.meta.context) lastMeta = m.meta;
    }
    if (upto && m.id === upto && data.conversation.summary) { addSummaryMarker(data.conversation.summary); cur = null; }
  });
  $$("#messages .msg.assistant").forEach(function (a) { if (a._mid != null) msgActions(a, "assistant", a._mid, a._last || ""); });
  if (lastMeta) setStats({ tok_s: lastMeta.tok_s || 0, ctx_used: lastMeta.context.used, ctx_total: lastMeta.context.total }); else setStats({});
  older.more = !!data.has_more;
  if (older.more) $("#messages").insertAdjacentHTML("afterbegin", '<div class="older-load" role="status">' + ico("arrowUp") + "<span>Daha eski mesajlar için yukarı kaydırın (" + data.older + ")</span></div>");
  if (opts.keep) {
    var anc = $('#messages .msg[data-mid="' + opts.keep.mid + '"]');
    if (anc) { var mm = $("#messages"); mm.scrollTop += anc.getBoundingClientRect().top - opts.keep.top; scrollState.follow = false; }
    renderConvList(); loadProject(); return;
  }
  renderConvList(); scrollDown(true); loadProject();
  if (!state.busy) api("/runs").then(function (d) { var r = (d.runs || []).filter(function (x) { return x.conversation_id === id; })[0]; if (r && state.conv === id && !state.busy) attachRun(r); }).catch(function () {}); if (typeof renderPauseBar === "function") renderPauseBar();
}

// ---------- attachments ----------
function composerImageChip(im, i) {
  var st = im.status || "done", pct = st === "done" ? 100 : (im.pct || 0);
  var ring = st === "done" ? "" : '<span class="chip-prog' + (st === "processing" ? " indet" : "") + (st === "error" ? " err" : "") + '" style="--p:' + pct + '"><i></i></span>';
  var lab = st === "done" ? "" : '<small class="chip-state' + (st === "error" ? " err" : "") + '">' + esc(im.label || "") + "</small>";
  var retry = st === "error" ? '<button type="button" class="chip-retry" data-i="' + i + '" title="Yeniden dene" aria-label="Yeniden dene">' + ico("refresh") + "</button>" : "";
  return '<span class="chip img' + (st !== "done" ? " busy-chip" : "") + '" title="' + esc(im.name) + '"><span class="chip-thumb"><img src="' + esc(im.preview || im.url || "") + '" alt="' + esc(im.name) + '">' + ring + '</span><span class="chip-name">' + esc(im.name) + "</span>" + lab + retry + "</span>";
}
function renderChips() {
  var box = $("#chips"), items = state.att.files.map(function (f, i) { return { k: "f", i: i, a: Object.assign({ kind: "file" }, f) }; })
    .concat(state.att.images.map(function (im, i) { return { k: "i", i: i, a: im }; }));
  box.classList.toggle("hidden", !items.length);
  box.innerHTML = items.map(function (it) {
    var inner = it.k === "i" ? composerImageChip(it.a, it.i) : chipHtml(it.a);
    var busy = it.k === "i" && it.a.status !== "done" && it.a.status !== "error";
    return '<span class="chip-wrap">' + inner + '<button type="button" class="chip-x" data-k="' + it.k + '" data-i="' + it.i + '" aria-label="' + (busy ? "Yüklemeyi iptal et" : "Eki kaldır") + '" title="' + (busy ? "İptal" : "Kaldır") + '">' + ico("x") + "</button></span>";
  }).join("");
  $$("#chips .chip-x").forEach(function (b) { b.onclick = function () {
    if (b.dataset.k === "f") state.att.files.splice(+b.dataset.i, 1);
    else {
      var im = state.att.images.splice(+b.dataset.i, 1)[0];
      if (im) { im.cancelled = true; if (im.xhr) try { im.xhr.abort(); } catch (x) {} if (im.id) api("/attachments/" + im.id, { method: "DELETE" }).catch(function () {}); if (im.preview) URL.revokeObjectURL(im.preview); }
    }
    renderChips();
  }; });
  $$("#chips .chip-retry").forEach(function (b) { b.onclick = function () { var im = state.att.images[+b.dataset.i]; if (im) startImage(im); }; });
  updateSendLock();
}
function totalAtt() { return state.att.files.length + state.att.images.length; }
async function addTextFiles(list) {
  for (var i = 0; i < list.length; i++) {
    var f = list[i];
    if (totalAtt() >= MAX_ATT) { toast("En fazla " + MAX_ATT + " ek eklenebilir."); break; }
    if (f.size > MAX_TEXT) { toast("'" + f.name + "' çok büyük (en fazla 200 KB)."); continue; }
    var txt = await f.text(), sample = txt.slice(0, 4000);
    if (txt.indexOf("\u0000") >= 0 || (sample.match(/\uFFFD/g) || []).length > sample.length * 0.02) { toast("'" + f.name + "' ikili (binary) bir dosya; sadece metin dosyaları eklenebilir."); continue; }
    state.att.files.push({ name: f.name, content: txt, size: f.size });
  }
  renderChips();
}
// ---------- image attachments: blob preview, worker downscale, multipart upload with progress ----------
var IMG_SEND_MAX_SIDE = 1600, IMG_SMALL_PNG_BYTES = 1024 * 1024, IMG_MAX_INPUT_BYTES = 40 * 1024 * 1024;
var imgWorker = null, imgJobs = {}, imgJobSeq = 0;
var WORKER_SRC = [
  "self.onmessage = async function (e) {",
  "  var id = e.data.id, file = e.data.file, maxSide = e.data.maxSide, smallPng = e.data.smallPng;",
  "  try {",
  "    var bmp = await createImageBitmap(file);",
  "    var w = bmp.width, h = bmp.height, big = Math.max(w, h) > maxSide;",
  "    if (!big && ((file.type === 'image/png' && file.size <= smallPng) || file.type === 'image/gif')) { bmp.close(); self.postMessage({ id: id, blob: file, kept: true }); return; }",
  "    var sc = Math.min(1, maxSide / Math.max(w, h)), ow = Math.max(1, Math.round(w * sc)), oh = Math.max(1, Math.round(h * sc));",
  "    var c = new OffscreenCanvas(ow, oh), g = c.getContext('2d');",
  "    var type = 'image/webp';",
  "    if (file.type === 'image/jpeg' || file.type === 'image/webp') { g.fillStyle = '#fff'; g.fillRect(0, 0, ow, oh); }",
  "    g.drawImage(bmp, 0, 0, ow, oh); bmp.close();",
  "    var blob = await c.convertToBlob({ type: type, quality: 0.85 });",
  "    if (!blob || blob.type !== type) blob = await c.convertToBlob({ type: 'image/jpeg', quality: 0.85 });",
  "    if (blob.size > file.size && !big && file.size <= smallPng * 4 && file.type !== 'image/gif') blob = file;",
  "    self.postMessage({ id: id, blob: blob });",
  "  } catch (err) { self.postMessage({ id: id, error: String(err && err.message || err) }); }",
  "};"
].join("\n");
function getImgWorker() {
  if (imgWorker !== null) return imgWorker;
  try {
    if (!window.Worker || !window.OffscreenCanvas || !window.createImageBitmap) throw new Error("unsupported");
    imgWorker = new Worker(URL.createObjectURL(new Blob([WORKER_SRC], { type: "text/javascript" })));
    imgWorker.onmessage = function (e) { var j = imgJobs[e.data.id]; if (j) { delete imgJobs[e.data.id]; e.data.error ? j.rej(new Error(e.data.error)) : j.res(e.data.blob); } };
    imgWorker.onerror = function () { imgWorker = false; };
  } catch (x) { imgWorker = false; }
  return imgWorker;
}
function processImageMain(file) {
  // async fallback: decode off the main thread via createImageBitmap when available, then canvas encode
  var decode = window.createImageBitmap ? createImageBitmap(file) : readAsDataURL(file).then(loadImg);
  return decode.then(function (src) {
    var w = src.width || src.naturalWidth, h = src.height || src.naturalHeight, big = Math.max(w, h) > IMG_SEND_MAX_SIDE;
    if (!big && ((file.type === "image/png" && file.size <= IMG_SMALL_PNG_BYTES) || file.type === "image/gif")) { if (src.close) src.close(); return file; }
    var sc = Math.min(1, IMG_SEND_MAX_SIDE / Math.max(w, h)), c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(w * sc)); c.height = Math.max(1, Math.round(h * sc));
    var g = c.getContext("2d");
    if (file.type !== "image/png") { g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); }
    g.drawImage(src, 0, 0, c.width, c.height); if (src.close) src.close();
    return new Promise(function (res) { c.toBlob(function (b) { res(b || file); }, "image/webp", 0.85); }).then(function (b) {
      if (b.type === "image/webp") return b;
      return new Promise(function (res) { c.toBlob(function (b2) { res(b2 || file); }, "image/jpeg", 0.85); });
    });
  });
}
function processImage(file) {
  var w = getImgWorker();
  if (!w) return processImageMain(file);
  return new Promise(function (res, rej) {
    var id = ++imgJobSeq; imgJobs[id] = { res: res, rej: rej };
    w.postMessage({ id: id, file: file, maxSide: IMG_SEND_MAX_SIDE, smallPng: IMG_SMALL_PNG_BYTES });
  }).catch(function () { return processImageMain(file); });
}
function readAsDataURL(f) { return new Promise(function (res, rej) { var r = new FileReader(); r.onload = function () { res(r.result); }; r.onerror = rej; r.readAsDataURL(f); }); }
function loadImg(src) { return new Promise(function (res, rej) { var im = new Image(); im.onload = function () { res(im); }; im.onerror = rej; im.src = src; }); }

function uploadsPending() { return state.att.images.some(function (im) { return im.status !== "done"; }); }
function updateSendLock() {
  var btn = $("#send"); if (!btn || state.busy) return;
  var pend = uploadsPending();
  btn.disabled = pend; btn.classList.toggle("waiting", pend);
  btn.title = pend ? "Resimler yükleniyor; bitince gönderebilirsiniz" : "Gönder (Enter)";
}
function uploadBlob(item, blob) {
  return new Promise(function (res, rej) {
    var xhr = new XMLHttpRequest(), fd = new FormData();
    var ext = blob.type === "image/png" ? ".png" : blob.type === "image/webp" ? ".webp" : blob.type === "image/gif" ? ".gif" : ".jpg";
    var nm = (item.name || "resim").replace(/\.[^.]+$/, "") + ext;
    fd.append("file", blob, nm);
    xhr.open("POST", "/ui/api/attachments"); xhr.setRequestHeader("X-Tilvar-UI", "1");
    xhr.upload.onprogress = function (e) { if (e.lengthComputable) { item.pct = Math.round(e.loaded / e.total * 100); item.label = "Yükleniyor %" + item.pct; renderChips(); } };
    xhr.onload = function () {
      var d = {}; try { d = JSON.parse(xhr.responseText); } catch (x) {}
      if (xhr.status >= 200 && xhr.status < 300 && d.id) res(d); else rej(new Error(d.detail || ("Yükleme hatası " + xhr.status)));
    };
    xhr.onerror = function () { rej(new Error("Yükleme başarısız")); };
    xhr.onabort = function () { rej(new Error("iptal")); };
    item.xhr = xhr; xhr.send(fd);
  });
}
async function startImage(item) {
  item.status = "processing"; item.label = "Hazırlanıyor"; item.pct = 0; renderChips();
  try {
    var blob = await processImage(item.file);
    if (item.cancelled) return;
    item.status = "uploading"; item.label = "Yükleniyor %0"; renderChips();
    var d = await uploadBlob(item, blob);
    if (item.cancelled) { api("/attachments/" + d.id, { method: "DELETE" }).catch(function () {}); return; }
    item.id = d.id; item.url = d.url; item.size = d.size; item.status = "done"; item.label = ""; item.xhr = null;
  } catch (e) {
    if (item.cancelled) return;
    item.status = "error"; item.label = "Hata: " + e.message; item.xhr = null;
  }
  renderChips();
}
async function addImages(list) {
  var m = curModel();
  if (!m || !m.vision) { toast("Seçili model görsel desteklemiyor; resim eklenemez. Görsel destekli bir model seçin."); return; }
  for (var i = 0; i < list.length; i++) {
    var f = list[i];
    if (totalAtt() >= MAX_ATT) { toast("En fazla " + MAX_ATT + " ek eklenebilir."); break; }
    if (["image/png", "image/jpeg", "image/webp", "image/gif"].indexOf(f.type) < 0) { toast("'" + f.name + "': PNG, JPEG, WEBP veya GIF kullanın."); continue; }
    if (f.size > IMG_MAX_INPUT_BYTES) { toast("'" + f.name + "' çok büyük (en fazla 40 MB)."); continue; }
    var item = { name: f.name || "resim.png", file: f, preview: URL.createObjectURL(f), status: "processing", label: "Hazırlanıyor", pct: 0 };
    state.att.images.push(item);
    renderChips();           // chip appears immediately with a blob: thumbnail
    startImage(item);        // async; does not block the composer
  }
  renderChips();
}
function routeFiles(files) {
  var imgs = files.filter(function (f) { return f.type.indexOf("image/") === 0; }), txt = files.filter(function (f) { return f.type.indexOf("image/") !== 0; });
  if (imgs.length) addImages(imgs); if (txt.length) addTextFiles(txt);
}
function renderPlusMenu() {
  var v = curModel() && curModel().vision;
  $("#plusMenu").innerHTML = '<div class="pop-title">Ekle</div>' +
    '<button type="button" role="menuitem" data-act="file">' + ico("paperclip") + '<span>Metin dosyası ekle<small>txt, md, csv, json, kod… (en fazla 200 KB)</small></span></button>' +
    '<button type="button" role="menuitem" data-act="image"' + (v ? "" : " disabled") + ">" + ico("image") + "<span>Resim ekle<small>" + (v ? "PNG, JPEG, WEBP, GIF" : "Seçili model görsel desteklemiyor") + "</small></span></button>";
  $$("#plusMenu button").forEach(function (b) { b.onclick = function () { $("#plusMenu").classList.add("hidden"); $("#plusBtn").setAttribute("aria-expanded", "false"); (b.dataset.act === "file" ? $("#fileInput") : $("#imageInput")).click(); }; });
}

// ---------- chat ----------
function stopGeneration() {
  if (!state.busy) return;
  if (state.runId) { try { fetch("/ui/api/chat/" + state.runId + "/cancel", { method: "POST", headers: { "X-Tilvar-UI": "1" }, keepalive: true }); } catch (e) {} }
  if (state.abort) state.abort.abort();
}
function thinkValue() {
  var m = curModel(); if (!m || !m.think_mode) return null;
  var v = state.think;
  if (m.think_mode === "levels") return v === "medium" || v === "high" ? v : v === "on" ? "medium" : "low";
  return v === "on" || v === "low" || v === "medium" || v === "high" ? "on" : "off";
}
async function send(text, rewind) {
  text = (text || "").trim();
  if (state.busy || (!text && !totalAtt() && !(rewind && rewind.regenerate_of))) return;
  if (uploadsPending()) { toast("Resimler henüz yüklenmedi; lütfen bekleyin."); return; }
  var files = state.att.files.slice(), images = state.att.images.slice();
  state.att = { files: [], images: [] }; renderChips();
  setBusy(true); $("#status").textContent = "";
  $$("#messages .divider").forEach(function (d) { d.remove(); }); state.divided = true;
  var userEl = rewind && rewind.userEl ? rewind.userEl : addMsg("user");
  if (!(rewind && rewind.userEl)) userEl.querySelector(".bubble").textContent = text || "Ekli dosya ve resimleri incele.";
  if (rewind && rewind.att) userEl.querySelector(".stack").insertAdjacentHTML("afterbegin", rewind.att);
  var chips = files.map(function (f) { return chipHtml({ kind: "file", name: f.name, size: f.size }); }).concat(images.map(function (i) { return chipHtml({ kind: "image", name: i.name, data_url: i.preview || i.url }); })).join("");
  if (chips) userEl.querySelector(".stack").insertAdjacentHTML("afterbegin", '<div class="att-row">' + chips + "</div>");
  var el = addMsg("assistant"), bubble = el.querySelector(".bubble"), acc = "", started = Date.now(), gotFirst = false, loading = false, timer = null;
  var wait = function () {
    if (gotFirst) return; var sec = Math.round((Date.now() - started) / 1000);
    if (images.length && !loading) { setWorking(el, "Görsel işleniyor…" + (sec >= 1 ? " " + sec + " sn" : "")); return; }
    setWorking(el, loading ? "Model yükleniyor…" + (sec >= 1 ? " (" + sec + " sn)" : "") : "Model yanıtı bekleniyor" + (sec >= 3 ? " (" + sec + " sn)" : "") + (sec >= 20 ? " — istem işleniyor olabilir" : ""));
  };
  wait(); timer = setInterval(wait, 1000);
  var first = function () { if (!gotFirst) { gotFirst = true; clearInterval(timer); setWorking(el, null); } };
  var ctl = new AbortController(); state.abort = ctl; state.runId = null;
  var m = curModel(), payload = { message: text, model: modelId(), conversation_id: state.conv, files: files.map(function (f) { return { name: f.name, content: f.content }; }), attachment_ids: images.map(function (i) { return i.id; }).filter(Boolean), images: images.filter(function (i) { return !i.id && i.data_url; }).map(function (i) { return { name: i.name, data_url: i.data_url }; }) };
  if (m && m.think_mode) payload.think = thinkValue();
  if (state.numCtx) payload.num_ctx = state.numCtx;
  if (bm.mode === "bots" && bm.sel && !state.conv) payload.bot_id = bm.sel;
  if (rewind && rewind.edit_of != null) payload.edit_of = rewind.edit_of;
  if (rewind && rewind.regenerate_of != null) payload.regenerate_of = rewind.regenerate_of;
  if (!state.conv && bm.mode !== "bots" && Array.isArray(state.convs)) {
    state.convs = [{ id: "__pending", title: (text || "Yeni sohbet").split(/\s+/).slice(0, 6).join(" "), model: modelId(), pending: true }].concat(state.convs.filter(function (c) { return c.id !== "__pending"; }));
    renderConvList(); var pl = $("#convList li.conv"); if (pl) pl.classList.add("active", "pending");
  }
  try {
    var r = await fetch("/ui/api/chat", { method: "POST", headers: { "Content-Type": "application/json", "X-Tilvar-UI": "1" }, body: JSON.stringify(payload), signal: ctl.signal });
    if (!r.ok) { var d = await r.json().catch(function () { return {}; }); throw new Error(d.detail || "Hata " + r.status); }
    var reader = r.body.getReader(), dec = new TextDecoder(), buf = "";
    while (true) {
      var chunk = await reader.read(); if (chunk.done) break;
      buf += dec.decode(chunk.value, { stream: true }); var i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        var line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
        if (line.indexOf("data:") !== 0) continue;  // ": keepalive" comments
        var ev = JSON.parse(line.slice(5));
        if (ev.type === "conversation") { if (state.convs && state.convs[0] && state.convs[0].id === "__pending") { state.convs[0].id = ev.id; } state.conv = ev.id; state.runId = ev.run_id || null; if (proj.path) { proj.locked = true; renderProjectPill(); } else renderProjectPill(); }
        else if (ev.type === "queued") { setWorking(el, "Sırada — önceki yanıt bitince başlayacak"); }
        else if (ev.type === "model") setStats({ ctx_total: ev.context });
        else if (ev.type === "loading") { loading = true; wait(); }
        else if (ev.type === "context") setStats({ ctx_used: ev.used, ctx_total: ev.total });
        else if (ev.type === "stats") { setStats({ tok_s: ev.tok_s, ctx_used: ev.ctx_used, ctx_total: ev.ctx_total }); if (!ev.final && ev.tok_s) renderFoot(el, { gen_tok_s: ev.tok_s }); }
        else if (ev.type === "thinking") { first(); var tb = thinkBox(el, ev.step), body = tb.querySelector(".think-body"); body.textContent += ev.text; body.scrollTop = body.scrollHeight; scrollDown(); }
        else if (ev.type === "delta") { first(); finishThinks(el); bubble.classList.add("cursor"); acc += ev.text; scheduleMd(bubble, function () { return acc; }); scrollDown(); }
        else if (ev.type === "reset") { acc = ""; bubble.innerHTML = ""; }
        else if (ev.type === "tool_progress") { first(); toolPrep(el, ev); scrollDown(); }
        else if (ev.type === "working") { first(); modelWorking(el, ev.seconds); }
        else if (ev.type === "tool_call") { clearPrep(el); first(); finishThinks(el); bubble = sealStep(el, bubble, acc); acc = ""; toolBox(el, ev); setWorking(el, ev.name + " aracı çalışıyor"); scrollDown(); }
        else if (handleCmdEvent(el, ev)) {}
        else if (ev.type === "tool_result") { toolResult(el, ev); if (ev.file_change) renderFileChange(el.querySelector('.tool[data-id="' + CSS.escape(ev.id) + '"]'), ev.file_change); setWorking(el, "Cevap hazırlanıyor"); }
        else if (ev.type === "summary") { addSummaryMarker(ev.text, userEl); }
        else if (ev.type === "compaction") { var bits = []; if (ev.folded) bits.push(ev.folded + " eski araç adımı tek satıra indirildi"); if (ev.shortened) bits.push(ev.shortened + " uzun mesaj kısaltıldı"); if (ev.dropped) bits.push(ev.dropped + " eski mesaj çıkarıldı"); if (bits.length) addCompaction(el, bits.join(", ")); }
        else if (ev.type === "notice") { if (/Yeniden deneniyor|özetleniyor|devam ettiriliyor/.test(ev.text)) { gotFirst = true; setWorking(el, ev.text); } else addNote(el, ev.text); }
        else if (ev.type === "stopped") { first(); if (acc) setMd(bubble, acc); collapseCodeBlocks(bubble); addNote(el, "Durduruldu", "muted"); }
        else if (ev.type === "final") {
          first(); setWorking(el, null); finishThinks(el); bubble.classList.remove("cursor"); setMd(bubble, ev.content || acc); collapseCodeBlocks(bubble); renderSources(el, ev.sources);
          if (ev.metrics) renderFoot(el, ev.metrics);
          if (ev.finish_reason === "length") addNote(el, "Cevap uzunluk sınırında kesildi.");
          else if (ev.stop_reason === "step_limit") addNote(el, "Adım sınırına ulaşıldı.", "muted");
          else if (ev.stop_reason === "loop_limit") addNote(el, "Aynı araç çağrısı tekrarlandığı için durduruldu.", "muted");
          if (ev.context) setStats({ ctx_used: ev.context.used, ctx_total: ev.context.total });
        }
        else if (ev.type === "error") { first(); setWorking(el, null); bubble.innerHTML = errLine(ev.message); }
      }
    }
  } catch (e) {
    first(); setWorking(el, null);
    if (e.name === "AbortError" && state.detached) { /* switched to another chat: the answer keeps running on the server */ }
    else if (e.name === "AbortError") { if (acc) { setMd(bubble, acc); collapseCodeBlocks(bubble); } addNote(el, "Durduruldu", "muted"); }
    else bubble.innerHTML = errLine(e.message);
  }
  clearInterval(timer); setWorking(el, null); bubble.classList.remove("cursor"); finishThinks(el); collapseCodeBlocks(bubble);
  var _stopped = !!el.querySelector(".note.muted") && /Durduruldu/.test(el.textContent);
  Array.prototype.forEach.call(el.querySelectorAll(".tool .t-state .spin"), function (sp) { var st = sp.parentNode; st.className = "t-state"; st.innerHTML = _stopped ? ico("x") + "İptal" : ico("info") + "Sonuç yok"; var res = st.closest(".tool").querySelector(".result"); if (res && res.textContent === "Bekleniyor") res.textContent = "Bu çağrı için sonuç gelmedi."; });
  state.abort = null; state.runId = null; setBusy(false); state.history = true;
  loadConversations(); scrollDown();
  if (bm.mode === "bots" && bm.sel) selectBot(bm.sel, true);
  else if (state.detached) { state.detached = false; }
  else if (state.conv && state.conv === convAtStart2(payload)) { var _cid = state.conv, _st = _stopped; (_st ? new Promise(function (r) { setTimeout(r, 700); }) : Promise.resolve()).then(function () { if (state.conv === _cid && !state.busy) openConversation(_cid).catch(function () {}); }); }
  pollRuns();
}

// ---------- models: custom picker, per-conversation settings ----------
var pick = { q: "", idx: 0, ids: [] };
var CTX_PRESETS = [[2048, "2K"], [4096, "4K"], [8192, "8K"], [16384, "16K"], [32768, "32K"], [65536, "64K"], [131072, "128K"]];
function sizeLabel(m) {
  var p = (m.parameter_size || "").replace(/\s/g, ""), g = m.size ? (m.size / 1e9).toFixed(1) + " GB" : "";
  return [p, g].filter(Boolean).join(" · ");
}
function badges(m) {
  var b = [];
  if (m.vision) b.push('<span class="cap" title="Görsel destekler">' + ico("eye") + "</span>");
  if (m.tools) b.push('<span class="cap" title="Araç çağırma destekler">' + ico("tool") + "</span>");
  if (m.think_mode) b.push('<span class="cap" title="Düşünme (reasoning) destekler">' + ico("bulb") + "</span>");
  return b.join("");
}
function closePops(except) {
  [["#modelPop", "#modelTrigger"], ["#msPop", "#msTrigger"], ["#plusMenu", "#plusBtn"]].forEach(function (p) {
    if (except === p[0]) return; $(p[0]).classList.add("hidden"); $(p[1]).setAttribute("aria-expanded", "false");
  });
}
function updateModelLabel() { var m = curModel(); $("#modelLabel").textContent = m ? m.name : (modelId() ? cleanName(modelId()) : "Model yok"); }
function pickerRows() {
  var q = pick.q.trim().toLowerCase(), ms = ((state.models && state.models.models) || []).filter(function (m) { return !q || (m.name + " " + m.id + " " + m.group).toLowerCase().indexOf(q) >= 0; });
  var order = (state.models && state.models.group_order) || [], groups = {};
  ms.forEach(function (m) { (groups[m.group] = groups[m.group] || []).push(m); });
  return order.filter(function (g) { return groups[g]; }).map(function (g) { return [g, groups[g]]; });
}
function renderPicker() {
  if (!state.models) { $("#modelList").innerHTML = '<div class="skel-picker">' + skelHtml("rows", 4) + "</div>"; return; }
  if (state.modelsErr) { errorState($("#modelList"), "Modeller yüklenemedi: " + state.modelsErr, function () { loadModels(true).then(renderPicker); }); return; }
  var cur = modelId(), html = "", ids = [];
  pickerRows().forEach(function (g) {
    html += '<div class="pop-head">' + esc(g[0]) + "</div>";
    g[1].forEach(function (m) {
      var i = ids.length; ids.push(m.id);
      html += '<button type="button" role="option" class="mrow' + (m.id === cur ? " sel" : "") + (i === pick.idx ? " hi" : "") + '" data-id="' + esc(m.id) + '" data-i="' + i + '" aria-selected="' + (m.id === cur) + '">' +
        '<span class="mname"><b>' + esc(m.name) + "</b><small>" + esc(sizeLabel(m)) + '</small></span><span class="caps">' + badges(m) + "</span>" +
        '<span class="mck">' + (m.id === cur ? ico("check") : "") + "</span></button>";
    });
  });
  var tv = tilvarInfo(), q = pick.q.trim().toLowerCase();
  if (tv && (!tv.installed || tv.installing || tv.runtime_needed) && (!q || "tilvar cayadev".indexOf(q) >= 0)) {
    html = '<div class="pop-head">CaYaDev</div>' + tilvarCardHtml(true) + html;
  }
  pick.ids = ids;
  $("#modelList").innerHTML = html || '<div class="pop-empty">Model bulunamadı.</div>';
  wireTilvarCard($("#modelList"));
  $("#modelList .mrow").forEach(function (b) {
    b.onclick = function () { selectModel(b.dataset.id, true); closePops(); };
    b.onmouseenter = function () { pick.idx = +b.dataset.i; $$("#modelList .mrow").forEach(function (x) { x.classList.toggle("hi", x === b); }); };
  });
  var hi = $("#modelList .mrow.hi"); if (hi && hi.scrollIntoView) hi.scrollIntoView({ block: "nearest" });
}
function openPicker() {
  closePops("#modelPop"); pick.q = ""; $("#modelSearch").value = "";
  var i = pick.ids.indexOf(modelId()); pick.idx = Math.max(0, i);
  $("#modelPop").classList.remove("hidden"); $("#modelTrigger").setAttribute("aria-expanded", "true");
  renderPicker(); setTimeout(function () { $("#modelSearch").focus(); }, 0);
}
function clampCtx() {
  var m = curModel(); if (!m || !state.numCtx) return;
  if (m.context_length && state.numCtx > m.context_length) state.numCtx = m.context_length;
}
function patchConv(fields) {
  if (!state.conv) return Promise.resolve();
  return api("/conversations/" + state.conv, { method: "PATCH", body: JSON.stringify(fields) }).then(function () { loadConversations(); }).catch(function (e) { toast(e.message); });
}
function selectModel(id, user) {
  state.model = id; if (user) localStorage.setItem("tilvar.model", id);
  var m = curModel(); if (m && !m.think_mode) state.think = null;
  clampCtx(); updateModelLabel(); renderThink(); renderSettings(); renderPlusMenu();
  if (m && !m.vision && state.att.images.length) { state.att.images = []; renderChips(); toast("Seçili model görsel desteklemiyor; resimler kaldırıldı."); }
  var eff = effCtx(); if (eff) setStats({ ctx_total: eff });
  if (user) { patchConv({ model: id, num_ctx: state.numCtx || null }); if (m) api("/warmup", { method: "POST", body: JSON.stringify({ model: m.id, num_ctx: effCtx() || null }) }).catch(function () {}); }
  renderInfo();
}
function effCtx() { var m = curModel(); if (!m) return 0; var v = state.numCtx || m.num_ctx_default || 0; return m.context_length ? Math.min(v, m.context_length) : v; }
function restoreSettings(c) {
  state.convAuto = c.auto_commands === null || c.auto_commands === undefined ? null : !!c.auto_commands;
  var list = (state.models && state.models.models) || [], want = c.model, ok = list.some(function (m) { return m.id === want; });
  if (!ok) {
    var def = (state.models && state.models.default) || ""; state.model = def;
    if (want && want !== def) toast("Bu sohbetin modeli (" + cleanName(want) + ") artık yüklü değil; varsayılan model seçildi.");
  } else state.model = want;
  state.think = c.think || null; state.numCtx = c.num_ctx || null;
  clampCtx(); updateModelLabel(); renderThink(); renderSettings(); renderPlusMenu(); var eff = effCtx(); if (eff) setStats({ ctx_total: eff });
}
function resetSettingsForNewChat() {
  var list = (state.models && state.models.models) || [], last = localStorage.getItem("tilvar.model");
  state.model = list.some(function (m) { return m.id === last; }) ? last : ((state.models && state.models.default) || "");
  state.think = null; state.numCtx = null; updateModelLabel(); renderThink(); renderSettings(); renderPlusMenu();
}
// thinking-effort control (next to the picker and inside "Model ayarları")
function thinkHtml(m) {
  var v = thinkValue(), opts = m.think_mode === "levels" ? [["low", "Düşük"], ["medium", "Orta"], ["high", "Yüksek"]] : [["off", "Kapalı"], ["on", "Açık"]];
  return '<span class="think-ico" title="Düşünme çabası">' + ico("bulb") + '</span><div class="seg" role="radiogroup" aria-label="Düşünme">' +
    opts.map(function (o) { return '<button type="button" role="radio" aria-checked="' + (o[0] === v) + '" class="' + (o[0] === v ? "on" : "") + '" data-v="' + o[0] + '">' + o[1] + "</button>"; }).join("") + "</div>";
}
function wireThink(root) {
  root.querySelectorAll(".seg button").forEach(function (b) { b.onclick = function () { state.think = b.dataset.v; renderThink(); renderSettings(); patchConv({ think: state.think }); }; });
}
function renderThink() {
  var m = curModel(), box = $("#thinkCtl");
  if (!m || !m.think_mode) { box.classList.add("hidden"); box.innerHTML = ""; return; }
  box.classList.remove("hidden"); box.innerHTML = thinkHtml(m); wireThink(box);
}
// "Model ayarları" popover: header, Düşünme (segmented), Bağlam (log slider + presets)
var loadedInfo = { at: 0, models: [] };
function refreshLoaded() {
  if (Date.now() - loadedInfo.at < 3000) return Promise.resolve();
  loadedInfo.at = Date.now();
  return api("/loaded").then(function (d) { loadedInfo.models = (d && d.models) || []; }).catch(function () {});
}
function loadedCtx(m) {
  var hit = loadedInfo.models.filter(function (x) { return x.id === m.id || x.name === m.backend_model; })[0];
  return hit ? (+hit.context_length || 0) : 0;
}
function ctxSteps(m) {
  var max = (m && m.context_length) || 131072, out = [], v = 2048;
  if (max < 2048) return [Math.max(512, max)];
  while (v < max) { out.push(v); v *= 2; }
  out.push(max);
  return out;
}
function nearestStep(steps, v) {
  var bi = 0; steps.forEach(function (s, i) { if (Math.abs(Math.log(s) - Math.log(v)) < Math.abs(Math.log(steps[bi]) - Math.log(v))) bi = i; });
  return bi;
}
function fmtMem(b) {
  var mb = b / 1048576;
  if (mb >= 1024) return (mb / 1024).toFixed(1).replace(".", ",") + " GB";
  return (mb >= 100 ? Math.round(mb) : mb.toFixed(0)) + " MB";
}
function kvText(m, v) {
  if (!m.kv_bytes_per_token) return "";
  return "KV önbelleği ≈ " + fmtMem(m.kv_bytes_per_token * v) + " (f16)";
}
function paintRange(rg) {
  var pct = rg.max > 0 ? (rg.value / rg.max) * 100 : 0;
  rg.style.setProperty("--pct", pct + "%");
}
function renderSettings() {
  var m = curModel(), box = $("#msPop"); if (!m) { box.innerHTML = '<div class="pop-empty">Model seçilmedi.</div>'; return; }
  var active = document.activeElement && box.contains(document.activeElement) ? document.activeElement.id : "";
  var max = m.context_length || 131072, v = effCtx();
  var html = '<div class="ms-head"><div class="ms-title"><b>' + esc(m.name) + '</b><small>' + esc(sizeLabel(m)) + '</small><span class="caps">' + badges(m) + '</span></div>' +
    '<button type="button" class="ms-close" id="msClose" aria-label="Kapat" title="Kapat">' + ico("x") + "</button></div>";
  if (m.think_mode) html += '<div class="ms-sec"><div class="ms-cap">Düşünme</div><div class="think-ctl inpop">' + thinkHtml(m) + "</div></div>";
  if (m.kind === "ollama" || m.kind === "mock") {
    var steps = ctxSteps(m), idx = nearestStep(steps, v), lc = loadedCtx(m);
    var ticks = steps.map(function (s, i) { return '<i style="left:' + (steps.length > 1 ? (i / (steps.length - 1)) * 100 : 0) + '%"></i>'; }).join("");
    html += '<div class="ms-sec"><div class="ms-row"><span class="ms-cap">Bağlam penceresi</span><b class="ms-val" id="ctxVal">' + fmtK(v) + "</b>" +
      '<span class="ms-info" tabindex="0" role="img" aria-label="Eşik aşılırsa eski konuşma otomatik özetlenir." data-tip="Eşik aşılırsa eski konuşma otomatik özetlenir.">' + ico("info") + "</span></div>" +
      '<div class="ms-max">Model üst sınırı: ' + fmtK(max) + "</div>" +
      '<div class="ctx-slider"><input type="range" id="ctxRange" min="0" max="' + (steps.length - 1) + '" step="1" value="' + idx + '" aria-label="Bağlam penceresi (num_ctx)" aria-valuetext="' + fmtK(steps[idx]) + '"><div class="ctx-ticks" aria-hidden="true">' + ticks + "</div></div>" +
      '<div class="ctx-presets" role="group" aria-label="Hazır bağlam değerleri">' + steps.map(function (s) { return '<button type="button" class="pre' + (s === v ? " on" : "") + '" data-v="' + s + '">' + fmtK(s) + "</button>"; }).join("") + "</div>" +
      '<div class="ms-note" id="kvNote">' + esc(kvText(m, v)) + "</div>" +
      '<div class="ms-note ms-reload' + (lc && lc !== v ? "" : " hidden") + '" id="reloadNote">Değişiklik modeli yeniden yükler (şu an yüklü: ' + (lc ? fmtK(lc) : "") + ").</div></div>";
  }
  box.innerHTML = html; wireThink(box);
  box.querySelector("#msClose").onclick = function () { closePops(); $("#msTrigger").focus(); };
  var rg = box.querySelector("#ctxRange");
  if (rg) {
    var steps2 = ctxSteps(m);
    paintRange(rg);
    rg.oninput = function () {
      var nv = steps2[+rg.value]; paintRange(rg);
      box.querySelector("#ctxVal").textContent = fmtK(nv); rg.setAttribute("aria-valuetext", fmtK(nv));
      box.querySelector("#kvNote").textContent = kvText(m, nv);
      box.querySelectorAll(".pre").forEach(function (b) { b.classList.toggle("on", +b.dataset.v === nv); });
    };
    rg.onchange = function () { setCtx(steps2[+rg.value]); };
    box.querySelectorAll(".pre").forEach(function (b) { b.onclick = function () { setCtx(+b.dataset.v); }; });
  }
  if (active) { var el = box.querySelector("#" + active); if (el) el.focus(); }
}
function setCtx(v) {
  var m = curModel(); if (m && m.context_length) v = Math.min(v, m.context_length);
  state.numCtx = v; setStats({ ctx_total: v }); renderSettings(); patchConv({ num_ctx: v });
}

// ---------- CaYaDev Tilvar otomatik indirme ve yönetim ----------
var tilvarPollTimer = null;
function tilvarInfo() { return (state.models && state.models.tilvar) || null; }
function fmtMb(bytes) { return ((bytes || 0) / (1024 * 1024)).toFixed(1) + " MB"; }
function tilvarCardHtml(compact) {
  var tv = tilvarInfo();
  if (!tv) return "";
  var pct = Math.max(0, Math.min(100, +(tv.percent || 0)));
  var modelBytes = tv.model_bytes || tv.size_bytes || 0;
  var rtBytes = tv.runtime_bytes || 0;
  var rtNeeded = !!tv.runtime_needed;
  var rtInstalled = !!tv.runtime_installed;
  var downloadTotal = (tv.installed ? 0 : modelBytes) + (rtNeeded ? rtBytes : 0);
  var statusLabel = "Yüklü";
  if (tv.installing) {
    if (tv.state === "extracting") statusLabel = "Açılıyor…";
    else if (tv.state === "verifying") statusLabel = "Doğrulanıyor…";
    else statusLabel = tv.phase === "runtime" ? "Paketler indiriliyor…" : "Model indiriliyor…";
  } else if (!tv.installed) {
    statusLabel = fmtMb(downloadTotal || modelBytes);
  } else if (rtNeeded) {
    statusLabel = "Paket gerekli";
  }
  var head = '<div class="tv-head"><div><strong>' + esc(tv.display_name || "Tilvar v1") + '</strong>' +
    '<span class="pill">CaYaDev · ' + esc(tv.parameter_size || "183M") + '</span></div>' +
    '<small class="muted">' + esc(statusLabel) + '</small></div>';
  var body = "";
  if (tv.installing) {
    var phaseText = tv.phase === "runtime" ? "Çalışma paketleri" : "Model";
    var detail = "";
    if (tv.state === "extracting") {
      detail = phaseText + " açılıyor… (" + (tv.current_file || "") + ")";
    } else if (tv.state === "verifying") {
      detail = phaseText + " SHA-256 doğrulanıyor…" + (tv.current_file ? " (" + tv.current_file + ")" : "");
    } else {
      detail = phaseText + " · " + pct.toFixed(1) + "% · " + fmtMb(tv.downloaded_bytes) + " / " + fmtMb(tv.total_bytes) + (tv.current_file ? " (" + tv.current_file + ")" : "");
    }
    body = '<div class="tv-bar"><div class="tv-fill" style="width:' + pct + '%"></div></div>' +
      '<div class="tv-meta"><span>' + esc(detail) + '</span>' +
      '<button type="button" class="btn small tv-cancel">İptal</button></div>';
  } else if (tv.installed) {
    if (compact && tv.runtime_ready) return "";
    var isDef = state.settings && state.settings.config && state.settings.config.default_model === "tilvar";
    if (!tv.runtime_ready && rtNeeded) {
      body = '<div class="desc">Tilvar modeli yüklü (' + esc(fmtMb(modelBytes)) + '), çalıştırmak için çalışma paketleri (' + esc(fmtMb(rtBytes)) + ') indirilecek.</div>' +
        '<div class="tv-actions">' +
        '<button type="button" class="btn small primary tv-install">Çalışma paketlerini indir</button>' +
        '<button type="button" class="btn small danger tv-remove">Kaldır</button></div>';
    } else {
      body = '<div class="desc">Yerel olarak kurulu (' + esc(fmtMb(modelBytes)) + (tv.device ? ", " + esc(tv.device.toUpperCase()) : "") + '). Harici sunucu gerektirmez; sohbet, düşünme ve araç çağırma destekler.</div>' +
        '<div class="tv-actions">' +
        '<button type="button" class="btn small primary tv-select">Seç</button>' +
        (isDef ? '<span class="pill">Varsayılan</span>' : '<button type="button" class="btn small tv-default">Varsayılan yap</button>') +
        '<button type="button" class="btn small tv-reinstall">Yeniden indir / Güncelle</button>' +
        '<button type="button" class="btn small danger tv-remove">Kaldır</button>' +
        (rtInstalled ? '<button type="button" class="btn small danger tv-remove-all">Model + paketleri kaldır</button>' : '') + '</div>';
    }
  } else {
    var sizeDesc = rtNeeded && rtBytes > 0
      ? "Model ~" + fmtMb(modelBytes) + " + çalışma paketleri ~" + fmtMb(rtBytes)
      : fmtMb(modelBytes);
    body = '<div class="desc">CaYaDev\'in sıfırdan eğittiği yerel Türkçe/İngilizce dil modeli (' + esc(sizeDesc) + '). Tek tıkla indirilir, SHA-256 ile doğrulanır ve otomatik kurulur.</div>' +
      '<div class="tv-actions"><button type="button" class="btn small primary tv-install">Tilvar modelini indir</button>' +
      (!compact && rtInstalled ? '<button type="button" class="btn small danger tv-remove-rt">Çalışma paketlerini kaldır</button>' : '') + '</div>';
  }
  var warn = !tv.runtime_ready && tv.runtime_hint ? '<div class="tv-err">' + esc(tv.runtime_hint) + '</div>' : "";
  var err = tv.error ? '<div class="tv-err">' + esc(tv.error) + '</div>' : "";
  var cancelled = !tv.installing && (!tv.installed || rtNeeded) && tv.state === "cancelled"
    ? '<div class="muted" style="font-size:12px;margin-top:6px">İndirme iptal edildi. Tekrar tıklayınca kaldığı yerden devam eder.</div>' : "";
  return '<div class="tv-card' + (compact ? " compact" : "") + '">' + head + body + warn + err + cancelled + '</div>';
}
function wireTilvarCard(root) {
  if (!root) return;
  root.querySelectorAll(".tv-install").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); startTilvarInstall(false); }; });
  root.querySelectorAll(".tv-reinstall").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); startTilvarInstall(true); }; });
  root.querySelectorAll(".tv-cancel").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); cancelTilvarInstall(); }; });
  root.querySelectorAll(".tv-remove").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); removeTilvarModel(false); }; });
  root.querySelectorAll(".tv-remove-all").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); removeTilvarModel(true); }; });
  root.querySelectorAll(".tv-remove-rt").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); removeTilvarRuntime(); }; });
  root.querySelectorAll(".tv-default").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); setTilvarDefault(); }; });
  root.querySelectorAll(".tv-select").forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation(); selectModel("tilvar", true); closePops(); toast("Model: Tilvar v1"); }; });
}
function refreshTilvarViews() {
  if (!$("#modelPop").classList.contains("hidden")) renderPicker();
  if (!$("#settings").classList.contains("hidden")) renderModelsTab();
  if ($("#messages .empty")) showEmpty();
  if (!$("#info").classList.contains("hidden") && infoTab === "modeller") renderInfo();
}
function ensureTilvarPoll() {
  var tv = tilvarInfo();
  if (tv && tv.installing) {
    if (tilvarPollTimer) return;
    tilvarPollTimer = setInterval(async function () {
      try {
        var st = await api("/tilvar/status");
        if (state.models) state.models.tilvar = st;
        if (!st.installing) {
          clearInterval(tilvarPollTimer); tilvarPollTimer = null;
          if (st.installed && st.runtime_ready) {
            toast("Tilvar indirildi ve kullanıma hazır!");
            await loadModels(true);
            selectModel("tilvar", true);
          } else if (st.error) {
            toast("Tilvar indirme hatası: " + st.error);
          }
          refreshTilvarViews();
          return;
        }
        refreshTilvarViews();
      } catch (e) { clearInterval(tilvarPollTimer); tilvarPollTimer = null; }
    }, 500);
  } else if (tilvarPollTimer) {
    clearInterval(tilvarPollTimer); tilvarPollTimer = null;
  }
}
async function startTilvarInstall(force) {
  try {
    var st = await api("/tilvar/install", { method: "POST", body: JSON.stringify({ force: !!force }) });
    if (state.models) state.models.tilvar = st;
    toast(force ? "Tilvar yeniden indiriliyor…" : "Tilvar indiriliyor…");
    refreshTilvarViews();
    ensureTilvarPoll();
  } catch (e) { toast(e.message); }
}
async function cancelTilvarInstall() {
  try {
    var st = await api("/tilvar/cancel", { method: "POST" });
    if (state.models) state.models.tilvar = st;
    toast("İndirme iptal edildi");
    refreshTilvarViews();
  } catch (e) { toast(e.message); }
}
async function removeTilvarModel(includeRuntime) {
  try {
    var url = "/tilvar" + (includeRuntime ? "?remove_runtime=true" : "");
    var st = await api(url, { method: "DELETE" });
    if (state.models) state.models.tilvar = st;
    toast(includeRuntime ? "Tilvar ve çalışma paketleri kaldırıldı" : "Tilvar kaldırıldı");
    await loadModels(true);
    refreshTilvarViews();
  } catch (e) { toast(e.message); }
}
async function removeTilvarRuntime() {
  try {
    var st = await api("/tilvar/runtime", { method: "DELETE" });
    if (state.models) state.models.tilvar = st;
    toast("Tilvar çalışma paketleri kaldırıldı");
    await loadModels(true);
    refreshTilvarViews();
  } catch (e) { toast(e.message); }
}
async function setTilvarDefault() {
  try {
    await api("/tilvar/default", { method: "POST" });
    toast("Tilvar varsayılan model yapıldı");
    await refreshSettings();
    await loadModels(true);
  } catch (e) { toast(e.message); }
}

async function loadModels(refresh) {
  try {
    var d = await api("/models" + (refresh ? "?refresh=true" : "")); state.models = d; state.modelsErr = null;
    var list = d.models, last = localStorage.getItem("tilvar.model");
    if (!state.model || !list.some(function (m) { return m.id === state.model; })) state.model = list.some(function (m) { return m.id === last; }) ? last : d.default;
    var bad = Object.keys(d.endpoint_status || {}).filter(function (k) { return d.endpoint_status[k] !== "ok"; });
    $("#status").textContent = bad.length ? "Ulaşılamayan uç nokta: " + bad.join(", ") : "";
  } catch (e) { state.modelsErr = e.message; if (!state.models) state.models = { models: [], endpoint_status: {} }; toast(e.message); }
  updateModelLabel(); renderThink(); renderSettings(); renderPlusMenu(); renderInfo();
  if ($("#messages .empty")) showEmpty();
  ensureTilvarPoll();
  var eff = effCtx(); if (eff && !state.stats) setStats({ ctx_total: eff });
}
function onModelChanged(warm) { renderThink(); renderSettings(); renderPlusMenu(); }

// ---------- command palette (Ctrl+K) ----------
var pal = { q: "", idx: 0, items: [], mode: "" };
function palItems() {
  var q = pal.q.trim().toLowerCase(), has = function (t) { return !q || String(t).toLowerCase().indexOf(q) >= 0; }, out = [];
  if (pal.mode === "shortcuts") {
    [["Ara / komut paleti", "Ctrl + K"], ["Mesajı gönder", "Enter"], ["Yeni satır", "Shift + Enter"], ["Üretimi durdur", "Esc"], ["Paleti / pencereyi kapat", "Esc"]].forEach(function (x) { out.push({ g: "Klavye kısayolları", icon: "keyboard", t: x[0], sub: x[1], none: true }); });
    return out;
  }
  state.convs.filter(function (c) { return has(c.title + " " + (c.preview || "") + " " + (c.model || "")); }).slice(0, 8).forEach(function (c) {
    out.push({ g: "Sohbetler", icon: "chat", t: c.title, sub: cleanName(c.model || ""), run: function () { openConversation(c.id); closeSide(); } });
  });
  ((state.models && state.models.models) || []).filter(function (m) { return has(m.name + " " + m.group); }).slice(0, 8).forEach(function (m) {
    out.push({ g: "Modeller", icon: "cpu", t: m.name, sub: sizeLabel(m), run: function () { selectModel(m.id, true); toast("Model: " + m.name); } });
  });
  [["Yeni sohbet", "plus", "Boş bir sohbet başlat", function () { newChat(); closeSide(); }],
   ["Ayarlar", "sliders", "Modeller, araçlar, anahtarlar, ajan", function () { openSettings(); }],
   ["MCP bağla", "plug", "Yerel araç sunucularını bağla", function () { openMcpModal(); }],
   ["Model listesini yenile", "refresh", "Ollama'da yüklü modelleri yeniden oku", function () { loadModels(true); }],
   ["Bilgi panelini aç/kapat", "panel", "Sağ paneli göster veya gizle", function () { setInfo($("#info").classList.contains("hidden")); }],
   ["Klavye kısayolları", "keyboard", "Ctrl+K, Enter, Esc…", function () { pal.mode = "shortcuts"; pal.q = ""; $("#palInput").value = ""; renderPalette(); }, true]
  ].filter(function (a) { return has(a[0] + " " + a[2]); }).forEach(function (a) { out.push({ g: "Eylemler", icon: a[1], t: a[0], sub: a[2], run: a[3], keep: a[4] }); });
  return out;
}
function renderPalette() {
  pal.items = palItems(); if (pal.idx >= pal.items.length) pal.idx = Math.max(0, pal.items.length - 1);
  var html = "", last = "";
  pal.items.forEach(function (it, i) {
    if (it.g !== last) { html += '<div class="pop-head">' + esc(it.g) + "</div>"; last = it.g; }
    html += '<button type="button" role="option" class="prow' + (i === pal.idx ? " hi" : "") + '" data-i="' + i + '">' + ico(it.icon) + '<span class="ptxt"><b>' + esc(it.t) + "</b>" + (it.sub ? "<small>" + esc(it.sub) + "</small>" : "") + "</span></button>";
  });
  var list = $("#palList"); list.innerHTML = html || '<div class="pop-empty">Sonuç bulunamadı.</div>';
  list.querySelectorAll(".prow").forEach(function (b) {
    b.onmouseenter = function () { pal.idx = +b.dataset.i; list.querySelectorAll(".prow").forEach(function (x) { x.classList.toggle("hi", x === b); }); };
    b.onclick = function () { palRun(+b.dataset.i); };
  });
  var hi = list.querySelector(".prow.hi"); if (hi && hi.scrollIntoView) hi.scrollIntoView({ block: "nearest" });
}
function palRun(i) {
  var it = pal.items[i]; if (!it || it.none) return;
  if (!it.keep) closePalette();
  it.run();
}
function openPalette() { closePops(); pal = { q: "", idx: 0, items: [], mode: "" }; $("#palette").classList.remove("hidden"); $("#palInput").value = ""; renderPalette(); setTimeout(function () { $("#palInput").focus(); }, 0); }
function closePalette() { $("#palette").classList.add("hidden"); }

// ---------- MCP connect screen ----------
var mcp = { data: null, cat: "Tümü", q: "", open: null };
async function openMcpModal() {
  closePops(); $("#mcpModal").classList.remove("hidden");
  var _mb = $("#mcpBox"), _st = mcp.data ? function () {} : delayedSkel(_mb, "rows", 6);
  try { mcp.data = await api("/mcp/presets"); _st(); } catch (e) { _st(); errorState(_mb, "MCP kataloğu yüklenemedi: " + e.message, openMcpModal); return; }
  mcp.cat = "Tümü"; mcp.q = ""; mcp.open = null; renderMcp();
}
function closeMcpModal() { $("#mcpModal").classList.add("hidden"); }
function mcpItem(p) {
  var on = p.added, rtOk = p.runtime_available, desc = rtOk ? p.description : (p.runtime === "npx" ? "Node.js (npx) bulunamadı" : "uv (uvx) bulunamadı") + " — önce kurun, sonra uygulamayı yeniden başlatın.";
  var btn = !rtOk ? '<button type="button" class="pill-btn" disabled title="' + esc(p.runtime_hint) + '">Kurulum gerekli</button>' :
    on ? '<button type="button" class="pill-btn on mcp-remove" data-id="' + esc(p.id) + '" aria-label="' + esc(p.title) + ' bağlantısını kaldır"><span class="l1">' + ico("check") + "Bağlı</span><span class=\"l2\">Kaldır</span></button>" :
    '<button type="button" class="pill-btn mcp-connect" data-id="' + esc(p.id) + '">Bağlan</button>';
  var form = "";
  if (mcp.open === p.id && !on && p.fields.length) {
    form = '<div class="mcp-form">' + p.fields.map(function (f) { return '<label>' + esc(f.label) + (f.required ? " *" : "") + '<input name="' + esc(f.name) + '" value="' + esc(f.default || "") + '" ' + (f.secret ? 'type="password" autocomplete="off" ' : "") + 'placeholder="' + esc(f.placeholder || "") + '"></label>'; }).join("") +
      '<button type="button" class="pill-btn go mcp-go" data-id="' + esc(p.id) + '">Bağlan</button></div>';
  }
  return '<div class="mcp-item' + (rtOk ? "" : " off") + '"><div class="mcp-row"><span class="tile">' + ico(p.icon) + '</span><div class="mtxt"><b>' + esc(p.title) + '</b><small class="' + (rtOk ? "" : "warn") + '" title="' + esc(desc) + '">' + esc(desc) + "</small></div>" + btn + "</div>" + form + "</div>";
}
function renderMcp() {
  var d = mcp.data, box = $("#mcpBox"), q = mcp.q.trim().toLowerCase(), cats = ["Tümü"].concat(d.categories || []);
  var local = d.presets.filter(function (p) { return p.local; });
  var connected = local.filter(function (p) { return p.added && p.enabled; });
  var shown = local.filter(function (p) { return (mcp.cat === "Tümü" || p.category === mcp.cat) && (!q || (p.title + " " + p.description).toLowerCase().indexOf(q) >= 0); });
  var stack = connected.slice(0, 4).map(function (p) { return '<span class="st-ico">' + ico(p.icon) + "</span>"; }).join("");
  var secs = (mcp.cat === "Tümü" ? d.categories : [mcp.cat]).map(function (c) {
    var items = shown.filter(function (p) { return p.category === c; }); if (!items.length) return "";
    return '<section class="mcp-sec"><div class="sec-head"><h3>' + esc(c) + "</h3>" + (mcp.cat === "Tümü" ? '<a href="#" class="see-all" data-cat="' + esc(c) + '">Tümünü gör</a>' : "") + '</div><div class="mcp-grid">' + items.map(mcpItem).join("") + "</div></section>";
  }).join("");
  var rts = d.runtimes || {}, miss = ["npx", "uvx"].filter(function (k) { return rts[k] && !rts[k].available; });
  box.innerHTML = '<div class="mcp-head"><h2>Araç bağla</h2><span class="conn-pill" title="Bağlı yerel araç sunucuları"><span class="stk">' + stack + "</span>" + connected.length + ' bağlı</span><button class="icon-btn" id="mcpClose" aria-label="Kapat">' + ico("x") + "</button></div>" +
    '<div class="mcp-search">' + ico("search") + '<input id="mcpSearch" type="text" placeholder="Araçlarda ara" aria-label="Araçlarda ara" autocomplete="off" value="' + esc(mcp.q) + '"></div>' +
    '<div class="chips-row" role="tablist">' + cats.map(function (c) { return '<button type="button" role="tab" class="cchip' + (c === mcp.cat ? " on" : "") + '" data-cat="' + esc(c) + '" aria-selected="' + (c === mcp.cat) + '">' + esc(c) + "</button>"; }).join("") + "</div>" +
    (miss.length ? '<div class="mcp-warn">' + ico("alert") + "<span>" + miss.map(function (k) { return k === "npx" ? "Node.js (npx) bulunamadı: nodejs.org adresinden LTS sürümünü kurun." : "uv (uvx) bulunamadı: 'winget install --id=astral-sh.uv -e' ile kurun."; }).join(" ") + " Kurulumdan sonra uygulamayı yeniden başlatın.</span></div>" : "") +
    '<div class="mcp-body">' + (secs || '<div class="pop-empty">Eşleşen araç yok.</div>') + '</div><div class="mcp-foot">Bu araçlar bilgisayarınızda yerel olarak çalışır (npx / uvx). Bağlandığında etkinleştirilir; Kaldır ile yapılandırmadan silinir.</div>';
  $("#mcpClose").onclick = closeMcpModal;
  var inp = $("#mcpSearch"); inp.oninput = function () { mcp.q = inp.value; var pos = inp.selectionStart; renderMcp(); var n = $("#mcpSearch"); n.focus(); n.setSelectionRange(pos, pos); };
  box.querySelectorAll(".cchip").forEach(function (b) { b.onclick = function () { mcp.cat = b.dataset.cat; renderMcp(); }; });
  box.querySelectorAll(".see-all").forEach(function (a) { a.onclick = function (e) { e.preventDefault(); mcp.cat = a.dataset.cat; renderMcp(); }; });
  box.querySelectorAll(".mcp-connect").forEach(function (b) { b.onclick = function () {
    var p = d.presets.filter(function (x) { return x.id === b.dataset.id; })[0];
    if (p.fields.some(function (f) { return f.required; })) { mcp.open = p.id; renderMcp(); var f = box.querySelector(".mcp-form input"); if (f) f.focus(); } else mcpConnect(p.id, {});
  }; });
  box.querySelectorAll(".mcp-go").forEach(function (b) { b.onclick = function () { var f = {}; b.closest(".mcp-form").querySelectorAll("input").forEach(function (i) { f[i.name] = i.value; }); mcpConnect(b.dataset.id, f); }; });
  box.querySelectorAll(".mcp-remove").forEach(function (b) { b.onclick = async function () {
    try { await api("/mcp/presets/" + b.dataset.id, { method: "DELETE" }); toast("Bağlantı kaldırıldı"); mcp.data = await api("/mcp/presets"); renderMcp(); renderInfo(); } catch (e) { toast(e.message); }
  }; });
}
async function mcpConnect(id, fields) {
  try { await api("/mcp/presets/" + id, { method: "POST", body: JSON.stringify({ fields: fields }) }); toast("Bağlandı; sunucu arka planda başlatılıyor"); mcp.open = null; mcp.data = await api("/mcp/presets"); renderMcp(); renderInfo(); }
  catch (e) { toast(e.message); }
}

// ---------- info panel ----------
var infoTab = "genel";
async function renderInfo() {
  if ($("#info").classList.contains("hidden")) return;
  var body = $("#infoBody"), row = function (icon, title, sub, dot) {
    return '<div class="irow"><span class="t-ico">' + ico(icon) + '</span><div class="txt"><b>' + esc(title) + "</b><small>" + esc(sub) + "</small></div>" + (dot ? '<span class="dot ' + dot + '"></span>' : "") + "</div>";
  };
  try {
    var s = state.settings = await api("/settings"), m = state.models || (await api("/models")), cur = modelId(), keys = await api("/keys");
    if (infoTab === "genel") {
      var cm = (m.models || []).filter(function (x) { return x.id === cur; })[0], caps = [];
      if (cm) { if (cm.vision) caps.push("görsel"); if (cm.thinking) caps.push("düşünme"); if (cm.tools === false) caps.push("araç yok (metin biçimi)"); else if (cm.tools) caps.push("araç"); }
      body.innerHTML = row("cpu", cm ? (cm.display_name || cm.id) : "Model yok", cm ? (caps.join(", ") || "Seçili model") + (cm.context_length ? " · bağlam " + fmtK(cm.context_length) : "") : "Model seçilmedi") +
        row("tool", s.tools.filter(function (t) { return t.enabled; }).length + " sunucu aracı etkin", "Toplam " + s.tools.length + " araç tanımlı") +
        row("plug", Object.keys(s.mcp_status || {}).length + " MCP sunucusu", "Ayarlardan eklenebilir") +
        row("key", keys.length + " API anahtarı", "Dış hizmetler /v1 uç noktasını kullanır") +
        row("shield", "Yerel erişim", "Bu arayüz sadece bu bilgisayardan açılır");
    } else if (infoTab === "araclar") {
      body.innerHTML = s.tools.map(function (t) { return row(toolIco(t.name), t.name, t.sensitive ? "Kişisel veri, sadece yerel" : t.description.slice(0, 60), t.enabled ? "on" : "off"); }).join("") || '<div class="muted">Araç yok.</div>';
    } else {
      var tv = tilvarInfo(), tvBlock = (tv && (!tv.installed || tv.installing)) ? tilvarCardHtml(true) : "";
      body.innerHTML = tvBlock + ((m.models || []).map(function (x) { return row("cpu", x.display_name || x.id, x.endpoint + (x.discovered ? " (otomatik)" : "") + (x.context_length ? " · " + fmtK(x.context_length) : ""), x.id === cur ? "on" : ""); }).join("") || (tvBlock ? "" : '<div class="muted">Model yok.</div>'));
      wireTilvarCard(body);
    }
  } catch (e) { body.innerHTML = '<div class="muted">' + esc(e.message) + "</div>"; }
}

// ---------- settings helpers ----------
function field(label, name, value, extra, cls) { return '<label' + (cls ? ' class="' + cls + '"' : "") + ">" + label + '<input name="' + name + '" value="' + esc(value == null ? "" : value) + '" ' + (extra || "") + "></label>"; }
function numField(label, name, value, step) { return field(label, name, value, 'type="number" step="' + (step || "any") + '"'); }
function selectField(label, name, opts, cur, extra) { return "<label>" + label + '<select name="' + name + '" ' + (extra || "") + ">" + opts.map(function (o) { var v = Array.isArray(o) ? o[0] : o, t = Array.isArray(o) ? o[1] : o; return '<option value="' + esc(v) + '"' + (String(v) === String(cur) ? " selected" : "") + ">" + esc(t) + "</option>"; }).join("") + "</select></label>"; }
var YESNO = [["true", "Evet"], ["false", "Hayır"]];
var TRI = [["", "Otomatik"], ["true", "Açık"], ["false", "Kapalı"]];
function readInputs(card) {
  var o = {};
  card.querySelectorAll("input,select,textarea").forEach(function (i) {
    if (!i.name) return; var v = i.value;
    if (i.type === "number") o[i.name] = v === "" ? null : +v;
    else if (i.dataset.tri !== undefined) o[i.name] = v === "" ? null : v === "true";
    else o[i.name] = v === "true" ? true : v === "false" ? false : v;
  });
  return o;
}
async function openSettings() {
  $("#settings").classList.remove("hidden");
  var tabs = ["#tab-models", "#tab-tools", "#tab-mcp", "#tab-keys", "#tab-agent"].map(function (s) { return $(s); });
  var stops = state.settings ? [] : tabs.map(function (t) { return delayedSkel(t, "rows", 5); });
  try { await refreshSettings(); stops.forEach(function (f) { f(); }); }
  catch (e) { stops.forEach(function (f) { f(); }); errorState(tabs[0], "Ayarlar yüklenemedi: " + e.message, openSettings); }
}
async function refreshSettings() { state.settings = await api("/settings"); renderModelsTab(); renderToolsTab(); await renderMcpTab(); await renderKeysTab(); renderAgentTab(); }

function renderModelsTab() {
  var c = state.settings.config, ad = state.settings.adapters;
  var epCard = function (e) {
    return '<div class="card ep"><div class="row">' + field("Kimlik", "id", e.id) + selectField("Tür", "type", ["ollama", "openai", "tilvar", "tilvar_local", "mock"], e.type) + field("Adres (base URL)", "base_url", e.base_url, "", "grow") + field("API anahtarı (opsiyonel)", "api_key", e.api_key) +
      '</div><div class="row">' + selectField("Yüklü modelleri otomatik listele", "auto_discover", YESNO, String(!!e.auto_discover)) + field("Önek", "discover_prefix", e.discover_prefix) + selectField("Araç biçimi (adapter)", "adapter", ad, e.adapter) +
      '<button type="button" class="btn small danger rm">' + ico("trash") + "Kaldır</button></div>" +
      '<details class="adv"><summary>' + ico("sliders") + 'Bağlantı, bellek ve dayanıklılık ayarları</summary><div class="row">' +
      numField("Bağlanma zaman aşımı (sn)", "connect_timeout", e.connect_timeout) + numField("İlk token bekleme (sn)", "first_token_timeout", e.first_token_timeout) + numField("Token arası sessizlik (sn)", "idle_timeout", e.idle_timeout) + "</div>" +
      '<div class="row">' + numField("Yeniden deneme sayısı", "max_retries", e.max_retries, 1) + numField("Geri çekilme (sn)", "retry_backoff", e.retry_backoff) + field("Modeli bellekte tut (keep_alive)", "keep_alive", e.keep_alive) + numField("Bağlam penceresi (num_ctx)", "num_ctx", e.num_ctx, 1) + "</div>" +
      '<div class="row">' + selectField("Düşünme (reasoning) modelleri", "think", TRI, e.think == null ? "" : String(e.think), "data-tri") + selectField("Başlangıçta ısıt", "warmup_on_start", YESNO, String(!!e.warmup_on_start)) + selectField("Model seçilince ısıt", "warmup_on_select", YESNO, String(e.warmup_on_select !== false)) + "</div></details></div>";
  };
  var mCard = function (m) {
    return '<div class="card md"><div class="row">' + field("Model kimliği (API adı)", "id", m.id) + field("Uç nokta", "endpoint", m.endpoint) + field("Sunucudaki model adı", "model", m.model) + field("Görünen ad", "display_name", m.display_name) +
      selectField("Araç biçimi (adapter)", "adapter", ad, m.adapter) + '<button type="button" class="btn small danger rm">' + ico("trash") + "Kaldır</button></div></div>";
  };
  var t = $("#tab-models");
  t.innerHTML = '<h3>CaYaDev Tilvar (yerel model)</h3>' + tilvarCardHtml(false) +
    '<p class="lead">Ollama uç noktasında otomatik listeleme açıksa yüklü tüm modeller (ollama list) model seçicide görünür. "auto" adapter, Ollama\'nın bildirdiği yeteneklere göre yerel araç çağırma ya da katı JSON araç biçimini otomatik seçer.</p>' +
    '<h3>Uç noktalar</h3><div id="epList">' + c.endpoints.map(epCard).join("") + '</div><button class="btn small" id="addEp">' + ico("plus") + 'Uç nokta ekle</button>' +
    '<h3>Tanımlı modeller</h3><div id="mList">' + c.models.map(mCard).join("") + '</div><button class="btn small" id="addM">' + ico("plus") + 'Model ekle</button>' +
    '<div class="row" style="margin-top:20px">' + field("Varsayılan model", "default_model", c.default_model) + '<button class="btn primary" id="saveModels">Kaydet</button></div>';
  wireTilvarCard(t);
  var rm = function () { t.querySelectorAll(".rm").forEach(function (b) { b.onclick = function () { b.closest(".card").remove(); }; }); }; rm();
  $("#addEp").onclick = function () { $("#epList").insertAdjacentHTML("beforeend", epCard({ id: "", type: "ollama", base_url: "http://localhost:11434", auto_discover: true, discover_prefix: "", adapter: "auto", api_key: "", connect_timeout: 10, first_token_timeout: 300, idle_timeout: 120, max_retries: 3, retry_backoff: 1.5, keep_alive: "15m", num_ctx: 8192, think: null, warmup_on_start: false, warmup_on_select: true })); rm(); };
  $("#addM").onclick = function () { $("#mList").insertAdjacentHTML("beforeend", mCard({ id: "", endpoint: "ollama", model: "", display_name: "", adapter: "auto" })); rm(); };
  $("#saveModels").onclick = async function () {
    var oldEp = {}, oldM = {}; c.endpoints.forEach(function (e) { oldEp[e.id] = e; }); c.models.forEach(function (m) { oldM[m.id] = m; });
    var endpoints = $$("#tab-models .ep").map(readInputs).map(function (e) { return Object.assign({}, oldEp[e.id] || {}, e); });
    var models = $$("#tab-models .md").map(readInputs).map(function (m) { return Object.assign({}, oldM[m.id] || {}, m); });
    try { await api("/settings/models", { method: "PUT", body: JSON.stringify({ endpoints: endpoints, models: models, default_model: t.querySelector("[name=default_model]").value }) }); toast("Kaydedildi"); await refreshSettings(); loadModels(true); } catch (e) { toast(e.message); }
  };
}
function toolOptions(x) {
  if (!x.options_schema || !x.options_schema.length) return "";
  return '<details class="adv tool-opts" data-tool="' + esc(x.name) + '"><summary>' + ico("sliders") + "Seçenekler</summary><div class=\"row\">" + x.options_schema.map(function (f) {
    var v = x.options[f.name];
    if (f.type === "select") return selectField(esc(f.label), f.name, f.choices, v == null || v === "" ? (f.default || "") : v);
    return field(esc(f.label), f.name, v == null ? "" : v, f.type === "secret" ? 'type="password" autocomplete="off" placeholder="' + esc(f.default || "") + '"' : 'placeholder="' + esc(f.default || "") + '"', "grow");
  }).join("") + '</div><button type="button" class="btn small save-opts">Seçenekleri kaydet</button></details>';
}
function renderToolsTab() {
  var t = $("#tab-tools");
  t.innerHTML = '<p class="lead">Sunucu araçları ajan döngüsünde sunucuda çalışır. <span class="pill warn">kişisel veri</span> işaretli araçlar varsayılan olarak dış API anahtarlarına kapalıdır, sadece bu yerel arayüzde açıktır.</p>' +
    state.settings.tools.map(function (x) {
      return '<div class="tool-item"><div class="toggle-row"><span class="t-ico">' + ico(toolIco(x.name)) + '</span><div class="txt"><strong>' + esc(x.name) + "</strong>" + (x.sensitive ? '<span class="pill warn">kişisel veri</span>' : "") + '<span class="pill">' + esc(x.source) + '</span><div class="desc">' + esc(x.description) +
        '</div></div><label class="switch"><input type="checkbox" data-name="' + esc(x.name) + '"' + (x.enabled ? " checked" : "") + (x.source !== "builtin" ? " disabled" : "") + ' aria-label="' + esc(x.name) + ' etkin"><i></i></label></div>' + toolOptions(x) + "</div>";
    }).join("") + '<div class="row" style="margin-top:18px"><button class="btn primary" id="saveTools">Kaydet</button></div>';
  $$("#tab-tools .save-opts").forEach(function (b) { b.onclick = async function () {
    var box = b.closest(".tool-opts"), o = readInputs(box);
    try { await api("/settings/tool-options/" + box.dataset.tool, { method: "PUT", body: JSON.stringify(o) }); toast("Seçenekler kaydedildi"); refreshSettings(); } catch (e) { toast(e.message); }
  }; });
  $("#saveTools").onclick = async function () {
    var body = {}; t.querySelectorAll("input[data-name]:not([disabled])").forEach(function (i) { body[i.dataset.name] = i.checked; });
    try { await api("/settings/tools", { method: "PUT", body: JSON.stringify(body) }); toast("Kaydedildi"); refreshSettings(); renderInfo(); } catch (e) { toast(e.message); }
  };
}
function serversPayload(list) {
  return list.map(function (m) { return { name: m.name, transport: m.transport, command: m.command, args: m.args || [], url: m.url, env: m.env || {}, headers: m.headers || {}, cwd: m.cwd || "", enabled: !!m.enabled, sensitive: !!m.sensitive, preset: m.preset || "", timeout: m.timeout || 30 }; });
}
async function renderMcpTab() {
  var t = $("#tab-mcp"), st = state.settings.mcp_status || {}, pr;
  var _ms = t.innerHTML ? function () {} : delayedSkel(t, "rows", 5);
  try { pr = await api("/mcp/presets"); } catch (e) { _ms(); errorState(t, "MCP listesi yüklenemedi: " + e.message, renderMcpTab); return; }
  _ms();
  var presetIds = pr.presets.map(function (p) { return p.id; });
  var dot = function (s) { return s ? (s.indexOf("hata") === 0 || s.indexOf("zaman") >= 0 ? "off" : "on") : ""; };
  var rt = Object.keys(pr.runtimes).map(function (k) { var r = pr.runtimes[k]; return '<span class="rt ' + (r.available ? "ok" : "bad") + '" title="' + esc(r.hint || "") + '">' + ico(r.available ? "check" : "alert") + esc(k) + (r.available ? "" : " yok") + "</span>"; }).join("");
  var presetCard = function (p) {
    var fields = p.fields.map(function (f) { return field(esc(f.label) + (f.required ? " *" : ""), f.name, f.default || "", (f.secret ? 'type="password" autocomplete="off" ' : "") + 'placeholder="' + esc(f.placeholder || "") + '"', "grow"); }).join("");
    var action = !p.runtime_available ? '<div class="muted warn-text">' + ico("alert") + esc(p.runtime_hint) + "</div>" :
      p.added ? '<label class="switch" title="Etkin/pasif"><input type="checkbox" class="preset-toggle" data-id="' + esc(p.id) + '"' + (p.enabled ? " checked" : "") + ' aria-label="' + esc(p.title) + ' etkin"><i></i></label>' :
      '<button type="button" class="btn small primary preset-add" data-id="' + esc(p.id) + '">' + ico("plus") + "Ekle</button>";
    return '<div class="card preset" data-id="' + esc(p.id) + '"><div class="preset-head"><span class="t-ico">' + ico(p.icon) + '</span><div class="txt"><strong>' + esc(p.title) + "</strong>" + (p.sensitive ? '<span class="pill warn">kişisel veri</span>' : "") +
      (p.auto_enable ? '<span class="pill">otomatik</span>' : "") + '<div class="desc">' + esc(p.description) + "</div></div>" + (p.added ? '<span class="dot ' + dot((st[p.id] || {}).status || p.status) + '" title="' + esc((st[p.id] || {}).status || p.status || "") + '"></span>' : "") + action + "</div>" +
      (p.note ? '<div class="muted preset-note">' + esc(p.note) + "</div>" : "") + (fields && p.runtime_available ? '<div class="row preset-fields' + (p.added ? " hidden" : "") + '">' + fields + "</div>" : "") + "</div>";
  };
  var custom = state.settings.config.mcp_servers.filter(function (m) { return !m.preset && presetIds.indexOf(m.name) < 0; });
  var card = function (m) {
    return '<div class="card mcp"><div class="row">' + field("Ad", "name", m.name) + selectField("Bağlantı", "transport", ["stdio", "http"], m.transport) + field("Komut (stdio)", "command", m.command) + field("Argümanlar (boşlukla)", "args", (m.args || []).join(" "), "", "grow") +
      '</div><div class="row">' + field("URL (http)", "url", m.url, "", "grow") + field("Ortam değişkenleri (A=1;B=2)", "env", Object.keys(m.env || {}).map(function (k) { return k + "=" + m.env[k]; }).join(";"), "", "grow") +
      selectField("Etkin", "enabled", YESNO, String(!!m.enabled)) + selectField("Kişisel veri", "sensitive", YESNO, String(!!m.sensitive)) + '<button type="button" class="btn small danger rm">' + ico("trash") + "Kaldır</button></div>" +
      '<div class="muted">Durum: ' + esc((st[m.name] || {}).status || "-") + "</div></div>";
  };
  t.innerHTML = '<p class="lead">Hazır MCP sunucularını tek tıkla ekleyin; araçları modele otomatik sunulur (ad biçimi: sunucu__araç). İlk çalıştırmada kişisel veri içermeyen sunucular otomatik açılır. Çalışma ortamları: <span class="rts">' + rt + "</span></p>" +
    '<h3>Hazır sunucular</h3><div class="preset-grid">' + pr.presets.map(presetCard).join("") + "</div>" +
    '<h3>Özel sunucular</h3><div id="mcpList">' + custom.map(card).join("") + '</div><button class="btn small" id="addMcp">' + ico("plus") + 'Özel MCP sunucusu ekle</button><div class="row" style="margin-top:20px"><button class="btn primary" id="saveMcp">Özel sunucuları kaydet ve yeniden bağlan</button></div>';
  $$("#tab-mcp .preset-add").forEach(function (b) { b.onclick = async function () {
    var cardEl = b.closest(".preset"), fl = cardEl.querySelector(".preset-fields");
    if (fl && fl.classList.contains("hidden") === false || !fl) {
      var fields = {}; if (fl) fl.querySelectorAll("input").forEach(function (i) { fields[i.name] = i.value; });
      try { await api("/mcp/presets/" + b.dataset.id, { method: "POST", body: JSON.stringify({ fields: fields }) }); toast("Eklendi; sunucu arka planda başlatılıyor"); setTimeout(refreshSettings, 1500); await refreshSettings(); } catch (e) { toast(e.message); }
    }
  }; });
  $$("#tab-mcp .preset").forEach(function (c) { var fl = c.querySelector(".preset-fields"), add = c.querySelector(".preset-add"); if (fl && add) { fl.classList.remove("hidden"); } });
  $$("#tab-mcp .preset-toggle").forEach(function (cb) { cb.onchange = async function () {
    var servers = serversPayload(state.settings.config.mcp_servers).map(function (m) { return m.name === cb.dataset.id ? Object.assign(m, { enabled: cb.checked }) : m; });
    try { await api("/settings/mcp", { method: "PUT", body: JSON.stringify({ mcp_servers: servers }) }); toast(cb.checked ? "Etkinleştirildi" : "Devre dışı bırakıldı"); setTimeout(refreshSettings, 1500); } catch (e) { toast(e.message); }
  }; });
  var rm = function () { t.querySelectorAll(".mcp .rm").forEach(function (b) { b.onclick = function () { b.closest(".card").remove(); }; }); }; rm();
  $("#addMcp").onclick = function () { $("#mcpList").insertAdjacentHTML("beforeend", card({ name: "", transport: "stdio", command: "", args: [], env: {}, url: "", enabled: true, sensitive: true })); rm(); };
  $("#saveMcp").onclick = async function () {
    var keep = serversPayload(state.settings.config.mcp_servers).filter(function (m) { return m.preset || presetIds.indexOf(m.name) >= 0; });
    var servers = $$("#tab-mcp .mcp").map(function (c) {
      var g = function (n) { return c.querySelector("[name=" + n + "]").value; }, env = {};
      g("env").split(";").filter(function (x) { return x.indexOf("=") >= 0; }).forEach(function (x) { env[x.slice(0, x.indexOf("=")).trim()] = x.slice(x.indexOf("=") + 1); });
      return { name: g("name"), transport: g("transport"), command: g("command"), args: g("args").split(" ").filter(Boolean), url: g("url"), env: env, enabled: g("enabled") === "true", sensitive: g("sensitive") === "true" };
    });
    try { await api("/settings/mcp", { method: "PUT", body: JSON.stringify({ mcp_servers: keep.concat(servers) }) }); toast("Kaydedildi"); refreshSettings(); } catch (e) { toast(e.message); }
  };
}
async function renderKeysTab() {
  var t = $("#tab-keys"), keys = await api("/keys"), tools = state.settings.tools;
  t.innerHTML = '<p class="lead">Dış hizmetler /v1 API\'sine bu anahtarlarla bağlanır. Anahtar sadece oluşturulduğunda bir kez gösterilir; sunucuda sadece özeti (hash) saklanır.</p>' +
    '<div class="card"><div class="row">' + field("Ad", "kname", "", 'placeholder="örn. web-sitesi"') + field("İstek sınırı (dakika başına)", "krate", state.settings.config.security.default_rate_limit_per_minute, 'type="number"') + "</div>" +
    '<div class="muted" style="margin-bottom:4px">İzin verilen sunucu araçları</div>' +
    '<div class="toggle-row"><div class="txt"><strong>Tüm kişisel veri içermeyen araçlar</strong><span class="pill">*</span></div><label class="switch"><input type="checkbox" class="ktool" value="*" checked aria-label="Tüm araçlar"><i></i></label></div>' +
    tools.map(function (x) { return '<div class="toggle-row"><div class="txt"><strong>' + esc(x.name) + "</strong>" + (x.sensitive ? '<span class="pill warn">kişisel veri</span>' : "") + '</div><label class="switch"><input type="checkbox" class="ktool" value="' + esc(x.name) + '" aria-label="' + esc(x.name) + '"><i></i></label></div>'; }).join("") +
    '<div class="row" style="margin-top:14px"><button class="btn primary" id="createKey">' + ico("key") + 'Anahtar oluştur</button></div><div id="newKey"></div></div>' +
    '<h3>Mevcut anahtarlar</h3>' + (keys.length ? "<table><tr><th>Ad</th><th>Önek</th><th>Araçlar</th><th>Sınır/dk</th><th>Son kullanım</th><th></th></tr>" +
      keys.map(function (k) { return "<tr><td>" + esc(k.name) + "</td><td><code>" + esc(k.prefix) + "</code></td><td>" + esc(k.allowed_tools.join(", ")) + "</td><td>" + k.rate_limit + "</td><td>" + (k.last_used_at ? new Date(k.last_used_at * 1000).toLocaleString("tr-TR") : "-") +
        '</td><td><button class="btn small danger" data-del="' + k.id + '" aria-label="Anahtarı sil">' + ico("trash") + "Sil</button></td></tr>"; }).join("") + "</table>" : '<div class="muted">Henüz anahtar yok.</div>');
  $("#createKey").onclick = async function () {
    var allowed = $$("#tab-keys .ktool:checked").map(function (i) { return i.value; });
    try {
      var r = await api("/keys", { method: "POST", body: JSON.stringify({ name: t.querySelector("[name=kname]").value, rate_limit: +t.querySelector("[name=krate]").value, allowed_tools: allowed }) });
      await renderKeysTab(); $("#newKey").innerHTML = '<div class="hint-warn">' + ico("alert") + esc(r.notice) + '</div><div class="keybox">' + esc(r.key) + "</div>";
    } catch (e) { toast(e.message); }
  };
  t.querySelectorAll("[data-del]").forEach(function (b) { b.onclick = async function () { if (!confirm("Anahtar silinsin mi?")) return; await api("/keys/" + b.dataset.del, { method: "DELETE" }); renderKeysTab(); }; });
}
function renderAgentTab() {
  var a = state.settings.config.agent, ap = state.settings.config.app || state.app, t = $("#tab-agent");
  t.innerHTML = '<h3>Uygulama adı</h3><p class="lead">Arayüzde, sayfa başlığında ve sistem promptunda görünür (config.yaml: app.name).</p><div class="row">' +
    field("Ad", "app_name", ap.name, "", "grow") + field("Alt başlık", "app_tagline", ap.tagline, "", "grow") + '<button class="btn primary" id="saveApp">Kaydet</button></div>' +
    '<h3>Ajan döngüsü</h3><div class="row">' + numField("En fazla adım", "max_steps", a.max_steps, 1) + numField("Genel zaman sınırı (sn)", "timeout_seconds", a.timeout_seconds) + numField("Araç zaman aşımı (sn)", "tool_timeout_seconds", a.tool_timeout_seconds) + numField("Araç sonucu üst sınırı (karakter)", "max_tool_result_chars", a.max_tool_result_chars, 1) + "</div>" +
    '<div class="row">' + selectField("Komutları onaysız çalıştır", "auto_run_commands", YESNO, String(!!a.auto_run_commands)) + numField("Komut zaman aşımı (sn)", "command_timeout_seconds", a.command_timeout_seconds || 120) + numField("İndirme boyut sınırı (MB, 0 = sınırsız)", "download_max_mb", Math.round((a.download_max_bytes == null ? 104857600 : a.download_max_bytes) / 1048576), 0) + "</div>" +
    '<h3>Ollama sağlamlığı</h3><p class="lead">Uzun üretimler kesilmesin, bağlam dolunca konuşma otomatik özetlensin, küçük modeller araçlarda şaşırmasın. Bağlantı zaman aşımları uç nokta ayarlarındadır (Modeller sekmesi).</p><div class="row">' +
    numField("Cevap üst sınırı (token, 0 = sınırsız)", "max_output_tokens", a.max_output_tokens, 1) + numField("Otomatik devam (en fazla)", "max_continuations", a.max_continuations, 1) + numField("Sıkıştırma eşiği (0-1)", "context_threshold", a.context_threshold, 0.05) + numField("Birebir korunan son adım", "keep_recent_steps", a.keep_recent_steps, 1) + "</div>" +
    '<div class="row">' + selectField("Eski konuşmayı modelle özetle", "summarize", YESNO, String(!!a.summarize)) + selectField("Selamlaşmada araç sunma", "chitchat_no_tools", YESNO, String(!!a.chitchat_no_tools)) + numField("Sunulacak en fazla araç", "max_offered_tools", a.max_offered_tools, 1) + numField("Tekrar sınırı (aynı çağrı)", "loop_limit", a.loop_limit, 1) + numField("SSE canlı tutma (sn)", "keepalive_seconds", a.keepalive_seconds) + "</div>" +
    '<label class="muted">Sistem promptu (boş bırakırsanız yerleşik Türkçe prompt kullanılır)</label><textarea class="field" name="system_prompt" rows="7" style="margin-top:6px">' + esc(a.system_prompt) + "</textarea>" +
    '<div class="row" style="margin-top:14px"><button class="btn primary" id="saveAgent">Kaydet</button></div>';
  $("#saveApp").onclick = async function () {
    try { await api("/settings/app", { method: "PUT", body: JSON.stringify({ name: t.querySelector("[name=app_name]").value, tagline: t.querySelector("[name=app_tagline]").value }) }); applyApp(await api("/app")); toast("Kaydedildi"); } catch (e) { toast(e.message); }
  };
  $("#saveAgent").onclick = async function () {
    var o = readInputs(t); ["app_name", "app_tagline"].forEach(function (k) { delete o[k]; });
    Object.keys(o).forEach(function (k) { if (o[k] === null) delete o[k]; });
    try { await api("/settings/agent", { method: "PUT", body: JSON.stringify(o) }); toast("Kaydedildi"); refreshSettings(); } catch (e) { toast(e.message); }
  };
}

// ---------- wiring ----------
function closeSide() { $("#sidebar").classList.remove("open"); $("#scrim").classList.add("hidden"); }
function setInfo(open) { $("#info").classList.toggle("hidden", !open); localStorage.setItem("cy.info", open ? "1" : "0"); if (open) renderInfo(); }
function closePlus() { closePops(); }
$$(".tab").forEach(function (b) { b.onclick = function () {
  $$(".tab").forEach(function (x) { x.classList.toggle("active", x === b); });
  $$(".tab-body").forEach(function (x) { x.classList.toggle("hidden", x.id !== "tab-" + b.dataset.tab); });
}; });
$$(".itab").forEach(function (b) { b.onclick = function () { infoTab = b.dataset.itab; $$(".itab").forEach(function (x) { x.classList.toggle("active", x === b); }); renderInfo(); }; });
$("#openSettings").onclick = openSettings;
$("#closeSettings").onclick = function () { $("#settings").classList.add("hidden"); renderInfo(); loadModels(); };
$("#newChat").onclick = function () { newChat(); closeSide(); };
$("#searchToggle").onclick = function () { openPalette(); closeSide(); };
$("#openMcp").onclick = function () { openMcpModal(); closeSide(); };
$("#palInput").oninput = function (e) { pal.q = e.target.value; pal.idx = 0; renderPalette(); };
$("#palette").addEventListener("mousedown", function (e) { if (e.target === $("#palette")) closePalette(); });
$("#mcpModal").addEventListener("mousedown", function (e) { if (e.target === $("#mcpModal")) closeMcpModal(); });
$("#modelTrigger").onclick = function (e) { e.stopPropagation(); if ($("#modelPop").classList.contains("hidden")) openPicker(); else closePops(); };
$("#msTrigger").onclick = function (e) { e.stopPropagation(); var h = $("#msPop").classList.contains("hidden"); closePops("#msPop"); if (h) { renderSettings(); refreshLoaded().then(function () { if (!$("#msPop").classList.contains("hidden")) renderSettings(); }); $("#msPop").classList.remove("hidden"); $("#msTrigger").setAttribute("aria-expanded", "true"); } else closePops(); };
$("#modelSearch").oninput = function (e) { pick.q = e.target.value; pick.idx = 0; renderPicker(); };
$("#refreshModels").onclick = function () { loadModels(true); };
$("#infoToggle").onclick = function () { setInfo($("#info").classList.contains("hidden")); };
$("#menuBtn").onclick = function () { $("#sidebar").classList.add("open"); $("#scrim").classList.remove("hidden"); };
$("#scrim").onclick = closeSide;
$("#plusBtn").onclick = function (e) { e.stopPropagation(); renderPlusMenu(); var h = $("#plusMenu").classList.contains("hidden"); closePops("#plusMenu"); $("#plusMenu").classList.toggle("hidden", !h); $("#plusBtn").setAttribute("aria-expanded", h ? "true" : "false"); };
$("#fileInput").onchange = function (e) { addTextFiles(Array.prototype.slice.call(e.target.files)); e.target.value = ""; };
$("#imageInput").onchange = function (e) { addImages(Array.prototype.slice.call(e.target.files)); e.target.value = ""; };
document.addEventListener("click", function (e) {
  var path = e.composedPath ? e.composedPath() : [];  // the clicked node may already be re-rendered (detached)
  var inside = path.some(function (n) { return n.classList && (n.classList.contains("plus-wrap") || n.classList.contains("picker-wrap")); });
  if (!inside) closePops();
});
function moveSel(cur, n, d) { return n ? (cur + d + n) % n : 0; }
document.addEventListener("keydown", function (e) {
  var k = e.key;
  if ((e.ctrlKey || e.metaKey) && (k === "k" || k === "K")) { e.preventDefault(); if ($("#palette").classList.contains("hidden")) openPalette(); else closePalette(); return; }
  if (!$("#palette").classList.contains("hidden")) {
    if (k === "Escape") { e.preventDefault(); if (pal.mode === "shortcuts") { pal.mode = ""; renderPalette(); } else closePalette(); }
    else if (k === "ArrowDown" || k === "ArrowUp") { e.preventDefault(); pal.idx = moveSel(pal.idx, pal.items.length, k === "ArrowDown" ? 1 : -1); renderPalette(); }
    else if (k === "Enter") { e.preventDefault(); palRun(pal.idx); }
    return;
  }
  if (!$("#modelPop").classList.contains("hidden")) {
    if (k === "Escape") { e.preventDefault(); closePops(); $("#modelTrigger").focus(); }
    else if (k === "ArrowDown" || k === "ArrowUp") { e.preventDefault(); pick.idx = moveSel(pick.idx, pick.ids.length, k === "ArrowDown" ? 1 : -1); renderPicker(); }
    else if (k === "Enter") { e.preventDefault(); if (pick.ids[pick.idx]) { selectModel(pick.ids[pick.idx], true); closePops(); $("#modelTrigger").focus(); } }
    return;
  }
  if (k !== "Escape") return;
  if (!$("#mcpModal").classList.contains("hidden")) { closeMcpModal(); return; }
  if (!$("#msPop").classList.contains("hidden") || !$("#plusMenu").classList.contains("hidden")) { closePops(); return; }
  if (!$("#settings").classList.contains("hidden")) { $("#settings").classList.add("hidden"); return; }
  if ($("#sidebar").classList.contains("open")) { closeSide(); return; }
  if (state.busy) { e.preventDefault(); stopGeneration(); }
});
$("#send").addEventListener("click", function (e) { if (state.busy) { e.preventDefault(); stopGeneration(); } });
$("#composer").onsubmit = function (e) { e.preventDefault(); if (state.busy) return; var v = $("#input").value; $("#input").value = ""; $("#input").style.height = "auto"; send(v); };
$("#input").addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!state.busy) $("#composer").requestSubmit(); } });
$("#input").addEventListener("input", function (e) { e.target.style.height = "auto"; e.target.style.height = Math.min(e.target.scrollHeight, Math.round(window.innerHeight * 0.4)) + "px"; });
$("#input").addEventListener("paste", function (e) {
  var fs = Array.prototype.slice.call((e.clipboardData && e.clipboardData.files) || []); if (fs.length) { e.preventDefault(); routeFiles(fs); }
});
["dragenter", "dragover"].forEach(function (n) { document.addEventListener(n, function (e) { if (e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], "Files") >= 0) { e.preventDefault(); $("#composer").classList.add("drop"); } }); });
["dragleave", "drop"].forEach(function (n) { document.addEventListener(n, function (e) { if (n === "dragleave" && e.relatedTarget) return; $("#composer").classList.remove("drop"); }); });
document.addEventListener("drop", function (e) { if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) { e.preventDefault(); routeFiles(Array.prototype.slice.call(e.dataTransfer.files)); } });

(async function init() {
  try { applyApp(await api("/app")); } catch (e) {}

})();

// ---------- image lightbox ----------
var lb = { items: [], idx: 0, opener: null };
function dataUrlSize(u) {
  var i = String(u || "").indexOf(","); if (i < 0) return 0;
  var b64 = u.slice(i + 1), pad = b64.slice(-2) === "==" ? 2 : b64.slice(-1) === "=" ? 1 : 0;
  return Math.max(0, Math.floor(b64.length * 3 / 4) - pad);
}
function lbRender() {
  var it = lb.items[lb.idx], box = $("#lightbox");
  box.querySelector("img").src = it.src; box.querySelector("img").alt = it.name;
  box.querySelector(".lb-cap").innerHTML = esc(it.name) + (it.size ? "<small>" + fmtSize(it.size) + "</small>" : "") +
    (lb.items.length > 1 ? "<small>" + (lb.idx + 1) + " / " + lb.items.length + "</small>" : "");
  var a = box.querySelector(".lb-open"); a.href = it.orig || it.src; if (it.orig) a.removeAttribute("download"); else a.download = it.name || "resim";
  box.querySelector(".lb-nav.prev").classList.toggle("hidden", lb.items.length < 2);
  box.querySelector(".lb-nav.next").classList.toggle("hidden", lb.items.length < 2);
}
function openLightbox(img) {
  var group = img.closest(".att-row, #chips, .md-gallery") || img.parentNode;
  var imgs = Array.prototype.slice.call(group.querySelectorAll(".chip.img img, img.md-im"));
  if (imgs.indexOf(img) < 0) imgs = [img];
  lb.items = imgs.map(function (im) { var src = im.getAttribute("src") || ""; return { src: src, orig: im.getAttribute("data-orig") || "", name: im.getAttribute("alt") || "resim", size: dataUrlSize(src) }; });
  lb.idx = imgs.indexOf(img); lb.opener = img;
  var box = $("#lightbox");
  if (!box) {
    box = document.createElement("div"); box.id = "lightbox"; box.className = "lightbox hidden";
    box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "Resim");
    box.innerHTML = '<div class="lb-bar"><a class="lb-btn lb-open" target="_blank" rel="noopener" title="Yeni sekmede aç / indir" aria-label="Yeni sekmede aç veya indir">' + ico("download") + '</a>' +
      '<button type="button" class="lb-btn lb-close" aria-label="Kapat" title="Kapat (Esc)">' + ico("x") + '</button></div>' +
      '<button type="button" class="lb-nav prev" aria-label="Önceki resim">' + ico("chev") + '</button><img alt="">' +
      '<button type="button" class="lb-nav next" aria-label="Sonraki resim">' + ico("chev") + '</button><div class="lb-cap"></div>';
    document.body.appendChild(box);
    box.querySelector(".lb-nav.prev svg").style.transform = "rotate(180deg)";
    box.addEventListener("click", function (e) {
      if (e.target === box || e.target.closest(".lb-close")) closeLightbox();
      else if (e.target.closest(".lb-nav.prev")) lbStep(-1);
      else if (e.target.closest(".lb-nav.next")) lbStep(1);
    });
  }
  lbRender(); box.classList.remove("hidden"); document.body.classList.add("lb-open");
  box.querySelector(".lb-close").focus();
}
function lbStep(d) { if (lb.items.length < 2) return; lb.idx = (lb.idx + d + lb.items.length) % lb.items.length; lbRender(); }
function closeLightbox() {
  var box = $("#lightbox"); if (!box || box.classList.contains("hidden")) return;
  box.classList.add("hidden"); document.body.classList.remove("lb-open");
  if (lb.opener && lb.opener.focus) { lb.opener.setAttribute("tabindex", "-1"); }
}
document.addEventListener("click", function (e) {
  var img = e.target.closest(".chip.img img, img.md-im"); if (!img) return;
  e.preventDefault(); openLightbox(img);
});
document.addEventListener("keydown", function (e) {
  var box = $("#lightbox"); if (!box || box.classList.contains("hidden")) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeLightbox(); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); lbStep(-1); }
  else if (e.key === "ArrowRight") { e.preventDefault(); lbStep(1); }
}, true);

// ---------- project folder (optional, per chat) ----------
var proj = { path: null, locked: false, browse: "", pending: null };
function projName(p) { var s = String(p || "").replace(/[\\\/]+$/, ""); var i = Math.max(s.lastIndexOf("/"), s.lastIndexOf("\\")); return i >= 0 ? s.slice(i + 1) || s : s; }
function renderProjectPill() {
  var wrap = $("#projRow"); if (!wrap) return;
  var hasMsgs = proj.locked || !!document.querySelector("#messages .msg") || (!!state.conv && !!state.history);
  if (proj.path && hasMsgs) {
    wrap.innerHTML = '<span class="proj-pill locked" title="' + esc(proj.path) + ' — Klasör sohbet başında seçilir; değiştirmek için yeni sohbet aç">' + ico("folder") + '<span class="pp-name">' + esc(projName(proj.path)) + '</span>' + ico("lock", "ico pp-lock") + '</span>';
  } else if (proj.path) {
    wrap.innerHTML = '<button type="button" class="proj-pill" id="projBtn" title="' + esc(proj.path) + '">' + ico("folder") + '<span class="pp-name">' + esc(projName(proj.path)) + '</span></button>' +
      '<button type="button" class="proj-clear" id="projClear" title="Proje klasörünü kaldır" aria-label="Proje klasörünü kaldır">' + ico("x") + '</button>';
  } else if (!hasMsgs) {
    wrap.innerHTML = '<button type="button" class="proj-pill empty" id="projBtn" title="Proje klasörü seç (isteğe bağlı)">' + ico("folder") + '<span>Klasör</span></button>';
  } else wrap.innerHTML = "";
  if (proj.path && state.conv) {
    var ac = state.convAuto;
    wrap.insertAdjacentHTML("beforeend", '<label class="proj-auto" title="Bu sohbet için komut onayı"><span>Komutlar</span><select id="autoCmdSel"><option value="">Genel ayar</option><option value="0">Onay iste</option><option value="1">Onaysız çalıştır</option></select></label>');
    var sel = $("#autoCmdSel"); sel.value = ac === null || ac === undefined ? "" : String(ac ? 1 : 0);
    sel.onchange = function () { state.convAuto = sel.value === "" ? null : sel.value === "1"; patchConv({ auto_commands: state.convAuto }); };
  }
  var b = $("#projBtn"); if (b) b.addEventListener("click", openProjectModal);
  var c = $("#projClear"); if (c) c.addEventListener("click", function () { setProject(null); });
}
async function loadProject() {
  proj = { path: null, locked: false, browse: "", pending: null };
  if (state.conv) {
    try { var v = await api("/conversations/" + state.conv + "/project"); proj.path = v.project_dir; proj.locked = v.locked; } catch (e) {}
  }
  renderProjectPill();
}
async function setProject(path) {
  try {
    if (!state.conv) {
      if (!path) { proj.path = null; renderProjectPill(); return; }
      var c = await api("/conversations", { method: "POST", body: JSON.stringify({ model: modelId() }) });
      state.conv = c.id; loadConversations();
    }
    var v = await apiTimeout("/conversations/" + state.conv + "/project", { method: "PUT", body: JSON.stringify({ path: path }) }, 15000);
    proj.path = v.project_dir; proj.locked = v.locked; renderProjectPill();
    return true;
  } catch (e) {
    var msg = e && e.name === "AbortError" ? "Klasör seçimi zaman aşımına uğradı (15 sn). Sunucu yanıt vermedi." : (e && e.message) || "Klasör seçilemedi.";
    var pe = document.querySelector("#projModal:not(.hidden) #projErr");
    if (pe) { pe.classList.remove("info"); pe.textContent = msg; } else toast(msg);
    return false;
  }
}
function apiTimeout(path, opts, ms) {
  var ctl = new AbortController(), t = setTimeout(function () { ctl.abort(); }, ms);
  return api(path, Object.assign({}, opts, { signal: ctl.signal })).finally(function () { clearTimeout(t); });
}
function closeProjectModal() { var m = $("#projModal"); if (m) m.classList.add("hidden"); }
async function openProjectModal() {
  var m = $("#projModal");
  if (!m) {
    m = document.createElement("div"); m.id = "projModal"; m.className = "modal hidden";
    m.innerHTML = '<div class="modal-box proj-modal" role="dialog" aria-modal="true" aria-label="Proje klasörü seç"><div class="modal-head"><h2>' + ico("folder") + ' Proje klasörü seç</h2><button type="button" class="icon-btn" id="projClose" aria-label="Kapat">' + ico("x") + '</button></div>' +
      '<div class="proj-pathrow"><button type="button" class="btn small primary hidden" id="projNative">' + ico("folder") + ' Windows ile seç</button><input type="text" id="projInput" placeholder="Klasör yolu (ör. C:\\Projeler\\uygulama)" spellcheck="false" aria-label="Klasör yolu"><button type="button" class="btn small" id="projGo">Git</button></div>' +
      '<div class="proj-crumbs" id="projCrumbs"></div>' +
      '<div class="proj-cols"><div class="proj-list" id="projList"></div><div class="proj-recent" id="projRecent"></div></div>' +
      '<div class="proj-err" id="projErr"></div>' +
      '<div class="proj-foot"><span class="muted" id="projSel"></span><button type="button" class="btn" id="projCancel">Vazgeç</button><button type="button" class="btn primary" id="projOk">Bu klasörü seç</button></div></div>';
    document.body.appendChild(m);
    m.addEventListener("mousedown", function (e) { if (e.target === m) closeProjectModal(); });
    m.querySelector("#projClose").onclick = closeProjectModal;
    m.querySelector("#projCancel").onclick = closeProjectModal;
    m.querySelector("#projGo").onclick = function () { projBrowse(m.querySelector("#projInput").value); };
    api("/project/native-dialog").then(function (d) { if (d && d.available) m.querySelector("#projNative").classList.remove("hidden"); }).catch(function () {});
    m.querySelector("#projNative").onclick = async function () {
      var b = this, err = m.querySelector("#projErr");
      b.disabled = true; err.classList.add("info"); err.textContent = "Windows klasör penceresi açık...";
      try {
        var d = await api("/project/native-dialog", { method: "POST", body: JSON.stringify({ initial: m.querySelector("#projInput").value.trim() || proj.browse || "" }) });
        err.textContent = ""; err.classList.remove("info");
        if (d && d.path) { await projBrowse(d.path); m.querySelector("#projOk").click(); }
      } catch (e) { err.classList.remove("info"); err.textContent = e.message; }
      b.disabled = false;
    };
    m.querySelector("#projInput").addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); projBrowse(e.target.value); } });
    m.querySelector("#projOk").onclick = async function () {
      var p = m.querySelector("#projInput").value.trim() || proj.browse;
      if (!p) { m.querySelector("#projErr").textContent = "Bir klasör seçin."; return; }
      if (proj.onPick) { var cb = proj.onPick; proj.onPick = null; closeProjectModal(); await cb(p); return; }
        var okb = m.querySelector("#projOk"); okb.disabled = true;
      var ok = await setProject(p);
      okb.disabled = false;
      if (ok && proj.path) closeProjectModal();
      else { var pe = m.querySelector("#projErr"); pe.classList.remove("info"); if (!pe.textContent) pe.textContent = "Klasör seçilemedi. Tekrar deneyin veya Vazgeç ile kapatın."; }
    };
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !m.classList.contains("hidden")) closeProjectModal(); });
  }
  m.classList.remove("hidden"); m.querySelector("#projErr").textContent = "";
  projBrowse(proj.path || "");
  try {
    var rec = await api("/project/recent");
    m.querySelector("#projRecent").innerHTML = '<div class="pr-title">Son klasörler</div>' + (rec.length ? rec.map(function (r) {
      return '<button type="button" class="pr-item' + (r.exists ? "" : " missing") + '" data-path="' + esc(r.path) + '" title="' + esc(r.path) + '">' + ico("folder") + '<span><b>' + esc(r.name) + '</b><small>' + esc(r.path) + '</small></span></button>';
    }).join("") : '<div class="muted pr-empty">Henüz yok</div>');
    Array.prototype.forEach.call(m.querySelectorAll(".pr-item"), function (b) { b.onclick = function () { projBrowse(b.dataset.path); }; });
  } catch (e) {}
}
async function projBrowse(path) {
  var m = $("#projModal");
  try {
    var d = await api("/project/browse?path=" + encodeURIComponent(path || ""));
    proj.browse = d.path || "";
    m.querySelector("#projErr").textContent = "";
    m.querySelector("#projInput").value = d.path || "";
    var cr = d.drives ? '<span class="crumb cur">Sürücüler</span>' : '<button type="button" class="crumb" data-path="">Sürücüler</button>' + d.crumbs.map(function (c, i) {
      return '<span class="crumb-sep">/</span>' + '<button type="button" class="crumb' + (i === d.crumbs.length - 1 ? " cur" : "") + '" data-path="' + esc(c.path) + '">' + esc(c.name) + "</button>";
    }).join("");
    m.querySelector("#projCrumbs").innerHTML = cr;
    Array.prototype.forEach.call(m.querySelectorAll(".crumb[data-path]"), function (b) { b.onclick = function () { projBrowse(b.dataset.path); }; });
    var up = (!d.drives) ? '<button type="button" class="pd-item up" data-path="' + esc(d.parent == null ? "" : d.parent) + '">' + ico("up") + '<span>Üst klasör</span></button>' : "";
    m.querySelector("#projList").innerHTML = up + (d.dirs.length ? d.dirs.map(function (x) {
      return '<button type="button" class="pd-item" data-path="' + esc(x.path) + '">' + ico(d.drives ? "database" : "folder") + '<span>' + esc(x.name) + "</span>" + (d.drives ? "" : ico("chev", "ico pd-go")) + "</button>";
    }).join("") : '<div class="muted pd-empty">Alt klasör yok</div>');
    Array.prototype.forEach.call(m.querySelectorAll(".pd-item"), function (b) { b.onclick = function () { projBrowse(b.dataset.path); }; });
    m.querySelector("#projSel").textContent = d.path ? "Seçili: " + d.path : "";
    m.querySelector("#projOk").disabled = !d.path;
  } catch (e) { m.querySelector("#projErr").textContent = e.message; }
}
function diffHtml(diff) {
  return String(diff || "").split("\n").map(function (ln) {
    var cls = /^(\+\+\+|---) /.test(ln) ? "dh" : /^@@/.test(ln) ? "da" : ln.charAt(0) === "+" ? "dp" : ln.charAt(0) === "-" ? "dm" : "";
    return '<span class="dl ' + cls + '">' + esc(ln || " ") + "</span>";
  }).join("");
}
function renderFileChange(d, fc) {
  if (!d || !fc) return;
  var body = d.querySelector(".tool-body");
  var old = body.querySelector(".fdiff"); if (old) old.remove();
  var box = document.createElement("div"); box.className = "fdiff";
  var kind = { create: "Yeni dosya", overwrite: "Üzerine yazıldı", edit: "Düzenlendi" }[fc.kind] || "Değişiklik";
  box.innerHTML = '<div class="fdiff-head"><span class="fd-kind">' + esc(kind) + '</span><span class="fd-path" title="' + esc(fc.path) + '">' + esc(fc.path) + '</span>' +
    (fc.backup ? '<button type="button" class="btn small fd-undo">' + ico("undo") + 'Geri al</button>' : "") + '</div><pre class="fdiff-body">' + diffHtml(fc.diff) + "</pre>";
  body.appendChild(box);
  d.open = true;
  var u = box.querySelector(".fd-undo");
  if (u) u.addEventListener("click", async function (e) {
    e.preventDefault(); e.stopPropagation();
    if (!state.conv) return;
    u.disabled = true;
    try {
      var r = await api("/conversations/" + state.conv + "/file-undo", { method: "POST", body: JSON.stringify({ backup: fc.backup }) });
      u.outerHTML = '<span class="fd-undone">' + ico("check") + esc(r.message) + "</span>";
    } catch (err) { u.disabled = false; toast(err.message); }
  });
}



// ---------- Botlar mode ----------
var bm = { mode: "chat", bots: [], paused: [], settings: {}, sel: null, catalog: null, stream: null, reloadT: null, act: [], actFilter: "" };
var ST_LABEL = { idle: "Boşta", running: "Çalışıyor", queued: "Sırada", paused: "Duraklatıldı" };
var BOT_COLORS = ["#3f6f8f", "#6b5b95", "#4f7a5a", "#8a6d3b", "#7a4b5c", "#3d7a7a", "#5a5f73", "#8a5a3b"];
if (!ICONS.list) ICONS.list = '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>';
if (!ICONS.stop) ICONS.stop = '<rect x="6" y="6" width="12" height="12" rx="2"/>';
var BOT_ICONS = {"robot":'<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M9 16.5h6"/>',"search":'<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',"pen":'<path d="M4 20l4-1 11-11-3-3L5 16l-1 4zM14 6l3 3"/>',"code":'<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13 6l-2 12"/>',"book":'<path d="M5 5a2 2 0 012-2h11v16H7a2 2 0 00-2 2V5zM5 19a2 2 0 012-2h11"/>',"chart":'<path d="M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3"/>',"globe":'<circle cx="12" cy="12" r="8"/><path d="M4 12h16M12 4c2.5 2.5 2.5 13.5 0 16M12 4c-2.5 2.5-2.5 13.5 0 16"/>',"folder":'<path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z"/>',"terminal":'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 10l3 2-3 2M12 15h5"/>',"brain":'<path d="M9 5a3 3 0 00-3 3 3 3 0 00-1 5 3 3 0 003 4 3 3 0 004 1V5a3 3 0 00-3 0zM15 5a3 3 0 013 3 3 3 0 011 5 3 3 0 01-3 4 3 3 0 01-4 1"/>',"bolt":'<path d="M13 3L5 14h6l-1 7 8-11h-6l1-7z"/>',"shield":'<path d="M12 3l7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6l7-3z"/>',"mail":'<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M4 7l8 6 8-6"/>',"calendar":'<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',"image":'<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M20 16l-5-5-8 8"/>',"music":'<path d="M9 18V6l10-2v12"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="16" r="2"/>',"database":'<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3 3 7 3s7-1.3 7-3"/>',"gear":'<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',"flask":'<path d="M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M7 15h10"/>',"compass":'<circle cx="12" cy="12" r="8"/><path d="M15 9l-2 5-4 1 2-5 4-1z"/>',"chat":'<path d="M5 5h14a1 1 0 011 1v9a1 1 0 01-1 1h-7l-4 3v-3H5a1 1 0 01-1-1V6a1 1 0 011-1z"/>',"star":'<path d="M12 4l2.5 5 5.5.8-4 3.9.9 5.5L12 16.6 7.1 19.2l.9-5.5-4-3.9 5.5-.8L12 4z"/>',"user":'<circle cx="12" cy="8" r="3.5"/><path d="M5 20c1-4 4-5.5 7-5.5s6 1.5 7 5.5"/>',"layers":'<path d="M12 4l8 4-8 4-8-4 8-4zM4 12l8 4 8-4M4 16l8 4 8-4"/>'};
function botIcon(name) { return '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (BOT_ICONS[name] || BOT_ICONS.robot) + "</svg>"; }
function botAv(b, cls) { return '<span class="bot-av ' + (cls || "") + '" style="background:' + esc(b.color || "#5a5f73") + '">' + botIcon(b.icon) + "</span>"; }
function botById(id) { return bm.bots.find(function (b) { return b.id === id; }); }
function setMode(mode) {
  bm.mode = mode; document.body.classList.toggle("mode-bots", mode === "bots");
  $$("#modeSeg button").forEach(function (b) { b.classList.toggle("on", b.dataset.mode === mode); b.setAttribute("aria-pressed", b.dataset.mode === mode); });
  localStorage.setItem("cy.mode", mode);
  showActivity(false);
  if (mode === "bots") { loadBots().then(function () { if (bm.sel) selectBot(bm.sel, true); else { state.conv = null; botEmpty(); } }); startBotStream(); }
  else { bm.sel = null; newChat(); renderBotHead(); }
}
async function loadBots() {
  var side = $("#botSide"), stop = (!bm.bots.length && bm.mode === "bots") ? delayedSkel(side, "list", 3) : function () {}, d;
  try { d = await api("/bots"); } catch (e) { stop(); if (!bm.bots.length && side) errorState(side, "Botlar yüklenemedi: " + e.message, loadBots); return; }
  stop(); bm.bots = d.bots; bm.paused = d.paused || []; bm.settings = d.settings || {};
  if (bm.sel && !botById(bm.sel)) bm.sel = null;
  renderBotSide(); renderPauseBar(); renderBotHead();
}
function renderBotSide() {
  var el = $("#botSide"); if (!el) return;
  var h = '<div class="bs-actions"><button type="button" class="btn small" id="bsNew">' + ico("plus") + 'Yeni bot</button></div>' +
    '<div class="bs-actions four"><button type="button" class="btn small ic-only" id="bsAct" title="Etkinlik" aria-label="Etkinlik">' + ico("layers") + 'Etkinlik</button><button type="button" class="btn small ic-only" id="bsTasks" title="Görevler" aria-label="Görevler">' + ico("list") + 'Görevler</button><button type="button" class="btn small ic-only" id="bsLim" title="Limitler" aria-label="Limitler">' + ico("sliders") + 'Limitler</button><button type="button" class="btn small danger ic-only" id="bsStop" title="Tümünü durdur" aria-label="Tümünü durdur">' + ico("stop") + 'Tümünü durdur</button></div>' +
    '<div class="side-label">Botlar</div><ul class="bot-list">';
  if (!bm.bots.length) h += '<li class="side-empty">Henüz bot yok. "Yeni bot" ile oluşturun.</li>';
  bm.bots.forEach(function (b) {
    h += '<li class="bot-item' + (b.id === bm.sel ? " active" : "") + '" data-id="' + esc(b.id) + '" tabindex="0">' + botAv(b) +
      '<div class="bi-txt"><div class="bi-name">' + esc(b.name) + '</div><div class="bi-role">' + esc(b.role || cleanName(b.model || "") || "") + '</div></div>' +
      '<span class="bst st-' + esc(b.status) + '" title="' + ST_LABEL[b.status] + '"><i></i>' + ST_LABEL[b.status] + "</span></li>";
  });
  el.innerHTML = h + "</ul>";
  $("#bsNew").onclick = function () { openBotEditor(null); };
  $("#bsAct").onclick = function () { showActivity(true); };
  $("#bsTasks").onclick = function () { showTasks(true); };
  $("#bsStop").onclick = stopAllBots;
  $("#bsLim").onclick = openLimits;
  $$("#botSide .bot-item").forEach(function (li) { li.onclick = function () { selectBot(li.dataset.id); }; });

}
async function selectBot(id, keepConv) {
  bm.sel = id; showActivity(false);
  var d = await api("/bots/" + id), b = botById(id); if (b) b._threads = d.thread_list;
  renderBotHead();
  if (d.thread_list.length) { if (!keepConv || state.conv !== d.thread_list[0].id) await openConversation(d.thread_list[0].id); } else { state.conv = null; botEmpty(); }
  renderBotSide();
}
function botEmpty() {
  var b = botById(bm.sel), m = $("#messages");
  state.history = false;
  if (!b) { m.innerHTML = '<div class="bot-empty"><h2>Botlar</h2><p>Kendi botlarınızı oluşturun; her birinin kendi modeli, talimatları, araçları ve çalışma alanları olur. Botlar birbirine iş devredebilir.</p><button type="button" class="btn primary" id="beNew">' + ico("plus") + "Yeni bot</button></div>"; $("#beNew").onclick = function () { openBotEditor(null); }; return; }
  m.innerHTML = '<div class="bot-empty">' + botAv(b, "lg") + "<h2>" + esc(b.name) + "</h2><p>" + esc(b.role || "Bu botla yeni bir konuşma başlatın.") + '</p><div class="be-meta">' + esc(cleanName(b.model || "varsayılan model")) + " · " + (b.workspaces.length ? b.workspaces.length + " çalışma alanı" : "çalışma alanı yok") + "</div></div>";
}
function renderBotHead() {
  var el = $("#botHead"); if (!el) return;
  var b = bm.mode === "bots" ? botById(bm.sel) : null;
  if (!b) { el.innerHTML = ""; el.classList.add("hidden"); return; }
  el.classList.remove("hidden");
  el.innerHTML = botAv(b) + '<div class="bh-txt"><b>' + esc(b.name) + '</b><small>' + esc(cleanName(b.model || "varsayılan")) + (b.think ? " · düşünme " + esc(b.think) : "") + (b.num_ctx ? " · " + fmtK(b.num_ctx) : "") + '</small></div><span class="bst st-' + esc(b.status) + '"><i></i>' + ST_LABEL[b.status] + '</span><button type="button" class="btn small" id="bhEdit">' + ico("sliders") + "Düzenle</button>";
  $("#bhEdit").onclick = function () { openBotEditor(b.id); };
}
async function stopAllBots() {
  try { var r = await api("/bots/stop-all", { method: "POST", body: "{}" }); if (state.abort) state.abort.abort(); toast("Tümü durduruldu (" + r.cancelled + " çalışma)."); loadBots(); } catch (e) { toast(e.message); }
}
function renderPauseBar() {
  var el = $("#pauseBar"); if (!el) return;
  var actBtn = $("#bsAct");
  if (actBtn) { var bd = actBtn.querySelector(".pause-count"); if (bd) bd.remove(); if (bm.paused.length) actBtn.insertAdjacentHTML("beforeend", '<span class="pause-count" title="Duraklatılmış görev">' + bm.paused.length + "</span>"); }
  var here = bm.paused.filter(function (t) { return state.conv && (t.thread_id === state.conv || (bm.sel && t.to_bot === bm.sel)); });
  if (bm.mode !== "bots" || !here.length) { el.innerHTML = ""; el.classList.add("hidden"); return; }
  el.classList.remove("hidden");
  el.innerHTML = here.map(function (t) {
    var b = botById(t.to_bot);
    return '<div class="pause-item" data-id="' + esc(t.id) + '">' + ico("alert") + '<div class="pi-txt"><b>Görev duraklatıldı' + (b ? " — " + esc(b.name) : "") + "</b><small>" + esc(t.pause_reason || "") + '</small></div>' +
      '<button type="button" class="btn small primary" data-act="continue">Devam et</button><span class="pi-raise"><input type="number" min="1" value="' + (bm.settings.max_messages_per_task || 100) + '" aria-label="Ek mesaj"><button type="button" class="btn small" data-act="raise">Sınırı artır</button></span><button type="button" class="btn small" data-act="unlimited">Sınırsız</button></div>';
  }).join("");
  $$("#pauseBar .pause-item button").forEach(function (btn) {
    btn.onclick = async function () {
      var it = btn.closest(".pause-item"), inp = it.querySelector("input");
      var act = btn.dataset.act, amt = +inp.value || 0;
      if (act === "raise" && amt < 1) { toast("Geçerli bir sayı girin."); return; }
      it.querySelectorAll("button").forEach(function (x) { x.disabled = true; }); btn.classList.add("loading"); btn.dataset.lbl = btn.textContent; btn.textContent = "...";
      try {
        var t = await api("/bots/tasks/" + it.dataset.id + "/resume", { method: "POST", body: JSON.stringify({ action: act, amount: amt }) });
        var st = t && t.task && t.task.status;
        toast(st === "cancelled" || st === "interrupted" ? "Bu görev artık beklemiyordu; kapatıldı." : ({ continue: "Görev devam ediyor.", raise: "Sınır " + amt + " artırıldı; görev devam ediyor.", unlimited: "Görev sınırsız yapıldı ve devam ediyor." }[act] || "Tamam"));
        bm.paused = bm.paused.filter(function (x) { return x.id !== it.dataset.id; }); renderPauseBar(); loadBots();
      } catch (e) { toast("İşlem başarısız: " + e.message); it.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); btn.textContent = btn.dataset.lbl; btn.classList.remove("loading"); }
    };
  });
}
async function startBotStream() {
  if (bm.stream) return;
  var ctl = new AbortController(); bm.stream = ctl;
  try {
    var r = await fetch("/ui/api/bots/activity/stream", { headers: { "X-Tilvar-UI": "1" }, signal: ctl.signal });
    var rd = r.body.getReader(), dec = new TextDecoder(), buf = "";
    while (true) {
      var c = await rd.read(); if (c.done) break;
      buf += dec.decode(c.value, { stream: true }); var i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        var line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
        if (line.indexOf("data:") !== 0) continue;
        onBotEvent(JSON.parse(line.slice(5)));
      }
    }
  } catch (e) {}
  bm.stream = null;
  if (bm.mode === "bots") setTimeout(startBotStream, 2000);
}
function onBotEvent(ev) {
  if (ev.type === "status") { var b = botById(ev.bot_id); if (b && b.status !== ev.status) { b.status = ev.status; renderBotSide(); renderBotHead(); } return; }
  if (ev.type === "paused") { loadBots(); return; }
  if (ev.type === "task") { if (!$("#activityView").classList.contains("hidden") && bm.view === "tasks") showTasks(true); return; }
  if (ev.type === "thread") { if (ev.thread_id === state.conv && !state.busy && bm.mode === "bots") { clearTimeout(bm.reloadT); bm.reloadT = setTimeout(function () { if (state.conv && !state.busy) openConversation(state.conv); }, 300); } return; }
  if (ev.type === "activity") {
    var it = ev.item; bm.act.unshift(it);
    if (!$("#activityView").classList.contains("hidden") && bm.view !== "tasks") renderActivity();
    if (it.kind === "resumed" || it.kind === "stopped") loadBots();
    var mine = it.thread_id === state.conv || (it.data && it.data.target_thread === state.conv);
    if (mine && !state.busy && bm.mode === "bots" && it.kind !== "user") { clearTimeout(bm.reloadT); bm.reloadT = setTimeout(function () { if (state.conv && !state.busy) openConversation(state.conv); }, 500); }
  }
}
var ACT_LABEL = { message: "Mesaj", result: "Sonuç", tool: "Araç", file: "Dosya", paused: "Duraklatıldı", resumed: "Devam", stopped: "Durduruldu", report: "Rapor", reply: "Yanıt", user: "Kullanıcı", error: "Hata", bot: "Bot" };
var TASK_ST = { queued: "Sırada", running: "Çalışıyor", waiting: "Bekliyor", done: "Tamamlandı", error: "Hata", failed: "Hata", cancelled: "Durduruldu", interrupted: "Durduruldu", paused: "Duraklatıldı" };
function dur(a, b) { var s = Math.max(0, Math.round(((b || Date.now() / 1000) - a))); return s < 60 ? s + " sn" : Math.floor(s / 60) + " dk " + (s % 60) + " sn"; }
async function showTasks(on) {
  var v = $("#activityView"); if (!v) return;
  bm.view = on ? "tasks" : null;
  v.classList.toggle("hidden", !on); document.body.classList.toggle("act-open", !!on);
  if (!on) return;
  var stopS = v.querySelector(".tk-row, .ac-empty") ? function () {} : delayedSkel(v, "rows", 5);
  var d; try { d = await api("/bots/tasks/list?limit=150"); } catch (e) { stopS(); errorState(v, "Görevler yüklenemedi: " + e.message, function () { showTasks(true); }); return; }
  stopS();
  var rows = d.tasks.filter(function (t) { return t.kind === "delegate"; }).map(function (t) {
    var to = botById(t.to_bot), fr = t.from_bot ? botById(t.from_bot) : null, live = t.status === "running" || t.status === "queued" || t.status === "waiting";
    return '<div class="tk-row" data-id="' + esc(t.id) + '" data-tid="' + esc(t.thread_id || "") + '" data-bot="' + esc(t.to_bot || "") + '">' + (to ? botAv(to, "sm") : "") +
      '<div class="ac-main"><div class="ac-head"><b>' + esc(t.from_name || (fr ? fr.name : "Kullanıcı")) + "</b>" + ico("chev") + "<b>" + esc(t.to_name || "?") + '</b><span class="tk-st s-' + esc(t.status) + '">' + (TASK_ST[t.status] || t.status) + "</span>" + (t.slot ? '<span class="ac-kind">Slot ' + t.slot + "</span>" : "") + '<span class="ac-time">#' + esc(t.id.slice(0, 6)) + " · " + dur(t.created_at, t.finished_at) + "</span>" +
      (live ? '<button type="button" class="btn small" data-act="stop">' + ico("stop") + "Durdur</button>" : '<button type="button" class="btn small" data-act="retry">Yeniden dene</button>') + '</div><div class="ac-text">' + esc((t.message || "").slice(0, 240)) + "</div></div></div>";
  }).join("") || '<div class="muted ac-empty">Henüz görev yok.</div>';
  v.innerHTML = '<div class="ac-top"><h2>' + ico("list") + 'Görevler</h2><span class="ac-live"><i></i>Canlı</span><button type="button" class="icon-btn" id="tkClose" aria-label="Kapat">' + ico("x") + '</button></div><div class="ac-list">' + rows + "</div>";
  $("#tkClose").onclick = function () { showTasks(false); };
  $$("#activityView .tk-row").forEach(function (r) {
    r.onclick = async function (e) {
      var btn = e.target.closest("button[data-act]");
      if (btn) { e.stopPropagation(); btn.disabled = true; try { await api("/bots/tasks/" + r.dataset.id + "/" + btn.dataset.act, { method: "POST", body: "{}" }); toast(btn.dataset.act === "stop" ? "Görev durduruldu." : "Görev yeniden başlatıldı."); } catch (er) { toast(er.message); } showTasks(true); return; }
      if (r.dataset.bot) { showTasks(false); await selectBot(r.dataset.bot); }
    };
  });
}
async function showActivity(on) {
  var v = $("#activityView"); if (!v) return;
  bm.view = on ? "activity" : null;
  v.classList.toggle("hidden", !on); document.body.classList.toggle("act-open", !!on);
  if (on) { bm.act = await api("/bots/activity/list?limit=200" + (bm.actFilter ? "&bot=" + encodeURIComponent(bm.actFilter) : "")); renderActivity(); }
}
function renderActivity() {
  var v = $("#activityView");
  var opts = '<option value="">Tüm botlar</option>' + bm.bots.map(function (b) { return '<option value="' + esc(b.id) + '"' + (b.id === bm.actFilter ? " selected" : "") + ">" + esc(b.name) + "</option>"; }).join("");
  var rows = bm.act.filter(function (a) { return !bm.actFilter || a.bot_id === bm.actFilter || (a.data && a.data.to === bm.actFilter); }).slice(0, 300).map(function (a) {
    var b = botById(a.bot_id), to = a.data && a.data.to_name ? '<span class="ac-to">' + ico("chev") + esc(a.data.to_name) + "</span>" : "";
    var t = new Date(a.ts * 1000).toLocaleTimeString("tr-TR");
    var link = a.thread_id ? '<button type="button" class="ac-link" data-tid="' + esc(a.thread_id) + '" data-bot="' + esc(a.bot_id || "") + '">Konuşmaya git</button>' : "";
    return '<div class="ac-row k-' + esc(a.kind) + '">' + (b ? botAv(b, "sm") : '<span class="bot-av sm sys">' + ico("info") + "</span>") +
      '<div class="ac-main"><div class="ac-head"><b>' + esc(b ? b.name : (a.kind === "user" ? "Kullanıcı" : "Sistem")) + "</b>" + to + '<span class="ac-kind">' + esc(ACT_LABEL[a.kind] || a.kind) + '</span><span class="ac-time">' + t + "</span>" + link + '</div><div class="ac-text">' + esc((a.text || "").slice(0, 600)) + "</div></div></div>";
  }).join("") || '<div class="muted ac-empty">Henüz etkinlik yok.</div>';
  v.innerHTML = '<div class="ac-top"><h2>' + ico("layers") + 'Etkinlik</h2><span class="ac-live"><i></i>Canlı</span><select id="acFilter" aria-label="Bot filtresi">' + opts + '</select><button type="button" class="icon-btn" id="acClose" aria-label="Kapat">' + ico("x") + '</button></div><div class="ac-list">' + rows + "</div>";
  $("#acFilter").onchange = function (e) { bm.actFilter = e.target.value; showActivity(true); };
  $("#acClose").onclick = function () { showActivity(false); };
  $$("#activityView .ac-link").forEach(function (l) { l.onclick = async function () { var tb = l.dataset.bot; showActivity(false); if (tb) { await selectBot(tb); } else { await openConversation(l.dataset.tid); } renderBotSide(); }; });
}
// ---- editor ----
function loadParInfo() {
  var el = $("#edParInfo"); if (!el) return;
  api("/bots/info/parallel").then(function (d) {
    var np = d.num_parallel ? "OLLAMA_NUM_PARALLEL=" + d.num_parallel : "OLLAMA_NUM_PARALLEL ayarlı değil (Ollama varsayılanı)";
    var ld = (d.loaded || []).map(function (m) { return m.name; }).join(", ");
    el.textContent = np + (ld ? " · Yüklü modeller: " + ld : " · Şu an yüklü model yok");
  }).catch(function () { el.textContent = ""; });
}
async function openBotEditor(id) {
  setTimeout(loadParInfo, 400);
  if (!bm.catalog) { try { bm.catalog = (await api("/bots/catalog")).tools; } catch (e) { bm.catalog = []; } }
  var b = id ? Object.assign({}, botById(id)) : { name: "", role: "", system_prompt: "", model: modelId(), think: "", num_ctx: null, tools: ["web_search", "url_reader", "calculator", "datetime"], color: BOT_COLORS[bm.bots.length % BOT_COLORS.length], unlimited: false, unlimited_peers: [], workspaces: [] };
  var m = $("#botModal");
  if (!m) { m = document.createElement("div"); m.id = "botModal"; m.className = "modal hidden"; document.body.appendChild(m); m.addEventListener("mousedown", function (e) { if (e.target === m) m.classList.add("hidden"); }); }
  var models = (state.models || []);
  var ctxs = [["", "Varsayılan"], [4096, "4K"], [8192, "8K"], [16384, "16K"], [32768, "32K"], [65536, "64K"], [131072, "128K"]];
  m.innerHTML = '<div class="modal-box bot-ed" role="dialog" aria-modal="true" aria-label="Bot düzenle"><div class="modal-head"><h2>' + (id ? "Botu düzenle" : "Yeni bot") + '</h2><button type="button" class="icon-btn" id="edClose" aria-label="Kapat">' + ico("x") + "</button></div>" +
    '<div class="ed-body"><div class="ed-grid"><div class="ed-col">' +
    '<div class="ed-ident"><span id="edAv">' + botAv({ color: b.color, icon: b.icon }, "lg") + '</span><div class="ed-colors">' + BOT_COLORS.map(function (c) { return '<button type="button" class="sw' + (c === b.color ? " on" : "") + '" data-c="' + c + '" style="background:' + c + '" aria-label="Renk ' + c + '"></button>'; }).join("") + "</div></div>" +
    '<div class="ed-icons" id="edIcons">' + Object.keys(BOT_ICONS).map(function (k) { return '<button type="button" class="ic' + ((b.icon || "robot") === k ? " on" : "") + '" data-i="' + k + '" title="' + k + '">' + botIcon(k) + "</button>"; }).join("") + "</div>" +
    '<label class="fld"><span>Ad</span><input id="edName" maxlength="60" value="' + esc(b.name) + '" placeholder="ör. Araştırmacı"></label>' +
    '<label class="fld"><span>Görev / kısa açıklama</span><input id="edRole" maxlength="300" value="' + esc(b.role || "") + '" placeholder="ör. İnternette araştırma yapar, kaynaklı özet çıkarır"></label>' +
    '<label class="fld"><span>Talimatlar (sistem istemi)</span><textarea id="edPrompt" rows="7" placeholder="Bu bot nasıl davranmalı?">' + esc(b.system_prompt || "") + "</textarea></label>" +
    '<div class="fld"><span>Model</span><div class="ed-model"><button type="button" class="model-trigger" id="edModelBtn">' + ico("cpu") + '<span id="edModelLbl">' + esc(cleanName(b.model || "Varsayılan")) + "</span>" + ico("chev", "ico chev-d") + '</button><div class="popover model-pop hidden" id="edModelPop"><div class="pop-search">' + ico("search") + '<input id="edModelQ" placeholder="Model ara" autocomplete="off"></div><div class="pop-list" id="edModelList"></div></div></div></div>' +
    '<div class="ed-row2"><div class="fld"><span>Düşünme</span><div class="seg" id="edThink">' + [["", "Varsayılan"], ["off", "Kapalı"], ["on", "Açık"], ["low", "Düşük"], ["high", "Yüksek"]].map(function (o) { return '<button type="button" data-v="' + o[0] + '"' + ((b.think || "") === o[0] ? ' class="on"' : "") + ">" + o[1] + "</button>"; }).join("") + "</div></div>" +
    '<label class="fld"><span>Bağlam penceresi</span><select id="edCtx">' + ctxs.map(function (c) { return '<option value="' + c[0] + '"' + (String(b.num_ctx || "") === String(c[0]) ? " selected" : "") + ">" + c[1] + "</option>"; }).join("") + "</select></label></div>" +
    '</div><div class="ed-col">' +
    '<div class="fld"><span>Araçlar</span><div class="ed-tools">' + bm.catalog.map(function (t) { return '<label class="chk"><input type="checkbox" value="' + esc(t.id) + '"' + (b.tools.indexOf(t.id) >= 0 ? " checked" : "") + "><span><b>" + esc(t.name) + "</b><small>" + esc((t.description || "").slice(0, 70)) + "</small></span></label>"; }).join("") + "</div></div>" +
    '<div class="fld"><span>Çalışma alanları</span><div class="ed-ws" id="edWs"></div>' + (id ? '<button type="button" class="btn small" id="edWsAdd">' + ico("folder") + "Klasör ekle</button>" : '<small class="muted">Botu kaydettikten sonra klasör ekleyebilirsiniz. Varsayılan: yok.</small>') + "</div>" +
    '<div class="fld"><span>Çalıştırma</span><small id="edParInfo" class="par-info"></small><label class="chk"><input type="checkbox" id="edPar"' + (b.parallel ? " checked" : "") + '><span><b>Paralel çalışabilir</b><small>Bu bot ikinci üretim slotunu kullanabilir (en fazla 2 eşzamanlı). İki farklı model aynı anda belleğe yüklenir; VRAM yetmezse Ollama modelleri değiştirir ve yavaşlar. Aynı model için Ollama tarafındaki OLLAMA_NUM_PARALLEL ayarı önemlidir.</small></span></label></div>' +
    '<div class="fld"><span>Limitler</span><label class="chk"><input type="checkbox" id="edUnl"' + (b.unlimited ? " checked" : "") + '><span><b>Sınırsız</b><small>Bu botun gönderdiği mesajlar görev sınırına sayılmaz</small></span></label>' +
    (bm.bots.filter(function (x) { return x.id !== id; }).length ? '<small class="muted">Sınırsız iletişim kurabileceği botlar</small><div class="ed-peers">' + bm.bots.filter(function (x) { return x.id !== id; }).map(function (x) { return '<label class="chk sm"><input type="checkbox" value="' + esc(x.id) + '"' + ((b.unlimited_peers || []).indexOf(x.id) >= 0 ? " checked" : "") + "><span>" + esc(x.name) + "</span></label>"; }).join("") + "</div>" : "") + "</div>" +
    '</div></div></div><div class="ed-foot">' + (id ? '<button type="button" class="btn small danger" id="edDel">' + ico("trash") + 'Sil</button><button type="button" class="btn small" id="edDup">' + ico("copy") + "Çoğalt</button>" + '<button type="button" class="btn small danger" id="edReset">' + ico("refresh") + "Botu sıfırla</button>" : "") + '<span class="ed-sp"></span><span class="ed-confirm hidden" id="edConfirm">Bot ve konuşmaları silinsin mi? <button type="button" class="btn small danger" id="edDelYes">Evet, sil</button><button type="button" class="btn small" id="edDelNo">Vazgeç</button></span><button type="button" class="btn" id="edCancel">Vazgeç</button><button type="button" class="btn primary" id="edSave">Kaydet</button></div></div>';
  m.classList.remove("hidden");
  var color = b.color, think = b.think || "", model = b.model || "";
  function drawWs() {
    var w = $("#edWs"), cur = id ? (botById(id) || b).workspaces : [];
    w.innerHTML = cur.length ? cur.map(function (x) { return '<div class="ws-row" data-wid="' + esc(x.id) + '">' + ico("folder") + '<div class="ws-txt"><b>' + esc(x.name) + "</b><small>" + esc(x.path) + '</small></div><div class="seg sm"><button type="button" data-m="ro"' + (x.mode === "ro" ? ' class="on"' : "") + '>Salt okunur</button><button type="button" data-m="rw"' + (x.mode === "rw" ? ' class="on"' : "") + '>Okuma-yazma</button></div><button type="button" class="icon-btn ws-del" aria-label="Kaldır" title="Kaldır">' + ico("x") + "</button></div>"; }).join("") : '<small class="muted">Çalışma alanı yok.</small>';
    $$("#edWs .ws-row").forEach(function (r) {
      r.querySelectorAll(".seg button").forEach(function (sb) { sb.onclick = async function () { await api("/bots/" + id + "/workspaces/" + r.dataset.wid, { method: "PATCH", body: JSON.stringify({ mode: sb.dataset.m }) }); await loadBots(); drawWs(); }; });
      r.querySelector(".ws-del").onclick = async function () { await api("/bots/" + id + "/workspaces/" + r.dataset.wid, { method: "DELETE" }); await loadBots(); drawWs(); };
    });
  }
  drawWs();
  function upAv() { $("#edAv").innerHTML = botAv({ color: color, icon: (($("#edIcons .ic.on") || {}).dataset || {}).i }, "lg"); }
  $$("#edIcons .ic").forEach(function (x) { x.onclick = function () { $$("#edIcons .ic").forEach(function (y) { y.classList.toggle("on", y === x); }); upAv(); }; });
  upAv(); $("#edName").oninput = upAv;
  $$("#botModal .sw").forEach(function (s) { s.onclick = function () { color = s.dataset.c; $$("#botModal .sw").forEach(function (x) { x.classList.toggle("on", x === s); }); upAv(); }; });
  $$("#edThink button").forEach(function (s) { s.onclick = function () { think = s.dataset.v; $$("#edThink button").forEach(function (x) { x.classList.toggle("on", x === s); }); }; });
  function drawModels() {
    var q = ($("#edModelQ").value || "").toLowerCase();
    $("#edModelList").innerHTML = models.filter(function (x) { return !q || (x.id + " " + (x.display_name || "")).toLowerCase().indexOf(q) >= 0; }).map(function (x) {
      return '<button type="button" class="mrow' + (x.id === model ? " sel" : "") + '" data-id="' + esc(x.id) + '"><span class="mname"><b>' + esc(cleanName(x.display_name || x.id)) + "</b><small>" + esc(sizeLabel(x)) + '</small></span><span class="caps">' + badges(x) + "</span></button>";
    }).join("") || '<div class="muted pd-empty">Model yok</div>';
    $$("#edModelList .mrow").forEach(function (r) { r.onclick = function () { model = r.dataset.id; $("#edModelLbl").textContent = cleanName(model); $("#edModelPop").classList.add("hidden"); }; });
  }
  $("#edModelBtn").onclick = function () { var p = $("#edModelPop"); p.classList.toggle("hidden"); drawModels(); $("#edModelQ").focus(); };
  $("#edModelQ").oninput = drawModels;
  $("#edClose").onclick = $("#edCancel").onclick = function () { m.classList.add("hidden"); };
  if (id) {
    $("#edWsAdd").onclick = function () { proj.onPick = async function (p) { try { await api("/bots/" + id + "/workspaces", { method: "POST", body: JSON.stringify({ path: p, mode: "rw" }) }); await loadBots(); drawWs(); } catch (e) { toast(e.message); } }; openProjectModal(); };
    $("#edReset").onclick = function () {
      var c = document.createElement("div"); c.className = "modal"; c.id = "resetConfirm";
      c.innerHTML = '<div class="modal-box confirm-box" role="alertdialog" aria-modal="true"><h2>Botu sıfırla</h2><p>Bu botun tüm konuşma geçmişi silinecek. Ayarları korunur.</p><div class="cf-foot"><button type="button" class="btn" id="rcNo">İptal</button><button type="button" class="btn danger" id="rcYes">Sıfırla</button></div></div>';
      document.body.appendChild(c);
      var close = function () { c.remove(); };
      c.addEventListener("mousedown", function (e) { if (e.target === c) close(); });
      c.querySelector("#rcNo").onclick = close;
      c.querySelector("#rcYes").onclick = async function () {
        this.disabled = true;
        try { var r = await api("/bots/" + id + "/reset", { method: "POST", body: "{}" }); close(); m.classList.add("hidden"); toast("Bot sıfırlandı (" + r.removed + " mesaj silindi)."); await loadBots(); if (bm.sel === id) { state.conv = null; await selectBot(id); } }
        catch (e) { this.disabled = false; toast("Sıfırlanamadı: " + e.message); }
      };
    };
    $("#edDel").onclick = function () { $("#edConfirm").classList.remove("hidden"); };
    $("#edDelNo").onclick = function () { $("#edConfirm").classList.add("hidden"); };
    $("#edDelYes").onclick = async function () { await api("/bots/" + id, { method: "DELETE" }); m.classList.add("hidden"); if (bm.sel === id) { bm.sel = null; state.conv = null; } await loadBots(); botEmpty(); toast("Bot silindi."); };
    $("#edDup").onclick = async function () { var n = await api("/bots/" + id + "/duplicate", { method: "POST", body: "{}" }); m.classList.add("hidden"); await loadBots(); selectBot(n.id); };
  }
  $("#edSave").onclick = async function () {
    var data = { name: $("#edName").value.trim(), role: $("#edRole").value.trim(), system_prompt: $("#edPrompt").value, model: model, think: think, num_ctx: +$("#edCtx").value || null, color: color,
      tools: $$("#botModal .ed-tools input:checked").map(function (x) { return x.value; }), unlimited: $("#edUnl").checked, parallel: $("#edPar").checked, icon: (($("#edIcons .ic.on") || {}).dataset || {}).i || "robot", unlimited_peers: $$("#botModal .ed-peers input:checked").map(function (x) { return x.value; }) };
    if (!data.name) { toast("Bot adı gerekli."); return; }
    try { var r = await api(id ? "/bots/" + id : "/bots", { method: id ? "PUT" : "POST", body: JSON.stringify(data) }); m.classList.add("hidden"); await loadBots(); selectBot(r.id, !!id); toast(id ? "Bot kaydedildi." : "Bot oluşturuldu."); } catch (e) { toast(e.message); }
  };
}
async function openLimits() {
  var s = bm.settings, m = $("#limModal");
  if (!m) { m = document.createElement("div"); m.id = "limModal"; m.className = "modal hidden"; document.body.appendChild(m); m.addEventListener("mousedown", function (e) { if (e.target === m) m.classList.add("hidden"); }); }
  function num(k, l, hint) { return '<label class="fld"><span>' + l + '</span><input type="number" data-k="' + k + '" value="' + esc(s[k]) + '">' + (hint ? "<small class=muted>" + hint + "</small>" : "") + "</label>"; }
  function chk(k, l) { return '<label class="chk"><input type="checkbox" data-k="' + k + '"' + (s[k] ? " checked" : "") + "><span><b>" + l + "</b></span></label>"; }
  m.innerHTML = '<div class="modal-box lim-box" role="dialog" aria-modal="true" aria-label="Bot limitleri"><div class="modal-head"><h2>Bot limitleri</h2><button type="button" class="icon-btn" id="limClose" aria-label="Kapat">' + ico("x") + '</button></div><div class="ed-body">' +
    chk("limit_enabled", "Görev başına mesaj sınırı açık") + '<div class="ed-row2">' + num("max_messages_per_task", "Görev başına botlar arası mesaj", "Sınırda görev duraklatılır, iptal edilmez") + num("continue_allowance", "\"Devam et\" ile eklenecek mesaj") + "</div>" +
    chk("loop_detection", "Döngü algılama") + '<div class="ed-row2">' + num("loop_rounds", "Döngü tur sayısı") + num("max_depth", "En fazla devretme derinliği") + "</div>" +
    '<div class="ed-row2">' + num("wait_timeout_seconds", "Bekleme zaman aşımı (sn)") + num("concurrency", "Aynı anda model üretimi") + "</div>" +
    '<label class="fld"><span>Sınırsız bot çiftleri (her satır: bot1,bot2)</span><textarea id="limPairs" rows="3">' + esc((s.pair_allowlist || []).map(function (p) { return p.join(","); }).join("\n")) + "</textarea></label>" +
    chk("expose_api", "Botları /v1 API'de model olarak göster (bot:<ad>)") +
    '</div><div class="ed-foot"><span class="ed-sp"></span><button type="button" class="btn" id="limCancel">Vazgeç</button><button type="button" class="btn primary" id="limSave">Kaydet</button></div></div>';
  m.classList.remove("hidden");
  $("#limClose").onclick = $("#limCancel").onclick = function () { m.classList.add("hidden"); };
  $("#limSave").onclick = async function () {
    var body = {}; $$("#limModal [data-k]").forEach(function (i) { body[i.dataset.k] = i.type === "checkbox" ? i.checked : +i.value; });
    body.pair_allowlist = $("#limPairs").value.split("\n").map(function (l) { return l.split(",").map(function (x) { return x.trim(); }).filter(Boolean); }).filter(function (p) { return p.length === 2; });
    try { bm.settings = await api("/bots/settings/limits", { method: "PUT", body: JSON.stringify(body) }); m.classList.add("hidden"); toast("Limitler kaydedildi."); } catch (e) { toast(e.message); }
  };
}
function initBots() {
  $$("#modeSeg button").forEach(function (b) { b.onclick = function () { if (bm.mode !== b.dataset.mode) setMode(b.dataset.mode); }; });
  if (localStorage.getItem("cy.mode") === "bots") setMode("bots");
}

(async function init() {
  var cw = $(".composer-wrap");
  if (cw && !$("#jumpBtn")) cw.insertAdjacentHTML("afterbegin", '<button type="button" class="jump-btn hidden" id="jumpBtn" aria-label="En alta in" title="En alta in">' + ico("arrowDown") + '<span class="jump-dot" aria-hidden="true"></span></button>');
  initScrollFollow();
  showEmpty(); setBusy(false);
  var saved = localStorage.getItem("cy.info");
  setInfo(saved === null ? window.innerWidth >= 1280 : saved === "1");
  await loadModels(); loadConversations(); renderProjectPill(); initBots();
})();

// ---------- custom select popover (replaces native <select> UI everywhere) ----------
var CSEL_DESC = {
  autoCmdSel: { "": "Ayarlardaki varsayılanı kullan", "0": "Her komuttan önce sor", "1": "Tehlikeli komutlar yine sorulur" }
};
var cselPop = null, cselOwner = null;
function cselClose() { if (cselPop) { cselPop.remove(); cselPop = null; } if (cselOwner) { cselOwner.setAttribute("aria-expanded", "false"); cselOwner = null; } }
function cselLabel(sel) { var o = sel.options[sel.selectedIndex]; return o ? o.textContent : ""; }
function cselSync(sel) { var b = sel._csBtn; if (b) { var t = b.querySelector(".cs-val"); var lab = cselLabel(sel); if (t && t.textContent !== lab) t.textContent = lab; if (b.disabled !== sel.disabled) b.disabled = sel.disabled; } }
function cselOpen(sel) {
  var btn = sel._csBtn; if (!btn) return;
  if (cselOwner === btn) { cselClose(); return; }
  cselClose();
  var pop = document.createElement("div"); pop.className = "csel-pop"; pop.setAttribute("role", "listbox");
  var desc = CSEL_DESC[sel.id] || {};
  Array.prototype.forEach.call(sel.options, function (o, i) {
    var it = document.createElement("button"); it.type = "button"; it.className = "csel-opt" + (i === sel.selectedIndex ? " sel" : "");
    it.setAttribute("role", "option"); it.setAttribute("aria-selected", i === sel.selectedIndex ? "true" : "false"); it.dataset.i = i; it.tabIndex = -1;
    var d = o.dataset.desc || desc[o.value] || "";
    it.innerHTML = '<span class="cs-txt"><span class="cs-name">' + esc(o.textContent) + "</span>" + (d ? '<small class="cs-desc">' + esc(d) + "</small>" : "") + "</span>" + (i === sel.selectedIndex ? ico("check", "ico cs-check") : "");
    it.disabled = o.disabled;
    it.onclick = function () { cselPick(sel, i); };
    pop.appendChild(it);
  });
  document.body.appendChild(pop);
  var r = btn.getBoundingClientRect(), ph = pop.offsetHeight, pw = Math.max(pop.offsetWidth, r.width, 220);
  pop.style.minWidth = pw + "px";
  var up = (window.innerHeight - r.bottom < ph + 12) && r.top > ph + 12;
  pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - pw - 8)) + "px";
  pop.style.top = (up ? r.top - ph - 6 : r.bottom + 6) + "px";
  pop.classList.toggle("up", up);
  cselPop = pop; cselOwner = btn; btn.setAttribute("aria-expanded", "true");
  var cur = pop.querySelector(".csel-opt.sel") || pop.querySelector(".csel-opt"); if (cur) cur.focus();
}
function cselPick(sel, i) {
  if (sel.selectedIndex !== i) { sel.selectedIndex = i; sel.dispatchEvent(new Event("input", { bubbles: true })); sel.dispatchEvent(new Event("change", { bubbles: true })); }
  cselSync(sel); var b = sel._csBtn; cselClose(); if (b) b.focus();
}
function cselEnhance(root) {
  (root.querySelectorAll ? root.querySelectorAll("select") : []).forEach(function (sel) {
    if (sel._csBtn || sel.multiple) return;
    var b = document.createElement("button"); b.type = "button"; b.className = "csel-btn" + (sel.id === "autoCmdSel" ? " pill" : "");
    b.setAttribute("aria-haspopup", "listbox"); b.setAttribute("aria-expanded", "false");
    if (sel.getAttribute("aria-label")) b.setAttribute("aria-label", sel.getAttribute("aria-label"));
    b.innerHTML = (sel.id === "autoCmdSel" ? ico("tool") : "") + '<span class="cs-val"></span>' + ico("chev", "ico cs-chev");
    sel.classList.add("csel-native"); sel.tabIndex = -1; sel.setAttribute("aria-hidden", "true");
    sel.insertAdjacentElement("afterend", b); sel._csBtn = b;
    b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); cselOpen(sel); };
    b.onkeydown = function (e) { if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") { e.preventDefault(); cselOpen(sel); } };
    sel.addEventListener("change", function () { cselSync(sel); });
    cselSync(sel);
  });
}
document.addEventListener("keydown", function (e) {
  if (!cselPop) return;
  var opts = Array.prototype.slice.call(cselPop.querySelectorAll(".csel-opt:not([disabled])")), i = opts.indexOf(document.activeElement);
  if (e.key === "Escape") { e.preventDefault(); var b = cselOwner; cselClose(); if (b) b.focus(); }
  else if (e.key === "ArrowDown") { e.preventDefault(); (opts[Math.min(opts.length - 1, i + 1)] || opts[0]).focus(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); (opts[Math.max(0, i - 1)] || opts[0]).focus(); }
  else if (e.key === "Home") { e.preventDefault(); opts[0].focus(); }
  else if (e.key === "End") { e.preventDefault(); opts[opts.length - 1].focus(); }
  else if (e.key === "Enter" || e.key === " ") { if (i >= 0) { e.preventDefault(); opts[i].click(); } }
  else if (e.key === "Tab") { cselClose(); }
});
document.addEventListener("mousedown", function (e) { if (cselPop && !cselPop.contains(e.target) && !(cselOwner && cselOwner.contains(e.target))) cselClose(); }, true);
window.addEventListener("resize", cselClose);
document.addEventListener("scroll", function (e) { if (cselPop && !cselPop.contains(e.target)) cselClose(); }, true);
new MutationObserver(function (muts) {
  var need = false;
  muts.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1 && (n.tagName === "SELECT" || (n.querySelector && n.querySelector("select")))) need = true; });
    if (m.type === "attributes" && m.target._csBtn) cselSync(m.target); });
  if (need) cselEnhance(document);
  document.querySelectorAll("select").forEach(cselSync);
}).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled", "selected"] });
cselEnhance(document);
