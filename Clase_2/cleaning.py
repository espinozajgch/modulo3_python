from __future__ import annotations

import re
import pandas as pd

# Columnas que son texto por definición y no deben intentar convertirse a numérico
_COLS_TEXTO = {"player_name", "team", "position", "nationality", "foot"}


# ---------------------------------------------------------------------------
# Funciones auxiliares (bloques de limpieza)
# ---------------------------------------------------------------------------

def eliminar_columnas(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """
    Elimina columnas específicas de un DataFrame.

    Args:
        df: DataFrame original.
        columnas: Lista de nombres de columnas a eliminar.

    Returns:
        DataFrame con las columnas eliminadas.
    """
    # Crear una copia del DataFrame para preservar los datos originales
    df_copia = df.copy()
    print(f"Columnas antes de eliminar: {df_copia.columns.tolist()}")

    # Eliminar las columnas especificadas
    df_copia = df_copia.drop(columns=columnas, errors='ignore')
    print(f"Columnas eliminadas: {columnas}")
    print(f"Columnas restantes: {df_copia.columns.tolist()}")

    return df_copia

def normalizar_columnas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte los nombres de columna a snake_case limpio:
    - Minúsculas y sin espacios.
    - Reemplaza saltos de línea, barras, guiones y comas por '_'.
    - Elimina caracteres especiales: %, (, ), ', ", .
    - Colapsa múltiples '_' seguidos en uno solo.
    - Elimina '_' al inicio y al final.
    """
    df = df.copy()
    def _limpiar(col: str) -> str:
        col = col.strip().lower()
        col = col.replace("%", "pct")                # % → pct (antes de limpiar)
        col = re.sub(r"[\n\r/\-,]", "_", col)       # separadores → _
        col = re.sub(r"[()'\".·]", "", col)          # caracteres a eliminar
        col = col.replace(" ", "_")
        col = re.sub(r"_+", "_", col)                # múltiples _ → uno
        col = col.strip("_")
        return col
    df.columns = [_limpiar(col) for col in df.columns]
    return df


def eliminar_duplicados(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas exactamente duplicadas y reinicia el índice."""
    return df.drop_duplicates().reset_index(drop=True)


def eliminar_columnas_nulas(df: pd.DataFrame, umbral: float = 50.0) -> pd.DataFrame:
    """
    Elimina columnas cuyo porcentaje de valores nulos supere `umbral` (%).
    Por defecto descarta columnas con más del 50 % de nulos.
    """
    pct_nulos = df.isna().sum() / len(df) * 100
    cols_eliminar = pct_nulos[pct_nulos > umbral].index.tolist()
    if cols_eliminar:
        print(f"  [eliminar_columnas_nulas] Eliminadas: {cols_eliminar}")
    return df.drop(columns=cols_eliminar)


def convertir_porcentajes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte columnas con valores tipo '42,5%' o '42.5%' a float decimal (0.425).
    Solo actúa sobre columnas de tipo object que no estén en _COLS_TEXTO.
    """
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        if col in _COLS_TEXTO:
            continue
        serie = df[col].astype(str).str.strip()
        if serie.str.contains("%").any():
            df[col] = (
                pd.to_numeric(
                    serie.str.replace("%", "", regex=False).str.replace(",", ".", regex=False),
                    errors="coerce",
                )
                / 100
            )
    return df


def convertir_numericos(df: pd.DataFrame) -> pd.DataFrame:
    """
    Intenta convertir columnas object (no en _COLS_TEXTO) a numérico.
    Sustituye comas decimales por puntos antes de intentar la conversión.
    Solo sobreescribe la columna si al menos un valor pudo convertirse.
    """
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        if col in _COLS_TEXTO:
            continue
        serie_limpia = df[col].astype(str).str.strip().str.replace(",", ".", regex=False)
        numerica = pd.to_numeric(serie_limpia, errors="coerce")
        if numerica.notna().any():
            df[col] = numerica
    return df


def normalizar_texto_utf8(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza las columnas de texto restantes a UTF-8 (elimina caracteres raros)."""
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = (
            df[col]
            .astype(str)
            .str.normalize("NFKD")
            .str.encode("utf-8", errors="ignore")
            .str.decode("utf-8")
            .str.strip()
        )
    return df


def rellenar_nulos(df: pd.DataFrame, valor_str: str = "-", valor_num: float = 0.0) -> pd.DataFrame:
    """
    Rellena los valores nulos según el tipo de cada columna:
    - Columnas numéricas  → `valor_num` (por defecto 0).
    - Columnas de texto   → `valor_str` (por defecto "-").

    Parámetros
    ----------
    valor_str : Valor con el que rellenar columnas object/string.
    valor_num : Valor con el que rellenar columnas numéricas.
    """
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].fillna(valor_num)
        else:
            df[col] = df[col].fillna(valor_str)
    return df


