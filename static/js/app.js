"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = t => String(t ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
let DEMO = false;   // los accesos rápidos de demostración solo aparecen si el servidor se inicia con DEMO_MODE=1

const ICONS = {
  home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.5 3-6 6.5-6s6.5 2.5 6.5 6"/><path d="M16 4.5a3.5 3.5 0 010 7M18 14c2.2.6 3.5 2.6 3.5 6"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  check: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4h6v3H9zM9 14l2 2 4-4"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9.5 12l2 2 3.5-4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  logout: '<path d="M9 4H5a2 2 0 00-2 2v12a2 2 0 002 2h4M16 8l4 4-4 4M20 12H9"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  checkc: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
  alert: '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
  download: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
  print: '<path d="M7 9V3h10v6M7 17H5a2 2 0 01-2-2v-4a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2h-2"/><rect x="7" y="14" width="10" height="7"/>',
  bell: '<path d="M6 16V11a6 6 0 1112 0v5l2 2H4z"/><path d="M10 21h4"/>',
  pin: '<path d="M12 21s7-6 7-11a7 7 0 10-14 0c0 5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  edit: '<path d="M4 20l4-1 11-11-3-3L5 16z"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',
  link: '<path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1"/>',
  shirt: '<path d="M8 3l-5 3 2 4 3-1v12h8V9l3 1 2-4-5-3a4 4 0 01-8 0z"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  log: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
};
const ic = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
const MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
const MES3 = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const ROLES = {presidente: "Presidente", administrador: "Administrador", finanzas: "Finanzas", profesor: "Profesor", delegado: "Delegado", representante: "Representante"};
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const hoyISO = () => iso(new Date());
const fecha = s => { if (!s) return "—"; const [y, m, d] = s.slice(0, 10).split("-"); return `${d}/${m}/${y}`; };
const parse = s => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
const edad = s => { if (!s) return null; const n = parse(s), h = new Date(); let e = h.getFullYear() - n.getFullYear(); if (h < new Date(h.getFullYear(), n.getMonth(), n.getDate())) e--; return e; };
const ini = (n, a) => ((n || "?")[0] + (a || "")[0]).toUpperCase();
const hora12 = h => { const [H, M] = h.split(":").map(Number); return `${((H + 11) % 12) + 1}:${String(M).padStart(2, "0")} ${H < 12 ? "a. m." : "p. m."}`; };

let U = null, CATS = [], RUTA = "inicio";
const SIN_SERVIDOR = "No se pudo comunicar con el servidor del sistema. Abre la página desde la dirección donde corre la aplicación (por ejemplo http://127.0.0.1:5000 después de ejecutar python app.py), no abriendo el archivo directamente ni con Live Server.";

