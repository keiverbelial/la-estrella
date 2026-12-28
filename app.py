"""Sistema de Gestión Deportiva La Estrella: servidor Flask (API REST + página única + PWA).
Seguridad: sesiones firmadas, CSRF, bloqueo por intentos, políticas de clave, auditoría, cabeceras CSP, validación estricta."""
import os, io, re, time, hmac, base64, html, secrets, datetime, logging
from zoneinfo import ZoneInfo
from collections import defaultdict, deque
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, g, jsonify, request, session, send_from_directory, send_file, Response
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
try:
    from PIL import Image
except ImportError:          # sin Pillow se valida la foto por su estructura JPEG
    Image = None
import qr, migrar, basedatos

BASE = os.path.dirname(os.path.abspath(__file__))
ZONA = ZoneInfo(os.environ.get("CLUB_TZ", "America/Caracas"))                 # zona horaria del club (también está en schema.sql)
migrar.migrar()                                                                # crea las tablas en Supabase/PostgreSQL si faltan
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("estrella")


def _secreto():
    k = os.environ.get("SECRET_KEY", "")
    if len(k) >= 32:
        return k
    ruta = os.path.join(BASE, ".secret_key")                                  # clave aleatoria persistente (nunca fija en el código)
    if not os.path.exists(ruta):
        with open(ruta, "w") as f:
            f.write(secrets.token_hex(32))
        try:
            os.chmod(ruta, 0o600)
        except OSError:
            pass
    return open(ruta).read().strip()


BASE_URL_ENV = (os.environ.get("BASE_URL") or "").rstrip("/")
if BASE_URL_ENV.startswith("https") and len(os.environ.get("SECRET_KEY", "")) < 32:
    logging.getLogger("estrella").warning("Falta SECRET_KEY (32+ caracteres): las sesiones se perderán en cada reinicio del hosting.")
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.secret_key = _secreto()
app.config.update(MAX_CONTENT_LENGTH=700 * 1024, SESSION_COOKIE_NAME=os.environ.get("SESSION_COOKIE_NAME", "estrella_sid"), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=BASE_URL_ENV.startswith("https") or os.environ.get("COOKIE_SECURE") == "1",
                  PERMANENT_SESSION_LIFETIME=datetime.timedelta(hours=10))
if os.environ.get("TRUST_PROXY") == "1":                                       # detrás de PythonAnywhere u otro proxy
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
INACTIVIDAD = 2 * 3600
LIMITADOS = ("profesor", "delegado")      # no ven solvencia ni datos del representante
ROLES = ("presidente", "administrador", "finanzas", "profesor", "delegado", "representante")
DUMMY_HASH = generate_password_hash(secrets.token_hex(8))                       # iguala el tiempo de respuesta si el usuario no existe


# ---------- Base de datos y utilidades ----------
def hoy():
    return datetime.datetime.now(ZONA).date()


def db():
    if "db" not in g:
        g.db = basedatos.connect()
    return g.db


@app.teardown_appcontext
def cerrar(_):
    c = g.pop("db", None)
    if c:
        c.close()


def rows(sql, args=()):
    return [dict(r) for r in db().execute(sql, args).fetchall()]


def one(sql, args=()):
    r = db().execute(sql, args).fetchone()
    return dict(r) if r else None


class ApiError(Exception):
    def __init__(self, msg, code=400, **extra):
        self.msg, self.code, self.extra = msg, code, extra


@app.errorhandler(ApiError)
def _api_error(e):
    return jsonify(error=e.msg, **e.extra), e.code


@app.errorhandler(basedatos.IntegrityError)
def _integridad(e):
    return jsonify(error="Ese dato ya existe o no es válido"), 400


@app.errorhandler(Exception)
def _otro(e):
    if isinstance(e, HTTPException):
        if request.path.startswith("/api/"):
            msg = {404: "No encontrado", 405: "Método no permitido", 413: "El archivo es demasiado grande"}.get(e.code, e.name)
            return jsonify(error=msg), e.code
        return e
    log.exception("Error no controlado en %s", request.path)                    # el detalle queda en el registro, no en la respuesta
    return jsonify(error="Error interno del servidor"), 500


def cliente_ip():
    return request.remote_addr or "?"


def audit(accion, detalle=None, usuario=None):
    u = session.get("u") or {}
    db().execute("INSERT INTO auditoria(usuario_id,usuario,accion,detalle,ip) VALUES (?,?,?,?,?)",
                 (u.get("id"), usuario or u.get("usuario"), accion, (detalle or "")[:300], cliente_ip()))
    db().commit()


# ---------- Validación ----------
def body():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise ApiError("Solicitud inválida")
    return d


def txt(d, k, mx=100, req=True, label=None, multi=False):
    v = d.get(k)
    if v is None or (isinstance(v, str) and not v.strip()):
        if req:
            raise ApiError(f"Completa el campo: {label or k}")
        return None
    if not isinstance(v, str):
        raise ApiError(f"Dato inválido: {label or k}")
    v = v.strip() if multi else " ".join(v.split())
    if len(v) > mx:
        raise ApiError(f"«{label or k}» es demasiado largo (máximo {mx} caracteres)")
    return v


def entero(v, label="dato"):
    if isinstance(v, bool):
        raise ApiError(f"Dato inválido: {label}")
    try:
        return int(v)
    except (TypeError, ValueError):
        raise ApiError(f"Dato inválido: {label}")


