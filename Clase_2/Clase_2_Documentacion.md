# Clase 2 — Transformación de datos, KPIs y Automatización del Análisis

> **Dataset**: InStat Players Stats — Premier League 2021/22 (495 jugadores, 83 columnas)
> **Stack**: Python · Pandas · Matplotlib · Jupyter Notebook


## 1. Arquitectura modular del proyecto

### ¿Por qué usar módulos separados?

Cuando un proyecto crece, poner todo en un solo notebook se vuelve insostenible. El código se repite, los errores son difíciles de rastrear y no puedes reutilizar nada.

La solución es el **principio de responsabilidad única**: cada módulo hace una sola cosa, y la hace bien.

```
proyecto/
├── datos/
│   └── e_instat_players_stats_season_21_22_england_premier_league.csv
├── reading.py       ← carga de archivos (CSV, Excel, XML, JSON)
├── cleaning.py      ← limpieza y normalización de datos
├── transforming.py  ← transformaciones estadísticas y KPIs
├── graficos.py      ← visualizaciones con matplotlib
└── Clase_2_*.ipynb  ← notebook que orquesta todo
```

### Flujo de datos

```
Archivo crudo
    ↓ reading.py  → file_to_df()
DataFrame sucio
    ↓ cleaning.py → get_cleaned_df()
DataFrame limpio
    ↓ transforming.py → calcular_p90()
DataFrame con métricas P90
    ↓ transforming.py → filtrar_minutos()
DataFrame filtrado (≥ 900 min)
    ↓ transforming.py → calcular_kpis_perfil()
DataFrame de KPIs por perfil
    ↓ graficos.py → plot_*()
Visualizaciones
```

**Ventaja clave**: si cambias el dataset (otra liga, otra temporada), solo cambias la ruta del archivo. El resto del pipeline funciona igual.

---

## 2. Lectura de datos — `reading.py`

### Función principal: `file_to_df(ruta, **kwargs)`

Detecta automáticamente el formato del archivo por su extensión y llama al lector correcto.

```python
import reading as rd

df = rd.file_to_df("datos/jugadores.csv")
df = rd.file_to_df("datos/reporte.xlsx", hoja="Enero")
df = rd.file_to_df("datos/evento.xml", fuente="f24")
```

Formatos soportados:

| Extensión | Función interna | Librería |
|-----------|----------------|---------|
| `.csv`    | `leer_csv()`   | pandas / csv |
| `.xlsx`   | `leer_excel()` | pandas + openpyxl |
| `.xls`    | `leer_excel()` | pandas + xlrd |
| `.json`   | `leer_json()`  | pandas / json |
| `.xml`    | `leer_xml()`   | xml.etree.ElementTree |

### Opta F24: parser especializado `_leer_f24()`

El formato F24 de Opta es el estándar de la industria para datos de eventos de partidos. Tiene una estructura XML específica:

```xml
<Games timestamp="...">
  <Game id="..." home_team_name="Arsenal" away_team_name="Chelsea" ...>
    <Event id="1" type_id="1" period_id="1" min="3" sec="22"
           team_id="7" player_id="47832" outcome="1" x="45.2" y="31.7">
      <Q qualifier_id="72" value="Right foot"/>
      <Q qualifier_id="233"/>
    </Event>
  </Game>
</Games>
```

**Resultado**: cada `<Event>` se convierte en una fila del DataFrame. Los atributos de `<Game>` se copian a todas las filas como columnas `game_*`. Los `<Q>` (qualifiers) se agregan como un diccionario `{qualifier_id: value}` en la columna `qualifiers`.

```python
df_f24 = rd.file_to_df("datos/f24-partido.xml", fuente="f24")
# Columnas: id, event_id, type_id, period_id, min, sec,
#           team_id, player_id, outcome, x, y, qualifiers,
#           game_id, game_home_team_name, game_away_team_name, ...
```

**Tipo de evento más común**: `type_id=1` es un pase, `type_id=16` es un disparo.

### `inspect_quality(df, nombre)`

Función diagnóstico rápido antes de limpiar:

```python
rd.inspect_quality(df_premier, "Premier League 21/22")
# → Dimensiones, tipos de datos, top 20 columnas con más nulos, duplicados
```

