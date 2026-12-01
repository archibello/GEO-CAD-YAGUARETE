"""Banco con la VENTANA REAL de IngeCAD (sin pantalla, Qt «offscreen»):
RECUPERAR (3.103.0).

* IMPORTARSHP con un SHP vacío (0 bytes, como las secciones de Posadas) y
  uno dañado (sin .shx y con basura en medio): avisa el vacío, pregunta
  «Recuperar e importar», aparece la ventanita de avance (Barriendo...),
  escribe <nombre>_recuperado y lo importa; el original queda igual.
* «Seguir sin ellos»: no escribe nada y no importa nada.
* RECUPERAR desde la barra con un sano y un dañado: el sano «no tiene daños»,
  el dañado se recupera y al final «Importar» lo trae al dibujo.
* Cancelar la ventanita mientras barre: no escribe nada.

Uso (PySide6, ezdxf, numpy, pyshp, pyproj):
    python banco_recuperar_ventana.py <carpeta de IngeCAD> <carpeta del plugin geocad>
Termina en «TODO OK». El cierre de Qt puede dar «violación de segmento»
DESPUÉS de «TODO OK»: no cuenta.
"""
import os, sys, tempfile, hashlib, faulthandler
faulthandler.dump_traceback_later(400, exit=True)        # colgado: dice dónde
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="banco-cfg-")
os.environ["HOME"] = tempfile.mkdtemp(prefix="banco-home-")
INGECAD, PLUGIN = sys.argv[1], sys.argv[2]
sys.path.insert(0, INGECAD)
from pathlib import Path
from importlib import import_module
import shapefile
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

app = QApplication.instance() or QApplication([])
for _n in ("warning", "question", "information", "critical"):   # «¿guardar cambios?»: no
    setattr(QMessageBox, _n, staticmethod(lambda *a, **k: QMessageBox.Discard))
from core.plugins import load_plugin
from core.georef import Georef, write_georef
lp = load_plugin(Path(PLUGIN), bundled=False)
assert lp.available, getattr(lp, "reason", "")
AV = import_module("ingecad_plugin_geocad.avance")
UI = import_module("ingecad_plugin_geocad.intercambio_ui")
from views.main_window import MainWindow
fallas = []
PRJ = ('PROJCS["POSGAR_2007_Argentina_6",GEOGCS["GCS_POSGAR_2007",DATUM["D_POSGAR_2007",'
       'SPHEROID["GRS_1980",6378137.0,298.257222101]],PRIMEM["Greenwich",0.0],'
       'UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
       'PARAMETER["False_Easting",6500000.0],PARAMETER["False_Northing",0.0],'
       'PARAMETER["Central_Meridian",-54.0],PARAMETER["Scale_Factor",1.0],'
       'PARAMETER["Latitude_Of_Origin",-90.0],UNIT["Meter",1.0]]')


def ver(nombre, ok, extra=""):
    print(f"  [{nombre}] {'bien' if ok else 'MAL   <-- FALLA'} {extra}")
    if not ok:
        fallas.append(nombre)