def f_fecha(v, label="fecha"):
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise ApiError(f"Fecha inválida: {label}")
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        raise ApiError(f"Fecha inválida: {label}")
    return v


def f_hora(v):
    if not isinstance(v, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
        raise ApiError("Hora inválida (use HH:MM)")
    return v


def f_cedula(v):
    v = str(v or "").strip().upper().replace(" ", "")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{4,19}", v):
        raise ApiError("Cédula inválida (ejemplo: V-12345678)")
    return v


def f_telefono(v):
    if v in (None, ""):
        return None
    if not isinstance(v, str) or not re.fullmatch(r"[0-9+()\-\s]{7,20}", v.strip()):
        raise ApiError("Teléfono inválido")
    return v.strip()


def cat_valida(cid):
    if not one("SELECT 1 x FROM categorias WHERE id=?", (cid,)):
        raise ApiError("La categoría no existe")
    return cid


COMUNES = {"12345678", "123456789", "password", "password1", "contraseña", "estrella2026", "estrella123", "admin123", "qwerty123", "abcdefgh", "11111111", "abc12345"}


def validar_clave(c, usuario=""):
    if not isinstance(c, str) or len(c) < 8:
        raise ApiError("La clave debe tener al menos 8 caracteres")
    if len(c) > 128:
        raise ApiError("La clave es demasiado larga")
    if not re.search(r"[A-Za-z]", c) or not re.search(r"\d", c):
        raise ApiError("La clave debe incluir letras y números")
    if c.lower() in COMUNES or (usuario and len(usuario) >= 3 and usuario.lower() in c.lower()):
        raise ApiError("Esa clave es demasiado común o contiene el nombre de usuario")


def like(q):
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


_hits = defaultdict(deque)


def limitar(clave, n, ventana=60):
    ahora = time.time(); q = _hits[clave]
    while q and q[0] < ahora - ventana:
        q.popleft()
    if len(q) >= n:
        raise ApiError("Demasiadas solicitudes. Espera un momento.", 429)
    q.append(ahora)
    if len(_hits) > 5000:
        _hits.clear()


# ---------- Seguridad de la petición ----------
@app.before_request
def _seguridad():
    if request.path.startswith("/static/"):
        return
    if "u" in session:
        ahora = time.time()
        if ahora - session.get("t", 0) > INACTIVIDAD:
            session.clear()
        elif ahora - session.get("t", 0) > 60:
            session["t"] = ahora
        if "u" in session and request.path.startswith("/api/"):             # cuenta desactivada o clave cambiada: la sesión deja de valer
            r = one("SELECT activo, clave_hash FROM usuarios WHERE id=?", (session["u"]["id"],))
            if not r or r["activo"] != 1 or r["clave_hash"][-16:] != session["u"].get("ver"):
                session.clear()
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
        origen = request.headers.get("Origin")
        if origen and urlparse(origen).netloc != request.host:
            raise ApiError("Origen no permitido", 403)
        if "u" in session:                                       # token CSRF obligatorio para toda acción con sesión
            if not hmac.compare_digest(request.headers.get("X-CSRF-Token", ""), session.get("csrf", "-")):
                raise ApiError("Sesión no válida. Recarga la página e inténtalo de nuevo.", 403)


@app.after_request
def _cabeceras(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    r.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    r.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
                                            "font-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    if request.is_secure:
        r.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.path.startswith("/api/") and "Cache-Control" not in r.headers:
        r.headers["Cache-Control"] = "no-store"
    return r


def need(*roles, pendiente=False):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            u = session.get("u")
            if not u:
                return jsonify(error="Inicia sesión"), 401
            if u.get("cambiar_clave") and not pendiente:
                return jsonify(error="Debes cambiar tu clave antes de continuar", cambiar_clave=True), 403
            if roles and u["rol"] not in roles:
                return jsonify(error="No tienes permiso para esto"), 403
            return f(*a, **k)
        return w
    return deco


def pagina(nombre, **cab):
    r = send_from_directory(app.static_folder, nombre, **cab)
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.get("/")
def inicio():
    return pagina("index.html")


@app.get("/healthz")
def salud():
    one("SELECT 1 AS ok")
    return jsonify(ok=True)


@app.get("/sw.js")
def sw():
    r = pagina("sw.js", mimetype="application/javascript")
    r.headers["Service-Worker-Allowed"] = "/"
    return r


@app.get("/manifest.webmanifest")
def manifiesto():
    return pagina("manifest.webmanifest", mimetype="application/manifest+json")


@app.get("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")


@app.get("/api/config")
def config():
    return jsonify(demo=os.environ.get("DEMO_MODE") == "1")


# ---------- Sesión ----------
def payload():
    u = dict(session["u"]); u["csrf"] = session["csrf"]
    return u


@app.post("/api/login")
def login():
    d = body()
    usuario = str(d.get("usuario", "")).strip().lower()[:60]
    clave = str(d.get("clave", ""))[:200]
    ahora = time.time()
    c = db()
    n_u = c.execute("SELECT COUNT(*) n FROM login_intentos WHERE clave=? AND ts>?", ("u:" + usuario, ahora - 900)).fetchone()["n"]
    n_ip = c.execute("SELECT COUNT(*) n FROM login_intentos WHERE clave=? AND ts>?", ("ip:" + cliente_ip(), ahora - 900)).fetchone()["n"]
    if n_u >= 5 or n_ip >= 40:
        audit("login_bloqueado", usuario, usuario)
        raise ApiError("Demasiados intentos fallidos. Espera 15 minutos e inténtalo de nuevo.", 429)
    r = one("SELECT * FROM usuarios WHERE usuario=?", (usuario,))
    ok = check_password_hash(r["clave_hash"] if r else DUMMY_HASH, clave) and r is not None and r["activo"] == 1
    if not ok:
        c.execute("INSERT INTO login_intentos(clave,ts) VALUES (?,?)", ("u:" + usuario, ahora))
        c.execute("INSERT INTO login_intentos(clave,ts) VALUES (?,?)", ("ip:" + cliente_ip(), ahora))
        c.execute("DELETE FROM login_intentos WHERE ts<?", (ahora - 3600,))
        c.commit()
        audit("login_fallido", usuario, usuario)
        raise ApiError("Usuario o clave incorrectos", 401)
    c.execute("DELETE FROM login_intentos WHERE clave=?", ("u:" + usuario,)); c.commit()
    session.clear()                                                           # evita la fijación de sesión
    session.permanent = True
    session["u"] = {"id": r["id"], "usuario": r["usuario"], "nombre": r["nombre"], "rol": "presidente" if r["rol"] == "administrador" else r["rol"],
                    "cargo": r["cargo"], "ver": r["clave_hash"][-16:], "categoria_id": r["categoria_id"], "representante_id": r["representante_id"], "cambiar_clave": bool(r["cambiar_clave"])}
    session["csrf"] = secrets.token_urlsafe(24); session["t"] = ahora
    audit("login", None)
    return jsonify(payload())


@app.post("/api/logout")
def logout():
    if "u" in session:
        audit("logout")
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
def me():
    return jsonify(payload() if "u" in session else None)


@app.post("/api/clave")
@need(pendiente=True)
def cambiar_clave():
    d = body(); u = session["u"]
    r = one("SELECT clave_hash FROM usuarios WHERE id=?", (u["id"],))
    if not check_password_hash(r["clave_hash"], str(d.get("actual", ""))):
        raise ApiError("La clave actual no es correcta")
    nueva = d.get("nueva", "")
    validar_clave(nueva, u["usuario"])
    if nueva == d.get("actual"):
        raise ApiError("La nueva clave debe ser distinta de la actual")
    nuevo = generate_password_hash(nueva)
    db().execute("UPDATE usuarios SET clave_hash=?, cambiar_clave=0 WHERE id=?", (nuevo, u["id"]))
    db().commit()
    u["cambiar_clave"] = False; u["ver"] = nuevo[-16:]; session["u"] = u
    audit("clave_cambiada")
    return jsonify(ok=True)


# ---------- Categorías ----------
@app.get("/api/categorias")
@need()
def categorias():
    return jsonify(rows("SELECT * FROM categorias ORDER BY nombre"))


@app.post("/api/categorias")
@need("presidente")
def nueva_categoria():
    nombre = txt(body(), "nombre", 30, label="nombre")
    cid = db().execute("INSERT INTO categorias(nombre) VALUES (?)", (nombre,)).lastrowid
    db().commit(); audit("categoria_creada", nombre)
    return jsonify(id=cid), 201


@app.delete("/api/categorias/<int:cid>")
@need("presidente")
def borrar_categoria(cid):
    uso = one("SELECT (SELECT COUNT(*) FROM atletas WHERE categoria_id=?)+(SELECT COUNT(*) FROM eventos WHERE categoria_id=?)+"
              "(SELECT COUNT(*) FROM usuarios WHERE categoria_id=?)+(SELECT COUNT(*) FROM avisos WHERE categoria_id=?) n", (cid,) * 4)["n"]
    if uso:
        raise ApiError("No se puede eliminar: la categoría tiene atletas, eventos, avisos o usuarios asociados")
    db().execute("DELETE FROM categorias WHERE id=?", (cid,)); db().commit(); audit("categoria_eliminada", str(cid))
    return jsonify(ok=True)


# ---------- Nómina y ficha ----------
SQL_ATLETA = """SELECT a.id, a.nombre, a.apellido, a.fecha_nacimiento, a.fecha_inscripcion, a.categoria_id, c.nombre categoria,
                       a.estado_solvencia, a.observacion, a.actualizado_en, a.codigo_qr, a.foto_version,
                       r.nombre representante, r.cedula, r.telefono, uu.nombre actualizado_por, a.representante_id
                FROM atletas a JOIN categorias c ON c.id=a.categoria_id
                LEFT JOIN representantes r ON r.id=a.representante_id
                LEFT JOIN usuarios uu ON uu.id=a.actualizado_por"""


def limpiar(a, u):
    a["carnet"] = f"LE-{a['id']:04d}"
    if u["rol"] in LIMITADOS:
        for k in ("estado_solvencia", "observacion", "cedula", "telefono", "representante", "actualizado_por", "actualizado_en", "codigo_qr"):
            a.pop(k, None)
    a.pop("representante_id", None)
    return a


def atleta_permitido(aid):
    u = session["u"]
    a = one(SQL_ATLETA + " WHERE a.id=? AND a.activo=1", (aid,))
    if a and u["rol"] == "representante" and a["representante_id"] != u["representante_id"]:
        return None
    return a


@app.get("/api/atletas")
@need()
def atletas():
    u = session["u"]
    q = like(str(request.args.get("q", "")).strip()[:60])
    sql = SQL_ATLETA + " WHERE a.activo=1 AND (a.nombre||' '||a.apellido LIKE ? ESCAPE '\\' OR r.cedula LIKE ? ESCAPE '\\' OR r.nombre LIKE ? ESCAPE '\\')"
    args = [q, q, q]
    if u["rol"] == "representante":
        sql += " AND a.representante_id=?"; args.append(u["representante_id"])
    cat, sol = request.args.get("categoria"), request.args.get("solvencia")
    if cat:
        sql += " AND c.id=?"; args.append(entero(cat, "categoría"))
    if sol and u["rol"] not in LIMITADOS:
        if sol not in ("solvente", "pendiente"):
            raise ApiError("Filtro de solvencia inválido")
        sql += " AND a.estado_solvencia=?"; args.append(sol)
    return jsonify([limpiar(a, u) for a in rows(sql + " ORDER BY c.nombre, a.apellido, a.nombre", args)])


@app.get("/api/atletas/<int:aid>")
@need()
def ficha(aid):
    u = session["u"]
    a = atleta_permitido(aid)
    if not a:
        return jsonify(error="Atleta no encontrado"), 404
    desde = str(hoy() - datetime.timedelta(days=30))
    s = one("SELECT COUNT(*) registros, COALESCE(SUM(presente),0) presentes FROM asistencia WHERE atleta_id=? AND fecha>=?", (aid, desde))
    url = f"{base_url()}/v/{a['codigo_qr']}"
    f = limpiar(a, u); f["asistencia"] = s
    if u["rol"] not in LIMITADOS:
        f["verificar_url"] = url
    return jsonify(f)


def base_url():
    return BASE_URL_ENV or request.host_url.rstrip("/")


@app.get("/api/atletas/<int:aid>/qr.svg")
@need("presidente", "finanzas", "representante")
def qr_svg(aid):
    a = atleta_permitido(aid)
    if not a:
        return jsonify(error="No encontrado"), 404
    return Response(qr.svg(f"{base_url()}/v/{a['codigo_qr']}"), mimetype="image/svg+xml", headers={"Cache-Control": "private, no-cache"})


def procesar_foto(datos):
    if Image:                                                                # re-codifica: elimina EXIF (ubicación) y cualquier contenido oculto
        try:
            Image.open(io.BytesIO(datos)).verify()
            im = Image.open(io.BytesIO(datos))
            if im.format != "JPEG" or im.width > 5000 or im.height > 5000:
                raise ValueError
            im = im.convert("RGB"); im.thumbnail((600, 600))
            out = io.BytesIO(); im.save(out, "JPEG", quality=85, optimize=True)
            return out.getvalue()
        except Exception:
            raise ApiError("La imagen no es un JPEG válido")
    if not (datos.startswith(b"\xff\xd8\xff") and datos.rstrip(b"\x00").endswith(b"\xff\xd9")):
        raise ApiError("La foto debe ser un JPEG válido")
    return datos


@app.get("/api/atletas/<int:aid>/foto")
@need()
def ver_foto(aid):
    a = atleta_permitido(aid)
    f = one("SELECT datos FROM fotos WHERE atleta_id=?", (aid,)) if a and a["foto_version"] else None
    if not f:
        return jsonify(error="Sin foto"), 404
    r = Response(bytes(f["datos"]), mimetype="image/jpeg")
    r.set_etag(f"{aid}-{a['foto_version']}")
    r.headers["Cache-Control"] = "private, no-cache"
    return r.make_conditional(request)


@app.post("/api/atletas/<int:aid>/foto")
@need("presidente", "finanzas", "profesor")
def subir_foto(aid):
    at = one("SELECT categoria_id FROM atletas WHERE id=? AND activo=1", (aid,))
    if not at:
        return jsonify(error="Atleta no encontrado"), 404
    u = session["u"]
    if u["rol"] == "profesor" and at["categoria_id"] != u["categoria_id"]:
        return jsonify(error="Solo puedes subir fotos de atletas de tu categoría"), 403
    try:
        datos = base64.b64decode(str(body().get("imagen", "")).split(",")[-1], validate=True)
    except Exception:
        raise ApiError("Imagen inválida")
    if len(datos) > 400_000:
        raise ApiError("La foto es demasiado grande (máximo 400 KB)")
    datos = procesar_foto(datos)
    db().execute("INSERT INTO fotos(atleta_id,datos) VALUES (?,?) ON CONFLICT(atleta_id) DO UPDATE SET datos=excluded.datos", (aid, basedatos.psycopg2.Binary(datos)))
    db().execute("UPDATE atletas SET foto_version=foto_version+1 WHERE id=?", (aid,)); db().commit()
    audit("foto_subida", f"atleta {aid}")
    return jsonify(foto_version=one("SELECT foto_version v FROM atletas WHERE id=?", (aid,))["v"])


@app.delete("/api/atletas/<int:aid>/foto")
@need("presidente", "finanzas")
def quitar_foto(aid):
    db().execute("DELETE FROM fotos WHERE atleta_id=?", (aid,))
    db().execute("UPDATE atletas SET foto_version=0 WHERE id=?", (aid,)); db().commit()
    audit("foto_eliminada", f"atleta {aid}")
    return jsonify(ok=True)


def datos_atleta(d):
    """El representante es OPCIONAL: se registra con nombre + cédula, o ninguno de los dos.
    El profesor no gestiona datos del representante (no puede verlos), así que se ignoran si los envía."""
    u = session["u"]
    rep = txt(d, "representante", 80, req=False, label="representante")
    ced = f_cedula(d.get("cedula")) if str(d.get("cedula") or "").strip() else None
    tel = f_telefono(d.get("telefono"))
    if u["rol"] == "profesor":
        rep = ced = tel = None
    elif bool(rep) != bool(ced):
        raise ApiError("Para registrar al representante indica su nombre y su cédula (o deja ambos vacíos)")
    elif tel and not rep:
        raise ApiError("El teléfono es del representante: indica también su nombre y su cédula")
    return (txt(d, "nombre", 40), txt(d, "apellido", 40), f_fecha(d["fecha_nacimiento"], "nacimiento") if d.get("fecha_nacimiento") else None,
            cat_permitida(u, d.get("categoria_id")), rep, tel, ced)


def representante_id(con, rep, ced, tel):
    """Devuelve el id del representante (lo crea si no existe); None si no se indicó ninguno."""
    if not ced:
        return None
    r = con.execute("SELECT id FROM representantes WHERE cedula=?", (ced,)).fetchone()
    return r["id"] if r else con.execute("INSERT INTO representantes(nombre,cedula,telefono) VALUES (?,?,?)", (rep, ced, tel)).lastrowid


@app.post("/api/atletas")
@need("presidente", "finanzas", "profesor")
def nuevo_atleta():
    d = body(); nombre, apellido, nac, cat, rep, tel, ced = datos_atleta(d)
    con = db()
    rid = representante_id(con, rep, ced, tel)
    aid = con.execute("INSERT INTO atletas(nombre,apellido,fecha_nacimiento,categoria_id,representante_id,codigo_qr,actualizado_por,actualizado_en) "
                      "VALUES (?,?,?,?,?,?,?,datetime('now','localtime'))", (nombre, apellido, nac, cat, rid, secrets.token_urlsafe(8), session["u"]["id"])).lastrowid
    con.commit(); audit("atleta_creado", f"{aid} {nombre} {apellido}")
    return jsonify(id=aid), 201


@app.put("/api/atletas/<int:aid>")
@need("presidente", "finanzas")
def editar_atleta(aid):
    a = one("SELECT representante_id FROM atletas WHERE id=? AND activo=1", (aid,))
    if not a:
        return jsonify(error="No existe"), 404
    nombre, apellido, nac, cat, rep, tel, ced = datos_atleta(body())
    con = db()
    con.execute("UPDATE atletas SET nombre=?, apellido=?, fecha_nacimiento=?, categoria_id=? WHERE id=?", (nombre, apellido, nac, cat, aid))
    if a["representante_id"]:
        if rep:
            con.execute("UPDATE representantes SET nombre=?, telefono=? WHERE id=?", (rep, tel, a["representante_id"]))
    else:   # atleta sin representante: se le puede asignar más adelante
        rid = representante_id(con, rep, ced, tel)
        if rid:
            con.execute("UPDATE atletas SET representante_id=? WHERE id=?", (rid, aid))
    con.commit(); audit("atleta_editado", str(aid))
    return jsonify(ok=True)


@app.patch("/api/atletas/<int:aid>/solvencia")
@need("presidente", "finanzas")
def solvencia(aid):
    d = body()
    if d.get("estado") not in ("solvente", "pendiente"):
        raise ApiError("Estado inválido")
    if not one("SELECT 1 x FROM atletas WHERE id=? AND activo=1", (aid,)):
        return jsonify(error="No existe"), 404
    db().execute("UPDATE atletas SET estado_solvencia=?, observacion=?, actualizado_por=?, actualizado_en=datetime('now','localtime') WHERE id=?",
                 (d["estado"], txt(d, "observacion", 200, False, "observación"), session["u"]["id"], aid))
    db().commit(); audit("solvencia", f"atleta {aid} → {d['estado']}")
    return jsonify(ok=True)


@app.patch("/api/atletas/<int:aid>/baja")
@need("presidente")
def baja(aid):
    db().execute("UPDATE atletas SET activo=0 WHERE id=?", (aid,)); db().commit(); audit("atleta_baja", str(aid))
    return jsonify(ok=True)


# ---------- Verificación pública (destino del QR) ----------
def datos_publicos(codigo):
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", codigo):
        return None
    return one("""SELECT a.nombre, a.apellido, c.nombre categoria, a.estado_solvencia, a.actualizado_en, a.id
                  FROM atletas a JOIN categorias c ON c.id=a.categoria_id WHERE a.codigo_qr=? AND a.activo=1""", (codigo,))


@app.get("/api/verificar/<codigo>")
def verificar_json(codigo):
    limitar("v:" + cliente_ip(), 60)
    a = datos_publicos(codigo)
    return (jsonify({k: a[k] for k in ("nombre", "apellido", "categoria", "estado_solvencia")}), 200) if a else (jsonify(error="Carnet no válido"), 404)


@app.get("/v/<codigo>")
def verificar(codigo):
    limitar("v:" + cliente_ip(), 60)
    a = datos_publicos(codigo); e = html.escape
    if a:
        ok = a["estado_solvencia"] == "solvente"
        cuerpo = (f'<div class="av">{e(a["nombre"][:1] + a["apellido"][:1])}</div><h1>{e(a["nombre"])} {e(a["apellido"])}</h1>'
                  f'<p class="cat">Categoría {e(a["categoria"])} · Carnet LE-{a["id"]:04d}</p>'
                  f'<div class="est {"ok" if ok else "mal"}">{"SOLVENTE" if ok else "PENDIENTE"}</div><p class="fe">Actualizado: {e(a["actualizado_en"] or "—")}</p>')
    else:
        cuerpo = '<div class="est mal">CARNET NO VÁLIDO</div><p class="fe">Este código no existe o el atleta fue dado de baja.</p>'
    pag = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Verificación de carnet · La Estrella</title><link rel="icon" href="/static/img/favicon.png"><style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d130b;font-family:Arial,sans-serif;color:#fff;padding:16px}}
.c{{width:100%;max-width:360px;background:#16200f;border:1px solid #2c4020;border-radius:18px;padding:26px 22px;text-align:center}}
.c img{{height:84px;margin-bottom:12px}}.av{{width:76px;height:76px;border-radius:50%;background:#8bd21f;color:#0d130b;font-size:28px;font-weight:700;display:grid;place-items:center;margin:0 auto 12px}}
h1{{font-size:22px;margin:6px 0}}.cat{{color:#a9b8a0;margin:0 0 18px;font-size:14px}}
.est{{display:inline-block;padding:10px 22px;border-radius:999px;font-weight:700;letter-spacing:.08em}}.ok{{background:#8bd21f;color:#0d130b}}.mal{{background:#ffd9d5;color:#8c1d18}}
.fe{{color:#7f9f76;font-size:12px;margin-top:16px}}</style></head><body><div class="c"><img src="/static/img/logo.png" alt="La Estrella Futsal">{cuerpo}</div></body></html>"""
    return Response(pag, mimetype="text/html")


# ---------- Calendario y avisos ----------
FILTRO_REP = " AND (x.categoria_id IS NULL OR x.categoria_id IN (SELECT categoria_id FROM atletas WHERE representante_id=?))"
TIPOS = ("entrenamiento", "partido", "torneo", "otro")


@app.get("/api/eventos")
@need()
def eventos():
    u = session["u"]
    desde = f_fecha(request.args["desde"], "desde") if request.args.get("desde") else str(hoy())
    hasta = f_fecha(request.args["hasta"], "hasta") if request.args.get("hasta") else "2999-12-31"
    sql = ("SELECT x.*, COALESCE(c.nombre,'Todas') categoria FROM eventos x LEFT JOIN categorias c ON c.id=x.categoria_id WHERE x.fecha>=? AND x.fecha<=?")
    args = [desde, hasta]
    if u["rol"] == "representante":
        sql += FILTRO_REP; args.append(u["representante_id"])
    return jsonify(rows(sql + " ORDER BY x.fecha, x.hora LIMIT 500", args))


def crear_aviso(titulo, mensaje, categoria_id, evento_id):
    db().execute("INSERT INTO avisos(categoria_id,evento_id,titulo,mensaje,creado_por) VALUES (?,?,?,?,?)",
                 (categoria_id, evento_id, titulo[:100], mensaje[:500], session["u"]["id"]))


def cat_del_usuario(d):
    u = session["u"]
    if u["rol"] == "profesor" and u["categoria_id"]:
        return u["categoria_id"]
    cid = d.get("categoria_id")
    return cat_valida(entero(cid, "categoría")) if cid not in (None, "") else None


@app.post("/api/eventos")
@need("presidente", "profesor")
def nuevo_evento():
    d = body(); cat = cat_del_usuario(d)
    tipo = d.get("tipo", "otro")
    if tipo not in TIPOS:
        raise ApiError("Tipo de evento inválido")
    titulo, lugar = txt(d, "titulo", 80, label="título"), txt(d, "lugar", 100)
    fecha, hora = f_fecha(d.get("fecha")), f_hora(d.get("hora"))
    eid = db().execute("INSERT INTO eventos(categoria_id,tipo,titulo,fecha,hora,lugar,uniforme,como_llegar,creado_por) VALUES (?,?,?,?,?,?,?,?,?)",
                       (cat, tipo, titulo, fecha, hora, lugar, txt(d, "uniforme", 80, False), txt(d, "como_llegar", 160, False, "cómo llegar"), session["u"]["id"])).lastrowid
    crear_aviso("Nuevo evento: " + titulo, f"{fecha} a las {hora} en {lugar}.", cat, eid)
    db().commit(); audit("evento_creado", titulo)
    return jsonify(id=eid), 201


@app.patch("/api/eventos/<int:eid>")
@need("presidente", "profesor")
def cambiar_evento(eid):
    d = body(); u = session["u"]
    ev = one("SELECT * FROM eventos WHERE id=?", (eid,))
    if not ev:
        return jsonify(error="No existe"), 404
    if u["rol"] == "profesor" and u["categoria_id"] and ev["categoria_id"] != u["categoria_id"]:
        raise ApiError("Solo puedes modificar eventos de tu categoría", 403)
    estado = d.get("estado", "cambiado")
    if estado not in ("cambiado", "suspendido"):
        raise ApiError("Estado inválido")
    fecha, hora = f_fecha(d.get("fecha", ev["fecha"])), f_hora(d.get("hora", ev["hora"]))
    db().execute("UPDATE eventos SET estado=?, fecha=?, hora=? WHERE id=?", (estado, fecha, hora, eid))
    msg = "SUSPENDIDO" if estado == "suspendido" else f"Nueva fecha: {fecha} a las {hora}"
    nota = txt(d, "nota", 200, False)
    crear_aviso(f"{ev['titulo']}: {msg}", f"{ev['titulo']} — {msg}." + (f" {nota}" if nota else ""), ev["categoria_id"], eid)
    db().commit(); audit("evento_" + estado, ev["titulo"])
    return jsonify(ok=True)


@app.get("/api/avisos")
@need()
def avisos():
    u = session["u"]
    sql = "SELECT x.*, COALESCE(c.nombre,'Todas') categoria FROM avisos x LEFT JOIN categorias c ON c.id=x.categoria_id WHERE 1=1"
    args = []
    if u["rol"] == "representante":
        sql += FILTRO_REP; args.append(u["representante_id"])
    limite = min(max(entero(request.args.get("limite", 20), "límite"), 1), 100)
    return jsonify(rows(sql + " ORDER BY x.id DESC LIMIT ?", args + [limite]))


@app.post("/api/avisos")
@need("presidente", "profesor")
def nuevo_aviso():
    d = body()
    crear_aviso(txt(d, "titulo", 100, label="título"), txt(d, "mensaje", 500, label="mensaje", multi=True), cat_del_usuario(d), None)
    db().commit(); audit("aviso_creado", str(d.get("titulo"))[:60])
    return jsonify(ok=True), 201


# ---------- Asistencia ----------
def cat_permitida(u, cat):
    if u["rol"] in LIMITADOS and u["categoria_id"]:
        return u["categoria_id"]
    return cat_valida(entero(cat, "categoría"))


@app.get("/api/asistencia")
@need("presidente", "profesor", "delegado")
def asistencia():
    cat = cat_permitida(session["u"], request.args.get("categoria"))
    return jsonify(rows("""SELECT a.id atleta_id, a.nombre||' '||a.apellido atleta, a.nombre, a.apellido, s.presente
                           FROM atletas a LEFT JOIN asistencia s ON s.atleta_id=a.id AND s.fecha=?
                           WHERE a.activo=1 AND a.categoria_id=? ORDER BY a.apellido, a.nombre""", (f_fecha(request.args.get("fecha")), cat)))


@app.post("/api/asistencia")
@need("presidente", "profesor", "delegado")
def guardar_asistencia():
    d = body(); u = session["u"]
    fecha = f_fecha(d.get("fecha"))
    if fecha > str(hoy()):
        raise ApiError("No se puede registrar asistencia de fechas futuras")
    items = d.get("items")
    if not isinstance(items, list) or not items or len(items) > 400:
        raise ApiError("Lista de asistencia inválida")
    if u["rol"] in LIMITADOS and u["categoria_id"]:
        permitidos = {r["id"] for r in rows("SELECT id FROM atletas WHERE activo=1 AND categoria_id=?", (u["categoria_id"],))}
    else:
        permitidos = {r["id"] for r in rows("SELECT id FROM atletas WHERE activo=1")}
    for it in items:
        if not isinstance(it, dict) or entero(it.get("atleta_id"), "atleta") not in permitidos:
            raise ApiError("Hay atletas que no puedes registrar", 403)
    for it in items:
        db().execute("INSERT INTO asistencia(atleta_id,fecha,presente,registrado_por) VALUES (?,?,?,?) "
                     "ON CONFLICT(atleta_id,fecha) DO UPDATE SET presente=excluded.presente, registrado_por=excluded.registrado_por",
                     (int(it["atleta_id"]), fecha, 1 if it.get("presente") is True else 0, u["id"]))
    db().commit(); audit("asistencia", f"{fecha} ({len(items)} atletas)")
    return jsonify(ok=True)


# ---------- Reportes y panel ----------
@app.get("/api/reporte/asistencia")
@need("presidente", "profesor")
def rep_asistencia():
    cat = cat_permitida(session["u"], request.args.get("categoria"))
    mes = request.args.get("mes", "")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mes):
        raise ApiError("Mes inválido")
    return jsonify(rows("""SELECT a.id, a.nombre||' '||a.apellido atleta, COUNT(s.id) registros, COALESCE(SUM(s.presente),0) presentes
                           FROM atletas a LEFT JOIN asistencia s ON s.atleta_id=a.id AND substr(s.fecha,1,7)=?
                           WHERE a.activo=1 AND a.categoria_id=? GROUP BY a.id ORDER BY presentes DESC, a.apellido""", (mes, cat)))


@app.get("/api/reporte/solvencia")
@need("presidente", "finanzas")
def rep_solvencia():
    return jsonify(rows("""SELECT c.nombre categoria, COUNT(*) total, SUM(CASE WHEN a.estado_solvencia='solvente' THEN 1 ELSE 0 END) solventes, SUM(CASE WHEN a.estado_solvencia='pendiente' THEN 1 ELSE 0 END) pendientes
                           FROM atletas a JOIN categorias c ON c.id=a.categoria_id WHERE a.activo=1 GROUP BY c.id ORDER BY c.nombre"""))


@app.get("/api/dashboard")
@need("presidente", "finanzas", "profesor", "delegado")
def dashboard():
    u = session["u"]; hoy_txt = str(hoy())
    cat = u["categoria_id"] if u["rol"] in LIMITADOS else None
    filtro, arg = (" AND a.categoria_id=?", [cat]) if cat else ("", [])
    t = one("SELECT COUNT(*) total, COALESCE(SUM(CASE WHEN estado_solvencia='solvente' THEN 1 ELSE 0 END),0) solventes, COALESCE(SUM(CASE WHEN estado_solvencia='pendiente' THEN 1 ELSE 0 END),0) pendientes FROM atletas a WHERE activo=1" + filtro, arg)
    desde = str(hoy() - datetime.timedelta(days=30))
    s = one("SELECT COUNT(*) r, COALESCE(SUM(s.presente),0) p FROM asistencia s JOIN atletas a ON a.id=s.atleta_id WHERE s.fecha>=?" + filtro, [desde] + arg)
    out = {"total": t["total"], "asistencia_pct": round(100 * s["p"] / s["r"]) if s["r"] else None,
           "proximos": rows("SELECT x.*, COALESCE(c.nombre,'Todas') categoria FROM eventos x LEFT JOIN categorias c ON c.id=x.categoria_id WHERE x.fecha>=? ORDER BY x.fecha,x.hora LIMIT 5", [hoy_txt]),
           "avisos": rows("SELECT x.*, COALESCE(c.nombre,'Todas') categoria FROM avisos x LEFT JOIN categorias c ON c.id=x.categoria_id ORDER BY x.id DESC LIMIT 4")}
    if u["rol"] in ("presidente", "finanzas"):
        out |= {"solventes": t["solventes"], "pendientes": t["pendientes"], "por_categoria": rep_solvencia().json,
                "morosos": rows("SELECT a.id, a.nombre, a.apellido, c.nombre categoria FROM atletas a JOIN categorias c ON c.id=a.categoria_id WHERE a.activo=1 AND a.estado_solvencia='pendiente' ORDER BY c.nombre, a.apellido LIMIT 6")}
    return jsonify(out)


# ---------- Usuarios y auditoría (solo administración) ----------
@app.get("/api/usuarios")
@need("presidente")
def usuarios():
    return jsonify(rows("""SELECT u.id, u.nombre, u.usuario, u.rol, u.cargo, u.activo, u.cambiar_clave, c.nombre categoria, r.nombre representante
                           FROM usuarios u LEFT JOIN categorias c ON c.id=u.categoria_id LEFT JOIN representantes r ON r.id=u.representante_id ORDER BY u.activo DESC, u.rol, u.nombre"""))


@app.post("/api/usuarios")
@need("presidente")
def nuevo_usuario():
    d = body()
    usuario = txt(d, "usuario", 30).lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", usuario):
        raise ApiError("Usuario: 3 a 30 caracteres (letras minúsculas, números, punto, guion o guion bajo)")
    rol = d.get("rol")
    if rol not in ROLES:
        raise ApiError("Rol inválido")
    validar_clave(d.get("clave"), usuario)
    cat, rep = None, None
    if rol in LIMITADOS:
        cat = cat_valida(entero(d.get("categoria_id"), "categoría")) if d.get("categoria_id") not in (None, "") else None
    if rol == "representante":
        r = one("SELECT id FROM representantes WHERE cedula=?", (f_cedula(d.get("cedula")),))
        if not r:
            raise ApiError("No existe un representante con esa cédula. Registra primero a su atleta.")
        rep = r["id"]
    db().execute("INSERT INTO usuarios(nombre,usuario,clave_hash,rol,cargo,categoria_id,representante_id,cambiar_clave) VALUES (?,?,?,?,?,?,?,1)",
                 (txt(d, "nombre", 60), usuario, generate_password_hash(d["clave"]), rol, txt(d, "cargo", 60, False), cat, rep))
    db().commit(); audit("usuario_creado", f"{usuario} ({rol})")
    return jsonify(ok=True), 201


@app.patch("/api/usuarios/<int:uid>/clave")
@need("presidente")
def reset_clave(uid):
    d = body(); u = one("SELECT usuario FROM usuarios WHERE id=?", (uid,))
    if not u:
        return jsonify(error="No existe"), 404
    validar_clave(d.get("clave"), u["usuario"])
    db().execute("UPDATE usuarios SET clave_hash=?, cambiar_clave=1 WHERE id=?", (generate_password_hash(d["clave"]), uid))
    db().execute("DELETE FROM login_intentos WHERE clave=?", ("u:" + u["usuario"],))
    db().commit(); audit("clave_restablecida", u["usuario"])
    return jsonify(ok=True)


@app.patch("/api/usuarios/<int:uid>/activo")
@need("presidente")
def activar_usuario(uid):
    activo = 1 if body().get("activo") is True else 0
    u = one("SELECT usuario, rol, activo FROM usuarios WHERE id=?", (uid,))
    if not u:
        return jsonify(error="No existe"), 404
    if uid == session["u"]["id"] and not activo:
        raise ApiError("No puedes desactivar tu propia cuenta")
    if not activo and u["rol"] in ("presidente", "administrador") and one("SELECT COUNT(*) n FROM usuarios WHERE activo=1 AND rol IN ('presidente','administrador') AND id<>?", (uid,))["n"] == 0:
        raise ApiError("Debe quedar al menos un administrador activo")
    db().execute("UPDATE usuarios SET activo=? WHERE id=?", (activo, uid)); db().commit()
    audit("usuario_activado" if activo else "usuario_desactivado", u["usuario"])
    return jsonify(ok=True)


@app.get("/api/auditoria")
@need("presidente")
def auditoria():
    return jsonify(rows("SELECT momento, usuario, accion, detalle, ip FROM auditoria ORDER BY id DESC LIMIT ?", (min(max(entero(request.args.get("limite", 200)), 1), 500),)))


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
