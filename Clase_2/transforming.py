from __future__ import annotations

import pandas as pd

# ---------------------------------------------------------------------------
# Columnas que nunca tienen sentido transformar a P90:
# identificadores, atributos físicos, índices compuestos, ratios ya calculados,
# contadores de partidos/apariciones y fechas.
# ---------------------------------------------------------------------------
_EXCLUIR_POR_DEFECTO: set[str] = {
    "player_num",
    "minutes_played",
    "matches_played",
    "starting_lineup_appearances",
    "substitute_out",
    "substitutes_in",
    "age",
    "height",
    "weight",
    "instat_index",
    "national_team_last_match_date_mmyy",
    "youth_national_team_last_match_date_mmyy",
    # xG que ya son ratios (por disparo, por gol, diferencial, etc.)
    "xg_per_shot",
    "xg_per_goal",
    "xg_conversion",
    "xg_with_a_player_on",
    "opponents_xg_with_a_player_on",
    "net_xg_xg_player_on_opp_teams_xg",
    "defensive_xg_xg_of_shots_made_by_guarded_player",
    "defensive_xg_per_shot",
}


def _es_ratio(nombre_col: str) -> bool:
    """
    Detecta automáticamente columnas que ya son ratios o porcentajes:
    - Contienen '_pct'  (ej. shots_on_target_pct, chances_pct_of_conversion)
    - Contienen '_per_'  (ej. xg_per_shot)
    """
    return "_pct" in nombre_col or "_per_" in nombre_col


# ---------------------------------------------------------------------------
# Función principal
# ---------------------------------------------------------------------------

def calcular_p90(
    df: pd.DataFrame,
    col_minutos: str = "minutes_played",
    excluir: list[str] | None = None,
    sufijo: str = "_p90",
    min_minutos: int = 0,
) -> pd.DataFrame:
    """
    Transforma columnas numéricas acumulativas a métricas por 90 minutos.

    Por cada columna elegible crea una nueva columna con `sufijo` (_p90 por
    defecto). Las columnas originales se conservan sin modificar.

    Qué se excluye automáticamente
    --------------------------------
    1. Columnas en `_EXCLUIR_POR_DEFECTO` (IDs, atributos, índices, ratios xG).
    2. Columnas que ya son ratios: terminan en '_pct' o contienen '_per_'.
    3. Columnas de texto (dtype object).
    4. La propia columna de minutos (`col_minutos`).
    5. Cualquier columna extra indicada en `excluir`.

    Parámetros
    ----------
    col_minutos : Nombre de la columna que contiene los minutos jugados.
    excluir     : Lista de columnas adicionales a no transformar.
    sufijo      : Sufijo que se añade al nombre de la columna transformada.
    min_minutos : Filtra jugadores con menos minutos antes de transformar.
                  Por defecto 0 (sin filtro). Úsalo solo cuando necesites
                  una tabla o gráfica depurada, no en la transformación base.

    Retorna
    -------
    DataFrame con las columnas _p90 añadidas al final.

    Ejemplo
    -------
    >>> df_t = calcular_p90(df)
    >>> df_t = calcular_p90(df, excluir=["yellow_cards", "red_cards"])
    >>> df_t = calcular_p90(df, min_minutos=900)   # solo para análisis final
    """
    if col_minutos not in df.columns:
        raise ValueError(f"La columna de minutos '{col_minutos}' no existe en el DataFrame.")

    df = df.copy()

    if min_minutos > 0:
        df = df[df[col_minutos] >= min_minutos].reset_index(drop=True)

    excluir_extra: set[str] = set(excluir) if excluir else set()
    excluir_total = _EXCLUIR_POR_DEFECTO | excluir_extra | {col_minutos}

    cols_numericas = df.select_dtypes(include="number").columns.tolist()

    cols_a_transformar = [
        col for col in cols_numericas
        if col not in excluir_total and not _es_ratio(col)
    ]

    minutos = df[col_minutos].replace(0, pd.NA)  # evita división por cero

    for col in cols_a_transformar:
        df[col + sufijo] = (df[col] / minutos * 90).round(3)

    print(f"[calcular_p90] {len(cols_a_transformar)} columnas transformadas a P90.")
    return df

def calcular_percentiles(df, metricas):
    """
    Calcula el percentil (0-100) para una lista de métricas.
    """
    df_res = df.copy()
    for m in metricas:
        if m in df_res.columns:
            df_res[m + '_pct'] = (df_res[m].rank(pct=True) * 100).round(1)
    return df_res

