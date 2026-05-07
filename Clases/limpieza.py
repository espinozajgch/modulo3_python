import pandas as pd
from IPython.display import display
import numpy as np

def limpiar_resultados(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia y tipifica el DataFrame de resultados."""
    df = df.copy()

    # ── Tipos de datos ──────────────────────────────────────────────────
    df['fecha']         = pd.to_datetime(df['fecha'], errors='coerce')
    df['posicion_num']  = pd.to_numeric(df['posicion_num'], errors='coerce')
    # Fallback: si positionOrder no vino de la API, derivar desde posicion (string "1","2","R",…)
    if df['posicion_num'].isna().all():
        df['posicion_num'] = pd.to_numeric(df['posicion'], errors='coerce')
    df['tiempo_ms']     = pd.to_numeric(df['tiempo_ms'], errors='coerce')
    df['vuelta_rapida'] = pd.to_numeric(df['vuelta_rapida'], errors='coerce')
    df['grid']          = pd.to_numeric(df['grid'], errors='coerce')

    # ── Valores faltantes ───────────────────────────────────────────────
    df['grid'] = df['grid'].replace(0, np.nan)

    # ── Columnas derivadas ──────────────────────────────────────────────
    df['finalizo']    = df['status'].str.lower().str.contains('finished|laps', na=False).astype(int)
    df['es_victoria'] = (df['posicion_num'] == 1).astype(int)
    df['es_podio']    = (df['posicion_num'] <= 3).astype(int)
    df['es_puntos']   = (df['puntos'] > 0).astype(int)
    df['pos_ganada']  = df['grid'] - df['posicion_num']

    # ── Outliers en puntos ──────────────────────────────────────────────
    n_outliers = (df['puntos'] > 26).sum()
    if n_outliers:
        print(f'  ⚠ {n_outliers} registros con puntos > 26 (se revisan manualmente)')
        display(df[df['puntos'] > 26][['temporada','gp_nombre','piloto','puntos','status']])

    # Duplicados
    dups = df.duplicated(subset=['temporada','ronda','driverId']).sum()
    if dups:
        print(f'  ⚠ {dups} duplicados eliminados')
        df = df.drop_duplicates(subset=['temporada','ronda','driverId'])

    print(f'  Limpieza completada. Shape final: {df.shape}')
    return df.reset_index(drop=True)


def limpiar_standings(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia el DataFrame de clasificaciones."""
    df = df.copy()
    df['puntos_total'] = pd.to_numeric(df['puntos_total'], errors='coerce')
    df['victorias']    = pd.to_numeric(df['victorias'], errors='coerce').fillna(0).astype(int)
    df['equipo']       = df['equipo'].fillna('Desconocido')
    return df


