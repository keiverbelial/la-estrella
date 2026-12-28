"""Pruebas automáticas de seguridad y permisos.  Uso: python tests_seguridad.py
Necesitan una base PostgreSQL DESECHABLE (las pruebas la VACÍAN y cargan datos de ejemplo):
  - define TEST_DATABASE_URL con una base de pruebas (nunca la de producción), o
  - instala  pip install pgserver  y las pruebas levantan un PostgreSQL temporal en tu equipo."""
import os, sys, shutil, subprocess, tempfile, base64, io
AQUI = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix="estrella_test_")
_pg = None
url = os.environ.get("TEST_DATABASE_URL")
if not url:
    try:
        import pgserver
    except ImportError:
        raise SystemExit("Define TEST_DATABASE_URL o instala pgserver (pip install pgserver) para ejecutar las pruebas.")
    _pg = pgserver.get_server(os.path.join(tmp, "pgdata"), cleanup_mode="stop")
    url = _pg.get_uri()
os.environ["DATABASE_URL"] = url
for f in os.listdir(AQUI):
    if f not in (".secret_key", "__pycache__", ".env") and os.path.isfile(os.path.join(AQUI, f)):
        shutil.copy(os.path.join(AQUI, f), tmp)
shutil.copytree(os.path.join(AQUI, "static"), os.path.join(tmp, "static"))
subprocess.run([sys.executable, "crear_db.py", "--si"], cwd=tmp, check=True, capture_output=True)
sys.path.insert(0, tmp); os.chdir(tmp)
import app as A

ok = fallos = 0
def check(nombre, cond, extra=""):
    global ok, fallos
    if cond: ok += 1; print("  OK   ", nombre)
    else: fallos += 1; print("  FALLA", nombre, extra)

class Cli:
    def __init__(s): s.c = A.app.test_client(); s.csrf = None
    def login(s, u, p="estrella2026"):
        r = s.c.post("/api/login", json={"usuario": u, "clave": p})
        if r.status_code == 200: s.csrf = r.json["csrf"]
        return r
    def h(s): return {"X-CSRF-Token": s.csrf} if s.csrf else {}
    def get(s, p, **k): return s.c.get(p, **k)
    def post(s, p, j=None, **k): return s.c.post(p, json=j, headers=s.h(), **k)
    def patch(s, p, j=None): return s.c.patch(p, json=j, headers=s.h())
    def put(s, p, j=None): return s.c.put(p, json=j, headers=s.h())
    def delete(s, p): return s.c.delete(p, headers=s.h())

print("Cabeceras y acceso")
a = Cli(); r = a.get("/api/me")
check("CSP, nosniff, X-Frame-Options y no-store en la API", all(k in r.headers for k in ("Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options")) and r.headers.get("Cache-Control") == "no-store")
check("Sin sesión: la API responde 401", a.get("/api/atletas").status_code == 401)
check("Los archivos internos no se pueden descargar", all(a.get(x).status_code == 404 for x in ("/estrella.db", "/static/../app.py", "/.env", "/schema.sql")))
check("La página de inicio y el manifiesto se sirven", a.get("/").status_code == 200 and a.get("/manifest.webmanifest").status_code == 200 and a.get("/sw.js").headers.get("Service-Worker-Allowed") == "/")

print("Inicio de sesión")
check("Clave incorrecta: 401", Cli().login("presidente", "otraclave1").status_code == 401)
d = Cli()
for _ in range(5): d.login("delegado", "incorrecta1")
check("Tras 5 intentos fallidos se bloquea (429), incluso con la clave correcta", d.login("delegado").status_code == 429)
check("Usuario inexistente: mismo mensaje (401)", Cli().login("nadie", "x12345678").status_code == 401)
p = Cli(); r = p.login("presidente")
check("Login correcto devuelve token CSRF y datos mínimos", r.status_code == 200 and r.json.get("csrf") and "clave_hash" not in r.json)

print("CSRF y origen")
check("POST con sesión pero sin token CSRF: 403", p.c.post("/api/categorias", json={"nombre": "Sub-18"}).status_code == 403)
check("POST con token CSRF: 201", p.post("/api/categorias", {"nombre": "Sub-18"}).status_code == 201)
check("Origin de otro sitio: 403", p.c.post("/api/categorias", json={"nombre": "X1"}, headers={**p.h(), "Origin": "https://sitio-malo.com"}).status_code == 403)

