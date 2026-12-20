# SPDX-License-Identifier: GPL-3.0-or-later
"""Qué módulos de GeoCAD están activos en cada programa.

    ~/.config/geocad/modulos.json   {"ingecad": {"puente": true, ...}, "qgis": {...}}

Cada programa tiene su propia lista (prender Dibujo en QGIS no lo prende en
IngeCAD), pero el archivo es uno solo, así que los dos menús pueden mostrar
qué está activo en cada lado. Un módulo apagado no deja rastro: sin menú,
sin barra, sin comandos, y el programa se comporta como venía.

Python puro (sin Qt): el complemento de QGIS usa una copia idéntica.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .buzon import _reemplazar      # reintenta en Windows si el otro programa lo está leyendo

PROGRAMAS = ("ingecad", "qgis")


@dataclass(frozen=True)
class Modulo:
    clave: str
    nombre: str
    detalle: str
    defecto: bool = True
    requiere: str = ""           # otro módulo del mismo programa
    disponible: bool = True      # False = se muestra como «próximamente»
    cambia_programa: bool = False  # cambia un comportamiento propio del programa


CATALOGO = {
    "ingecad": (
        Modulo("puente", "Puente con QGIS",
               "Recibe las capas que manda QGIS y se las devuelve con los cambios."),
        Modulo("datos", "Datos (barra y submenú)",
               "Tabla de atributos, consultas, temático, rótulos y objeto nuevo con formulario.",
               requiere="puente"),
        Modulo("boton_derecho", "Botón derecho = Enter",
               "Termina la orden, acepta lo escrito y repite la última. "
               "Ctrl + botón derecho muestra el menú.", cambia_programa=True),
        Modulo("empalme", "Empalme estilo AutoCAD (EMPALME / F)",
               "Como el FILLET de AutoCAD: también polilíneas (tramos de una misma "
               "polilínea, línea + polilínea, dos polilíneas) y respeta el lado elegido.",
               cambia_programa=True),
        Modulo("chaflan", "Chaflán estilo AutoCAD (CHAFLAN / CHA)",
               "Como el CHAMFER de AutoCAD, con Ochava (largo del bisel, ángulos iguales) por "
               "defecto: polilíneas, lado elegido, Distancia o Ángulo, "
               "Polilínea entera, Múltiple; conserva capa y vínculo con QGIS.",
               cambia_programa=True),
        Modulo("bloques", "Bloques: BLOQUE mejorado y edición en el lugar",
               "BLOQUE: objetos resaltados, punto base con referencias, vista previa y "
               "confirmación. INSERT con vista previa y el bloque siguiendo al cursor. "
               "Doble clic sobre un bloque para editarlo en el lugar.",
               cambia_programa=True),
        Modulo("texto", "Texto como AutoCAD (TEXTO / DT)",
               "El 1er punto ubica el texto, el 2º da la altura y el 3º la dirección, con "
               "línea elástica y el valor junto al cursor. Al terminar, los textos quedan "
               "elegidos para retocarlos en la paleta Properties.", cambia_programa=True),
        Modulo("estirar", "Estirar al instante y con vista previa (ESTIRA / S)",
               "Mientras se elige el segundo punto se ven los objetos estirados y lo "
               "atrapado entero sigue al cursor; al hacer clic el resultado queda en el "
               "momento, sin «Regenerando...».", cambia_programa=True),
        Modulo("partir", "Partir en punto (PARTEENPUNTO)",
               "Corta un objeto en un punto elegido con referencias (intersección, "
               "punto final, medio...). Muestra los dos pedazos antes del clic."),
        Modulo("rumbos", "Poligonal por rumbos (RUMBOS / RB)",
               "La orden RUMBOS de QGIS: tramo base A-B y cada tramo distancia<ángulo "
               "(interior o deflexión; también 30dI/30dD, rumbos N45d30'E y '<<'). "
               "Polilínea o una línea por tramo; Cerrar, desHacer; longitud y acumulado "
               "en la línea de comandos."),
        Modulo("unir_poligonos", "UNIR (J) con polígonos, como Combinar objetos espaciales de QGIS",
               "Con dos o más polígonos (polilíneas cerradas, círculos), UNIR deja en uno "
               "los que se tocan, con los datos del de mayor superficie; rellena los huecos "
               "encerrados entre ellos (no los que ya tenía cada uno) y deja aparte los "
               "grupos aislados. Al final pregunta: capa nueva «combinados de <capa>» o "
               "modificar la original. Con líneas, UNIR queda como el de IngeCAD.",
               cambia_programa=True),
        Modulo("sombreado", "Sombreado Custom (HATCH)",
               "En la ventana Hatch, la categoría Custom: líneas simples paralelas a una "
               "dirección dada con dos puntos (dobles: paralelas y perpendiculares), separación, origen, color de las líneas, "
               "color de fondo y grosor; o sólo el color de fondo, sin líneas. Varias áreas "
               "en un sombreado o cada una por separado, con sus islas; los arcos del borde "
               "quedan arcos. Es un HATCH común (Definido por el usuario, con fondo), que "
               "AutoCAD abre igual. TRIM corta sombreados (el clic borra esa parte) y JOIN "
               "los une si son del mismo estilo. Botón en la barra y el menú GeoCAD.",
               cambia_programa=True),
        Modulo("georref", "Imágenes georreferenciadas (GEORREF, INSERTARGEO, EXPORTARGEO, ASPECTOIMAGEN, LIMPIARPLANO)",
               "GEORREF ajusta una imagen con puntos de control, como el "
               "Georreferenciador de QGIS (Lineal, Helmert, Polinómica 1, 2 y 3, Thin "
               "Plate Spline y Proyectiva, que rehacen la imagen; .points de QGIS). INSERTARGEO inserta una imagen con archivo de mundo o GeoTIFF en "
               "su lugar. EXPORTARGEO guarda una copia con su archivo de mundo donde se "
               "elija, que QGIS abre en su lugar. Ctrl+V (o PEGARIMAGEN) pega la captura de "
               "pantalla del portapapeles con dos clics (esquinas inferior izquierda y derecha). "
               "ASPECTOIMAGEN cambia el aspecto de una imagen (fondo transparente, líneas en "
               "negativo o de un color, opacidad) en una copia; el original no se toca. "
               "LIMPIARPLANO limpia un plano antiguo escaneado (manchas de humedad, "
               "pliegues) y deja los textos legibles, en una copia; el original no se toca. "
               "El marco de las imágenes se engancha con las referencias (esquinas, medio, "
               "inserción), para ubicarlas y escalarlas desde los extremos. Recortar con "
               "los agarres (en una copia; hacia afuera se vuelve a abrir): Ctrl en una "
               "esquina, en rectángulo; Shift+Ctrl, la esquina sola; Ctrl en el medio de "
               "un lado, sólo ese lado; Alt+clic en un lado agrega una esquina."),
        Modulo("orden", "Orden de dibujo (ALFRENTE, ALFONDO)",
               "Dos botones en la barra GeoCAD, como el DRAWORDER de AutoCAD: lo "
               "elegido se dibuja encima o debajo de todo (líneas, sombreados, "
               "textos, bloques). En pantalla, lo enviado al fondo queda debajo de "
               "todo y lo traído al frente encima de todo, también entre líneas, "
               "sombreados y textos. AutoCAD respeta el orden al abrir el DXF.",
               cambia_programa=True),
        Modulo("uniones", "Uniones de los grosores en pantalla",
               "Con LWT, las esquinas de las polilíneas y las líneas que se tocan "
               "quedan unidas en inglete, sin la muesca de cada vértice, en el "
               "modelo y en el papel. Se ve al regenerar.",
               cambia_programa=True),
        Modulo("seleccion", "Selección estilo AutoCAD (SEL, FILTRO; W, C, WP, CP, F...)",
               "En cualquier «Designar objetos» (BORRA, DESPLAZA...) se escriben las "
               "opciones de AutoCAD: W, C, WP, CP, F, ALL, L, P, R, A, U (o V, PV, PC, B, "
               "TODO, UL, E, H) y FI (filtro). Órdenes SEL y FILTRO (FI): filtros de "
               "selección por tipo, capa, color, medidas, textos y datos de QGIS. "
               "La línea de comandos deja de autocompletar.",
               cambia_programa=True),
        Modulo("igualar", "Igualar propiedades (IGUALARPROP / MA)",
               "Como el MATCHPROP de AutoCAD: el objeto de origen queda resaltado con su "
               "color y más grueso; los destinos se eligen con clic, ventana o W, C, WP, "
               "CP, F, ALL, L, P, R, U, FI, y cada uno se ve al momento con sus "
               "propiedades nuevas. R y U los devuelven a como estaban.",
               requiere="seleccion", cambia_programa=True),
        Modulo("propiedades", "Propiedades en masa (paleta Properties)",
               "Con varios objetos seleccionados, la paleta Properties (Ctrl+1) deja "
               "cambiar en todos a la vez lo propio de su tipo (altura de texto, radio, "
               "escala de bloque...), los atributos de los bloques, y muestra largo y "
               "área totales. Al editar un texto, su formato va a la paleta y sobre el "
               "texto queda sólo la regla.", cambia_programa=True),
        Modulo("papel", "Espacio papel como AutoCAD (escala de la hoja)",
               "La presentación respeta la escala de su configuración de página: "
               "con 1 mm = 0,001 unidades (m) la hoja se dibuja en metros, la ventana "
               "a 1:100 (1/100XP) muestra 100 m en 1000 mm y se imprime así. Las "
               "presentaciones nuevas de un dibujo en metros nacen con 1 mm = 0,001. "
               "GRILLAHOJA (botón en la barra Ventanas gráficas): grilla milimetrada "
               "de la hoja, casi invisible y que no se imprime.",
               cambia_programa=True),
        Modulo("impresion", "Vista previa y plumas (VISTAPREVIA, PLUMAS)",
               "VISTAPREVIA muestra la presentación como sale impresa (hoja, escalas, "
               "plumas) con zoom e Imprimir. PLUMAS edita la tabla de plumas .ctb como "
               "AutoCAD (color 1 Rojo, 2 Amarillo... -> color de impresión, grosor, "
               "tramado). En Page Setup suma Editar... y Vista previa... junto a la "
               "tabla de plumas.", cambia_programa=True),
        Modulo("cotas", "Cotas para el papel (CREAR COTA)",
               "CREAR COTA arma un estilo de cota con la escala del papel, la letra, "
               "la altura en mm de hoja, los decimales y la cabecera (p. ej. "
               "«Acot-100-6mm»). Los botones de medir (lineal, alineada, angular) "
               "acotan con él y cada cota cae en su capa «COTAS Acot-100-6mm».",
               cambia_programa=True),
        Modulo("tablas", "Tablas: Pegar tabla (PEGARTABLA)",
               "Pega lo copiado en GenOffice, Calc, Excel o la tabla de atributos de QGIS: "
               "reconoce de dónde viene. Como tabla, con el formato de la planilla (anchos, "
               "combinadas, letras, colores y espesor de los bordes), ubicada con dos puntos "
               "que le dan la escala, en el modelo o en el papel; o como dibujo y textos "
               "(la geometría de QGIS en su lugar, con rótulos)."),
        Modulo("pegar_lugar", "Pegar en el lugar (PEGARORIG, Ctrl+Alt+V)",
               "En el menú Edit, debajo de Paste: pega lo copiado (Ctrl+C) en IngeCAD o en "
               "QGIS en sus mismas coordenadas, con su capa, color, tipo y grosor. Si el dibujo "
               "no tiene sistema de coordenadas toma el de QGIS. Al copiar en IngeCAD, lo "
               "copiado queda también listo para pegarlo en el lugar en QGIS.",
               cambia_programa=True),
        Modulo("intercambio", "Intercambio: sistema de coordenadas, Importar y Exportar SHP",
               "Menú GeoCAD > Sistema de coordenadas (SISTEMAGEO declara en qué sistema está "
               "el dibujo, sin mover nada; REPROYECTAR lo convierte a otro con PROJ), "
               "Importar > SHP (uno o varios, llevados al sistema del dibujo, con sus "
               "atributos en cada objeto) y Exportar > SHP (por capa y tipo o por tipo con "
               "LAYER, en el sistema del dibujo u otro, con .prj)."),
        Modulo("dwg", "Control de los DWG al guardar",
               "IngeCAD revisa cada DWG que guarda. GeoCAD descarta las falsas alarmas "
               "conocidas de LibreDWG (bordes de sombreados con Y = 0 y estilos de vista "
               "de AutoCAD 2013+, en planos viejos de AutoCAD) sólo cuando el dibujo las explica, y muestra en español los "
               "errores que quedan, con su texto. Los colores RGB pasan al más parecido de los "
               "255 del DWG 2000 (antes se perdían y el plano quedaba negro)."),
        Modulo("googleearth", "Google Earth: captura georreferenciada y mosaico",
               "Captura georreferenciada de lo que se ve en Google Earth Pro, en planas, desde "
               "el menú GeoCAD > Google Earth: «Traer imagen de Google Earth...» abre y enlaza "
               "Google Earth y la ventanita «GeoCAD Yaguareté» con el botón CAPTURAR "
               "(Ctrl+Alt+G con Google Earth al frente), calidad Pantalla, Mosaico (una sola "
               "imagen hecha de varias capturas más cercanas) o Lo que veo, GeoTIFF, PNG+PGW o "
               "JPG+JGW en una carpeta común a IngeCAD y QGIS. «Enviar a Google Earth...» manda "
               "lo seleccionado, lo que se ve o las capas elegidas. Apagado no queda rastro: sin "
               "enlace en Google Earth ni atajo.", requiere="georref"),
        Modulo("referencias", "Perpendicular y Apparent Intersection con guías de puntos",
               "Con Perpendicular o Apparent Intersection (Mayús + clic derecho, PER o APP): "
               "detenerse medio segundo sobre una línea la toma, y la línea se prolonga con "
               "trazo de puntos hasta el punto flotante (el pie, el cruce aparente) donde va "
               "el clic. Apparent Intersection deja de estar en gris.",
               cambia_programa=True),
        Modulo("angulos_relativos", "Ángulos relativos al tramo anterior",
               "En LÍNEA y POLILÍNEA, @d<ángulo es el ángulo interior, antihorario "
               "(180 = recto), como en Dibujo CAD.", cambia_programa=True),
        Modulo("teclado", "Teclado siempre a la línea de comandos",
               "Lo que se escribe (letras, números, @, <, coma) va a la línea de comandos "
               "aunque el foco esté en el panel de capas, una barra o la paleta Properties, "
               "o recién se cerró un diálogo, como en AutoCAD: no hace falta "
               "hacer clic en ella. Intro, Retroceso y Espacio, si ya hay algo escrito; Esc, "
               "también con un comando en marcha. No se toca en campos de texto, la tabla "
               "de atributos, diálogos ni con Ctrl o Alt.",
               cambia_programa=True),
        Modulo("agarres", "Agarres de vértices",
               "Con un agarre tomado se puede escribir el punto: @dx,dy, @d<ángulo, una "
               "coordenada o una distancia hacia el cursor, y Mayús + botón derecho abre el menú "
               "de referencias. Mayús + clic marca varios agarres, "
               "que se mueven juntos; Ctrl + clic en el agarre del medio de una polilínea agrega "
               "un vértice, y Supr borra los marcados. Los objetos designados con un agarre en "
               "el mismo lugar se mueven juntos. Apagado, los agarres quedan como en IngeCAD.",
               cambia_programa=True),
    ),
    "qgis": (
        Modulo("puente", "Puente con IngeCAD",
               "Envía capas a IngeCAD y las recarga cuando IngeCAD guarda."),
        Modulo("dibujo", "Dibujo CAD",
               "Línea de comandos, barras Dibujo, Edición y Texto CAD, PROPIEDADES y UNIDADES "
               "(antes el complemento Dibujo CAD 16.3)."),
        Modulo("bloques", "Bloques CAD",
               "BLOQUE, INSERT, WBLOQUE y LIMPIA, con su barra.", requiere="dibujo"),
        Modulo("boton_derecho", "Botón derecho = Enter",
               "Con Desplazar, Identificar, Seleccionar y otras herramientas de QGIS que "
               "no dibujan, el clic derecho sobre el mapa acepta lo escrito en la línea de "
               "comandos o repite el último comando, como con las de GeoCAD. Agregar "
               "entidad, Vértices y Medir conservan el suyo. Ctrl + botón derecho muestra "
               "el menú de QGIS.", requiere="dibujo", cambia_programa=True),
        Modulo("teclado", "Teclado siempre a la línea de comandos",
               "Lo que se escribe (letras, números, @, <, coma) va a la línea de comandos "
               "aunque el foco esté en el panel de capas, una barra o el mapa con otra "
               "herramienta, o recién se cerró un diálogo, como en AutoCAD: no hace falta "
               "hacer clic en ella. Intro, Retroceso y Espacio, si ya hay algo escrito; Esc, "
               "también con un comando en marcha. No se toca en campos de texto, la tabla "
               "de atributos, diálogos ni con Ctrl o Alt; con la Digitalización avanzada "
               "de QGIS prendida, las letras sobre el mapa quedan para QGIS.",
               requiere="dibujo", cambia_programa=True),
        Modulo("cursor_geocad", "Cursor de GeoCAD por defecto",
               "El cursor de GeoCAD queda activo al abrir QGIS y al abrir o crear un proyecto; "
               "la herramienta que elegís a propósito se respeta. Esc deselecciona todas las "
               "capas, también con el foco en el panel de capas, y con Desplazar, las de acercar, "
               "Identificar, Seleccionar o Vértices vuelve al cursor. Con este cursor el botón "
               "izquierdo designa: el mapa se mueve con el botón del medio o la rueda. Agregar "
               "entidad y Medir conservan su Esc.",
               requiere="dibujo", cambia_programa=True),
        Modulo("apilados", "Objetos tapados (clic repetido)",
               "Con objetos superpuestos en la capa activa, cada clic en el mismo punto pasa al "
               "objeto siguiente y lo resalta encima de todo, sin tocar los datos ni el estilo de "
               "la capa. Con el cursor en reposo y al designar objetos (BORRA, DESPLAZA...). "
               "Mayús + clic quita el designado, aunque esté tapado.",
               requiere="dibujo", cambia_programa=True),
        Modulo("agarres", "Agarres de vértices",
               "Con la capa en edición, lo designado con el cursor de GeoCAD muestra agarres. Clic en uno y se mueve con "
               "las referencias, F3, F8 y lo escrito (@dx,dy, @d<ángulo o una distancia). "
               "Mayús + clic marca varios, el agarre del medio de un tramo agrega un vértice y "
               "Supr borra los marcados. Con la edición topológica de QGIS, también cambian los "
               "objetos que comparten el vértice. Los cambios quedan en la edición de la capa, "
               "con deshacer, hasta guardarlos.",
               requiere="dibujo", cambia_programa=True),
        # 3.60.6: apagado de fábrica, como Capas: sus pestañas son una barra más
        Modulo("papel", "Espacio papel",
               "Presentaciones, VENTANAS, BLOQVENT y TRAZAR, con las pestañas Modelo / "
               "Presentaciones.", requiere="dibujo", defecto=False),
        # 3.60.6: apagado de fábrica (Fernando, 01/11/2026: «trabajar con la herramienta
        # capas de GeoCAD debería ser algo opcional»; al instalar, a la vista sólo la
        # línea de comandos)
        Modulo("capas", "Capas CAD (Layer Properties)",
               "Administrador de capas estilo AutoCAD con LAYER_CODE (antes Layer Properties 6.7).",
               defecto=False),
        Modulo("referencias", "Referencias a objetos con Shift + clic derecho",
               "Al digitalizar líneas, polilíneas o polígonos (Dibujo de GeoCAD o herramientas de QGIS), "
               "Shift + clic derecho despliega el menú de referencias de IngeCAD (From, Mid "
               "Between 2 Points, Endpoint, Midpoint, Intersection, Apparent Intersection, Extension, Center, "
               "Geometric Center, Quadrant, Tangent, Perpendicular, Parallel, Node, Insertion, "
               "Nearest, Origin, None) para el punto siguiente, como en AutoCAD. Perpendicular y "
               "Apparent Intersection prolongan las líneas con trazo de puntos.",
               cambia_programa=True),
        Modulo("pegar_lugar", "Pegar en el lugar (PEGARORIG, Ctrl+Alt+V)",
               "En el menú Edición, debajo de Pegar objetos espaciales: pega en la capa activa "
               "lo copiado (Ctrl+C) en IngeCAD o en QGIS en sus mismas coordenadas, con su capa "
               "CAD (LAYER_CODE), color, tipo y grosor. Si el proyecto no tiene sistema de "
               "coordenadas toma el del dibujo. El Ctrl+C de QGIS deja lo copiado listo para "
               "pegarlo en el lugar en IngeCAD.", cambia_programa=True),
        Modulo("recuperar_shp", "RECUPERAR: SHP dañados",
               "Al arrastrar, agregar o abrir en un proyecto un SHP dañado (o que QGIS abre a "
               "medias), ofrece rescatarlo en una copia <nombre>_recuperado con un informe de lo "
               "que se perdió; el original no se toca. Apagado, la orden RECUPERAR sigue en el "
               "menú GeoCAD.", cambia_programa=True),
        Modulo("capa_seleccion", "Crear capa a partir de elementos seleccionados",
               "En el menú Vectorial y en el clic derecho sobre la capa, antes de Duplicar capa: "
               "de cada capa elegida con selección sale una capa nueva, con su estilo, que "
               "muestra sólo esos elementos. Es un filtro: no crea archivos ni escribe en la fuente."),
        Modulo("tablas", "Tablas: Pegar tabla en las composiciones",
               "Botón «Pegar tabla» en la ventana de cada composición (y en el menú GeoCAD): "
               "pega lo copiado en GenOffice, Calc, Excel o la tabla de atributos de QGIS como "
               "tabla de QGIS con el formato de la planilla (anchos, combinadas, letras, "
               "colores), ubicada con dos puntos: la esquina inferior derecha sigue al cursor."),
        Modulo("imagen_base", "Imagen base en las presentaciones",
               "Barra de tres botones en la ventana de cada composición: desplaza la imagen "
               "(teselas XYZ como Google Earth, o un ráster) por debajo de las capas vectoriales, la bloquea en la "
               "posición lograda y guarda el recorte como GeoTIFF con la nueva georreferencia."),
        Modulo("googleearth", "Google Earth: captura georreferenciada y mosaico",
               "Captura georreferenciada de lo que se ve en Google Earth Pro, en planas, desde "
               "el menú GeoCAD > Google Earth: ventanita «GeoCAD Yaguareté» con el botón CAPTURAR "
               "(Ctrl+Alt+G con Google Earth al frente), calidad Pantalla o Mosaico (una sola "
               "imagen hecha de varias capturas más cercanas), GeoTIFF, PNG+PGW o JPG+JGW en una "
               "carpeta común a IngeCAD y QGIS. Apagado no queda rastro: sin enlace en Google "
               "Earth ni atajo."),
    ),
}


def archivo() -> Path:
    return Path.home() / ".config" / "geocad" / "modulos.json"


def catalogo(programa: str):
    return CATALOGO[programa]


def _leer() -> dict:
    try:
        data = json.loads(archivo().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def elegido(programa: str) -> bool:
    """¿Ya se eligieron los módulos de este programa (al instalar)?"""
    return isinstance(_leer().get(programa), dict)


#: lo que se podía elegir en GeoCAD 2.0.0, que todavía no registraba los vistos
_VISTOS_2_0 = {"ingecad": {"puente", "datos", "boton_derecho", "angulos_relativos"},
               "qgis": {"puente"}}


def _vistos(data: dict, programa: str) -> set:
    """Módulos que ya estaban disponibles cuando se eligió."""
    reg = data.get("_vistos")
    if isinstance(reg, dict) and isinstance(reg.get(programa), list):
        return set(reg[programa])
    return set(_VISTOS_2_0.get(programa, ()))


def nuevos(programa: str) -> list:
    """Módulos que llegaron con una versión nueva después de la elección: se
    ofrecen con su valor por defecto (no quedan apagados por una elección
    hecha cuando todavía no existían)."""
    data = _leer()
    if not isinstance(data.get(programa), dict):
        return []
    vistos = _vistos(data, programa)
    return [m.clave for m in CATALOGO[programa] if m.disponible and m.clave not in vistos]


def aceptar_nuevos(programa: str) -> dict:
    """Los módulos nuevos quedan con su valor por defecto y ya no son nuevos."""
    por_defecto = {m.clave: m.defecto for m in CATALOGO[programa] if m.clave in nuevos(programa)}
    return guardar(programa, por_defecto)


def estado(programa: str) -> dict:
    """{clave: bool} con todos los módulos del catálogo. Los que no se
    eligieron todavía toman su valor por defecto; los no disponibles, False."""
    data = _leer()
    guardado = data.get(programa) or {}
    nuevos_ = set(nuevos(programa))
    out = {}
    for m in CATALOGO[programa]:
        if not m.disponible:
            valor = False
        elif m.clave in nuevos_:
            valor = m.defecto
        else:
            valor = guardado.get(m.clave, m.defecto)
        out[m.clave] = bool(valor)
    for m in CATALOGO[programa]:
        if m.requiere and not out.get(m.requiere, False):
            out[m.clave] = False
    return out


def activo(programa: str, clave: str) -> bool:
    return estado(programa).get(clave, False)


def guardar(programa: str, valores: dict) -> dict:
    """Guarda la elección (sólo las claves del catálogo) de forma atómica,
    sin tocar la del otro programa. Devuelve el estado resultante."""
    claves = {m.clave for m in CATALOGO[programa]}
    data = _leer()
    actual = dict(data.get(programa) or {})
    for k, v in valores.items():
        if k in claves:
            actual[k] = bool(v)
    data[programa] = actual
    reg = data.get("_vistos") if isinstance(data.get("_vistos"), dict) else {}
    reg[programa] = sorted(m.clave for m in CATALOGO[programa] if m.disponible)
    data["_vistos"] = reg
    path = archivo()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".modulos-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    _reemplazar(tmp, path)
    return estado(programa)


def poner(programa: str, clave: str, valor: bool) -> dict:
    return guardar(programa, {clave: valor})


def resumen(programa: str) -> str:
    """Una línea: qué está activo (para «Acerca de» y la línea de comandos)."""
    est = estado(programa)
    nombres = [m.nombre for m in CATALOGO[programa] if est.get(m.clave)]
    return ", ".join(nombres) if nombres else "ningún módulo activo"