def reemplazar_caracteres(
    df: pd.DataFrame,
    caracteres: list[str] | str,
    columnas: list[str] | None = None,
) -> pd.DataFrame:
    """
    Reemplaza uno o varios caracteres/cadenas en las columnas indicadas por el
    valor neutro adecuado al tipo de cada columna:
    - Columnas numéricas → NaN (para que luego `rellenar_nulos` ponga 0 o el
      valor que corresponda).
    - Columnas de texto  → cadena vacía "".

    Parámetros
    ----------
    caracteres : Cadena o lista de cadenas a eliminar/reemplazar.
    columnas   : Lista de nombres de columna donde aplicar la operación.
                 Si es None se aplica a todas las columnas.

    Ejemplo
    -------
    >>> df = reemplazar_caracteres(df, ["-", "N/A", "—"])
    >>> df = reemplazar_caracteres(df, "%", columnas=["eficiencia", "pct_pases"])
    """
    df = df.copy()
    if isinstance(caracteres, str):
        caracteres = [caracteres]

    cols = columnas if columnas is not None else df.columns.tolist()

    for col in cols:
        if col not in df.columns:
            continue
        es_numerica = pd.api.types.is_numeric_dtype(df[col])
        for char in caracteres:
            if es_numerica:
                # En columnas numéricas convertimos el carácter a NaN
                df[col] = df[col].replace(char, pd.NA)
            else:
                # En columnas de texto eliminamos el carácter
                df[col] = df[col].astype(str).str.replace(char, "", regex=False)

    return df


# ---------------------------------------------------------------------------
# Análisis de calidad post-limpieza
# ---------------------------------------------------------------------------

def detectar_outliers_iqr(
    df: pd.DataFrame,
    columna: str,
    factor: float = 1.5,
) -> pd.DataFrame:
    """
    Detecta outliers en una columna numérica usando el método IQR.

    En football analytics, un outlier puede ser un error de datos o un jugador
    genuinamente diferencial. Ambos casos merecen revisión manual.

    Parámetros
    ----------
    columna : Nombre de la columna numérica a analizar.
    factor  : Multiplicador del IQR (1.5 = estándar, 3.0 = solo extremos).

    Retorna
    -------
    DataFrame con los jugadores outlier ordenados de mayor a menor, con las
    columnas `iqr_lower_limit` e `iqr_upper_limit` añadidas.
    """
    if columna not in df.columns:
        raise ValueError(f"La columna '{columna}' no existe en el DataFrame.")

    serie = pd.to_numeric(df[columna], errors="coerce").dropna()
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - factor * iqr
    upper = q3 + factor * iqr

    mask_alto = df[columna] > upper
    mask_bajo = df[columna] < lower
    outliers = df[mask_alto | mask_bajo].copy()
    outliers["iqr_lower_limit"] = round(lower, 3)
    outliers["iqr_upper_limit"] = round(upper, 3)
    outliers["tipo_outlier"] = outliers[columna].apply(
        lambda v: "ALTO" if v > upper else "BAJO"
    )

    n_alto = mask_alto.sum()
    n_bajo = mask_bajo.sum()
    print(
        f"[detectar_outliers_iqr] '{columna}': "
        f"Q1={q1:.3f}  Q3={q3:.3f}  IQR={iqr:.3f}  "
        f"Límites=[{lower:.3f}, {upper:.3f}]  "
        f"Outliers: {len(outliers)} (ALTO={n_alto}, BAJO={n_bajo})"
    )
    return outliers.sort_values(columna, ascending=False)


