/* Quét Giá iPhone – giao diện */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function api(name, ...args) {
  let r;
  try {
    r = await fetch("/api/" + name, {
      method: "POST", headers: { "Content-Type": "application/json", "X-Token": window.API_TOKEN || "" },
      body: JSON.stringify(args)
    });
  } catch (e) {
    _fails = name === "state" ? _fails + 1 : 3;
    if (_fails >= 3 && !window._updating && name !== "update_status") offline();
    throw new Error("Tool đã tắt – đóng cửa sổ này rồi mở lại QuetGiaIPhone.exe");
  }
  _fails = 0;
  const j = await r.json();
  if (j && j.__err) throw new Error(j.__err);
  return j;
}

let _offShown = false, _fails = 0;
function offline() {
  if (_offShown) return;
  _offShown = true;
  const d = document.createElement("div");
  d.style.cssText = "position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.6);display:grid;place-items:center";
  d.innerHTML = `<div style="background:#fff;color:#111;border-radius:14px;padding:24px 28px;max-width:420px;font:15px Segoe UI,Arial;box-shadow:0 10px 40px rgba(0,0,0,.4)">
    <b style="font-size:17px">Tool đã tắt</b><br><br>Phần chạy nền của tool không còn hoạt động nên không lấy / copy giá được.<br>
    Hãy <b>đóng cửa sổ này</b> rồi mở lại <b>QuetGiaIPhone.exe</b>.<br><br>
    <button style="padding:8px 18px;border-radius:8px;border:0;background:#dc2626;color:#fff;font-weight:700;cursor:pointer" onclick="window.close()">Đóng cửa sổ</button></div>`;
  document.body.appendChild(d);
}

function toast(msg, err) {
  const d = document.createElement("div");
  if (err) d.className = "err";
  d.textContent = msg;
  $("#toast").appendChild(d);
  setTimeout(() => d.remove(), err ? 6000 : 3200);
}

function dialog(title, html, okText) {
  return new Promise(res => {
    $("#dlgT").textContent = title;
    $("#dlgB").innerHTML = html;
    $("#dlgOk").hidden = !okText; $("#dlgNo").hidden = false;
    if (okText) $("#dlgOk").textContent = okText;
    $("#ov").hidden = false;
    const close = v => { $("#ov").hidden = true; $("#dlgOk").onclick = $("#dlgNo").onclick = null; res(v); };
    $("#dlgOk").onclick = () => close(true);
    $("#dlgNo").onclick = () => close(false);
  });
}

const money = (v, unit = "dong") => {
  if (!v) return "";
  if (unit === "nghin") v = Math.round(v / 1000);
  return v.toLocaleString("de-DE");
};

/* ---------------------------------------------------------------- điều hướng */
const TITLES = {
  groups: ["Bảng giá theo nhóm", "Bấm 1 ô để copy giá · nút 📋 Copy để copy cả bảng"],
  list: ["Danh sách giá", "Tất cả biến thể, giá mới nhất và giá lần trước"],
  changes: ["Thay đổi giá", "Những lần đối thủ đổi giá hoặc đổi tình trạng hàng"],
  links: ["Link đối thủ", "Danh sách trang sản phẩm tool sẽ quét"],
  log: ["Nhật ký", "Chi tiết từng lần quét"],
  settings: ["Cài đặt", "Google Sheet, tự quét, thứ tự model…"],
};
let page = "groups";
function go(p) {
  page = p;
  $$(".nav").forEach(n => n.classList.toggle("on", n.dataset.p === p));
  $$(".page").forEach(s => s.classList.toggle("on", s.id === "p-" + p));
  $("#title").textContent = TITLES[p][0];
  $("#sub").textContent = TITLES[p][1];
  const mini = p === "settings";
  $("#miniLog").style.display = $("#miniLogL").style.display = mini ? "" : "none";
  if (p === "groups") loadGroups();
  if (p === "list") loadList();
  if (p === "changes") loadChanges();
  if (p === "links") loadLinks();
  if (p === "log") loadErrors();
  if (p === "settings") loadSettings();
}
$$(".nav").forEach(n => n.onclick = () => go(n.dataset.p));
$("#fold").onclick = () => $("#side").classList.toggle("mini");