def hacer_shp(carpeta, nombre, n=40):
    ruta = os.path.join(carpeta, nombre)
    w = shapefile.Writer(ruta, shapeType=shapefile.POLYGON, encoding="utf-8")
    w.field("PARC", "C", 10)
    for k in range(n):
        x0, y0 = 6_500_000 + (k % 10) * 40, 6_950_000 + (k // 10) * 40
        w.poly([[(x0, y0), (x0, y0 + 30), (x0 + 25, y0 + 32), (x0 + 30, y0 + 2), (x0, y0)]])
        w.record(f"{k:04d}")
    w.close()
    Path(ruta + ".prj").write_text(PRJ)
    Path(ruta + ".cpg").write_text("UTF-8")
    return Path(ruta + ".shp")


def danar(shp, basura=2_000_000):
    """Sin .shx y con basura en medio (entre dos registros)."""
    b = shp.read_bytes()
    pos = 100
    for _ in range(20):                 # 20 registros enteros antes de la basura
        largo = int.from_bytes(b[pos + 4:pos + 8], "big") * 2
        pos += 8 + largo
    shp.write_bytes(b[:pos] + os.urandom(basura) + b[pos:])
    shp.with_suffix(".shx").unlink()


def vaciar(shp):
    for e in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
        shp.with_suffix(e).write_bytes(b"")


def huellas(carpeta):
    return {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(carpeta).iterdir()}


# la ventanita aparece enseguida y se anotan sus textos
textos, apretar = [], {"cancelar_en": None}
orig_init, orig_ref = AV.Avance.__init__, AV.Avance._refrescar


def init(av, parent, titulo, etapas=1, demora=0.4, **kw):
    orig_init(av, parent, titulo, etapas, 0.0, **kw)


def refrescar(av, forzar=False):
    orig_ref(av, forzar)
    if av.dlg is not None:
        textos.append(av.dlg.labelText())
        if apretar["cancelar_en"] and apretar["cancelar_en"] in av.dlg.labelText() and av.hechos > 50:
            apretar["cancelar_en"] = None
            av.dlg.findChild(QPushButton).click()


AV.Avance.__init__, AV.Avance._refrescar = init, refrescar
AV.REFRESCO = 0.0

# las preguntas: se aprieta el botón con el texto elegido (el de verdad)
respuestas, preguntas = [], []


def exec_caja(self):
    preguntas.append(self.text())
    quiero = respuestas.pop(0)
    for b in self.buttons():
        if b.text() == quiero:
            b.click()
            return 0
    raise AssertionError(f"no hay botón «{quiero}» en {[b.text() for b in self.buttons()]}")


UI.QMessageBox.exec = exec_caja

# 3.103.1: el informe al terminar; se anota el texto y se sigue o se cierra
informes, seguir = [], []


def exec_informe(self):
    informes.append(self.texto)
    return seguir.pop(0)


UI.InformeDialog.exec = exec_informe
UI.ImportarDialog.exec = lambda self: True

win = MainWindow()
win.new_document("m")
write_georef(win.document.doc, Georef(crs="EPSG:5348"))
win.show(); app.processEvents()


class Ctx:
    host = win
    document = property(lambda self: win.document)

    def echo(self, t):
        self.ecos.append(t)

    def execute(self, c):
        win.tools._execute(c)


ctx = Ctx(); ctx.ecos = []
elegir = []
UI.QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (elegir.pop(0), ""))


def objetos():
    return len(list(win.document.modelspace()))


# --------------------------------------------- IMPORTARSHP: vacío + dañado, Recuperar e importar
d = Path(tempfile.mkdtemp(prefix="banco-rec-"))
danado, vacio = hacer_shp(str(d), "Sección_25"), hacer_shp(str(d), "Sección_20")
danar(danado); vaciar(vacio)
antes = huellas(d)
elegir.append([str(vacio), str(danado)])
respuestas.append("Recuperar e importar"); seguir.append(True)
n0 = objetos()
UI.importar(ctx)
ver("vacío: avisa 0 bytes", any("Sección_20" in e and "0 bytes" in e for e in ctx.ecos), ctx.ecos)
ver("dañado: pregunta una vez, sólo por el dañado",
    len(preguntas) == 1 and "Sección_25.shp" in preguntas[0] and "Sección_20" not in preguntas[0])
ver("ventanita: barre", any("Barriendo" in t for t in textos), textos[:3])
ver("ventanita: escribe", any("Escribiendo la copia" in t for t in textos))
ver("copia escrita", (d / "Sección_25_recuperado.shp").exists() and (d / "Sección_25_recuperado.txt").exists())
ver("originales intactos", {k: v for k, v in huellas(d).items() if k in antes} == antes)
ver("importó lo recuperado", ctx.ecos[-1].startswith("IMPORTARSHP: Importado: 40"), ctx.ecos[-1][:70])
ver("40 objetos en el dibujo", objetos() - n0 == 40, objetos() - n0)
ver("informe al terminar", len(informes) == 1 and informes[0].startswith("RECUPERAR — 1 recuperado, 1 vacío.")
    and "Sección_25_recuperado.shp" in informes[0] and "Lo que se perdió" in informes[0]
    and "Sección_20" in informes[0], informes[:1])

