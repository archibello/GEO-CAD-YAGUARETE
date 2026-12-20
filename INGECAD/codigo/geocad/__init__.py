# SPDX-License-Identifier: GPL-3.0-or-later
"""GeoCAD para IngeCAD: GIS to CAD y CAD to GIS, en ida y vuelta con QGIS.

Un solo plugin con un solo menú («GeoCAD»). Adentro, módulos que se eligen
al instalar y se cambian en GeoCAD > Módulos... (ver modulos.py):

    Puente     conectar capas GPKG/SHP que manda QGIS y devolverlas con
               respaldo, validación y control de conflictos
    Datos      tabla de atributos, consultas, temático, rótulos, formulario
    Botón derecho = Enter / Ángulos relativos   (dibujo.py)
    Empalme (empalme.py) / Chaflán (chaflan.py) / Partir en punto (partir.py)
    Rumbos (rumbos.py): RUMBOS (RB, GMS, POLIGONAL), poligonal distancia<ángulo, como en QGIS
    Igualar propiedades (igualar.py): MATCHPROP con el origen resaltado
    Ajustar imagen (georref.py): GEORREF / RUBBERSHEET con puntos de control
    Imágenes geo (imagengeo.py): INSERTARGEO en su lugar, EXPORTARGEO copia geo
    Pegar imagen (pegarimagen.py): Ctrl+V o PEGARIMAGEN, la captura del portapapeles en dos clics
    Soltar imagen (soltar_imagen.py): una imagen arrastrada desde el explorador, esquina, ancho y giro
    Aspecto de imagen (aspecto.py): ASPECTOIMAGEN, fondo transparente, líneas y opacidad
    Limpiar plano (limpiar_plano.py, limpieza.py): LIMPIARPLANO, manchas fuera y textos legibles
    Intercambio (intercambio.py, kml.py): SISTEMAGEO, REPROYECTAR, IMPORTARSHP, EXPORTARSHP,
    EXPORTARKML, IMPORTARKML
    Google Earth (googleearth_cmd.py, googleearth_enviar.py y googleearth*.py del núcleo):
    ABRIRGE (Enviar a Google Earth), CAPTURARGE (Traer imagen, Ctrl+Alt+G),
    CONFIGURARGE; captura georreferenciada y mosaico

Un módulo apagado no deja rastro: ni menú, ni barra, ni comandos, ni
cambios en el comportamiento de IngeCAD. El menú se rearma solo al
cambiar la elección (sin reiniciar).
"""
from __future__ import annotations

from pathlib import Path

from . import sqlite_win

sqlite_win.asegurar()     # Windows: IngeCAD empaquetado no trae sqlite3 (GeoPackage)

from core.plugins import SEPARATOR, MenuItem, PluginSpec, Submenu, ToolbarItem

from . import actualizacion, buzon, categorias, config, dibujo, modulos, nombre, ventanas
from . import agarres_ingecad, aspecto, limpiar_plano, color_menu, barra, bloques, capas, colores_dwg, controldwg, googleearth_cmd, intercambio, legibles, marco_imagen, pegarimagen, soltar_imagen, recorte_imagen, redibujo_imagenes, pegartabla, cotas, editor_texto, filtro, georref, guias_ingecad, igualar, imagengeo, impresion, orden, papel, grilla_hoja, pegar_lugar_ingecad, propiedades, seleccion, teclado_ingecad, texto, tipografias, uniones
from .chaflan import ChaflanTool
from .empalme import EmpalmeTool
from .estirar import EstirarTool
from .texto import TextoTool
from .partir import PartirTool
from .rumbos import RumbosTool
from .unir_poligonos import UnirTool
from . import sombreado
from .sombreado_herramienta import GeoHatchTool, GeoTrimTool
from .pegartabla import PegarTablaTool
from .herramientas_datos import DATA_TOOLS
from .tools import TOOL_CLASSES

PLUGIN_ID = "geocad"
PROGRAMA = "ingecad"
VERSION = "3.104.4"
ICONS = Path(__file__).parent / "iconos"


def _icon(name: str):
    path = ICONS / f"{name}.png"
    return path if path.exists() else None