---

## 3. Limpieza de datos — `cleaning.py`

### Pipeline completo: `get_cleaned_df(df)`

```python
from cleaning import get_cleaned_df

df_cleaned = get_cleaned_df(df_premier)
```

Aplica **7 pasos en orden**:

```
1. normalizar_columnas()      → snake_case limpio
2. eliminar_duplicados()      → filas exactamente iguales
3. eliminar_columnas_nulas()  → columnas con >50% de nulos
4. convertir_porcentajes()    → "42,5%" → 0.425
5. convertir_numericos()      → "1.234" (string) → 1234.0 (float)
6. normalizar_texto_utf8()    → elimina caracteres raros
7. rellenar_nulos()           → numéricos→0, texto→"-"
```

### Detalle de cada función

#### `normalizar_columnas(df)`

Convierte nombres de columnas a snake_case seguro para Python:

| Original | Resultado |
|----------|-----------|
| `"Shots on target, %"` | `"shots_on_target_pct"` |
| `"xG (Expected goals)"` | `"xg_expected_goals"` |
| `"Penalties\n scored"` | `"penalties_scored"` |
| `"Chances, % of conversion"` | `"chances_pct_of_conversion"` |

**Pasos internos**:
1. `.strip().lower()` — quita espacios y pone minúsculas
2. `% → pct` — **antes** de limpiar (evita pérdida de información)
3. `\n /−,` → `_` — separadores a guion bajo
4. Elimina `( ) ' " . ·`
5. Colapsa múltiples `_` → uno solo
6. Quita `_` al inicio y final

> **Por qué `%` → `pct` y no borrar `%`**: si borramos `%`, las columnas `"Shots on target"` y `"Shots on target, %"` quedarían ambas como `shots_on_target` — **nombre duplicado**. Usar `pct` las diferencia: `shots_on_target` vs `shots_on_target_pct`.

#### `convertir_porcentajes(df)`

Detecta columnas object con valores como `"42,5%"` o `"83%"` y las convierte a decimal:

```python
"9%"   → 0.09
"83%"  → 0.83
"42,5%" → 0.425  # coma decimal europea
```

Solo actúa sobre columnas que NO están en `_COLS_TEXTO = {"player_name", "team", "position", "nationality", "foot"}`.

#### `reemplazar_caracteres(df, caracteres, columnas=None)`

Elimina valores especiales que no son NaN pero deberían serlo:

```python
from cleaning import reemplazar_caracteres

# El dataset InStat usa "-" para "sin dato"
df = reemplazar_caracteres(df, ["-", "N/A"])
# En columnas numéricas: reemplaza por NaN (para luego rellenar con 0)
# En columnas de texto: reemplaza por ""
```

> **Nota**: InStat usa `"-"` para jugadores sin datos (ej. un portero sin goles). Después de la limpieza esos valores quedan como `0.0` gracias a `rellenar_nulos()`.

#### `eliminar_columnas(df, columnas)`

Útil post-limpieza para quitar columnas irrelevantes para el análisis:

```python
from cleaning import eliminar_columnas

df_cleaned = eliminar_columnas(df_cleaned, [
    'national_team_last_match_date_mmyy',
    'youth_national_team_last_match_date_mmyy'
])
```

---

## 4. Transformación — `transforming.py`

### ¿Por qué transformar a P90 y no usar valores acumulados?

Los valores acumulados (goles totales, pases totales) mezclan rendimiento con tiempo jugado. Un jugador que juega 3000 minutos acumula más que uno que juega 900, aunque sea peor en cada acción.

**Ejemplo**:

| Jugador | Minutos | Goles | Goles P90 |
|---------|---------|-------|-----------|
| A       | 3000    | 20    | **0.60**  |
| B       | 900     | 9     | **0.90**  |

Sin P90 parece que A es mejor. Con P90 vemos que B es más eficiente.

> **P90** = (valor acumulado / minutos jugados) × 90

### ¿Por qué P90 es una **transformación** y no un KPI?

- **Transformación**: operación matemática directa sobre una métrica existente. `goals → goals_p90`. No crea información nueva, solo la hace comparable.
- **KPI**: combina múltiples métricas y añade interpretación. `finishing_quality = goals_p90 − xg_expected_goals_p90`. Esto requiere criterio analítico.

