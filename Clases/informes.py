import pandas as pd

def informe_inicial(df: pd.DataFrame, nombre: str) -> None:
    """Genera un resumen estructurado del dataset."""
    #print(f'{'='*55}')
    print(f'  INFORME INICIAL — {nombre}')
    #print(f'{'='*55}')
    print(f'  Filas x Columnas : {df.shape}')
    print(f'  Período           : {df["temporada"].min()} – {df["temporada"].max()}' if 'temporada' in df.columns else '')
    print(f'  Memoria           : {df.memory_usage(deep=True).sum() / 1024:.1f} KB')
    print()
    print('  TIPOS DE DATOS:')
    for col, dtype in df.dtypes.items():
        nulos = df[col].isna().sum()
        pct   = nulos / len(df) * 100
        print(f'    {col:<22} {str(dtype):<12} nulos: {nulos:>5} ({pct:5.1f}%)')