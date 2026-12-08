"""SOLO PARA DEMOSTRACIONES: carga datos de EJEMPLO (nombres ficticios) y usuarios con la clave pública estrella2026.
Para uso real ejecuta inicializar_produccion.py.
Uso: python crear_db.py --si   (BORRA todo el contenido de la base indicada en DATABASE_URL y carga la demo)"""
import os, sys, datetime, random, secrets
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import basedatos
from werkzeug.security import generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
hoy = datetime.date.today()
d = lambda n: str(hoy + datetime.timedelta(days=n))
random.seed(7)

if "--si" not in sys.argv:
    raise SystemExit("Esto BORRA todos los datos de la base de DATABASE_URL. Si estás seguro: python crear_db.py --si")
con = basedatos.connect()
con.executescript(open(os.path.join(BASE, "schema.sql"), encoding="utf-8").read())
con.executescript("TRUNCATE categorias, representantes, usuarios, atletas, fotos, eventos, avisos, asistencia, login_intentos, auditoria RESTART IDENTITY CASCADE")

con.executemany("INSERT INTO categorias(nombre) VALUES (?)", [("Sub-10",), ("Sub-12",), ("Sub-14",), ("Sub-16",)])
reps = [("María Pérez", "V-10000001"), ("José Rojas", "V-10000002"), ("Ana Silva", "V-10000003"),
        ("Luis Mora", "V-10000004"), ("Carla Díaz", "V-10000005"), ("Pedro Gil", "V-10000006"),
        ("Rosa Medina", "V-10000007"), ("Carlos Vera", "V-10000008"), ("Elena Cruz", "V-10000009"),
        ("Jorge Salas", "V-10000010"), ("Marta Linares", "V-10000011"), ("Héctor Paz", "V-10000012"),
        ("Lucía Ortiz", "V-10000013"), ("Raúl Núñez", "V-10000014")]
con.executemany("INSERT INTO representantes(nombre,cedula,telefono) VALUES (?,?,?)",
                [(n, c, f"04{random.choice(['12','14','16','24'])}-{random.randint(1000000, 9999999)}") for n, c in reps])

clave = generate_password_hash("estrella2026")
usuarios = [("Presidente del club", "presidente", "presidente", None, None),
            ("Finanzas", "finanzas", "finanzas", None, None),
            ("Profesor Sub-12", "profesor", "profesor", 2, None),
            ("Delegado Sub-12", "delegado", "delegado", 2, None),
            ("María Pérez", "representante", "representante", None, 1)]
con.executemany("INSERT INTO usuarios(nombre,usuario,clave_hash,rol,categoria_id,representante_id) VALUES (?,?,?,?,?,?)",
                [(n, u, clave, r, c, rp) for n, u, r, c, rp in usuarios])

# (nombre, apellido, categoría, representante, nacimiento, solvencia)
atletas = [
 ("Mateo", "Mora", 1, 4, "2017-03-12", "solvente"), ("Gabriela", "Cruz", 1, 9, "2017-08-02", "solvente"),
 ("Santiago", "Vera", 1, 8, "2018-01-21", "pendiente"), ("Luciana", "Ortiz", 1, 13, "2017-11-05", "solvente"),
 ("Emilio", "Salas", 1, 10, "2018-04-18", "solvente"), ("Valentina", "Paz", 1, 12, "2017-06-30", "pendiente"),
 ("Andrés", "Pérez", 2, 1, "2015-05-14", "solvente"), ("Diego", "Rojas", 2, 2, "2015-09-09", "solvente"),
 ("Camila", "Silva", 2, 3, "2016-02-27", "pendiente"), ("Sebastián", "Medina", 2, 7, "2015-12-03", "solvente"),
 ("Isabela", "Linares", 2, 11, "2016-07-19", "solvente"), ("Nicolás", "Núñez", 2, 14, "2015-10-23", "pendiente"),
 ("Daniela", "Cruz", 2, 9, "2016-03-08", "solvente"),
 ("Valeria", "Pérez", 3, 1, "2013-04-16", "pendiente"), ("Isabella", "Gil", 3, 6, "2013-08-25", "solvente"),
 ("Joaquín", "Díaz", 3, 5, "2014-01-11", "solvente"), ("Samuel", "Linares", 3, 11, "2013-12-29", "solvente"),
 ("Paula", "Vera", 3, 8, "2014-06-06", "pendiente"), ("Tomás", "Ortiz", 3, 13, "2013-09-14", "solvente"),
 ("Sofía", "Díaz", 4, 5, "2011-02-02", "solvente"), ("Samuel", "Gil", 4, 6, "2011-07-17", "pendiente"),
 ("Ricardo", "Medina", 4, 7, "2012-03-30", "solvente"), ("Antonella", "Salas", 4, 10, "2011-10-10", "solvente"),
 ("Bruno", "Paz", 4, 12, "2012-05-22", "solvente"),
]
for i, (n, a, c, r, nac, sol) in enumerate(atletas, 1):
    con.execute("INSERT INTO atletas(nombre,apellido,fecha_nacimiento,categoria_id,representante_id,estado_solvencia,"
                "observacion,codigo_qr,fecha_inscripcion,actualizado_por,actualizado_en) VALUES (?,?,?,?,?,?,?,?,?,2,to_char((now() AT TIME ZONE 'America/Caracas') - make_interval(days => ?), 'YYYY-MM-DD HH24:MI:SS'))",
                (n, a, nac, c, r, sol, "Pendiente de la mensualidad del mes en curso" if sol == "pendiente" else None,
                 secrets.token_urlsafe(8), d(-random.randint(60, 700)), random.randint(0, 6)))