let CSRF = null;
async function api(path, method = "GET", body) {
  let r;
  try {
    r = await fetch("/api/" + path, {method, credentials: "same-origin", headers: {"Content-Type": "application/json", ...(CSRF ? {"X-CSRF-Token": CSRF} : {})}, body: body ? JSON.stringify(body) : undefined});
  } catch { throw new Error("Sin conexión con el servidor. Revisa tu internet e inténtalo de nuevo."); }
  if (!(r.headers.get("content-type") || "").includes("json")) throw new Error(SIN_SERVIDOR);
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && U && path !== "login") { U = null; CSRF = null; loginView(); throw new Error("Tu sesión expiró. Inicia sesión de nuevo."); }
  if (r.status === 403 && j.cambiar_clave && U) { if (!$(".modal")) claveModal(true); throw new Error(j.error); }
  if (!r.ok) throw new Error(j.error || "Ocurrió un error");
  return j;
}
function toast(msg, error) {
  let box = $(".toasts"); if (!box) { box = document.createElement("div"); box.className = "toasts"; document.body.appendChild(box); }
  const t = document.createElement("div"); t.className = "toast" + (error ? " err" : "");
  t.innerHTML = `${ic(error ? "alert" : "checkc")}<span>${esc(msg)}</span>`; box.appendChild(t);
  setTimeout(() => t.remove(), 3800);
}
function modal(title, body, {wide = false, footer = "", closable = true} = {}) {
  const m = document.createElement("div"); m.className = "modal";
  m.innerHTML = `<div class="sheet ${wide ? "wide" : ""}" role="dialog" aria-modal="true"><div class="sheet-h"><h2>${esc(title)}</h2>${closable ? `<button class="x" aria-label="Cerrar">${ic("x")}</button>` : ""}</div><div class="sheet-b">${body}</div>${footer ? `<div class="sheet-f">${footer}</div>` : ""}</div>`;
  const onKey = e => closable && e.key === "Escape" && close();
  const close = () => { m.remove(); document.removeEventListener("keydown", onKey); };
  m.addEventListener("mousedown", e => { if (closable && e.target === m) close(); });
  if (closable) $(".x", m).onclick = close; document.addEventListener("keydown", onKey);
  document.body.appendChild(m);
  return {el: m, close};
}
function confirmar(titulo, texto, boton = "Confirmar", peligro = false) {
  return new Promise(res => {
    const m = modal(titulo, `<p style="margin:0">${esc(texto)}</p>`, {footer: `<button class="btn ghost" data-n>Cancelar</button><button class="btn ${peligro ? "danger" : ""}" data-s>${esc(boton)}</button>`});
    $("[data-n]", m.el).onclick = () => { m.close(); res(false); };
    $("[data-s]", m.el).onclick = () => { m.close(); res(true); };
  });
}
const skeleton = () => '<div class="card"><div class="sk" style="width:40%"></div><div class="sk"></div><div class="sk"></div><div class="sk" style="width:70%"></div></div>';
const vacio = (icono, txt) => `<div class="empty">${ic(icono)}<div>${esc(txt)}</div></div>`;
const catOpts = (todas, sel) => (todas ? '<option value="">Todas las categorías</option>' : "") + CATS.map(c => `<option value="${c.id}" ${String(sel) === String(c.id) ? "selected" : ""}>${esc(c.nombre)}</option>`).join("");
const can = (...r) => r.includes(U.rol);
const solvBadge = s => s === "solvente" ? `<span class="badge b-ok"><i class="dot"></i>Solvente</span>` : `<span class="badge b-bad"><i class="dot"></i>Pendiente</span>`;
const estadoBadge = e => e === "suspendido" ? `<span class="badge b-bad">Suspendido</span>` : e === "cambiado" ? `<span class="badge b-warn">Reprogramado</span>` : "";
function csv(nombre, filas) {
  const txt = filas.map(f => f.map(c => `"${String(c ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + txt], {type: "text/csv;charset=utf-8"}));
  a.download = nombre; a.click(); URL.revokeObjectURL(a.href);
}
const debounce = (f, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms); }; };
function btnBusy(b, on) { b.disabled = on; }

/* ============ LOGIN ============ */
function loginView() {
  document.title = "Iniciar sesión · La Estrella Futsal";
  $("#root").innerHTML = `<div class="login-wrap">
    <section class="login-brand"><img src="/static/img/logo.png" alt="La Estrella Futsal"><h1>Sistema de Gestión Deportiva</h1>
      <p>Todo lo de la escuela en un solo lugar: nómina de atletas, solvencia, calendario, avisos y asistencia.</p>
      <ul><li>${ic("shirt")} Carnet digital con QR para cada atleta</li><li>${ic("bell")} Avisos y cambios de horario a tiempo</li><li>${ic("check")} Asistencia por categoría y reportes</li></ul></section>
    <section class="login-form"><form class="login-card" id="f" autocomplete="on"><h2>Bienvenido</h2><p class="sub">Ingresa con tu usuario y clave.</p>
      <div class="field"><label for="u">Usuario</label><input class="inp" id="u" autocomplete="username" autofocus></div>
      <div class="field"><label for="c">Clave</label><input class="inp" id="c" type="password" autocomplete="current-password"></div>
      <div class="err" id="err" role="alert"></div><button class="btn block" id="go">Entrar</button>
      ${DEMO ? `<div class="demo"><b>Acceso de demostración</b> (clave: estrella2026)<div>${["presidente", "finanzas", "profesor", "delegado", "representante"].map(r => `<button type="button" class="btn ghost sm" data-r="${r}">${ROLES[r]}</button>`).join("")}</div></div>` : ""}
    </form></section></div>`;
  $$("[data-r]").forEach(b => b.onclick = () => { $("#u").value = b.dataset.r; $("#c").value = "estrella2026"; $("#f").requestSubmit(); });
  $("#f").onsubmit = async e => {
    e.preventDefault(); $("#err").textContent = ""; btnBusy($("#go"), true);
    try { U = await api("login", "POST", {usuario: $("#u").value, clave: $("#c").value}); CSRF = U.csrf; await arrancar(); }
    catch (x) { $("#err").textContent = x.message; btnBusy($("#go"), false); }
  };
}

/* ============ ESTRUCTURA ============ */
const M = (id, t, i) => ({id, t, i});
const MENU = {
  presidente: [M("inicio", "Inicio", "home"), M("nomina", "Nómina", "users"), M("calendario", "Calendario", "calendar"), M("asistencia", "Asistencia", "check"), M("reportes", "Reportes", "chart"), M("usuarios", "Usuarios", "shield"), M("auditoria", "Auditoría", "log")],
  finanzas: [M("inicio", "Inicio", "home"), M("nomina", "Nómina", "users"), M("calendario", "Calendario", "calendar"), M("reportes", "Reportes", "chart")],
  profesor: [M("inicio", "Inicio", "home"), M("nomina", "Nómina", "users"), M("calendario", "Calendario", "calendar"), M("asistencia", "Asistencia", "check"), M("reportes", "Reportes", "chart")],
  delegado: [M("inicio", "Inicio", "home"), M("nomina", "Nómina", "users"), M("calendario", "Calendario", "calendar"), M("asistencia", "Asistencia", "check")],
  representante: [M("inicio", "Mis atletas", "home"), M("calendario", "Calendario", "calendar")],
};
const VIEWS = {inicio: () => (U.rol === "representante" ? inicioRep() : inicio()), nomina, calendario, asistencia, reportes, usuarios, auditoria};

async function arrancar() {
  CATS = U.cambiar_clave ? [] : await api("categorias");
  const menu = MENU[U.rol];
  $("#root").innerHTML = `<div class="app"><aside class="side"><div class="brand"><img src="/static/img/logo.png" alt=""><div><b>La Estrella</b><small>Futsal · Gestión</small></div></div>
      <nav class="menu">${menu.map(m => `<a data-go="${m.id}">${ic(m.i)}<span>${m.t}</span></a>`).join("")}</nav>
      <div class="user"><div class="avatar">${esc(ini(U.nombre.split(" ")[0], U.nombre.split(" ")[1]))}</div><div><b>${esc(U.nombre)}</b><small>${esc(U.cargo || ROLES[U.rol])}</small></div>
      <button id="kb" title="Cambiar clave" aria-label="Cambiar clave">${ic("key")}</button><button id="out" title="Salir" aria-label="Salir">${ic("logout")}</button></div></aside>
    <div class="main"><header class="top"><h1 id="tt"></h1><button class="btn ghost sm hide" id="ins" title="Instalar la app en tu dispositivo">${ic("download")} Instalar</button><button class="btn ghost sm" id="kb2" title="Cambiar clave">${ic("key")}</button><button class="btn ghost sm" id="out2" title="Salir">${ic("logout")}</button></header><div class="page" id="page"></div></div></div>
    <nav class="tabbar">${menu.map(m => `<a data-go="${m.id}">${ic(m.i)}<span>${m.t}</span></a>`).join("")}</nav>`;
  $$("[data-go]").forEach(a => a.onclick = () => { location.hash = "#/" + a.dataset.go; });
  const salir = async () => { await api("logout", "POST"); U = null; location.hash = ""; loginView(); };
  $("#out").onclick = $("#out2").onclick = salir; $("#kb").onclick = $("#kb2").onclick = claveModal;
  if (U.cambiar_clave) claveModal(true);
  else if (!location.hash || !menu.some(m => "#/" + m.id === location.hash)) location.hash = "#/inicio"; else navegar();
  initPWA();
}
async function navegar() {
  if (!U) return;
  const id = location.hash.replace("#/", "") || "inicio";
  const item = MENU[U.rol].find(m => m.id === id) || MENU[U.rol][0];
  RUTA = item.id;
  $$("[data-go]").forEach(a => a.classList.toggle("on", a.dataset.go === RUTA));
  $("#tt").innerHTML = esc(item.t);
  document.title = item.t + " · La Estrella Futsal";
  $("#page").innerHTML = skeleton(); window.scrollTo(0, 0);
  try { await VIEWS[RUTA](); } catch (e) { $("#page").innerHTML = `<div class="card">${vacio("alert", e.message)}</div>`; }
}
window.addEventListener("hashchange", navegar);

/* ============ CARNET ============ */
function carnetHTML(a) {
  const s = a.estado_solvencia, e = edad(a.fecha_nacimiento);
  const sello = s ? `<span class="sello ${s === "solvente" ? "ok" : "bad"}">${ic(s === "solvente" ? "checkc" : "alert")}${s === "solvente" ? "SOLVENTE" : "PENDIENTE"}</span>` : `<span class="sello ok">ACTIVO</span>`;
  const qr = s ? `<div class="c-qr"><img alt="Código QR de ${esc(a.nombre)}" src="/api/atletas/${a.id}/qr.svg"></div>` : "";
  return `<div class="carnet"><div class="c-top"><img src="/static/img/logo.png" alt=""><div><b>CARNET DE ATLETA</b><small>ESCUELA DE FÚTBOL SALA LA ESTRELLA</small></div></div>
    <div class="c-body"><div class="c-ph">${a.foto_version ? `<img alt="Foto de ${esc(a.nombre)}" src="/api/atletas/${a.id}/foto?v=${a.foto_version}">` : esc(ini(a.nombre, a.apellido))}</div><div class="c-data"><small>Nombre</small><strong>${esc(a.nombre)} ${esc(a.apellido)}</strong>
      <small>Categoría</small><strong>${esc(a.categoria)}</strong><small>Edad</small><strong>${e !== null ? e + " años" : "—"}</strong></div></div>
    <div class="c-bot"><div>${sello}<div class="c-id">N.º ${esc(a.carnet)}</div></div>${qr}</div></div>`;
}

/* ============ INICIO (personal) ============ */
const kpi = (cls, i, v, t) => `<div class="card kpi"><div class="ic ${cls}">${ic(i)}</div><div><b>${v}</b><span>${t}</span></div></div>`;
function eventoMini(e) {
  const d = parse(e.fecha);
  return `<div class="ev ${e.estado === "suspendido" ? "susp" : ""}"><div class="fecha"><small>${MES3[d.getMonth()]}</small><b>${d.getDate()}</b></div><div style="min-width:0"><h3>${esc(e.titulo)} ${estadoBadge(e.estado)}</h3>
    <p>${ic("clock").replace('class="i"', 'class="i" style="width:14px;height:14px;vertical-align:-2px"')} ${hora12(e.hora)} · ${esc(e.categoria)}</p><p>${esc(e.lugar)}</p></div></div>`;
}
const fechasTxt = t => String(t || "").replace(/(\d{4})-(\d{2})-(\d{2})/g, "$3/$2/$1");
const avisoHTML = a => `<div class="aviso"><b>${esc(fechasTxt(a.titulo))}</b>${esc(fechasTxt(a.mensaje))}<br><small>${esc(a.categoria)} · ${esc(fechasTxt((a.creado_en || "").slice(0, 16)))}</small></div>`;

async function inicio() {
  const d = await api("dashboard"), fin = can("presidente", "finanzas"), pct = d.total ? Math.round(100 * d.solventes / d.total) : 0;
  $("#page").innerHTML = `<div class="grid g4" style="margin-bottom:16px">
      ${kpi("ic-lime", "users", d.total, "Atletas activos")}
      ${fin ? kpi("ic-lime", "checkc", `${d.solventes} <small style="font-size:14px;color:var(--mut)">(${pct}%)</small>`, "Solventes") : kpi("ic-blue", "calendar", d.proximos.length, "Próximos eventos")}
      ${fin ? kpi("ic-red", "alert", d.pendientes, "Con solvencia pendiente") : kpi("ic-gold", "bell", d.avisos.length, "Avisos recientes")}
      ${kpi("ic-blue", "check", d.asistencia_pct === null ? "—" : d.asistencia_pct + "%", "Asistencia (30 días)")}</div>
    <div class="grid g2"><div class="grid"><div class="card"><div class="card-h"><h2>${ic("calendar")} Próximos eventos</h2><a class="btn ghost sm" href="#/calendario">Ver calendario</a></div>${d.proximos.map(eventoMini).join("") || vacio("calendar", "No hay eventos programados")}</div>
      ${fin ? `<div class="card"><div class="card-h"><h2>${ic("users")} Solvencia por categoría</h2></div>${d.por_categoria.map(c => `<div class="rbar"><span>${esc(c.categoria)}</span><div class="stack"><i class="s-ok" style="width:${100 * c.solventes / c.total}%"></i><i class="s-bad" style="width:${100 * c.pendientes / c.total}%"></i></div><b>${c.solventes}/${c.total}</b></div>`).join("")}<div class="legend"><span class="l1">Solventes</span><span class="l2">Pendientes</span></div></div>` : ""}</div>
      <div class="grid"><div class="card"><div class="card-h"><h2>${ic("bell")} Avisos recientes</h2></div>${d.avisos.map(avisoHTML).join("") || vacio("bell", "Sin avisos")}</div>
      ${fin ? `<div class="card"><div class="card-h"><h2>${ic("alert")} Solvencia pendiente</h2><a class="btn ghost sm" href="#/nomina">Ver nómina</a></div>${d.morosos.map(m => `<div class="att" style="cursor:pointer" data-f="${m.id}"><div class="who"><div class="avatar">${esc(ini(m.nombre, m.apellido))}</div><div><b>${esc(m.nombre)} ${esc(m.apellido)}</b><small>${esc(m.categoria)}</small></div></div>${solvBadge("pendiente")}</div>`).join("") || vacio("checkc", "Todos al día")}</div>` : ""}</div></div>`;
  $$("[data-f]").forEach(el => el.onclick = () => ficha(+el.dataset.f));
}

async function inicioRep() {
  const [atl, ev, av] = await Promise.all([api("atletas"), api("eventos"), api("avisos?limite=5")]);
  $("#page").innerHTML = `<div class="card-h" style="margin-bottom:12px"><h2 style="font-size:20px">Hola, ${esc(U.nombre.split(" ")[0])}</h2></div>
    <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(300px,360px));margin-bottom:16px">${atl.map(a => `<div><div class="print-area">${carnetHTML(a)}</div><div style="display:flex;gap:8px;margin-top:10px;max-width:360px"><button class="btn sm" data-f="${a.id}" style="flex:1">${ic("shirt")} Ver ficha</button></div></div>`).join("") || `<div class="card">${vacio("users", "No hay atletas asociados a tu usuario")}</div>`}</div>
    <div class="grid g2e"><div class="card"><div class="card-h"><h2>${ic("calendar")} Próximos eventos de tus atletas</h2></div>${ev.slice(0, 6).map(eventoMini).join("") || vacio("calendar", "No hay eventos próximos")}</div>
    <div class="card"><div class="card-h"><h2>${ic("bell")} Avisos</h2></div>${av.map(avisoHTML).join("") || vacio("bell", "Sin avisos")}</div></div>`;
  $$("[data-f]").forEach(b => b.onclick = () => ficha(+b.dataset.f));
}

/* ============ NÓMINA ============ */
async function nomina() {
  const gest = can("presidente", "finanzas"), crear = can("presidente", "finanzas", "profesor"), verS = !can("profesor", "delegado");
  $("#page").innerHTML = `<div class="tools"><div class="search">${ic("search")}<input class="inp" id="q" placeholder="Buscar por atleta, representante o cédula" aria-label="Buscar"></div>
    <select class="inp" id="fc" aria-label="Categoría">${catOpts(true)}</select>
    ${verS ? `<select class="inp" id="fs" aria-label="Solvencia"><option value="">Toda solvencia</option><option value="solvente">Solventes</option><option value="pendiente">Pendientes</option></select>` : ""}
    ${gest ? `<button class="btn ghost" id="ex">${ic("download")} Exportar</button>` : ""}${crear ? `<button class="btn lime" id="nu">${ic("plus")} Nuevo atleta</button>` : ""}</div>
    <div class="card" style="padding:0"><div id="lista"></div></div>`;
  let datos = [];
  const cargar = async () => {
    const p = new URLSearchParams({q: $("#q").value, categoria: $("#fc").value, solvencia: $("#fs")?.value || ""});
    datos = await api("atletas?" + p);
    const filas = datos.map(a => `<tr class="click" data-f="${a.id}"><td><div class="who"><div class="avatar">${esc(ini(a.nombre, a.apellido))}</div><div><b>${esc(a.nombre)} ${esc(a.apellido)}</b><small>${esc(a.carnet)}${a.fecha_nacimiento ? " · " + edad(a.fecha_nacimiento) + " años" : ""}</small></div></div></td>
      <td>${esc(a.categoria)}</td>${verS ? `<td>${a.representante ? esc(a.representante) : '<span style="color:var(--mut)">Sin registrar</span>'}<small style="display:block;color:var(--mut)">${esc(a.cedula)}</small></td><td>${solvBadge(a.estado_solvencia)}</td>` : ""}<td style="text-align:right"><button class="btn ghost sm">Ver ficha</button></td></tr>`).join("");
    const tarjetas = datos.map(a => `<div class="mini" data-f="${a.id}"><div class="who"><div class="avatar">${esc(ini(a.nombre, a.apellido))}</div><div style="min-width:0"><b>${esc(a.nombre)} ${esc(a.apellido)}</b><small>${esc(a.categoria)}${verS ? " · " + esc(a.cedula) : ""}</small></div></div>${verS ? solvBadge(a.estado_solvencia) : ""}</div>`).join("");
    $("#lista").innerHTML = datos.length ? `<table class="tbl resp"><thead><tr><th>Atleta</th><th>Categoría</th>${verS ? "<th>Representante</th><th>Solvencia</th>" : ""}<th></th></tr></thead><tbody>${filas}</tbody></table><div class="cards" style="padding:12px">${tarjetas}</div><div class="pager" style="padding:12px 16px">${datos.length} atleta${datos.length === 1 ? "" : "s"}</div>` : vacio("search", "No se encontraron atletas con esos filtros");
    $$("[data-f]", $("#lista")).forEach(el => el.onclick = () => ficha(+el.dataset.f, cargar));
  };
  const rec = debounce(cargar); $("#q").oninput = rec; $("#fc").onchange = cargar; if ($("#fs")) $("#fs").onchange = cargar;
  if (crear) $("#nu").onclick = () => formAtleta(null, async id => { await cargar(); ficha(id, cargar); });
  if (gest) {
    $("#ex").onclick = () => csv("nomina_la_estrella.csv", [["Carnet", "Nombre", "Apellido", "Categoría", "Representante", "Cédula", "Teléfono", "Solvencia", "Observación"], ...datos.map(a => [a.carnet, a.nombre, a.apellido, a.categoria, a.representante, a.cedula, a.telefono, a.estado_solvencia, a.observacion])]);
  }
  await cargar();
}

function formAtleta(a, alGuardar) {
  const nuevo = !a, fija = U.rol === "profesor" && U.categoria_id;
  const repCampos = U.rol === "profesor" ? "" : `<p style="color:var(--mut);font-size:13px;margin:0 0 8px">Datos del representante: son opcionales, puedes registrar al atleta sin ellos y completarlos después.</p>
    <div class="field"><label>Representante (opcional)</label><input class="inp" name="representante" value="${esc(a?.representante)}"></div>
    <div class="row2"><div class="field"><label>Cédula del representante (opcional)</label><input class="inp" name="cedula" placeholder="V-12345678" value="${esc(a?.cedula)}" ${nuevo || !a?.cedula ? "" : "disabled"}></div><div class="field"><label>Teléfono</label><input class="inp" name="telefono" value="${esc(a?.telefono)}"></div></div>`;
  const m = modal(nuevo ? "Nuevo atleta" : "Editar datos", `<form id="fa"><div class="row2"><div class="field"><label>Nombre</label><input class="inp" name="nombre" required value="${esc(a?.nombre)}"></div><div class="field"><label>Apellido</label><input class="inp" name="apellido" required value="${esc(a?.apellido)}"></div></div>
    <div class="row2"><div class="field"><label>Fecha de nacimiento</label><input class="inp" type="date" name="fecha_nacimiento" max="${hoyISO()}" value="${esc(a?.fecha_nacimiento)}"></div><div class="field"><label>Categoría</label><select class="inp" name="categoria_id" ${fija ? "disabled" : ""}>${catOpts(false, fija || a?.categoria_id)}</select></div></div>
    ${repCampos}
    <div class="err" id="err"></div><div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">${nuevo ? "Registrar atleta" : "Guardar cambios"}</button></div></form>`);
  $("[data-c]", m.el).onclick = m.close;
  $("#fa", m.el).onsubmit = async e => {
    e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); d.categoria_id = fija ? U.categoria_id : +d.categoria_id; if (!nuevo && a.cedula) d.cedula = a.cedula;
    try { const r = nuevo ? await api("atletas", "POST", d) : await api("atletas/" + a.id, "PUT", d); m.close(); toast(nuevo ? "Atleta registrado" : "Datos actualizados"); alGuardar && alGuardar(nuevo ? r.id : a.id); }
    catch (x) { $("#err", m.el).textContent = x.message; }
  };
}