def calcular_kpis_perfil(df: pd.DataFrame, tipo: str = "ofensivo") -> pd.DataFrame:
    """
    Calcula KPIs específicos según el perfil del jugador.

    Requiere que el DataFrame haya pasado por `calcular_p90` previamente.

    Tipos disponibles
    -----------------
    - "ofensivo"  : Goles, xG, remates, conversión, calidad de finalización.
    - "creativo"  : Pases, pases clave, centros, expected assists, precisión.
    - "defensivo" : Intercepciones, tackles, duelos, recuperaciones, índice de presión.
    - "fisico"    : Acciones totales, duelos, regates, faltas recibidas.

    Retorna
    -------
    DataFrame con columnas relevantes al perfil + KPIs derivados calculados.
    """
    df_res = df.copy()

    if tipo == "ofensivo":
        # Sobre/bajo rendimiento respecto al xG esperado, normalizado por 90 min
        df_res["finishing_quality"] = (df_res["goals_p90"] - df_res["xg_expected_goals_p90"]).round(3)
        # Conversión de ocasiones claras en %
        df_res["chance_conversion_pct"] = (df_res["chances_pct_of_conversion"] * 100).round(1)
        # Precisión de remates en %
        df_res["shot_on_target_pct"] = (df_res["shots_on_target_pct"] * 100).round(1)

        cols = [
            "player_name", "team", "position", "minutes_played",
            "goals_p90", "xg_expected_goals_p90",
            "expected_assists_p90", "assists_p90",
            "shots_p90", "shots_on_target_p90",
            "chances_successful_p90",
            "finishing_quality", "chance_conversion_pct",
            "shot_on_target_pct", "successful_dribbles_pct",
        ]

    elif tipo == "creativo":
        # Precisión de pase y centros en %
        df_res["pass_accuracy_pct"]  = (df_res["accurate_passes_pct"] * 100).round(1)
        df_res["cross_accuracy_pct"] = (df_res["accurate_crosses_pct"] * 100).round(1)
        # Ratio de pases clave sobre pases totales
        df_res["key_pass_ratio"] = (
            df_res["key_passes"] / df_res["passes"].replace(0, pd.NA) * 100
        ).round(2)

        cols = [
            "player_name", "team", "position", "minutes_played",
            "passes_p90", "accurate_passes_p90",
            "key_passes_p90", "key_passes_accurate_p90",
            "crosses_p90", "crosses_accurate_p90",
            "expected_assists_p90", "assists_p90",
            "pass_accuracy_pct", "cross_accuracy_pct", "key_pass_ratio",
        ]

    elif tipo == "defensivo":
        # Índice de presión: suma de las principales acciones defensivas por 90
        df_res["pressure_index_p90"] = (
            df_res["ball_interceptions_p90"]
            + df_res["tackles_successful_p90"]
            + df_res["ball_recoveries_p90"]
        ).round(3)
        df_res["tackle_success_pct"]   = (df_res["tackles_won_pct"] * 100).round(1)
        df_res["aerial_success_pct"]   = (df_res["air_challenges_won_pct"] * 100).round(1)
        df_res["defensive_duel_pct"]   = (df_res["challenges_in_defence_won_pct"] * 100).round(1)

        cols = [
            "player_name", "team", "position", "minutes_played",
            "ball_interceptions_p90",
            "tackles_p90", "tackles_successful_p90",
            "air_challenges_won_p90",
            "defensive_challenges_won_p90",
            "ball_recoveries_p90",
            "pressure_index_p90",
            "tackle_success_pct", "aerial_success_pct", "defensive_duel_pct",
        ]

    elif tipo == "fisico":
        df_res["action_success_pct"] = (df_res["successful_actions_pct"] * 100).round(1)
        df_res["duel_win_pct"]       = (df_res["challenges_won_pct"] * 100).round(1)
        df_res["dribble_success_pct"] = (df_res["successful_dribbles_pct"] * 100).round(1)

        cols = [
            "player_name", "team", "position", "minutes_played",
            "total_actions_p90", "successful_actions_p90",
            "challenges_p90", "challenges_won_p90",
            "dribbles_p90", "dribbles_successful_p90",
            "fouls_suffered_p90",
            "action_success_pct", "duel_win_pct", "dribble_success_pct",
        ]

    else:
        tipos_validos = ["ofensivo", "creativo", "defensivo", "fisico"]
        raise ValueError(f"Tipo '{tipo}' no reconocido. Usa uno de: {tipos_validos}")

    return df_res[[c for c in cols if c in df_res.columns]]


def filtrar_minutos(df: pd.DataFrame, min_minutos: int = 900, col_minutos: str = "minutes_played") -> pd.DataFrame:
    """
    Filtra jugadores con menos de `min_minutos` minutos jugados.
    Úsala justo antes de graficar o generar tablas, no durante la transformación.

    Ejemplo
    -------
    >>> df_top = filtrar_minutos(df_t, min_minutos=900)
    """
    return df[df[col_minutos] >= min_minutos].reset_index(drop=True)