eventos = [(2, "entrenamiento", "Entrenamiento Sub-12", d(1), "16:00", "Cancha principal", "Uniforme de entrenamiento", "Entrada por la puerta lateral", "programado"),
           (4, "entrenamiento", "Entrenamiento Sub-16", d(2), "18:00", "Cancha principal", "Uniforme de entrenamiento", None, "programado"),
           (3, "entrenamiento", "Entrenamiento Sub-14", d(3), "17:00", "Cancha principal", "Uniforme de entrenamiento", None, "programado"),
           (2, "partido", "Partido vs. Academia Norte", d(4), "09:00", "Polideportivo central", "Uniforme titular", "Frente a la plaza principal", "programado"),
           (1, "partido", "Amistoso Sub-10", d(6), "10:30", "Cancha comunal", "Uniforme titular", "Detrás de la iglesia", "cambiado"),
           (4, "partido", "Partido vs. Club Los Pinos", d(8), "15:00", "Polideportivo central", "Uniforme alterno", "Frente a la plaza principal", "programado"),
           (None, "torneo", "Torneo apertura", d(12), "08:00", "Gimnasio municipal", "Uniforme titular", "Avenida principal, junto al mercado", "programado"),
           (3, "partido", "Partido vs. Escuela Central", d(15), "14:00", "Gimnasio municipal", "Uniforme titular", None, "suspendido"),
           (2, "entrenamiento", "Entrenamiento Sub-12", d(-3), "16:00", "Cancha principal", "Uniforme de entrenamiento", None, "programado"),
           (None, "otro", "Reunión de representantes", d(-8), "18:30", "Sede del club", None, None, "programado")]
con.executemany("INSERT INTO eventos(categoria_id,tipo,titulo,fecha,hora,lugar,uniforme,como_llegar,estado,creado_por) VALUES (?,?,?,?,?,?,?,?,?,1)", eventos)
avisos = [(2, 4, "Nuevo evento: Partido vs. Academia Norte", f"{d(4)} a las 09:00 en Polideportivo central. Uniforme titular."),
          (1, 5, "Amistoso Sub-10: Nueva fecha", f"Amistoso Sub-10 — Nueva fecha: {d(6)} a las 10:30."),
          (3, 8, "Partido vs. Escuela Central: SUSPENDIDO", "Partido vs. Escuela Central — SUSPENDIDO. Se avisará la nueva fecha."),
          (None, 7, "Nuevo evento: Torneo apertura", f"{d(12)} a las 08:00 en Gimnasio municipal.")]
con.executemany("INSERT INTO avisos(categoria_id,evento_id,titulo,mensaje,creado_por) VALUES (?,?,?,?,1)", avisos)

# asistencia de las últimas 4 semanas: martes y jueves por categoría
fiabilidad = {i: random.choice([0.95, 0.85, 0.75, 0.6, 0.5]) for i in range(1, len(atletas) + 1)}
for dias in range(-28, 0):
    dia = hoy + datetime.timedelta(days=dias)
    if dia.weekday() in (1, 3):
        for i in range(1, len(atletas) + 1):
            con.execute("INSERT INTO asistencia(atleta_id,fecha,presente,registrado_por) VALUES (?,?,?,4)",
                        (i, str(dia), 1 if random.random() < fiabilidad[i] else 0))
con.commit(); con.close()
print("Datos de demostración cargados en PostgreSQL.")
