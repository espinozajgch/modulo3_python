# Instalar dependencias si es necesario
import subprocess, sys
for pkg in ['requests', 'pandas', 'numpy', 'matplotlib', 'seaborn']:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', pkg, '-q'])

import requests
import pandas as pd
import numpy as np
import warnings
import os
import time
from pathlib import Path

warnings.filterwarnings('ignore')

BASE_URL = 'https://api.jolpi.ca/ergast/f1'
#CACHE_DIR = 'f1_cache'

CACHE_DIR = Path("../datos/f1_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

def fetch_all_pages(endpoint: str, limit: int = 100) -> list:
    """Pagina automáticamente la API y devuelve todos los registros."""
    records, offset, total = [], 0, None
    while total is None or offset < total:
        url = f'{BASE_URL}/{endpoint}.json?limit={limit}&offset={offset}'
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()['MRData']
        total = int(data['total'])
        table_key = [k for k in data.keys() if k.endswith('Table')][0]
        inner_key = list(data[table_key].keys())[-1]
        records.extend(data[table_key][inner_key])
        offset += limit
        time.sleep(0.3)
    return records


def cargar_pilotos() -> pd.DataFrame:
    """Carga el catálogo completo de pilotos."""
    cache = f'{CACHE_DIR}/drivers.csv'
    if os.path.exists(cache):
        return pd.read_csv(cache)
    records = fetch_all_pages('drivers')
    df = pd.DataFrame([{
        'driverId':   r['driverId'],
        'code':       r.get('code', np.nan),
        'nombre':     r['givenName'] + ' ' + r['familyName'],
        'fecha_nac':  r.get('dateOfBirth', np.nan),
        'nacionalidad': r.get('nationality', np.nan),
        'numero':     r.get('permanentNumber', np.nan)
    } for r in records])
    df.to_csv(cache, index=False)
    return df


def cargar_constructores() -> pd.DataFrame:
    """Carga el catálogo de constructores (equipos)."""
    cache = f'{CACHE_DIR}/constructors.csv'
    if os.path.exists(cache):
        return pd.read_csv(cache)
    records = fetch_all_pages('constructors')
    df = pd.DataFrame([{
        'constructorId': r['constructorId'],
        'nombre_equipo': r['name'],
        'nacionalidad':  r.get('nationality', np.nan)
    } for r in records])
    df.to_csv(cache, index=False)
    return df


def cargar_resultados_temporadas(inicio: int = 2010, fin: int = 2023) -> pd.DataFrame:
    """Carga resultados carrera a carrera para un rango de temporadas.

    Pagina la API con limit=100 porque Jolpica/Ergast limita la respuesta
    a 100 registros por request independientemente del valor de limit.
    """
    cache = f'{CACHE_DIR}/results_{inicio}_{fin}.csv'
    if os.path.exists(cache):
        return pd.read_csv(cache)

    filas = []
    for year in range(inicio, fin + 1):
        offset, total = 0, None
        while total is None or offset < total:
            url = f'{BASE_URL}/{year}/results.json?limit=100&offset={offset}'
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            data = resp.json()['MRData']
            total = int(data['total'])
            races = data['RaceTable']['Races']
            for race in races:
                for r in race.get('Results', []):
                    filas.append({
                        'temporada':      int(race['season']),
                        'ronda':          int(race['round']),
                        'gp_nombre':      race['raceName'],
                        'circuito':       race['Circuit']['circuitName'],
                        'pais':           race['Circuit']['Location']['country'],
                        'fecha':          race.get('date', np.nan),
                        'driverId':       r['Driver']['driverId'],
                        'piloto':         r['Driver']['givenName'] + ' ' + r['Driver']['familyName'],
                        'constructorId':  r['Constructor']['constructorId'],
                        'equipo':         r['Constructor']['name'],
                        'grid':           int(r.get('grid', 0)),
                        'posicion':       r.get('position', np.nan),
                        'posicion_num':   r.get('positionOrder', np.nan),
                        'puntos':         float(r.get('points', 0)),
                        'vueltas':        int(r.get('laps', 0)),
                        'status':         r.get('status', np.nan),
                        'tiempo_ms':      r.get('Time', {}).get('millis', np.nan),
                        'vuelta_rapida':  r.get('FastestLap', {}).get('rank', np.nan)
                    })
            offset += 100
            time.sleep(0.3)
        time.sleep(0.2)
    df = pd.DataFrame(filas)
    df.to_csv(cache, index=False)
    return df


def cargar_clasificaciones_pilotos(inicio: int = 2010, fin: int = 2023) -> pd.DataFrame:
    """Carga la clasificación final de pilotos por temporada."""
    cache = f'{CACHE_DIR}/standings_{inicio}_{fin}.csv'
    if os.path.exists(cache):
        return pd.read_csv(cache)
    filas = []
    for year in range(inicio, fin + 1):
        url = f'{BASE_URL}/{year}/driverStandings.json?limit=50'
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        standings = resp.json()['MRData']['StandingsTable']['StandingsLists']
        if not standings:
            continue
        for s in standings[0]['DriverStandings']:
            pos_raw = s.get('position') or s.get('positionText', None)
            try:
                pos_final = int(pos_raw)
            except (TypeError, ValueError):
                pos_final = np.nan
            filas.append({
                'temporada':      year,
                'posicion_final': pos_final,
                'puntos_total':   float(s.get('points', 0)),
                'victorias':      int(s.get('wins', 0)),
                'driverId':       s['Driver']['driverId'],
                'piloto':         s['Driver']['givenName'] + ' ' + s['Driver']['familyName'],
                'constructorId':  s['Constructors'][0]['constructorId'] if s.get('Constructors') else np.nan,
                'equipo':         s['Constructors'][0]['name'] if s.get('Constructors') else np.nan,
            })
        time.sleep(0.3)
    df = pd.DataFrame(filas)
    df.to_csv(cache, index=False)
    return df