def _qgis_icon():
    """El ícono de QGIS (lo publica el complemento de QGIS al abrirse) o una flecha."""
    path = buzon.icon_path("qgis")
    return path if path.exists() else _icon("devolver")


def _qgis_table_icon():
    """El ícono de Pegar tabla (3.24.1): una tablita que viene de QGIS. Lleva
    el ícono de QGIS que publica su complemento al abrirse; sin él, el dibujo
    de reserva."""
    base = _icon("pegar_qgis")
    logo = buzon.icon_path("qgis")
    if base is None or not logo.exists():
        return base
    destino = logo.parent / "pegar_qgis.png"
    try:
        if destino.exists() and destino.stat().st_mtime >= max(logo.stat().st_mtime,
                                                                base.stat().st_mtime):
            return destino
        from PIL import Image

        im = Image.open(base).convert("RGBA")
        im.paste((0, 0, 0, 0), (0, 0, 16, 14))
        im.alpha_composite(Image.open(logo).convert("RGBA").resize((14, 14), Image.LANCZOS), (0, 0))
        im.save(destino)
        return destino
    except Exception:  # noqa: BLE001 -- sin PIL o sin permiso: el dibujo de reserva
        return base


def _options_page(dialog, window):
    """Pestaña en Herramientas > Opciones: la misma configuración común."""
    from .opciones import SharedOptionsPage

    return SharedOptionsPage(dialog, window)


def _document_open(ctx, document):
    """Al crear o abrir un dibujo: el puente con QGIS empieza a escuchar
    (si el módulo está activo)."""
    from . import puente

    dibujo.instalar()
    seleccion.instalar()
    propiedades.instalar()
    editor_texto.instalar()
    tipografias.instalar()
    controldwg.instalar()
    colores_dwg.instalar()
    papel.instalar()
    grilla_hoja.instalar()
    impresion.instalar()
    cotas.instalar()
    texto.instalar()
    bloques.instalar_referencias()
    marco_imagen.instalar()
    recorte_imagen.instalar()
    redibujo_imagenes.instalar()
    orden.instalar()
    uniones.instalar()
    sombreado.instalar()
    guias_ingecad.instalar()
    barra.instalar()
    capas.instalar()
    legibles.instalar()
    seleccion.aplicar_autocompletar(ctx.host)
    papel.preparar_combo(ctx.host)
    papel.enganchar_ventanas(ctx.host)
    grilla_hoja.preparar_boton(ctx.host)
    teclado_ingecad.aplicar(ctx.host)
    pegar_lugar_ingecad.aplicar(ctx.host)
    color_menu.aplicar(ctx.host)
    agarres_ingecad.aplicar(ctx.host)
    soltar_imagen.aplicar(ctx.host)
    if modulos.activo(PROGRAMA, "puente"):
        puente.ensure_started(ctx.host)
    actualizacion.iniciar_aviso(ctx.host, getattr(ctx, "echo", print))   # 3.95.0
    if not modulos.elegido(PROGRAMA) or modulos.nuevos(PROGRAMA):
        # instalado desde la Consola: la primera vez que se abre, se eligen los módulos
        try:
            from PySide6.QtCore import QTimer
            from . import ventanas
            QTimer.singleShot(0, lambda: ventanas.primera_eleccion(
                ctx.host, getattr(ctx, "echo", print)))
        except ImportError:
            pass


# -- comandos de GeoCAD (siempre presentes) --------------------------------------------
def cmd_modulos(ctx, *args) -> None:
    """GEOCADMODULES: elegir los módulos (ventana; sin ventana, por texto)."""
    from . import ventanas

    ventanas.elegir_modulos(ctx.host, ctx.echo)


def cmd_acerca(ctx, *args) -> None:
    """GEOCADABOUT: «Acerca de...»: versión, módulos activos, autor, licencia y enlaces."""
    resumen = modulos.resumen(PROGRAMA)
    for linea in nombre.texto_acerca(PROGRAMA, VERSION, resumen).split("\n"):
        ctx.echo(linea)
    ctx.echo("Configuración común: " + str(config.config_path()))
    QtWidgets = ventanas._qtwidgets()
    window = getattr(ctx, "host", None)
    if QtWidgets is not None and window is not None:
        nombre.mostrar_acerca(QtWidgets, window, PROGRAMA, VERSION, resumen)