# --------------------------------------------- «Seguir sin ellos»: nada
d2 = Path(tempfile.mkdtemp(prefix="banco-rec-"))
danado2 = hacer_shp(str(d2), "otro"); danar(danado2, basura=1000)
antes = huellas(d2); ctx.ecos.clear(); preguntas.clear(); n0 = objetos()
elegir.append([str(danado2)]); respuestas.append("Seguir sin ellos"); informes.clear()
UI.importar(ctx)
ver("Seguir sin ellos: sin informe (no se recuperó nada)", not informes)
ver("Seguir sin ellos: no escribe", huellas(d2) == antes)
ver("Seguir sin ellos: no importa", objetos() == n0)

# --------------------------------------------- RECUPERAR: sano + dañado, Importar
d3 = Path(tempfile.mkdtemp(prefix="banco-rec-"))
sano, danado3 = hacer_shp(str(d3), "sano"), hacer_shp(str(d3), "roto", n=12)
danar(danado3, basura=500)
ctx.ecos.clear(); preguntas.clear(); n0 = objetos()
elegir.append([str(sano), str(danado3), str(danado3.with_suffix(".dbf"))])   # .dbf del mismo: una vez
seguir.append(True); informes.clear()
UI.recuperar(ctx)
ver("sano: no tiene daños", any("sano: no tiene daños" in e for e in ctx.ecos), ctx.ecos)
ver("roto: recuperado una sola vez", sum("roto: recuperado" in e for e in ctx.ecos) == 1, ctx.ecos)
ver("sano: no escribe", not (d3 / "sano_recuperado.shp").exists())
ver("informe con Importar", len(informes) == 1 and not preguntas
    and informes[0].startswith("RECUPERAR — 1 recuperado, 1 sano.")
    and "sano: no tiene daños" in informes[0], informes[:1])
ver("importó 12", objetos() - n0 == 12, objetos() - n0)

# --------------------------------------------- Cancelar mientras barre
d4 = Path(tempfile.mkdtemp(prefix="banco-rec-"))
grande = hacer_shp(str(d4), "grande"); danar(grande, basura=3_000_000)
antes = huellas(d4); ctx.ecos.clear(); preguntas.clear(); textos.clear()
apretar["cancelar_en"] = "Barriendo"
elegir.append([str(grande)]); seguir.append(False); informes.clear()
UI.recuperar(ctx)
ver("Cancelar: corta", any("RECUPERAR cancelado" in e for e in ctx.ecos), ctx.ecos)
ver("Cancelar: no escribe nada", huellas(d4) == antes)
ver("Cancelar: no pregunta importar", not preguntas)
ver("Cancelar: el informe lo dice", len(informes) == 1 and "1 cancelado o con error" in informes[0], informes)

# --------------------------------------------- IMPORTARSHP con un vacío solo: el informe
d5 = Path(tempfile.mkdtemp(prefix="banco-rec-"))
solo = hacer_shp(str(d5), "vacia"); vaciar(solo)
ctx.ecos.clear(); preguntas.clear(); informes.clear(); seguir.append(True)
elegir.append([str(solo)])
UI.importar(ctx)
ver("vacío solo: no pregunta", not preguntas)
ver("vacío solo: informe", len(informes) == 1 and informes[0].startswith("RECUPERAR — 1 vacío.")
    and "0 bytes" in informes[0], informes)

print("TODO OK" if not fallas else f"FALLAN: {fallas}")
sys.stdout.flush()
os._exit(0 if not fallas else 1)
