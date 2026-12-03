"""Tablero: index.html en la raíz del repositorio con los cuatro mapas en folium.

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python.exe scripts\\mapa3_raster.py   # si no existe el recorte de Cusco
    .venv\\Scripts\\python.exe scripts\\tablero.py

Reutiliza la limpieza y los conteos de mapa1_puntos.py y mapa2_coropleta.py, y
la tabla y el recorte que deja mapa3_raster.py (mapas/indicadores.csv y
datos/derivados/per_ppp_2020_1km_cusco.tif).

Cada mapa es un documento folium completo dentro de un <iframe srcdoc>, así
todo queda en un solo archivo. Leaflet y los mosaicos de OpenStreetMap se
cargan de internet al abrirlo.
"""

import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap

import mapa1_puntos
import mapa2_coropleta
import mapa3_raster

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "index.html"
RECORTE_2020 = mapa3_raster.DERIVADOS / f"per_ppp_2020_1km_{mapa3_raster.DEPARTAMENTO.lower()}.tif"

TINTA = "#1f2937"
TINTA_SUAVE = "#6b7280"
GRIS_SIN_DATOS = mapa2_coropleta.GRIS

# Grilla de población: habitantes por celda (~1 km²), en naranja para no
# confundirse con el azul/rojo del cambio por distrito.
GRILLA_CORTES = [0, 10, 50, 250, 1000, np.inf]
GRILLA_ETIQUETAS = ["Menos de 10", "10 a 50", "50 a 250", "250 a 1000", "Más de 1000"]
GRILLA_COLORES = ["#fde3c8", "#fbb072", "#f4802f", "#c85a12", "#7a3306"]


def miles(n: float) -> str:
    """12345 -> '12 345' (separador de miles con espacio fino, como en la RAE)."""
    return f"{n:,.0f}".replace(",", " ")


def decimal(n: float, dec: int = 1) -> str:
    return f"{n:.{dec}f}".replace(".", ",")


def leyenda(titulo: str, items: list[tuple[str, str]], abajo: str = "24px", izq: str = "12px") -> folium.Element:
    filas = "".join(
        f"<div><span style='display:inline-block;width:14px;height:10px;margin-right:6px;"
        f"background:{c};border:1px solid #d1d5db'></span>{html.escape(e)}</div>"
        for c, e in items
    )
    return folium.Element(
        f"<div style='position:fixed;bottom:{abajo};left:{izq};z-index:9999;background:white;"
        f"padding:8px 12px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);"
        f"font:12px/1.5 system-ui,sans-serif;color:{TINTA}'><b>{html.escape(titulo)}</b>{filas}</div>"
    )


# ---------------------------------------------------------------- mapas

def mapa_calor(pts) -> folium.Map:
    m = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    HeatMap(pts[["lat", "lon"]].values.tolist(), radius=18, blur=16, min_opacity=0.3).add_to(m)
    m.get_root().html.add_child(folium.Element(
        "<div style='position:fixed;bottom:24px;left:12px;z-index:9999;background:white;"
        "padding:8px 12px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);"
        f"font:12px/1.5 system-ui,sans-serif;color:{TINTA};max-width:260px'>"
        "<b>Concentración de compromisos</b><br>Más intenso = más compromisos cerca. "
        "Muchos comparten la coordenada de su mesa de diálogo.</div>"))
    return m


def mapa_coropleta(deps) -> folium.Map:
    deps = deps.copy()
    deps["geometry"] = deps.geometry.simplify(0.01, preserve_topology=True)
    deps["dato"] = deps["compromisos"].map(
        lambda n: f"{int(n)} compromisos" if pd.notna(n) else "Sin compromisos en el registro")
    deps = deps[["nombre", "dato", "clase", "geometry"]]

    def estilo(f):
        c = f["properties"]["clase"]
        color = mapa2_coropleta.COLORES[int(c)] if c is not None and not pd.isna(c) else GRIS_SIN_DATOS
        return {"fillColor": color, "color": "white", "weight": 1, "fillOpacity": 0.85}

    m = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    folium.GeoJson(
        deps.to_json(),
        name="Compromisos por departamento",
        style_function=estilo,
        highlight_function=lambda f: {"weight": 3, "color": TINTA},
        tooltip=folium.GeoJsonTooltip(fields=["nombre", "dato"], aliases=["", ""], labels=False,
                                      style="font:13px system-ui,sans-serif"),
    ).add_to(m)
    items = list(zip(mapa2_coropleta.COLORES, mapa2_coropleta.ETIQUETAS))
    items.append((GRIS_SIN_DATOS, "Sin compromisos en el registro"))
    m.get_root().html.add_child(leyenda("Compromisos abiertos", items))
    return m