def _abrir_url(url: str) -> bool:
    try:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
    except Exception:  # noqa: BLE001 -- sin Qt: webbrowser
        return False
    return QDesktopServices.openUrl(QUrl(url))


def _manual(ctx, clave: str) -> None:
    url, abierto = nombre.abrir_manual(clave, _abrir_url)
    titulo = nombre.CAPITULOS[clave][1]
    if abierto:
        ctx.echo(f"Manual de usuario, {titulo}: {url}")
    else:
        ctx.echo(f"No se pudo abrir el navegador. {titulo}: {url}")


def cmd_manual(ctx, *args) -> None:
    """GEOCADMANUAL: el manual de usuario en GitHub, en el capítulo de IngeCAD (3.76.0)."""
    _manual(ctx, "ingecad")


def cmd_manual_ge(ctx, *args) -> None:
    """GEOEARTHMANUAL: el capítulo 3 del manual, Google Earth (3.76.0)."""
    _manual(ctx, "googleearth")


def cmd_diagnostico(ctx, *args) -> None:
    """GEOCADDIAG: qué tiene este equipo para GeoCAD (sistema, Python, sqlite3,
    módulos, carpetas). Sirve sobre todo para el IngeCAD de Windows."""
    from . import diagnostico

    for linea in diagnostico.informe(getattr(ctx, "host", None)):
        ctx.echo(linea)


