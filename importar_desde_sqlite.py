"""Copia los datos de una base SQLite antigua (estrella.db / estrella_produccion.db) y su carpeta fotos/ a PostgreSQL.
Uso:  python importar_desde_sqlite.py ruta/estrella_produccion.db [--fotos ruta/fotos] [--si]
Sin --si solo muestra qué copiaría (no escribe nada). Con --si exige que las tablas de destino estén vacías."""
import argparse, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import basedatos, migrar

TABLAS = ["categorias", "representantes", "usuarios", "atletas", "eventos", "avisos", "asistencia", "login_intentos", "auditoria"]
p = argparse.ArgumentParser(); p.add_argument("sqlite"); p.add_argument("--fotos"); p.add_argument("--si", action="store_true"); a = p.parse_args()
src = sqlite3.connect(a.sqlite); src.row_factory = sqlite3.Row
existentes = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
if "usuarios" not in existentes:
    raise SystemExit(f"{a.sqlite} no parece una base de La Estrella (no tiene la tabla usuarios).")
migrar.migrar()
dst = basedatos.connect()
for t in TABLAS:
    if t not in existentes:
        continue
    n = src.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"  {t:15} {n} filas")
    if not a.si or n == 0:
        continue
    if dst.execute(f"SELECT 1 AS x FROM {t} LIMIT 1").fetchone():
        raise SystemExit(f"La tabla {t} de PostgreSQL ya tiene datos; no se mezcla nada. Vacíala o usa inicializar_produccion.py --forzar.")
    cols_pg = {r["column_name"] for r in dst.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=?", (t,)).fetchall()}
    filas = src.execute(f"SELECT * FROM {t}").fetchall()
    cols = [c for c in filas[0].keys() if c in cols_pg]
    for f in filas:
        dst.execute(f"INSERT INTO {t}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [f[c] for c in cols])
    dst.execute(f"SELECT setval(pg_get_serial_sequence('{t}','id'), (SELECT COALESCE(MAX(id),0)+1 FROM {t}), false)")
    dst.commit()
fotos = 0
if a.fotos and os.path.isdir(a.fotos):
    for aid, in src.execute("SELECT id FROM atletas WHERE foto_version>0").fetchall():
        ruta = os.path.join(a.fotos, f"{aid}.jpg")
        if os.path.exists(ruta):
            print(f"  foto del atleta {aid}")
            if a.si:
                dst.execute("INSERT INTO fotos(atleta_id,datos) VALUES (?,?) ON CONFLICT(atleta_id) DO UPDATE SET datos=excluded.datos", (aid, basedatos.psycopg2.Binary(open(ruta, "rb").read())))
                fotos += 1
    dst.commit()
dst.close()
print("Listo: datos copiados." if a.si else "Simulación terminada. Añade --si para copiar de verdad.")