/* ============ FICHA (carnet) ============ */
async function ficha(id, alCambiar) {
  const a = await api("atletas/" + id).catch(e => { toast(e.message, true); return null; });
  if (!a) return;
  const gest = can("presidente", "finanzas"), e = edad(a.fecha_nacimiento), as = a.asistencia, pct = as.registros ? Math.round(100 * as.presentes / as.registros) : null;
  const tieneS = a.estado_solvencia !== undefined;
  const m = modal("Ficha del atleta", `<div class="ficha"><div><div class="print-area">${carnetHTML(a)}</div>
      ${tieneS ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;max-width:340px"><button class="btn sm" id="pr">${ic("print")} Imprimir carnet</button><a class="btn ghost sm" href="/api/atletas/${a.id}/qr.svg" download="qr_${esc(a.carnet)}.svg">${ic("download")} QR</a><button class="btn ghost sm" id="cp">${ic("link")} Copiar enlace</button></div>` : ""}
      ${(gest || can("profesor")) ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;max-width:340px"><button class="btn ghost sm" id="fo">${ic("shirt")} ${a.foto_version ? "Cambiar foto" : "Agregar foto"}</button>${a.foto_version && gest ? `<button class="btn ghost sm" id="fq" style="color:var(--bad)">${ic("trash")} Quitar foto</button>` : ""}<input type="file" id="fi" accept="image/*" hidden></div>` : ""}</div>
    <div class="info"><div class="card" style="box-shadow:none"><h2 style="margin-bottom:10px">Datos</h2><dl class="kv"><dt>Categoría</dt><dd>${esc(a.categoria)}</dd><dt>Nacimiento</dt><dd>${a.fecha_nacimiento ? fecha(a.fecha_nacimiento) + " (" + e + " años)" : "—"}</dd><dt>Inscrito desde</dt><dd>${fecha(a.fecha_inscripcion)}</dd>
      ${a.representante ? `<dt>Representante</dt><dd>${esc(a.representante)}</dd><dt>Cédula</dt><dd>${esc(a.cedula)}</dd><dt>Teléfono</dt><dd>${esc(a.telefono || "—")}</dd>` : (gest ? `<dt>Representante</dt><dd style="color:var(--mut)">Sin registrar (agrégalo en «Editar datos»)</dd>` : "")}</dl></div>
      <div class="card" style="box-shadow:none"><h2 style="margin-bottom:10px">Asistencia (últimos 30 días)</h2>${pct === null ? '<p style="margin:0;color:var(--mut)">Aún no hay sesiones registradas.</p>' : `<div class="meter"><i style="width:${pct}%"></i></div><p style="margin:8px 0 0"><b>${pct}%</b> · ${as.presentes} de ${as.registros} sesiones</p>`}</div>
      ${tieneS ? `<div class="card" style="box-shadow:none"><div class="card-h"><h2>Solvencia</h2>${solvBadge(a.estado_solvencia)}</div>
        ${a.observacion ? `<p style="margin:0 0 8px">${esc(a.observacion)}</p>` : ""}<p style="margin:0;color:var(--mut);font-size:13px">Actualizado el ${esc(fechasTxt((a.actualizado_en || "").slice(0, 16)))}${a.actualizado_por ? " por " + esc(a.actualizado_por) : ""}</p>
        ${gest ? `<hr style="border:0;border-top:1px solid var(--line);margin:14px 0"><div class="field"><label>Cambiar estado</label><div class="seg" id="sg"><button type="button" data-v="solvente" class="${a.estado_solvencia === "solvente" ? "on ok" : ""}">Solvente</button><button type="button" data-v="pendiente" class="${a.estado_solvencia === "pendiente" ? "on bad" : ""}">Pendiente</button></div></div>
        <div class="field"><label>Observación (opcional)</label><textarea class="inp" id="ob" placeholder="Ej.: pagó hasta el mes de noviembre">${esc(a.observacion)}</textarea></div><button class="btn lime sm" id="gs">Guardar estado</button>` : ""}</div>` : ""}
      ${gest ? `<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn ghost sm" id="ed">${ic("edit")} Editar datos</button>${can("presidente") ? `<button class="btn ghost sm" id="bj" style="color:var(--bad)">${ic("trash")} Dar de baja</button>` : ""}</div>` : ""}</div></div>`, {wide: true});
  const el = m.el, refrescar = () => { m.close(); alCambiar && alCambiar(); };
  if ($("#pr", el)) $("#pr", el).onclick = () => window.print();
  if ($("#fo", el)) {
    $("#fo", el).onclick = () => $("#fi", el).click();
    $("#fi", el).onchange = async e => {
      const f = e.target.files[0]; if (!f) return;
      try { const dataUrl = await reducirFoto(f); await api(`atletas/${a.id}/foto`, "POST", {imagen: dataUrl}); toast("Foto guardada"); m.close(); alCambiar && alCambiar(); ficha(a.id, alCambiar); }
      catch (x) { toast(x.message, true); }
    };
  }
  if ($("#fq", el)) $("#fq", el).onclick = async () => { await api(`atletas/${a.id}/foto`, "DELETE"); toast("Foto eliminada"); m.close(); alCambiar && alCambiar(); ficha(a.id, alCambiar); };
  if ($("#cp", el)) $("#cp", el).onclick = async () => { try { await navigator.clipboard.writeText(a.verificar_url); toast("Enlace copiado"); } catch { prompt("Copia el enlace:", a.verificar_url); } };
  let nuevo = a.estado_solvencia;
  $$("#sg button", el).forEach(b => b.onclick = () => { nuevo = b.dataset.v; $$("#sg button", el).forEach(x => x.className = x.dataset.v === nuevo ? "on " + (nuevo === "solvente" ? "ok" : "bad") : ""); });
  if ($("#gs", el)) $("#gs", el).onclick = async () => { try { await api(`atletas/${a.id}/solvencia`, "PATCH", {estado: nuevo, observacion: $("#ob", el).value}); toast("Estado actualizado"); m.close(); alCambiar && alCambiar(); if (RUTA === "inicio") navegar(); ficha(a.id, alCambiar); } catch (x) { toast(x.message, true); } };
  if ($("#ed", el)) $("#ed", el).onclick = () => { m.close(); formAtleta(a, () => { alCambiar && alCambiar(); ficha(a.id, alCambiar); }); };
  if ($("#bj", el)) $("#bj", el).onclick = async () => { if (await confirmar("Dar de baja", `¿Dar de baja a ${a.nombre} ${a.apellido}? Dejará de aparecer en la nómina y su QR dejará de ser válido.`, "Dar de baja", true)) { await api(`atletas/${a.id}/baja`, "PATCH"); toast("Atleta dado de baja"); refrescar(); } };
}

/* Recorta al centro (cuadrada), reduce a 400 px y comprime a JPEG (~40-80 KB) antes de subirla */
function reducirFoto(archivo, lado = 400) {
  return new Promise((ok, mal) => {
    const url = URL.createObjectURL(archivo), img = new Image();
    img.onload = () => {
      const lado0 = Math.min(img.width, img.height), cv = document.createElement("canvas"); cv.width = cv.height = lado;
      cv.getContext("2d").drawImage(img, (img.width - lado0) / 2, (img.height - lado0) / 2, lado0, lado0, 0, 0, lado, lado);
      URL.revokeObjectURL(url);
      let q = 0.85, out = cv.toDataURL("image/jpeg", q);
      while (out.length > 360000 && q > 0.4) { q -= 0.1; out = cv.toDataURL("image/jpeg", q); }
      ok(out);
    };
    img.onerror = () => { URL.revokeObjectURL(url); mal(new Error("No se pudo leer la imagen. Prueba con una foto JPG o PNG.")); };
    img.src = url;
  });
}

/* ============ CALENDARIO ============ */
function eventoCard(e, gest) {
  const d = parse(e.fecha);
  return `<div class="ev ${e.estado === "suspendido" ? "susp" : ""}"><div class="fecha"><small>${MES3[d.getMonth()]}</small><b>${d.getDate()}</b></div><div style="flex:1;min-width:0">
    <h3>${esc(e.titulo)}</h3><div style="display:flex;gap:6px;flex-wrap:wrap;margin:4px 0"><span class="badge t-${e.tipo}">${esc(e.tipo)}</span><span class="badge b-gray">${esc(e.categoria)}</span>${estadoBadge(e.estado)}</div>
    <p>${hora12(e.hora)} · ${esc(e.lugar)}</p>${e.uniforme ? `<p>Uniforme: ${esc(e.uniforme)}</p>` : ""}${e.como_llegar ? `<p>Cómo llegar: ${esc(e.como_llegar)}</p>` : ""}
    ${gest && e.estado !== "suspendido" ? `<div style="display:flex;gap:6px;margin-top:8px"><button class="btn ghost sm" data-re="${e.id}">Reprogramar</button><button class="btn ghost sm" data-su="${e.id}" style="color:var(--bad)">Suspender</button></div>` : ""}</div></div>`;
}
async function calendario() {
  const gest = can("presidente", "profesor");
  let vista = "lista", cur = new Date(); cur.setDate(1); let sel = hoyISO();
  $("#page").innerHTML = `<div class="tools"><div class="tabs"><button data-v="lista" class="on">Lista</button><button data-v="mes">Mes</button></div><span style="flex:1"></span>
    ${gest ? `<button class="btn ghost" id="na">${ic("bell")} Nuevo aviso</button><button class="btn lime" id="ne">${ic("plus")} Nuevo evento</button>` : ""}</div>
    <div class="grid g2"><div class="card" id="cv"></div><div class="card"><div class="card-h"><h2>${ic("bell")} Avisos</h2></div><div id="av"></div></div></div>`;
  const acciones = () => {
    $$("[data-su]").forEach(b => b.onclick = async () => { if (await confirmar("Suspender evento", "Se marcará como suspendido y se publicará un aviso automáticamente.", "Suspender", true)) { await api("eventos/" + b.dataset.su, "PATCH", {estado: "suspendido"}); toast("Evento suspendido y aviso publicado"); dibujar(); } });
    $$("[data-re]").forEach(b => b.onclick = () => reprogramar(+b.dataset.re, dibujar));
  };
  const dibujarAvisos = async () => { const av = await api("avisos?limite=8"); $("#av").innerHTML = av.map(avisoHTML).join("") || vacio("bell", "Sin avisos"); };
  async function dibujar() {
    $$(".tabs button").forEach(b => b.classList.toggle("on", b.dataset.v === vista));
    if (vista === "lista") {
      const ev = await api("eventos");
      $("#cv").innerHTML = `<div class="card-h"><h2>${ic("calendar")} Próximos eventos</h2></div>${ev.map(e => eventoCard(e, gest)).join("") || vacio("calendar", "No hay eventos programados")}`;
    } else {
      const y = cur.getFullYear(), mo = cur.getMonth(), ini0 = new Date(y, mo, 1 - ((new Date(y, mo, 1).getDay() + 6) % 7));
      const dias = Array.from({length: 42}, (_, i) => new Date(ini0.getFullYear(), ini0.getMonth(), ini0.getDate() + i));
      const ev = await api(`eventos?desde=${iso(dias[0])}&hasta=${iso(dias[41])}`), por = {};
      ev.forEach(e => (por[e.fecha] = por[e.fecha] || []).push(e));
      $("#cv").innerHTML = `<div class="card-h"><button class="btn ghost sm" id="pm" aria-label="Mes anterior">‹</button><h2>${MESES[mo]} ${y}</h2><button class="btn ghost sm" id="nm" aria-label="Mes siguiente">›</button></div>
        <div class="cal">${DIAS.map(d => `<div class="h">${d}</div>`).join("")}${dias.map(d => { const k = iso(d), es = por[k] || [];
          return `<div class="d ${d.getMonth() !== mo ? "out" : ""} ${k === hoyISO() ? "hoy" : ""} ${k === sel ? "sel" : ""}" data-d="${k}"><span class="n">${d.getDate()}</span>${es.slice(0, 2).map(e => `<span class="e t-${e.tipo}">${esc(e.titulo)}</span>`).join("")}${es.length > 2 ? `<span class="e t-otro">+${es.length - 2} más</span>` : ""}<span class="dots">${es.map(e => `<i class="dot t-${e.tipo}" style="width:7px;height:7px"></i>`).join("")}</span></div>`; }).join("")}</div>
        <h3 style="margin:16px 0 4px;font-size:15px">${fecha(sel)}</h3><div id="dia">${(por[sel] || []).map(e => eventoCard(e, gest)).join("") || '<p style="color:var(--mut)">Sin eventos este día.</p>'}</div>`;
      $("#pm").onclick = () => { cur.setMonth(mo - 1); dibujar(); }; $("#nm").onclick = () => { cur.setMonth(mo + 1); dibujar(); };
      $$("[data-d]").forEach(c => c.onclick = () => { sel = c.dataset.d; dibujar(); });
    }
    acciones();
  }
  $$(".tabs button").forEach(b => b.onclick = () => { vista = b.dataset.v; dibujar(); });
  if (gest) { $("#ne").onclick = () => formEvento(() => { dibujar(); dibujarAvisos(); }); $("#na").onclick = () => formAviso(dibujarAvisos); }
  await Promise.all([dibujar(), dibujarAvisos()]);
}
function formEvento(alGuardar) {
  const fija = U.rol === "profesor" && U.categoria_id;
  const m = modal("Nuevo evento", `<form id="fe"><div class="row2"><div class="field"><label>Tipo</label><select class="inp" name="tipo"><option value="entrenamiento">Entrenamiento</option><option value="partido">Partido</option><option value="torneo">Torneo</option><option value="otro">Otro</option></select></div>
    <div class="field"><label>Categoría</label><select class="inp" name="categoria_id" ${fija ? "disabled" : ""}>${catOpts(true, fija ? U.categoria_id : "")}</select></div></div>
    <div class="field"><label>Título</label><input class="inp" name="titulo" required placeholder="Ej.: Partido vs. Academia Norte"></div>
    <div class="row2"><div class="field"><label>Fecha</label><input class="inp" type="date" name="fecha" required min="${hoyISO()}" value="${hoyISO()}"></div><div class="field"><label>Hora</label><input class="inp" type="time" name="hora" required value="16:00"></div></div>
    <div class="field"><label>Lugar</label><input class="inp" name="lugar" required></div><div class="row2"><div class="field"><label>Uniforme</label><input class="inp" name="uniforme" placeholder="Ej.: Titular"></div><div class="field"><label>Cómo llegar</label><input class="inp" name="como_llegar" placeholder="Referencia del sitio"></div></div>
    <p style="color:var(--mut);font-size:13px;margin:0 0 10px">Al publicar, se crea un aviso automático para los representantes.</p><div class="err" id="err"></div>
    <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">Publicar evento</button></div></form>`);
  $("[data-c]", m.el).onclick = m.close;
  $("#fe", m.el).onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); if (fija) d.categoria_id = U.categoria_id;
    try { await api("eventos", "POST", d); m.close(); toast("Evento publicado"); alGuardar(); } catch (x) { $("#err", m.el).textContent = x.message; } };
}
function reprogramar(id, alGuardar) {
  const m = modal("Reprogramar evento", `<form id="fr"><div class="row2"><div class="field"><label>Nueva fecha</label><input class="inp" type="date" name="fecha" required min="${hoyISO()}"></div><div class="field"><label>Nueva hora</label><input class="inp" type="time" name="hora" required></div></div>
    <div class="field"><label>Nota para los representantes (opcional)</label><textarea class="inp" name="nota" placeholder="Ej.: por mal clima"></textarea></div><div class="err" id="err"></div>
    <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">Guardar y avisar</button></div></form>`);
  $("[data-c]", m.el).onclick = m.close;
  $("#fr", m.el).onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); d.estado = "cambiado";
    try { await api("eventos/" + id, "PATCH", d); m.close(); toast("Evento reprogramado y aviso publicado"); alGuardar(); } catch (x) { $("#err", m.el).textContent = x.message; } };
}
function formAviso(alGuardar) {
  const fija = U.rol === "profesor" && U.categoria_id;
  const m = modal("Nuevo aviso", `<form id="fv"><div class="field"><label>Categoría</label><select class="inp" name="categoria_id" ${fija ? "disabled" : ""}>${catOpts(true, fija ? U.categoria_id : "")}</select></div>
    <div class="field"><label>Título</label><input class="inp" name="titulo" required></div><div class="field"><label>Mensaje</label><textarea class="inp" name="mensaje" required></textarea></div><div class="err" id="err"></div>
    <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">Publicar aviso</button></div></form>`);
  $("[data-c]", m.el).onclick = m.close;
  $("#fv", m.el).onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); if (fija) d.categoria_id = U.categoria_id;
    try { await api("avisos", "POST", d); m.close(); toast("Aviso publicado"); alGuardar(); } catch (x) { $("#err", m.el).textContent = x.message; } };
}