### `calcular_p90(df, col_minutos="minutes_played", excluir=None, sufijo="_p90", min_minutos=0)`

Transforma todas las métricas acumulativas elegibles:

```python
from transforming import calcular_p90

df_p90 = calcular_p90(df_cleaned)
# [calcular_p90] 46 columnas transformadas a P90.
# df_p90.shape → (495, 127) — 81 originales + 46 nuevas _p90
```

**Qué se excluye automáticamente**:

```
1. Columnas en _EXCLUIR_POR_DEFECTO:
   player_num, age, height, weight, instat_index,
   minutes_played, matches_played, starting_lineup_appearances,
   substitute_out, substitutes_in,
   xg_per_shot, xg_per_goal, xg_conversion, ... (xG ratios)

2. Columnas que ya son ratios:
   "_pct" en el nombre → shots_on_target_pct, chances_pct_of_conversion
   "_per_" en el nombre → xg_per_shot, xg_per_goal

3. Columnas de texto (dtype object)

4. La propia columna de minutos
```

> **Regla clave**: si una métrica ya es un ratio (porcentaje, valor por disparo, etc.), convertirla a P90 no tiene sentido matemático. Una tasa de conversión del 28% P90 no significa nada.

**Cómo excluir columnas adicionales**:

```python
df_p90 = calcular_p90(df_cleaned, excluir=["yellow_cards", "red_cards"])
```

### `calcular_percentiles(df, metricas)`

Calcula en qué percentil se ubica cada jugador respecto a la liga:

```python
from transforming import calcular_percentiles

metrics_pct = ['goals_p90', 'assists_p90', 'xg_expected_goals_p90', 'expected_assists_p90']
df_pct = calcular_percentiles(df_p90, metrics_pct)
# Nuevas columnas: goals_p90_pct, assists_p90_pct, ...
```

**Fórmula**: `percentil = rank(pct=True) × 100`

### ¿Por qué los percentiles son **transformación** y no KPI?

Son una normalización estadística, no una métrica nueva. Le dicen dónde está un jugador respecto al resto, sin combinar métricas ni añadir criterio analítico. Son la herramienta base para hacer los radares.

### `filtrar_minutos(df, min_minutos=900, col_minutos="minutes_played")`

Filtra jugadores con pocos minutos para evitar estadísticas infladas:

```python
from transforming import filtrar_minutos

df_filtered = filtrar_minutos(df_pct, min_minutos=900)
# 495 → ~250 jugadores con al menos 900 min (≈ 10 partidos completos)
```

> **Cuándo filtrar**: **solo antes de graficar o hacer tablas finales**, nunca durante la transformación base. Si filtras antes, pierdes contexto de la liga completa para calcular percentiles.

**Orden correcto**:
```python
df_p90      = calcular_p90(df_cleaned)         # transforma todos
df_pct      = calcular_percentiles(df_p90, …)  # percentiles vs liga completa
df_filtered = filtrar_minutos(df_pct, 900)     # filtra para análisis final
```

---

## 5. KPIs por perfil de jugador

### `calcular_kpis_perfil(df, tipo="ofensivo")`

Crea métricas derivadas específicas para cada rol táctico. **Requiere que el df haya pasado por `calcular_p90` primero.**

#### Perfil Ofensivo

Métricas clave: finalización, eficiencia, calidad de remate.

| KPI | Fórmula | Interpretación |
|-----|---------|----------------|
| `finishing_quality` | `goals_p90 − xg_expected_goals_p90` | >0: supera expectativas; <0: infrarendimiento |
| `chance_conversion_pct` | `chances_pct_of_conversion × 100` | % de ocasiones convertidas |
| `shot_on_target_pct` | `shots_on_target_pct × 100` | % de remates a puerta |

```python
df_ofensivo = calcular_kpis_perfil(df_filtered, tipo="ofensivo")
df_delanteros = df_ofensivo[df_ofensivo["position"] == "F"]
```

#### Perfil Creativo

Métricas clave: pases, pases clave, centros.

