"""Módulos de GeoCAD: se eligen al instalar (o la primera vez en QGIS), se
cambian desde el menú y, apagados, no dejan rastro en ninguno de los dos
programas."""
import tmp_pruebas  # lo temporal de la prueba se borra al salir
import os, sys, tempfile, types, shutil, json
HOME = tempfile.mkdtemp(); os.environ["HOME"] = HOME
CFG = tempfile.mkdtemp(); os.environ["XDG_CONFIG_HOME"] = CFG
HERE = os.path.dirname(os.path.abspath(__file__))
from pathlib import Path
from importlib import import_module
ROOT = Path(__file__).resolve().parents[2]

# ---- 1. el catálogo y el archivo (Python puro) --------------------------------
from core.plugins import PluginManager, load_plugin
lp = load_plugin(ROOT / "INGECAD" / "codigo" / "geocad", bundled=False); assert lp.available, lp.reason
M = import_module("ingecad_plugin_geocad.modulos")
cfg = import_module("ingecad_plugin_geocad.config")
assert not M.elegido("ingecad") and not M.elegido("qgis")
assert M.estado("ingecad") == {"puente": True, "datos": True, "boton_derecho": True, "empalme": True, "chaflan": True, "bloques": True, "texto": True, "estirar": True, "partir": True, "rumbos": True, "unir_poligonos": True, "sombreado": True, "orden": True, "uniones": True, "seleccion": True, "igualar": True, "georref": True, "propiedades": True, "papel": True, "impresion": True, "cotas": True, "tablas": True, "intercambio": True, "dwg": True, "googleearth": True, "referencias": True, "angulos_relativos": True, "teclado": True, "pegar_lugar": True, "agarres": True}
assert M.estado("qgis") == {"puente": True, "dibujo": True, "bloques": True, "papel": False, "capas": False, "referencias": True, "tablas": True, "imagen_base": True, "googleearth": True, "teclado": True, "cursor_geocad": True, "apilados": True, "agarres": True, "boton_derecho": True, "pegar_lugar": True, "capa_seleccion": True, "recuperar_shp": True}
M.guardar("qgis", {"dibujo": False, "capas": False, "inventado": True})          # (Dibujo y Capas: test_submodulos)
assert M.estado("qgis")["bloques"] is False                                      # Bloques necesita Dibujo
assert "inventado" not in json.loads(M.archivo().read_text())["qgis"]
M.guardar("ingecad", {"puente": False})
assert M.estado("ingecad")["datos"] is False                                     # Datos necesita el Puente
assert M.estado("qgis")["puente"] is True                                        # cada programa, lo suyo
assert M.elegido("ingecad") and M.elegido("qgis")
M.guardar("ingecad", {"puente": True})
assert M.resumen("ingecad") == ("Puente con QGIS, Datos (barra y submenú), Botón derecho = Enter, "
                                "Empalme estilo AutoCAD (EMPALME / F), Chaflán estilo AutoCAD (CHAFLAN / CHA), "
                                "Bloques: BLOQUE mejorado y edición en el lugar, "
                                "Texto como AutoCAD (TEXTO / DT), "
                                "Estirar al instante y con vista previa (ESTIRA / S), "
                                "Partir en punto (PARTEENPUNTO), Poligonal por rumbos (RUMBOS / RB), "
                                "UNIR (J) con polígonos, como Combinar objetos espaciales de QGIS, "
                                "Sombreado Custom (HATCH), "
                                "Imágenes georreferenciadas (GEORREF, INSERTARGEO, EXPORTARGEO, ASPECTOIMAGEN, LIMPIARPLANO), "
                                "Orden de dibujo (ALFRENTE, ALFONDO), "
                                "Uniones de los grosores en pantalla, "
                                "Selección estilo AutoCAD (SEL, FILTRO; W, C, WP, CP, F...), "
                                "Igualar propiedades (IGUALARPROP / MA), "
                                "Propiedades en masa (paleta Properties), "
                                "Espacio papel como AutoCAD (escala de la hoja), "
                                "Vista previa y plumas (VISTAPREVIA, PLUMAS), "
                                "Cotas para el papel (CREAR COTA), "
                                "Tablas: Pegar tabla (PEGARTABLA), "
                                "Pegar en el lugar (PEGARORIG, Ctrl+Alt+V), "
                                "Intercambio: sistema de coordenadas, Importar y Exportar SHP, "
                                "Control de los DWG al guardar, "
                                "Google Earth: captura georreferenciada y mosaico, "
                                "Perpendicular y Apparent Intersection con guías de puntos, "
                                "Ángulos relativos al tramo anterior, "
                                "Teclado siempre a la línea de comandos, "
                                "Agarres de vértices")