/* ============ ASISTENCIA ============ */
async function asistencia() {
  const fija = U.rol !== "presidente" && U.categoria_id;
  $("#page").innerHTML = `<div class="tools"><select class="inp" id="ac" ${fija ? "disabled" : ""} aria-label="Categoría">${catOpts(false, fija ? U.categoria_id : CATS[0]?.id)}</select><input class="inp" type="date" id="af" value="${hoyISO()}" max="${hoyISO()}" style="width:auto" aria-label="Fecha">
    <span style="flex:1"></span><button class="btn ghost" id="todos">${ic("checkc")} Marcar todos presentes</button><button class="btn lime" id="gu">Guardar asistencia</button></div>
    <div class="card"><div id="cnt" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px"></div><div id="al"></div></div>`;
  let lista = [];
  const pintar = () => {
    const p = lista.filter(x => x.presente === 1).length, a = lista.filter(x => x.presente === 0).length, s = lista.length - p - a;
    $("#cnt").innerHTML = `<span class="badge b-ok">Presentes ${p}</span><span class="badge b-bad">Ausentes ${a}</span><span class="badge b-gray">Sin marcar ${s}</span>`;
    $("#al").innerHTML = lista.map((x, i) => `<div class="att"><div class="who"><div class="avatar">${esc(ini(x.nombre, x.apellido))}</div><b>${esc(x.nombre)} ${esc(x.apellido)}</b></div>
      <div class="seg"><button type="button" data-i="${i}" data-v="1" class="${x.presente === 1 ? "on ok" : ""}">Presente</button><button type="button" data-i="${i}" data-v="0" class="${x.presente === 0 ? "on bad" : ""}">Ausente</button></div></div>`).join("") || vacio("users", "No hay atletas en esta categoría");
    $$("#al [data-i]").forEach(b => b.onclick = () => { lista[+b.dataset.i].presente = +b.dataset.v; pintar(); });
  };
  const cargar = async () => { lista = (await api(`asistencia?categoria=${$("#ac").value}&fecha=${$("#af").value}`)).map(x => ({...x, presente: x.presente ?? null})); pintar(); };
  $("#ac").onchange = $("#af").onchange = cargar;
  $("#todos").onclick = () => { lista.forEach(x => { if (x.presente === null) x.presente = 1; }); pintar(); };
  $("#gu").onclick = async () => {
    const items = lista.filter(x => x.presente !== null).map(x => ({atleta_id: x.atleta_id, presente: x.presente === 1}));
    if (!items.length) return toast("Marca al menos un atleta", true);
    try { await api("asistencia", "POST", {fecha: $("#af").value, items}); toast(`Asistencia guardada (${items.length} atletas)`); } catch (e) { toast(e.message, true); }
  };
  await cargar();
}

