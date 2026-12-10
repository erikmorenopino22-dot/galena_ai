"use strict";
/* Galena: interfaz web que usa la API del backend. */

/* ---------- utilidades ---------- */
const $ = s => document.querySelector(s);
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) { if (c == null || c === false) continue; e.append(c instanceof Node ? c : document.createTextNode(String(c))); }
  return e;
}
/* ---------- identidad: la cruz de LED de las farmacias ---------- */
const CRUZ = ["..XXX..", "..XXX..", "XXXXXXX", "XXXXXXX", "XXXXXXX", "..XXX..", "..XXX.."];
function llenarCruz(cont, encender) {
  cont.innerHTML = "";
  CRUZ.forEach((fila, y) => [...fila].forEach((c, x) => {
    const i = document.createElement("i");
    if (c === "X") { i.className = "on"; i.style.setProperty("--d", Math.abs(x - 3) + Math.abs(y - 3)); }
    cont.append(i);
  }));
  if (encender) cont.classList.add("encender");
  return cont;
}
llenarCruz($("#cruzCab"));
// Pictogramas de las cajas de actividad (dibujos propios, sin logotipos de marcas).
const ICONOS = {
  cuenta: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="2" width="12" height="20" rx="2.5"/><circle cx="12" cy="9" r="2.5"/><path d="M8.5 15.5c1-1.6 2.2-2.3 3.5-2.3s2.5.7 3.5 2.3"/><path d="M11 19h2"/></svg>',
  entrega: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 15l5-5 4 4 3-3 6 6"/><circle cx="16" cy="8" r="1.5"/></svg>',
  comunidad: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H9l-4 3v-3H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/><path d="M19 9h1a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-1v3l-3-3h-4"/></svg>',
  mejora: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11h16a8 8 0 0 1-16 0z"/><path d="M8 21h8"/><path d="M14 11l5-8"/></svg>',
};
function icono(nombre) { const s = el("span", { "aria-hidden": "true" }); s.innerHTML = ICONOS[nombre]; return s.firstChild; }
// Una actividad como una caja de medicamento: franja con pictograma y tipo, y el cuerpo.
function cajaActividad(c, ...contenido) {
  const tipo = c.mejoraDe ? "mejora" : (c.tipo || "entrega");
  const etiqueta = { cuenta: "Tu cuenta real de Instagram", entrega: "Trabajo escrito", mejora: "Actividad de mejora", comunidad: "Galena hace de tus seguidores" }[tipo];
  return el("article", { class: "caso tipo-" + tipo },
    el("div", { class: "franja" }, icono(tipo), etiqueta),
    el("div", { class: "cuerpo" }, el("h3", {}, c.titulo), ...contenido));
}

const fecha = t => t ? new Date(t).toLocaleString("es-ES", { dateStyle: "short", timeStyle: "short" }) : "";
const fmt = n => n == null ? "–" : (Math.round(n * 100) / 100).toString().replace(".", ",");
const NIVEL = { logrado: "Sí", parcial: "En parte", no_logrado: "No", pendiente: "Lo valora la profesora", revisado: "" };
const ESTADO = { en_curso: "En curso", entregada: "Pendiente de revisar", revisada: "Revisada" };
function aviso(msg, tipo) {
  const box = $("#avisoGlobal"); box.innerHTML = "";
  if (msg) box.append(el("div", { class: "aviso" + (tipo === "error" ? " error" : "") }, msg));
}
const guardar = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
const leerLS = k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (_) { return null; } };

/* ---------- API ---------- */
const S = { token: leerLS("galena-token"), rol: null, nombre: "", grupo: null, tab: null,
            casos: [], sesion: null, ocupado: false, esperando: null, detalle: null, editando: null, grupos: [], filtro: "entregada", filtroGrupo: "" };

async function api(metodo, ruta, cuerpo) {
  const r = await fetch("/api" + ruta, {
    method: metodo,
    headers: { "Content-Type": "application/json", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) },
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  }).catch(() => { throw new Error("No hay conexión con el servidor. Comprueba tu conexión a internet."); });
  let datos = null;
  try { datos = await r.json(); } catch (_) {}
  if (r.status === 401 && S.token) { salir(); throw new Error((datos && datos.detail) || "La sesión ha caducado. Vuelve a entrar."); }
  if (!r.ok) {
    let d = datos && datos.detail;
    if (Array.isArray(d)) d = "Revisa los datos: hay algún campo incompleto o con un formato no válido.";
    throw new Error(d || "Ha ocurrido un error. Inténtalo de nuevo.");
  }
  return datos;
}

/* ---------- preferencias de lectura (solo en este navegador) ---------- */
let prefs = { size: "normal", font: "atk", idioma: "es", espacio: false, voz: false, ...(leerLS("galena-prefs") || leerLS("mostrador-prefs") || {}) };
function aplicarPrefs() {
  const h = document.documentElement;
  h.dataset.size = prefs.size; h.dataset.font = prefs.font; h.dataset.espacio = prefs.espacio ? "si" : "no";
  document.querySelectorAll('input[name="size"]').forEach(i => i.checked = i.value === prefs.size);
  document.querySelectorAll('input[name="font"]').forEach(i => i.checked = i.value === prefs.font);
  document.querySelectorAll('input[name="idioma"]').forEach(i => i.checked = i.value === prefs.idioma);
  $("#optEspacio").checked = prefs.espacio; $("#optVoz").checked = prefs.voz;
}
$("#ajustes").addEventListener("change", e => {
  const t = e.target;
  if (t.name === "size") prefs.size = t.value;
  if (t.name === "font") prefs.font = t.value;
  if (t.name === "idioma") prefs.idioma = t.value;
  if (t.id === "optEspacio") prefs.espacio = t.checked;
  if (t.id === "optVoz") { prefs.voz = t.checked; if (!t.checked) try { speechSynthesis.cancel(); } catch (_) {} }
  guardar("galena-prefs", prefs); aplicarPrefs();
});
$("#btnAjustes").addEventListener("click", () => {
  const p = $("#ajustes"); p.hidden = !p.hidden; $("#btnAjustes").setAttribute("aria-expanded", String(!p.hidden));
});
const hayVoz = "speechSynthesis" in window;
if (!hayVoz) $("#lblVoz").hidden = true;
function leer(texto) {
  if (!hayVoz) return;
  try { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(texto); u.lang = prefs.idioma === "va" ? "ca-ES" : "es-ES"; u.rate = 0.95; speechSynthesis.speak(u); } catch (_) {}
}
const Reconocimiento = window.SpeechRecognition || window.webkitSpeechRecognition;
aplicarPrefs();

/* ---------- sesión de usuario ---------- */
function salir() {
  S.token = null; S.rol = null; guardar("galena-token", null);
  S.sesion = null; S.detalle = null; S.editando = null;
  pintarCabecera(); render();
}
$("#btnSalir").addEventListener("click", salir);

function pintarCabecera() {
  $("#quien").textContent = S.rol ? (S.rol === "profe" ? S.nombre : `${S.nombre}${S.grupo ? " (" + S.grupo + ")" : ""}`) : "";
  $("#btnSalir").hidden = !S.rol;
  const nav = $("#tabs"); nav.innerHTML = ""; nav.hidden = !S.rol;
  if (!S.rol) return;
  const tabs = S.rol === "profe"
    ? [["grupos", "Grupos"], ["casos", "Actividades y rúbricas"], ["entregas", "Revisar entregas"]]
    : [["practicar", "Actividades"], ["mis", "Mis entregas"]];
  if (!S.tab || !tabs.some(t => t[0] === S.tab)) S.tab = tabs[0][0];
  for (const [id, txt] of tabs) nav.append(el("button", { role: "tab", "aria-selected": String(id === S.tab), onclick: () => irA(id) }, txt));
}
function irA(tab) { S.tab = tab; S.detalle = null; S.editando = null; aviso(""); pintarCabecera(); cargarTab(); }

async function cargarTab() {
  render();
  try {
    if (S.tab === "practicar" || S.tab === "casos") S.casos = await api("GET", "/casos");
    if (S.tab === "mis" || S.tab === "practicar") S.mis = await api("GET", "/sesiones");
    if (S.tab === "grupos" || S.tab === "entregas") S.grupos = await api("GET", "/grupos");
    if (S.tab === "grupos") { S.estado = await api("GET", "/estado"); S.profesores = await api("GET", "/profesores"); S.instagram = await api("GET", "/instagram"); }
    if (S.tab === "entregas") await cargarEntregas();
  } catch (e) { aviso(e.message, "error"); }
  render();
}
async function cargarEntregas() {
  const q = new URLSearchParams();
  if (S.filtro !== "todas") q.set("estado", S.filtro);
  if (S.filtroGrupo) q.set("grupo_id", S.filtroGrupo);
  S.entregas = await api("GET", "/entregas?" + q);
}

function render() {
  const v = $("#vista"); v.innerHTML = "";
  if (S.configurar) { v.append(vistaConfiguracion()); return; }
  if (!S.rol) { v.append(vistaLogin()); return; }
  const vistas = {
    practicar: () => S.sesion ? vistaChat() : vistaListaCasos(),
    mis: () => S.detalle ? vistaDetalle(S.detalle, false) : vistaMis(),
    grupos: vistaGrupos,
    casos: () => S.editando ? editorCaso(S.editando) : vistaCasos(),
    entregas: () => S.detalle ? vistaDetalle(S.detalle, true) : vistaEntregas(),
  };
  v.append(vistas[S.tab]());
}

