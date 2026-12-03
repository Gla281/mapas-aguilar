# Mapas: compromisos del Estado en espacios de diálogo y población

Mapas del registro de compromisos abiertos que la Presidencia del Consejo de
Ministros (PCM) asumió en espacios de diálogo, a junio de 2026, y del cambio de
población por distrito en Cusco entre 2000 y 2020.

**Tablero:** https://gla281.github.io/mapas-aguilar/

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| [`index.html`](index.html) | Tablero con cuatro cifras clave y cuatro mapas interactivos (ver abajo). |
| [`mapas/mapa1_puntos.html`](mapas/mapa1_puntos.html) | Mapa 1: un punto por compromiso, con popup (caso, región, tipo). |
| [`mapas/mapa2_coropleta.png`](mapas/mapa2_coropleta.png) | Mapa 2: compromisos por departamento (coropleta, 200 ppp). |
| [`mapas/mapa3_raster.png`](mapas/mapa3_raster.png) | Mapa 3: cambio de población 2000–2020 por distrito en Cusco. |
| [`mapas/indicadores.csv`](mapas/indicadores.csv) | Tabla del mapa 3: población 2000 y 2020, cambio % y densidad por distrito de Cusco. |
| `scripts/` | Los scripts que descargan los datos y generan todo lo anterior. |
| `requirements.txt` | Librerías de Python con sus versiones. |

### El tablero

1. **Compromisos, uno por punto.** Los que comparten coordenada se agrupan y se
   abren al hacer clic. En naranja, los que caen en otro departamento que el declarado.
2. **Dónde se concentran.** Mapa de calor de los mismos puntos.
3. **Compromisos por departamento.** Muestra el número al pasar el cursor.
4. **Cusco.** La grilla de población 2020 de WorldPop y el cambio 2000–2020 por
   distrito, como dos capas que se prenden y se apagan.

Todo está en un solo archivo; el mapa base (OpenStreetMap) y Leaflet se cargan
de internet al abrirlo.

### Los tres mapas

- **Mapa 1** (`scripts/mapa1_puntos.py`): los 506 compromisos del CSV como puntos.
- **Mapa 2** (`scripts/mapa2_coropleta.py`): se cuentan los compromisos por la
  columna `REGIÓN` del CSV y se unen a los departamentos de GADM. Las 16 regiones
  del CSV encuentran su departamento; los otros 9 van en gris («sin compromisos
  en el registro»). Cinco clases fijas: 1–10, 11–25, 26–50, 51–100, más de 100.
- **Mapa 3** (`scripts/mapa3_raster.py`): se recortan los rasters de WorldPop a
  Cusco y se suma la población de cada distrito (cada celda cuenta para el
  distrito que contiene su centro). La suma de los distritos coincide con el
  total del recorte (diferencia de 0,4 %). El área para la densidad se calcula
  en una proyección que conserva superficies (ESRI:102033).

## Fuentes

Todas se descargaron el **2 de diciembre de 2026** con `scripts/descargar_datos.py`.
Ninguna pide credenciales.

| Fuente | Dirección |
|---|---|
| PCM, Secretaría de Gestión Social y Diálogo: «Compromisos abiertos en espacios de diálogo», junio de 2026 (CSV) | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| GADM 4.1, Perú, departamentos (nivel 1) | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| GADM 4.1, Perú, distritos (nivel 3) | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| WorldPop, población 2000, 1 km, sin restringir | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| WorldPop, población 2020, 1 km, sin restringir | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |

Mapa base: © colaboradores de OpenStreetMap.

## Errores encontrados al verificar

Ninguno se corrigió en los archivos originales: las correcciones están en los
scripts, documentadas al inicio de cada uno, y los popups del mapa 1 muestran
el valor original cuando se cambió algo.

**En el CSV de la PCM**

1. **Codificación.** El archivo es Windows-1252, no latin-1 ni UTF-8: trae
   comillas y guiones de Windows (bytes 0x92–0x96). Se lee como `cp1252`.
2. **29 latitudes con un «?» delante** (`?-14.8818`). Son todas de Puno, del caso
   «Cuenca de Llallimayo - Aruntani S.A.C. y CIEMSA Águilas» (IDs 374 a 431, no
   consecutivos). Sin el «?» caen en Puno. Se quita solo un «?» inicial; cualquier
   otro carácter raro deja la fila como no legible.
3. **13 latitudes positivas** (`3.48972`) en Loreto (IDs 13, 20, 24–33 y 47): caen
   en Colombia, a unos 393 km del Perú. Todo el Perú está al sur del ecuador, así
   que se les cambió el signo; corregidas caen en Loreto.
4. **24 coordenadas en otro departamento que el declarado:** 20 de Ucayali caen en
   Junín, 3 de Puno en Áncash y 1 de Cusco en Arequipa. No se corrigieron, porque
   no se sabe cuál de los dos datos está mal; en el mapa 1 van en naranja y el
   mapa 2 cuenta por el departamento declarado.
5. **Coordenadas repetidas:** los 506 compromisos caen en solo 61 lugares
   distintos. Muchos llevan la coordenada de su mesa de diálogo y no la del
   proyecto, así que el mapa de calor muestra sobre todo dónde están las mesas.

**En GADM 4.1**

6. Divide Lima en dos polígonos («Lima» y «Lima Province»); se fundieron en uno.
   Por eso trae 26 polígonos y el mapa tiene 25 departamentos.
7. Escribe nombres sin espacios (`LaLibertad`, `SanJeronimo`); se separan en la tabla.
8. Tiene 109 distritos para Cusco; los distritos creados en los últimos años no aparecen.

**En WorldPop**

9. Es una estimación por modelo, no un censo, y para el Perú **sobreestima la
   población de 2020**: la suma nacional da 35,9 millones. En Cusco da 1,09 millones
   en 2000 y 1,41 en 2020 (+29 %), un crecimiento mayor que el de los censos. Sirve
   para comparar distritos entre sí, no como cifra absoluta.

## Cómo reproducirlo

Con Python 3.13 en Windows:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\descargar_datos.py
.venv\Scripts\python.exe scripts\mapa1_puntos.py
.venv\Scripts\python.exe scripts\mapa2_coropleta.py
.venv\Scripts\python.exe scripts\mapa3_raster.py
.venv\Scripts\python.exe scripts\tablero.py
```

La carpeta `datos/` no se guarda en el repositorio; `descargar_datos.py` la vuelve
a crear. El tablero necesita la salida de `mapa3_raster.py`, así que ese va antes.
