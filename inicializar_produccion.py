"""Prepara la base PostgreSQL (Supabase) VACÍA lista para usar, con dos administradores y sin datos de ejemplo.
Uso:  python inicializar_produccion.py            (falla si ya hay usuarios; --forzar BORRA todo y empieza de cero)
Las claves temporales se muestran una sola vez: anótalas y entrégalas en persona; cada usuario debe cambiarla al entrar."""
import argparse, os, sys
base = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, base)
import basedatos, migrar
from crear_admin import crear_admin
p = argparse.ArgumentParser(); p.add_argument("--forzar", action="store_true")
p.add_argument("--presidente", default="presidente"); p.add_argument("--arqueros", default="arqueros"); a = p.parse_args()
migrar.migrar()
con = basedatos.connect()
if con.execute("SELECT 1 AS x FROM usuarios LIMIT 1").fetchone():
    if not a.forzar:
        raise SystemExit("La base ya tiene usuarios; usa --forzar solo si quieres BORRAR todo y empezar de cero.")
    con.executescript("TRUNCATE categorias, representantes, usuarios, atletas, fotos, eventos, avisos, asistencia, login_intentos, auditoria RESTART IDENTITY CASCADE")
    con.commit()
c1 = crear_admin(con, a.presidente, "Presidente del club", "Presidente (administrador)")
c2 = crear_admin(con, a.arqueros, "Entrenador de arqueros", "Entrenador de arqueros (administrador)")
con.close()
print("Base de datos lista en PostgreSQL.")
print(f"  usuario: {a.presidente:12} clave temporal: {c1}")
print(f"  usuario: {a.arqueros:12} clave temporal: {c2}")
print("Entra, cambia las claves y crea las categorías desde Usuarios > Categorías.")