| KPI | Fórmula | Interpretación |
|-----|---------|----------------|
| `pass_accuracy_pct` | `accurate_passes_pct × 100` | % pases precisos |
| `cross_accuracy_pct` | `accurate_crosses_pct × 100` | % centros precisos |
| `key_pass_ratio` | `(key_passes / passes) × 100` | % de pases que son clave |

#### Perfil Defensivo

Métricas clave: presión, recuperaciones, duelos aéreos.

| KPI | Fórmula | Interpretación |
|-----|---------|----------------|
| `pressure_index_p90` | `ball_interceptions_p90 + tackles_successful_p90 + ball_recoveries_p90` | Volumen de acciones defensivas exitosas |
| `tackle_success_pct` | `tackles_won_pct × 100` | % de tackles ganados |
| `aerial_success_pct` | `air_challenges_won_pct × 100` | % de duelos aéreos ganados |

#### Perfil Físico

Métricas clave: volumen de acciones, duelos totales, regates.

| KPI | Fórmula | Interpretación |
|-----|---------|----------------|
| `action_success_pct` | `successful_actions_pct × 100` | % de acciones exitosas |
| `duel_win_pct` | `challenges_won_pct × 100` | % de duelos ganados |
| `dribble_success_pct` | `successful_dribbles_pct × 100` | % de regates completados |

### KPI compuesto: xG+xA P90

Participación ofensiva esperada total (sin depender de si el gol/asistencia ocurrió):

```python
df_filtered['xg_xa_p90'] = (
    df_filtered['xg_expected_goals_p90'] + df_filtered['expected_assists_p90']
).round(3)
```

Este KPI permite comparar jugadores de roles distintos (delantero, mediapunta, extremo) en una misma escala de peligrosidad.

---

## 6. Visualización — `graficos.py`

### Tema visual global

Todos los gráficos usan un tema oscuro consistente definido via `plt.rcParams`:

```python
plt.rcParams.update({
    'figure.facecolor':  '#0d0d0d',  # fondo negro
    'axes.facecolor':    '#1a1a2e',  # fondo del eje azul oscuro
    'text.color':        '#f0f0f0',  # texto casi blanco
    'grid.color':        '#2a2a3e',  # grid sutil
})
```

### `plot_ranking(df, metrica, titulo, top_n=10, color)`

Ranking horizontal por cualquier métrica. Incluye línea de media de la liga.

```python
from graficos import plot_ranking

plot_ranking(df_filtered, "assists_p90", "TOP 10 — Asistidores P90", color="#ff6b35")
```

**Cómo funciona**:
1. `df.nlargest(top_n, metrica)` → top N
2. `.sort_values(ascending=True)` → el más alto queda arriba
3. `ax.barh()` → barras horizontales
4. `ax.axvline(media)` → línea punteada de referencia

### `plot_radar(df, jugador, metricas, etiquetas, color, jugador2=None)`

Radar chart estilo StatsBomb con percentiles (0-100), anillos alternados y header con nombre, equipo y posición.

```python
from graficos import plot_radar

metricas = ["goals_p90", "assists_p90", "xg_expected_goals_p90",
            "expected_assists_p90", "shots_p90", "key_passes_p90"]
etiquetas = ["Goles P90", "Asist P90", "xG P90", "xA P90", "Remates P90", "Pases Clave P90"]

plot_radar(df_filtered, "Kevin De Bruyne", metricas, etiquetas, color="#ffcc00")

# Comparación de dos jugadores:
plot_radar(df_filtered, "Mohamed Salah", metricas, etiquetas,
           color="#00d4ff", jugador2="Diogo Jota", color2="#ff6b35")
```

**El radar muestra percentiles, no valores absolutos**. Así un extremo y un delantero centro son comparables.

### `plot_kpis_perfil(df, top_n=10)`

Panel 2×2 con los mejores jugadores por la métrica principal de cada perfil:

```
┌─────────────────────┬─────────────────────┐
│ Ofensivos (goals_p90)│ Creativos (key_pass) │
├─────────────────────┼─────────────────────┤
│ Defensivos (pressure)│ Físicos (total_act.)  │
└─────────────────────┴─────────────────────┘
```

### `plot_ranking_xg_xa(top, top_n=15)`

Barras apiladas que separan visualmente la contribución de xG y xA:

```python
plot_ranking_xg_xa(top_15)
```

