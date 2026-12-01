"""RECUPERAR (3.103.0): rescatar lo que queda de un shapefile dañado.

Causas vistas en las secciones de Posadas (Fernando, 01/12/2026) y las de
siempre: nombres con otras mayúsculas, huecos entre registros, .shx faltante
o roto, cabecera rota, .shp y .dbf cortadas, tabla faltante, 0 bytes. El
original nunca se toca; la copia la leen shpio (IMPORTARSHP) y pyshp.
"""
from pathlib import Path
import tmp_pruebas  # lo temporal de la prueba se borra al salir
import sys, os, tempfile, shutil, struct, hashlib
sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "INGECAD" / "codigo"), os.path.dirname(__file__)]
import shapefile
from fixtures import make_parcelas
from geocad import shpio, recuperar as R, avance as AV, intercambio as IX


def nuevo(nombre="parcelas"):
    d = tempfile.mkdtemp()
    return Path(make_parcelas(d, nombre))


def huellas(carpeta):
    return {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(carpeta).iterdir()}


def registros(shp_path):
    """Contenidos de geometría (sin cabecera de 8 bytes) y filas dbf del original."""
    sf = shpio.Shapefile(shp_path)
    return list(sf.contents), list(sf.dbf_records)


def comprobar_copia(r, n_geo, n_filas):
    assert r.estado == "recuperado", r.estado
    import re
    assert re.search(r"_recuperado(_\d+)?\.shp$", r.salida.name), r.salida
    assert r.informe.exists() and "Lo que se perdió" in r.informe.read_text(encoding="utf-8")
    sf = shpio.Shapefile(r.salida)               # lo lee IMPORTARSHP
    assert len(sf) == n_filas, (len(sf), n_filas)
    z = shapefile.Reader(str(r.salida), encoding="utf-8")   # y pyshp de corrido
    assert len(z) == n_filas and len(list(z.iterShapes())) == n_filas
    assert r.geometrias == n_geo, (r.geometrias, n_geo)
    IX.ver_shp(str(r.salida))                     # la vista previa de IMPORTARSHP
    return sf


# 1. sano: no escribe nada
p = nuevo()
antes = huellas(p.parent)
r = R.recuperar(p)
assert r.estado == "sano" and r.salida is None and r.geometrias == 5 and r.filas == 5
assert huellas(p.parent) == antes
print("1 sano: no escribe nada OK")

# 2. 0 bytes (las secciones de Posadas): sólo avisa
p = nuevo()
for e in ("shp", "shx", "dbf", "prj", "cpg"):
    p.with_suffix("." + e).write_bytes(b"")
antes = huellas(p.parent)
r = R.recuperar(p)
assert r.estado == "vacio" and r.salida is None and "0 bytes" in r.resumen()
assert huellas(p.parent) == antes
print("2 vacío: sólo avisa OK")

# 3. mayúsculas distintas en el nombre (sección_05.shp + Sección_05.dbf)
d = Path(tempfile.mkdtemp())
p = Path(make_parcelas(str(d), "Sección_05"))
geo, filas = registros(p)
for e in ("shp", "shx"):
    p.with_suffix("." + e).rename(d / f"sección_05.{e}")
p = d / "sección_05.shp"
sf = shpio.Shapefile(p)                       # IMPORTARSHP ya no se pierde la .dbf
assert len(sf.fields) == 6 and sf.paths["dbf"].name == "Sección_05.dbf"
assert len(R.hermanos(d / "SECCIÓN_05.dbf")) == 5
r = R.recuperar(p)
assert any("otras mayúsculas" in h for h in r.hallazgos), r.hallazgos
sf = comprobar_copia(r, 5, 5)
assert sf.contents == geo and sf.dbf_records == filas and not r.perdidas
assert r.salida.with_suffix(".prj").exists() and r.salida.with_suffix(".cpg").exists()
print("3 mayúsculas: encontradas, copia idéntica OK")