print("ok catálogo")

# ---- 2. la configuración del Puente 1.x se trae sola ------------------------------
old = Path(HOME) / ".config" / "ingecad-qgis"; old.mkdir(parents=True)
(old / "configuracion.json").write_text('{"formato_trabajo": "shp", "altura_rotulos": 4}')
assert cfg.migrar() and cfg.get("formato_trabajo") == "shp" and cfg.get("altura_rotulos") == 4
assert not cfg.migrar()                                                          # una sola vez
assert (old / "configuracion.json").exists()                                     # no se borra
print("ok migración")

# ---- 3. IngeCAD: el menú se arma según los módulos, sin reiniciar -----------------
pkg = import_module("ingecad_plugin_geocad")
def items(menu):
    out = []
    for it in menu:
        if hasattr(it, "items"): out += [("sub", it.label)] + items(it.items)
        elif hasattr(it, "command"): out.append(it.command)
    return out
class Host:
    document = None
    def __init__(self):
        self.calls = []; self.command_line = types.SimpleNamespace(echo=lambda t: None)
    def __getattr__(self, n): return lambda *a, **k: self.calls.append(n) or True
host = Host(); host.history = types.SimpleNamespace(_undo=[])
root = Path(CFG) / "IngeCAD" / "plugins"; root.mkdir(parents=True)
shutil.copytree(ROOT / "INGECAD" / "codigo" / "geocad", root / "geocad")
host.plugins = PluginManager(host=host, bundled_dir=Path(CFG) / "nada", user_dir=root); host.plugins.discover()
host.plugins.set_enabled("geocad", True)
mgr = host.plugins; assert mgr.is_active("geocad")
P = sys.modules["ingecad_plugin_geocad"]
Mi = sys.modules["ingecad_plugin_geocad.modulos"]
spec = mgr.loaded["geocad"].spec
todo = items(spec.menu)
for c in ("QGISEXPORT", "SHPTABLE", "SHPCONNECT", "GEOCADMODULES", "SHPCONFIG",
          "QGISUPDATE", "GEOCADABOUT"):
    assert c in todo, c
# 3.65.0 (Fernando): Drawing, Blocks, Printing y Dimensions fuera del menú GeoCAD; sus
# órdenes siguen (bancos de Administrar botones, barras y línea de comandos)
assert not {"Drawing", "Blocks", "Printing", "Dimensions"} & {getattr(i, "label", "") for i in spec.menu}
assert not {"ANGREL", "RIGHTCLICK", "BLOCK", "GEOPREVIEW", "DIMLINEAR"} & set(todo)
assert {"ANGREL", "RIGHTCLICK", "BLOCK", "GEOPREVIEW", "DIMLINEAR"} <= set(items(P.construir_spec(completo=True).menu))
# 3.21.4: «Devolver todo» y «Devolver la selección» salen del menú y de la barra
# (siguen como órdenes); «capas nuevas» se queda con el ícono de QGIS
assert "QGISSAVE" not in todo and "QGISSAVESEL" not in todo
assert not {"QGISSAVE", "QGISSAVESEL"} & {t.command for t in spec.toolbar}
assert {"QGISSAVE", "QGISSAVESEL"} <= set(spec.tools)
assert spec.toolbar and "SHPTABLE" in spec.tools and spec.name == "GeoCAD Yaguareté"
# apagar Datos: sin barra, sin submenú, sin comandos de Datos; el Puente sigue
Mi.guardar("ingecad", {"datos": False}); host.calls.clear(); P.aplicar_modulos(host)
spec = mgr.loaded["geocad"].spec; todo = items(spec.menu)
assert "SHPTABLE" not in todo and "SHPTABLE" not in spec.tools and [i.command for i in spec.toolbar] == ["SELECT", "GEOFILTER", "GEOHATCHCUSTOM", "GEODRAWFRONT", "GEODRAWBACK", "BLOCK", "INSERT", "GEOREFEDIT", "GEOBLOCKBASE", "GEODIMSETUP", "DIMLINEAR", "DIMALIGNED", "DIMANGULAR", "GEOPASTETABLE", "GEOPASTEIMAGE", "GEOPREVIEW", "GEOPLOTSTYLES", "GEOSHEETGRID", "GEOCRS", "GEOREPROJECT", "GEOIMPORTSHP", "GEORECOVERSHP", "GEOEXPORTSHP", "GEOEXPORTKML", "GEOIMPORTKML", "GEOPASTEORIG"]
assert "SHPCONNECT" in spec.tools and mgr.is_active("geocad") and "menus_changed" in host.calls
# apagar el Puente: queda sólo lo de GeoCAD (módulos, configuración, actualizar, acerca, dibujo)
Mi.guardar("ingecad", {"puente": False}); P.aplicar_modulos(host)
spec = mgr.loaded["geocad"].spec
assert set(spec.tools) == {"SHPCONFIG", "GEOFILLET", "GEOCHAMFER", "BREAKATPOINT", "RUMBOS", "GEOJOIN", "GEOHATCH", "GEOTRIM", "GEOSTRETCH", "GEOTEXT", "GEOBLOCK", "GEOINSERT", "GEOREFEDIT", "GEOREFADD", "GEOREFREMOVE", "GEOBLOCKBASE", "SELECT", "GEOFILTER", "GEOMATCHPROP", "GEORREF", "INSERTARGEO", "EXPORTARGEO", "GEOPASTEIMAGE", "GEODROPIMAGE", "GEOPASTETABLE", "ASPECTOIMAGEN", "LIMPIARPLANO", "GEOEARTHINSERT", "GEOPASTEORIG"} and "QGISEXPORT" not in items(spec.menu)
assert {"GEOCADMODULES", "QGISUPDATE", "GEOCADABOUT", "ANGREL"} <= set(spec.commands)
# GEOCADMODULES sin ventana: informa; ACERCAGEOCAD dice la versión y los módulos
log = []; ctx = types.SimpleNamespace(host=None, echo=log.append)
spec.commands["GEOCADMODULES"](ctx); spec.commands["GEOCADABOUT"](ctx)
assert "Módulos de GeoCAD Yaguareté activos" in log[0] and ("GEO-CAD-YAGUARETÉ " + P.VERSION) in log[1]
acerca = "\n".join(log[1:])
assert "Botón derecho" in acerca and "Fernando Pablo Bellocchio" in acerca and "Posadas" in acerca
assert "GPL-3.0-or-later" in acerca and "github.com/archibello/GEO-CAD-YAGUARETE/issues" in acerca
Mi.guardar("ingecad", {"puente": True, "datos": True}); P.aplicar_modulos(host)
assert "SHPTABLE" in mgr.loaded["geocad"].spec.tools
print("ok IngeCAD")

