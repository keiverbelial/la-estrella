"""Crea un administrador (acceso total) en la base PostgreSQL de DATABASE_URL.
Ejemplo:  python crear_admin.py --usuario arqueros --nombre "Nombre Apellido" --cargo "Entrenador de arqueros"
Si no se indica --clave, se genera una clave temporal segura que se muestra una sola vez; el usuario deberá cambiarla al entrar."""
import argparse, os, re, secrets, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import basedatos
from werkzeug.security import generate_password_hash

def clave_temporal():
    alfabeto = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        c = "".join(secrets.choice(alfabeto) for _ in range(12))
        if re.search(r"[A-Za-z]", c) and re.search(r"\d", c):
            return c

def crear_admin(con, usuario, nombre, cargo, clave=None, rol="administrador"):
    usuario = usuario.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", usuario):
        raise SystemExit("El usuario debe tener de 3 a 30 caracteres: letras minúsculas, números, punto, guion o guion bajo.")
    if con.execute("SELECT 1 FROM usuarios WHERE usuario=?", (usuario,)).fetchone():
        raise SystemExit(f"El usuario «{usuario}» ya existe.")
    clave = clave or clave_temporal()
    con.execute("INSERT INTO usuarios(nombre,usuario,clave_hash,rol,cargo,cambiar_clave) VALUES (?,?,?,?,?,1)",
                (nombre.strip(), usuario, generate_password_hash(clave), rol, (cargo or "").strip() or None))
    con.execute("INSERT INTO auditoria(usuario,accion,detalle) VALUES (?,?,?)", ("sistema", "usuario_creado", f"{usuario} ({rol}) por script"))
    con.commit()
    return clave

if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser()
    p.add_argument("--usuario", required=True)
    p.add_argument("--nombre", required=True); p.add_argument("--cargo", default="Administrador"); p.add_argument("--clave")
    a = p.parse_args()
    import migrar; migrar.migrar()
    con = basedatos.connect(); c = crear_admin(con, a.usuario, a.nombre, a.cargo, a.clave); con.close()
    print(f"Administrador creado: {a.usuario}\nClave temporal (se pide cambiarla al entrar): {c}")