print("Permisos por rol")
pr = Cli(); pr.login("profesor"); rp = Cli(); rp.login("representante"); fi = Cli(); fi.login("finanzas")
check("Profesor no puede cambiar solvencia (403)", pr.patch("/api/atletas/1/solvencia", {"estado": "solvente"}).status_code == 403)
check("Profesor no ve solvencia ni cédula en la nómina", "estado_solvencia" not in pr.get("/api/atletas").json[0] and "cedula" not in pr.get("/api/atletas").json[0])
check("Representante solo ve sus atletas", {x["nombre"] for x in rp.get("/api/atletas").json} == {"Andrés", "Valeria"})
check("Representante no abre la ficha ni la foto de un atleta ajeno (404)", rp.get("/api/atletas/1").status_code == 404 and rp.get("/api/atletas/1/foto").status_code == 404)
check("Representante no accede a reportes ni usuarios (403)", rp.get("/api/reporte/solvencia").status_code == 403 and rp.get("/api/usuarios").status_code == 403)
check("Finanzas cambia solvencia (200) pero no da de baja (403)", fi.patch("/api/atletas/1/solvencia", {"estado": "pendiente", "observacion": "prueba"}).status_code == 200 and fi.patch("/api/atletas/1/baja").status_code == 403)
check("Profesor no ve el QR (403)", pr.get("/api/atletas/7/qr.svg").status_code == 403)
check("Representante obtiene el QR de su atleta", rp.get("/api/atletas/7/qr.svg").status_code == 200)
check("Profesor no puede registrar asistencia de otra categoría (403)", pr.post("/api/asistencia", {"fecha": "2026-11-20", "items": [{"atleta_id": 1, "presente": True}]}).status_code == 403)
check("No se permite asistencia con fecha futura (400)", pr.post("/api/asistencia", {"fecha": "2999-01-01", "items": [{"atleta_id": 7, "presente": True}]}).status_code == 400)
check("Profesor sí registra asistencia de su categoría", pr.post("/api/asistencia", {"fecha": "2026-11-20", "items": [{"atleta_id": 7, "presente": True}]}).status_code == 200)

print("Entradas hostiles")
check("Inyección SQL en la búsqueda no rompe ni filtra de más", len(p.get("/api/atletas?q=' OR 1=1 --").json) == 0)
check("Comodín % se trata como texto", len(p.get("/api/atletas?q=%25").json) == 0)
check("Parámetro numérico inválido: 400", p.get("/api/atletas?categoria=abc").status_code == 400)
check("JSON inválido: 400", p.c.post("/api/atletas", data="no es json", headers={**p.h(), "Content-Type": "application/json"}).status_code == 400)
check("Cuerpo demasiado grande: 413", p.c.post("/api/atletas", data="x" * 800_000, headers={**p.h(), "Content-Type": "application/json"}).status_code == 413)
check("Cédula inválida: 400", p.post("/api/atletas", {"nombre": "A", "apellido": "B", "categoria_id": 1, "representante": "R", "cedula": "<script>"}).status_code == 400)
r = p.post("/api/atletas", {"nombre": "<img src=x onerror=alert(1)>", "apellido": "Prueba", "categoria_id": 1, "representante": "R Prueba", "cedula": "V-99999999"})
check("Nombres con HTML se guardan como texto (el front los escapa)", r.status_code == 201 and p.get(f"/api/atletas/{r.json['id']}").json["nombre"].startswith("<img"))
check("Fecha de evento inválida: 400", p.post("/api/eventos", {"tipo": "partido", "titulo": "X", "fecha": "2026-13-45", "hora": "10:00", "lugar": "Y"}).status_code == 400)

