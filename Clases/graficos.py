import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import warnings

warnings.filterwarnings('ignore')
sns.set_theme(style='whitegrid', palette='deep')
plt.rcParams['figure.dpi'] = 120

def plot_top_pilotos_victorias(df: pd.DataFrame, top_n: int = 10, ruta = None) -> None:
    """Barras horizontales con los pilotos con más victorias en el período."""
    victorias = (
        df[df['es_victoria'] == 1]
        .groupby('piloto')['es_victoria'].sum()
        .sort_values(ascending=False)
        .head(top_n)
    )

    if victorias.empty or victorias.max() == 0:
        print('  No hay victorias registradas en el dataset.')
        return

    fig, ax = plt.subplots(figsize=(9, 5))
    colors = sns.color_palette('Reds_r', top_n)
    bars = ax.barh(victorias.index[::-1], victorias.values[::-1], color=colors[::-1])

    for bar, val in zip(bars, victorias.values[::-1]):
        ax.text(bar.get_width() + 0.4, bar.get_y() + bar.get_height()/2,
                str(val), va='center', fontsize=10, fontweight='bold')

    ax.set_title(f'Top {top_n} Pilotos — Victorias en F1 (2010-2023)', fontsize=14, fontweight='bold')
    ax.set_xlabel('Victorias')
    ax.set_xlim(0, victorias.max() * 1.12)
    ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    sns.despine(left=True)
    plt.tight_layout()
    
    plt.savefig(f'{ruta}/viz1_victorias.png', bbox_inches='tight')
    plt.show()
    print(f'\n  Insight: {victorias.index[0]} y {victorias.index[1]} dominaron la era híbrida con {victorias.iloc[0]} y {victorias.iloc[1]} victorias respectivamente.')

def plot_evolucion_puntos_campeon(df_st: pd.DataFrame, ruta = None) -> None:
    """Línea temporal de puntos del campeón de cada temporada."""
    campeones = df_st[df_st['posicion_final'] == 1].sort_values('temporada')

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(campeones['temporada'], campeones['puntos_total'],
            marker='o', linewidth=2.5, color='#e10600', markersize=8, zorder=3)

    # Anotar nombre del campeón
    for _, row in campeones.iterrows():
        apellido = row['piloto'].split()[-1]
        ax.annotate(apellido,
                    (row['temporada'], row['puntos_total']),
                    textcoords='offset points', xytext=(0, 9),
                    ha='center', fontsize=7.5, rotation=45)

    ax.fill_between(campeones['temporada'], campeones['puntos_total'], alpha=0.15, color='#e10600')
    ax.set_title('Puntos del Campeón del Mundo por Temporada (2010-2023)', fontsize=13, fontweight='bold')
    ax.set_xlabel('Temporada')
    ax.set_ylabel('Puntos')
    ax.xaxis.set_major_locator(mticker.MultipleLocator(1))
    sns.despine()
    plt.tight_layout()

    try:
        plt.savefig(f'{ruta}/viz2_puntos_campeon.png', bbox_inches='tight')
    except Exception as e:
        print(f'  Error al guardar la imagen: {e}')
    
    plt.show()
    print(f'\n  Insight: El pico de puntos ({int(campeones["puntos_total"].max())} pts) se alcanzó en {campeones.loc[campeones["puntos_total"].idxmax(),"temporada"]}, '
          'reflejando el dominio absoluto de un piloto ese año.')
