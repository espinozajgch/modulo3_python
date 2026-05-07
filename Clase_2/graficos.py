import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np
from math import pi
from Clase_2.transforming import calcular_kpis_perfil

# Estilo global de los gráficos
plt.rcParams.update({
    'figure.facecolor':  '#0d0d0d',
    'axes.facecolor':    '#1a1a2e',
    'axes.edgecolor':    '#444',
    'text.color':        '#f0f0f0',
    'axes.labelcolor':   '#f0f0f0',
    'xtick.color':       '#aaaaaa',
    'ytick.color':       '#aaaaaa',
    'grid.color':        '#2a2a3e',
    'grid.linewidth':    0.8,
    'font.family':       'DejaVu Sans',
})

def plot_radar(df, jugador, metricas, etiquetas, color='#00d4ff',
                       jugador2=None, color2='#ff6b35',
                       fuente='InStat | Premier League 2021/22'):
    """
    Radar chart estilo StatsBomb con percentiles, anillos segmentados y header.
    Acepta un segundo jugador opcional (jugador2/color2) para comparación.
    """
    import matplotlib.gridspec as gridspec

    # ── Paleta ─────────────────────────────────────────────────────────────
    BG     = '#0E1117'
    RING_A = '#131B2A'
    RING_B = '#192035'
    SPOKE  = '#243044'
    TICK   = '#3a4a60'
    LABEL  = '#8899bb'
    WHITE  = '#e8edf5'

    N = len(metricas)
    angles = [(n / N) * 2 * pi for n in range(N)]
    a_arr  = np.array(angles + angles[:1])

    # ── Calcular percentiles ────────────────────────────────────────────────
    def _pcts(nombre):
        row = df[df['player_name'] == nombre]
        if row.empty:
            return None, None
        pcts, vals = [], []
        for m in metricas:
            serie = pd.to_numeric(df[m], errors='coerce').fillna(0)
            v = float(pd.to_numeric(row[m].values[0], errors='coerce'))
            pcts.append((serie < v).mean() * 100)
            vals.append(v)
        return pcts, vals

    pcts, vals = _pcts(jugador)
    if pcts is None:
        print(f"Jugador '{jugador}' no encontrado.")
        return
    pcts2, vals2 = _pcts(jugador2) if jugador2 else (None, None)

    # ── Layout ─────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(10, 12), facecolor=BG)
    gs  = gridspec.GridSpec(3, 1, figure=fig,
                            height_ratios=[1.1, 8.5, 0.6], hspace=0)
    ax_h = fig.add_subplot(gs[0])
    ax_r = fig.add_subplot(gs[1], polar=True)
    ax_f = fig.add_subplot(gs[2])

    for a in (ax_h, ax_f):
        a.set_facecolor(BG)
        a.axis('off')
    ax_r.set_facecolor(RING_A)

    # ── Header ─────────────────────────────────────────────────────────────
    r1    = df[df['player_name'] == jugador].iloc[0]
    team1 = r1['team']     if 'team'     in df.columns else ''
    pos1  = r1['position'] if 'position' in df.columns else ''

    # Barra de color lateral + nombre
    ax_h.add_patch(mpatches.Rectangle(
        (0.03, 0.28), 0.008, 0.65,
        transform=ax_h.transAxes, clip_on=False, facecolor=color))
    ax_h.text(0.055, 0.93, jugador,
              fontsize=22, fontweight='bold', color=WHITE,
              transform=ax_h.transAxes, va='top')
    ax_h.text(0.055, 0.44, f"{team1}  ·  {pos1}  ·  {fuente}",
              fontsize=9.5, color=LABEL, transform=ax_h.transAxes, va='top')

    if pcts2 is not None:
        r2    = df[df['player_name'] == jugador2].iloc[0]
        team2 = r2['team'] if 'team' in df.columns else ''
        ax_h.add_patch(mpatches.Rectangle(
            (0.055, 0.05), 0.008, 0.22,
            transform=ax_h.transAxes, clip_on=False, facecolor=color2))
        ax_h.text(0.075, 0.16, f"vs  {jugador2}  ({team2})",
                  fontsize=8.5, color=color2,
                  transform=ax_h.transAxes, va='center')

    ax_h.axhline(0.02, xmin=0.03, xmax=0.97, color=SPOKE, linewidth=0.8)

    # ── Fondo: barras alternadas por segmento y nivel ───────────────────────
    ring_lvls = [0, 20, 40, 60, 80, 100]
    tw = 2 * pi / N

    for i, ang in enumerate(angles):
        for j in range(len(ring_lvls) - 1):
            bg = RING_A if (i + j) % 2 == 0 else RING_B
            ax_r.bar(ang, ring_lvls[j+1] - ring_lvls[j],
                     width=tw, bottom=ring_lvls[j],
                     color=bg, zorder=1, edgecolor='none', align='center')

    # ── Spokes y círculos de referencia ────────────────────────────────────
    theta_c = np.linspace(0, 2 * pi, 360)
    for ang in angles:
        ax_r.plot([ang, ang], [0, 100],
                  color=SPOKE, linewidth=0.8, zorder=2)
    for lv in (20, 40, 60, 80, 100):
        ax_r.plot(theta_c, np.full(360, lv),
                  color=SPOKE, linewidth=0.6, zorder=2)

    # Marcas de escala en el primer spoke (arriba)
    for lv in (20, 40, 60, 80):
        ax_r.text(angles[0], lv + 2, str(lv),
                  ha='center', va='bottom', fontsize=6.5,
                  color=TICK, zorder=3)

    # ── Polígono jugador 2 (comparación) ───────────────────────────────────
    if pcts2:
        p2 = np.array(pcts2 + pcts2[:1])
        ax_r.fill(a_arr, p2, color=color2, alpha=0.15, zorder=3)
        ax_r.plot(a_arr, p2, color=color2, linewidth=2,
                  linestyle='--', alpha=0.8, zorder=4)
        ax_r.scatter(angles, pcts2,
                     color=color2, s=35, zorder=5,
                     edgecolors=BG, linewidth=1.2)

    # ── Polígono jugador 1 ──────────────────────────────────────────────────
    pc = np.array(pcts + pcts[:1])
    ax_r.fill(a_arr, pc, color=color, alpha=0.22, zorder=4)
    ax_r.plot(a_arr, pc, color=color, linewidth=2.5, zorder=5)
    ax_r.scatter(angles, pcts,
                 color=color, s=55, zorder=6,
                 edgecolors=BG, linewidth=1.5)

    # ── Burbujas con el valor del percentil ────────────────────────────────
    for ang, pct in zip(angles, pcts):
        ax_r.text(ang, pct + 9, f"{pct:.0f}",
                  ha='center', va='center',
                  fontsize=8, fontweight='bold', color=WHITE, zorder=7,
                  bbox=dict(boxstyle='round,pad=0.25',
                            facecolor=BG, edgecolor=color,
                            alpha=0.9, linewidth=0.9))

    # ── Etiquetas de métricas + valor real del jugador ─────────────────────
    ax_r.set_xticks([])
    for ang, lbl, val in zip(angles, etiquetas, vals):
        ax_r.text(ang, 112, lbl.upper(),
                  ha='center', va='center',
                  fontsize=9, fontweight='bold', color=LABEL, zorder=7)
        ax_r.text(ang, 124, f"{val:.2f}",
                  ha='center', va='center',
                  fontsize=9, fontweight='bold', color=color, zorder=7)

    # ── Config del eje polar ────────────────────────────────────────────────
    ax_r.set_yticks([])
    ax_r.set_ylim(0, 132)
    ax_r.spines['polar'].set_visible(False)
    ax_r.grid(False)
    ax_r.set_theta_offset(pi / 2)
    ax_r.set_theta_direction(-1)

    # ── Footer ─────────────────────────────────────────────────────────────
    ax_f.axhline(0.95, xmin=0.03, xmax=0.97, color=SPOKE, linewidth=0.8)
    ax_f.text(0.04, 0.55,
              'Percentiles calculados vs todos los jugadores con ≥ 900 min en la liga.',
              fontsize=7.5, color=TICK, transform=ax_f.transAxes)
    ax_f.text(0.97, 0.55, f'Datos: {fuente}  |  MPAD M3',
              fontsize=7.5, color=TICK, transform=ax_f.transAxes, ha='right')

    plt.show()