# 4. huecos y basura entre registros (Sección_25 de 2015, ArcView); el .shx bien
p = nuevo()
geo, filas = registros(p)
shp = p.read_bytes()
cuerpo, shx, pos = bytearray(shp[:100]), bytearray(p.with_suffix(".shx").read_bytes()[:100]), 100
basura = [b"\x00" * 16, os.urandom(40), b"", b"\xff" * 272, b""]
for i, c in enumerate(geo):
    cuerpo += basura[i]
    shx += struct.pack(">2i", len(cuerpo) // 2, len(c) // 2)
    cuerpo += struct.pack(">2i", i + 1, len(c) // 2) + c
struct.pack_into(">i", cuerpo, 24, len(cuerpo) // 2)
p.write_bytes(bytes(cuerpo)); p.with_suffix(".shx").write_bytes(bytes(shx))
assert len(shpio.Shapefile(p)) == 5
original = huellas(p.parent)
r = R.recuperar(p)
assert any("fuera de los registros" in h for h in r.hallazgos), r.hallazgos
sf = comprobar_copia(r, 5, 5)
assert sf.contents == geo and sf.dbf_records == filas and not r.perdidas
assert {k: v for k, v in huellas(p.parent).items() if k in original} == original   # el original intacto
print("4 huecos: sin huecos en la copia, original intacto OK")

# 5. sin .shx: se rearma barriendo, aun con basura en medio
p.with_suffix(".shx").unlink()
r = R.recuperar(p)
assert any("falta el .shx" in h for h in r.hallazgos) and any("rearmó" in h for h in r.hallazgos)
sf = comprobar_copia(r, 5, 5)
assert sf.contents == geo
assert r.salida.name == "parcelas_recuperado_2.shp", r.salida    # no pisa la copia anterior
print("5 sin .shx: rearmado, nombre nuevo OK")

# 5b. dos polígonos iguales byte por byte, sin .shx: son dos objetos (Sección_20 de Posadas)
d = Path(tempfile.mkdtemp())
w = shapefile.Writer(str(d / "dobles"), shapeType=shapefile.POLYGON, encoding="utf-8")
w.field("N", "N", 4)
anillo = [(0, 0), (0, 10), (10, 10), (10, 0), (0, 0)]
for i in range(4):
    w.poly([anillo] if i in (1, 2) else [[(x + 20 * i, y) for x, y in anillo]])
    w.record(i)
w.close()
(d / "dobles.shx").unlink()
r = R.recuperar(d / "dobles.shp")
sf = comprobar_copia(r, 4, 4)
assert sf.contents[1] == sf.contents[2] and not r.perdidas, r.perdidas
print("5b polígonos repetidos: los dos quedan OK")

# 6. cabecera de la .shp rota y .shx vacío: el tipo sale de los registros
p = nuevo()
geo, filas = registros(p)
b = bytearray(p.read_bytes()); b[:100] = os.urandom(100)
p.write_bytes(bytes(b)); p.with_suffix(".shx").write_bytes(b"")
r = R.recuperar(p)
assert any("cabecera de la .shp está rota" in h for h in r.hallazgos)
assert r.tipo == shpio.POLYGON
sf = comprobar_copia(r, 5, 5)
assert sf.contents == geo and sf.shape_type == shpio.POLYGON
print("6 cabecera rota: tipo deducido OK")

# 7. .shp cortada a mitad del último registro: la fila queda, sin dibujo
p = nuevo()
geo, filas = registros(p)
b = p.read_bytes()
p.write_bytes(b[:-30])
r = R.recuperar(p)
sf = comprobar_copia(r, 4, 5)
assert sf.contents[:4] == geo[:4] and sf.geometry(4).is_null and sf.dbf_records == filas
assert any("geometría de 1" in x for x in r.perdidas), r.perdidas
print("7 .shp cortada: 4 geometrías y 5 filas OK")

# 8. .dbf cortada: la geometría queda con la fila en blanco
p = nuevo()
geo, filas = registros(p)
dbf = p.with_suffix(".dbf")
b = dbf.read_bytes()
dbf.write_bytes(b[:-(len(filas[0]) + 10)])
r = R.recuperar(p)
sf = comprobar_copia(r, 5, 5)
assert sf.contents == geo and sf.dbf_records[:3] == filas[:3]
assert sf.attributes(4)["PARTIDA"] in ("", None)
assert any("filas de la tabla" in x for x in r.perdidas), r.perdidas
print("8 .dbf cortada: filas que quedan + una en blanco OK")

# 9. sin .dbf: tabla nueva con el número
p = nuevo()
geo, _f = registros(p)
p.with_suffix(".dbf").unlink()
r = R.recuperar(p)
sf = comprobar_copia(r, 5, 5)
assert [f.name for f in sf.fields] == ["ID"] and [sf.attributes(i)["ID"] for i in range(5)] == [1, 2, 3, 4, 5]
assert sf.contents == geo
print("9 sin .dbf: tabla con ID OK")

# 10. sólo queda la tabla: filas sin dibujo
p = nuevo()
_g, filas = registros(p)
p.write_bytes(b""); p.with_suffix(".shx").write_bytes(b"")
r = R.recuperar(p)
sf = comprobar_copia(r, 0, 5)
assert sf.dbf_records == filas and all(sf.geometry(i).is_null for i in range(5))
print("10 sólo tabla: filas conservadas OK")

# 11. barra de avance: 4 etapas; Cancelar mientras se barre no escribe nada
p = nuevo()
b = bytearray(p.read_bytes())
p.write_bytes(bytes(b[:100]) + os.urandom(300_000) + bytes(b[100:]))
p.with_suffix(".shx").unlink()
av = AV.Avance(None, "RECUPERAR", etapas=4)
r = R.recuperar(p, avance=av)
assert [t for _n, t, _tot in av.registro][1].startswith("Barriendo"), av.registro
assert len(av.registro) == 4 and av.registro[-1][1].startswith("Escribiendo")
assert r.geometrias == 5
antes = huellas(p.parent)
av = AV.Avance(None, "RECUPERAR", etapas=4)
av.cancelar()
try:
    R.recuperar(p, avance=av)
    raise AssertionError("no canceló")
except AV.Cancelado:
    pass
assert huellas(p.parent) == antes
print("11 avance y Cancelar OK")

# 11b. el informe al terminar (3.103.1): resumen arriba y cada archivo
p = nuevo(); p.with_suffix(".shx").unlink()
r1 = R.recuperar(p)
p2 = nuevo("vacia")
for e in ("shp", "shx", "dbf"):
    p2.with_suffix("." + e).write_bytes(b"")
r2 = R.recuperar(p2)
r3 = R.recuperar(nuevo("buena"))
texto = R.informe_conjunto([r1, r2, r3, "RECUPERAR cancelado: otra.shp quedó como estaba"])
assert texto.startswith("RECUPERAR — 1 recuperado, 1 sano, 1 vacío, 1 cancelado o con error."), texto[:90]
assert "parcelas_recuperado.shp" in texto and "Lo que se perdió" in texto and "falta el .shx" in texto
assert "0 bytes" in texto and "no tiene daños" in texto and "otra.shp" in texto
assert R.informe_conjunto([r1, r1]).startswith("RECUPERAR — 2 recuperados.")
print("11b informe conjunto OK")

# 11c. revisión rápida (3.104.0, la usa QGIS con cada .shp que entra)
p = nuevo()
assert R.revisar_rapido(p) == []
b = p.read_bytes()
p.write_bytes(b[:-30])
assert any("no mide" in x for x in R.revisar_rapido(p)), R.revisar_rapido(p)
p = nuevo(); p.with_suffix(".shx").unlink()
assert R.revisar_rapido(p) == ["falta el .shx"]
p = nuevo(); b = bytearray(p.read_bytes()); b[:4] = b"\0\0\0\0"; p.write_bytes(bytes(b))
assert "la .shp no tiene cabecera" in R.revisar_rapido(p)
p = nuevo(); dbf = p.with_suffix(".dbf"); dbf.write_bytes(dbf.read_bytes()[:-40])
assert any(".dbf está cortada" in x for x in R.revisar_rapido(p)), R.revisar_rapido(p)
p = nuevo(); dbf = p.with_suffix(".dbf"); dbf.rename(dbf.with_name("PARCELAS.dbf"))
assert R.revisar_rapido(p) == ["el .dbf tiene otras mayúsculas en el nombre"]
p = nuevo()
for e in ("shp", "shx", "dbf"):
    p.with_suffix("." + e).write_bytes(b"")
assert R.revisar_rapido(p) == ["vacío (0 bytes)"]
# con huecos (ArcView) GDAL lee por el .shx: a simple vista, sano
assert R.revisar_rapido(Path(tempfile.gettempdir()) / "no_existe.shp") == ["vacío (0 bytes)"]
print("11c revisión rápida OK")

# 12. la orden está registrada
assert "GEORECOVERSHP" in IX.COMMANDS
import geocad.barra as B
assert B.TEMAS["GEORECOVERSHP"] == "intercambio"
assert (Path(R.__file__).parent / "iconos" / "recuperar_shp.png").exists()
import json
i18n = Path(R.__file__).parent / "i18n" / "es"
assert json.loads((i18n / "commands.json").read_text(encoding="utf-8"))["GEORECOVERSHP"]["name"] == "RECUPERAR"
ui = json.loads((i18n / "ui.json").read_text(encoding="utf-8"))
assert ui["Recover damaged SHP (RECUPERAR)"].startswith("Recuperar SHP dañado")
assert ui["Recover damaged SHP... (RECUPERAR)"].startswith("Recuperar SHP dañado")
print("12 orden registrada OK")

print("TODO OK")