async function openWeb(u) {
  if (!u) return;
  let ok = false;
  try { ok = await api("open_url", u); } catch (e) { /* */ }
  if (!ok) window.open(u, "_blank");
  toast("Đang mở: " + u.replace(/^https?:\/\//, ""));
}

/* ---------------------------------------------------------------- bảng nhóm */
const MY_SHOP = "Hoàng Phát 360";
let unit = "nghin", gData = { groups: [], competitors: [], compare: [] }, view = "cmp";
$$("#viewSeg div").forEach(d => d.onclick = () => { view = d.dataset.v; renderGroups(); });
function setUnit(u) {
  unit = u;
  $$("#unitSeg div").forEach(d => d.classList.toggle("on", d.dataset.u === u));
}
$$("#unitSeg div").forEach(d => d.onclick = () => {
  setUnit(d.dataset.u); renderGroups();
  api("save_settings", { don_vi_copy: unit }).catch(() => {});
});
$("#gDoiThu").onchange = loadGroups;

/* ---- tích chọn shop muốn quét (lưu vào config.json: shop_khong_quet) */
let skipShops = [];
async function loadScanShops() {
  try {
    const [shops, c] = await Promise.all([api("shops"), api("settings")]);
    skipShops = (c.shop_khong_quet || []).filter(x => shops.some(s => s.ten === x));
    $("#scanShops").innerHTML = shops.map(x =>
      `<span class="chip ${skipShops.includes(x.ten) ? "" : "on"}" data-k="${esc(x.ten)}" title="${x.so_bat} link đang bật"><span class="bx"></span>${x.chot ? "🔒 " : ""}${esc(x.ten)}</span>`).join("");
    $$("#scanShops .chip").forEach(ch => ch.onclick = () => { toggleSkip(ch.dataset.k); });
    pickHint(shops.length);
  } catch (e) { /* */ }
}
function pickHint(n) {
  const on = n - skipShops.length;
  $("#pickHint").textContent = skipShops.length ? `Quét ${on}/${n} shop` : "Quét tất cả shop";
}
async function saveSkip() {
  await api("save_settings", { shop_khong_quet: skipShops });
  loadScanShops();
}
function toggleSkip(k) {
  skipShops = skipShops.includes(k) ? skipShops.filter(x => x !== k) : [...skipShops, k];
  saveSkip();
}
$("#bPickAll").onclick = () => { skipShops = []; saveSkip(); };
$("#bPickNone").onclick = () => { skipShops = $$("#scanShops .chip").map(c => c.dataset.k); saveSkip(); };

async function loadGroups() {
  loadScanShops();
  try {
    gData = await api("groups", $("#gDoiThu").value || "");
    const sel = $("#gDoiThu"), cur = sel.value;
    sel.innerHTML = `<option value="">Tất cả shop</option>` + gData.competitors.map(c => `<option>${esc(c)}</option>`).join("");
    sel.value = gData.competitors.includes(cur) ? cur : "";
    renderGroups();
  } catch (e) { toast("Lỗi tải bảng: " + e.message, true); }
}

function cellInfo(r) {
  if (!r) return null;
  const ok = r.trang_thai === "Còn hàng";
  const v = r.gia || r.gia_gan_nhat;
  let cls = "p", ar = "";
  if (!ok) cls += " out";
  if (ok && r.gia && r.gia_truoc && r.gia !== r.gia_truoc) {
    const up = r.gia > r.gia_truoc;
    cls += up ? " up" : " down";
    ar = `<span class="ar">${up ? "▲" : "▼"}</span>`;
  }
  const tip = `${r.model} ${r.dung_luong} ${r.mau}\n${v ? money(v) + "đ" : "Không có giá"} – ${r.trang_thai}` +
    (r.gia_truoc && r.gia !== r.gia_truoc ? `\nLần trước: ${money(r.gia_truoc)}đ` : "") + `\nCập nhật: ${r.thoi_gian}`;
  return { v, cls, ar, tip, ok };
}

function renderGroups() {
  const box = $("#ggrid");
  const canCmp = gData.compare && gData.compare.length > 0;
  $("#viewSeg").hidden = !canCmp;
  $$("#viewSeg div").forEach(d => d.classList.toggle("on", d.dataset.v === view));
  if (canCmp && view === "cmp") return renderCompare();
  if (!gData.groups.length) {
    box.innerHTML = `<div class="empty2"><span class="big">₫</span>Chưa có giá – bấm <b>▶ Quét ngay</b></div>`;
    return;
  }
  const many = new Set(gData.groups.map(g => g.doi_thu)).size > 1;
  box.innerHTML = gData.groups.map((g, gi) => {
    const head = `<tr><th>Dung lượng</th>${g.colors.map(c => `<th>${esc(c.toUpperCase())}</th>`).join("")}</tr>`;
    const rows = g.caps.map(cap => {
      const u = (Object.values(cap.cells)[0] || {}).url || "";
      return `<tr><td>${esc(cap.cap)}${u ? ` <a href="#" class="go" data-o="${esc(u)}" title="Mở trang web">↗</a>` : ""}</td>` + g.colors.map(c => {
      const r = cap.cells[c], i = cellInfo(r);
      if (!i) return `<td class="na">–</td>`;
      const txt = money(i.v, unit);
      return `<td class="${i.cls}" title="${esc(i.tip + "\nBấm: copy · Bấm đúp: mở web")}" data-copy="${esc(txt)}" data-url="${esc(r.url)}">${txt || "<small>" + esc(r.trang_thai) + "</small>"}${i.ar}</td>`;
    }).join("") + `</tr>`;
    }).join("");
    const n = g.caps.reduce((a, c) => a + Object.keys(c.cells).length, 0);
    return `<div class="gcard"><div class="gh"><b>${esc(g.model.toUpperCase())}</b>
      <small>${esc(g.doi_thu)}</small><span class="cnt2">${n} giá</span>
      <button class="btn sm" data-g="${gi}">📋 Copy</button></div>
      <div class="hscroll"><table class="gtab${altOn ? " xk" : ""}">${head}${rows}</table></div></div>`;
  }).join("");
  bindCells();
  $$("#ggrid .gh .btn").forEach(b => b.onclick = () => {
    const g = gData.groups[+b.dataset.g];
    copyGroups([g.doi_thu + "|" + g.model]);
  });
}

function renderCompare() {
  const box = $("#ggrid");
  box.innerHTML = gData.compare.map((m, mi) => {
    const bcols = m.bcolors || [];                                        // RẺ NHẤT chia theo màu
    const zc = sh => (m.shops.indexOf(sh) % 2 ? " zB" : " zA");          // 2 tông nền xen kẽ theo shop
    const h1 = `<tr><th rowspan="2">Dung lượng</th>` + m.shops.map(sh =>
      `<th class="shop${sh.doi_thu === MY_SHOP ? " mine" : ""}${zc(sh)}" colspan="${Math.max(1, sh.colors.length)}">${sh.doi_thu === MY_SHOP ? "★ " : ""}${esc(sh.doi_thu)}</th>`).join("") +
      (m.shops.length > 1 ? `<th class="best" colspan="${Math.max(1, bcols.length)}">RẺ NHẤT</th>` : "") + `</tr>`;
    const h2 = `<tr>` + m.shops.map(sh => (sh.colors.length ? sh.colors : [""]).map((c, k) =>
      `<th class="${k === 0 ? "sep" : ""}${sh.doi_thu === MY_SHOP ? " mine" : ""}${zc(sh)}">${esc(c.toUpperCase())}</th>`).join("")).join("") +
      (m.shops.length > 1 ? (bcols.length ? bcols : [""]).map((c, k) => `<th class="bestcol${k === 0 ? " bsep" : ""}">${esc(c.toUpperCase())}</th>`).join("") : "") + `</tr>`;
    const body = m.caps.map(cap => {
      const best = m.best[cap];
      return `<tr><td>${esc(cap)}</td>` + m.shops.map(sh => (sh.colors.length ? sh.colors : [""]).map((c, k) => {
        const r = (sh.cells[cap] || {})[c], i = cellInfo(r), sep = (k === 0 ? " sep" : "") + (sh.doi_thu === MY_SHOP ? " mine" : "") + zc(sh);
        if (!i) return `<td class="na${sep}">–</td>`;
        const txt = money(i.v, unit);
        const isb = m.shops.length > 1 && best && r.gia === best[0] && i.ok ? " isbest" : "";
        return `<td class="${i.cls}${sep}${isb}" title="${esc(sh.doi_thu + " · " + i.tip + "\nBấm: copy · Bấm đúp: mở web")}" data-copy="${esc(txt)}" data-url="${esc(r.url)}">${txt || "<small>" + esc(r.trang_thai) + "</small>"}${i.ar}</td>`;
      }).join("")).join("") +
        (m.shops.length > 1 ? (bcols.length ? bcols : [""]).map((c, k) => {
          const b = ((m.best_c || {})[cap] || {})[c];
          return `<td class="bestc${k === 0 ? " bsep" : ""}">${b ? `${money(b[0], unit)}<small>${esc(b[1])}</small>` : ""}</td>`;
        }).join("") : "") + `</tr>`;
    }).join("");
    return `<div class="gcard"><div class="gh"><b>${esc(m.model.toUpperCase())}</b>
      <small>${m.shops.map(x => esc(x.doi_thu)).join(" · ")}</small>
      <button class="btn sm" data-m="${mi}">📋 Copy</button></div>
      <div class="hscroll"><table class="gtab${altOn ? " xk" : ""}">${h1}${h2}${body}</table></div></div>`;
  }).join("");
  bindCells();
  stickMine();
  $$("#ggrid .gh .btn").forEach(b => b.onclick = () => copyGroups([gData.compare[+b.dataset.m].model], true));
}

/* Cố định cột shop của mình (★ Hoàng Phát 360) cạnh cột Dung lượng khi kéo ngang */
let stickOn = true, altOn = true;
function stickMine() {
  requestAnimationFrame(() => $$("#ggrid .gtab").forEach(tb => {
    const cells = [...tb.querySelectorAll("td.mine, th.mine")];
    if (!cells.length) return;
    cells.forEach(c => { c.classList.remove("stk", "stk-end"); c.style.left = ""; });
    if (!stickOn) return;
    const z = parseFloat($("#ggrid").style.zoom) || 1, t0 = tb.getBoundingClientRect().left;
    const pos = cells.map(c => { const r = c.getBoundingClientRect(); return [(r.left - t0) / z, (r.right - t0) / z]; });
    const maxR = Math.max(...pos.map(p => p[1]));
    cells.forEach((c, i) => {
      c.classList.add("stk");
      c.style.left = pos[i][0] + "px";
      c.classList.toggle("stk-end", pos[i][1] >= maxR - 1);
    });
  }));
}
window.addEventListener("resize", () => { if ($("#ggrid .mine")) stickMine(); });

function bindScroll() {
  $$("#ggrid .hscroll").forEach(sc => {
    let down = false, x0 = 0, l0 = 0, moved = false;
    sc.onmousedown = e => { if (e.button) return; down = true; moved = false; x0 = e.pageX; l0 = sc.scrollLeft; };
    sc.onmousemove = e => { if (!down) return; const dx = e.pageX - x0; if (Math.abs(dx) > 4) { moved = true; sc.classList.add("drag"); } sc.scrollLeft = l0 - dx; };
    const up = () => { down = false; setTimeout(() => sc.classList.remove("drag"), 0); };
    sc.onmouseup = up; sc.onmouseleave = up;
    sc.addEventListener("click", e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
    sc.onwheel = e => { if (e.shiftKey && sc.scrollWidth > sc.clientWidth) { sc.scrollLeft += e.deltaY; e.preventDefault(); } };
  });
}

function bindCells() {
  bindScroll();
  $$("#ggrid td.p").forEach(td => {
    let tm = null;
    td.onclick = () => { clearTimeout(tm); tm = setTimeout(() => copyText(td.dataset.copy, td), 230); };
    td.ondblclick = () => { clearTimeout(tm); openWeb(td.dataset.url); };
  });
  $$("#ggrid a.go").forEach(a => a.onclick = e => { e.preventDefault(); openWeb(a.dataset.o); });
}

async function copyText(t, td) {
  if (!t) return;
  let ok = false;
  try { ok = (await api("copy_text", t)).ok; } catch (e) { /* */ }
  if (!ok) { try { await navigator.clipboard.writeText(t); ok = true; } catch (e) { /* */ } }
  if (td) { td.classList.add("flash", "copied"); setTimeout(() => td.classList.remove("flash", "copied"), 700); }
  toast(ok ? `Đã copy: ${t}` : "Không copy được", !ok);
}

async function copyGroups(models, cmp) {
  if (cmp === undefined) cmp = !!(gData.compare && gData.compare.length && view === "cmp");
  try {
    const r = await api("copy_groups", models || null, $("#gDoiThu").value || "", unit, cmp);
    let ok = r.ok;
    if (!ok && navigator.clipboard && window.ClipboardItem) {
      try {
        await navigator.clipboard.write([new ClipboardItem({
          "text/html": new Blob([r.html], { type: "text/html" }),
          "text/plain": new Blob([r.text], { type: "text/plain" })
        })]);
        ok = true;
      } catch (e) { /* */ }
    }
    toast(ok ? `Đã copy ${r.n} nhóm – dán vào Google Sheet / Excel (giữ chữ đỏ)` : "Không copy được", !ok);
  } catch (e) { toast(e.message, true); }
}
$("#bCopyAll").onclick = () => copyGroups(null, view === "cmp" && !!(gData.compare && gData.compare.length));

/* ---- phóng to / thu nhỏ bảng giá */
let zoom = 1;
function setZoom(z, save = true) {
  zoom = Math.max(0.5, Math.min(1.6, Math.round(z * 10) / 10));
  $("#ggrid").style.zoom = zoom;
  if (typeof stickMine === "function" && $("#ggrid .mine")) stickMine();
  $("#zLbl").textContent = Math.round(zoom * 100) + "%";
  if (save) api("save_settings", { zoom }).catch(() => {});
}
$("#zOut").onclick = () => setZoom(zoom - 0.1);
$("#zIn").onclick = () => setZoom(zoom + 0.1);
$("#zLbl").onclick = () => setZoom(1);
document.querySelector(".gwrap").addEventListener("wheel", e => {
  if (e.ctrlKey) { e.preventDefault(); setZoom(zoom + (e.deltaY < 0 ? 0.1 : -0.1)); }
}, { passive: false });
/* ---- bật / tắt: cố định cột Hoàng Phát 360, 2 màu nền xen kẽ giữa các shop */
function syncToggles() {
  $("#tStick").classList.toggle("on", stickOn);
  $("#tAlt").classList.toggle("on", altOn);
}
$("#tStick").onclick = () => {
  stickOn = !stickOn; syncToggles(); stickMine();
  api("save_settings", { co_dinh_cot_minh: stickOn }).catch(() => {});
  toast(stickOn ? "Đã cố định cột Hoàng Phát 360" : "Đã bỏ cố định cột Hoàng Phát 360");
};
$("#tAlt").onclick = () => {
  altOn = !altOn; syncToggles();
  $$("#ggrid .gtab").forEach(t => t.classList.toggle("xk", altOn));
  api("save_settings", { xen_ke_shop: altOn }).catch(() => {});
};
$("#bCsv").onclick = async () => {
  try { const p = await api("export_csv"); toast("Đã xuất: " + p); } catch (e) { toast(e.message, true); }
};

/* ---------------------------------------------------------------- danh sách */
let lRows = [];
async function loadList() { lRows = await api("table"); renderList(); }
function renderList() {
  const k = $("#lFind").value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const rows = lRows.filter(r => {
    const t = `${r.doi_thu} ${r.model} ${r.dung_luong} ${r.mau} ${r.trang_thai}`.toLowerCase();
    return k.every(x => t.includes(x));
  });
  $("#lCount").textContent = `${rows.length} / ${lRows.length} dòng`;
  $("#lBody").innerHTML = rows.map(r => {
    const ok = r.trang_thai === "Còn hàng";
    const ch = ok && r.gia && r.gia_truoc ? r.gia - r.gia_truoc : 0;
    const v = r.gia ? money(r.gia) : (r.gia_gan_nhat ? `(${money(r.gia_gan_nhat)})` : "");
    return `<tr class="${ok ? "" : "out"}"><td>${esc(r.doi_thu)}</td><td><b>${esc(r.model)}</b></td><td>${esc(r.dung_luong)}</td>
      <td>${esc(r.mau)}</td><td class="num"><b>${v}</b></td><td class="num">${money(r.gia_truoc)}</td>
      <td class="num" style="color:${ch > 0 ? "#dc2626" : "#16a34a"}">${ch ? (ch > 0 ? "+" : "−") + money(Math.abs(ch)) : ""}</td>
      <td>${esc(r.trang_thai)}</td><td>${esc(r.thoi_gian)}</td></tr>`;
  }).join("") || `<tr><td colspan="9" class="empty">Chưa có dữ liệu</td></tr>`;
}
$("#lFind").oninput = renderList;

/* ---------------------------------------------------------------- thay đổi */
let days = 7;
$$("#daySeg div").forEach(d => d.onclick = () => { days = +d.dataset.d; loadChanges(); });
async function loadChanges() {
  $$("#daySeg div").forEach(d => d.classList.toggle("on", +d.dataset.d === days));
  const rows = await api("changes", days);
  $("#cBody").innerHTML = rows.map(r => {
    const tt = r.trang_thai === r.tt_cu ? r.trang_thai : `${r.tt_cu} → ${r.trang_thai}`;
    const col = r.gia && r.gia_cu ? (r.gia > r.gia_cu ? "#dc2626" : r.gia < r.gia_cu ? "#16a34a" : "") : "";
    return `<tr><td>${esc(r.thoi_gian)}</td><td>${esc(r.doi_thu)}</td><td><b>${esc(r.model)}</b></td><td>${esc(r.dung_luong)}</td>
      <td>${esc(r.mau)}</td><td class="num">${money(r.gia_cu)}</td><td class="num" style="color:${col}"><b>${money(r.gia)}</b></td>
      <td>${esc(tt)}</td></tr>`;
  }).join("") || `<tr><td colspan="8" class="empty">Không có thay đổi trong ${days} ngày</td></tr>`;
}

/* ---------------------------------------------------------------- shop + link */
let curShop = "";
async function loadLinks() {
  const shops = await api("shops");
  if (!shops.find(x => x.ten === curShop)) curShop = shops.length ? shops[0].ten : "";
  $("#shopTabs").innerHTML = shops.map(x =>
    `<div class="st ${x.ten === curShop ? "on" : ""}" data-s="${esc(x.ten)}">${x.chot ? "🔒 " : ""}${esc(x.ten)} <small>${x.so_bat}/${x.so_link}</small></div>`).join("")
    + `<div class="st add" id="bAddShop">＋ Thêm shop</div>`;
  $$("#shopTabs .st[data-s]").forEach(t => t.onclick = () => { curShop = t.dataset.s; loadLinks(); });
  $("#bAddShop").onclick = addShop;
  $("#shopBox").hidden = !curShop;
  const off = shops.reduce((a, x) => a + x.so_link - x.so_bat, 0);
  $("#bd-links").hidden = !off; $("#bd-links").textContent = off ? off + " tắt" : "";
  if (!curShop) { $("#kBody").innerHTML = `<tr><td colspan="4" class="empty">Bấm ＋ Thêm shop để bắt đầu</td></tr>`; return; }
  const sh = shops.find(x => x.ten === curShop);
  $("#shopName").textContent = curShop;
  $("#shopInfo").textContent = `${sh.so_link} link · ${sh.so_bat} đang bật`;
  const rows = await api("links", curShop);
  $("#kBody").innerHTML = rows.map(l => `<tr>
    <td><span class="sw ${l.bat ? "on" : ""}" data-t="${l.id}"></span></td>
    <td style="font-family:Consolas,monospace;font-size:12.5px"><a href="#" class="ulink" data-o="${esc(l.url)}">${esc(l.url)}</a></td>
    <td>${l.bo_doc === "Đọc chung" ? '<b style="color:#ea580c">Đọc chung</b>' : `<b style="color:#16a34a">✓ ${esc(l.bo_doc)}</b>`}</td>
    <td style="white-space:nowrap"><button class="btn sm green" data-o="${esc(l.url)}">🌐 Mở web</button> <button class="btn sm" data-d="${l.id}">Xoá</button></td></tr>`).join("")
    || `<tr><td colspan="4" class="empty">Shop này chưa có link – dán link vào ô bên trên</td></tr>`;
  $$("#kBody [data-t]").forEach(b => b.onclick = async () => { await api("toggle_link", b.dataset.t); loadLinks(); });
  $$("#kBody [data-o]").forEach(b => b.onclick = e => { e.preventDefault(); openWeb(b.dataset.o); });
  $$("#kBody [data-d]").forEach(b => b.onclick = async () => {
    if (await dialog("Xoá link", "Xoá link này? Giá đã lưu vẫn giữ trong lịch sử.", "Xoá")) {
      await api("delete_link", b.dataset.d); loadLinks();
    }
  });
}
async function askName(title, val = "") {
  const ok = await dialog(title, `<div class="fr"><input id="nmIn" value="${esc(val)}" placeholder="Ví dụ: Di Động Việt" style="flex:1"></div>`, "OK");
  setTimeout(() => {}, 0);
  return ok ? ($("#nmIn").value || "").trim() : "";
}
async function addShop() {
  const n = await askName("Tên shop mới");
  if (!n) return;
  await api("add_shop", n); curShop = n; loadLinks();
  toast(`Đã thêm shop ${n} – dán link sản phẩm vào ô bên dưới`);
}
$("#bShopRen").onclick = async () => {
  const n = await askName("Đổi tên shop", curShop);
  if (!n || n === curShop) return;
  await api("rename_shop", curShop, n); curShop = n; loadLinks();
};
$("#bShopDel").onclick = async () => {
  if (await dialog("Xoá shop", `Xoá shop <b>${esc(curShop)}</b> và toàn bộ link của shop? (Lịch sử giá vẫn giữ)`, "Xoá shop")) {
    await api("delete_shop", curShop); curShop = ""; loadLinks();
  }
};
$("#bShopL").onclick = async () => { await api("move_shop", curShop, -1); loadLinks(); };
$("#bShopR").onclick = async () => { await api("move_shop", curShop, 1); loadLinks(); };
$("#bAddLinks").onclick = async () => {
  if (!curShop) return addShop();
  const n = await api("add_links", $("#newLinks").value, curShop);
  $("#newLinks").value = "";
  toast(`Đã thêm ${n} link vào ${curShop}`);
  loadLinks();
};

/* ---------------------------------------------------------------- nhật ký */
async function loadErrors() {
  const errs = await api("errors");
  $("#errBox").hidden = !errs.length;
  $("#errList").innerHTML = errs.map(e => `<div class="hint" style="margin:3px 0"><b style="color:#e0262a">✗</b>
    <span style="font-family:Consolas,monospace">${esc(e.url)}</span> – ${esc(e.loi)}</div>`).join("");
}

/* ---------------------------------------------------------------- cài đặt */
let cfg = {};
const sw = (id, v) => { const e = $(id); if (v !== undefined) e.classList.toggle("on", !!v); return e.classList.contains("on"); };
function dirty(on = true) { $("#saveBar").classList.toggle("isdirty", on); }
/* ---- tab Cài đặt: chung / chốt cấu hình shop */
let setTab = "chung";
$$(".stab").forEach(t => t.onclick = () => { setTab = t.dataset.st; showSetTab(); });
function showSetTab() {
  $$(".stab").forEach(t => t.classList.toggle("on", t.dataset.st === setTab));
  $("#setPanel").hidden = setTab !== "chung";
  $("#lockPanel").hidden = setTab !== "chot";
  if (setTab === "chot") loadLocks();
}
async function loadLocks() {
  const r = await api("lock_status");
  $("#lockDir").textContent = r.thu_muc;
  $("#lockBody").innerHTML = r.hang.map(x => {
    let st, acts = "";
    if (!x.ho_tro) st = `<span class="lk-off">Chưa có bộ đọc giá riêng – chưa chốt được</span>`;
    else if (x.chot) st = `<span class="lk-on">🔒 Đã chốt${x.tich_hop ? " – tích hợp sẵn trong tool" : ""}</span><span class="lk-sub">Code bản ${esc(x.phien_ban || "")} · lưu lúc ${esc(x.luu_luc || "")} · ${x.so_link_chot} link</span>`;
    else st = `<span class="lk-off">Chưa chốt – đang dùng code bản hiện tại</span>`;
    if (x.ho_tro) {
      acts = `<button class="btn ${x.chot ? "" : "green"}" data-save="${esc(x.shop)}">🔒 Lưu cấu hình</button>`;
      if (x.chot) acts += `<button class="btn" data-un="${esc(x.shop)}">🔓 Bỏ chốt</button>`;
      if (!x.chot && x.co_tich_hop) acts += `<button class="btn" data-bi="${esc(x.shop)}">↺ Dùng lại cấu hình tích hợp</button>`;
    }
    return `<tr><td><b>${esc(x.shop)}</b><span class="lk-sub">${esc(x.domain)}</span></td><td>${st}</td><td>${x.so_link}</td><td class="acts">${acts}</td></tr>`;
  }).join("") || `<tr><td colspan="4" class="empty">Chưa có shop</td></tr>`;
  $("#lockErr").innerHTML = (r.loi || []).map(e => `<div class="lockerr">! Không nạp được cấu hình "${esc(e.thu_muc)}": ${esc(e.loi)}</div>`).join("");
  $$("#lockBody [data-save]").forEach(b => b.onclick = async () => {
    const shop = b.dataset.save;
    try {
      const r2 = await api("lock_save", shop);
      toast((r2.moi ? "Đã chốt cấu hình " : "Đã lưu lại (giữ nguyên code đã chốt, cập nhật link) ") + shop);
    } catch (e) { toast(e.message, true); }
    loadLocks();
  });
  $$("#lockBody [data-bi]").forEach(b => b.onclick = async () => {
    try { await api("lock_use_builtin", b.dataset.bi); toast("Đã dùng lại cấu hình tích hợp cho " + b.dataset.bi); } catch (e) { toast(e.message, true); }
    loadLocks();
  });
  $$("#lockBody [data-un]").forEach(b => b.onclick = async () => {
    const shop = b.dataset.un;
    if (!await dialog("Bỏ chốt cấu hình", `Bỏ chốt <b>${esc(shop)}</b>? Shop này sẽ quét bằng code của bản tool hiện tại.<br>
      Cấu hình cũ <b>không bị xoá</b> (cấu hình tích hợp sẵn có thể bật lại bằng nút ↺).`, "Bỏ chốt")) return;
    try { await api("lock_unlock", shop); toast("Đã bỏ chốt " + shop); } catch (e) { toast(e.message, true); }
    loadLocks();
  });
}
$("#bLockDir").onclick = () => api("lock_open_dir");

async function loadSettings() {
  showSetTab();
  cfg = await api("settings");
  $("#sWa").value = cfg.sheet_webapp_url || "";
  $("#sTab").value = cfg.sheet_tab || "GIA_DOI_THU";
  sw("#sAutoSync", cfg.auto_sync_after_scan);
  $("#sTime").value = cfg.auto_time || "06:30";
  sw("#sFollow", cfg.tu_tim_dung_luong);
  sw("#sAuto", cfg.auto_bat);
  $("#sAutoMin").value = cfg.auto_phut || 30;
  $("#sDelay").value = cfg.delay_seconds;
  $("#sBw").value = cfg.luong_trinh_duyet || 2;
  $("#sOrder").value = (cfg.thu_tu_model || []).join(", ");
  $("#sColors").value = (cfg.thu_tu_mau || []).join(", ");
  const mo = (cfg.thu_tu_model || []).map(x => x.toLowerCase());
  const rk = k => { const i = mo.indexOf(k.split("/")[0].trim().toLowerCase()); return i < 0 ? 99 : i; };
  $("#sModelColors").value = Object.entries(cfg.thu_tu_mau_model || {}).sort((a, b) => rk(a[0]) - rk(b[0]))
    .map(([k, v]) => `${k}: ${v}`).join("\n");
  sw("#sDark", cfg.dark);
  sw("#sTray", cfg.khay_he_thong !== false);
  sw("#sNotify", cfg.bao_re_hon !== false);
  if (window.info && !info.is_win) $("#rowTray").hidden = true;
  dirty(false);
  taskStatus();
}
["#sAutoSync", "#sFollow", "#sDark", "#sAuto", "#sTray", "#sNotify"].forEach(id => $(id).onclick = () => {
  $(id).classList.toggle("on"); dirty();
  if (id === "#sDark") document.body.classList.toggle("dark", sw("#sDark"));
});
$$("#p-settings input, #p-settings textarea").forEach(i => i.oninput = () => dirty());
$("#bSave").onclick = async () => {
  const data = {
    sheet_webapp_url: $("#sWa").value.trim(), sheet_tab: $("#sTab").value.trim() || "GIA_DOI_THU",
    auto_sync_after_scan: sw("#sAutoSync"), tu_tim_dung_luong: sw("#sFollow"), dark: sw("#sDark"),
    khay_he_thong: sw("#sTray"), bao_re_hon: sw("#sNotify"),
    auto_bat: sw("#sAuto"), auto_phut: Math.max(1, parseInt($("#sAutoMin").value) || 30),
    delay_seconds: Math.max(0, parseFloat(String($("#sDelay").value).replace(",", ".")) || 0),
    luong_trinh_duyet: Math.max(1, Math.min(4, parseInt($("#sBw").value) || 2)),
    thu_tu_model: $("#sOrder").value.split(",").map(s => s.trim()).filter(Boolean),
    thu_tu_mau: $("#sColors").value.split(",").map(s => s.trim()).filter(Boolean),
    thu_tu_mau_model: Object.fromEntries($("#sModelColors").value.split("\n").map(l => {
      const i = l.indexOf(":"); return i > 0 ? [l.slice(0, i).trim(), l.slice(i + 1).trim()] : null;
    }).filter(x => x && x[0] && x[1])),
  };
  cfg = await api("save_settings", data);
  dirty(false);
  toast("Đã lưu cài đặt");
  syncAutoBox();
  if (page === "groups") loadGroups();
};
$("#bGsCopy").onclick = async () => {
  const r = await api("copy_gs_code");
  if (!r.ok) { try { await navigator.clipboard.writeText(await api("gs_code")); } catch (e) { /* */ } }
  toast("Đã copy code Apps Script");
};
$("#bGsHelp").onclick = () => dialog("Tạo Web App nhận giá", `<ol class="steps" style="line-height:1.8">
  <li>Bấm <b>📋 Copy code Apps Script</b>.</li>
  <li>Mở Google Sheet bảng giá → <b>Tiện ích mở rộng → Apps Script</b>.</li>
  <li>Tạo file mới (dấu +), dán code, bấm <b>Lưu</b>.</li>
  <li><b>Triển khai → Tùy chọn triển khai mới</b> → bánh răng → <b>Ứng dụng web</b>:
    Thực thi với tư cách <b>Tôi</b>, Quyền truy cập <b>Bất kỳ ai</b>.</li>
  <li>Bấm Triển khai, cấp quyền, copy <b>URL ứng dụng web</b> dán vào ô bên trên → <b>Lưu cài đặt</b> → <b>Gửi thử ngay</b>.</li></ol>`);
$("#bGsTest").onclick = async () => { await $("#bSave").onclick(); doSync(); };
async function taskStatus() {
  const r = await api("task_status");
  $("#taskSt").textContent = r.text;
  $("#taskSt").style.color = r.on ? "#16a34a" : "#e0262a";
}
$("#bTaskOn").onclick = async () => {
  try {
    const r = await api("task_create", $("#sTime").value || "06:30");
    toast(r.ok ? "Đã bật lịch quét hằng ngày" : "Không tạo được lịch: " + r.msg, !r.ok);
  } catch (e) { toast(e.message, true); }
  taskStatus();
};
$("#bTaskOff").onclick = async () => { await api("task_delete"); taskStatus(); toast("Đã tắt lịch quét"); };
$("#bOpenDir").onclick = () => api("open_path");

/* ---------------------------------------------------------------- tự quét mỗi N phút */
let autoState = { on: false, phut: 30, left: -1 };
function syncAutoBox() {
  const sel = $("#autoMin"), v = String(autoState.phut);
  if (![...sel.options].some(o => o.value === v)) {
    const o = document.createElement("option"); o.value = v; o.textContent = v + " phút";
    sel.insertBefore(o, sel.querySelector('[value="custom"]'));
  }
  sel.value = v;
  sw("#autoSw", autoState.on);
  $("#autoBox").classList.toggle("on", autoState.on);
}
function fmtLeft(s) {
  if (s < 0) return "TẮT";
  const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0");
}
async function setAuto(on, phut) {
  await api("set_auto", on, phut);
  autoState.on = on; autoState.phut = phut;
  syncAutoBox();
  toast(on ? `Tự quét mỗi ${phut} phút – BẬT` : "Tự quét – TẮT");
}
$("#autoSw").onclick = () => setAuto(!autoState.on, autoState.phut);
$("#autoMin").onchange = async () => {
  let v = $("#autoMin").value;
  if (v === "custom") {
    const ok = await dialog("Tự quét mỗi bao nhiêu phút?",
      `<div class="fr"><input id="cMin" type="number" min="1" max="1440" value="${autoState.phut}" style="width:120px"> phút</div>`, "OK");
    if (!ok) { syncAutoBox(); return; }
    v = Math.max(1, Math.min(1440, parseInt($("#cMin").value) || 30));
  }
  setAuto(true, +v);
};

/* ---------------------------------------------------------------- quét + trạng thái */
async function doSync() {
  try { const r = await api("sync_sheet"); toast(r.msg, !r.ok); } catch (e) { toast(e.message, true); }
}
$("#bSync").onclick = doSync;
$("#bScan").onclick = async () => {
  const n = $$("#scanShops .chip").length;
  if (n && $$("#scanShops .chip.on").length === 0) { toast("Chưa tích shop nào để quét (Bảng giá theo nhóm → Quét shop)", true); return; }
  if (await api("scan")) toast("Bắt đầu quét…");
};
$("#bStop").onclick = () => api("stop");
$("#alert").onclick = () => go("log");

let logN = 0, wasRunning = null;
function addLogs(lines) {
  if (!lines.length) return;
  for (const id of ["#log", "#logBig"]) {
    const el = $(id), atEnd = el.scrollTop + el.clientHeight >= el.scrollHeight - 30;
    el.insertAdjacentHTML("beforeend", lines.map(l => {
      const c = l.includes("✗") || l.includes("LỖI") ? "#ff8a8a" : l.includes("✓") ? "#8ff0a8" : l.includes("===") || l.includes("⏱") ? "#ffd24a" : "";
      return `<div${c ? ` style="color:${c}"` : ""}>${esc(l)}</div>`;
    }).join(""));
    while (el.childElementCount > 600) el.firstChild.remove();
    if (atEnd) el.scrollTop = el.scrollHeight;
  }
}

async function poll() {
  try {
    const s = await api("state", logN);
    logN = s.log_n;
    addLogs(s.logs);
    $("#bScan").disabled = s.running;
    $("#bStop").disabled = !s.running;
    const pct = s.running && s.prog.n ? Math.round(s.prog.i * 100 / s.prog.n) : (s.running ? 5 : 0);
    $("#fbar").style.width = pct + "%";
    const led = $("#aled");
    if (s.running) {
      led.className = "led big run";
      $("#a1").textContent = `Đang quét ${s.prog.i}/${s.prog.n || "?"}`;
      $("#a2").textContent = (s.prog.url || "").replace("https://", "");
      $("#status").textContent = `Đang quét… ${pct}%`;
    } else {
      const bad = s.last && s.last.so_loi > 0;
      led.className = "led big " + (bad ? "err" : "ok");
      $("#alert").classList.toggle("bad", !!bad);
      $("#a1").textContent = bad ? `${s.last.so_loi} link lỗi` : "Sẵn sàng";
      $("#a2").textContent = bad ? "Bấm để xem nhật ký" : "Bấm ▶ Quét ngay để lấy giá mới";
      $("#status").textContent = s.msg || "Sẵn sàng";
    }
    if (s.last) {
      $("#lastInfo").innerHTML = `${esc(s.last.ket_thuc)}<br>${s.last.so_dong} giá · ${s.last.so_loi} lỗi` +
        (s.last.da_gui_sheet ? " · đã gửi Sheet" : "");
      $("#bd-err").hidden = !s.last.so_loi; $("#bd-err").textContent = s.last.so_loi || "";
    }
    autoState.left = s.auto.left;
    if (autoState.on !== s.auto.on || autoState.phut !== s.auto.phut) {
      autoState.on = s.auto.on; autoState.phut = s.auto.phut; syncAutoBox();
    }
    $("#autoCd").textContent = s.running ? "ĐANG QUÉT" : (s.auto.on ? fmtLeft(s.auto.left) : "TẮT");
    if (wasRunning && !s.running) {
      toast(s.msg || "Quét xong");
      if (page === "groups") loadGroups();
      if (page === "list") loadList();
      if (page === "changes") loadChanges();
      if (page === "log") loadErrors();
    }
    wasRunning = s.running;
  } catch (e) {
    $("#status").textContent = "Mất kết nối với tool – hãy mở lại QuetGiaIPhone.exe";
  }
}

/* ---------------------------------------------------------------- khởi động */
(async () => {
  try {
    const info = await api("info"); window.info = info;
    $("#ver").textContent = `v${info.version} · by Duy Anh`;
    document.title = `${info.name} v${info.version}`;
    document.body.classList.toggle("dark", !!info.dark);
    cfg = await api("settings");
    setUnit(cfg.don_vi_copy || "nghin");
    setZoom(cfg.zoom || 1, false);
    stickOn = cfg.co_dinh_cot_minh !== false; altOn = cfg.xen_ke_shop !== false; syncToggles();
    autoState = { on: !!cfg.auto_bat, phut: cfg.auto_phut || 30, left: -1 };
    syncAutoBox();
  } catch (e) { toast("Không kết nối được tool: " + e.message, true); }
  go("groups");
  poll();
  setInterval(poll, 1500);
})();


/* ---------------------------------------------------------------- cập nhật từ GitHub */
let updInfo = null;
async function checkUpdate(manual) {
  if (manual) toast("Đang kiểm tra bản mới…");
  try { updInfo = await api("update_check"); } catch (e) { updInfo = { loi: e.message }; }
  if (updInfo.loi) { if (manual) toast("Không kiểm tra được: " + updInfo.loi, true); return; }
  $("#updNew").hidden = !updInfo.co_ban_moi;
  if (updInfo.co_ban_moi) $("#updNew").textContent = "⬆ Có bản " + updInfo.moi;
  if (manual) showUpdate();
}
function showUpdate() {
  const u = updInfo || {};
  if (!u.co_ban_moi) {
    dialog("Cập nhật", `Bạn đang dùng bản mới nhất: <b>v${esc(u.hien_tai || "")}</b>` +
      (u.moi ? `<br><span class="hint">Bản trên GitHub: v${esc(u.moi)} (${esc(u.ngay || "")})</span>` : "") +
      `<br><br><a href="#" id="updPage">Mở trang GitHub</a>`);
    setTimeout(() => { const a = $("#updPage"); if (a) a.onclick = ev => { ev.preventDefault(); api("open_url", u.trang); }; }, 50);
    return;
  }
  const mb = u.size ? ` · ${(u.size / 1048576).toFixed(0)} MB` : "";
  dialog("Có bản mới v" + u.moi, `Bản đang dùng: <b>v${esc(u.hien_tai)}</b> → bản mới: <b>v${esc(u.moi)}</b> (${esc(u.ngay || "")}${mb})<br><br>
    Tool sẽ tải bản mới, tự đóng, chép đè rồi <b>tự mở lại</b>.<br>
    Giữ nguyên: dữ liệu giá (data.db), cài đặt (config.json), thư mục <b>Cấu hình</b> đã chốt.
    <div class="updbar"><i id="updBar"></i></div><div class="hint" id="updSt"></div>`, "⬆ Cập nhật ngay").then(async ok => {
    if (!ok) return;
    try { await api("update_start"); } catch (e) { toast(e.message, true); return; }
    pollUpdate();
  });
}
async function pollUpdate() {
  window._updating = true;
  dialog("Đang cập nhật…", `<div class="updbar"><i id="updBar"></i></div><div class="hint" id="updSt">Đang tải…</div>`);
  $("#dlgNo").hidden = true;
  const t = setInterval(async () => {
    let s;
    try { s = await api("update_status"); } catch (e) {
      clearInterval(t); $("#updSt").textContent = "Tool đang khởi động lại…"; setTimeout(() => window.close(), 1500); return;
    }
    $("#updBar").style.width = s.pct + "%";
    $("#updSt").textContent = s.loi ? "Lỗi: " + s.loi : s.buoc + (s.pct && s.pct < 100 ? " " + s.pct + "%" : "");
    if (s.loi) {
      clearInterval(t); $("#dlgNo").hidden = false;
      $("#updSt").innerHTML = "Lỗi: " + esc(s.loi) + `<br><a href="#" id="updMan">Mở trang tải bản mới (GitHub)</a> – tải file zip, tắt tool, giải nén đè.`;
      $("#updMan").onclick = ev => { ev.preventDefault(); api("open_url", (updInfo && updInfo.trang) || "https://github.com/laocuumon1982-cpu/Quet-Gia-iPhone/releases"); };
    }
  }, 500);
}
$("#bUpd").onclick = () => checkUpdate(true);
$("#updNew").onclick = showUpdate;
setTimeout(() => checkUpdate(false), 4000);