Las barras azules (`xG P90`) + naranjas (`xA P90`) suman el KPI total de participación ofensiva.

### `generar_informe_jugador(df, nombre, color)`

Informe completo en dos partes:
1. **Radar de percentiles** de las 6 métricas P90 principales
2. **Tabla comparativa** con valor real, media de liga, diferencia (coloreada en verde/rojo) y percentil

```python
from graficos import generar_informe_jugador

generar_informe_jugador(df_filtered, "Harry Kane", color="#00d4ff")
```

> **Requiere** que el df tenga `xg_xa_p90` (calculado en la celda de KPIs).

---

## 7. Automatización: el flujo completo

La clave de la automatización es que **el mismo pipeline funciona con cualquier dataset del mismo proveedor**:

```python
import reading as rd
from cleaning import get_cleaned_df, eliminar_columnas
from transforming import calcular_p90, calcular_percentiles, filtrar_minutos
from graficos import generar_informe_jugador, plot_kpis_perfil

# 1. Cargar
df = rd.file_to_df("datos/nueva_liga.csv")

# 2. Limpiar
df_clean = get_cleaned_df(df)
df_clean = eliminar_columnas(df_clean, ['national_team_last_match_date_mmyy',
                                         'youth_national_team_last_match_date_mmyy'])
# 3. Transformar
df_p90 = calcular_p90(df_clean)
df_pct = calcular_percentiles(df_p90, ['goals_p90', 'assists_p90',
                                        'xg_expected_goals_p90', 'expected_assists_p90'])
# 4. Filtrar
df_filtered = filtrar_minutos(df_pct, min_minutos=900).copy()
df_filtered['xg_xa_p90'] = (df_filtered['xg_expected_goals_p90']
                              + df_filtered['expected_assists_p90']).round(3)

# 5. Analizar y visualizar
plot_kpis_perfil(df_filtered)
generar_informe_jugador(df_filtered, "nombre del jugador")
```

**Cambia solo la línea 1** para analizar otra liga o temporada.

---

## 8. Conceptos de Football Analytics

### Expected Goals (xG)

Probabilidad de que un remate se convierta en gol basada en características del disparo (distancia, ángulo, tipo de remate, parte del cuerpo, situación de juego). Valor entre 0 y 1 por disparo.

- `xg_expected_goals`: xG acumulado en la temporada
- `xg_per_shot`: xG promedio por disparo (calidad de los remates)
- `xg_conversion`: ratio goles/xG (>1 por encima del modelo, <1 por debajo)

### Expected Assists (xA)

Probabilidad de que un pase resulte en asistencia de gol. Mide la calidad de las situaciones creadas, independientemente de si el compañero marca.

### Métricas P90 vs acumuladas

| Situación | Usar acumulada | Usar P90 |
|-----------|---------------|----------|
| Premios de temporada | ✓ | — |
| Comparar jugadores con diferente minutos | — | ✓ |
| Valoración de rendimiento | — | ✓ |
| Scout de jugadores | — | ✓ |

### Umbrales comunes de minutos jugados

| Umbral | Equivale a | Uso típico |
|--------|-----------|-----------|
| 450 min | ~5 partidos completos | Mínimo análisis básico |
| 900 min | ~10 partidos | Estándar de la industria |
| 1800 min | ~20 partidos | Alta confiabilidad estadística |

### Percentil vs Z-score

| Método | Rango | Ventaja | Desventaja |
|--------|-------|---------|------------|
| Percentil | 0-100 | Intuitivo, no afectan outliers | No revela magnitud de diferencia |
| Z-score | -∞ a +∞ | Revela distancia en desviaciones estándar | Sensible a outliers, menos intuitivo |

Para comunicación con entrenadores/directivos → percentiles. Para modelos estadísticos → z-score.

### Posiciones

|Codigo | Posicion | Descripcion |
|--------|-----------|-----------|
| LD | Lateral izquierdo (Left Defender) | Defensa por banda izquierda |
| RD | Lateral derecho (Right Defender) | Defensa por banda derecha |
| CD | Central (Center Defender) | Defensa central |
| DM | Mediocentro defensivo (Defensive Midfielder) | Recuperación y equilibrio |
| CM | Mediocentro (Central Midfielder) | Organización y distribución |
| RM | Extremo derecho / interior derecho | Juego ofensivo por derecha |
| LM | Extremo izquierdo / interior izquierdo | Juego ofensivo por izquierda |
| F | Delantero (Forward) | Finalización / ataque |

