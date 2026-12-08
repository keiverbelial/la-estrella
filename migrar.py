"""Crea las tablas en PostgreSQL si todavía no existen (idempotente). Se ejecuta sola al iniciar la app;
también a mano:  python migrar.py   (usa DATABASE_URL). Para aplicar cambios nuevos de schema.sql:  python migrar.py --forzar"""
import os, sys
import basedatos

AQUI = os.path.dirname(os.path.abspath(__file__))


def migrar(forzar=False):
    con = basedatos.connect()
    try:
        existe = con.execute("SELECT to_regclass('public.usuarios') AS t").fetchone()["t"]
        if forzar or not existe:
            con.executescript(open(os.path.join(AQUI, "schema.sql"), encoding="utf-8").read())
            con.commit()
            return True
        return False
    finally:
        con.close()


if __name__ == "__main__":
    print("Esquema creado/actualizado." if migrar("--forzar" in sys.argv) else "El esquema ya existía (usa --forzar para reaplicar schema.sql).")