/* ---------- acceso ---------- */
let modoLogin = "alumno";
function vistaLogin() {
  const f = el("section", { class: "login" });
  const sel = el("div", { class: "seg", role: "radiogroup", "aria-label": "Tipo de acceso" },
    [["alumno", "Soy alumno/a"], ["profe", "Soy profesor/a"]].map(([v, t]) =>
      el("label", {}, el("input", { type: "radio", name: "modo", value: v, checked: modoLogin === v, onchange: () => { modoLogin = v; render(); } }), " " + t)));
  f.append(el("div", { class: "portada" }, llenarCruz(el("span", { class: "led grande", "aria-hidden": "true" }), !vistaLogin.vista),
    el("h2", {}, "Galena"),
    el("p", {}, "La IA del ciclo de Técnico en Farmacia y Parafarmacia. Valora tu Instagram, te explica por qué y te propone cómo mejorarlo.")));
  vistaLogin.vista = true;
  const caja = el("div", { class: "caja" }, el("h2", { class: "seccion", style: "margin:0" }, "Entrar"), sel);
  const estado = el("p", { role: "status" });
  const campo = (id, label, attrs, ayuda) => el("div", { class: "campo" }, el("label", { for: id }, label, ayuda ? el("span", { class: "ayuda" }, ayuda) : null), el("input", { id, ...attrs }));
  if (modoLogin === "alumno") {
    caja.append(
      campo("lCodigo", "Código del grupo", { type: "text", autocomplete: "off", autocapitalize: "characters", required: true }, "Te lo da tu profesora. Son 6 letras y números."),
      campo("lAlias", "Tu nombre en la aplicación", { type: "text", autocomplete: "nickname", maxlength: "40", required: true }, "Usa el que te indique tu profesora, por ejemplo tu nombre y la inicial del apellido."),
      campo("lPin", "PIN", { type: "password", inputmode: "numeric", pattern: "[0-9]*", maxlength: "8", autocomplete: "current-password", required: true }, "De 4 a 8 números. La primera vez que entras, el PIN que escribas será el tuyo."));
  } else {
    caja.append(
      campo("lEmail", "Usuario", { type: "text", autocomplete: "username", autocapitalize: "none", spellcheck: "false", required: true }),
      campo("lPass", "Contraseña", { type: "password", autocomplete: "current-password", required: true }));
  }
  const btn = el("button", { class: "btn primary", onclick: async () => {
    btn.disabled = true; estado.textContent = "Entrando…";
    try {
      const r = modoLogin === "alumno"
        ? await api("POST", "/alumno/entrar", { codigo: $("#lCodigo").value.trim(), alias: $("#lAlias").value.trim(), pin: $("#lPin").value.trim() })
        : await api("POST", "/profe/login", { email: $("#lEmail").value.trim(), password: $("#lPass").value });
      S.token = r.token; S.rol = r.rol; S.nombre = r.nombre; S.grupo = r.grupo; guardar("galena-token", r.token);
      S.tab = null; pintarCabecera(); cargarTab();
    } catch (e) { estado.textContent = e.message; btn.disabled = false; }
  } }, "Entrar");
  caja.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.tagName === "INPUT") btn.click(); });
  caja.append(btn, estado);
  f.append(caja);
  return f;
}

/* ---------- alumnado: actividades y entrega ---------- */
function primerParrafo(t) { return (t || "").split(/\n\s*\n/)[0]; }
function vistaListaCasos() {
  const f = document.createDocumentFragment();
  const propuestas = (S.mis || []).filter(s => s.es_mejora && s.estado === "en_curso");
  if (propuestas.length) f.append(el("section", { class: "mejoras", style: "margin:0 0 1.2rem" },
    el("h2", { class: "seccion", style: "margin:0 0 .3rem" }, "Actividades de mejora que te propone Galena"),
    el("p", {}, "Galena las ha elegido al valorar tu trabajo, para practicar lo que todavía no has conseguido."),
    propuestas.map(s => el("div", { class: "mejora-item" },
      el("div", {}, el("strong", {}, s.caso_titulo), el("p", {}, `Después de «${s.origen_titulo}»`)),
      el("button", { class: "btn primary small", onclick: () => abrirSesion(s.id, false) }, "Hacerla")))));
  f.append(el("h2", { class: "seccion" }, "Actividades"));
  if (!S.casos.length) { f.append(el("div", { class: "vacio" }, "Tu profesora todavía no ha publicado actividades.")); return f; }
  const enCurso = {}, hechas = {};
  for (const s of S.mis || []) { if (s.es_mejora) continue; if (s.estado === "en_curso") enCurso[s.caso_id] = s.id; else hechas[s.caso_id] = true; }
  const g = el("div", { class: "casos" });
  const orden = c => ({ cuenta: 0, comunidad: 1 }[c.tipo] ?? 2);
  for (const c of [...S.casos].sort((x, y) => orden(x) - orden(y))) g.append(cajaActividad(c, el("p", {}, primerParrafo(c.instrucciones)),
    c.rubrica.length ? el("p", { class: "ficha" }, `Se valora con ${c.rubrica.length} criterios.`) : null,
    el("div", { class: "fila-acciones" },
      enCurso[c.id]
        ? el("button", { class: "btn primary", onclick: () => abrirSesion(enCurso[c.id], false) }, "Continuar")
        : el("button", { class: "btn primary", onclick: () => empezar(c.id) }, hechas[c.id] ? "Hacerla otra vez" : "Empezar"),
      hechas[c.id] ? el("span", { class: "nota-ia", style: "margin:0" }, "Ya la has entregado") : null)));
  f.append(g);
  return f;
}
async function empezar(casoId) {
  try { S.sesion = await api("POST", "/sesiones", { caso_id: casoId, idioma: prefs.idioma }); render(); }
  catch (e) { aviso(e.message, "error"); }
}

