## 📁 Buenas prácticas: nombres de archivos y encoding

### 🔹 Nombres de archivos

Evita:
- Espacios → `mis datos.csv` ❌
- Acentos → `anio.csv` ❌
- Caracteres especiales → `data#1.csv` ❌

Problemas que generan:
- Errores en scripts (bash, Python)
- Conflictos en URLs y APIs
- Incompatibilidades entre sistemas (Linux vs Windows)
- Problemas en pipelines y cloud

✅ Recomendación:
- Usar minúsculas
- Separar con `_` o `-`
- Evitar acentos y caracteres especiales

Ejemplo:

jugadores_la_liga_2024.csv
match_events_statsbomb.json

---

### 🔤 Encoding (UTF-8)

Los archivos no guardan texto directamente, sino **bytes**.  
El encoding define cómo se interpretan esos bytes.

Problema sin UTF-8:
EspaÃ±a ❌

Con UTF-8:
España ✅

- Usar siempre `utf-8`

Ejemplo en pandas:
```python
df.to_csv("datos.csv", encoding="utf-8", index=False)