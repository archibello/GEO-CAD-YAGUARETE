# SPDX-License-Identifier: GPL-3.0-or-later
"""RECUPERAR en QGIS (3.104.0): los mismos preceptos que en IngeCAD.

* El original NUNCA se toca: la copia va al lado, <nombre>_recuperado, con
  su informe .txt (recuperar.py del núcleo, el mismo de IngeCAD).
* Vacío (0 bytes): sólo se avisa.
* Al terminar, el «Informe de RECUPERAR» (resumen y lo encontrado y perdido
  de cada archivo, «Abrir la carpeta») con «Agregar al proyecto».
* Ventanita de avance con Cancelar mientras se barre (no escribe nada).

Se dispara sola al encontrar un SHP dañado (módulo «RECUPERAR: SHP
dañados», apagable; Fernando, 01/12/2026):
  1. al arrastrar un .shp dañado sobre QGIS (antes que QGIS lo abra);
  2. cuando QGIS avisa que un .shp «no es una fuente válida»;
  3. al abrir un proyecto con capas .shp que no cargan: la capa pasa a
     apuntar a la copia sólo si se acepta (el proyecto no se guarda solo);
  4. con una revisión rápida de cada .shp que entra: si QGIS lo abrió a
     medias (sin tabla, cortado), avisa.
Además la orden RECUPERAR: menú GeoCAD, Administrar Herramientas y la línea
de comandos de Dibujo.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from qgis.core import QgsProject
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon

from . import recuperar as R

# Lo demás de Qt y qgis.gui se importa al usarlo: el complemento arranca igual
# donde falte (las pruebas sin QGIS) y la orden queda en el menú.

TITULO = "GeoCAD Yaguareté"
ICONO = Path(__file__).parent / "iconos" / "recuperar_shp.png"
#: un .shp en un texto (mensajes de QGIS): rutas de Linux, macOS y Windows
RUTA_SHP = re.compile(r"((?:[A-Za-z]:[\\/]|/)[^<>\"'|\n]*?\.shp)\b", re.IGNORECASE)


def icono() -> QIcon:
    return QIcon(str(ICONO))


def _clave(ruta) -> str:
    return R._clave(str(Path(ruta).with_suffix("")))


def ruta_de_capa(capa) -> str | None:
    """El .shp de una capa OGR (sin |layerid=...), o None."""
    try:
        from qgis.core import QgsVectorLayer
        if not isinstance(capa, QgsVectorLayer) or capa.providerType() != "ogr":
            return None
        fuente = capa.source().split("|")[0]
    except Exception:  # noqa: BLE001
        return None
    return fuente if fuente.lower().endswith(".shp") else None


def rutas_en_texto(texto: str) -> list:
    return [m.group(1) for m in RUTA_SHP.finditer(texto or "")]


# -------------------------------------------------------------------- ventanas
class Cancelado(Exception):
    """Cancelar en la ventanita mientras se barre: no se escribió nada."""


class AvanceQgis:
    """La ventanita de avance (etapa / paso, como avance.py de IngeCAD)."""

    def __init__(self, parent, titulo: str, etapas: int = 4, demora: float = 0.4) -> None:
        from qgis.PyQt.QtCore import Qt
        from qgis.PyQt.QtWidgets import QProgressDialog
        self.etapas, self.numero, self.cancelable = etapas, 0, True
        self._ultimo = 0.0
        self.registro = []
        self.dlg = QProgressDialog(titulo, "Cancelar", 0, 0, parent)
        self.dlg.setWindowTitle("Recuperar SHP (RECUPERAR)")
        self.dlg.setWindowModality(Qt.WindowModality.WindowModal)
        self.dlg.setMinimumDuration(int(demora * 1000))
        self.dlg.setAutoClose(False)
        self.dlg.setAutoReset(False)

    def etapa(self, texto: str, total: int = 0, cancelable: bool = True) -> None:
        from qgis.PyQt.QtWidgets import QApplication
        self.numero += 1
        self.cancelable = cancelable
        self.registro.append((self.numero, texto, total))
        self.dlg.setLabelText(f"{self.numero}/{self.etapas}  {texto}...")
        self.dlg.setMaximum(max(0, int(total)))
        self.dlg.setValue(0)
        QApplication.processEvents()

    def paso(self, hechos=None) -> None:
        if hechos is not None and self.dlg.maximum():
            self.dlg.setValue(min(int(hechos), self.dlg.maximum()))
        ahora = time.monotonic()
        if ahora - self._ultimo >= 0.1:
            from qgis.PyQt.QtWidgets import QApplication
            self._ultimo = ahora
            QApplication.processEvents()
        if self.cancelable and self.dlg.wasCanceled():
            raise Cancelado()

    def cerrar(self) -> None:
        self.dlg.close()
        self.dlg.deleteLater()


def informe_dialog(texto: str, carpeta=None, seguir: str = "", parent=None):
    """El informe al terminar (como en IngeCAD 3.103.1). exec() verdadero =
    se apretó ``seguir``."""
    from qgis.PyQt.QtCore import QUrl
    from qgis.PyQt.QtGui import QDesktopServices
    from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout

    dlg = QDialog(parent)
    dlg.texto, dlg.carpeta = texto, carpeta
    dlg.setWindowTitle("Informe de RECUPERAR")
    dlg.resize(720, 480)
    lay = QVBoxLayout(dlg)
    caja = QPlainTextEdit(texto)
    caja.setReadOnly(True)
    lay.addWidget(caja)
    botones = QDialogButtonBox()
    if carpeta is not None:
        abrir = botones.addButton("Abrir la carpeta", QDialogButtonBox.ButtonRole.ActionRole)
        abrir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(carpeta))))
    if seguir:
        botones.addButton(seguir, QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cerrar", QDialogButtonBox.ButtonRole.RejectRole)
    else:
        botones.addButton("Cerrar", QDialogButtonBox.ButtonRole.AcceptRole)
    botones.accepted.connect(dlg.accept)
    botones.rejected.connect(dlg.reject)
    lay.addWidget(botones)
    return dlg


def manejador_soltar(recuperador):
    """Un .shp dañado soltado sobre QGIS: lo toma GeoCAD; uno sano, QGIS."""
    from qgis.gui import QgsCustomDropHandler

    class Soltar(QgsCustomDropHandler):
        def customUriProviderKey(self):  # noqa: N802 -- QGIS
            return "geocad_recuperar_shp"

        def handleFileDrop(self, file):  # noqa: N802 -- QGIS
            try:
                if not str(file).lower().endswith(".shp") or not R.revisar_rapido(file):
                    return False
                QTimer.singleShot(0, lambda f=str(file): recuperador.ofrecer([(f, None, "soltar")]))
                return True
            except Exception:  # noqa: BLE001 -- ante la duda, QGIS lo abre como siempre
                return False

    return Soltar()


# -------------------------------------------------------------------- el que vigila
class RecuperadorQgis:
    """La orden y, con el módulo prendido, el disparo automático."""

    def __init__(self, iface, automatico: bool = True) -> None:
        self.iface = iface
        self.vistos = set()          # rutas ya ofrecidas en esta sesión de QGIS
        self.pendientes = {}         # clave -> (ruta, capa, origen)
        self.avisos = set()          # avisos de la barra ya leídos (nunca se releen)
        self.automatico = False
        self._soltar = None
        self._ocupado = False
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self._procesar)
        if automatico:
            self.encender()

    # módulo
    def encender(self) -> None:
        if self.automatico:
            return
        self.automatico = True
        try:
            self._soltar = manejador_soltar(self)
            self.iface.registerCustomDropHandler(self._soltar)
        except Exception:  # noqa: BLE001
            self._soltar = None
        for senal, slot in self._senales():
            try:
                senal().connect(slot)
            except Exception:  # noqa: BLE001 -- un QGIS sin esa señal: los demás disparos siguen
                pass

    def _senales(self):
        return ((lambda: self.iface.messageBar().widgetAdded, self._mensaje),
                (lambda: QgsProject.instance().layersAdded, self._capas_agregadas),
                (lambda: self.iface.projectRead, self._proyecto_leido))

    def apagar(self) -> None:
        if not self.automatico:
            return
        self.automatico = False
        for senal, slot in self._senales():
            try:
                senal().disconnect(slot)
            except Exception:  # noqa: BLE001
                pass
        if self._soltar is not None:
            try:
                self.iface.unregisterCustomDropHandler(self._soltar)
            except Exception:  # noqa: BLE001
                pass
            self._soltar = None

    def unload(self) -> None:
        self.apagar()
        self._timer.stop()

    # disparos
    def _anotar(self, ruta, capa, origen) -> None:
        clave = _clave(ruta)
        if clave in self.vistos:
            return
        viejo = self.pendientes.get(clave)
        if viejo is None or (capa is not None and viejo[1] is None):
            self.pendientes[clave] = (ruta, capa, origen)
        self._timer.start()

    def _mensaje(self, _widget=None) -> None:
        """«... no es un origen de datos válido»: el .shp que QGIS no pudo abrir.
        La señal trae un QWidget pelado (QGIS 4.4): se leen los avisos de la
        barra, que sí tienen título y texto."""
        try:
            items = list(self.iface.messageBar().items())
        except Exception:  # noqa: BLE001
            return
        for item in items:
            try:
                texto = f"{item.title()} {item.text()}"
            except Exception:  # noqa: BLE001
                continue
            if texto in self.avisos:     # por el texto: QGIS da un objeto nuevo cada vez
                continue
            self.avisos.add(texto)
            for ruta in rutas_en_texto(texto):
                if Path(ruta).with_suffix(".shp").parent.exists() and R.revisar_rapido(ruta):
                    self._anotar(ruta, None, "falla")

    def _capas_agregadas(self, capas) -> None:
        for capa in capas:
            self._revisar_capa(capa, "capa")

    def _proyecto_leido(self) -> None:
        self.vistos.clear()          # proyecto nuevo: se vuelve a mirar
        for capa in QgsProject.instance().mapLayers().values():
            self._revisar_capa(capa, "proyecto")

    def _revisar_capa(self, capa, origen) -> None:
        ruta = ruta_de_capa(capa)
        if ruta is None or not Path(ruta).exists() and not Path(ruta).with_suffix(".dbf").exists():
            return
        try:
            danada = (not capa.isValid()) or bool(R.revisar_rapido(ruta))
        except Exception:  # noqa: BLE001
            return
        if danada:
            self._anotar(ruta, capa, origen)

    def _procesar(self) -> None:
        if self._ocupado:            # una pregunta por vez
            self._timer.start()
            return
        items = list(self.pendientes.values())
        self.pendientes.clear()
        if items:
            self.ofrecer(items)

    # el procedimiento
    def ofrecer(self, items) -> None:
        """``items``: [(ruta, capa o None, origen)]. Mira sin escribir, avisa los
        vacíos, pregunta por los que tienen algo que rescatar, recupera con la
        ventanita, muestra el informe y agrega (o reapunta la capa rota)."""
        self._ocupado = True
        try:
            self._ofrecer(items)
        finally:
            self._ocupado = False

    def _ofrecer(self, items) -> None:
        vacios, rescatables, sanos = [], [], []
        for ruta, capa, origen in items:
            self.vistos.add(_clave(ruta))
            try:
                a = R.recuperar(ruta, escribir=False)
            except Exception:  # noqa: BLE001
                continue
            if a.estado in ("vacio", "nada"):
                vacios.append(a)
            elif a.estado == "recuperado":
                rescatables.append((ruta, capa, origen, a))
            elif origen == "soltar":
                sanos.append(ruta)   # lo vio raro la revisión rápida, pero está sano
        for ruta in sanos:
            self.iface.addVectorLayer(ruta, Path(ruta).stem, "ogr")
        if not rescatables:
            if vacios:
                self.informe(vacios)
            return
        from qgis.PyQt.QtWidgets import QMessageBox
        lineas = "\n".join(f"  • {Path(r).name}: {a.hallazgos[0] if a.hallazgos else ''}"
                           for r, _c, _o, a in rescatables)
        caja = QMessageBox(QMessageBox.Icon.Question, TITULO,
                           "GeoCAD encontró shapefiles dañados:\n" + lineas +
                           "\n\nRECUPERAR puede rescatar lo que queda en una copia nueva al lado "
                           "(<nombre>_recuperado, con un informe .txt de lo que se perdió). "
                           "El original no se toca.\n\n¿Recuperar?", parent=self.iface.mainWindow())
        si = caja.addButton("Recuperar", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if caja.clickedButton() is not si:
            for ruta, capa, origen, _a in rescatables:
                if origen == "soltar":   # lo de siempre: que QGIS lo abra como pueda
                    self.iface.addVectorLayer(ruta, Path(ruta).stem, "ogr")
            if vacios:
                self.informe(vacios)
            return
        resultados, destinos = list(vacios), []
        for ruta, capa, _origen, _a in rescatables:
            r = self.recuperar_uno(ruta)
            resultados.append(r)
            if isinstance(r, R.Recuperacion) and r.salida:
                destinos.append((r.salida, capa))
        if self.informe(resultados, "Agregar al proyecto" if destinos else ""):
            self.agregar(destinos)

    def recuperar_uno(self, ruta):
        """La Recuperacion, o un texto si se canceló o no se pudo escribir."""
        av = AvanceQgis(self.iface.mainWindow(), f"Recuperar SHP — {Path(ruta).name}")
        try:
            return R.recuperar(ruta, avance=av)
        except Cancelado:
            return f"RECUPERAR cancelado: {Path(ruta).name} quedó como estaba; no se escribió nada."
        except OSError as exc:
            return (f"RECUPERAR: no se pudo escribir la copia de {Path(ruta).name} ({exc}). "
                    "El original no se tocó.")
        finally:
            av.cerrar()

    def informe(self, resultados, seguir: str = "") -> bool:
        if not resultados:
            return False
        carpeta = None
        for r in resultados:
            if isinstance(r, R.Recuperacion):
                carpeta = (r.salida or r.original).parent
                if r.salida:
                    break
        dlg = informe_dialog(R.informe_conjunto(resultados), carpeta, seguir, self.iface.mainWindow())
        return bool(dlg.exec()) and bool(seguir)

    def agregar(self, destinos) -> None:
        """Cada copia al proyecto; una capa rota del proyecto pasa a la copia
        (con su estilo); el proyecto no se guarda solo."""
        proyecto = QgsProject.instance()
        for salida, capa in destinos:
            self.vistos.add(_clave(salida))
            if capa is not None and proyecto.mapLayer(capa.id()) is not None:
                try:
                    capa.setDataSource(str(salida), capa.name(), "ogr")
                    if capa.isValid():
                        continue
                except Exception:  # noqa: BLE001 -- si no se puede, se agrega aparte
                    pass
            self.iface.addVectorLayer(str(salida), Path(salida).stem, "ogr")

    # la orden
    def elegir(self) -> None:
        """RECUPERAR: elegir uno o varios, recuperar, informe y agregar."""
        from qgis.PyQt.QtWidgets import QFileDialog
        rutas, _f = QFileDialog.getOpenFileNames(
            self.iface.mainWindow(), "Recuperar SHP dañado", "",
            "Shapefile (*.shp *.SHP *.dbf *.DBF *.shx *.SHX);;Todos (*)")
        if not rutas:
            return
        vistos, resultados, destinos = set(), [], []
        self._ocupado = True
        try:
            for ruta in rutas:
                clave = _clave(ruta)
                if clave in vistos:   # .shp y .dbf del mismo: una sola vez
                    continue
                vistos.add(clave)
                self.vistos.add(clave)
                r = self.recuperar_uno(ruta)
                resultados.append(r)
                if isinstance(r, R.Recuperacion) and r.salida:
                    destinos.append((r.salida, None))
            if self.informe(resultados, "Agregar al proyecto" if destinos else ""):
                self.agregar(destinos)
        finally:
            self._ocupado = False