def plot_kpis_perfil(df: pd.DataFrame, top_n: int = 10, fuente: str = "InStat | Premier League 2021/22"):
    """
    Panel 2x2 con los top N jugadores por la métrica principal de cada perfil.

    Perfiles:
      - Ofensivo  → goals_p90
      - Creativo  → key_passes_p90
      - Defensivo → pressure_index_p90  (calculado en calcular_kpis_perfil)
      - Físico    → total_actions_p90
    """
    BG    = "#0d0d0d"
    GRID  = "#2a2a3e"
    WHITE = "#f0f0f0"
    MUTED = "#aaaaaa"

    _PERFILES = [
        ("ofensivo",  "goals_p90",           "#ff6b35", "Ofensivos — Goles P90"),
        ("creativo",  "key_passes_p90",       "#00d4ff", "Creativos — Pases Clave P90"),
        ("defensivo", "pressure_index_p90",   "#4ade80", "Defensivos — Índice Presión P90"),
        ("fisico",    "total_actions_p90",    "#a78bfa", "Físicos — Acciones Totales P90"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(16, 12), facecolor=BG)
    fig.suptitle("KPIs por Perfil de Jugador", fontsize=17, fontweight="bold",
                 color=WHITE, y=1.01)

    for ax, (tipo, metrica, color, titulo) in zip(axes.flat, _PERFILES):
        df_kpi = calcular_kpis_perfil(df, tipo=tipo)

        if metrica not in df_kpi.columns:
            ax.text(0.5, 0.5, f"'{metrica}' no disponible",
                    ha="center", va="center", color=MUTED, transform=ax.transAxes)
            ax.set_facecolor(BG)
            continue

        top = df_kpi.nlargest(top_n, metrica).sort_values(metrica, ascending=True)
        labels = [f"{n}  ({t})" for n, t in zip(top["player_name"], top["team"])]
        vals   = top[metrica].values
        media  = df_kpi[metrica].mean()

        bars = ax.barh(labels, vals, color=color, alpha=0.85, height=0.65, zorder=3)

        for bar, val in zip(bars, vals):
            ax.text(val + max(vals) * 0.01, bar.get_y() + bar.get_height() / 2,
                    f"{val:.2f}", va="center", fontsize=8.5,
                    color=WHITE, fontweight="bold")

        ax.axvline(media, color="#ffcc00", linestyle="--", linewidth=1.2,
                   label=f"Media ({media:.2f})", zorder=4)

        ax.set_title(titulo, fontsize=12, fontweight="bold", color=color, pad=10)
        ax.set_facecolor(BG)
        ax.tick_params(colors=MUTED, labelsize=8.5)
        ax.set_xlabel(metrica, color=MUTED, fontsize=8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.xaxis.grid(True, color=GRID, linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)
        ax.legend(fontsize=8, labelcolor=WHITE, facecolor=BG, edgecolor=GRID)

    fig.text(0.5, -0.01, fuente, ha="center", fontsize=8, color=MUTED)
    plt.tight_layout()
    plt.show()


def plot_ranking(df: pd.DataFrame, metrica: str, titulo: str,
                 top_n: int = 10, color: str = "#00d4ff",
                 col_nombre: str = "player_name", col_equipo: str = "team"):
    """
    Ranking horizontal de top N jugadores por cualquier métrica numérica.

    Parámetros
    ----------
    metrica   : Nombre de la columna a rankear.
    titulo    : Título del gráfico.
    top_n     : Número de jugadores a mostrar.
    color     : Color de las barras.
    """
    BG   = "#0d0d0d"
    GRID = "#2a2a3e"
    MUTED = "#aaaaaa"
    WHITE = "#f0f0f0"

    top = df.nlargest(top_n, metrica).sort_values(metrica, ascending=True)
    labels = [f"{n}  ({t})" for n, t in zip(top[col_nombre], top[col_equipo])]
    vals   = top[metrica].values
    media  = df[metrica].mean()

    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    ax.set_facecolor(BG)

    bars = ax.barh(labels, vals, color=color, alpha=0.85, height=0.65, zorder=3)
    for bar, val in zip(bars, vals):
        ax.text(val + max(vals) * 0.01, bar.get_y() + bar.get_height() / 2,
                f"{val:.3f}", va="center", fontsize=9, color=WHITE, fontweight="bold")

    ax.axvline(media, color="#ffcc00", linestyle="--", linewidth=1.2,
               label=f"Media liga  ({media:.3f})", zorder=4)

    ax.set_title(titulo, fontsize=14, fontweight="bold", color=color, pad=12)
    ax.set_xlabel(metrica, color=MUTED, fontsize=9)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(fontsize=9, labelcolor=WHITE, facecolor=BG, edgecolor=GRID)

    plt.tight_layout()
    plt.show()


def plot_ranking_xg_xa(top, top_n=15):
    """
    Gráfico de barras apiladas (xG P90 + xA P90) para los top N jugadores.
    Recibe `top` ya filtrado (e.g. df_filtered.nlargest(15, 'xg_xa_p90')).
    La media mostrada corresponde al promedio del grupo, no de la liga completa.
    """
    BG    = "#0d0d0d"
    GRID  = "#2a2a3e"
    MUTED = "#aaaaaa"
    WHITE = "#f0f0f0"

    top = top.sort_values('xg_xa_p90', ascending=True)

    color_xg = '#00d4ff'
    color_xa = '#ff6b35'

    y = np.arange(len(top))

    fig, ax = plt.subplots(figsize=(12, 8), facecolor=BG)
    ax.set_facecolor(BG)

    ax.barh(y, top['xg_expected_goals_p90'], height=0.6, color=color_xg, label='xG P90', zorder=3)
    ax.barh(y, top['expected_assists_p90'], height=0.6,
            left=top['xg_expected_goals_p90'], color=color_xa, label='xA P90', zorder=3)

    for i, val in enumerate(top['xg_xa_p90']):
        ax.text(val + 0.01, i, f"{val:.2f}", va='center',
                color=WHITE, fontsize=9, fontweight='bold')

    labels = [f"{n} ({t})" for n, t in zip(top['player_name'], top['team'])]
    ax.set_yticks(y)
    ax.set_yticklabels(labels, color=MUTED, fontsize=9)

    media = top['xg_xa_p90'].mean()
    ax.axvline(x=media, color='#ffcc00', linestyle='--', linewidth=1.2,
               label=f'Media top {top_n} ({media:.2f})', zorder=4)

    ax.set_title(f'TOP {top_n} — Participación Ofensiva (xG+xA P90)',
                 fontsize=15, fontweight='bold', color=WHITE, pad=16)
    ax.set_xlabel('xG+xA P90', color=MUTED, fontsize=9)
    ax.tick_params(colors=MUTED)
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc='lower right', fontsize=9, labelcolor=WHITE,
              facecolor=BG, edgecolor=GRID)

    plt.tight_layout()
    plt.show()
