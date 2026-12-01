# SPDX-License-Identifier: GPL-3.0-or-later
"""GeoCAD en QGIS: menú «GeoCAD», con módulos que se eligen la primera vez
que se abre y se cambian en GeoCAD > Módulos... (ver modulos.py).

Módulo Puente (la otra punta del puente con IngeCAD):

* Enviar a IngeCAD lo que se está viendo (capas visibles) o la capa activa.
  Si IngeCAD está cerrado, intenta abrirlo; el pedido queda esperando.
* Mientras IngeCAD tiene tomada una capa (archivo .ingecad.lock), QGIS la
  pone en solo lectura; al soltarla, la vuelve a habilitar.
* Cuando IngeCAD guarda, QGIS recarga esa capa.
* Configuración común: la misma página que en IngeCAD, el mismo archivo.

Los mensajes viajan por archivos (ver buzon.py): sin red y sin puertos.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
from pathlib import Path

from qgis.core import (Qgis, QgsCoordinateTransform, QgsProject, QgsProviderRegistry,
                       QgsApplication, QgsVectorLayer)
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from qgis.PyQt.QtWidgets import QLabel, QMenu, QMessageBox, QWidgetAction

try:                                    # Qt6 (QGIS 4)
    from qgis.PyQt.QtGui import QAction
except ImportError:                     # Qt5 (QGIS 3)
    from qgis.PyQt.QtWidgets import QAction

from . import actualizar, aviso_versiones, bloqueo, color_barra, botones, botones_barras, buzon, config, desde_ingecad, modulos, nombre, submodulos, ventana_alta

MENU_TITLE = nombre.NOMBRE_CORTO
# Verde bosque (opción B), del ícono de QGIS (Fernando, 12/11/2026): sólo nuestro menú, los de QGIS quedan igual
ESTILO_MENU = """
QMenu { background-color: #1F4A26; color: #F2F7EE; border: 1px solid #3B6B40; }
QMenu::item { background-color: transparent; padding: 4px 28px 4px 30px; }
QMenu::item:selected { background-color: #3F7F3A; color: #FFFFFF; }
QMenu::item:disabled { color: #8FAA90; }
QMenu::separator { height: 1px; background-color: #3B6B40; margin: 4px 8px; }
"""
PROGRAMA = "qgis"
VIEJOS = ("ingecad_puente",)          # Puente IngeCAD-QGIS 1.x
#: las barras de GeoCAD que entran en Administrar botones (3.38.0), en su orden
BARRAS_GEOCAD = ("DibujoCADToolbar", "EdicionCADToolbar", "TextoCADToolbar", "BloquesCADToolbar",
                 "PresentacionesCADToolbar", "CadLayersToolbar", "GeoCADToolbar")
VERSION = "3.104.1"
_MSG = {"info": Qgis.MessageLevel.Info, "ok": Qgis.MessageLevel.Success,
        "warn": Qgis.MessageLevel.Warning, "error": Qgis.MessageLevel.Critical}
_YES = QMessageBox.StandardButton.Yes
_NO = QMessageBox.StandardButton.No
_CANCEL = QMessageBox.StandardButton.Cancel


# -- qué archivo hay detrás de una capa ------------------------------------------------

def layer_source(layer):
    """("gpkg", ruta, tabla) / ("shp", ruta, "") o None si no es un archivo
    que el puente sepa editar."""
    if not isinstance(layer, QgsVectorLayer) or layer.providerType() != "ogr":
        return None
    parts = QgsProviderRegistry.instance().decodeUri("ogr", layer.source())
    path = parts.get("path") or ""
    if not path:
        return None
    ext = Path(path).suffix.lower()
    if ext == ".shp":
        return ("shp", str(Path(path).resolve()), "")
    if ext == ".gpkg":
        table = parts.get("layerName") or ""
        if not table:
            try:
                conn = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
                row = conn.execute("SELECT table_name FROM gpkg_contents "
                                   "WHERE data_type = 'features' LIMIT 1").fetchone()
                conn.close()
                table = row[0] if row else ""
            except sqlite3.Error:
                table = ""
        return ("gpkg", str(Path(path).resolve()), table) if table else None
    return None


def lock_target(fmt: str, path: str, table: str) -> str:
    return f"{path}.{table}" if fmt == "gpkg" else path


def locked(fmt: str, path: str, table: str):
    """El contenido del bloqueo de IngeCAD para esa capa, o None.
    (El nombre de la tabla se compara sin distinguir mayúsculas.)"""
    target = lock_target(fmt, path, table)
    found = bloqueo.read(target)
    if found is not None or fmt != "gpkg":
        return found
    folder = Path(path).parent
    want = (Path(path).name + "." + table + ".ingecad.lock").lower()
    try:
        for p in folder.iterdir():
            if p.name.lower() == want:
                return bloqueo.read(str(p)[:-len(".ingecad.lock")])
    except OSError:
        pass
    return None


def _same(ref: dict, src) -> bool:
    fmt, path, table = src
    return (ref.get("ruta") == path
            and (ref.get("tabla") or "").lower() == (table or "").lower())


def _juntar_estilo(ref: dict, pres: dict) -> None:
    """Suma a ``ref`` la presentación de otra capa del mismo archivo: lo de cada
    objeto se junta; de lo demás (tabla de capas, temático) queda lo de la primera."""
    if not pres:
        return
    estilo = ref.setdefault("estilo", {})
    for clave, valor in pres.items():
        if clave in ("objetos", "simbolos", "rotulos", "rotulos_sig") and clave in estilo:
            estilo[clave].update(valor)
        else:
            estilo.setdefault(clave, valor)


# -- el complemento ---------------------------------------------------------------------

class GeoCAD:
    def __init__(self, iface) -> None:
        self.iface = iface
        self.timer = None
        self.ticks = 0
        self.readonly_by_us: set[str] = set()
        self.warned_editing: set[str] = set()
        self._launch = None
        self.menu = None
        self.toolbar = None
        self.actions = {}
        self.subs = None
        self.tablas = None          # módulo «Tablas»: Pegar tabla en las composiciones
        self.referencias = None     # módulo «Referencias»: Shift + clic derecho al digitalizar
        self.pegar_lugar = None     # módulo «Pegar en el lugar»: Edición > Pegar en el lugar (3.66.0)
        self.imagen_base = None     # módulo «Imagen base»: barra en las composiciones (3.71.0)
        self.capa_seleccion = None  # módulo «Crear capa a partir de elementos seleccionados» (3.73.0)
        self.recuperador = None     # RECUPERAR (3.104.0): la orden siempre; el disparo, su módulo
        self.espacios = None        # Ver > Herramientas GeoCAD y el espacio de cada una (3.72.0)
        self._espacios_pendiente = False
        self._cargando = False
        self._submenus = []

    # ciclo de vida
    def initGui(self) -> None:
        mw = self.iface.mainWindow()
        config.migrar()
        aqui = Path(__file__).resolve().parent
        self.subs = submodulos.Cargador(self.iface, __package__, aqui.parent,
                                        al_cambiar=self._subs_cambiaron)
        self.menu = QMenu(MENU_TITLE, mw)
        self.menu.setObjectName("GeoCADMenu")
        self.menu.setStyleSheet(ESTILO_MENU)   # prueba de color (12/11/2026); los submenús lo heredan
        self._sync_recuperar()
        self._build_menu()
        menubar = mw.menuBar()
        try:
            menubar.insertMenu(self.iface.helpMenu().menuAction(), self.menu)
        except Exception:
            menubar.addMenu(self.menu)
        # 3.78.1 (Fernando): el título en la barra, del color del menú; 3.78.3: en el tono
        # claro, y con el menú abierto o el mouse encima, en el del menú
        color_barra.instalar(menubar, lambda t: t == MENU_TITLE, "#3F7F3A", "#1F4A26", "#F2F7EE")
        self._sync_toolbar()
        self._export_icon()
        if self._puente():
            try:
                buzon.heartbeat("qgis", {"version": VERSION})
            except OSError:
                pass
        self.timer = QTimer(mw)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        QTimer.singleShot(0, self._primer_inicio)

    def _kml(self, orden: str):
        """Exportar a Google Earth (3.74.0); el módulo se carga recién al usarlo."""
        try:
            from . import kml_qgis as KQ
            return getattr(KQ.KmlQgis(self.iface), orden)()
        except Exception as exc:  # noqa: BLE001 - nunca tira abajo a QGIS
            self._bar(f"Exportar a Google Earth: {type(exc).__name__}: {exc}", "warn", 10)
            return None

    def _puente(self) -> bool:
        return modulos.activo(PROGRAMA, "puente")

    def _titulo_seccion(self, texto: str) -> None:
        """Título de sección visible con el menú pintado (addSection no muestra
        el texto cuando el menú tiene hoja de estilo)."""
        etiqueta = QLabel(texto)
        etiqueta.setStyleSheet("QLabel { color: #B9D97A; font-weight: bold; padding: 5px 12px 3px 12px; }")
        accion = QWidgetAction(self.menu)
        accion.setDefaultWidget(etiqueta)
        accion.setEnabled(False)
        self.menu.addAction(accion)

    def _build_menu(self) -> None:
        """El menú según los módulos activos (se rearma al cambiarlos)."""
        self.menu.clear()
        self.actions = {}
        add = self._add_action
        if self._puente():
            self._titulo_seccion("Puente con IngeCAD")
            # 3.50.1 (Fernando): sólo «Enviar a IngeCAD»; lo demás, en su ventana
            add("send", "Enviar a IngeCAD...", self.send_default, self._ingecad_icon())
            self.menu.addSeparator()
            add("reload", "Recargar las capas que editó IngeCAD", self.reload_all)
            add("status", "Estado del puente...", self.show_status)
        # 3.104.0 (Fernando): RECUPERAR también en el menú GeoCAD, y en el banco
        self.menu.addSeparator()
        from . import recuperar_qgis
        add("recuperar", "Recuperar SHP dañado... (RECUPERAR)", self.recuperar_shp, recuperar_qgis.icono())
        # 3.60.7 (Fernando): sin los submenús Dibujo CAD y Capas CAD; sus comandos
        # quedan como bancos de respaldo en Administrar botones (_bancos)
        self._submenus = []
        if self.tablas is not None:
            # Fernando: fuera del menú GeoCAD; siguen en la barra de cada composición
            # y de respaldo en Administrar Herramientas (_bancos usa self.actions)
            for clave, texto, orden, icono in (
                    ("pegartabla", "Pegar tabla en la composición (GenOffice, Calc, Excel, QGIS)...",
                     self.tablas.pegar_menu, self.tablas.icono()),
                    ("copiartabla", "Copiar la tabla elegida de la composición (con su formato)...",
                     self.tablas.copiar_menu, self.tablas.icono_copiar())):
                a = QAction(icono, texto, self.iface.mainWindow())
                a.triggered.connect(orden)
                a.setProperty("geocad_id", "geocad:" + clave)
                self.actions[clave] = a
        if self.pegar_lugar is not None:
            # 3.70.7 (Fernando): fuera del menú GeoCAD; la acción queda de respaldo
            # en el banco Edición de Administrar Herramientas (_bancos usa self.actions)
            a = QAction(QIcon(str(Path(__file__).parent / "iconos" / "pegar_lugar.png")),
                        "Pegar en el lugar (PEGARORIG, Ctrl+Alt+V)", self.iface.mainWindow())
            a.triggered.connect(self.pegar_lugar.pegar)
            a.setProperty("geocad_id", "geocad:pegarorig")
            self.actions["pegarorig"] = a
        if self.capa_seleccion is not None:
            # 3.73.0 (Fernando): menú Vectorial y clic derecho sobre la capa, no en el
            # menú GeoCAD; de respaldo en el banco Edición de Administrar Herramientas
            a = QAction(self.capa_seleccion.icono(), "Crear capa a partir de elementos seleccionados",
                        self.iface.mainWindow())
            a.triggered.connect(self.capa_seleccion.crear)
            a.setProperty("geocad_id", "geocad:capaseleccion")
            self.actions["capaseleccion"] = a
        if self.imagen_base is not None:
            # 3.71.0 (Fernando): sólo en la presentación y de respaldo en el banco
            # Edición de Administrar Herramientas; nunca en el menú GeoCAD
            for clave, texto, orden, icono in self.imagen_base.respaldo():
                a = QAction(self.imagen_base.icono(icono), texto, self.iface.mainWindow())
                a.triggered.connect(orden)
                a.setProperty("geocad_id", "geocad:" + clave)
                self.actions[clave] = a
        if modulos.activo(PROGRAMA, "googleearth"):
            self.menu.addSeparator()
            from . import googleearth_qgis as GEQ

            sub = self.menu.addMenu("Google Earth")
            self._submenus.append(sub)
            iconos = Path(__file__).parent / "iconos"
            for clave, texto, slot, icono in (
                    ("ge_abrir", "Abrir Google Earth con GeoCAD",
                     lambda: GEQ.abrir(self.iface, abrir_ge=True), "google_earth.png"),
                    ("ge_capturar", "Capturar vista (Ctrl+Alt+G)",
                     lambda: GEQ.abrir(self.iface, capturar=True), "capturar_ge.png"),
                    ("ge_configurar", "Configurar captura...", lambda: GEQ.configurar(self.iface), "")):
                a = QAction(QIcon(str(iconos / icono)), texto, self.iface.mainWindow()) if icono \
                    else QAction(texto, self.iface.mainWindow())
                a.triggered.connect(slot)
                a.setProperty("geocad_id", "geocad:" + clave)
                self._icono_banco(a)
                sub.addAction(a)
                self.actions[clave] = a
            # 3.76.0 (Fernando): el capítulo 3 del manual, al pie del submenú
            sub.addSeparator()
            a = QAction("Manual de Google Earth (capítulo 3)...", self.iface.mainWindow())
            a.triggered.connect(lambda: self.open_manual("googleearth"))
            sub.addAction(a)
            self.actions["manual_ge"] = a
            # 3.74.0 (Fernando: «no agregues al menú GeoCAD nada, todo va al banco de
            # herramientas»): sin entrada de menú, sólo en Administrar Herramientas
            for clave, texto, orden, icono in (
                    ("ge_exportar", "Exportar a Google Earth (KML/KMZ)...", "exportar", "exportar_kml.png"),
                    ("ge_ver", "Ver en Google Earth (capas visibles)", "ver", "ver_google_earth.png")):
                a = QAction(QIcon(str(iconos / icono)), texto, self.iface.mainWindow())
                a.triggered.connect(lambda _marcado=False, o=orden: self._kml(o))
                a.setProperty("geocad_id", "geocad:" + clave)
                self.actions[clave] = a
        self.menu.addSeparator()
        add("modules", "Módulos...", self.choose_modules)
        add("botones", "Administrar Herramientas...", self.administrar_botones)
        add("config", "Configuración común...", self.open_config)
        add("update", "Actualizar GeoCAD Yaguareté (QGIS e IngeCAD)...", self.update_bridge)
        # 3.76.0 (Fernando): el manual en GitHub, en el capítulo de QGIS
        add("manual", "Manual de usuario (QGIS)...", lambda: self.open_manual("qgis"))
        add("about", f"Acerca de {nombre.NOMBRE} (versión {VERSION})...", self.about)
        self._aplicar_espacios()

    def _acciones_por_boton(self) -> dict:
        return {self._id_boton(a): a for _n, fila in self._bancos() for a in fila if self._id_boton(a)}

    def _fabrica_botones(self) -> list:
        elems = botones_barras.elementos(self._fabricas(), self._id_boton, self.iface.mainWindow(),
                                         bancos=self._bancos())
        return [(n, [b for b, _a in fila]) for n, fila in elems]

    def _categorias_barras(self) -> list:
        """[(categoría, [botones])] de Administrar Herramientas, prendidas o no."""
        fabrica = self._fabrica_botones()
        return [(n, [b for b, _v in fila])
                for n, fila in botones.distribuir(fabrica, botones.leer(PROGRAMA), PROGRAMA)
                if not botones.es_banco(n)]

    def _distribucion(self, fabrica):
        """Las barras principales, sin lo que tiene su lugar en las presentaciones."""
        from . import espacios
        return espacios.sin_presentacion(botones.barras(PROGRAMA, fabrica), fabrica,
                                         espacios.fuera_de_modelo(espacios.leer()))

    def _aplicar_espacios(self) -> None:
        """Una sola vez por tanda: descargar un módulo rearma el menú por cada entrada."""
        if not self._espacios_pendiente:
            self._espacios_pendiente = True
            QTimer.singleShot(0, self._aplicar_espacios_ya)

    def _aplicar_espacios_ya(self) -> None:
        """Cada herramienta en el espacio elegido."""
        self._espacios_pendiente = False
        if self.menu is None:
            return                  # ya descargado
        try:
            if self.espacios is None:
                from .espacios import EspaciosQgis
                self.espacios = EspaciosQgis(self.iface, self._acciones_por_boton, self._categorias_barras,
                                             self._aplicar_botones)
            self.espacios.aplicar()
        except Exception as exc:  # noqa: BLE001 - quedan donde estaban
            self._bar(f"Herramientas GeoCAD: {type(exc).__name__}: {exc}", "warn")

    # primera vez: retirar el Puente 1.x y elegir los módulos
    def _retirar_viejos(self) -> list:
        return submodulos.retirar(Path(__file__).resolve().parent.parent, VIEJOS)

    def _subs_cambiaron(self) -> None:
        if not self._cargando and self.menu is not None:
            self._build_menu()

    def _cargar_subs(self) -> None:
        if self.subs is None:
            return
        self._cargando = True
        try:
            self.subs.cargar(modulos.estado(PROGRAMA))
        finally:
            self._cargando = False
        self._sync_tablas()
        self._build_menu()
        self._aplicar_botones()
        for aviso in self.subs.tomar_avisos():
            self._bar(aviso, "ok" if aviso.startswith("Se retiró") else "warn", 10)

    def _primer_inicio(self) -> None:
        # con las barras y los paneles ya puestos: ¿la ventana entra en la pantalla? (3.60.4)
        QTimer.singleShot(8000, lambda: ventana_alta.revisar(
            self.iface, lambda t: self.iface.messageBar().pushMessage(
                "GeoCAD", t, level=_MSG["warn"], duration=30)))
        retirados = self._retirar_viejos()
        if retirados:
            self._bar("Se retiró el Puente IngeCAD-QGIS 1.x (queda una copia como "
                      ".anterior-ingecad_puente). Ahora todo está en el menú «GeoCAD Yaguareté».", "ok", 10)
        if not modulos.elegido(PROGRAMA):
            self.choose_modules(primera_vez=True)
        elif modulos.nuevos(PROGRAMA):
            # una versión nueva trajo módulos: se ofrecen (Cancelar = sus valores
            # por defecto, y no se vuelve a preguntar)
            self.choose_modules()
            if modulos.nuevos(PROGRAMA):
                modulos.aceptar_nuevos(PROGRAMA)
            self._cargar_subs()
        else:
            self._cargar_subs()
        QTimer.singleShot(3000, self._aviso_github)      # 3.95.0

    # -- aviso de versiones nuevas publicadas en GitHub (3.95.0) -----------------------
    def _aviso_github(self) -> None:
        """Una vez por día se le pregunta a GitHub, en otro hilo (QGIS no se
        demora; sin internet no pasa nada)."""
        if getattr(self, "_aviso_iniciado", False) or not aviso_versiones.toca_consultar("qgis"):
            return
        self._aviso_iniciado = True
        import threading

        caja = {}
        actual = VERSION

        def fondo():
            try:
                caja["r"] = aviso_versiones.revisar("qgis", actual)
            except Exception:  # noqa: BLE001 -- el aviso nunca molesta
                caja["r"] = None
            caja["listo"] = True

        threading.Thread(target=fondo, daemon=True, name="geocad-aviso").start()
        reloj = QTimer(self.iface.mainWindow())
        reloj.setInterval(500)

        def mirar():
            if not caja.get("listo"):
                return
            reloj.stop()
            reloj.deleteLater()
            if caja.get("r"):
                self.mostrar_aviso(*caja["r"])

        reloj.timeout.connect(mirar)
        reloj.start()

    def _preguntar_aviso(self, texto: str, pagina: str) -> str:
        from qgis.PyQt import QtWidgets

        return aviso_versiones.preguntar(QtWidgets, self.iface.mainWindow(),
                                         "Actualizar GeoCAD Yaguareté", texto, pagina)

    def mostrar_aviso(self, publicada, carpeta) -> str:
        """El aviso con la versión bajada de GitHub; devuelve lo elegido."""
        cand = actualizar.mas_nueva(carpeta, "qgis", VERSION)
        if cand is None:
            return ""
        texto = aviso_versiones.texto_aviso("QGIS", VERSION, publicada, actualizar.cambios(cand))
        elegido = self._preguntar_aviso(texto, publicada.pagina)
        if elegido == aviso_versiones.NO_AVISAR:
            aviso_versiones.saltear(publicada.version, "QGIS")
            self._bar(f"GeoCAD Yaguareté: no se avisa más de la {publicada.version}. Se puede "
                      f"instalar igual con GeoCAD Yaguareté > Actualizar.", "info", 10)
        elif elegido == aviso_versiones.ACTUALIZAR:
            try:
                buzon.send("ingecad", {"tipo": "actualizar", "carpeta": str(carpeta)}, "qgis")
            except OSError:
                pass
            self._instalar_candidato(cand)
        else:
            self._bar(f"GeoCAD Yaguareté {publicada.version} está disponible; "
                      f"se vuelve a avisar mañana.", "info", 8)
        return elegido

    def choose_modules(self, primera_vez=False) -> None:
        from qgis.PyQt import QtWidgets
        from . import modulos_ui

        nuevo = modulos_ui.elegir(QtWidgets, self.iface.mainWindow(), PROGRAMA,
                                  primera_vez is True)
        if nuevo is None:
            return
        self.aplicar_modulos()
        self._bar("Módulos de GeoCAD Yaguareté activos: " + modulos.resumen(PROGRAMA) + ".", "ok")

    def _sync_tablas(self) -> None:
        """Pegar tabla en las composiciones, según el módulo «Tablas»."""
        quiere = modulos.activo(PROGRAMA, "tablas")
        if quiere and self.tablas is None:
            try:
                from .pegartabla import TablasComposicion
                self.tablas = TablasComposicion(self.iface)
            except Exception as exc:  # noqa: BLE001
                self.tablas = None
                self._bar(f"No se pudo iniciar Tablas: {type(exc).__name__}: {exc}", "warn", 10)
        elif not quiere and self.tablas is not None:
            self._quitar_tablas()
        self._sync_referencias()
        self._sync_pegar_lugar()
        self._sync_imagen_base()
        self._sync_capa_seleccion()
        self._sync_recuperar()

    def _sync_recuperar(self) -> None:
        """RECUPERAR (3.104.0): la orden está siempre; el disparo al encontrar un
        SHP dañado, según el módulo «RECUPERAR: SHP dañados»."""
        quiere = modulos.activo(PROGRAMA, "recuperar_shp")
        if self.recuperador is None:
            try:
                from .recuperar_qgis import RecuperadorQgis
                self.recuperador = RecuperadorQgis(self.iface, quiere)
            except Exception as exc:  # noqa: BLE001
                self.recuperador = None
                self._bar(f"No se pudo iniciar RECUPERAR: {type(exc).__name__}: {exc}", "warn", 10)
        elif quiere:
            self.recuperador.encender()
        else:
            self.recuperador.apagar()

    def recuperar_shp(self) -> None:
        if self.recuperador is None:
            self._sync_recuperar()
        if self.recuperador is not None:
            self.recuperador.elegir()

    def _sync_capa_seleccion(self) -> None:
        """Crear capa a partir de elementos seleccionados, según su módulo."""
        quiere = modulos.activo(PROGRAMA, "capa_seleccion")
        if quiere and self.capa_seleccion is None:
            try:
                from .capa_seleccion_qgis import CapaSeleccionQgis
                self.capa_seleccion = CapaSeleccionQgis(self.iface)
            except Exception as exc:  # noqa: BLE001
                self.capa_seleccion = None
                self._bar(f"No se pudo iniciar Crear capa: {type(exc).__name__}: {exc}", "warn", 10)
                return
            # recién con la herramienta propia andando; apagada, el complemento suelto no se toca
            if submodulos.retirar_viejos("capa_seleccion", Path(__file__).resolve().parent.parent):
                self._bar("Crear capa a partir de elementos seleccionados ya es parte de GeoCAD Yaguareté: se retiró "
                          "el complemento suelto (queda una copia como .anterior-<nombre>).", "ok", 10)
        elif not quiere and self.capa_seleccion is not None:
            self._quitar_capa_seleccion()

    def _quitar_capa_seleccion(self) -> None:
        if self.capa_seleccion is not None:
            try:
                self.capa_seleccion.unload()
            except Exception:  # noqa: BLE001
                pass
            self.capa_seleccion = None

    def _sync_imagen_base(self) -> None:
        """La barra de imagen base de las composiciones, según el módulo."""
        quiere = modulos.activo(PROGRAMA, "imagen_base")
        if quiere and self.imagen_base is None:
            try:
                from .imagen_base import ImagenBaseComposicion
                self.imagen_base = ImagenBaseComposicion(self.iface)
            except Exception as exc:  # noqa: BLE001
                self.imagen_base = None
                self._bar(f"No se pudo iniciar Imagen base: {type(exc).__name__}: {exc}", "warn", 10)
        elif not quiere and self.imagen_base is not None:
            self._quitar_imagen_base()

    def _quitar_imagen_base(self) -> None:
        if self.imagen_base is not None:
            try:
                self.imagen_base.unload()
            except Exception:  # noqa: BLE001
                pass
            self.imagen_base = None

    def _sync_pegar_lugar(self) -> None:
        """Edición > Pegar en el lugar (Ctrl+Alt+V) y la copia para IngeCAD, según el módulo."""
        quiere = modulos.activo(PROGRAMA, "pegar_lugar")
        if quiere and self.pegar_lugar is None:
            try:
                from .pegar_lugar_qgis import PegarLugarQgis
                self.pegar_lugar = PegarLugarQgis(self.iface)
            except Exception as exc:  # noqa: BLE001
                self.pegar_lugar = None
                self._bar(f"No se pudo iniciar Pegar en el lugar: {type(exc).__name__}: {exc}", "warn", 10)
        elif not quiere and self.pegar_lugar is not None:
            self._quitar_pegar_lugar()
            from . import pegar_lugar
            pegar_lugar.borrar_copia()

    def _quitar_pegar_lugar(self) -> None:
        if self.pegar_lugar is not None:
            try:
                self.pegar_lugar.unload()
            except Exception:  # noqa: BLE001
                pass
            self.pegar_lugar = None

    def _sync_referencias(self) -> None:
        """Shift + clic derecho al digitalizar, según el módulo «Referencias»."""
        quiere = modulos.activo(PROGRAMA, "referencias")
        if quiere and self.referencias is None:
            try:
                from .referencias_qgis import ReferenciasQgis
                self.referencias = ReferenciasQgis(self.iface)
            except Exception as exc:  # noqa: BLE001
                self.referencias = None
                self._bar(f"No se pudo iniciar Referencias: {type(exc).__name__}: {exc}", "warn", 10)
        elif not quiere and self.referencias is not None:
            self._quitar_referencias()

    def _quitar_referencias(self) -> None:
        if self.referencias is not None:
            try:
                self.referencias.unload()
            except Exception:  # noqa: BLE001
                pass
            self.referencias = None

    def _quitar_tablas(self) -> None:
        if self.tablas is not None:
            try:
                self.tablas.unload()
            except Exception:  # noqa: BLE001
                pass
            self.tablas = None

    def aplicar_modulos(self) -> None:
        self._restaurar_botones()
        if self.subs is not None:
            # Dibujo (con Bloques y Papel) y Capas se vuelven a arrancar con la
            # elección nueva; lo apagado se descarga sin dejar rastro
            self.subs.descargar()
            self._cargar_subs()
        self._sync_tablas()
        if not modulos.activo(PROGRAMA, "googleearth"):
            from . import googleearth_qgis
            googleearth_qgis.apagar()           # ventanita, servidor, atajo y enlace fuera
        self._build_menu()
        self._sync_toolbar()
        self._aplicar_botones()
        if not self._puente():
            self._liberar_capas()
            buzon.clear_heartbeat("qgis")

    def _liberar_capas(self) -> None:
        for layer_id in list(self.readonly_by_us):
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is not None:
                layer.setReadOnly(False)
        self.readonly_by_us.clear()

    def unload(self) -> None:
        color_barra.quitar(self.iface.mainWindow().menuBar())
        self._restaurar_botones()
        self._quitar_tablas()
        self._quitar_referencias()
        self._quitar_pegar_lugar()
        self._quitar_imagen_base()
        self._quitar_capa_seleccion()
        if self.recuperador is not None:
            self.recuperador.unload()
            self.recuperador = None
        from . import googleearth_qgis
        googleearth_qgis.apagar()
        if self.subs is not None:
            self.subs.descargar()
            self.subs = None
        if self.espacios is not None:       # después: descargar los módulos rearma el menú
            self.espacios.unload()
            self.espacios = None
        if self.timer is not None:
            self.timer.stop()
            self.timer = None
        self._liberar_capas()
        if self.toolbar is not None:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
            self.toolbar = None
        if self.menu is not None:
            self.iface.mainWindow().menuBar().removeAction(self.menu.menuAction())
            self.menu.deleteLater()
            self.menu = None
        buzon.clear_heartbeat("qgis")

    def _add_action(self, key, text, slot, icon=None):
        action = QAction(icon, text, self.iface.mainWindow()) if icon else \
            QAction(text, self.iface.mainWindow())
        action.triggered.connect(slot)
        # bancos (3.65.0); «Enviar a IngeCAD» es el mismo botón de la barra GeoCAD
        action.setProperty("geocad_id", "puente:send" if key == "send" else "geocad:" + key)
        self._icono_banco(action)
        self.menu.addAction(action)
        self.actions[key] = action
        return action

    @staticmethod
    def _icono_banco(action) -> None:
        """Sin dibujo: en una barra, un ícono con letras; el menú sigue sin ícono."""
        if action.icon().isNull():
            from qgis.PyQt import QtCore, QtGui
            action.setIcon(botones.icono_letras(QtGui, QtCore, action.property("geocad_id")))
            action.setIconVisibleInMenu(False)

    def _sync_toolbar(self) -> None:
        """Botones sólo si la configuración común lo pide: el menú está siempre."""
        want = bool(config.get("mostrar_botones")) and self._puente() and "send" in self.actions
        if want and self.toolbar is None:
            self.toolbar = self.iface.addToolBar("GeoCAD Yaguareté")
            self.toolbar.setObjectName("GeoCADToolbar")
            self.actions["send"].setProperty("geocad_id", "puente:send")
            self.toolbar.addAction(self.actions["send"])
            self._aplicar_botones()
        elif not want and self.toolbar is not None:
            self._restaurar_botones()
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
            self.toolbar = None
            self._aplicar_botones()

    # Administrar botones (3.38.0): categorías propias, cada una una barra
    def _fabricas(self) -> list:
        """[(título, barra)] de las barras de GeoCAD que hay a la vista."""
        buscar = getattr(self.iface.mainWindow(), "findChild", None)
        if buscar is None:
            return []
        from qgis.PyQt.QtWidgets import QToolBar
        salida = []
        for objeto in BARRAS_GEOCAD:
            bar = buscar(QToolBar, objeto)
            if bar is not None:
                salida.append((bar.windowTitle(), bar))
        return salida

    @staticmethod
    def _id_boton(accion):
        try:
            return accion.property("geocad_id") or None
        except RuntimeError:
            return None

    def _bancos(self) -> list:
        """[(botones.BANCO + tema, [acciones])]: todo lo de GeoCAD (submenús de
        Dibujo CAD y Capas CAD, listas de las barras y menú GeoCAD) en los bancos
        Configuración, Edición y Dibujo (3.65.0; antes, 3.60.7, uno por submenú)."""
        acciones = []
        if self.subs is not None:
            for _titulo, lista in self.subs.menus():
                acciones += lista
        for _n, fila in botones_barras.elementos(self._fabricas(), self._id_boton,
                                                 self.iface.mainWindow()):
            acciones += [a for _b, a in fila]
        acciones += list((getattr(self, "actions", None) or {}).values())
        return botones.bancos(PROGRAMA, acciones, self._id_boton)

    def _nueva_barra(self, nombre):
        bar = self.iface.addToolBar(nombre)
        bar.setObjectName(botones.objeto_barra(nombre))
        return bar

    def _aplicar_botones(self, mostrar=False) -> None:
        """Las barras que el usuario escondió siguen escondidas, salvo ``mostrar``."""
        try:
            fab = self._fabricas()
            if not fab:
                return
            botones_barras.aplicar(self.iface.mainWindow(), fab, self._id_boton,
                                   self._distribucion,
                                   self._nueva_barra, mostrar=mostrar, bancos=self._bancos())
            self._aplicar_espacios()        # las categorías pudieron cambiar
        except Exception as exc:  # noqa: BLE001 - las barras quedan como de fábrica
            self._bar(f"Administrar botones: {type(exc).__name__}: {exc}", "warn")

    def _restaurar_botones(self) -> None:
        try:
            botones_barras.restaurar(self.iface.mainWindow())
        except Exception:  # noqa: BLE001
            pass

    def administrar_botones(self) -> None:
        from qgis.PyQt import QtWidgets
        from . import botones_ui

        # los botones de la foto de fábrica, sin tocar las barras: mirar no
        # prende nada (Fernando, 25/10/2026); con Cancelar todo queda como estaba
        win = self.iface.mainWindow()
        elems = botones_barras.elementos(self._fabricas(), self._id_boton, win,
                                         bancos=self._bancos())
        fabrica = [(n, [b for b, _a in fila]) for n, fila in elems]
        if not any(fila for _n, fila in fabrica):
            self._bar("No hay barras de GeoCAD: prendé Dibujo, Capas o Puente en Módulos.", "warn")
            return
        etiquetas, iconos = {}, {}
        for _n, fila in elems:
            for b, a in fila:
                etiquetas[b] = a.text().split(" — ")[0].replace("&", "")
                iconos[b] = a.icon()
        extra = ("Espacio de cada herramienta...", self.espacios.elegir) if self.espacios is not None else None
        if botones_ui.administrar(QtWidgets, win, PROGRAMA, fabrica, etiquetas, iconos,
                                  escondidas=botones_barras.escondidas(win), extra=extra):
            self._aplicar_botones(mostrar=True)
            self._bar("Botones de GeoCAD: categorías guardadas.", "ok")

    # íconos
    def _ingecad_icon(self) -> QIcon:
        path = buzon.icon_path("ingecad")
        if path.exists():
            return QIcon(str(path))
        pix = QPixmap(64, 64)               # genérico hasta que IngeCAD publique el suyo
        pix.fill(QColor(0, 0, 0, 0))
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#2b5797"))
        p.setPen(QColor("#2b5797"))
        p.drawRoundedRect(4, 4, 56, 56, 10, 10)
        p.setPen(QColor("white"))
        font = QFont()
        font.setBold(True)
        font.setPixelSize(20)
        p.setFont(font)
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "CAD")
        p.end()
        return QIcon(pix)

    def _export_icon(self) -> None:
        """El ícono de QGIS, para el menú "QGIS" de IngeCAD."""
        try:
            icon = QIcon(QgsApplication.appIconPath())
            if icon.isNull():
                return
            path = buzon.icon_path("qgis")
            path.parent.mkdir(parents=True, exist_ok=True)
            icon.pixmap(64, 64).save(str(path), "PNG")
        except Exception:
            pass

    def _bar(self, text: str, level: str = "info", seconds: int = 6) -> None:
        self.iface.messageBar().pushMessage("IngeCAD", text, level=_MSG[level], duration=seconds)

    # temporizador
    def _tick(self) -> None:
        if self.menu is None:
            return          # ya descargado: un latido tardío no vuelve a armar las barras (3.60.5)
        self.ticks += 1
        try:
            if not self._puente():
                # sin el módulo Puente sólo se atiende el aviso de actualización
                for msg in buzon.receive("qgis"):
                    if msg.get("tipo") == "actualizar":
                        self._handle(msg)
                return
            if self.ticks % 4 == 0:
                buzon.heartbeat("qgis", {"version": VERSION})
                self._sync_toolbar()
                if buzon.icon_path("ingecad").exists() and self.ticks % 20 == 0 \
                        and "send" in self.actions:
                    self.actions["send"].setIcon(self._ingecad_icon())
            messages = buzon.receive("qgis")
            for msg in messages:
                self._handle(msg)
            if messages or self.ticks % 2 == 0:
                self._sync_locks()
        except Exception as exc:                    # el puente nunca tumba QGIS
            if self.ticks % 30 == 0:
                self._bar(f"{type(exc).__name__}: {exc}", "warn")

    def _project_layers(self):
        for layer in QgsProject.instance().mapLayers().values():
            src = layer_source(layer)
            if src is not None:
                yield layer, src

    def _sync_locks(self) -> None:
        block = bool(config.get("bloquear_en_qgis"))
        for layer, src in self._project_layers():
            lock = locked(*src) if block else None
            lid = layer.id()
            if lock is not None:
                if layer.readOnly() or lid in self.readonly_by_us:
                    continue
                if layer.isEditable():
                    if lid not in self.warned_editing:
                        self.warned_editing.add(lid)
                        self._bar(f"«{layer.name()}» está tomada por IngeCAD y usted la está "
                                  "editando en QGIS: guarde o descarte esos cambios.", "warn", 12)
                    continue
                layer.setReadOnly(True)
                self.readonly_by_us.add(lid)
            elif lid in self.readonly_by_us:
                layer.setReadOnly(False)
                self.readonly_by_us.discard(lid)
                self.warned_editing.discard(lid)

    def ask_destination(self, msg: dict):
        """«abierto», «nuevo» o None (cancelado): dónde van las capas que
        manda IngeCAD (se pregunta cada vez, pedido de Fernando)."""
        box = QMessageBox(self.iface.mainWindow())
        box.setWindowTitle("Desde IngeCAD")
        box.setText(f"IngeCAD manda {desde_ingecad.resumen(msg)} como capas temporales.\n\n"
                    "¿Dónde las agrego?")
        abierto = box.addButton("Al proyecto abierto", QMessageBox.ButtonRole.AcceptRole)
        nuevo = box.addButton("A un proyecto nuevo", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(abierto)
        box.exec()
        elegido = box.clickedButton()
        if elegido is abierto:
            return desde_ingecad.DESTINO_ABIERTO
        if elegido is nuevo:
            return desde_ingecad.DESTINO_NUEVO
        return None

    def receive_new_layers(self, msg: dict) -> None:
        """ENVIARQGIS de IngeCAD: capas temporales nuevas (3.20.0)."""
        if not desde_ingecad.capas_del_mensaje(msg):
            return
        destino = self.ask_destination(msg)
        if destino is None:
            self._bar("No se agregaron las capas que mandó IngeCAD.", "info")
            return
        try:
            hecho = desde_ingecad.cargar(self.iface, msg, destino)
        except Exception as exc:
            self._bar(f"No se pudieron armar las capas de IngeCAD: {exc}", "error", 15)
            return
        if hecho is None:
            self._bar("Proyecto nuevo cancelado: no se agregaron las capas de IngeCAD.", "info")
            return
        grupo, capas, malos = hecho
        texto = (f"Desde IngeCAD: {desde_ingecad.resumen(msg)} en «{grupo}». "
                 "Son capas temporales: para conservarlas, botón derecho > Hacer permanente.")
        if malos:
            texto += f" {malos} objeto(s) no se pudieron leer."
        self._bar(texto, "ok", 12)

    def _handle(self, msg: dict) -> None:
        if msg.get("tipo") == "actualizar":
            # IngeCAD se actualizó: si en su carpeta hay algo nuevo para QGIS, se ofrece
            carpeta = msg.get("carpeta") or config.get("carpeta_actualizaciones")
            QTimer.singleShot(0, lambda: self.update_bridge(carpeta, avisar_ingecad=False,
                                                            silencioso=True))
            return
        if msg.get("tipo") == "imagen_google_earth":
            from . import googleearth_qgis
            texto = googleearth_qgis.recibir(self.iface, msg)
            if texto:
                QTimer.singleShot(0, lambda: self._bar(texto, "ok", 10))
            return
        if msg.get("tipo") == desde_ingecad.TIPO_MENSAJE:
            QTimer.singleShot(0, lambda m=msg: self.receive_new_layers(m))
            return
        if msg.get("tipo") != "guardado":
            return
        names, selected = [], 0
        for ref in msg.get("capas", []):
            for layer, src in self._project_layers():
                if _same(ref, src):
                    if self._reload(layer):
                        names.append(layer.name())
                        if ref.get("fids"):
                            layer.selectByIds([int(f) for f in ref["fids"]])
                            selected += len(ref["fids"])
        if names:
            self._bar("IngeCAD guardó: " + ", ".join(names)
                      + (f" ({selected} objeto(s) devueltos, quedan seleccionados)" if selected else ""),
                      "ok")

    def _reload(self, layer) -> bool:
        if not config.get("recargar_qgis"):
            return False
        if layer.isEditable():
            self._bar(f"«{layer.name()}» no se recargó porque está en edición en QGIS.", "warn")
            return False
        layer.dataProvider().reloadData()
        layer.reload()
        layer.triggerRepaint()
        return True

    def reload_all(self) -> None:
        n = 0
        for layer, _src in self._project_layers():
            if not layer.isEditable():
                layer.dataProvider().reloadData()
                layer.triggerRepaint()
                n += 1
        self._bar(f"{n} capa(s) recargadas.", "ok")

    # enviar
    def _visible_layers(self):
        layers = QgsProject.instance().layerTreeRoot().checkedLayers()
        return [lyr for lyr in layers if isinstance(lyr, QgsVectorLayer)]

    def send_default(self) -> None:
        """«Enviar a IngeCAD» (3.50.1): la ventana pide lo seleccionado o la
        capa activa entera y la altura de los textos."""
        opts = self._options()
        if opts is None:
            return
        full = {"capas_colores": True, "rotulos": "todos", "altura": opts["altura"]}
        if opts["modo"] == "capa":
            layer = self.iface.activeLayer()
            if not isinstance(layer, QgsVectorLayer):
                self._bar("Elija una capa vectorial (GeoPackage o shapefile).", "warn")
                return
            self.send([layer], "completa", full)
            return
        layers = self._selected_layers()
        if not layers:
            self._bar("No hay objetos seleccionados. Seleccione en el mapa o elija "
                      "«La capa activa entera».", "warn", 8)
            return
        self.send(layers, "seleccion", full)

    def _selected_layers(self):
        return [lyr for lyr in QgsProject.instance().mapLayers().values()
                if isinstance(lyr, QgsVectorLayer) and lyr.selectedFeatureCount() > 0]

    def _options(self):
        from . import envio_ui

        try:
            return envio_ui.ask(self.iface.mainWindow())
        except Exception:                          # sin ventana: lo elegido la última vez
            return envio_ui.from_config()

    def _extent_in(self, layer):
        extent = self.iface.mapCanvas().extent()
        try:
            xform = QgsCoordinateTransform(QgsProject.instance().crs(), layer.crs(),
                                           QgsProject.instance())
            extent = xform.transformBoundingBox(extent)
        except Exception:
            pass
        return [extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum()]

    def send(self, layers, mode: str = "completa", opts=None) -> None:
        """``mode``: "seleccion" (sólo los objetos seleccionados), "pantalla"
        (lo que toca el encuadre actual) o "completa". ``opts``: las opciones
        de la ventana «Enviar a IngeCAD» (None = las guardadas)."""
        mw = self.iface.mainWindow()
        opts = opts or self._options_saved(mode)
        extra = self._send_context(opts, layers, mode)
        refs, skipped, notes, first, count = [], [], [], None, 0
        gpkg_sin_sqlite, juntadas = [], []
        sin_gpkg = buzon.is_alive("ingecad") and not buzon.puede("ingecad", "gpkg")
        home = Path.home().resolve()
        for layer in layers:
            if not layer.isSpatial():
                continue
            src = layer_source(layer)
            if src is None:
                skipped.append(f"{layer.name()} (no es GeoPackage ni shapefile)")
                continue
            if sin_gpkg and src[0] == "gpkg":
                gpkg_sin_sqlite.append(layer.name())
                continue
            if layer.isEditable():
                if layer.isModified():
                    answer = QMessageBox.question(
                        mw, "IngeCAD",
                        f"«{layer.name()}» tiene cambios sin guardar en QGIS.\n"
                        "¿Guardarlos antes de mandarla a IngeCAD?",
                        _YES | _NO | _CANCEL)
                    if answer == _CANCEL:
                        return
                    if answer == _NO:
                        skipped.append(f"{layer.name()} (cambios sin guardar en QGIS)")
                        continue
                if not layer.commitChanges():
                    skipped.append(f"{layer.name()} (QGIS no pudo guardarla)")
                    continue
            previa = next((r for r in refs if _same(r, src)), None)
            if previa is not None:
                if mode == "seleccion":                # copias del mismo archivo: una sola conexión
                    nuevos = sorted(set(int(i) for i in layer.selectedFeatureIds())
                                    - set(previa["fids"]))
                    if nuevos:
                        previa["fids"] = sorted(previa["fids"] + nuevos)
                        count += len(nuevos)
                        _juntar_estilo(previa, self._presentacion(layer, {"fids": nuevos},
                                                                  opts, extra))
                        juntadas.append(layer.name())
                continue
            ref = buzon.layer_ref(*src)
            if mode == "seleccion":
                ids = sorted(int(i) for i in layer.selectedFeatureIds())
                if not ids:
                    continue
                ref["fids"] = ids
                count += len(ids)
            elif mode == "pantalla":
                ref["bbox"] = self._extent_in(layer)
            pres = self._presentacion(layer, ref, opts, extra)
            if pres:
                ref["estilo"] = pres
            if home not in Path(src[1]).parents:
                notes.append(layer.name())
            refs.append(ref)
            first = first or layer
        if not refs:
            if gpkg_sin_sqlite:
                skipped.append("IngeCAD no puede abrir GeoPackage en esta computadora (falta "
                               "sqlite3; vea DIAGNOSTICOGEOCAD en IngeCAD): "
                               + ", ".join(gpkg_sin_sqlite))
            self._bar("Nada para enviar. " + "; ".join(skipped), "warn", 10)
            return
        msg = {"tipo": "conectar", "capas": refs, "crs": first.crs().authid(),
               "extension": self._extent_in(first)}
        buzon.send("ingecad", msg, "qgis")
        what = {"seleccion": f"{count} objeto(s) seleccionados de {len(refs)} capa(s)",
                "pantalla": f"lo que está en pantalla de {len(refs)} capa(s)"}.get(
                    mode, f"{len(refs)} capa(s) completas")
        text = f"Enviado a IngeCAD: {what}."
        if juntadas:
            text += " Juntado con otra capa del mismo archivo: " + ", ".join(juntadas) + "."
        if skipped:
            text += " No se enviaron: " + "; ".join(skipped)
        notes = notes if os.name != "nt" else []      # Flatpak: carpetas fuera de la personal
        if notes:
            text += (" Fuera de la carpeta personal: " + ", ".join(notes) + " (si IngeCAD no "
                     "la abre: flatpak override --user --filesystem=/media org.ingecad.IngeCAD).")
        if gpkg_sin_sqlite:
            text += (" IngeCAD no puede abrir GeoPackage en esta computadora (falta sqlite3; "
                     "vea DIAGNOSTICOGEOCAD en IngeCAD): no se enviaron "
                     + ", ".join(gpkg_sin_sqlite) + ". Use Shapefile.")
        other = buzon.version_of("ingecad") if buzon.is_alive("ingecad") else VERSION
        if other != VERSION:
            text += (f" IngeCAD tiene GeoCAD Yaguareté {other or 'anterior a 3.1.1'} y QGIS {VERSION}: "
                     "actualícelo (ACTUALIZARGEOCAD en IngeCAD) o pueden no llegar rótulos, "
                     "colores ni símbolos.")
        mismatch = other != VERSION
        self._bar(text, "warn" if (skipped or notes or mismatch or gpkg_sin_sqlite) else "ok",
                  15 if mismatch else 12)
        if not buzon.is_alive("ingecad"):
            self.launch_ingecad()

    def _options_saved(self, mode: str) -> dict:
        try:
            from . import envio_ui

            altura = envio_ui.from_config()["altura"]
        except Exception:
            altura = 0
        return {"modo": mode, "capas_colores": True, "rotulos": "todos", "altura": altura}

    def _send_zone(self, layers, mode):
        """La zona que se manda, en coordenadas del mapa (xmin, ymin, xmax, ymax)."""
        canvas = self.iface.mapCanvas()
        if mode == "pantalla":
            e = canvas.extent()
            return [e.xMinimum(), e.yMinimum(), e.xMaximum(), e.yMaximum()]
        zone = None
        for layer in layers:
            box = layer.boundingBoxOfSelected() if mode == "seleccion" else layer.extent()
            if box is None or box.isNull():
                continue
            try:
                xform = QgsCoordinateTransform(layer.crs(), QgsProject.instance().crs(),
                                               QgsProject.instance())
                box = xform.transformBoundingBox(box)
            except Exception:
                pass
            b = [box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum()]
            zone = b if zone is None else [min(zone[0], b[0]), min(zone[1], b[1]),
                                           max(zone[2], b[2]), max(zone[3], b[3])]
        return zone

    def _send_context(self, opts, layers=(), mode: str = "seleccion") -> dict:
        """Lo que se calcula una vez por envío: las etiquetas que QGIS muestra.
        3.50.0: sin parcelas (IngeCAD achica los rótulos como ROTULOSIG)."""
        extra = {"shown": None, "parcels": None, "screen": False}
        rot = opts.get("rotulos")
        try:
            from . import presentacion

            canvas = self.iface.mapCanvas()
            if rot == "visibles_zona":
                zone = self._send_zone(layers, mode)
                shown = None
                if zone is not None:
                    self._bar("Calculando las etiquetas que QGIS muestra en toda la zona...",
                              "info", 3)
                    QgsApplication.processEvents()
                    shown = presentacion.visible_labels_zone(
                        canvas.mapSettings(), zone, opts.get("escala") or 0)
                if shown is None:                 # zona enorme: lo de fuera va siempre
                    self._bar("La zona es demasiado grande para calcular sus etiquetas: "
                              "fuera de la pantalla van todas.", "warn", 10)
                    rot = "visibles_resto"
                else:
                    extra["shown"] = shown
            if rot in ("visibles", "visibles_resto"):
                extra["shown"] = presentacion.visible_labels(canvas, canvas.mapSettings()) or {}
                extra["screen"] = rot == "visibles_resto"
        except Exception:
            pass
        return extra

    def _presentacion(self, layer, ref, opts=None, extra=None) -> dict:
        """Capas, colores, símbolos y rótulos de la capa para IngeCAD, según
        las opciones del envío (vacío si algo falla: el envío sigue igual)."""
        opts = opts or self._options_saved("completa")
        extra = extra or {}
        style = opts.get("capas_colores")
        labels = opts.get("rotulos", "ninguno") != "ninguno"
        if not (style or labels):
            return {}
        try:
            from . import presentacion

            canvas = self.iface.mapCanvas()
            scale = opts.get("escala") or canvas.scale()
            shown = extra.get("shown")
            return presentacion.of_layer(
                layer, canvas.mapSettings(), scale, fids=ref.get("fids"), bbox=ref.get("bbox"),
                with_style=style, with_labels=labels, with_symbols=False,
                shown=None if shown is None else shown.get(layer.id(), set()),
                screen=self._extent_in(layer) if extra.get("screen") else None, sig=True,
                altura=opts.get("altura") or 0)
        except Exception as exc:                  # nunca frena el envío
            self._bar(f"«{layer.name()}» va sin capas, colores ni rótulos: {exc}", "warn", 8)
            return {}

    # abrir IngeCAD
    def launch_ingecad(self) -> None:
        from . import abrir_ingecad as A

        ruta = str(config.load().get("ingecad_windows") or "") if os.name == "nt" else ""
        for cmd in A.comandos(ruta_elegida=ruta):
            try:
                self._launch = subprocess.Popen(cmd, **A.popen_kwargs())
            except OSError:
                continue
            self._bar("Abriendo IngeCAD... el pedido se carga solo al abrirse.")
            QTimer.singleShot(5000, self._check_launch)
            return
        self._launch_failed()

    def _check_launch(self) -> None:
        p = self._launch
        if p is not None and p.poll() not in (None, 0) and not buzon.is_alive("ingecad"):
            self._launch_failed()

    def _launch_failed(self) -> None:
        from . import abrir_ingecad as A

        QMessageBox.information(self.iface.mainWindow(), "IngeCAD", A.ayuda_si_falla())

    # configuración y estado
    def open_config(self) -> None:
        from .opciones import open_dialog

        open_dialog(self.iface.mainWindow(), "QGIS")
        self._sync_toolbar()

    def show_status(self) -> None:
        lines = [f"GeoCAD Yaguareté {VERSION} para QGIS. Módulos: {modulos.resumen(PROGRAMA)}",
                 f"Carpeta común: {buzon.base_dir()}"]
        try:
            buzon.base_dir().mkdir(parents=True, exist_ok=True)
            probe = buzon.base_dir() / ".prueba"
            probe.write_text("ok")
            probe.unlink()
            lines.append("  se puede escribir: sí")
        except OSError as exc:
            lines.append(f"  se puede escribir: NO ({exc})")
        state = "abierto" if buzon.is_alive("ingecad") else "cerrado (o sin el plugin activo)"
        lines.append(f"IngeCAD: {state}")
        pend = list(buzon.inbox("ingecad").glob("*.json")) if buzon.inbox("ingecad").is_dir() else []
        if pend:
            lines.append(f"  {len(pend)} pedido(s) esperando a que IngeCAD los lea")
        taken = [layer.name() for layer, src in self._project_layers() if locked(*src)]
        lines.append("Capas tomadas por IngeCAD: " + (", ".join(taken) or "ninguna"))
        values = config.load()
        lines.append("")
        lines.append("Configuración común:")
        for s in config.SETTINGS:
            lines.append(f"  {s.label}: {config.display(s.key, values[s.key])}")
        QMessageBox.information(self.iface.mainWindow(), "Estado del puente", "\n".join(lines))

    # actualizar desde la carpeta del proyecto
    def _pedir_carpeta(self, actual: str):
        from qgis.PyQt.QtWidgets import QFileDialog

        carpeta = QFileDialog.getExistingDirectory(
            self.iface.mainWindow(), "Carpeta de donde se actualiza GeoCAD Yaguareté (la del proyecto)",
            actual or str(Path.home()))
        return carpeta or None

    def _reinstalar(self) -> None:
        try:
            import qgis.utils
            qgis.utils.reloadPlugin(Path(__file__).resolve().parent.name)
        except Exception as exc:
            QMessageBox.information(self.iface.mainWindow(), "GeoCAD Yaguareté",
                                    f"La versión nueva quedó instalada, pero no se pudo recargar "
                                    f"({exc}). Reinicie QGIS.")

    def update_bridge(self, carpeta=None, avisar_ingecad: bool = True,
                      silencioso: bool = False) -> bool:
        """Busca la versión más nueva en la carpeta de actualizaciones, la
        instala y recarga el complemento; además le avisa a IngeCAD."""
        if carpeta is False:            # triggered(bool) del menú
            carpeta = None
        mw = self.iface.mainWindow()
        if not carpeta:
            carpeta = config.get("carpeta_actualizaciones")
        if not carpeta or not Path(carpeta).is_dir():
            if silencioso:
                return False
            elegida = self._pedir_carpeta(carpeta)
            if not elegida:
                self._bar("Actualizar GeoCAD Yaguareté: cancelado (falta la carpeta).", "warn")
                return False
            config.save({"carpeta_actualizaciones": elegida}, "QGIS")
            carpeta = elegida
        if avisar_ingecad:
            try:
                buzon.send("ingecad", {"tipo": "actualizar", "carpeta": carpeta}, "qgis")
            except OSError:
                pass
        cand = actualizar.mas_nueva(carpeta, "qgis", VERSION)
        if cand is None:
            if not silencioso:
                aviso = (" IngeCAD revisa la misma carpeta al recibir el aviso."
                         if avisar_ingecad else "")
                self._bar(f"GeoCAD Yaguareté para QGIS ya está en la última versión ({VERSION})."
                          + aviso, "info")
            return False
        texto = (f"Hay una versión nueva de GeoCAD Yaguareté para QGIS:\n\n"
                 f"    instalada: {VERSION}\n    nueva:     {cand.version}\n"
                 f"    archivo:   {cand.nombre}\n")
        detalle = actualizar.cambios(cand)
        if detalle:
            texto += "\n" + detalle + "\n"
        texto += "\n¿Instalarla ahora?"
        if QMessageBox.question(mw, "Actualizar GeoCAD Yaguareté", texto,
                                _YES | _NO) != _YES:
            return False
        return self._instalar_candidato(cand)

    def _instalar_candidato(self, cand) -> bool:
        aqui = Path(__file__).resolve().parent
        try:
            actualizar.instalar_zip(actualizar.extraer(cand), aqui.parent, aqui.name)
        except Exception as exc:
            QMessageBox.information(self.iface.mainWindow(), "GeoCAD Yaguareté",
                                    f"No se instaló: {exc}")
            return False
        self._bar(f"GeoCAD Yaguareté {cand.version} instalado; recargando el complemento...", "ok")
        QTimer.singleShot(0, self._reinstalar)
        return True

    def open_manual(self, clave: str = "qgis") -> None:
        """Abre en el navegador el capítulo del manual (3.76.0)."""
        from qgis.PyQt.QtCore import QUrl
        from qgis.PyQt.QtGui import QDesktopServices

        url, abierto = nombre.abrir_manual(clave, lambda u: QDesktopServices.openUrl(QUrl(u)))
        if abierto:
            self._bar(f"Manual de usuario: {url}", "ok", 6)
        else:
            self._bar(f"No se pudo abrir el navegador. El manual está en {url}", "warn", 15)

    def about(self) -> None:
        from qgis.PyQt import QtWidgets

        nombre.mostrar_acerca(QtWidgets, self.iface.mainWindow(), PROGRAMA, VERSION,
                              modulos.resumen(PROGRAMA))
