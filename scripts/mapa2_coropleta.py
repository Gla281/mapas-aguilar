"""Mapa 2: coropleta de compromisos de la PCM por departamento.

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python.exe scripts\\mapa2_coropleta.py

Lee datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv y
datos/gadm41_PER_1.json; escribe mapas/mapa2_coropleta.png a 200 ppp.

Decisiones:
- Se cuenta por la columna REGIÓN (el departamento que declara la PCM), no por
  dónde caen las coordenadas: 24 filas tienen coordenadas en otro departamento
  (ver mapa1_puntos.py) y el dato declarado es más confiable que esas coordenadas.
- GADM 4.1 parte Lima en "Lima" (región) y "Lima Province" (Lima Metropolitana).
  Se funden en un solo departamento Lima para el mapa.
- Clases fijas (1-10, 11-25, 26-50, 51-100, más de 100) en vez de cortes
  calculados, para que la leyenda se lea en números redondos.
- Los departamentos que no aparecen en el CSV van en gris: no tienen
  compromisos abiertos en este registro (no es lo mismo que "cero conflictos").
"""

import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import mapclassify
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
DEPARTAMENTOS = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

CORTES = [10, 25, 50, 100]  # límites superiores; la última clase es "más de 100"
ETIQUETAS = ["1 a 10", "11 a 25", "26 a 50", "51 a 100", "Más de 100"]
# Rampa secuencial azul (claro -> oscuro), un solo tono.
COLORES = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0e3d7e"]
GRIS = "#dcdcdc"
TINTA = "#1f2937"
TINTA_SUAVE = "#6b7280"

# Nombres de GADM sin espacios -> nombre para mostrar
NOMBRES = {"LaLibertad": "La Libertad", "MadredeDios": "Madre de Dios", "SanMartín": "San Martín"}


def clave(texto: str) -> str:
    """Sin tildes, mayúsculas y sin espacios: 'SAN MARTIN' == 'SanMartín'."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sin_tildes.upper().replace(" ", "")


def departamentos_con_conteo():
    """Devuelve (departamentos de GADM con su n.º de compromisos, filas del CSV).

    Lanza ValueError si alguna región del CSV no encuentra departamento en GADM.
    """
    df = pd.read_csv(CSV, sep=";", encoding="cp1252", dtype=str)
    conteo = df["REGIÓN"].str.strip().map(clave).value_counts().rename("compromisos")

    deps = gpd.read_file(DEPARTAMENTOS)[["NAME_1", "geometry"]]
    deps["NAME_1"] = deps["NAME_1"].replace({"LimaProvince": "Lima"})
    deps = deps.dissolve(by="NAME_1", as_index=False)
    deps["nombre"] = deps["NAME_1"].map(lambda n: NOMBRES.get(n, n))
    deps["clave"] = deps["NAME_1"].map(clave)

    deps = deps.merge(conteo, left_on="clave", right_index=True, how="left")
    sin_pareja = set(conteo.index) - set(deps["clave"])
    if sin_pareja:
        raise ValueError(f"regiones del CSV sin departamento en GADM: {sin_pareja}")

    con = deps["compromisos"].notna()
    clases = mapclassify.UserDefined(deps.loc[con, "compromisos"],
                                     bins=CORTES + [deps.loc[con, "compromisos"].max()])
    deps.loc[con, "clase"] = clases.yb
    return deps, len(df)


def main() -> int:
    try:
        deps, n_filas = departamentos_con_conteo()
    except ValueError as e:
        print("ERROR:", e)
        return 1
    con_datos = deps[deps["compromisos"].notna()].copy()

    # Proyección UTM 18S para que el Perú no salga estirado.
    deps_p = deps.to_crs(32718)
    con_p = con_datos.to_crs(32718)

    fig, ax = plt.subplots(figsize=(7.5, 9.5))
    deps_p[deps_p["compromisos"].isna()].plot(ax=ax, color=GRIS, edgecolor="white", linewidth=0.8)
    for i, color in enumerate(COLORES):
        sub = con_p[con_p["clase"] == i]
        if len(sub):
            sub.plot(ax=ax, color=color, edgecolor="white", linewidth=0.8)

    # Etiqueta con el número en cada departamento con datos.
    halo = [pe.withStroke(linewidth=2.5, foreground="white")]
    for _, fila in con_p.iterrows():
        p = fila.geometry.representative_point()
        ax.annotate(f"{int(fila['compromisos'])}", (p.x, p.y), ha="center", va="center",
                    fontsize=8.5, fontweight="bold", color=TINTA, path_effects=halo)

    ax.set_axis_off()
    ax.set_aspect("equal")

    n_con = len(con_p)
    handles = [Patch(facecolor=c, edgecolor="none", label=e) for c, e in zip(COLORES, ETIQUETAS)]
    handles.append(Patch(facecolor=GRIS, edgecolor="none", label="Sin compromisos en el registro"))
    ax.legend(handles=handles, title="Compromisos abiertos", loc="lower left", frameon=False,
              fontsize=8.5, title_fontsize=9, alignment="left", labelcolor=TINTA)

    fig.suptitle("Compromisos abiertos del Estado en espacios de diálogo",
                 x=0.06, y=0.975, ha="left", fontsize=13, fontweight="bold", color=TINTA)
    fig.text(0.06, 0.945,
             f"Por departamento · {int(con_p['compromisos'].sum())} compromisos en {n_con} "
             "departamentos · junio de 2026",
             ha="left", fontsize=9.5, color=TINTA_SUAVE)
    fig.text(0.06, 0.025,
             "Fuente: PCM, Secretaría de Gestión Social y Diálogo, «Compromisos abiertos en espacios de\n"
             "diálogo» (datosabiertos.gob.pe, jun. 2026). Límites: GADM 4.1. Departamento según la columna\n"
             "REGIÓN del registro. Lima incluye Lima Metropolitana.",
             ha="left", va="bottom", fontsize=7, color=TINTA_SUAVE, linespacing=1.4)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.08)

    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200, facecolor="white")
    plt.close(fig)

    # Resumen
    tabla = con_datos.sort_values("compromisos", ascending=False)[["nombre", "compromisos"]]
    print(tabla.to_string(index=False))
    print(f"Total: {int(tabla['compromisos'].sum())} de {n_filas} filas del CSV")
    print("Sin compromisos (gris):", ", ".join(sorted(deps.loc[deps["compromisos"].isna(), "nombre"])))
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