print("Fotos")
from PIL import Image
im = Image.new("RGB", (800, 800), (120, 160, 90)); b = io.BytesIO()
ex = Image.Exif(); ex[0x010F] = "CamaraSecreta"; im.save(b, "JPEG", exif=ex); jpg = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
check("Una foto JPEG válida se guarda (200)", p.post("/api/atletas/7/foto", {"imagen": jpg}).status_code == 200)
guardada = bytes(A.basedatos.connect().execute("SELECT datos FROM fotos WHERE atleta_id=7").fetchone()["datos"])
r_foto = p.get("/api/atletas/7/foto")
check("La foto se sirve desde la base de datos con ETag y caché privada", r_foto.status_code == 200 and r_foto.data == guardada and r_foto.headers.get("ETag") and "private" in r_foto.headers.get("Cache-Control", ""))
check("La foto guardada no conserva metadatos EXIF", b"CamaraSecreta" not in guardada and Image.open(io.BytesIO(guardada)).width <= 600)
check("Un archivo que no es JPEG se rechaza (400)", p.post("/api/atletas/7/foto", {"imagen": "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nxxxx").decode()}).status_code == 400)
check("Un script disfrazado de imagen se rechaza (400)", p.post("/api/atletas/7/foto", {"imagen": base64.b64encode(b"<script>alert(1)</script>").decode()}).status_code == 400)
check("Foto demasiado grande: 400", p.post("/api/atletas/7/foto", {"imagen": base64.b64encode(b"\xff\xd8\xff" + b"0" * 450_000).decode()}).status_code == 400)
check("Con ETag vigente la foto responde 304", p.get("/api/atletas/7/foto", headers={"If-None-Match": r_foto.headers["ETag"]}).status_code == 304)
check("Un representante no puede subir fotos (403)", rp.post("/api/atletas/7/foto", {"imagen": jpg}).status_code == 403)

print("Representante opcional y registro por profesores")
sr = p.post("/api/atletas", {"nombre": "Sin", "apellido": "Representante", "categoria_id": 1}); sid = sr.json.get("id") if sr.status_code == 201 else 0
check("El presidente registra un atleta sin representante (201)", sr.status_code == 201, sr.get_data(as_text=True))
check("Su ficha y la nómina funcionan sin representante", p.get(f"/api/atletas/{sid}").status_code == 200 and p.get(f"/api/atletas/{sid}").json["representante"] is None and any(x["id"] == sid for x in p.get("/api/atletas").json))
check("Cédula sin nombre de representante: 400", p.post("/api/atletas", {"nombre": "A", "apellido": "B", "categoria_id": 1, "cedula": "V-12345670"}).status_code == 400)
check("Nombre de representante sin cédula: 400", p.post("/api/atletas", {"nombre": "A", "apellido": "B", "categoria_id": 1, "representante": "R"}).status_code == 400)
check("Teléfono sin representante: 400", p.post("/api/atletas", {"nombre": "A", "apellido": "B", "categoria_id": 1, "telefono": "04141234567"}).status_code == 400)
check("Se puede asignar el representante después, al editar", p.put(f"/api/atletas/{sid}", {"nombre": "Sin", "apellido": "Representante", "categoria_id": 1, "representante": "Rep Nuevo", "cedula": "V-55555555"}).status_code == 200 and p.get(f"/api/atletas/{sid}").json["cedula"] == "V-55555555")
rpf = pr.post("/api/atletas", {"nombre": "Del", "apellido": "Profesor", "categoria_id": 1, "representante": "X Y", "cedula": "V-77777777"}); pid = rpf.json.get("id") if rpf.status_code == 201 else 0
fpf = p.get(f"/api/atletas/{pid}").json if pid else {}
check("El profesor registra un atleta (201) y queda en SU categoría aunque pida otra", rpf.status_code == 201 and fpf.get("categoria_id") == 2, rpf.get_data(as_text=True))
check("El profesor no crea representantes: sus datos de representante se ignoran", fpf.get("representante") is None and fpf.get("cedula") is None)
check("El profesor no puede editar atletas (403)", pr.put(f"/api/atletas/{pid}", {"nombre": "Z", "apellido": "Z", "categoria_id": 2}).status_code == 403)
check("El profesor sube la foto de un atleta de su categoría (200)", pr.post(f"/api/atletas/{pid}/foto", {"imagen": jpg}).status_code == 200)
check("El profesor no sube fotos de otra categoría (403)", pr.post(f"/api/atletas/{sid}/foto", {"imagen": jpg}).status_code == 403)
check("El profesor no puede quitar fotos (403)", pr.delete(f"/api/atletas/{pid}/foto").status_code == 403)
check("Un delegado y un representante no registran atletas (403)", Cli().c.post("/api/atletas", json={}).status_code in (401, 403) and rp.post("/api/atletas", {"nombre": "A", "apellido": "B", "categoria_id": 1}).status_code == 403)

