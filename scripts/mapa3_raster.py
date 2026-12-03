"""Mapa 3: cambio de población por distrito en Cusco, 2000-2020 (WorldPop).

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python.exe scripts\\mapa3_raster.py

Pasos:
1. Recorta los rasters de WorldPop 2000 y 2020 al departamento de Cusco
   (contorno de GADM 4.1 nivel 1) y guarda los recortes en datos/derivados/.
2. Suma la población de cada distrito (GADM 4.1 nivel 3) con rasterstats.
3. Calcula el cambio porcentual 2000-2020 y la densidad (hab./km²).
4. Escribe mapas/indicadores.csv y mapas/mapa3_raster.png (200 ppp).

Decisiones:
- Suma por distrito con la regla por defecto de rasterstats: una celda cuenta
  para el distrito que contiene su centro. Con all_touched=True las celdas del
  borde se contarían en dos distritos y el total de Cusco subiría ~25 %.
  El script compara la suma de los distritos con el total del recorte.
- El área se calcula en la proyección equivalente de Albers para Sudamérica
  (ESRI:102033), que conserva superficies; la densidad usa esa área.
- WorldPop 1 km "Global 2000-2020" es una estimación por modelo, no un censo,
  y para el Perú sobreestima la población de 2020. El cambio porcentual
  hereda ese sesgo (ver el resumen que imprime el script).
"""

import re
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.patches import Patch
from rasterio.mask import mask
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
DERIVADOS = DATOS / "derivados"
DEPARTAMENTOS = DATOS / "gadm41_PER_1.json"
DISTRITOS = DATOS / "gadm41_PER_3.json"
RASTER = DATOS / "per_ppp_{anio}_1km_Aggregated.tif"
TABLA = RAIZ / "mapas" / "indicadores.csv"
MAPA = RAIZ / "mapas" / "mapa3_raster.png"

DEPARTAMENTO = "Cusco"
ANIOS = (2000, 2020)
CRS_AREA = "ESRI:102033"  # Albers equivalente, Sudamérica
CRS_MAPA = 32719  # UTM 19S: Cusco cae casi entero en esa zona

# Clases del cambio porcentual, simétricas alrededor de cero: tres tonos de rojo
# (pérdida), gris (casi sin cambio) y tres de azul (crecimiento).
CORTES = [-np.inf, -25, -10, -2, 2, 10, 25, np.inf]
ETIQUETAS = ["Pierde más de 25 %", "Pierde 10 a 25 %", "Pierde 2 a 10 %", "Entre −2 y +2 %",
             "Gana 2 a 10 %", "Gana 10 a 25 %", "Gana más de 25 %"]
COLORES = ["#b3261e", "#ec6f70", "#f6b8b8", "#efefef", "#9dc8f7", "#338ced", "#1757ac"]
TINTA = "#1f2937"
TINTA_SUAVE = "#6b7280"


def separar(nombre: str) -> str:
    """GADM junta palabras ('SanJeronimo', 'LaConvención'): les devuelve el espacio."""
    return re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", nombre)


def recortar(anio: int, contorno: gpd.GeoSeries) -> Path:
    """Recorta el raster de un año al contorno y lo guarda; devuelve la ruta."""
    salida = DERIVADOS / f"per_ppp_{anio}_1km_{DEPARTAMENTO.lower()}.tif"
    with rasterio.open(str(RASTER).format(anio=anio)) as src:
        datos, transform = mask(src, contorno.to_crs(src.crs).geometry, crop=True, nodata=src.nodata)
        perfil = src.profile | {"height": datos.shape[1], "width": datos.shape[2],
                                "transform": transform, "compress": "deflate"}
    DERIVADOS.mkdir(exist_ok=True)
    with rasterio.open(salida, "w", **perfil) as dst:
        dst.write(datos)
    return salida