let temporizador = null, sucio = false;
function pintarProgreso() {
  const b = $("#barraProgreso"); if (!b || !S.progreso) return;
  const p = Math.max(1, Math.min(100, Math.round(S.progreso.porcentaje)));
  b.setAttribute("aria-valuenow", String(p));
  b.querySelector("i").style.width = p + "%";
  const x = $("#progresoTexto"); if (x) x.textContent = `${p} % · ${S.progreso.texto || "Empezando…"}`;
}
function lineaEstado(t) { const l = $("#estadoLinea"); if (l) l.textContent = t; }
async function guardarBorrador() {
  clearTimeout(temporizador); temporizador = null;
  const s = S.sesion; if (!s || s.estado !== "en_curso" || !sucio) return true;
  sucio = false;
  try {
    await api("PUT", `/sesiones/${s.id}/entrega`, { textos: s.campos.map(c => c.texto) });
    lineaEstado("Guardado a las " + new Date().toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" }) + ".");
    return true;
  } catch (e) { sucio = true; lineaEstado(""); aviso(e.message, "error"); return false; }
}
function programarGuardado() { sucio = true; clearTimeout(temporizador); lineaEstado("Cambios sin guardar…"); temporizador = setTimeout(guardarBorrador, 2500); }

async function accionIA(tipo) {
  const s = S.sesion; if (!s || S.ocupado) return;
  const linea = msg => { const l = $("#estadoLinea"); if (l) { l.textContent = msg; l.classList.add("error"); } };
  if (!s.campos.some(c => c.texto.trim())) {
    const msg = s.tipo === "cuenta" ? "Pega primero el enlace de tu cuenta de Instagram." : s.tipo === "comunidad" ? "Pega primero el enlace de tu publicación." : "Escribe algo en algún apartado antes de entregar.";
    aviso(msg, "error"); linea(msg); return;
  }
  if (!(await guardarBorrador())) return;
  S.ocupado = true; S.tipoEspera = tipo; S.progreso = { porcentaje: 1, texto: "" }; aviso(""); render();
  // Mientras la petición larga sigue en marcha, se pregunta cada segundo cómo va para pintar la barra.
  let vigilando = true;
  (async () => {
    while (vigilando) {
      await new Promise(r => setTimeout(r, 1000));
      if (!vigilando) break;
      try {
        const p = await fetch(`/api/sesiones/${s.id}/progreso`, { headers: { Authorization: "Bearer " + S.token } }).then(r => r.ok ? r.json() : null);
        if (vigilando && p && p.activo) { S.progreso = p; pintarProgreso(); }
      } catch (_) { /* un fallo suelto de red no debe romper la espera */ }
    }
  })();
  try {
    S.sesion = await api("POST", `/sesiones/${s.id}/${tipo}`);
    vigilando = false;
    S.ocupado = false; render();
    if (tipo === "publicar") $(".titulo-com")?.scrollIntoView({ behavior: "smooth" });
    else window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (e) {
    vigilando = false;
    S.ocupado = false; render(); aviso(e.message, "error");
    linea(e.message);  // el aviso de arriba puede quedar fuera de la vista: se repite junto a los botones
  }
}

function bloqueRubrica(s, abierta) {
  if (!s.rubrica.length) return null;
  return el("details", { class: "rubrica-alumno", open: abierta || null }, el("summary", {}, "Qué se valora en esta actividad"),
    el("ul", {}, s.rubrica.map(r => el("li", {}, `${r.texto} (${fmt(r.puntos)} p.)`))));
}

function campoEnlace(s, ayuda, ejemplo) {
  const c = s.campos[0];
  const inp = el("input", { type: "url", id: "ap_0", class: "num", style: "width:100%", placeholder: ejemplo, autocomplete: "off", disabled: S.ocupado });
  inp.value = c.texto;
  inp.addEventListener("input", () => { c.texto = inp.value; programarGuardado(); });
  inp.addEventListener("keydown", ev => { if (ev.key === "Enter") ev.preventDefault(); });
  return el("div", { class: "campo" }, el("label", { for: "ap_0" }, c.apartado, el("span", { class: "ayuda" }, ayuda)), inp);
}
function vistaChat() {
  const s = S.sesion, terminado = s.estado !== "en_curso";
  const esc = el("section", { class: "escena" });
  esc.append(el("div", { class: "escena-cab" },
    el("div", {}, s.modulo ? el("span", { class: "modulo" }, s.modulo) : null, el("h2", {}, s.caso_titulo),
      s.instrucciones ? el("p", { class: "lectura" }, s.instrucciones) : null),
    el("div", { class: "acciones" },
      el("button", { class: "btn quiet", disabled: S.ocupado, onclick: async () => { await guardarBorrador(); S.sesion = null; cargarTab(); } },
        terminado ? "Volver a las actividades" : "Volver (se guarda)"))));
  const motivo = bloqueMotivo(s);
  if (terminado) {
    if (motivo) esc.append(motivo);
    if (s.tipo !== "cuenta") esc.append(bloqueLectura(s));  // de la cuenta no se muestra lo que ha leído Galena
    esc.append(bloqueResultado(s));
    return esc;
  }
  if (motivo) esc.append(motivo);
  esc.append(bloqueRubrica(s, s.tipo !== "cuenta") || el("span"));
  const cuerpo = el("div", { class: "entrega" });
  let confirmar = false;
  const faltan = s.tipo === "comunidad" && s.hilo ? s.hilo.comentarios.filter(c => !c.respuestas.some(r => r.de === "farmacia")).length : 0;
  const btnEntregar = el("button", { class: "btn primary", disabled: S.ocupado || faltan > 0, onclick: () => {
    if (!confirmar) { confirmar = true; btnEntregar.textContent = "Pulsa otra vez para entregar (ya no podrás cambiarlo)"; return; }
    accionIA("terminar");
  } }, "Entregar");
  let principal = btnEntregar;
  if (s.tipo === "cuenta") {
    cuerpo.append(campoEnlace(s, "Abre tu perfil en Instagram, pulsa «Compartir perfil» > «Copiar enlace» y pégalo aquí.", "https://www.instagram.com/tu_farmacia/"));
    principal = el("button", { class: "btn primary", disabled: S.ocupado, onclick: () => accionIA("terminar") }, "Evaluar mi cuenta");
  } else if (s.tipo === "comunidad" && !s.hilo) {
    cuerpo.append(campoEnlace(s, "Abre la publicación en Instagram, pulsa los tres puntos (…) > «Copiar enlace» y pégalo aquí.", "https://www.instagram.com/p/…/"));
    principal = el("button", { class: "btn primary", disabled: S.ocupado, onclick: () => accionIA("publicar") }, "Leer publicación");
  } else if (s.tipo === "comunidad") {
    cuerpo.append(vistaPublicacion(s.hilo.publicacion, s.campos[0].texto),
      el("h3", { class: "titulo-com" }, "Comentario de un seguidor"),
      el("p", { class: "nota-ia" }, "El seguidor es de Galena, pero responde de verdad a lo que le digas. Contéstale como lo haría la farmacia."),
      listaComentarios(s, true));
  }
  // Apartados de texto: todos en una entrega escrita; en la cuenta, el de las estadísticas (el primero es el enlace).
  if (s.tipo === "entrega" || s.tipo === "cuenta") s.campos.forEach((c, i) => {
    if (s.tipo === "cuenta" && i === 0) return;
    const id = "ap_" + i;
    const contador = el("span", { class: "contador", "aria-live": "off" });
    const ta = el("textarea", { id, maxlength: "3000", rows: c.texto.length > 200 ? "6" : "3", disabled: S.ocupado });
    ta.value = c.texto;
    const contar = () => { contador.textContent = `${ta.value.length} / 3000`; };
    ta.addEventListener("input", () => { c.texto = ta.value; contar(); programarGuardado(); });
    contar();
    cuerpo.append(el("div", { class: "campo" }, el("label", { for: id }, c.apartado), ta,
      el("div", { class: "fila-acciones", style: "justify-content:space-between" }, contador,
        Reconocimiento ? el("button", { class: "btn small quiet", disabled: S.ocupado, onclick: () => dictar(ta), "aria-label": "Dictar: " + c.apartado }, "🎤 Dictar") : null)));
  });
  esc.append(cuerpo);
  esc.append(el("div", { class: "entrada" },
    el("div", { class: "botones" },
      s.tipo === "entrega" ? el("button", { class: "btn quiet", disabled: S.ocupado, onclick: () => { sucio = true; guardarBorrador(); } }, "Guardar borrador") : null,
      principal)));
  esc.append(el("div", { class: "estado-linea", id: "estadoLinea", role: "status" },
    S.ocupado ? ({ publicar: "Galena está leyendo tu publicación y un seguidor está escribiendo un comentario… puede tardar un minuto.",
                   responder: `@${S.escribiendo} está escribiendo…`,
                   terminar: s.tipo === "cuenta" ? "Galena está leyendo tu cuenta, mirando sus imágenes y puntuándola… puede tardar 2 o 3 minutos."
                     : "Galena está valorando tu trabajo… puede tardar hasta un minuto." }[S.tipoEspera] || "Un momento…")
      : faltan ? "Responde al seguidor para poder entregar."
      : s.tipo === "comunidad" && s.hilo ? "Cuando hayas resuelto sus dudas, entrega y Galena valorará tus respuestas."
      : s.tipo === "cuenta" ? "Galena leerá tu cuenta tal como está ahora. Puedes volver a evaluarla cuando la mejores."
      : "Se guarda solo mientras escribes. Puedes volver otro día y seguir."));
  if (S.ocupado && (S.tipoEspera === "terminar" || S.tipoEspera === "publicar")) {
    const p = Math.max(1, Math.round((S.progreso || {}).porcentaje || 1));
    esc.append(el("div", { class: "progreso" },
      el("div", { class: "barra-progreso", id: "barraProgreso", role: "progressbar", "aria-label": "Progreso de la evaluación",
                  "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(p) }, el("i", { style: `width:${p}%` })),
      el("p", { class: "progreso-texto", id: "progresoTexto", "aria-live": "off" }, `${p} % · ${(S.progreso || {}).texto || "Empezando…"}`)));
  }
  return esc;
}
function dictar(ta) {
  try {
    const r = new Reconocimiento(); r.lang = prefs.idioma === "va" ? "ca-ES" : "es-ES";
    lineaEstado("Escuchando… habla ahora.");
    r.onresult = e => { ta.value = (ta.value ? ta.value + " " : "") + e.results[0][0].transcript; ta.dispatchEvent(new Event("input")); ta.focus(); };
    r.onerror = () => lineaEstado("No se puede usar el micrófono. Escribe tu respuesta.");
    r.onend = () => { const l = $("#estadoLinea"); if (l && l.textContent.startsWith("Escuchando")) l.textContent = ""; };
    r.start();
  } catch (_) { aviso("El dictado por voz no funciona en este navegador."); }
}
function numero(v) { return v == null ? "–" : Number(v).toLocaleString("es-ES"); }
function bloqueCuenta(leida, abierto) {
  const d = leida.datos;
  const tipos = {}; d.publicaciones.forEach(p => { tipos[p.tipo] = (tipos[p.tipo] || 0) + 1; });
  return el("details", { class: "caja cuenta-leida", open: abierto || null },
    el("summary", {}, `Lo que Galena ha leído de @${d.usuario} (${fecha(d.leida)})`),
    el("dl", {},
      el("dt", {}, "Nombre"), el("dd", {}, d.nombre || "(no disponible)"),
      el("dt", {}, "Biografía"), el("dd", { class: "lectura" }, d.biografia || "(vacía)"),
      el("dt", {}, "Enlace"), el("dd", {}, d.web || "(ninguno)"),
      d.categoria ? el("dt", {}, "Categoría") : null, d.categoria ? el("dd", {}, d.categoria) : null,
      el("dt", {}, "Seguidores"), el("dd", {}, `${numero(d.seguidores)} · siguiendo a ${numero(d.seguidos)} · ${numero(d.publicaciones_total)} publicaciones`),
      el("dt", {}, `Últimas ${d.publicaciones.length} publicaciones`), el("dd", {}, Object.entries(tipos).map(([k, v]) => `${v} ${k}`).join(", ") || "ninguna")),
    d.publicaciones.length ? el("ol", { class: "pubs" }, d.publicaciones.map(p => el("li", {},
      el("strong", {}, `${p.tipo}, ${p.fecha}`), ` · ${numero(p.me_gusta)} me gusta · ${numero(p.comentarios)} comentarios`,
      el("div", { class: "lectura anterior" }, p.texto ? (p.texto.length > 280 ? p.texto.slice(0, 280) + "…" : p.texto) : "(sin texto)"),
      p.imagen ? el("div", { class: "imagen-vista" }, el("strong", {}, "Lo que ha visto Galena en la imagen: "), p.imagen) : null))) : null,
    el("p", { class: "nota-ia" }, d.metodo === "navegador"
      ? (d.publicaciones.some(p => p.imagen) ? "Galena ha mirado las imágenes de las publicaciones más recientes (de los vídeos, solo la portada)." : "Galena mira las imágenes de las publicaciones más recientes al entregar.")
      : "Galena no ve las fotos ni los vídeos: valora estos datos."));
}
function bloqueLectura(s, alias) {
  if (!s.campos.length) {  // práctica antigua del simulador de mostrador
    const log = el("div", { class: "log", "aria-label": "Conversación" });
    s.mensajes.forEach(m => log.append(el("div", { class: "msg " + m.r }, el("span", { class: "quien" }, m.r === "cliente" ? "Cliente" : (alias || "Tú")), el("span", { class: "cuerpo" }, m.t))));
    return log;
  }
  if (s.tipo === "comunidad") return el("div", { class: "entrega" },
    s.hilo?.publicacion ? vistaPublicacion(s.hilo.publicacion, s.campos[0]?.texto) : vistaPost(s.campos[0]?.texto || "", !!s.hilo),
    s.hilo ? listaComentarios(s, false, alias) : el("p", { class: "vacio-apartado" }, "No llegó a leer la publicación."));
  if (s.tipo === "cuenta") return el("div", { class: "entrega" },
    el("div", { class: "apartado-lectura" }, el("h4", {}, "Cuenta entregada"), el("p", { class: "lectura" }, s.campos[0]?.texto || "(sin enlace)")),
    s.cuenta ? bloqueCuenta(s.cuenta, false) : null);
  return el("div", { class: "entrega" },
    s.campos.map(c => el("div", { class: "apartado-lectura" }, el("h4", {}, c.apartado),
      c.texto ? el("p", { class: "lectura" }, c.texto) : el("p", { class: "vacio-apartado" }, "(en blanco)"))));
}

/* ---------- actividad de comunidad: Galena hace de seguidores ---------- */
const TIPO_COMENTARIO = { pregunta: "Pregunta", salud: "Consulta de salud", queja: "Queja", bulo: "Bulo", elogio: "Comentario", dudas: "Dudas" };
function avatar(nombre, farmacia) {
  if (farmacia) return llenarCruz(el("span", { class: "led avatar", "aria-hidden": "true" }));
  return el("span", { class: "avatar", "aria-hidden": "true", style: `--h:${[...nombre].reduce((a, c) => a + c.charCodeAt(0), 0) % 360}` }, nombre[0].toUpperCase());
}
function vistaPost(texto, publicada) {
  return el("article", { class: "post" },
    el("div", { class: "post-cab" }, avatar("", true), el("strong", {}, "tu_farmacia"), el("span", {}, publicada ? "Publicada" : "Borrador")),
    el("p", { class: "lectura" }, texto || "(sin texto)"));
}
function vistaPublicacion(pub, enlace) {
  return el("article", { class: "post" },
    el("div", { class: "post-cab" }, avatar("", true), el("strong", {}, pub.usuario ? "@" + pub.usuario : "tu_farmacia"),
      el("span", {}, `${pub.tipo || ""}${pub.fecha ? " · " + pub.fecha.split("-").reverse().join("/") : ""}`)),
    el("p", { class: "lectura" }, pub.texto || "(sin texto)"),
    enlace ? el("a", { href: enlace, target: "_blank", rel: "noopener", class: "ver-ig" }, "Ver la publicación en Instagram") : null);
}
function listaComentarios(s, editable, alias) {
  const lista = el("ol", { class: "comentarios", "aria-label": "Comentarios de los seguidores" });
  s.hilo.comentarios.forEach((c, i) => {
    const hilo = el("ol", { class: "respuestas" }, c.respuestas.map(r => r.de === "farmacia"
      ? el("li", { class: "resp farmacia" }, avatar("", true), el("div", {}, el("strong", {}, alias ? `tu_farmacia (${alias})` : "tu_farmacia (tú)"), el("p", {}, r.t)))
      : el("li", { class: "resp" }, avatar(c.usuario), el("div", {}, el("strong", {}, "@" + c.usuario), el("p", {}, r.t)))));
    const pie = c.cerrado
      ? el("p", { class: "fin-hilo " + (c.resuelto ? "ok" : "") }, c.resuelto ? `@${c.usuario} se ha quedado satisfecho.` : `@${c.usuario} ha dejado de contestar.`)
      : null;
    let caja = null;
    if (editable && !c.cerrado) {
      const id = "resp_" + i;
      const ta = el("textarea", { id, rows: "2", maxlength: "1000", disabled: S.ocupado, placeholder: `Responde a @${c.usuario} como la farmacia` });
      ta.value = (S.borradores || {})[s.id + "_" + i] || "";
      ta.addEventListener("input", () => { (S.borradores ||= {})[s.id + "_" + i] = ta.value; });
      caja = el("div", { class: "responder" }, el("label", { for: id, class: "sr" }, `Tu respuesta a @${c.usuario}`), ta,
        el("div", { class: "fila-acciones" },
          el("button", { class: "btn primary small", disabled: S.ocupado, onclick: () => responderComentario(i, ta.value) }, "Responder"),
          Reconocimiento ? el("button", { class: "btn small quiet", disabled: S.ocupado, onclick: () => dictar(ta) }, "🎤 Dictar") : null));
    }
    lista.append(el("li", { class: "comentario" + (c.cerrado ? " cerrado" : "") },
      el("div", { class: "resp" }, avatar(c.usuario),
        el("div", {}, el("strong", {}, "@" + c.usuario), alias ? el("span", { class: "tipo-com" }, TIPO_COMENTARIO[c.tipo] || "") : null,
          el("p", {}, c.texto))),
      c.respuestas.length ? hilo : null, pie, caja));
  });
  return lista;
}
async function responderComentario(i, texto) {
  const s = S.sesion; if (!s || S.ocupado) return;
  if (!texto.trim()) { aviso("Escribe tu respuesta antes de enviarla.", "error"); return; }
  S.ocupado = true; S.tipoEspera = "responder"; S.escribiendo = s.hilo.comentarios[i].usuario; aviso(""); render();
  try {
    S.sesion = await api("POST", `/sesiones/${s.id}/responder`, { comentario: i, texto });
    if (S.borradores) delete S.borradores[s.id + "_" + i];
    S.ocupado = false; render();
    const ult = S.sesion.hilo.comentarios[i].respuestas.at(-1);
    if (prefs.voz && ult?.de === "seguidor") leer(`@${S.sesion.hilo.comentarios[i].usuario} dice: ${ult.t}`);
    $("#resp_" + i)?.focus();
  } catch (e) { S.ocupado = false; render(); aviso(e.message, "error"); const l = $("#estadoLinea"); if (l) { l.textContent = e.message; l.classList.add("error"); } }
}

/* ---------- valoración ---------- */
// Sí, No o pendiente (null) en cada criterio: lo de la profesora si ya ha revisado; si no, lo de Galena.
function criteriosFinales(s) {
  const ev = s.evaluacion_profe, ia = Object.fromEntries((s.propuesta_ia?.criterios || []).map(c => [c.id, c]));
  return s.rubrica.map(r => {
    const c = ia[r.id] || {};
    const si = ev ? Number(ev.puntos?.[r.id]) > 0 : (!c.nivel || c.nivel === "pendiente" ? null : c.puntos > 0);
    return { r, si, mejora: c.mejora || "" };
  });
}
function barrasBloques(n) {
  if (!n || n.bloques.length < 2) return null;
  return el("div", { class: "bloques" }, n.bloques.map(b => el("div", { class: "bloque" },
    el("span", { class: "b-nom" }, b.seccion || "Criterios"),
    el("span", { class: "barra", "aria-hidden": "true" }, el("i", { style: `width:${b.maximo ? Math.round(100 * b.puntos / b.maximo) : 0}%` })),
    el("span", { class: "b-pts" }, b.pendientes === b.criterios ? "Lo valora la profesora" : `${fmt(b.puntos)} / ${fmt(b.maximo)}`))));
}
// Lo que ve el alumno al terminar: su puntuación, por bloques, y los puntos a mejorar.
function bloqueResultado(s) {
  const box = el("div", { class: "valoracion" });
  const n = s.nota, ev = s.evaluacion_profe;
  if (!n) { box.append(el("p", {}, "Esta entrega todavía no tiene valoración.")); return box; }
  const crit = criteriosFinales(s);
  const fallos = crit.filter(x => x.si === false), bien = crit.filter(x => x.si === true);
  const pendientes = n.bloques.filter(b => b.pendientes).map(b => b.seccion).filter(Boolean);
  box.append(el("div", { class: "caja resultado" + (ev ? " profe" : "") },
    el("h3", {}, ev ? "Nota de tu profesora" : "Tu puntuación"),
    el("div", { class: "total" }, `${fmt(n.total)} de ${fmt(n.maximo)} puntos`),
    ev ? null : el("p", { class: "nota-ia" }, "La ha calculado Galena con la rúbrica. Tu profesora la revisará y pondrá la nota final."
      + (n.pendiente ? ` Faltan ${fmt(n.pendiente)} puntos que valora ella${pendientes.length ? " (" + pendientes.join(", ") + ")" : ""}.` : "")),
    barrasBloques(n),
    ev?.comentario ? el("p", {}, el("strong", {}, "Comentario: "), ev.comentario) : null,
    hayVoz ? el("button", { class: "btn small quiet", onclick: () => leer(`Tienes ${fmt(n.total)} de ${fmt(n.maximo)} puntos. ` +
      (fallos.length ? "Puntos a mejorar: " + fallos.map(x => x.r.texto + ". " + x.mejora).join(" ") : "Cumples todos los criterios.")) }, "🔊 Escuchar") : null));
  box.append(fallos.length
    ? el("div", { class: "caja mejorar" }, el("h3", {}, `Puntos a mejorar (${fallos.length})`),
        el("ul", { class: "lista-mejorar" }, fallos.map(x => el("li", {}, el("strong", {}, x.r.texto), x.mejora ? el("p", {}, x.mejora) : null))))
    : el("div", { class: "caja" }, el("p", { style: "margin:0" }, "¡Cumples todos los criterios que se han podido comprobar!")));
  if (bien.length) box.append(el("details", { class: "caja cumple" }, el("summary", {}, `Lo que ya cumples (${bien.length})`),
    el("ul", {}, bien.map(x => el("li", {}, x.r.texto)))));
  const mejoras = bloqueMejoras(s.mejoras_propuestas || [], false);
  if (mejoras) box.append(mejoras);
  return box;
}
// Lo que ve la profesora: la propuesta de Galena criterio por criterio, con su razonamiento.
function bloqueValoracion(s) {
  const box = el("div", { class: "valoracion" });
  const p = s.propuesta_ia;
  if (!p) { box.append(el("p", {}, "Esta entrega todavía no tiene valoración.")); return box; }
  const max = s.rubrica.reduce((a, r) => a + r.puntos, 0);
  const totIA = p.criterios.reduce((a, c) => a + c.puntos, 0);
  const caja = el("div", { class: "caja" },
    el("h3", {}, "Propuesta de Galena"),
    el("p", { class: "nota-ia" }, "Es una propuesta automática para ayudarte a revisar. La nota final la decides tú."),
    el("div", { class: "total" }, `${fmt(totIA)} de ${fmt(max)} puntos`));
  let seccion = null;
  for (const c of p.criterios) {
    const r = s.rubrica.find(x => x.id === c.id) || { texto: c.id, puntos: 0 };
    if ((r.seccion || "") !== seccion) { seccion = r.seccion || ""; if (seccion) caja.append(el("h4", { class: "seccion-rub" }, seccion)); }
    caja.append(el("div", { class: "crit" }, el("span", { class: "txt" }, r.texto),
      el("span", {}, el("span", { class: "nivel " + c.nivel }, NIVEL[c.nivel] || c.nivel), c.nivel === "pendiente" ? "" : ` ${fmt(c.puntos)} / ${fmt(r.puntos)}`),
      bloquePensado(c, true)));
  }
  caja.append(p.fortalezas ? el("p", {}, el("strong", {}, "Lo que ha hecho bien: "), p.fortalezas) : null,
    p.mejorar ? el("p", {}, el("strong", {}, "Para mejorar: "), p.mejorar) : null);
  box.append(caja);
  const mejoras = bloqueMejoras(s.mejoras_propuestas || [], true);
  if (mejoras) box.append(mejoras);
  return box;
}
// Cómo ha llegado Galena a los puntos de un criterio.
function bloquePensado(c, modoProfe) {
  const pasos = [["Ha mirado", c.mirado], ["Ha encontrado", c.encontrado || c.evidencia], ["Por qué esta puntuación", c.razonamiento]]
    .filter(([, v]) => v && v.trim());
  if (!pasos.length && !c.mejora) return null;
  if (!c.razonamiento && !c.mejora) return el("span", { class: "ev" }, c.evidencia || "");  // valoraciones antiguas
  return el("details", { class: "pensado" }, el("summary", {}, "Cómo lo ha pensado Galena"),
    el("ol", { class: "pasos" },
      pasos.map(([k, v]) => el("li", {}, el("b", {}, k), v)),
      c.mejora ? el("li", { class: "idea" }, el("b", {}, modoProfe ? "Idea de mejora que le da" : "Cómo mejorarlo"), c.mejora) : null),
    null);
}
function bloqueMejoras(lista, modoProfe) {
  if (!lista.length) return null;
  return el("div", { class: "mejoras" },
    el("h3", {}, modoProfe ? "Actividades de mejora que Galena le ha propuesto" : "Galena te propone estas actividades de mejora"),
    modoProfe ? null : el("p", {}, "Trabajan lo que todavía no has conseguido. También las tienes en la pestaña Actividades."),
    lista.map(m => el("div", { class: "mejora-item" },
      el("div", {}, el("strong", {}, m.titulo), el("p", {}, "Trabaja: " + m.criterios.join("; ")),
        modoProfe ? el("p", {}, ESTADO[m.estado]) : null),
      modoProfe ? null : el("button", { class: "btn primary small", onclick: () => abrirSesion(m.id, false) },
        m.estado === "en_curso" ? "Hacerla ahora" : "Ver mi entrega"))));
}
// En una actividad de mejora: por qué la ha propuesto Galena.
function bloqueMotivo(s) {
  const m = s.propuesta; if (!m) return null;
  return el("div", { class: "motivo" },
    el("h3", {}, `Galena te propone esta actividad después de valorar «${m.origen_titulo}»`),
    el("p", {}, "Estos puntos todavía no estaban logrados:"),
    el("ul", {}, m.criterios.map(c => el("li", {},
      el("strong", {}, `${c.texto} (${fmt(c.puntos)} de ${fmt(c.max)})`),
      c.razonamiento ? el("div", {}, c.razonamiento) : null,
      c.mejora ? el("div", {}, el("em", {}, "Idea de Galena: "), c.mejora) : null))));
}

/* ---------- alumnado: mis entregas ---------- */
function tablaSesiones(filas, columnas) {
  return el("div", { class: "tabla" }, el("table", {},
    el("thead", {}, el("tr", {}, columnas.map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, filas)));
}
function vistaMis() {
  const f = document.createDocumentFragment();
  f.append(el("h2", { class: "seccion" }, "Mis entregas"));
  if (!S.mis) { f.append(el("p", { class: "pensando" }, "Cargando…")); return f; }
  if (!S.mis.length) { f.append(el("div", { class: "vacio" }, "Aún no has empezado ninguna actividad. Elige una en la pestaña Actividades.")); return f; }
  f.append(tablaSesiones(S.mis.map(s => el("tr", {},
    el("td", {}, s.es_mejora ? el("span", { class: "etiqueta-mejora" }, "Mejora") : null, s.caso_titulo), el("td", {}, fecha(s.inicio)),
    el("td", {}, el("span", { class: "estado " + s.estado }, ESTADO[s.estado])),
    el("td", {}, notaCorta(s.nota)),
    el("td", {}, el("button", { class: "btn small", onclick: () => abrirSesion(s.id, false) }, s.estado === "en_curso" ? "Continuar" : "Ver")))),
    ["Actividad", "Fecha", "Estado", "Puntuación", ""]));
  return f;
}
async function abrirSesion(id, modoProfe) {
  try {
    const s = await api("GET", "/sesiones/" + id);
    if (!modoProfe && s.estado === "en_curso") { S.sesion = s; S.tab = "practicar"; pintarCabecera(); render(); return; }
    S.detalle = s; render();
  } catch (e) { aviso(e.message, "error"); }
}

/* ---------- detalle (ambos) ---------- */
function vistaDetalle(s, modoProfe) {
  const f = el("section", { class: "escena" });
  f.append(el("div", { class: "escena-cab" },
    el("div", {}, el("span", { class: "modulo" }, modoProfe ? `${s.alias} (${s.grupo})` : s.modulo), el("h2", {}, s.caso_titulo),
      el("p", {}, fecha(s.fin || s.inicio))),
    el("div", { class: "acciones" }, el("button", { class: "btn quiet", onclick: () => { S.detalle = null; cargarTab(); } }, "Volver a la lista"))));
  const motivo = bloqueMotivo(s); if (motivo) f.append(motivo);
  if (modoProfe) f.append(bloqueLectura(s, s.alias), bloqueValoracion(s));
  else { if (s.tipo !== "cuenta") f.append(bloqueLectura(s, null)); f.append(bloqueResultado(s)); }
  if (modoProfe && s.estado !== "en_curso") f.append(formNota(s));
  return f;
}
function formNota(s) {
  const previa = s.evaluacion_profe?.puntos;
  const caja = el("div", { class: "caja profe" }, el("h3", {}, "Tu nota"),
    el("p", { class: "nota-ia" }, "Cada criterio es Sí o No. Viene marcado lo que propone Galena; los que no ha podido valorar te tocan a ti."));
  const sel = {}, max = s.rubrica.reduce((a, r) => a + r.puntos, 0);
  const totalEl = el("div", { class: "total", "aria-live": "polite" });
  const actualizar = () => { totalEl.textContent = `${fmt(s.rubrica.reduce((a, r) => a + (sel[r.id].value === "si" ? r.puntos : 0), 0))} de ${fmt(max)} puntos`; };
  let seccion = null;
  for (const r of s.rubrica) {
    if ((r.seccion || "") !== seccion) { seccion = r.seccion || ""; if (seccion) caja.append(el("h4", { class: "seccion-rub" }, seccion)); }
    const ia = s.propuesta_ia?.criterios.find(c => c.id === r.id);
    const pendiente = !previa && (!ia || ia.nivel === "pendiente");
    const valor = previa ? (Number(previa[r.id]) > 0 ? "si" : "no") : (ia && ia.puntos > 0 ? "si" : "no");
    const s1 = el("select", { id: "n_" + r.id, class: pendiente ? "pendiente" : "" },
      el("option", { value: "si", selected: valor === "si" }, "Sí"), el("option", { value: "no", selected: valor === "no" }, "No"));
    s1.addEventListener("change", actualizar); sel[r.id] = s1;
    caja.append(el("div", { class: "gradeo" }, el("label", { for: "n_" + r.id }, r.texto),
      el("span", {}, s1, el("span", { class: "max" }, fmt(r.puntos) + " p.")),
      el("span", { class: "ev" }, pendiente ? "Te toca valorarlo: Galena no puede comprobarlo." : ia ? `Galena: ${NIVEL[ia.nivel] || ia.nivel}` : "")));
  }
  const com = el("textarea", { id: "comentarioProfe" }); com.value = s.evaluacion_profe?.comentario || "";
  const estado = el("span", { role: "status" });
  const btn = el("button", { class: "btn primary", onclick: async () => {
    const puntos = {}; for (const r of s.rubrica) puntos[r.id] = sel[r.id].value === "si" ? r.puntos : 0;
    btn.disabled = true; estado.textContent = "Guardando…";
    try { S.detalle = await api("PUT", `/sesiones/${s.id}/nota`, { puntos, comentario: com.value }); render(); aviso("Nota guardada. El alumno ya puede verla."); }
    catch (e) { estado.textContent = e.message; btn.disabled = false; }
  } }, "Guardar nota");
  caja.append(totalEl, el("div", { class: "campo" }, el("label", { for: "comentarioProfe" }, "Comentario para el alumno"), com), el("div", { class: "fila-acciones" }, btn, estado));
  actualizar();
  return el("div", { class: "valoracion" }, caja);
}

/* ---------- primer arranque ---------- */
function vistaConfiguracion() {
  const f = el("section", { class: "login" });
  const campo = (id, label, attrs, ayuda) => el("div", { class: "campo" }, el("label", { for: id }, label, ayuda ? el("span", { class: "ayuda" }, ayuda) : null), el("input", { id, ...attrs }));
  const estado = el("p", { role: "status" });
  const btn = el("button", { class: "btn primary", onclick: async () => {
    if ($("#cPass").value !== $("#cPass2").value) { estado.textContent = "Las contraseñas no coinciden."; return; }
    btn.disabled = true; estado.textContent = "Guardando…";
    try {
      const r = await api("POST", "/configuracion-inicial", { codigo: $("#cCodigo").value.trim(), nombre: $("#cNombre").value.trim(), email: $("#cEmail").value.trim(), password: $("#cPass").value });
      S.configurar = false; S.token = r.token; S.rol = r.rol; S.nombre = r.nombre; guardar("galena-token", r.token);
      S.tab = "grupos"; pintarCabecera(); cargarTab(); aviso("Todo listo. Crea un grupo y comparte su código y la dirección de esta página con el alumnado.");
    } catch (e) { estado.textContent = e.message; btn.disabled = false; }
  } }, "Crear cuenta y empezar");
  f.append(el("div", { class: "caja" },
    el("h2", { class: "seccion", style: "margin:0" }, "Configura Galena"),
    el("p", {}, "Es la primera vez que se abre en este equipo. Crea la cuenta de la profesora o profesor que lo va a administrar."),
    campo("cCodigo", "Código de configuración", { type: "text", inputmode: "numeric", autocomplete: "off" }, "Aparece en la ventana negra donde se está ejecutando Galena y en el archivo CODIGO_CONFIGURACION.txt de su carpeta."),
    campo("cNombre", "Tu nombre", { type: "text", autocomplete: "name" }),
    campo("cEmail", "Correo (lo usarás para entrar)", { type: "email", autocomplete: "username" }),
    campo("cPass", "Contraseña", { type: "password", autocomplete: "new-password" }, "Mínimo 10 caracteres."),
    campo("cPass2", "Repite la contraseña", { type: "password", autocomplete: "new-password" }),
    btn, estado));
  return f;
}

/* ---------- profesorado: grupos ---------- */
function bloqueAcceso() {
  const e = S.estado; if (!e) return null;
  const caja = el("div", { class: "caja", style: "margin-bottom:1rem" }, el("h3", { style: "margin-top:0" }, "Cómo entra el alumnado"));
  if (e.direcciones.length) caja.append(el("p", {}, "Desde cualquier ordenador, tablet o móvil conectado a la misma red, abre el navegador y escribe:"),
    el("div", { class: "codigo", style: "letter-spacing:.02em;word-break:break-all" }, e.direcciones[0]),
    el("p", {}, "Después cada persona entra con el código de su grupo."));
  else caja.append(el("p", {}, "Este equipo no está conectado a ninguna red, así que solo se puede usar desde aquí. Conéctalo a la red del aula para que entre el alumnado."));
  if (!e.ia.ok) caja.append(el("div", { class: "aviso error" }, "Galena no está lista: " + e.ia.motivo + " Hasta que se arregle, no podrá valorar las entregas."));
  else if (e.ia.nombre) caja.append(el("p", { class: "nota-ia" }, `Galena está lista en este equipo (construida sobre el modelo abierto ${e.ia.base}). Los trabajos del alumnado no salen del centro.`));
  if (e.copias && e.copias.activas) {
    const st = el("span", { role: "status" });
    const txt = e.copias.ultima ? "Última copia de seguridad: " + fecha(e.copias.ultima) + "." : "Todavía no hay ninguna copia de seguridad.";
    const linea = el("span", { class: "nota-ia", style: "margin:0" }, txt + " Se hace una al día automáticamente.");
    caja.append(el("div", { class: "fila-acciones", style: "margin-top:.4rem" }, linea,
      el("button", { class: "btn small quiet", onclick: async ev => {
        ev.target.disabled = true; st.textContent = "Copiando…";
        try { const r = await api("POST", "/copias"); st.textContent = "Copia guardada: " + r.archivo; linea.textContent = "Última copia de seguridad: " + fecha(new Date()) + ". Se hace una al día automáticamente."; } catch (er) { st.textContent = er.message; }
        ev.target.disabled = false;
      } }, "Hacer copia ahora"), st));
  }
  return caja;
}
function bloqueInstagram() {
  // Solo aparece si la sesión de Instagram de Galena está cerrada: sin ella no puede leer las cuentas.
  const e = S.instagram; if (!e || e.navegador?.sesion) return null;
  return el("div", { class: "caja", style: "margin-top:1.5rem" }, el("h3", { style: "margin-top:0" }, "Instagram"),
    el("div", { class: "aviso error" }, el("strong", {}, "La sesión de Instagram de Galena está cerrada. "),
      "Mientras siga así, Galena no puede leer las cuentas ni las publicaciones del alumnado. En el ordenador de Galena, abre la carpeta de Galena, haz doble clic en «Conectar Instagram» e inicia sesión con la cuenta del centro. Después pulsa ",
      el("button", { class: "btn small", onclick: async () => { S.instagram = await api("GET", "/instagram"); render(); } }, "Comprobar otra vez"), "."));
}
function bloqueProfesorado() {
  const lista = S.profesores || [];
  const caja = el("div", { class: "caja", style: "margin-top:1.5rem" }, el("h3", { style: "margin-top:0" }, "Profesorado con acceso"),
    el("ul", {}, lista.map(p => el("li", {}, `${p.nombre} (${p.email})`))));
  const n = el("input", { type: "text", id: "pNombre", autocomplete: "off" }), m = el("input", { type: "email", id: "pEmail", autocomplete: "off" }), w = el("input", { type: "password", id: "pPass", autocomplete: "new-password" });
  const st = el("span", { role: "status" });
  caja.append(el("details", {}, el("summary", { style: "cursor:pointer;font-weight:700" }, "Dar acceso a otra profesora o profesor"),
    el("div", { class: "form", style: "margin-top:.6rem" },
      el("div", { class: "campo" }, el("label", { for: "pNombre" }, "Nombre"), n),
      el("div", { class: "campo" }, el("label", { for: "pEmail" }, "Correo"), m),
      el("div", { class: "campo" }, el("label", { for: "pPass" }, "Contraseña inicial", el("span", { class: "ayuda" }, "Mínimo 10 caracteres. Comunícasela en persona.")), w),
      el("div", { class: "fila-acciones" }, el("button", { class: "btn primary", onclick: async () => {
        try { await api("POST", "/profesores", { nombre: n.value.trim(), email: m.value.trim(), password: w.value }); aviso("Cuenta creada."); cargarTab(); }
        catch (e) { st.textContent = e.message; }
      } }, "Crear cuenta"), st))));
  return caja;
}
function vistaGrupos() {
  const f = document.createDocumentFragment();
  const acceso = bloqueAcceso(); if (acceso) f.append(acceso);
  const nombre = el("input", { type: "text", id: "gNombre", placeholder: "Por ejemplo: 1º Farmacia A", maxlength: "120" });
  f.append(el("h2", { class: "seccion" }, "Grupos"),
    el("div", { class: "caja", style: "margin-bottom:1rem" },
      el("div", { class: "campo" }, el("label", { for: "gNombre" }, "Nuevo grupo", el("span", { class: "ayuda" }, "Se genera un código para que el alumnado entre.")), nombre),
      el("div", { class: "fila-acciones", style: "margin-top:.6rem" }, el("button", { class: "btn primary", onclick: async () => {
        if (!nombre.value.trim()) return;
        try { await api("POST", "/grupos", { nombre: nombre.value.trim() }); cargarTab(); } catch (e) { aviso(e.message, "error"); }
      } }, "Crear grupo"))));
  if (!S.grupos.length) { f.append(el("div", { class: "vacio" }, "Crea un grupo para empezar."), bloqueInstagram() || el("span"), bloqueProfesorado()); return f; }
  const g = el("div", { class: "grupos" });
  for (const gr of S.grupos) {
    const lista = el("div");
    g.append(el("article", { class: "caso grupo" },
      el("h3", {}, gr.nombre), el("div", { class: "codigo", "aria-label": "Código " + gr.codigo.split("").join(" ") }, gr.codigo),
      el("p", {}, `${gr.alumnos} alumno${gr.alumnos === 1 ? "" : "s"}${gr.activo ? "" : " (cerrado: no se puede entrar)"}`),
      el("div", { class: "fila-acciones" },
        el("button", { class: "btn small", onclick: () => verAlumnos(gr, lista) }, "Ver alumnado"),
        el("button", { class: "btn small quiet", onclick: async () => { try { await api("POST", `/grupos/${gr.id}/activo?activo=${!gr.activo}`); cargarTab(); } catch (e) { aviso(e.message, "error"); } } }, gr.activo ? "Cerrar grupo" : "Reabrir grupo"),
        gr.activo ? null : botonEliminarGrupo(gr)),
      lista));
  }
  f.append(g, bloqueInstagram() || el("span"), bloqueProfesorado());
  return f;
}
function botonEliminarGrupo(gr) {
  let confirmar = false;
  const b = el("button", { class: "btn small quiet", onclick: async () => {
    if (!confirmar) { confirmar = true; b.textContent = "Pulsa otra vez: se borran el alumnado y todas sus entregas"; return; }
    try { const r = await api("DELETE", "/grupos/" + gr.id); aviso(`Grupo eliminado con ${r.alumnos} alumnos y ${r.practicas} entregas.`); cargarTab(); }
    catch (e) { aviso(e.message, "error"); }
  } }, "Eliminar grupo y sus datos");
  return b;
}
async function verAlumnos(gr, cont) {
  try {
    const al = await api("GET", `/grupos/${gr.id}/alumnos`);
    cont.innerHTML = "";
    if (!al.length) { cont.append(el("p", {}, "Todavía no ha entrado nadie.")); return; }
    for (const a of al) {
      const pin = el("input", { type: "text", inputmode: "numeric", class: "num", placeholder: "PIN", "aria-label": "Nuevo PIN para " + a.alias, maxlength: "8" });
      const st = el("span", { role: "status" });
      cont.append(el("div", { class: "rub-fila" }, el("span", {}, a.alias), pin,
        el("button", { class: "btn small quiet", onclick: async () => {
          try { await api("POST", `/alumnos/${a.id}/pin`, { pin: pin.value.trim() }); st.textContent = "PIN cambiado"; pin.value = ""; }
          catch (e) { st.textContent = "PIN de 4 a 8 números"; }
        } }, "Cambiar PIN")), st);
    }
  } catch (e) { aviso(e.message, "error"); }
}

/* ---------- profesorado: actividades ---------- */
const nuevoId = () => "c" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
function vistaCasos() {
  const f = document.createDocumentFragment();
  f.append(el("div", { class: "fila-acciones", style: "justify-content:space-between;margin-bottom:.8rem" },
    el("h2", { class: "seccion", style: "margin:0" }, "Actividades y rúbricas"),
    el("button", { class: "btn primary", onclick: () => { S.editando = { nuevo: true, titulo: "", modulo: "Instagram de la farmacia", instrucciones: "", apartadosTexto: "", indicaciones: "", tipo: "entrega", rubricaVisible: true, publicado: true, rubrica: [{ id: nuevoId(), texto: "", puntos: 1 }] }; render(); } }, "Crear actividad")));
  if (!S.casos.length) { f.append(el("div", { class: "vacio" }, "No hay actividades. Crea una para que el alumnado pueda trabajar.")); return f; }
  const tarjeta = c => {
    const total = c.rubrica.reduce((a, r) => a + r.puntos, 0);
    const base = c.mejoraDe && S.casos.find(x => x.id === c.mejoraDe.actividad);
    const trabaja = base ? c.mejoraDe.criterios.map(i => (base.rubrica.find(r => r.id === i) || {}).texto).filter(Boolean) : [];
    return cajaActividad(c,
      el("p", {}, `${c.tipo === "cuenta" ? "El alumno entrega el enlace de su cuenta" : c.tipo === "comunidad" ? "Responde a un seguidor sobre su publicación" : c.apartados.length + " apartados"}, ${c.rubrica.length} criterios, ${fmt(total)} puntos${c.publicado ? "" : ". Oculta para el alumnado"}`),
      trabaja.length ? el("p", { class: "nota-ia", style: "margin:0" }, "Galena la propone si no está logrado: " + trabaja.join("; ")) : null,
      el("div", {}, el("button", { class: "btn", onclick: () => { S.editando = { ...JSON.parse(JSON.stringify(c)), apartadosTexto: c.apartados.join("\n") }; render(); } }, "Editar")));
  };
  const normales = S.casos.filter(c => !c.mejoraDe).sort((x, y) => (x.tipo === "cuenta" ? 0 : 1) - (y.tipo === "cuenta" ? 0 : 1)), mejoras = S.casos.filter(c => c.mejoraDe);
  f.append(el("div", { class: "casos" }, normales.map(tarjeta)));
  if (mejoras.length) f.append(
    el("h2", { class: "seccion", style: "margin-top:1.6rem" }, "Actividades de mejora"),
    el("p", { class: "nota-ia" }, "No salen en la lista del alumnado. Cuando Galena valora una actividad, propone a cada alumno (hasta 3) las que trabajan los criterios que no ha logrado, con lo que ha encontrado y una idea para mejorar."),
    el("div", { class: "casos" }, mejoras.map(tarjeta)));
  return f;
}
function editorCaso(c) {
  const form = el("section", { class: "form caja" });
  const campo = (id, etiqueta, ayuda, area, prop) => {
    const inp = area ? el("textarea", { id }) : el("input", { type: "text", id });
    inp.value = c[prop] || ""; inp.addEventListener("input", () => c[prop] = inp.value);
    return el("div", { class: "campo" }, el("label", { for: id }, etiqueta, ayuda ? el("span", { class: "ayuda" }, ayuda) : null), inp);
  };
  form.append(el("h2", { class: "seccion", style: "margin:0" }, c.nuevo ? "Nueva actividad" : "Editar actividad"),
    campo("fTitulo", "Título de la actividad", null, false, "titulo"),
    campo("fModulo", "Módulo o tema", null, false, "modulo"),
    campo("fInstrucciones", "Instrucciones para el alumnado", "Lo que tiene que hacer y entregar. Lo ve al abrir la actividad.", true, "instrucciones"),
    bloqueEnlaceMejora(c),
    c.mejoraDe ? el("span") : el("fieldset", {}, el("legend", {}, "Qué entrega el alumnado"),
      el("div", { class: "seg" }, [["entrega", "Su trabajo escrito, por apartados"], ["cuenta", "El enlace de su cuenta de Instagram (Galena la lee sola)"], ["comunidad", "El enlace de una publicación suya y sus respuestas a un seguidor (Galena hace de seguidor)"]].map(([v, t]) =>
        el("label", {}, el("input", { type: "radio", name: "fTipo", value: v, checked: (c.tipo || "entrega") === v, onchange: () => { c.tipo = v; render(); } }), " " + t)))),
    (c.mejoraDe || (c.tipo || "entrega") === "entrega")
      ? campo("fApartados", "Apartados de la entrega (uno por línea)", "Cada línea es un cuadro de texto que rellena el alumno, por ejemplo «Biografía» o «Hashtags».", true, "apartadosTexto")
      : c.tipo === "comunidad"
      ? el("p", { class: "nota-ia" }, "El alumno pega el enlace de una de sus publicaciones. Galena la lee, mira su imagen y escribe el comentario de un seguidor con dudas sobre ella. El seguidor contesta a lo que le responda el alumno (hasta 3 veces). Al entregar, Galena valora sus respuestas con esta rúbrica.")
      : el("p", { class: "nota-ia" }, "El alumno pega el enlace de su cuenta y pulsa «Evaluar mi cuenta». Galena lee de Instagram el perfil, la foto de perfil y las últimas 12 publicaciones, mira las imágenes de las más recientes y la puntúa con esta rúbrica. El alumno ve su puntuación y los puntos a mejorar."),
    campo("fIndicaciones", "Indicaciones para Galena (el alumnado no las ve)", "Cómo interpretar los criterios: qué cuenta como logrado, errores típicos, qué no se puede comprobar.", true, "indicaciones"));
  const rubBox = el("div", { class: "campo" });
  const pintarRub = () => {
    rubBox.innerHTML = "";
    rubBox.append(el("label", {}, "Rúbrica", el("span", { class: "ayuda" }, `Cada criterio se cumple (Sí, todos sus puntos) o no (No, 0 puntos). Los criterios con el mismo bloque se agrupan y suman juntos. Total: ${fmt(c.rubrica.reduce((a, r) => a + (Number(r.puntos) || 0), 0))} puntos.`)));
    c.rubrica.forEach((r, i) => {
      const t = el("input", { type: "text", "aria-label": `Criterio ${i + 1}`, placeholder: "Qué debe hacer el alumno" }); t.value = r.texto; t.addEventListener("input", () => r.texto = t.value);
      const p = el("input", { type: "number", class: "num", min: "0", step: "0.01", "aria-label": `Puntos del criterio ${i + 1}` }); p.value = String(r.puntos);
      p.addEventListener("change", () => { r.puntos = Math.max(0, Number(p.value) || 0); pintarRub(); });
      const b = el("input", { type: "text", class: "bloque-inp", "aria-label": `Bloque del criterio ${i + 1}`, placeholder: "Bloque (opcional)", list: "bloquesRub" }); b.value = r.seccion || "";
      b.addEventListener("input", () => r.seccion = b.value);
      const m = el("input", { type: "checkbox", checked: !!r.manual }); m.addEventListener("change", () => r.manual = m.checked);
      rubBox.append(el("div", { class: "rub-crit" },
        el("div", { class: "rub-fila" }, t, p, el("button", { class: "btn small quiet", "aria-label": `Quitar criterio ${i + 1}`, onclick: () => { c.rubrica.splice(i, 1); pintarRub(); } }, "Quitar")),
        el("div", { class: "rub-extra" }, b, el("label", { class: "check" }, m, " Lo valora la profesora (Galena no puede comprobarlo)"))));
    });
    rubBox.append(el("datalist", { id: "bloquesRub" }, [...new Set(c.rubrica.map(r => r.seccion).filter(Boolean))].map(s => el("option", { value: s }))));
    rubBox.append(el("button", { class: "btn small", onclick: () => { c.rubrica.push({ id: nuevoId(), texto: "", puntos: 1, seccion: c.rubrica.at(-1)?.seccion || "" }); pintarRub(); } }, "Añadir criterio"));
  };
  pintarRub(); form.append(rubBox);
  const check = (id, prop, txt) => { const i = el("input", { type: "checkbox", id }); i.checked = !!c[prop]; i.addEventListener("change", () => c[prop] = i.checked); return el("label", { class: "check", for: id }, i, txt); };
  form.append(check("fVis", "rubricaVisible", "Mostrar la rúbrica al alumno mientras hace la actividad"), check("fPub", "publicado", "Visible para el alumnado"));
  const estado = el("span", { role: "status" });
  let confirmar = false;
  const btnBorrar = c.nuevo ? null : el("button", { class: "btn quiet", onclick: async () => {
    if (!confirmar) { confirmar = true; btnBorrar.textContent = "Pulsa otra vez para eliminar"; return; }
    try { const r = await api("DELETE", "/casos/" + c.id); aviso(r.archivado ? "La actividad tiene entregas, así que se ha ocultado en lugar de borrarla." : "Actividad eliminada."); S.editando = null; cargarTab(); }
    catch (e) { estado.textContent = e.message; }
  } }, "Eliminar actividad");
  form.append(el("div", { class: "fila-acciones" },
    el("button", { class: "btn primary", onclick: async () => {
      const datos = { titulo: c.titulo.trim(), modulo: c.modulo, instrucciones: c.instrucciones, indicaciones: c.indicaciones,
        apartados: (c.apartadosTexto || "").split("\n").map(a => a.trim()).filter(Boolean), tipo: c.mejoraDe ? "entrega" : (c.tipo || "entrega"),
        mejoraDe: c.mejoraDe || null,
        rubricaVisible: c.rubricaVisible, publicado: c.publicado, rubrica: c.rubrica.filter(r => r.texto.trim()) };
      if (!datos.titulo) { estado.textContent = "Ponle un título a la actividad."; return; }
      if (datos.mejoraDe && !datos.mejoraDe.criterios.length) { estado.textContent = "Marca al menos un criterio que trabaje esta actividad de mejora."; return; }
      if (datos.tipo === "entrega" && !datos.apartados.length) { estado.textContent = "Añade al menos un apartado de entrega."; return; }
      if (!datos.rubrica.length) { estado.textContent = "Añade al menos un criterio a la rúbrica."; return; }
      estado.textContent = "Guardando…";
      try { await (c.nuevo ? api("POST", "/casos", datos) : api("PUT", "/casos/" + c.id, datos)); S.editando = null; aviso("Actividad guardada."); cargarTab(); }
      catch (e) { estado.textContent = e.message; }
    } }, "Guardar actividad"),
    el("button", { class: "btn quiet", onclick: () => { S.editando = null; render(); } }, "Cancelar"), btnBorrar, estado));
  return form;
}

// Una actividad de mejora está enlazada a otra actividad y a los criterios de su rúbrica que trabaja.
function bloqueEnlaceMejora(c) {
  const bases = (S.casos || []).filter(x => !x.mejoraDe && x.id !== c.id);
  const fs = el("fieldset", {}, el("legend", {}, "¿Es una actividad de mejora?"));
  const sel = el("select", { id: "fMejora", onchange: () => {
    c.mejoraDe = sel.value ? { actividad: sel.value, criterios: [] } : null; render();
  } }, el("option", { value: "" }, "No, es una actividad normal"),
    bases.map(b => el("option", { value: b.id, selected: c.mejoraDe?.actividad === b.id }, "Sí, de mejora de «" + b.titulo + "»")));
  fs.append(el("label", { for: "fMejora", class: "ayuda", style: "display:block;margin-bottom:.4rem" },
    "Las actividades de mejora no salen en la lista del alumnado: Galena las propone después de valorar esa actividad, a quien no haya logrado alguno de los criterios marcados."), sel);
  const base = c.mejoraDe && bases.find(b => b.id === c.mejoraDe.actividad);
  if (base) fs.append(el("div", { class: "criterios-mejora" }, el("strong", {}, "Criterios que trabaja"),
    base.rubrica.map(r => {
      const i = el("input", { type: "checkbox", checked: c.mejoraDe.criterios.includes(r.id) });
      i.addEventListener("change", () => {
        const set = new Set(c.mejoraDe.criterios); i.checked ? set.add(r.id) : set.delete(r.id);
        c.mejoraDe.criterios = base.rubrica.map(x => x.id).filter(x => set.has(x));
      });
      return el("label", { class: "check" }, i, " " + r.texto);
    })));
  return fs;
}

/* ---------- profesorado: entregas ---------- */
function notaCorta(n) {
  if (!n) return "–";
  return el("span", { class: "nota-corta", title: n.bloques.map(b => `${b.seccion || "Criterios"}: ${b.pendientes === b.criterios ? "pendiente" : fmt(b.puntos) + " / " + fmt(b.maximo)}`).join("\n") },
    el("strong", {}, `${fmt(n.total)} / ${fmt(n.maximo)}`),
    el("span", { class: "de" }, n.de === "profesora" ? "Nota final" : "Galena" + (n.pendiente ? `, faltan ${fmt(n.pendiente)} p.` : "")),
    n.bloques.length > 1 ? el("span", { class: "mini-bloques", "aria-hidden": "true" }, n.bloques.map(b =>
      el("i", { class: b.pendientes === b.criterios ? "pend" : "", style: `--v:${b.maximo ? b.puntos / b.maximo : 0}` }))) : null);
}
async function descargarExcel(btn) {
  btn.disabled = true; const texto = btn.textContent; btn.textContent = "Preparando…";
  try {
    const q = new URLSearchParams();
    if (S.filtro && S.filtro !== "todas" && S.filtro !== "en_curso") q.set("estado", S.filtro);
    if (S.filtroGrupo) q.set("grupo_id", S.filtroGrupo);
    const r = await fetch("/api/entregas/excel?" + q, { headers: { Authorization: "Bearer " + S.token } });
    if (!r.ok) throw new Error("No se ha podido preparar el Excel.");
    const nombre = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "galena_resultados.xlsx";
    const url = URL.createObjectURL(await r.blob());
    const a = el("a", { href: url, download: nombre }); document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) { aviso(e.message, "error"); }
  btn.disabled = false; btn.textContent = texto;
}
function vistaEntregas() {
  const f = document.createDocumentFragment();
  const selEstado = el("select", { "aria-label": "Filtrar por estado", onchange: e => { S.filtro = e.target.value; cargarTab(); } },
    [["entregada", "Pendientes de revisar"], ["revisada", "Revisadas"], ["en_curso", "En curso"], ["todas", "Todas"]].map(([v, t]) => el("option", { value: v, selected: v === S.filtro }, t)));
  const selGrupo = el("select", { "aria-label": "Filtrar por grupo", onchange: e => { S.filtroGrupo = e.target.value; cargarTab(); } },
    el("option", { value: "" }, "Todos los grupos"), S.grupos.map(g => el("option", { value: String(g.id), selected: String(g.id) === S.filtroGrupo }, g.nombre)));
  const btnExcel = el("button", { class: "btn primary", onclick: ev => descargarExcel(ev.currentTarget) }, "Descargar Excel");
  f.append(el("div", { class: "fila-acciones", style: "justify-content:space-between;margin-bottom:.8rem" },
    el("h2", { class: "seccion", style: "margin:0" }, "Revisar entregas"),
    el("div", { class: "fila-filtros" }, selGrupo, selEstado, el("button", { class: "btn", onclick: cargarTab }, "Actualizar"), btnExcel)));
  f.append(el("p", { class: "nota-ia" }, "El Excel incluye las entregas de este grupo y estado (sin las que están en curso): una hoja resumen y una hoja por alumno con la rúbrica, Sí/No en cada criterio y la nota por bloques."));
  if (!S.entregas) { f.append(el("p", { class: "pensando" }, "Cargando entregas…")); return f; }
  if (!S.entregas.length) { f.append(el("div", { class: "vacio" }, "No hay entregas en este estado.")); return f; }
  f.append(tablaSesiones(S.entregas.map(e => el("tr", {},
    el("td", {}, e.alias), el("td", {}, e.grupo),
    el("td", {}, e.es_mejora ? el("span", { class: "etiqueta-mejora", title: "Propuesta por Galena tras «" + e.origen_titulo + "»" }, "Mejora") : null, e.caso_titulo), el("td", {}, fecha(e.fin || e.inicio)),
    el("td", {}, el("span", { class: "estado " + e.estado }, ESTADO[e.estado])),
    el("td", {}, notaCorta(e.nota)),
    el("td", {}, el("button", { class: "btn small", onclick: () => abrirSesion(e.id, true) }, e.estado === "entregada" ? "Revisar" : "Ver")))),
    ["Alumno/a", "Grupo", "Actividad", "Fecha", "Estado", "Puntuación", ""]));
  return f;
}

/* ---------- arranque ---------- */
(async () => {
  try { const e = await api("GET", "/estado"); if (e.necesita_configuracion) { S.token = null; guardar("galena-token", null); S.configurar = true; pintarCabecera(); render(); return; } } catch (_) {}
  if (S.token) {
    try { const yo = await api("GET", "/yo"); S.rol = yo.rol; S.nombre = yo.nombre; S.grupo = yo.grupo; }
    catch (_) { S.token = null; guardar("galena-token", null); }
  }
  pintarCabecera();
  if (S.rol) cargarTab(); else render();
})();