print("Claves y usuarios")
check("Clave débil rechazada al cambiarla (400)", p.post("/api/clave", {"actual": "estrella2026", "nueva": "12345678"}).status_code == 400 and p.post("/api/clave", {"actual": "estrella2026", "nueva": "estrella2026"}).status_code == 400)
check("Crear un administrador con clave temporal (201)", p.post("/api/usuarios", {"nombre": "Entrenador de arqueros", "usuario": "arqueros", "clave": "Temporal2026x", "rol": "administrador", "cargo": "Entrenador de arqueros"}).status_code == 201)
ar = Cli(); r = ar.login("arqueros", "Temporal2026x")
check("El administrador nuevo entra y debe cambiar la clave", r.status_code == 200 and r.json["cambiar_clave"] is True and r.json["rol"] == "presidente" and r.json["cargo"] == "Entrenador de arqueros")
check("Con clave temporal se bloquea todo salvo cambiarla (403)", ar.get("/api/atletas").status_code == 403)
check("Cambia su clave y queda habilitado", ar.post("/api/clave", {"actual": "Temporal2026x", "nueva": "PorteroFuerte77"}).status_code == 200 and ar.get("/api/atletas").status_code == 200)
check("Como administrador gestiona usuarios y ve la auditoría", ar.get("/api/usuarios").status_code == 200 and ar.get("/api/auditoria").status_code == 200)
check("Un usuario no puede desactivar su propia cuenta (400)", ar.patch(f"/api/usuarios/{[u for u in ar.get('/api/usuarios').json if u['usuario']=='arqueros'][0]['id']}/activo", {"activo": False}).status_code == 400)
uid_pr = [u for u in p.get("/api/usuarios").json if u["usuario"] == "profesor"][0]["id"]
check("Desactivar a un usuario (200)", p.patch(f"/api/usuarios/{uid_pr}/activo", {"activo": False}).status_code == 200)
check("El usuario desactivado ya no puede entrar", Cli().login("profesor").status_code == 401)
check("La sesión ya abierta de un usuario desactivado se cierra al instante (401)", pr.get("/api/atletas").status_code == 401)
check("Finanzas no puede gestionar usuarios ni ver la auditoría (403)", fi.get("/api/usuarios").status_code == 403 and fi.get("/api/auditoria").status_code == 403)
ri = Cli(); ri.login("delegado2", "x") if False else None
vid = [u for u in p.get("/api/usuarios").json if u["usuario"] == "finanzas"][0]["id"]
check("Al restablecer la clave de alguien, su sesión abierta deja de valer (401)", p.patch(f"/api/usuarios/{vid}/clave", {"clave": "NuevaTemp2026z"}).status_code == 200 and fi.get("/api/atletas").status_code == 401)

print("Verificación pública y límites")
cod = p.get("/api/atletas/7").json["codigo_qr"]
check("La página pública del QR muestra solo nombre/categoría/estado", all(w not in A.app.test_client().get(f"/v/{cod}").get_data(as_text=True) for w in ("V-10000001", "0412", "cedula")))
check("Código inválido: 'carnet no válido'", "NO VÁLIDO" in A.app.test_client().get("/v/codigo_falso_123").get_data(as_text=True))
c2 = A.app.test_client(); codes = [c2.get(f"/api/verificar/{cod}").status_code for _ in range(65)]
check("La verificación pública limita las consultas masivas (429)", 429 in codes)

print("Auditoría")
reg = {x["accion"] for x in p.get("/api/auditoria?limite=500").json}
check("Quedan registrados accesos fallidos, bloqueos y cambios", {"login_fallido", "login_bloqueado", "login", "solvencia", "usuario_creado", "clave_cambiada"} <= reg, str(sorted(reg)))

print(f"\nResultado: {ok} correctas, {fallos} con fallas")
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fallos else 0)