def imagen_grilla(ruta: Path):
    """Raster recortado -> imagen RGBA coloreada por clases y sus límites (lat/lon)."""
    with rasterio.open(ruta) as src:
        a = src.read(1, masked=True)
        b = src.bounds
    valores = a.filled(np.nan)
    rgba = np.zeros(valores.shape + (4,), dtype=np.uint8)
    clase = np.digitize(valores, GRILLA_CORTES[1:-1])
    for i, hexa in enumerate(GRILLA_COLORES):
        sel = (clase == i) & np.isfinite(valores) & (valores > 0)
        rgba[sel] = [int(hexa[j:j + 2], 16) for j in (1, 3, 5)] + [255]
    return rgba, [[b.bottom, b.left], [b.top, b.right]]


def mapa_region(tabla: pd.DataFrame) -> folium.Map:
    dep = mapa3_raster.DEPARTAMENTO
    dist = gpd.read_file(mapa3_raster.DISTRITOS).query("NAME_1 == @dep")[["GID_3", "geometry"]]
    geo = dist.merge(tabla, left_on="GID_3", right_on="gid_3")
    geo["geometry"] = geo.geometry.simplify(0.002, preserve_topology=True)
    geo["clase"] = pd.cut(geo["cambio_pct"], mapa3_raster.CORTES, labels=False)
    geo["t_pob_2000"] = geo["pob_2000"].map(miles)
    geo["t_pob_2020"] = geo["pob_2020"].map(miles)
    geo["t_cambio"] = geo["cambio_pct"].map(lambda v: f"{'+' if v > 0 else ''}{decimal(v)} %")
    geo["t_densidad"] = geo["densidad_2020"].map(lambda v: f"{decimal(v)} hab./km²")
    geo = geo[["distrito", "provincia", "t_pob_2000", "t_pob_2020", "t_cambio", "t_densidad", "clase", "geometry"]]

    m = folium.Map(tiles=None)
    folium.TileLayer("OpenStreetMap", name="Mapa base: OpenStreetMap").add_to(m)
    minx, miny, maxx, maxy = geo.total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])

    rgba, limites = imagen_grilla(RECORTE_2020)
    capa_grilla = folium.FeatureGroup(name="Población 2020: grilla WorldPop de 1 km", show=True)
    folium.raster_layers.ImageOverlay(rgba, bounds=limites, opacity=0.8, mercator_project=True,
                                      pixelated=True).add_to(capa_grilla)
    capa_grilla.add_to(m)

    capa_cambio = folium.FeatureGroup(name="Cambio de población 2000–2020 por distrito", show=True)
    folium.GeoJson(
        geo.to_json(),
        style_function=lambda f: {
            "fillColor": mapa3_raster.COLORES[int(f["properties"]["clase"])],
            "color": "white", "weight": 0.8, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": TINTA},
        tooltip=folium.GeoJsonTooltip(
            fields=["distrito", "provincia", "t_pob_2000", "t_pob_2020", "t_cambio", "t_densidad"],
            aliases=["Distrito", "Provincia", "Población 2000", "Población 2020", "Cambio", "Densidad 2020"],
            style="font:13px system-ui,sans-serif"),
    ).add_to(capa_cambio)
    capa_cambio.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(leyenda(
        "Cambio de población 2000–2020", list(zip(mapa3_raster.COLORES, mapa3_raster.ETIQUETAS))))
    m.get_root().html.add_child(leyenda(
        "Habitantes por celda (2020)", list(zip(GRILLA_COLORES, GRILLA_ETIQUETAS)), izq="230px"))
    return m


# ---------------------------------------------------------------- página

def incrustar(m: folium.Map, titulo: str) -> str:
    doc = m.get_root().render()
    return (f"<iframe title='{html.escape(titulo)}' srcdoc=\"{html.escape(doc, quote=True)}\" "
            "loading='lazy'></iframe>")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tabla_csv = mapa3_raster.TABLA
    if not tabla_csv.exists() or not RECORTE_2020.exists():
        print("ERROR: falta la salida de mapa3_raster.py; ejecútalo primero.")
        return 1

    pts, n_filas, sin_coord, fuera = mapa1_puntos.cargar_puntos()
    deps, _ = mapa2_coropleta.departamentos_con_conteo()
    tabla = pd.read_csv(tabla_csv, encoding="utf-8-sig")
    region = mapa3_raster.DEPARTAMENTO

    # Cifras clave
    con = deps[deps["compromisos"].notna()]
    top = con.sort_values("compromisos", ascending=False).iloc[0]
    pierden = int((tabla["cambio_pct"] < 0).sum())
    cifras = [
        (miles(n_filas), "compromisos abiertos del Estado en espacios de diálogo (jun. 2026)"),
        (f"{len(con)} de {len(deps)}", "departamentos con al menos un compromiso abierto"),
        (miles(top["compromisos"]),
         f"compromisos en {top['nombre']}, el {decimal(top['compromisos'] / n_filas * 100, 0)} % del total"),
        (f"{pierden} de {len(tabla)}", f"distritos de {region} pierden población entre 2000 y 2020 (WorldPop)"),
    ]

    secciones = [
        ("1. Compromisos, uno por punto",
         f"Cada punto es un compromiso; los que comparten coordenada se agrupan y se abren al hacer clic. "
         f"En naranja, los {int(pts['discrepancia'].sum())} cuya coordenada cae en otro departamento que el declarado.",
         mapa1_puntos.construir_mapa(pts, n_filas, len(sin_coord) + len(fuera))),
        ("2. Dónde se concentran",
         "Mapa de calor de los mismos puntos.",
         mapa_calor(pts)),
        ("3. Compromisos por departamento",
         "Pasa el cursor sobre un departamento para ver su número. Se cuenta por el departamento declarado "
         "en el registro, no por la coordenada.",
         mapa_coropleta(deps)),
        (f"4. {region}: población y cambio por distrito",
         "Prende y apaga las capas en el control de arriba a la derecha. La grilla es la población estimada "
         "de 2020; los distritos muestran el cambio 2000–2020 y sus datos al pasar el cursor.",
         mapa_region(tabla)),
    ]

    tarjetas = "".join(
        f"<div class='cifra'><div class='num'>{html.escape(n)}</div><div class='txt'>{html.escape(t)}</div></div>"
        for n, t in cifras
    )
    cuerpo = "".join(
        f"<section><h2>{html.escape(t)}</h2><p>{html.escape(d)}</p>{incrustar(m, t)}</section>"
        for t, d, m in secciones
    )
    n_inter = int(pts["lat_sin_interrogacion"].sum())
    n_signo = int(pts["lat_corregida"].sum())

    pagina = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos del Estado y población: mapas</title>
<style>
  body {{ margin:0; background:#f6f7f9; color:{TINTA}; font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:32px 20px 48px; }}
  h1 {{ font-size:26px; margin:0 0 4px; }}
  .bajada {{ color:{TINTA_SUAVE}; margin:0 0 24px; }}
  .cifras {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin-bottom:32px; }}
  .cifra {{ background:white; border-radius:8px; padding:16px; box-shadow:0 1px 2px rgba(0,0,0,.08); }}
  .num {{ font-size:30px; font-weight:700; font-variant-numeric:tabular-nums; }}
  .txt {{ color:{TINTA_SUAVE}; font-size:13px; }}
  section {{ margin-bottom:36px; }}
  h2 {{ font-size:19px; margin:0 0 2px; }}
  section p {{ color:{TINTA_SUAVE}; margin:0 0 10px; font-size:14px; }}
  iframe {{ width:100%; height:540px; border:0; border-radius:8px; background:white;
           box-shadow:0 1px 2px rgba(0,0,0,.08); }}
  footer {{ border-top:1px solid #e5e7eb; padding-top:16px; color:{TINTA_SUAVE}; font-size:13px; }}
  footer li {{ margin-bottom:4px; }}
</style>
</head>
<body>
<main>
<h1>Compromisos del Estado en espacios de diálogo y población</h1>
<p class="bajada">Perú, registro de la PCM a junio de 2026 · {html.escape(region)}, población 2000–2020</p>
<div class="cifras">{tarjetas}</div>
{cuerpo}
<footer>
<b>Fuentes</b>
<ul>
<li>Presidencia del Consejo de Ministros, Secretaría de Gestión Social y Diálogo: «Compromisos abiertos en
espacios de diálogo», junio de 2026, Plataforma Nacional de Datos Abiertos (datosabiertos.gob.pe).
Se corrigió el signo de {n_signo} latitudes positivas y se quitó un «?» inicial de {n_inter} latitudes.</li>
<li>Límites de departamentos y distritos: GADM 4.1 (gadm.org).</li>
<li>Población: WorldPop, «Global 2000–2020, 1 km, unconstrained» (worldpop.org). Es una estimación por
modelo, no un censo, y para el Perú sobreestima la población de 2020; úsese para comparar distritos entre sí.</li>
<li>Mapa base: © colaboradores de OpenStreetMap. Mapas hechos con folium y Leaflet.</li>
</ul>
</footer>
</main>
</body>
</html>
"""
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Guardado {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size / 1024:,.0f} KB)")
    for n, t in cifras:
        print(f"  {n:>10}  {t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
