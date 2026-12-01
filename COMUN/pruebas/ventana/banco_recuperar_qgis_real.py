"""Banco con la APLICACIÓN QGIS real (sin pantalla): RECUPERAR (3.104.0).

Corre dentro de QGIS con --code (el código de geocad, en una carpeta sin espacios):
    flatpak run --branch=stable --filesystem=<carpeta> --env=QT_QPA_PLATFORM=offscreen \\
      --env=BANCO_SALIDA=<carpeta>/real.txt --env=BANCO_CODIGO=<carpeta con geocad> \\
      org.qgis.qgis --nologo --noversioncheck --noplugins --profiles-path <carpeta>/perfil \\
      --code <este archivo>
Deja el resultado en BANCO_SALIDA; termina en «TODO OK».

Casos (el original nunca se toca; cada copia la abre QGIS de verdad):
* la orden en el menú GeoCAD y en el banco «Coordenadas e intercambio»;
* QGIS no puede abrir un .shp (sin .shx): pregunta, recupera, informe,
  «Agregar al proyecto» -> capa válida con todos los objetos;
* QGIS lo abre a medias (la .dbf con otras mayúsculas: sin tabla) -> la copia
  trae la tabla;
* arrastrar un .shp dañado: lo toma GeoCAD; uno sano, QGIS (devuelve False);
* un proyecto con una capa que no carga: la capa pasa a la copia, con su nombre;
* un vacío: sólo el informe, sin pregunta; «Ahora no»: no escribe nada;
* el módulo apagado: no pregunta nada, la orden sigue en el menú;
* RECUPERAR desde el menú (diálogo de archivos) y en la línea de comandos de Dibujo.
"""
import os, sys, tempfile, traceback, hashlib
from pathlib import Path
from qgis.core import QgsProject, QgsVectorLayer, QgsProjectBadLayerHandler
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QApplication, QMessageBox, QFileDialog
from qgis.utils import iface

sys.path.insert(0, os.environ["BANCO_CODIGO"])
os.environ["HOME"] = tempfile.mkdtemp(prefix="banco-home-")
DATOS = Path(tempfile.mkdtemp(prefix="banco-datos-"))
fallas, lineas = [], []


def check(nombre, ok, detalle=""):
    lineas.append("%s %s %s" % ("ok   " if ok else "FALLA", nombre, detalle if not ok else ""))
    if not ok:
        fallas.append(nombre)
    with open(os.environ["BANCO_SALIDA"] + ".parcial", "w", encoding="utf-8") as sal:
        sal.write("\n".join(str(x) for x in lineas) + "\n")


def esperar(ms=800):
    QTest.qWait(ms)