def construir_spec(completo: bool = False) -> PluginSpec:
    """El plugin tal como lo piden los módulos activos en este momento.
    Drawing, Blocks, Printing y Dimensions no van en el menú GeoCAD: sus comandos
    están en los bancos de Administrar botones (3.65.0, Fernando: «sacar del menú
    principal» esos cuatro); con ``completo`` van, para armar los bancos."""
    est = modulos.estado(PROGRAMA)
    tools, menu, toolbar, aliases = {}, [], [], {}
    commands = {
        **dibujo.COMMANDS,
        "QGISUPDATE": actualizacion.cmd_actualizar,
        "GEOCADMODULES": cmd_modulos,
        "GEOCADABOUT": cmd_acerca,
        "GEOCADDIAG": cmd_diagnostico,
        "GEOCADMANUAL": cmd_manual,
        "GEOEARTHMANUAL": cmd_manual_ge,
        "GEOBUTTONS": categorias.cmd_administrar,
    }
    tools["SHPCONFIG"] = TOOL_CLASSES["SHPCONFIG"]
    if est["empalme"]:
        tools["GEOFILLET"] = EmpalmeTool
    if est["chaflan"]:
        tools["GEOCHAMFER"] = ChaflanTool
    if est["partir"]:
        tools["BREAKATPOINT"] = PartirTool
    if est["rumbos"]:
        tools["RUMBOS"] = RumbosTool
        aliases.update({"RB": "RUMBOS", "GMS": "RUMBOS", "POLIGONAL": "RUMBOS"})
    if est["unir_poligonos"]:
        # 3.96.0: JOIN (J, UNIR) arranca ésta (dibujo.REEMPLAZOS); con líneas
        # hace el JOIN de IngeCAD. No se registra como JOIN: IngeCAD rechaza
        # todas las herramientas de un plugin que repite un nombre suyo.
        tools["GEOJOIN"] = UnirTool
    if est["sombreado"]:
        # 3.99.0: HATCH (H, BH) arranca ésta (dibujo.REEMPLAZOS): la de IngeCAD
        # con la categoría Custom; el botón abre la ventana ya en Custom
        tools["GEOHATCH"] = GeoHatchTool
        tools["GEOTRIM"] = GeoTrimTool              # 3.100.0: TRIM corta sombreados
        commands["GEOHATCHCUSTOM"] = sombreado.cmd_custom
        aliases["HATCHCUSTOM"] = "GEOHATCHCUSTOM"
        toolbar.append(ToolbarItem("Custom hatch (HATCH)", "GEOHATCHCUSTOM", _icon("sombreado_custom")))
    if est["estirar"]:
        tools["GEOSTRETCH"] = EstirarTool
    if est["igualar"]:
        tools["GEOMATCHPROP"] = igualar.IgualarTool
    if est["texto"]:
        tools["GEOTEXT"] = TextoTool
    if est["tablas"]:
        tools["GEOPASTETABLE"] = PegarTablaTool
        aliases.update({"PASTETABLE": "GEOPASTETABLE", "PT": "GEOPASTETABLE",
                        "PASTEQGIS": "GEOPASTETABLE"})
    if est["georref"]:
        tools["GEORREF"] = georref.GeorrefTool
        tools["INSERTARGEO"] = imagengeo.InsertarGeoTool
        tools["EXPORTARGEO"] = imagengeo.ExportarGeoTool
        tools["ASPECTOIMAGEN"] = aspecto.AspectoImagenTool
        tools["LIMPIARPLANO"] = limpiar_plano.LimpiarPlanoTool
        tools["GEOPASTEIMAGE"] = pegarimagen.PegarImagenTool
        tools["GEODROPIMAGE"] = soltar_imagen.SoltarImagenTool     # 3.88.0: imagen arrastrada
        aliases.update({"PASTEIMAGE": "GEOPASTEIMAGE", "PASTECLIP": "GEOPASTEIMAGE"})
        aliases.update({"RUBBERSHEET": "GEORREF", "AJUSTEIMAGEN": "GEORREF"})
        aliases.update({"IMAGEASPECT": "ASPECTOIMAGEN"})
        aliases.update({"GEOLIMPIARPLANO": "LIMPIARPLANO", "CLEANSCAN": "LIMPIARPLANO"})
    if est["bloques"]:
        tools.update({"GEOBLOCK": bloques.BloqueTool, "GEOINSERT": bloques.InsertarTool,
                      "GEOREFEDIT": bloques.EditarEnSitioTool, "GEOBLOCKBASE": bloques.PuntoBaseTool,
                      "GEOREFADD": bloques.AgregarTool, "GEOREFREMOVE": bloques.QuitarTool})
        commands.update({"GEOREFSAVE": bloques.cmd_guardar, "GEOREFDISCARD": bloques.cmd_descartar})
    if est["pegar_lugar"]:
        # 3.66.0 (Fernando: «ESO ES PEGAR EN EL LUGAR», Ctrl+Alt+V): también en Edit
        tools["GEOPASTEORIG"] = pegar_lugar_ingecad.PegarLugarTool
        aliases.update({"PASTEORIG": "GEOPASTEORIG", "PEGARENLUGAR": "GEOPASTEORIG"})
        # 3.70.7 (Fernando): fuera del menú GeoCAD; queda de respaldo en el banco
        # Edición de Administrar Herramientas (los bancos se arman con ``completo``)
        if completo:
            menu += [MenuItem("Paste in Place (PASTEORIG)", "GEOPASTEORIG", _icon("pegar_lugar")),
                     SEPARATOR]
        toolbar.append(ToolbarItem("Paste in Place (PASTEORIG)", "GEOPASTEORIG", _icon("pegar_lugar")))
    if est["seleccion"] and seleccion.SelTool is not None:
        tools["SELECT"] = seleccion.SelTool
        aliases["SEL"] = "SELECT"           # en español la orden se llama SELECCIONA
    if est["seleccion"] and filtro.FiltroTool is not None:
        tools["GEOFILTER"] = filtro.FiltroTool  # en español FILTRO
        aliases.update({"FI": "GEOFILTER", "FILTER": "GEOFILTER"})
    # la barra GeoCAD: el orden por temas lo pone barra.ordenar()
    # Empalme, Chaflán, Partir en punto (y Estirar, Rectángulo) van en la
    # barra «Yaguareté Tools» (yaguarete.py), no en ésta
    if est["bloques"]:
        toolbar.append(ToolbarItem("Create block (BLOCK)", "BLOCK"))
        toolbar.append(ToolbarItem("Insert block (INSERT)", "INSERT"))
        toolbar.append(ToolbarItem("Edit block in place (double-click)", "GEOREFEDIT", _icon("editar_bloque")))
        toolbar.append(ToolbarItem("Change block base point", "GEOBLOCKBASE", _icon("punto_base")))
    if est["seleccion"] and "SELECT" in tools:
        toolbar.append(ToolbarItem("Select objects (SEL)", "SELECT", _icon("seleccionar")))
    if est["seleccion"] and "GEOFILTER" in tools:
        toolbar.append(ToolbarItem("Selection filters (FILTER)", "GEOFILTER", _icon("filtro")))
    if est["tablas"]:
        toolbar.append(ToolbarItem("Paste table (PASTETABLE)", "GEOPASTETABLE", _qgis_table_icon()))
    if est["georref"]:
        toolbar.append(ToolbarItem("Paste clipboard image (PASTEIMAGE)", "GEOPASTEIMAGE",
                                   _icon("pegar_imagen")))
    if est["intercambio"]:
        commands.update(intercambio.COMMANDS)
        aliases.update({"MAPCSASSIGN": "GEOCRS", "MAPIMPORT": "GEOIMPORTSHP",
                        "MAPEXPORT": "GEOEXPORTSHP",
                        # 3.103.0: RECUPERAR (shapefile dañado)
                        "RECOVERSHP": "GEORECOVERSHP"})
        toolbar += [
            ToolbarItem("Coordinate system of the drawing (GEOCRS)", "GEOCRS", _icon("sistema")),
            ToolbarItem("Reproject drawing (REPROJECT)", "GEOREPROJECT", _icon("reproyectar")),
            ToolbarItem("Import SHP (IMPORTSHP)", "GEOIMPORTSHP", _icon("importar_shp")),
            ToolbarItem("Recover damaged SHP (RECUPERAR)", "GEORECOVERSHP", _icon("recuperar_shp")),
            ToolbarItem("Export SHP (EXPORTSHP)", "GEOEXPORTSHP", _icon("exportar_shp")),
            ToolbarItem("Export KML / KMZ for Google Earth (EXPORTKML)", "GEOEXPORTKML",
                        _icon("exportar_kml")),
            ToolbarItem("Import KML / KMZ from Google Earth (IMPORTKML)", "GEOIMPORTKML",
                        _icon("importar_kml")),
        ]
    if est["googleearth"]:
        commands.update(googleearth_cmd.COMMANDS)
        tools["GEOEARTHINSERT"] = googleearth_cmd.InsertarCapturaTool
    if est["orden"]:
        commands.update(orden.COMMANDS)
        toolbar.append(ToolbarItem("Bring to front (DRAWORDER)", "GEODRAWFRONT", _icon("al_frente")))
        toolbar.append(ToolbarItem("Send to back (DRAWORDER)", "GEODRAWBACK", _icon("al_fondo")))
    if est["impresion"]:
        commands.update({"GEOPREVIEW": impresion.cmd_vistaprevia,
                         "GEOPLOTSTYLES": impresion.cmd_plumas})
        toolbar.append(ToolbarItem("Print preview (PREVIEW)", "GEOPREVIEW", _icon("vista_previa")))
        toolbar.append(ToolbarItem("Plot style table editor (pens)", "GEOPLOTSTYLES", _icon("plumas")))
    if est["cotas"]:
        commands["GEODIMSETUP"] = cotas.cmd_crear
        toolbar += [
            ToolbarItem("Create dimension style (DIMSETUP)", "GEODIMSETUP", _icon("crear_cota")),
            ToolbarItem("Linear dimension (DIMLINEAR)", "DIMLINEAR", _icon("cota_lineal")),
            ToolbarItem("Aligned dimension (DIMALIGNED)", "DIMALIGNED", _icon("cota_alineada")),
            ToolbarItem("Angular dimension (DIMANGULAR)", "DIMANGULAR", _icon("cota_angular")),
        ]
    if est["puente"]:
        tools.update({k: v for k, v in TOOL_CLASSES.items()
                      if k != "SHPCONFIG" and k not in DATA_TOOLS})
        menu += [
            MenuItem("Send selection to QGIS as new layers", "QGISEXPORT", _qgis_icon()),
            SEPARATOR,
        ]
    if est["datos"]:
        tools.update(DATA_TOOLS)
        menu += [
            Submenu("Data", (
                MenuItem("Attribute table", "SHPTABLE", _icon("tabla")),
                MenuItem("Query by attributes...", "SHPQUERY", _icon("consulta")),
                MenuItem("Query by location...", "SHPSPATIAL", _icon("ubicacion")),
                SEPARATOR,
                MenuItem("Thematic map...", "SHPTHEME", _icon("tematico")),
                MenuItem("Remove thematic map", "SHPTHEMEOFF"),
                MenuItem("Labels from a field...", "SHPLABEL", _icon("rotulos")),
                MenuItem("Remove labels", "SHPLABELOFF"),
                SEPARATOR,
                MenuItem("New feature with form...", "SHPNEW", _icon("nuevo")),
                MenuItem("Feature attributes", "SHPINFO"),
                MenuItem("Edit attribute...", "SHPATTR"),
            )),
        ]
        toolbar += [
            ToolbarItem("Attribute table", "SHPTABLE", _icon("tabla")),
            ToolbarItem("Query by attributes...", "SHPQUERY", _icon("consulta")),
            ToolbarItem("Query by location...", "SHPSPATIAL", _icon("ubicacion")),
            ToolbarItem("Thematic map...", "SHPTHEME", _icon("tematico")),
            ToolbarItem("Labels from a field...", "SHPLABEL", _icon("rotulos")),
            ToolbarItem("New feature with form...", "SHPNEW", _icon("nuevo")),
            ToolbarItem("Send selection to QGIS as new layers", "QGISEXPORT", _qgis_icon()),
        ]
    if est["puente"]:
        menu += [
            Submenu("Bridge", (
                MenuItem("Connect GIS data (GPKG / SHP)...", "SHPCONNECT"),
                MenuItem("Pending changes", "SHPSTATUS"),
                MenuItem("Save changes of one layer...", "SHPCHECKIN"),
                MenuItem("Disconnect GIS layer", "SHPRELEASE"),
            )),
        ]
    if est["intercambio"]:
        menu += [
            Submenu("Coordinate system", (
                MenuItem("Define or redefine coordinate system... (GEOCRS)", "GEOCRS", _icon("sistema")),
                MenuItem("Reproject drawing... (REPROJECT)", "GEOREPROJECT", _icon("reproyectar")),
            )),
            Submenu("Import", (
                MenuItem("Import SHP... (IMPORTSHP)", "GEOIMPORTSHP", _icon("importar_shp")),
                MenuItem("Recover damaged SHP... (RECUPERAR)", "GEORECOVERSHP", _icon("recuperar_shp")),
                MenuItem("KML / KMZ... (IMPORTKML)", "GEOIMPORTKML", _icon("importar_kml")),
            )),
            Submenu("Export", (
                MenuItem("Export SHP... (EXPORTSHP)", "GEOEXPORTSHP", _icon("exportar_shp")),
                MenuItem("KML / KMZ... (EXPORTKML)", "GEOEXPORTKML", _icon("exportar_kml")),
            )),
            SEPARATOR,
        ]
    if est["googleearth"]:
        menu += [
            Submenu("Google Earth", (
                MenuItem("Send to Google Earth...", "GEOEARTHOPEN", _icon("google_earth")),
                MenuItem("Get image from Google Earth...", "GEOEARTHCAPTURE", _icon("capturar_ge")),
                MenuItem("Capture settings...", "GEOEARTHSETUP"),
                SEPARATOR,
                MenuItem("Google Earth manual (chapter 3)...", "GEOEARTHMANUAL"),
            )),
            SEPARATOR,
        ]
    bancos = [
        Submenu("Drawing", (
            MenuItem("Relative angles on/off (ANGREL)", "ANGREL"),
            MenuItem("Right button = Enter on/off", "RIGHTCLICK"),
            SEPARATOR,
        ) + ((MenuItem("Bearings traverse (RUMBOS)", "RUMBOS", _icon("rumbos")),) if est["rumbos"] else ())
          + ((MenuItem("AutoCAD-style fillet (FILLET)", "FILLET"),) if est["empalme"] else ())
          + ((MenuItem("AutoCAD-style chamfer (CHAMFER)", "CHAMFER"),) if est["chaflan"] else ())
          + ((MenuItem("Break at point (BREAKATPOINT)", "BREAKATPOINT", _icon("partir")),)
             if est["partir"] else ())
          + ((MenuItem("Match properties (MATCHPROP)", "MATCHPROP"),) if est["igualar"] else ())
          + ((MenuItem("Adjust image with control points (GEORREF)", "GEORREF", _icon("georref")),
              MenuItem("Insert georeferenced image (INSERTARGEO)", "INSERTARGEO", _icon("insertar_geo")),
              MenuItem("Export georeferenced copy (EXPORTARGEO)", "EXPORTARGEO", _icon("exportar_geo")),
              MenuItem("Image appearance (ASPECTOIMAGEN)", "ASPECTOIMAGEN", _icon("aspecto_imagen")),
              MenuItem("Clean old scanned plan (LIMPIARPLANO)", "LIMPIARPLANO", _icon("limpiar_plano")),
              MenuItem("Paste clipboard image (PASTEIMAGE)", "GEOPASTEIMAGE", _icon("pegar_imagen")))
             if est["georref"] else ())
          + ((MenuItem("Paste table (PASTETABLE)", "GEOPASTETABLE", _qgis_table_icon()),)
             if est["tablas"] else ())
          + ((MenuItem("Custom hatch (HATCH)", "GEOHATCHCUSTOM", _icon("sombreado_custom")),)
             if est["sombreado"] else ())
          + ((MenuItem("Bring to front (DRAWORDER)", "GEODRAWFRONT", _icon("al_frente")),
              MenuItem("Send to back (DRAWORDER)", "GEODRAWBACK", _icon("al_fondo")))
             if est["orden"] else ())
          + ((MenuItem("Select objects (SEL)", "SELECT", _icon("seleccionar")),)
             if est["seleccion"] and "SELECT" in tools else ())
          + ((MenuItem("Selection filters (FILTER)", "GEOFILTER", _icon("filtro")),)
             if est["seleccion"] and "GEOFILTER" in tools else ())),
        SEPARATOR,
    ]
    if est["bloques"]:
        bancos += [
            Submenu("Blocks", (
                MenuItem("Create block (BLOCK)", "BLOCK"),
                MenuItem("Insert block (INSERT)", "INSERT"),
                MenuItem("Edit block in place (double-click)", "GEOREFEDIT", _icon("editar_bloque")),
                MenuItem("Change block base point", "GEOBLOCKBASE", _icon("punto_base")),
                SEPARATOR,
                MenuItem("Add objects to the block being edited", "GEOREFADD"),
                MenuItem("Leave objects out of the block being edited", "GEOREFREMOVE"),
                MenuItem("Save block edit", "GEOREFSAVE"),
                MenuItem("Discard block edit", "GEOREFDISCARD"),
            )),
            SEPARATOR,
        ]
    if est["impresion"]:
        bancos += [
            Submenu("Printing", (
                MenuItem("Print preview (PREVIEW)", "GEOPREVIEW", _icon("vista_previa")),
                MenuItem("Plot style table editor (pens)", "GEOPLOTSTYLES", _icon("plumas")),
            )),
            SEPARATOR,
        ]
    if est["cotas"]:
        bancos += [
            Submenu("Dimensions", (
                MenuItem("Create dimension style (DIMSETUP)", "GEODIMSETUP", _icon("crear_cota")),
                SEPARATOR,
                MenuItem("Linear dimension (DIMLINEAR)", "DIMLINEAR", _icon("cota_lineal")),
                MenuItem("Aligned dimension (DIMALIGNED)", "DIMALIGNED", _icon("cota_alineada")),
                MenuItem("Angular dimension (DIMANGULAR)", "DIMANGULAR", _icon("cota_angular")),
            )),
            SEPARATOR,
        ]
    if est["papel"]:
        commands["GEOSHEETGRID"] = grilla_hoja.cmd_grillahoja
        aliases.update({"GRILLAHOJA": "GEOSHEETGRID", "SHEETGRID": "GEOSHEETGRID"})
        toolbar.append(ToolbarItem("Sheet grid (SHEETGRID)", "GEOSHEETGRID", _icon("grilla_hoja")))
        bancos += [
            Submenu("Paper space", (
                MenuItem("Sheet grid on/off (SHEETGRID)", "GEOSHEETGRID", _icon("grilla_hoja")),
            )),
            SEPARATOR,
        ]
    if completo:
        menu += bancos
    menu += [
        MenuItem("Modules...", "GEOCADMODULES"),
        MenuItem("Tool Settings...", "GEOBUTTONS"),
        MenuItem("Shared settings...", "SHPCONFIG"),
        MenuItem("Update GeoCAD Yaguareté (IngeCAD and QGIS)...", "QGISUPDATE"),
        MenuItem("Diagnose GeoCAD Yaguareté on this computer", "GEOCADDIAG"),
        MenuItem("User manual (IngeCAD)...", "GEOCADMANUAL"),
        MenuItem("About GEO-CAD-YAGUARETÉ...", "GEOCADABOUT"),
    ]
    return PluginSpec(
        id=PLUGIN_ID,
        name="GeoCAD Yaguareté",
        version="3.104.4",
        description="GIS to CAD and CAD to GIS with QGIS: edit GeoPackage and shapefile layers with CAD tools, with backup and conflict checks. Modules are chosen at install time.",
        tools=tools,
        commands=commands,
        aliases=aliases,
        menu=tuple(menu),
        toolbar=tuple(barra.ordenar(toolbar)),
        options_page=_options_page,
        on_document_open=_document_open,
        i18n_dir=Path(__file__).parent / "i18n",
    )