# ---- 4. QGIS: primera vez, menú según los módulos y retiro del Puente 1.x ----------
plugins = Path(tempfile.mkdtemp()) / "plugins"; plugins.mkdir()
shutil.copytree(ROOT / "QGIS" / "codigo" / "geocad", plugins / "geocad")
(plugins / "ingecad_puente").mkdir(); (plugins / "ingecad_puente" / "metadata.txt").write_text("version=1.4.0")
sys.path[:0] = [os.path.join(HERE, "fake_qgis"), str(plugins)]
for name in [n for n in sys.modules if n == "geocad" or n.startswith("geocad.")]:
    del sys.modules[name]
from qgis.PyQt.QtWidgets import QDialog
from qgis.PyQt.QtCore import QTimer
import geocad
from geocad import plugin as qp
Mq = qp.modulos
json_path = Mq.archivo(); data = json.loads(json_path.read_text()); data.pop("qgis"); json_path.write_text(json.dumps(data))
assert not Mq.elegido("qgis")
import geocad.modulos_ui as mui0
_real0 = mui0.elegir                       # la primera vez se elige sin Dibujo ni Capas (ver test_submodulos)
def _primera(QtW, parent, programa, primera):
    r = _real0(QtW, parent, programa, primera)
    return Mq.guardar(programa, {"dibujo": False, "capas": False})
mui0.elegir = _primera
class Bar:
    def __init__(self): self.msgs = []
    def pushMessage(self, title, text, level=None, duration=0): self.msgs.append(text)
bar = Bar()
class MB:
    def insertMenu(self, b, m): pass
    def removeAction(self, a): pass
iface = types.SimpleNamespace(mainWindow=lambda: types.SimpleNamespace(menuBar=lambda: MB(), removeToolBar=lambda t: None),
                              helpMenu=lambda: types.SimpleNamespace(menuAction=lambda: None),
                              messageBar=lambda: bar, addToolBar=lambda n: None)