def hacer(nombre, n=25, carpeta=None):
    from geocad import shpio as S
    carpeta = Path(carpeta or DATOS)
    filas = []
    for k in range(n):
        x0, y0 = 5_500_000 + (k % 5) * 40, 6_950_000 + (k // 5) * 40
        anillo = [(x0, y0), (x0, y0 + 30), (x0 + 25, y0 + 30), (x0 + 25, y0), (x0, y0)]
        filas.append((S.Geometry(S.POLYGON, [anillo]), {"PARC": f"{k:04d}", "SUP": str(750 + k)}))
    ruta = carpeta / (nombre + ".shp")
    S.escribir_nuevo(ruta, S.POLYGON, [S.nuevo_campo("PARC", "C", 10), S.nuevo_campo("SUP", "N", 8)], filas)
    ruta.with_suffix(".prj").write_text('PROJCS["POSGAR_2007_Argentina_5",GEOGCS["GCS_POSGAR_2007"]]')
    return ruta


def huellas(carpeta=DATOS):
    return {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(carpeta).iterdir() if p.is_file()}


# las preguntas y el informe: se aprieta lo elegido (el botón de verdad)
respuestas, preguntas, informes, seguir = [], [], [], []


def exec_caja(self):
    preguntas.append(self.text())
    quiero = respuestas.pop(0)
    for b in self.buttons():
        if b.text() == quiero:
            b.click()
            return 0
    raise AssertionError(f"no hay «{quiero}» en {[b.text() for b in self.buttons()]}")


QMessageBox.exec = exec_caja


def capas(nombre):
    return [c for c in QgsProject.instance().mapLayers().values() if c.name() == nombre]


def correr():
    from geocad import classFactory, modulos, botones
    from geocad import recuperar_qgis as RQ

    orig_informe = RQ.informe_dialog

    class Envoltura:
        def __init__(self, dlg):
            self.dlg = dlg

        def exec(self):
            informes.append(self.dlg.texto)
            return seguir.pop(0) if seguir else 0

    RQ.informe_dialog = lambda *a, **k: Envoltura(orig_informe(*a, **k))
    modulos.guardar("qgis", {m.clave: (m.clave == "recuperar_shp") for m in modulos.catalogo("qgis")})
    plug = classFactory(iface)
    plug.initGui()
    esperar(300)
    check("el recuperador arrancó prendido", plug.recuperador is not None and plug.recuperador.automatico)
    textos = [a.text() for a in plug.menu.actions()]
    check("en el menú GeoCAD", "Recuperar SHP dañado... (RECUPERAR)" in textos, textos)
    bancos = dict(botones.bancos("qgis", list(plug.actions.values()), plug._id_boton))
    check("en el banco Coordenadas e intercambio",
          plug.actions["recuperar"] in bancos.get(botones.BANCO + "Coordenadas e intercambio", []))

    # 1. QGIS no puede abrirlo (sin .shx)
    sin_shx = hacer("sin_shx", 25)
    sin_shx.with_suffix(".shx").unlink()
    antes = huellas()
    respuestas.append("Recuperar"); seguir.append(1)
    iface.addVectorLayer(str(sin_shx), "sin_shx", "ogr")
    esperar(1500)
    check("sin .shx: pregunta", len(preguntas) == 1 and "sin_shx.shp" in preguntas[0], preguntas)
    check("sin .shx: informe", informes and informes[-1].startswith("RECUPERAR — 1 recuperado."), informes[-1:])
    nueva = capas("sin_shx_recuperado")
    check("sin .shx: copia agregada y válida", len(nueva) == 1 and nueva[0].isValid() and nueva[0].featureCount() == 25,
          [(c.isValid(), c.featureCount()) for c in nueva])
    check("sin .shx: original intacto", {k: v for k, v in huellas().items() if k in antes} == antes)

    # 2. a medias: la .dbf con otras mayúsculas (QGIS abre sin tabla)
    preguntas.clear(); informes.clear()
    medias = hacer("medias", 10)
    medias.with_suffix(".dbf").rename(DATOS / "MEDIAS.dbf")
    respuestas.append("Recuperar"); seguir.append(1)
    capa = iface.addVectorLayer(str(medias), "medias", "ogr")
    esperar(1500)
    check("a medias: QGIS la abrió", capa is not None and capa.isValid())
    check("a medias: pregunta", len(preguntas) == 1 and "medias.shp" in preguntas[0], preguntas)
    copia = capas("medias")           # la capa recién agregada pasa a la copia, con su nombre
    check("a medias: la capa pasa a la copia, con la tabla",
          len(copia) == 1 and "medias_recuperado.shp" in copia[0].source()
          and [f.name() for f in copia[0].fields()][:2] == ["PARC", "SUP"],
          [(c.source(), [f.name() for f in c.fields()]) for c in copia])

    # 3. arrastrar: dañado lo toma GeoCAD, sano lo deja a QGIS
    preguntas.clear(); informes.clear()
    sano = hacer("sano", 5)
    soltar = plug.recuperador._soltar
    check("soltar: hay manejador", soltar is not None)
    check("soltar: el sano lo abre QGIS", soltar.handleFileDrop(str(sano)) is False)
    roto = hacer("roto", 8)
    b = roto.read_bytes(); roto.write_bytes(b[:-20])
    respuestas.append("Recuperar"); seguir.append(1)
    check("soltar: el dañado lo toma GeoCAD", soltar.handleFileDrop(str(roto)) is True)
    esperar(800)
    copia = capas("roto_recuperado")
    check("soltar: copia agregada", len(copia) == 1 and copia[0].isValid() and copia[0].featureCount() == 8,
          [(c.isValid(), c.featureCount()) for c in copia])
    check("soltar: el informe dice lo perdido", informes and "geometría de 1 objetos" in informes[-1], informes[-1:])

    # 4. proyecto con una capa que no carga
    preguntas.clear(); informes.clear()
    QgsProject.instance().clear()
    esperar(300)
    pdir = Path(tempfile.mkdtemp(prefix="banco-proy-"))
    de_proy = hacer("lotes", 12, pdir)
    lotes = QgsVectorLayer(str(de_proy), "Lotes de la obra", "ogr")
    QgsProject.instance().addMapLayer(lotes)
    esperar(300)
    proyecto = pdir / "obra.qgz"
    QgsProject.instance().write(str(proyecto))
    QgsProject.instance().clear()
    esperar(300)
    b = bytearray(de_proy.read_bytes()); b[:4] = b"\0\0\0\0"; de_proy.write_bytes(bytes(b))
    QgsProject.instance().setBadLayerHandler(QgsProjectBadLayerHandler())   # sin la ventana de capas no disponibles
    respuestas.append("Recuperar"); seguir.append(1)
    QgsProject.instance().read(str(proyecto))
    iface.projectRead.emit()          # lo que hace QGIS al terminar de abrir un proyecto
    esperar(1500)
    check("proyecto: pregunta", len(preguntas) == 1 and "lotes.shp" in preguntas[0], preguntas)
    capa = capas("Lotes de la obra")
    check("proyecto: la capa pasa a la copia, con su nombre",
          len(capa) == 1 and capa[0].isValid() and "lotes_recuperado.shp" in capa[0].source()
          and capa[0].featureCount() == 12, [(c.isValid(), c.source()) for c in capa])

    # 5. un vacío: sólo el informe
    preguntas.clear(); informes.clear()
    vacia = hacer("vacia", 3)
    for e in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
        vacia.with_suffix(e).write_bytes(b"")
    seguir.append(0)
    iface.addVectorLayer(str(vacia), "vacia", "ogr")
    esperar(1500)
    check("vacío: no pregunta", not preguntas, preguntas)
    check("vacío: informe de 0 bytes", informes and informes[-1].startswith("RECUPERAR — 1 vacío.") and "0 bytes" in informes[-1],
          informes)

    # 6. «Ahora no»: nada escrito
    preguntas.clear(); informes.clear()
    otro = hacer("otro", 4); otro.with_suffix(".shx").unlink()
    antes = huellas()
    respuestas.append("Ahora no")
    iface.addVectorLayer(str(otro), "otro", "ogr")
    esperar(1500)
    check("Ahora no: preguntó", len(preguntas) == 1)
    check("Ahora no: no escribe", huellas() == antes)
    check("Ahora no: no vuelve a preguntar", (iface.addVectorLayer(str(otro), "otro", "ogr"), esperar(1200), len(preguntas))[2] == 1)

    # 7. módulo apagado: nada automático, la orden sigue
    preguntas.clear(); informes.clear()
    modulos.guardar("qgis", {"recuperar_shp": False}); plug.aplicar_modulos(); esperar(300)
    otro2 = hacer("otro2", 4); otro2.with_suffix(".shx").unlink()
    iface.addVectorLayer(str(otro2), "otro2", "ogr")
    esperar(1500)
    check("apagado: no pregunta", not preguntas and not informes, preguntas)
    check("apagado: la orden sigue en el menú",
          "Recuperar SHP dañado... (RECUPERAR)" in [a.text() for a in plug.menu.actions()])

    # 8. la orden: el diálogo de archivos
    preguntas.clear(); informes.clear()
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([str(otro2), str(otro2.with_suffix(".dbf")), str(sano)], ""))
    seguir.append(1)
    plug.actions["recuperar"].trigger()
    esperar(800)
    check("orden: informe 1 recuperado y 1 sano", informes and informes[-1].startswith("RECUPERAR — 1 recuperado, 1 sano."),
          informes[-1:])
    check("orden: agregada", len(capas("otro2_recuperado")) == 1 and capas("otro2_recuperado")[0].featureCount() == 4)

    # 8b. la ventanita de avance y Cancelar mientras barre (no escribe nada)
    preguntas.clear(); informes.clear()
    gdir = Path(tempfile.mkdtemp(prefix="banco-grande-"))
    grande = hacer("grande", 30, gdir)
    b = grande.read_bytes(); grande.write_bytes(b[:100] + os.urandom(3_000_000) + b[100:])
    grande.with_suffix(".shx").unlink()
    antes = huellas(gdir)
    etapas = []
    orig_etapa = RQ.AvanceQgis.etapa

    def etapa(self, texto, total=0, cancelable=True):
        orig_etapa(self, texto, total, cancelable)
        etapas.append(self.dlg.labelText())
        if texto.startswith("Barriendo"):
            self.dlg.cancel()          # el botón Cancelar de la ventanita
    RQ.AvanceQgis.etapa = etapa
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([str(grande)], ""))
    seguir.append(0)
    plug.actions["recuperar"].trigger()
    esperar(500)
    RQ.AvanceQgis.etapa = orig_etapa
    check("avance: muestra las etapas", any(t.startswith("2/4  Barriendo") for t in etapas), etapas)
    check("avance: Cancelar no escribe", huellas(gdir) == antes)
    check("avance: el informe lo dice", informes and "1 cancelado o con error" in informes[-1], informes[-1:])

    # 9. la línea de comandos de Dibujo
    modulos.guardar("qgis", {"dibujo": True}); plug.aplicar_modulos(); plug._cargar_subs(); esperar(500)
    dib = plug.subs.activos.get("dibujo", (None,))[0] if plug.subs else None
    specs = getattr(getattr(dib, "mgr", None), "specs", {})
    check("Dibujo: RECUPERAR en la línea de comandos", "RECUPERAR" in specs and "RECOVERSHP" in specs["RECUPERAR"].aliases,
          list(specs)[:5])
    plug.unload()
    esperar(300)


def fin():
    try:
        correr()
    except Exception:
        lineas.append(traceback.format_exc())
        fallas.append("excepción")
    lineas.append("TODO OK" if not fallas else "FALLAS: %s" % ", ".join(fallas))
    with open(os.environ["BANCO_SALIDA"], "w", encoding="utf-8") as sal:
        sal.write("\n".join(str(x) for x in lineas) + "\n")
    os._exit(0)


QTimer.singleShot(1500, fin)
