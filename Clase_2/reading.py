"""
reading.py
----------
Utilidades para lectura de archivos con detección automática de formato.
Formatos soportados: CSV, Excel (.xlsx / .xls), XML, JSON.
"""
from __future__ import annotations

import os
import json
import csv
import xml.etree.ElementTree as ET

try:
    import pandas as pd
    _PANDAS_AVAILABLE = True
except ImportError:
    _PANDAS_AVAILABLE = False


# ---------------------------------------------------------------------------
# Lectores individuales
# ---------------------------------------------------------------------------

def leer_csv(ruta: str, sep: str = ",", encoding: str = "utf-8", **kwargs):
    """
    Lee un archivo CSV y devuelve un DataFrame (si pandas está disponible)
    o una lista de diccionarios.

    Parámetros
    ----------
    ruta      : Ruta al archivo.
    sep       : Separador de columnas (por defecto ',').
    encoding  : Codificación del archivo (por defecto 'utf-8').
    **kwargs  : Argumentos adicionales para pandas.read_csv o csv.DictReader.
    """
    if _PANDAS_AVAILABLE:
        return pd.read_csv(ruta, sep=sep, encoding=encoding, **kwargs)

    with open(ruta, newline="", encoding=encoding) as f:
        reader = csv.DictReader(f, delimiter=sep)
        return list(reader)


def leer_excel(ruta: str, hoja=0, **kwargs):
    """
    Lee un archivo Excel (.xlsx / .xls) y devuelve un DataFrame.
    Requiere pandas y openpyxl (o xlrd para archivos .xls).

    Parámetros
    ----------
    ruta  : Ruta al archivo.
    hoja  : Nombre o índice de la hoja (por defecto la primera).
    **kwargs : Argumentos adicionales para pandas.read_excel.
    """
    if not _PANDAS_AVAILABLE:
        raise ImportError(
            "pandas es necesario para leer archivos Excel. "
            "Instálalo con: pip install pandas openpyxl"
        )
    return pd.read_excel(ruta, sheet_name=hoja, **kwargs)


def leer_json(ruta: str, encoding: str = "utf-8", **kwargs):
    """
    Lee un archivo JSON y devuelve:
    - Un DataFrame si pandas está disponible y el contenido es tabular.
    - Un dict / list de Python en caso contrario.

    Parámetros
    ----------
    ruta     : Ruta al archivo.
    encoding : Codificación del archivo (por defecto 'utf-8').
    **kwargs : Argumentos adicionales para pandas.read_json.
    """
    if _PANDAS_AVAILABLE:
        try:
            return pd.read_json(ruta, encoding=encoding, **kwargs)
        except ValueError:
            pass  # Contenido no tabular → fallback a json nativo

    with open(ruta, encoding=encoding) as f:
        return json.load(f)


def leer_xml(ruta: str, etiqueta_fila: str = None, fuente: str = None, encoding: str = "utf-8"):
    """
    Lee un archivo XML.

    Parámetros
    ----------
    ruta         : Ruta al archivo.
    etiqueta_fila: Tag XML que representa cada fila/registro (modo genérico).
                   Si se omite se devuelve el árbol completo.
    fuente       : Proveedor/formato específico. Usa "f24" para archivos Opta F24.
    encoding     : Codificación del archivo (por defecto 'utf-8').
    """
    if fuente == "f24":
        return _leer_f24(ruta)

    tree = ET.parse(ruta)
    root = tree.getroot()

    if etiqueta_fila is None:
        return tree

    registros = []
    for elemento in root.iter(etiqueta_fila):
        fila = dict(elemento.attrib)
        for hijo in elemento:
            fila[hijo.tag] = hijo.text
        registros.append(fila)

    if _PANDAS_AVAILABLE:
        return pd.DataFrame(registros)

    return registros