---

## 9. Tips de programación en Python

### `from __future__ import annotations`

Permite usar la sintaxis moderna de type hints (`list[str] | None`) en Python 3.9, donde normalmente solo está disponible desde 3.10+.

```python
from __future__ import annotations  # ← siempre al principio del archivo

def calcular_p90(df: pd.DataFrame, excluir: list[str] | None = None) -> pd.DataFrame:
    ...
```

Sin este import, Python 3.9 lanza `TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'`.

### Sets para exclusiones eficientes

Usar `set` en lugar de `list` para búsquedas de pertenencia:

```python
# ❌ Lento: O(n) por cada lookup
excluir = ["player_num", "age", "height", ...]
if col in excluir:  # recorre toda la lista

# ✓ Rápido: O(1) por cada lookup
excluir = {"player_num", "age", "height", ...}
if col in excluir:  # hash lookup instantáneo
```

La unión de sets con `|`:

```python
excluir_total = _EXCLUIR_POR_DEFECTO | excluir_extra | {col_minutos}
```

### `**kwargs` para pasar argumentos opcionales

Permite que una función wrapper pase argumentos extras a la función interna sin conocerlos:

```python
def file_to_df(ruta, **kwargs):
    ...
    return lector(ruta, **kwargs)

# El usuario puede pasar sep, encoding, etc.:
df = file_to_df("datos.csv", sep=";", encoding="latin-1")
```

### Evitar `SettingWithCopyWarning`

```python
# ❌ Peligroso con pandas 2.0+ (puede modificar el DataFrame original o no)
df_filtered = filtrar_minutos(df_pct, 900)
df_filtered['nueva_col'] = ...  # ⚠️ Warning

# ✓ Correcto: trabajar sobre copia explícita
df_filtered = filtrar_minutos(df_pct, 900).copy()
df_filtered['nueva_col'] = ...  # sin warning
```

### `replace(0, pd.NA)` para evitar divisiones por cero

```python
minutos = df[col_minutos].replace(0, pd.NA)
df[col + "_p90"] = df[col] / minutos * 90  # NaN si minutos==0, no error
```

Preferible a `if minutos == 0: continue` porque funciona vectorialmente en todo el DataFrame.

### `select_dtypes(include="number")`

Selecciona solo columnas numéricas sin tener que listarlas manualmente:

```python
cols_numericas = df.select_dtypes(include="number").columns.tolist()
```

Equivalente a filtrar por `dtype` como `int64`, `float64`, etc.

### Try/except para imports opcionales

```python
try:
    from IPython.display import display
except ImportError:
    display = print  # fallback fuera de Jupyter
```

Hace que el módulo funcione tanto dentro de Jupyter como en scripts normales.

### `nlargest()` vs `sort_values().head()`

```python
# ❌ Más lento: ordena todo el DataFrame
df.sort_values("goals_p90", ascending=False).head(10)

# ✓ Más rápido: usa un heap de tamaño N
df.nlargest(10, "goals_p90")
```

Para N pequeños (top 10, 15), `nlargest` es significativamente más eficiente.

### Encadenamiento de métodos (method chaining)

```python
# ✓ Legible y eficiente: una sola pasada
top_delanteros = (
    df_pct
    [df_pct['position'] == 'F']
    .nlargest(10, 'xg_expected_goals_p90_pct')
    [cols_view]
    .style.format(precision=2)
    .background_gradient(cmap='Greens')
)
```

### `rank(pct=True)`

Calcula el rango relativo (percentil decimal) de cada valor en una serie:

```python
serie = pd.Series([10, 20, 30, 40, 50])
serie.rank(pct=True)
# 0    0.2
# 1    0.4
# 2    0.6
# 3    0.8
# 4    1.0

# Multiplicar por 100 para obtener percentil 0-100:
serie.rank(pct=True).mul(100).round(1)
```

---

## 10. Errores comunes y cómo evitarlos