textos = lambda: [getattr(i, "text", i) for i in G.menu.items]
QDialog.respuesta = 0                      # la primera vez, Cancelar = valores por defecto
G = geocad.classFactory(iface); G.initGui()
assert "Enviar a IngeCAD..." in textos() and "Módulos..." in textos()
for f in QTimer.shots: f()
QTimer.shots.clear()
assert Mq.elegido("qgis") and Mq.activo("qgis", "puente")
assert QDialog.abiertos and "QGIS" in QDialog.abiertos[-1].title
# Aceptar arriba, debajo del texto, y la lista con desplazamiento (16/10/2026)
_w = QDialog.abiertos[-1].lay.widgets
assert type(_w[1]).__name__ == "QDialogButtonBox" and type(_w[2]).__name__ == "QScrollArea", _w
assert not (plugins / "ingecad_puente").exists() and (plugins / ".anterior-ingecad_puente" / "metadata.txt").exists()
assert any("Se retiró el Puente" in m for m in bar.msgs)
# apagar el Puente desde Módulos...: el menú se rearma y las capas se liberan
G.readonly_by_us.add("x")
QDialog.respuesta = 1
orig = qp.modulos_ui if hasattr(qp, "modulos_ui") else None
import geocad.modulos_ui as mui
real = _real0
mui.elegir = lambda QtW, parent, programa, primera: Mq.guardar(programa, {"puente": False})
G.choose_modules()
assert "Enviar a IngeCAD..." not in textos() and "Módulos..." in textos()
assert "Actualizar GeoCAD Yaguareté (QGIS e IngeCAD)..." in textos() and not G.readonly_by_us
# sin Puente, el temporizador no manda latidos ni toca capas
G._tick()
mui.elegir = lambda QtW, parent, programa, primera: Mq.guardar(programa, {"puente": True})
G.choose_modules(); assert "Enviar a IngeCAD..." in textos()
mui.elegir = real
# la ventana de verdad (con las casillas falsas): Aceptar guarda lo tildado
QDialog.respuesta = 1
est = real(sys.modules["qgis.PyQt.QtWidgets"], None, "qgis", False)
# «tablas» (3.23.0) no estaba en lo guardado: módulo nuevo, se ofrece prendido
assert est == {"puente": True, "dibujo": False, "bloques": False, "papel": False, "capas": False,
              "referencias": True, "tablas": True, "imagen_base": True, "googleearth": True, "pegar_lugar": True, "capa_seleccion": True, "recuperar_shp": True,
              "teclado": False, "cursor_geocad": False, "apilados": False, "agarres": False, "boton_derecho": False}   # 3.59.0: nuevos, pero sin Dibujo no andan
# Google Earth (3.33.0): su submenú con las tres entradas, sólo con el módulo
sub_ge = [i for i in G.menu.items if getattr(i, "title", "") == "Google Earth"]
assert len(sub_ge) == 1 and [a.text for a in sub_ge[0].items if not isinstance(a, str)] == [
    "Abrir Google Earth con GeoCAD", "Capturar vista (Ctrl+Alt+G)", "Configurar captura...",
    "Manual de Google Earth (capítulo 3)..."]                    # 3.76.0: el manual al pie
Mq.guardar("qgis", {"googleearth": False}); G.aplicar_modulos()
assert not [i for i in G.menu.items if getattr(i, "title", "") == "Google Earth"]
Mq.guardar("qgis", {"googleearth": True}); G.aplicar_modulos()
print("ok QGIS")
# ---- 5. módulos que llegan con una versión nueva se ofrecen (caso real de Fernando) ----
data = json.loads(Mq.archivo().read_text())
data.pop("_vistos", None)
data["qgis"] = {"puente": True, "dibujo": False, "capas": False}       # lo que guardó GeoCAD 2.0.0
Mq.archivo().write_text(json.dumps(data))
assert Mq.nuevos("qgis") == ["dibujo", "bloques", "boton_derecho", "teclado", "cursor_geocad", "apilados", "agarres", "papel", "capas", "referencias", "pegar_lugar", "recuperar_shp", "capa_seleccion", "tablas", "imagen_base", "googleearth"]
assert Mq.estado("qgis") == {"puente": True, "dibujo": True, "bloques": True, "papel": False, "capas": False, "referencias": True, "tablas": True, "imagen_base": True, "googleearth": True, "teclado": True, "cursor_geocad": True, "apilados": True, "agarres": True, "boton_derecho": True, "pegar_lugar": True, "capa_seleccion": True, "recuperar_shp": True}
assert Mq.nuevos("ingecad") == ["empalme", "chaflan", "bloques", "texto", "estirar", "partir", "rumbos", "unir_poligonos", "sombreado", "georref", "orden", "uniones", "seleccion", "igualar", "propiedades", "papel", "impresion", "cotas", "tablas", "pegar_lugar", "intercambio", "dwg", "googleearth", "referencias", "teclado", "agarres"]  # Empalme (2.3), Partir (2.4), Orden (3.16), Selección (2.8), Propiedades (3.3), Papel (3.5), Impresión (3.7), Cotas (3.9), Estirar (3.12), Georref (3.18), Tablas (3.22), Intercambio (3.25), DWG (3.28.1), Google Earth (3.33), Teclado (3.59), Pegar en el lugar (3.66), Rumbos (3.87), Unir polígonos (3.96), Sombreado Custom (3.99)
QDialog.abiertos.clear(); QDialog.respuesta = 0                          # Cancelar: quedan sus valores por defecto
G._primer_inicio()
assert QDialog.abiertos and Mq.nuevos("qgis") == [] and not Mq.activo("qgis", "capas")
QDialog.abiertos.clear(); G._primer_inicio(); assert not QDialog.abiertos   # no vuelve a preguntar
Mq.guardar("qgis", {"capas": True}); assert Mq.activo("qgis", "capas") and Mq.nuevos("qgis") == []
assert QDialog.abiertos == [] or True
print("ok módulos nuevos")

