# Pre-work: Entorno de trabajo

Antes de comenzar a trabajar con datos, necesitamos un entorno donde ejecutar Python.

Existen dos formas principales:

1. Entorno local (instalado en tu ordenador)
2. Entorno en la nube (Google Colab)

En este módulo usaremos principalmente Google Colab.

## Opción 1: Python en local

Para trabajar en local necesitas:

- Instalar Python
- Tener un entorno para ejecutar código

La opción más común es instalar:

Anaconda

Incluye:
- Python
- Jupyter Notebook
- Librerías como pandas y numpy

### ¿Qué es Jupyter Notebook?

Es una herramienta que permite:
- Escribir código en bloques
- Ejecutarlo paso a paso
- Añadir explicaciones en texto

Es el estándar en análisis de datos.

## Opción 2: Google Colab

Google Colab es un entorno de Python en la nube.

Ventajas:
- No necesitas instalar nada
- Funciona desde el navegador
- Tiene muchas librerías ya instaladas
- Permite compartir notebooks fácilmente

Es el entorno que usaremos en esta clase.


### Ambiente Virtual 

Un **ambiente virtual** es un entorno aislado donde puedes instalar librerías de Python sin afectar el resto del sistema.

### ¿Por qué es importante?

En proyectos reales, distintas aplicaciones pueden necesitar **versiones diferentes de las mismas librerías**.  
El ambiente virtual evita conflictos entre ellas.

### Cómo crear y usar un ambiente virtual

#### 1. Crear el entorno

```bash
python -m venv prueba_modulo3
```