/* ============ REPORTES ============ */
async function reportes() {
  const ver = can("presidente", "profesor"), fin = can("presidente", "finanzas"), fija = U.rol === "profesor" && U.categoria_id, mes0 = hoyISO().slice(0, 7);
  $("#page").innerHTML = `<div class="grid g2e">${ver ? `<div class="card"><div class="card-h"><h2>${ic("check")} Asistencia mensual</h2><button class="btn ghost sm" id="ea">${ic("download")} CSV</button></div>
      <div class="tools"><select class="inp" id="rc" ${fija ? "disabled" : ""}>${catOpts(false, fija ? U.categoria_id : CATS[0]?.id)}</select><input class="inp" type="month" id="rm" value="${mes0}" style="width:auto"></div><div id="ra"></div></div>` : ""}
    ${fin ? `<div class="card"><div class="card-h"><h2>${ic("users")} Solvencia por categoría</h2><button class="btn ghost sm" id="es">${ic("download")} CSV</button></div><div id="rs"></div></div>` : ""}</div>`;
  if (ver) {
    let d = [];
    const cargar = async () => {
      d = await api(`reporte/asistencia?categoria=${$("#rc").value}&mes=${$("#rm").value}`);
      const prom = d.filter(x => x.registros).length ? Math.round(d.filter(x => x.registros).reduce((s, x) => s + 100 * x.presentes / x.registros, 0) / d.filter(x => x.registros).length) : null;
      $("#ra").innerHTML = (prom !== null ? `<p style="margin:0 0 8px;color:var(--mut)">Promedio de la categoría: <b style="color:var(--ink)">${prom}%</b></p>` : "") + (d.map(x => { const p = x.registros ? Math.round(100 * x.presentes / x.registros) : 0;
        return `<div class="rbar"><span title="${esc(x.atleta)}" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.atleta)}</span><div class="meter"><i style="width:${p}%"></i></div><b>${x.registros ? p + "%" : "—"}</b></div>`; }).join("") || vacio("users", "Sin datos"));
    };
    $("#rc").onchange = $("#rm").onchange = cargar;
    $("#ea").onclick = () => csv(`asistencia_${$("#rm").value}.csv`, [["Atleta", "Sesiones registradas", "Presentes", "% asistencia"], ...d.map(x => [x.atleta, x.registros, x.presentes, x.registros ? Math.round(100 * x.presentes / x.registros) : ""])]);
    await cargar();
  }
  if (fin) {
    const s = await api("reporte/solvencia"), T = s.reduce((a, c) => a + c.total, 0), S = s.reduce((a, c) => a + c.solventes, 0);
    $("#rs").innerHTML = `<p style="margin:0 0 8px;color:var(--mut)">Total: <b style="color:var(--ink)">${S} de ${T}</b> atletas solventes (${T ? Math.round(100 * S / T) : 0}%)</p>` + s.map(c => `<div class="rbar"><span>${esc(c.categoria)}</span><div class="stack"><i class="s-ok" style="width:${100 * c.solventes / c.total}%"></i><i class="s-bad" style="width:${100 * c.pendientes / c.total}%"></i></div><b>${c.solventes}/${c.total}</b></div>`).join("") + `<div class="legend"><span class="l1">Solventes</span><span class="l2">Pendientes</span></div>`;
    $("#es").onclick = () => csv("solvencia_por_categoria.csv", [["Categoría", "Total", "Solventes", "Pendientes"], ...s.map(c => [c.categoria, c.total, c.solventes, c.pendientes])]);
  }
}