def total_raster(ruta: Path) -> float:
    with rasterio.open(ruta) as src:
        a = src.read(1, masked=True)
    return float(a.sum())


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    dep = gpd.read_file(DEPARTAMENTOS).query("NAME_1 == @DEPARTAMENTO")
    dist = gpd.read_file(DISTRITOS).query("NAME_1 == @DEPARTAMENTO").reset_index(drop=True)
    if dep.empty or dist.empty:
        print(f"ERROR: {DEPARTAMENTO} no está en GADM")
        return 1

    tabla = pd.DataFrame({
        "gid_3": dist["GID_3"],
        "provincia": dist["NAME_2"].map(separar),
        "distrito": dist["NAME_3"].map(separar),
        "area_km2": dist.to_crs(CRS_AREA).area / 1e6,
    })

    print(f"{DEPARTAMENTO}: {len(dist)} distritos en GADM 4.1")
    for anio in ANIOS:
        recorte = recortar(anio, dep)
        stats = zonal_stats(dist, str(recorte), stats=["sum", "count"])
        tabla[f"pob_{anio}"] = [z["sum"] if z["sum"] is not None else np.nan for z in stats]
        sin_celdas = tabla.loc[[z["count"] == 0 for z in stats], "distrito"].tolist()
        total = total_raster(recorte)
        suma = tabla[f"pob_{anio}"].sum()
        print(f"  {anio}: recorte {recorte.relative_to(RAIZ)} | total {total:,.0f} | "
              f"suma distritos {suma:,.0f} ({(suma / total - 1) * 100:+.2f} %) | "
              f"distritos sin celdas: {sin_celdas or 'ninguno'}")

    a0, a1 = ANIOS
    tabla["cambio_pct"] = (tabla[f"pob_{a1}"] / tabla[f"pob_{a0}"] - 1) * 100
    for anio in ANIOS:
        tabla[f"densidad_{anio}"] = tabla[f"pob_{anio}"] / tabla["area_km2"]

    tabla = tabla.sort_values(["provincia", "distrito"]).reset_index(drop=True)
    redondeo = {"area_km2": 1, f"pob_{a0}": 0, f"pob_{a1}": 0, "cambio_pct": 1,
                f"densidad_{a0}": 1, f"densidad_{a1}": 1}
    TABLA.parent.mkdir(exist_ok=True)
    # utf-8-sig para que Excel lea bien las tildes.
    salida = tabla.round(redondeo).astype({f"pob_{a0}": "Int64", f"pob_{a1}": "Int64"})
    salida.to_csv(TABLA, index=False, encoding="utf-8-sig")

    print("\nCambio porcentual por distrito:")
    print(tabla["cambio_pct"].describe(percentiles=[.1, .25, .5, .75, .9]).round(1).to_string())
    print("\nDistritos por clase:")
    clase = pd.cut(tabla["cambio_pct"], CORTES, labels=ETIQUETAS)
    print(clase.value_counts(sort=False).to_string())
    cols = ["provincia", "distrito", f"pob_{a0}", f"pob_{a1}", "cambio_pct"]
    orden = tabla.sort_values("cambio_pct")
    print("\nMás pérdida:\n" + orden.head(5)[cols].round(1).to_string(index=False))
    print("\nMás crecimiento:\n" + orden.tail(5)[cols].round(1).to_string(index=False))
    total0, total1 = tabla[f"pob_{a0}"].sum(), tabla[f"pob_{a1}"].sum()
    print(f"\nCusco: {total0:,.0f} -> {total1:,.0f} ({(total1 / total0 - 1) * 100:+.1f} %)")

    # Mapa
    geo = dist[["GID_3", "geometry"]].merge(tabla, left_on="GID_3", right_on="gid_3").to_crs(CRS_MAPA)
    geo["clase"] = pd.cut(geo["cambio_pct"], CORTES, labels=False)

    fig, ax = plt.subplots(figsize=(8, 8.6))
    for i, color in enumerate(COLORES):
        sub = geo[geo["clase"] == i]
        if len(sub):
            sub.plot(ax=ax, color=color, edgecolor="white", linewidth=0.5)
    provincias = geo.dissolve(by="provincia")
    provincias.boundary.plot(ax=ax, color=TINTA_SUAVE, linewidth=0.9)
    ax.set_axis_off()
    ax.set_aspect("equal")

    conteo = geo["clase"].value_counts()
    handles = [Patch(facecolor=c, edgecolor="#bdbdbd" if c == "#efefef" else "none",
                     label=f"{e}  ({conteo.get(i, 0)})")
               for i, (c, e) in enumerate(zip(COLORES, ETIQUETAS))]
    handles.append(plt.Line2D([], [], color=TINTA_SUAVE, linewidth=0.9, label="Límite de provincia"))
    ax.legend(handles=handles, title="Cambio de población 2000–2020\n(n.º de distritos)",
              loc="lower left", bbox_to_anchor=(-0.02, -0.02), frameon=False,
              fontsize=8.5, title_fontsize=9, alignment="left", labelcolor=TINTA)

    fig.suptitle(f"{DEPARTAMENTO}: cambio de población por distrito, 2000–2020",
                 x=0.05, y=0.975, ha="left", fontsize=13, fontweight="bold", color=TINTA)
    fig.text(0.05, 0.943,
             f"Población estimada del departamento: {total0 / 1e6:.2f} → {total1 / 1e6:.2f} millones ".replace(".", ",")
             +
             f"({(total1 / total0 - 1) * 100:+.0f} %) · {len(geo)} distritos",
             ha="left", fontsize=9.5, color=TINTA_SUAVE)
    fig.text(0.05, 0.02,
             "Fuente: WorldPop, «Global 2000–2020, 1 km, unconstrained» (estimación por modelo, no censo;\n"
             "para el Perú sobreestima la población de 2020). Límites: GADM 4.1. Población por distrito =\n"
             "suma de las celdas cuyo centro cae en el distrito.",
             ha="left", va="bottom", fontsize=7, color=TINTA_SUAVE, linespacing=1.4)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    fig.savefig(MAPA, dpi=200, facecolor="white")
    plt.close(fig)

    print(f"\nGuardado: {TABLA.relative_to(RAIZ)} y {MAPA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