def aplicar_modulos(window) -> None:
    """Después de cambiar la elección: el plugin se rearma (menú, barra,
    comandos) y el puente arranca o se apaga, sin reiniciar IngeCAD."""
    from . import puente

    mgr = getattr(window, "plugins", None)
    loaded = getattr(mgr, "loaded", {}).get(PLUGIN_ID) if mgr is not None else None
    nuevo = construir_spec()
    global PLUGIN
    PLUGIN = nuevo
    if loaded is not None:
        activo = mgr.is_active(PLUGIN_ID)
        if activo:
            mgr.deactivate(PLUGIN_ID)
        loaded.spec = nuevo
        if activo:
            mgr.activate(PLUGIN_ID)
    seleccion.aplicar_autocompletar(window)
    propiedades.refrescar(window)
    teclado_ingecad.aplicar(window)
    pegar_lugar_ingecad.aplicar(window)
    color_menu.aplicar(window)
    agarres_ingecad.aplicar(window)
    soltar_imagen.aplicar(window)
    papel.preparar_combo(window)
    papel.enganchar_ventanas(window)
    grilla_hoja.preparar_boton(window)
    if not modulos.activo(PROGRAMA, "googleearth"):
        googleearth_cmd.apagar()            # ventanita, servidor, atajo y enlace fuera
    if modulos.activo(PROGRAMA, "puente"):
        puente.ensure_started(window)
    else:
        puente.shutdown()


config.migrar()
dibujo.instalar()
seleccion.instalar()
propiedades.instalar()
editor_texto.instalar()
tipografias.instalar()
controldwg.instalar()
colores_dwg.instalar()
papel.instalar()
grilla_hoja.instalar()
impresion.instalar()
cotas.instalar()
texto.instalar()
bloques.instalar_referencias()
marco_imagen.instalar()
recorte_imagen.instalar()
redibujo_imagenes.instalar()
orden.instalar()
uniones.instalar()
sombreado.instalar()
guias_ingecad.instalar()
pegartabla.instalar()
pegarimagen.instalar()
pegar_lugar_ingecad.instalar()
barra.instalar()
PLUGIN = construir_spec()
# los textos se esconden según su tamaño (3.26.4): antes de abrir un dibujo,
# y al actualizar sin reiniciar IngeCAD, con una regeneración (3.26.5)
try:
    legibles.aplicar_ya()
except Exception:  # noqa: BLE001 -- la pantalla queda como la arma IngeCAD
    pass