/* ============ USUARIOS Y CATEGORÍAS ============ */
async function usuarios() {
  const [lista, cats] = await Promise.all([api("usuarios"), api("categorias")]); CATS = cats;
  $("#page").innerHTML = `<div class="tools"><span style="flex:1;color:var(--mut)">Quién puede entrar al sistema y qué puede hacer.</span><button class="btn lime" id="nu">${ic("plus")} Nuevo usuario</button></div>
    <div class="card" style="padding:0;margin-bottom:16px"><div class="tw"><table class="tbl"><thead><tr><th>Nombre</th><th>Usuario</th><th>Rol</th><th>Alcance</th><th>Estado</th><th></th></tr></thead><tbody>${lista.map(u => `<tr>
      <td><b>${esc(u.nombre)}</b>${u.cargo ? `<small style="display:block;color:var(--mut)">${esc(u.cargo)}</small>` : ""}</td><td>${esc(u.usuario)}</td><td><span class="badge b-blue">${ROLES[u.rol]}</span></td>
      <td>${esc(u.categoria || u.representante || "Toda la escuela")}</td><td>${u.activo ? `<span class="badge b-ok"><i class="dot"></i>Activo</span>` : `<span class="badge b-gray">Desactivado</span>`}${u.cambiar_clave ? `<small style="display:block;color:var(--mut)">Debe cambiar su clave</small>` : ""}</td>
      <td style="text-align:right;white-space:nowrap"><button class="btn ghost sm" data-k="${u.id}" data-n="${esc(u.nombre)}">${ic("key")} Clave</button> <button class="btn ghost sm" data-a="${u.id}" data-v="${u.activo ? 0 : 1}" data-n="${esc(u.nombre)}">${u.activo ? "Desactivar" : "Activar"}</button></td></tr>`).join("")}</tbody></table></div></div>
    <div class="card"><div class="card-h"><h2>Categorías</h2></div><div id="cats" style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px"></div>
    <form id="fcat" class="row" style="gap:10px"><input class="inp" name="nombre" placeholder="Nueva categoría (ej.: Sub-12)" maxlength="30" required style="max-width:300px"><button class="btn lime">Agregar</button></form></div>`;
  const pintar = () => {
    $("#cats").innerHTML = CATS.map(c => `<span class="badge b-gray" style="font-size:14px;padding:6px 8px 6px 14px">${esc(c.nombre)} <button class="x" data-c="${c.id}" title="Eliminar" aria-label="Eliminar ${esc(c.nombre)}" style="padding:2px">${ic("x")}</button></span>`).join("") || '<span class="cap" style="color:var(--mut)">Aún no hay categorías: agrega la primera.</span>';
    $$("[data-c]").forEach(b => b.onclick = async () => {
      if (await confirmar("Eliminar categoría", "Solo se puede eliminar si no tiene atletas, eventos, avisos ni usuarios.", "Eliminar", true)) {
        try { await api("categorias/" + b.dataset.c, "DELETE"); CATS = await api("categorias"); pintar(); toast("Categoría eliminada"); } catch (e) { toast(e.message, true); } } });
  };
  pintar();
  $("#fcat").onsubmit = async e => { e.preventDefault(); try { await api("categorias", "POST", {nombre: new FormData(e.target).get("nombre")}); CATS = await api("categorias"); e.target.reset(); pintar(); toast("Categoría agregada"); } catch (x) { toast(x.message, true); } };
  $("#nu").onclick = () => formUsuario(usuarios);
  $$("[data-a]").forEach(b => b.onclick = async () => {
    const act = b.dataset.v === "1";
    if (await confirmar(act ? "Activar usuario" : "Desactivar usuario", `¿${act ? "Activar" : "Desactivar"} a ${b.dataset.n}?${act ? "" : " No podrá iniciar sesión."}`, act ? "Activar" : "Desactivar", !act)) {
      try { await api(`usuarios/${b.dataset.a}/activo`, "PATCH", {activo: act}); toast("Usuario actualizado"); usuarios(); } catch (x) { toast(x.message, true); } } });
  $$("[data-k]").forEach(b => b.onclick = () => {
    const m = modal("Restablecer clave", `<form id="fk"><p style="margin-top:0">Nueva clave temporal para <b>${esc(b.dataset.n)}</b>. Deberá cambiarla al entrar.</p><div class="field"><label>Clave temporal (mínimo 8 caracteres, con letras y números)</label><input class="inp" type="text" name="clave" required minlength="8" autocomplete="off"></div><div class="err" id="err"></div><div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">Guardar</button></div></form>`);
    $("[data-c]", m.el).onclick = m.close;
    $("#fk", m.el).onsubmit = async e => { e.preventDefault(); try { await api(`usuarios/${b.dataset.k}/clave`, "PATCH", {clave: new FormData(e.target).get("clave")}); m.close(); toast("Clave actualizada"); usuarios(); } catch (x) { $("#err", m.el).textContent = x.message; } };
  });
}
function formUsuario(alGuardar) {
  const m = modal("Nuevo usuario", `<form id="fu"><div class="field"><label>Nombre completo</label><input class="inp" name="nombre" required maxlength="60"></div><div class="row2"><div class="field"><label>Usuario</label><input class="inp" name="usuario" required autocapitalize="none" maxlength="30" placeholder="ej.: arqueros"></div><div class="field"><label>Clave temporal</label><input class="inp" name="clave" required minlength="8" autocomplete="off" placeholder="8+ con letras y números"></div></div>
    <div class="row2"><div class="field"><label>Rol</label><select class="inp" name="rol" id="rl">${Object.entries(ROLES).map(([k, v]) => `<option value="${k}" ${k === "profesor" ? "selected" : ""}>${v}${k === "administrador" ? " (acceso total)" : ""}</option>`).join("")}</select></div><div class="field"><label>Cargo (se muestra en el menú)</label><input class="inp" name="cargo" maxlength="60" placeholder="ej.: Entrenador de arqueros"></div></div>
    <div class="field hide" id="fc"><label>Categoría asignada</label><select class="inp" name="categoria_id">${catOpts(true)}</select></div><div class="field hide" id="fd"><label>Cédula del representante (ya registrado con su atleta)</label><input class="inp" name="cedula" placeholder="V-12345678"></div>
    <p style="color:var(--mut);font-size:13px;margin:0 0 10px">La persona deberá cambiar esta clave la primera vez que entre.</p>
    <div class="err" id="err"></div><div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="btn ghost" data-c>Cancelar</button><button class="btn lime">Crear usuario</button></div></form>`);
  const ajustar = () => { const r = $("#rl", m.el).value; $("#fc", m.el).classList.toggle("hide", !["profesor", "delegado"].includes(r)); $("#fd", m.el).classList.toggle("hide", r !== "representante"); };
  $("#rl", m.el).onchange = ajustar; ajustar(); $("[data-c]", m.el).onclick = m.close;
  $("#fu", m.el).onsubmit = async e => { e.preventDefault(); try { await api("usuarios", "POST", Object.fromEntries(new FormData(e.target))); m.close(); toast("Usuario creado"); alGuardar(); } catch (x) { $("#err", m.el).textContent = x.message; } };
}
function claveModal(forzada = false) {
  const m = modal(forzada ? "Crea tu clave personal" : "Cambiar mi clave", `<form id="fk">${forzada ? '<p style="margin-top:0">Por seguridad, debes cambiar la clave temporal antes de usar el sistema.</p>' : ""}<div class="field"><label>Clave actual</label><input class="inp" type="password" name="actual" required autocomplete="current-password"></div><div class="field"><label>Nueva clave (mínimo 8 caracteres, con letras y números)</label><input class="inp" type="password" name="nueva" required minlength="8" autocomplete="new-password"></div><div class="err" id="err"></div><div style="display:flex;gap:10px;justify-content:flex-end">${forzada ? "" : '<button type="button" class="btn ghost" data-c>Cancelar</button>'}<button class="btn lime">Cambiar clave</button></div></form>`, {closable: !forzada});
  if (!forzada) $("[data-c]", m.el).onclick = m.close;
  $("#fk", m.el).onsubmit = async e => { e.preventDefault(); try { await api("clave", "POST", Object.fromEntries(new FormData(e.target))); U.cambiar_clave = false; m.close(); toast("Clave actualizada"); if (forzada) await arrancar(); } catch (x) { $("#err", m.el).textContent = x.message; } };
}