def _leer_f24(ruta: str):
    """
    Parser dedicado para archivos Opta F24 (event details).

    Estructura XML esperada:
        <Games timestamp="...">
          <Game id="..." home_team_name="..." away_team_name="..." ...>
            <Event id="..." event_id="..." type_id="..." period_id="..."
                   min="..." sec="..." team_id="..." player_id="..."
                   outcome="..." x="..." y="..." timestamp="..." ...>
              <Q id="..." qualifier_id="..." value="..." />
              ...
            </Event>
          </Game>
        </Games>

    Retorna
    -------
    DataFrame donde cada fila es un evento del partido.
    Columnas principales:
        id, event_id, type_id, period_id, min, sec, team_id, player_id,
        outcome, x, y, timestamp, last_modified, assist, keypass, version
        + metadatos del partido prefijados con "game_"
        + columna "qualifiers": dict {qualifier_id (int): value}

    Los eventos se ordenan por period_id → min → sec → timestamp.
    """
    tree = ET.parse(ruta)
    root = tree.getroot()

    game_el = root.find("Game")
    if game_el is None:
        raise ValueError(
            f"No se encontró el elemento <Game> en '{ruta}'. "
            "Verifica que sea un archivo Opta F24 válido."
        )

    game_meta = {f"game_{k}": v for k, v in game_el.attrib.items()}

    _INT_COLS = {
        "id", "event_id", "type_id", "period_id",
        "min", "sec", "team_id", "player_id", "outcome", "version",
    }
    _FLOAT_COLS = {"x", "y"}

    eventos = []
    for ev in game_el.findall("Event"):
        fila = dict(ev.attrib)

        # Qualifiers: {qualifier_id (int): value o True si no hay valor}
        qualifiers = {}
        for q in ev.findall("Q"):
            qid = q.get("qualifier_id")
            if qid is None:
                continue
            raw_val = q.get("value")
            qualifiers[int(qid)] = raw_val if raw_val is not None else True

        fila["qualifiers"] = qualifiers
        fila.update(game_meta)
        eventos.append(fila)

    if not _PANDAS_AVAILABLE:
        return eventos

    df = pd.DataFrame(eventos)

    for col in _INT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    for col in _FLOAT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    sort_cols = [c for c in ["period_id", "min", "sec", "timestamp"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols).reset_index(drop=True)

    return df


# ---------------------------------------------------------------------------
# Función principal con detección automática
# ---------------------------------------------------------------------------

# Mapa de extensiones → función lectora
_LECTORES = {
    ".csv": leer_csv,
    ".xlsx": leer_excel,
    ".xls": leer_excel,
    ".json": leer_json,
    ".xml": leer_xml,
}


def file_to_df(ruta: str, **kwargs):
    """
    Detecta automáticamente la extensión del archivo y lo lee con
    la función adecuada.

    Formatos soportados
    -------------------
    .csv   → leer_csv
    .xlsx  → leer_excel
    .xls   → leer_excel
    .json  → leer_json
    .xml   → leer_xml

    Parámetros
    ----------
    ruta    : Ruta completa o relativa al archivo.
    **kwargs: Argumentos adicionales que se reenvían al lector específico.

    Retorna
    -------
    DataFrame, dict, list o ElementTree según el formato del archivo.

    Ejemplo
    -------
    >>> df = file_to_df("datos/ventas.csv", sep=";")
    >>> df = file_to_df("datos/reporte.xlsx", hoja="Enero")
    >>> data = file_to_df("datos/config.json")
    >>> tree = file_to_df("datos/catalogo.xml", etiqueta_fila="producto")
    >>> df   = file_to_df("datos/f24-8-2015-123456-eventdetails.xml", fuente="f24")
    """
    if not os.path.isfile(ruta):
        raise FileNotFoundError(f"No se encontró el archivo: '{ruta}'")

    _, extension = os.path.splitext(ruta)
    extension = extension.lower()

    lector = _LECTORES.get(extension)

    if lector is None:
        extensiones_soportadas = ", ".join(_LECTORES.keys())
        raise ValueError(
            f"Formato '{extension}' no soportado. "
            f"Extensiones válidas: {extensiones_soportadas}"
        )

    print(f"[file_to_df] Leyendo '{os.path.basename(ruta)}' como {extension.upper()} ...")
    return lector(ruta, **kwargs)

def describir_estadisticas(
    df,
    columnas: list[str] | None = None,
) -> None:
    """
    Muestra un resumen estadístico de las columnas numéricas.

    Incluye count, media, desv. estándar, min, cuartiles, max y asimetría
    (skewness). Complementa `inspect_quality` con métricas de distribución.

    Parámetros
    ----------
    columnas : Lista de columnas a analizar. Si None, usa todas las numéricas.
    """
    if not _PANDAS_AVAILABLE:
        raise ImportError("pandas es necesario para describir_estadisticas.")

    df_num = df.select_dtypes(include="number")
    if columnas:
        df_num = df_num[[c for c in columnas if c in df_num.columns]]

    print(f"\n=== Estadísticas descriptivas — {df_num.shape[1]} columnas numéricas ===")
    desc = df_num.describe().T.round(3)
    desc["skewness"] = df_num.skew().round(3)

    try:
        from IPython.display import display as _display
        _display(
            desc.style
            .background_gradient(subset=["mean"], cmap="Blues")
            .format(precision=3)
        )
    except Exception:
        print(desc)


def inspect_quality(df, nombre):
    print(f"\n=== Inspección: {nombre} ===")
    print("Dimensiones del dataset:", df.shape)
    #print("Columnas:", df.columns.tolist())
    print("\nColumnas y Tipos de datos:")
    display(df.dtypes)
    print("\nValores faltantes por columna:")
    display(df.isna().sum().sort_values(ascending=False).head(20))
    print("Duplicados totales:", df.duplicated().sum())