# ---- 3.10.1: la barra GeoCAD de IngeCAD separada por temas ------------------------------
from importlib import import_module as _im
B = _im("ingecad_plugin_geocad.barra")
todos = ["SELECT", "GEOFILTER", "SHPTABLE", "SHPQUERY", "SHPSPATIAL", "SHPTHEME", "SHPLABEL",
         "SHPNEW", "FILLET", "CHAMFER", "BREAKATPOINT", "BLOCK", "INSERT", "GEOREFEDIT",
         "GEOBLOCKBASE", "GEODIMSETUP", "DIMLINEAR", "DIMALIGNED", "DIMANGULAR", "GEOPREVIEW",
         "GEOPLOTSTYLES", "QGISSAVESEL", "QGISSAVE"]
assert B.cortes(todos) == [2, 8, 11, 15, 19, 21]         # 7 temas, 6 líneas
_mezcla = [types.SimpleNamespace(command=c) for c in reversed(todos)]
assert [i.command for i in B.ordenar(_mezcla)] == [c for t in B.ORDEN for c in reversed(todos)
                                                     if B.TEMAS[c] == t]
assert [i.command for i in pkg.construir_spec().toolbar][:2] == ["SELECT", "GEOFILTER"]
assert B.cortes(["SELECT", "GEOFILTER", "SHPTABLE"]) == [2]   # un tema apagado no deja línea doble
assert B.cortes([]) == [] and B.cortes(["FILLET"]) == []
assert all(c in B.TEMAS for c in todos)


class _Accion:
    def __init__(self, sep=False):
        self.sep = sep

    def isSeparator(self):
        return self.sep


class _Barra:
    def __init__(self, n):
        self.lista = [_Accion() for _ in range(n)]

    def actions(self):
        return list(self.lista)

    def insertWidget(self, antes, widget):
        self.lista.insert(self.lista.index(antes), _Accion(True))


B._divisor = lambda bar: None                            # sin Qt: sólo cuenta dónde van


_spec = pkg.construir_spec()
_b = _Barra(len(_spec.toolbar))
B.separar(_b, _spec)
_marcas = [a.isSeparator() for a in _b.lista]
assert _marcas.count(True) == len(B.cortes(t.command for t in _spec.toolbar)) > 0
assert not _marcas[0] and not _marcas[-1]
_b2 = _Barra(3)                                          # no es nuestra barra: no se toca
B.separar(_b2, _spec)
assert not any(a.isSeparator() for a in _b2.lista)
print("ok barra separada por temas")
# ---- 3.10.1: QGIS, barra Edición CAD por temas (se lee el código: necesita QGIS para correr)
import ast, re as _re
_dib = Path(__file__).resolve().parents[2] / "QGIS" / "codigo" / "geocad" / "dibujo"
_arbol = ast.parse((_dib / "plugin.py").read_text(encoding="utf-8"))
_grupos = next(ast.literal_eval(n.value) for n in _arbol.body
               if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "EDIT_GRUPOS")
_edit = (_dib / "edit_commands.py").read_text(encoding="utf-8")
_nombres = _re.findall(r"^    \('(\w+)', \(", _edit[_edit.index("EDIT_COMMANDS = ["):], _re.M)
_planos = [n for g in _grupos for n in g]
assert _grupos[0] == ("SELECT", "FILTER") and len(_planos) == len(set(_planos))
assert sorted(_planos) == sorted(_nombres), (_planos, _nombres)
print("ok QGIS Edición CAD por temas")
print("TODO OK MODULOS")