/* ============ AUDITORÍA ============ */
async function auditoria() {
  const d = await api("auditoria?limite=200");
  $("#page").innerHTML = `<div class="tools"><span style="flex:1;color:var(--mut)">Últimos 200 eventos de seguridad y cambios importantes.</span><button class="btn ghost" id="ea">${ic("download")} CSV</button></div>
    <div class="card" style="padding:0"><div class="tw"><table class="tbl"><thead><tr><th>Fecha</th><th>Usuario</th><th>Acción</th><th>Detalle</th><th>IP</th></tr></thead><tbody>${d.map(x => `<tr><td style="white-space:nowrap">${esc(fechasTxt(x.momento))}</td><td>${esc(x.usuario || "—")}</td><td><span class="badge ${/fallido|bloqueado|baja|desactiv|elimin/.test(x.accion) ? "b-bad" : "b-gray"}">${esc(x.accion)}</span></td><td>${esc(x.detalle || "")}</td><td>${esc(x.ip || "")}</td></tr>`).join("") || '<tr><td colspan="5">Sin registros</td></tr>'}</tbody></table></div></div>`;
  $("#ea").onclick = () => csv("auditoria.csv", [["Fecha", "Usuario", "Acción", "Detalle", "IP"], ...d.map(x => [x.momento, x.usuario, x.accion, x.detalle, x.ip])]);
}