def tratar_outliers_iqr(
    df: pd.DataFrame,
    columna: str,
    metodo: str = "cap",
    factor: float = 1.5,
) -> pd.DataFrame:
    """
    Aplica un tratamiento a los outliers detectados por IQR.

    Métodos disponibles
    -------------------
    "cap"      : Reemplaza el valor outlier por el límite IQR más cercano
                 (winsorización). Conserva todos los jugadores, solo acota
                 los valores extremos. Recomendado para modelos estadísticos.
    "eliminar" : Elimina las filas con valores outlier. Útil si el outlier
                 es un error de carga confirmado.
    "nulo"     : Reemplaza el valor outlier por NaN. Permite que el paso
                 rellenar_nulos() del pipeline lo gestione después.

    Cuándo usar cada uno
    --------------------
    - Rankings / visualizaciones → no tratar (conservar el outlier, es la historia)
    - Correlaciones / regresión  → "cap" (winsorize)
    - Error de dato confirmado   → "eliminar"
    - Pipeline con imputación    → "nulo"

    Parámetros
    ----------
    columna : Columna a tratar.
    metodo  : "cap", "eliminar" o "nulo".
    factor  : Multiplicador del IQR (default 1.5).

    Retorna
    -------
    DataFrame con el tratamiento aplicado.
    """
    if columna not in df.columns:
        raise ValueError(f"La columna '{columna}' no existe en el DataFrame.")
    if metodo not in ("cap", "eliminar", "nulo"):
        raise ValueError(f"Método '{metodo}' no válido. Usa 'cap', 'eliminar' o 'nulo'.")

    serie = pd.to_numeric(df[columna], errors="coerce").dropna()
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - factor * iqr
    upper = q3 + factor * iqr

    df = df.copy()
    mask_alto = df[columna] > upper
    mask_bajo = df[columna] < lower
    n_tratados = (mask_alto | mask_bajo).sum()

    if metodo == "cap":
        df.loc[mask_alto, columna] = round(upper, 3)
        df.loc[mask_bajo, columna] = round(lower, 3)
    elif metodo == "eliminar":
        df = df[~(mask_alto | mask_bajo)].reset_index(drop=True)
    elif metodo == "nulo":
        df.loc[mask_alto | mask_bajo, columna] = pd.NA

    print(
        f"[tratar_outliers_iqr] '{columna}' | método='{metodo}' | "
        f"Límites=[{lower:.3f}, {upper:.3f}] | Tratados: {n_tratados}"
    )
    return df


# ---------------------------------------------------------------------------
# Función principal
# ---------------------------------------------------------------------------

def get_cleaned_df(
    df: pd.DataFrame,
    umbral_nulos: float = 50.0,
    rellenar: bool = True,
    valor_str: str = "-",
    valor_num: float = 0.0,
) -> pd.DataFrame:
    """
    Pipeline de limpieza estándar. Aplica en orden:
      1. Normalizar nombres de columna (snake_case sin caracteres especiales).
      2. Eliminar filas duplicadas.
      3. Eliminar columnas con > `umbral_nulos` % de nulos.
      4. Convertir columnas con porcentajes a decimal. (Conversión de porcentaje a proporción)
      5. Convertir columnas numéricas que llegaron como string.
      6. Normalizar texto restante a UTF-8.
      7. Rellenar NaN según tipo de columna (si `rellenar=True`).

    Parámetros
    ----------
    umbral_nulos : Porcentaje máximo de nulos permitido por columna (default 50).
    rellenar     : Si True, rellena NaN automáticamente al final del pipeline.
    valor_str    : Valor para NaN en columnas de texto (default "-").
    valor_num    : Valor para NaN en columnas numéricas (default 0).
    """
    print("=== Iniciando limpieza de datos ===")
    df = normalizar_columnas(df)
    df = eliminar_duplicados(df)
    df = eliminar_columnas_nulas(df, umbral=umbral_nulos)
    df = convertir_porcentajes(df)
    df = convertir_numericos(df)
    df = normalizar_texto_utf8(df)

    if rellenar:
        df = rellenar_nulos(df, valor_str=valor_str, valor_num=valor_num)
    
    print(f"  Dimensiones finales: {df.shape}")
    print("=== Limpieza completada ===")
    print("Dimensiones del dataset:", df.shape)
    return df