### `AttributeError: module 'X' has no attribute 'Y'`

**Causa**: Jupyter cached la versión anterior del módulo al importarlo.

**Solución A** (recomendada): Reiniciar el kernel.

**Solución B** (para desarrollo rápido):
```python
import importlib
import reading as rd
importlib.reload(rd)
```

### `TypeError: unsupported operand type(s) for |`

**Causa**: Python 3.9 no soporta `list[str] | None` sin el import especial.

**Solución**: Añadir al principio del archivo:
```python
from __future__ import annotations
```

### Columnas con nombres duplicados después de limpiar

**Causa**: Borrar `%` en lugar de reemplazar por `pct` hace que `"Shots"` y `"Shots, %"` → ambas `"shots"`.

**Solución**: `col.replace("%", "pct")` antes de limpiar el resto del nombre.

### `SettingWithCopyWarning`

**Causa**: Asignar a un DataFrame que es una vista (slice) de otro.

**Solución**: Usar `.copy()` explícito al crear el subset:
```python
df_filtered = filtrar_minutos(df_pct, 900).copy()
```

### P90 de columnas que ya son ratios

**Causa**: `chances_pct_of_conversion` no termina en `_pct`, entonces `calcular_p90` la transforma incorrectamente.

**Solución**: `_es_ratio` detecta `"_pct"` en cualquier parte del nombre (no solo al final):
```python
def _es_ratio(nombre_col: str) -> bool:
    return "_pct" in nombre_col or "_per_" in nombre_col
```

### Jugador no encontrado en `plot_radar`

**Causa**: Diferencia en espacios, tildes o mayúsculas.

**Debug**:
```python
# Buscar el nombre exacto
df[df['player_name'].str.contains("De Bruyne", case=False)]
```

---

## Resumen de funciones por módulo

### `reading.py`
| Función | Descripción |
|---------|-------------|
| `file_to_df(ruta, **kwargs)` | Lector automático por extensión |
| `leer_csv(ruta, sep, encoding)` | Lee CSV |
| `leer_excel(ruta, hoja)` | Lee Excel |
| `leer_json(ruta)` | Lee JSON |
| `leer_xml(ruta, etiqueta_fila, fuente)` | Lee XML genérico o F24 |
| `inspect_quality(df, nombre)` | Diagnóstico rápido |

### `cleaning.py`
| Función | Descripción |
|---------|-------------|
| `get_cleaned_df(df)` | Pipeline completo de limpieza |
| `normalizar_columnas(df)` | Snake_case |
| `eliminar_duplicados(df)` | Filas exactamente iguales |
| `eliminar_columnas_nulas(df, umbral)` | Columnas con >umbral% nulos |
| `convertir_porcentajes(df)` | `"83%"` → `0.83` |
| `convertir_numericos(df)` | Strings numéricos → float |
| `normalizar_texto_utf8(df)` | Limpia caracteres raros |
| `rellenar_nulos(df, valor_str, valor_num)` | NaN → 0 o "-" |
| `reemplazar_caracteres(df, caracteres)` | `-` → NaN/`""` |
| `eliminar_columnas(df, columnas)` | Borrar columnas específicas |

### `transforming.py`
| Función | Descripción |
|---------|-------------|
| `calcular_p90(df, excluir, sufijo, min_minutos)` | Normaliza a por 90 min |
| `calcular_percentiles(df, metricas)` | Percentil 0-100 por métrica |
| `calcular_kpis_perfil(df, tipo)` | KPIs por perfil táctico |
| `filtrar_minutos(df, min_minutos)` | Filtra jugadores con pocos min |

### `graficos.py`
| Función | Descripción |
|---------|-------------|
| `plot_ranking(df, metrica, titulo, top_n, color)` | Ranking horizontal |
| `plot_radar(df, jugador, metricas, etiquetas, color, jugador2)` | Radar de percentiles |
| `plot_kpis_perfil(df, top_n)` | Panel 2×2 de perfiles |
| `plot_ranking_xg_xa(top, top_n)` | Barras apiladas xG+xA |
| `generar_informe_jugador(df, nombre, color)` | Radar + tabla comparativa |

---

*Curso MPAD M3 · Módulo: Data Analysis en Football · Clase 2*