/* ============ PWA (instalación y modo sin conexión) ============ */
let evInstalar = null;
const esiOS = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const enApp = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
function initPWA() {
  const b = $("#ins"); if (!b || enApp()) return;
  if (evInstalar) { b.classList.remove("hide"); b.onclick = async () => { evInstalar.prompt(); await evInstalar.userChoice; evInstalar = null; b.classList.add("hide"); }; }
  else if (esiOS) { b.classList.remove("hide"); b.onclick = () => modal("Instalar en iPhone o iPad", `<ol style="line-height:1.8;padding-left:20px;margin:0"><li>Abre esta página en <b>Safari</b>.</li><li>Toca el botón <b>Compartir</b>.</li><li>Elige <b>Agregar a pantalla de inicio</b>.</li></ol>`); }
}
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); evInstalar = e; initPWA(); });
window.addEventListener("appinstalled", () => { evInstalar = null; $("#ins")?.classList.add("hide"); toast("App instalada"); });
function avisoRed(sin) {
  let b = $(".offline");
  if (sin && !b) { b = document.createElement("div"); b.className = "offline"; b.textContent = "Sin conexión: no se guardarán cambios hasta que vuelva internet"; document.body.appendChild(b); document.body.classList.add("offline-on"); }
  if (!sin && b) { b.remove(); document.body.classList.remove("offline-on"); }
}
window.addEventListener("offline", () => avisoRed(true)); window.addEventListener("online", () => avisoRed(false));
if (!navigator.onLine) avisoRed(true);
if ("serviceWorker" in navigator) window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));

/* ============ INICIO DE LA APP ============ */
fetch("/api/config").then(r => r.json()).then(c => { DEMO = !!c.demo; }).catch(() => {})
  .then(() => api("me")).then(u => { U = u; if (u) CSRF = u.csrf; return u ? arrancar() : loginView(); })
  .catch(e => { loginView(); if (e.message === SIN_SERVIDOR) $("#err").textContent = e.message; });
