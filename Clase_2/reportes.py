"""
reportes.py
-----------
Genera informes completos de jugadores a partir de un archivo de datos crudo.
Orquesta el pipeline completo: lectura → limpieza → transformación → informe.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

try:
    from IPython.display import display
except ImportError:
    display = print

from Clase_2.reading import file_to_df
from cleaning import get_cleaned_df, eliminar_columnas
from Clase_2.transforming import calcular_p90, calcular_percentiles, filtrar_minutos
from graficos import plot_radar


# Columnas de fecha que no aportan al análisis de rendimiento
_COLS_ELIMINAR = [
    "national_team_last_match_date_mmyy",
    "youth_national_team_last_match_date_mmyy",
]

_METRICS_P90 = [
    "goals_p90", "assists_p90",
    "xg_expected_goals_p90", "expected_assists_p90",
    "shots_p90", "key_passes_p90",
]
_LABELS_P90 = ["Goles P90", "Asist P90", "xG P90", "xA P90", "Remates P90", "Pases Clave P90"]

# Mapa de código de posición InStat → perfil táctico
_POSICION_A_PERFIL: dict[str, str] = {
    "F":  "ofensivo",
    "RM": "ofensivo",
    "LM": "ofensivo",
    "CM": "creativo",
    "DM": "defensivo",
    "CD": "defensivo",
    "LD": "fisico",
    "RD": "fisico",
}

# Columnas P90 relevantes por perfil táctico
_COLS_SCOUTING: dict[str, list[str]] = {
    "ofensivo": [
        "goals_p90", "xg_expected_goals_p90",
        "assists_p90", "expected_assists_p90",
        "shots_p90", "shots_on_target_p90",
    ],
    "creativo": [
        "key_passes_p90", "key_passes_accurate_p90",
        "accurate_passes_p90", "crosses_p90",
        "expected_assists_p90", "assists_p90",
    ],
    "defensivo": [
        "ball_interceptions_p90", "tackles_successful_p90",
        "ball_recoveries_p90", "air_challenges_won_p90",
        "defensive_challenges_won_p90",
    ],
    "fisico": [
        "total_actions_p90", "successful_actions_p90",
        "challenges_won_p90", "dribbles_p90",
        "fouls_suffered_p90",
    ],
}
_COLS_SCOUTING_DEFAULT = [
    "goals_p90", "assists_p90",
    "xg_expected_goals_p90", "expected_assists_p90",
    "key_passes_p90", "ball_recoveries_p90",
]


def _construir_pipeline(
    ruta: str | Path,
    min_minutos: int = 900,
    cols_eliminar: list[str] | None = None,
) -> pd.DataFrame:
    """
    Ejecuta el pipeline completo desde un archivo crudo hasta un DataFrame
    listo para análisis: limpio, transformado a P90, con percentiles y filtrado.
    """
    df = file_to_df(str(ruta))
    df = get_cleaned_df(df)
    df = eliminar_columnas(df, cols_eliminar or _COLS_ELIMINAR)
    df = calcular_p90(df)

    metrics_pct = ["goals_p90", "assists_p90", "xg_expected_goals_p90", "expected_assists_p90"]
    df = calcular_percentiles(df, metrics_pct)

    df = filtrar_minutos(df, min_minutos).copy()
    df["xg_xa_p90"] = (df["xg_expected_goals_p90"] + df["expected_assists_p90"]).round(3)
    df["xg_xa_p90_pct"] = df["xg_xa_p90"].rank(pct=True).mul(100).round(1)

    return df


def _tabla_informe(df: pd.DataFrame, nombre: str, color: str) -> None:
    """Tabla comparativa: valor real, media de liga, delta y percentil."""
    row = df[df["player_name"] == nombre]

    filas = []
    for m, lbl in zip(_METRICS_P90, _LABELS_P90):
        serie = pd.to_numeric(df[m], errors="coerce").fillna(0)
        val   = float(pd.to_numeric(row[m].values[0], errors="coerce"))
        avg   = serie.mean()
        pct   = (serie < val).mean() * 100
        filas.append({
            "Métrica":    lbl,
            "Valor":      round(val, 3),
            "Media Liga": round(avg, 3),
            "vs Media":   round(val - avg, 3),
            "Percentil":  round(pct, 1),
        })

    if "xg_xa_p90" in df.columns:
        val_k = float(row["xg_xa_p90"].values[0])
        avg_k = df["xg_xa_p90"].mean()
        pct_k = (float(row["xg_xa_p90_pct"].values[0])
                 if "xg_xa_p90_pct" in df.columns
                 else (df["xg_xa_p90"] < val_k).mean() * 100)
        filas.append({
            "Métrica":    "xG+xA P90 (KPI total)",
            "Valor":      round(val_k, 3),
            "Media Liga": round(avg_k, 3),
            "vs Media":   round(val_k - avg_k, 3),
            "Percentil":  round(pct_k, 1),
        })

    df_tab = pd.DataFrame(filas).set_index("Métrica")

    def _color_delta(v):
        if v > 0:   return "color: #4ade80; font-weight: bold"
        elif v < 0: return "color: #f87171; font-weight: bold"
        return "color: #e8edf5"

    styled = (
        df_tab.style
        .format({"Valor": "{:.3f}", "Media Liga": "{:.3f}",
                 "vs Media": "{:+.3f}", "Percentil": "{:.1f}"})
        .background_gradient(subset=["Percentil"], cmap="RdYlGn", vmin=0, vmax=100)
        .applymap(_color_delta, subset=["vs Media"])
        .set_caption(f"Perfil estadístico — {nombre}")
        .set_table_styles([
            {"selector": "table",
             "props": [("border-collapse", "collapse"), ("width", "72%"),
                       ("margin", "0 auto"), ("font-family", "monospace")]},
            {"selector": "caption",
             "props": [("font-size", "15px"), ("font-weight", "bold"),
                       ("color", color), ("text-align", "left"),
                       ("padding", "8px 0 6px 0"), ("caption-side", "top")]},
            {"selector": "th",
             "props": [("background-color", "#1a1a2e"), ("color", "#8899bb"),
                       ("font-size", "12px"), ("text-align", "center"),
                       ("padding", "8px 14px"), ("border", "1px solid #243044")]},
            {"selector": "td",
             "props": [("background-color", "#0E1117"), ("color", "#e8edf5"),
                       ("font-size", "12px"), ("text-align", "center"),
                       ("padding", "7px 14px"), ("border", "1px solid #1a2030")]},
            {"selector": "tr:last-child td",
             "props": [("border-top", f"2px solid {color}"),
                       ("font-weight", "bold")]},
        ])
    )
    display(styled)


def tabla_scouting(
    ruta: str | Path,
    posicion: str | list[str] | None = None,
    pct_min: float = 0.0,
    pct_max: float = 100.0,
    metrica: str = "xg_xa_p90",
    top_n: int = 20,
    min_minutos: int = 900,
    cols_eliminar: list[str] | None = None,
) -> pd.DataFrame:
    """
    Tabla de scouting filtrada por posición y rango de percentil.

    Los percentiles se calculan dentro del grupo de posición indicado.
    Esto permite buscar jugadores "de segunda línea" (pct 50–70) igual que
    estrellas (pct > 90) — útil cuando el presupuesto o la competencia importan.

    Parámetros
    ----------
    ruta        : Ruta al archivo de datos crudo (CSV, Excel, JSON, XML).
    posicion    : Código InStat o lista de códigos. Opciones: "F", "RM", "LM",
                  "CM", "DM", "CD", "LD", "RD". Si None, incluye todos.
    pct_min     : Límite inferior del percentil (0–100). Default 0.
    pct_max     : Límite superior del percentil (0–100). Default 100.
    metrica     : Columna sobre la que se calculan percentiles y se ordena la tabla.
                  Default "xg_xa_p90".
    top_n       : Número máximo de jugadores a mostrar. Default 20.
    min_minutos : Mínimo de minutos jugados para incluir en el análisis. Default 900.
    cols_eliminar: Columnas a descartar antes de transformar.

    Retorna
    -------
    DataFrame con los jugadores filtrados (sin estilo), listo para análisis posterior.

    Ejemplos
    --------
    >>> tabla_scouting("datos/premier.csv", posicion="F", pct_min=90)
    # Top 10% de delanteros — los mejores en xG+xA P90

    >>> tabla_scouting("datos/premier.csv", posicion="F", pct_min=50, pct_max=70)
    # Delanteros de segunda línea — potenciales refuerzos económicos

    >>> tabla_scouting("datos/premier.csv", posicion=["CM", "DM"], pct_min=80,
    ...                metrica="key_passes_p90")
    # Mediocampistas en top 20% de pases clave
    """
    df = _construir_pipeline(ruta, min_minutos=min_minutos, cols_eliminar=cols_eliminar)

    # ── Filtro por posición ────────────────────────────────────────────────
    if posicion is not None:
        posiciones = [posicion] if isinstance(posicion, str) else list(posicion)
        df = df[df["position"].isin(posiciones)].reset_index(drop=True)
        if df.empty:
            print(f"No se encontraron jugadores con posición: {posicion}")
            return pd.DataFrame()

    # ── Validar métrica ────────────────────────────────────────────────────
    if metrica not in df.columns:
        raise ValueError(
            f"La métrica '{metrica}' no existe. "
            f"Verifica que sea una columna P90 calculada en el pipeline."
        )

    # ── Percentil dentro del grupo filtrado ───────────────────────────────
    # Se calcula aquí (no en el pipeline global) para que pct_min/pct_max
    # sean relativos al grupo de posición, no a toda la liga.
    pct_col = f"pct_{metrica}"
    df = df.copy()
    df[pct_col] = df[metrica].rank(pct=True).mul(100).round(1)

    # ── Filtro por rango de percentil ─────────────────────────────────────
    df_scout = df[(df[pct_col] >= pct_min) & (df[pct_col] <= pct_max)].copy()

    if df_scout.empty:
        print(
            f"No hay jugadores en el rango de percentil [{pct_min}, {pct_max}] "
            f"para '{metrica}'."
        )
        return pd.DataFrame()

    df_scout = df_scout.sort_values(metrica, ascending=False).head(top_n)

    # ── Columnas a mostrar según perfil táctico ───────────────────────────
    if posicion is not None:
        primera_pos = posiciones[0]
        perfil = _POSICION_A_PERFIL.get(primera_pos)
        cols_metricas = list(_COLS_SCOUTING.get(perfil, _COLS_SCOUTING_DEFAULT))
    else:
        cols_metricas = list(_COLS_SCOUTING_DEFAULT)

    # La métrica de ranking siempre aparece primera
    if metrica not in cols_metricas:
        cols_metricas = [metrica] + cols_metricas

    cols_metricas = [c for c in cols_metricas if c in df_scout.columns]
    base = ["player_name", "team", "position", "minutes_played"]
    cols_view = base + cols_metricas + [pct_col]

    df_view = df_scout[cols_view].reset_index(drop=True)
    df_view.index += 1

    # ── Estilos ───────────────────────────────────────────────────────────
    desc_pos = (
        "/".join(posiciones) if posicion is not None else "Todas las posiciones"
    )
    desc_pct = (
        f"Percentil {pct_min:.0f}–{pct_max:.0f}"
        if pct_max < 100
        else f"Percentil ≥ {pct_min:.0f}"
    )
    caption = (
        f"Scouting  ·  {desc_pos}  ·  {desc_pct}  ·  "
        f"Ordenado por {metrica}  (n={len(df_scout)})"
    )

    def _color_pct(v):
        if v >= 80:   return "color: #4ade80; font-weight: bold"
        elif v >= 50: return "color: #facc15"
        return "color: #f87171"

    fmt = {c: "{:.3f}" for c in cols_metricas}
    fmt[pct_col] = "{:.1f}"

    styled = (
        df_view.style
        .format(fmt)
        .background_gradient(subset=[pct_col], cmap="RdYlGn", vmin=0, vmax=100)
        .applymap(_color_pct, subset=[pct_col])
        .set_caption(caption)
        .set_table_styles([
            {"selector": "table",
             "props": [("border-collapse", "collapse"), ("width", "90%"),
                       ("margin", "0 auto"), ("font-family", "monospace")]},
            {"selector": "caption",
             "props": [("font-size", "14px"), ("font-weight", "bold"),
                       ("color", "#00d4ff"), ("text-align", "left"),
                       ("padding", "8px 0 6px 0"), ("caption-side", "top")]},
            {"selector": "th",
             "props": [("background-color", "#1a1a2e"), ("color", "#8899bb"),
                       ("font-size", "11px"), ("text-align", "center"),
                       ("padding", "7px 12px"), ("border", "1px solid #243044")]},
            {"selector": "td",
             "props": [("background-color", "#0E1117"), ("color", "#e8edf5"),
                       ("font-size", "11px"), ("text-align", "center"),
                       ("padding", "6px 12px"), ("border", "1px solid #1a2030")]},
        ])
    )
    display(styled)

    return df_view


def generar_informe_jugador(
    ruta: str | Path,
    nombre: str,
    color: str = "#00d4ff",
    min_minutos: int = 900,
    cols_eliminar: list[str] | None = None,
) -> None:
    """
    Genera el informe completo de un jugador desde cero.

    Ejecuta el pipeline completo internamente: lee el archivo, limpia los datos,
    calcula métricas P90 y percentiles, filtra por minutos y muestra radar + tabla.

    Parámetros
    ----------
    ruta         : Ruta al archivo de datos crudo (CSV, Excel, JSON, XML).
    nombre       : Nombre del jugador tal como aparece en el dataset.
    color        : Color principal del radar y la tabla (hex).
    min_minutos  : Mínimo de minutos jugados para incluir en el análisis (default 900).
    cols_eliminar: Columnas a descartar antes de transformar. Si None, usa las fechas
                   de selección nacional que no aportan al análisis de rendimiento.

    Ejemplo
    -------
    >>> from reportes import generar_informe_jugador
    >>> generar_informe_jugador("datos/premier_league.csv", "Harry Kane")
    >>> generar_informe_jugador("datos/premier_league.csv", "Kevin De Bruyne", color="#ffcc00")
    """
    df = _construir_pipeline(ruta, min_minutos=min_minutos, cols_eliminar=cols_eliminar)

    row = df[df["player_name"] == nombre]
    if row.empty:
        print(f"Jugador '{nombre}' no encontrado. Nombres disponibles:")
        print(df["player_name"].sort_values().tolist())
        return

    plot_radar(df, nombre, _METRICS_P90, _LABELS_P90, color=color)
    _tabla_informe(df, nombre, color)
