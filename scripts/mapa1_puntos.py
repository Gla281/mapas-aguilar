"""Mapa 1: un punto por compromiso de la PCM (espacios de diálogo), con folium.

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python.exe scripts\\mapa1_puntos.py

Lee datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv y escribe
mapas/mapa1_puntos.html. Al final imprime cuántas filas tiene el CSV, cuántos
puntos se pusieron y por qué se dejó fuera cada fila excluida.

Decisiones sobre el CSV (ver comentarios en el código):
- Se lee como cp1252, no latin-1: trae comillas y guiones de Windows (0x92-0x96).
- Latitudes con "?" delante: en jun. 2026, 29 filas de Puno (caso Cuenca de
  Llallimayo) traen "?-14.8818". Se quita solo el "?" inicial; cualquier otro
  carácter raro no se limpia y la fila se informa como no legible.
- Latitudes positivas: todo el Perú está al sur del ecuador, así que una
  latitud positiva es un signo perdido (en jun. 2026: 13 filas de Loreto con
  +3.48972). Se le cambia el signo y el popup lo indica. Si aun así el punto
  no cae en el departamento declarado, se marca como cualquier discrepancia.
- Las coordenadas que siguen cayendo fuera del Perú se excluyen.
- Las que caen en un departamento distinto al de la columna REGIÓN se dibujan,
  pero en otro color y con un aviso en el popup.
"""

import html
import sys
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
DEPARTAMENTOS = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

TIPOS = {"PIP": "PIP (proyecto de inversión pública)", "ACTIVIDAD": "Actividad"}


def a_numero(serie: pd.Series) -> pd.Series:
    """Convierte a número sin limpiar nada: lo que no se lea queda NaN y se informa."""
    return pd.to_numeric(serie.str.strip(), errors="coerce")


def normalizar(texto: str) -> str:
    """Para comparar nombres de departamento: sin tildes, mayúsculas, sin espacios."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sin_tildes.upper().replace(" ", "")


def popup_html(fila: pd.Series) -> str:
    e = lambda v: html.escape(str(v)) if pd.notna(v) else "—"
    partes = [
        f"<b>Caso:</b> {e(fila['NOMBRE DEL CASO'])}",
        f"<b>Región:</b> {e(fila['REGIÓN'])}",
        f"<b>Tipo de compromiso:</b> {e(TIPOS.get(fila['TIPO DE COMPROMISO'], fila['TIPO DE COMPROMISO']))}",
    ]
    if fila["discrepancia"]:
        partes.append(
            f"<span style='color:#b45309'>⚠ La coordenada cae en {e(fila['dep_gadm'])}, "
            f"no en {e(fila['REGIÓN'])}.</span>"
        )
    if fila["lat_sin_interrogacion"]:
        partes.append(
            f"<span style='color:#6b7280;font-size:11px'>Latitud limpiada: el CSV dice "
            f"{e(fila['LATITUD'])}.</span>"
        )
    if fila["lat_corregida"]:
        partes.append(
            f"<span style='color:#6b7280;font-size:11px'>Latitud corregida: el CSV dice "
            f"{e(fila['LATITUD'])} (sin el signo menos).</span>"
        )
    partes.append(f"<span style='color:#6b7280;font-size:11px'>ID {e(fila['ID'])}</span>")
    return "<div style='font-size:13px;line-height:1.4'>" + "<br>".join(partes) + "</div>"


def cargar_puntos():
    """Lee y limpia el CSV; devuelve (puntos, n_filas, sin_coordenada, fuera_del_peru)."""
    df = pd.read_csv(CSV, sep=";", encoding="cp1252", dtype=str)
    n_filas = len(df)

    df["lat_sin_interrogacion"] = df["LATITUD"].str.strip().str.startswith("?")
    df["lon"] = a_numero(df["LONGITUD"])
    df["lat"] = a_numero(df["LATITUD"].str.strip().str.removeprefix("?"))
    sin_coord = df[df["lon"].isna() | df["lat"].isna()]
    df = df.drop(sin_coord.index)

    df["lat_corregida"] = df["lat"] > 0
    df.loc[df["lat_corregida"], "lat"] = -df.loc[df["lat_corregida"], "lat"]

    # Ubicar cada punto en un departamento de GADM.
    deps = gpd.read_file(DEPARTAMENTOS)[["NAME_1", "geometry"]]
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=4326)
    pts = gpd.sjoin(pts, deps, how="left", predicate="within")
    pts = pts[~pts.index.duplicated()].rename(columns={"NAME_1": "dep_gadm"})

    fuera = pts[pts["dep_gadm"].isna()]
    pts = pts.drop(fuera.index)
    pts["discrepancia"] = pts["REGIÓN"].map(normalizar) != pts["dep_gadm"].map(normalizar)
    return pts, n_filas, sin_coord, fuera


def construir_mapa(pts, n_filas: int, n_excluidas: int) -> folium.Map:
    m = folium.Map(location=[-9.2, -75.0], zoom_start=6, tiles="OpenStreetMap")
    # Muchos compromisos comparten coordenada: el cluster los agrupa y, al
    # hacer clic en un grupo al zoom máximo, los abre en abanico.
    cluster = MarkerCluster(name="Compromisos", options={"spiderfyOnMaxZoom": True}).add_to(m)
    for _, fila in pts.iterrows():
        color = "#d97706" if fila["discrepancia"] else "#1d4ed8"
        folium.CircleMarker(
            location=[fila["lat"], fila["lon"]],
            radius=6,
            color="white",
            weight=1,
            fill=True,
            fill_color=color,
            fill_opacity=0.9,
            popup=folium.Popup(popup_html(fila), max_width=320),
            tooltip=html.escape(str(fila["NOMBRE DEL CASO"])[:80]),
        ).add_to(cluster)

    leyenda = (
        "<div style='position:fixed;bottom:24px;left:24px;z-index:9999;background:white;"
        "padding:8px 12px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font-size:12px'>"
        f"<b>Compromisos PCM, jun. 2026</b> — {len(pts)} de {n_filas}<br>"
        "<span style='color:#1d4ed8'>●</span> coordenada en la región declarada<br>"
        "<span style='color:#d97706'>●</span> coordenada en otro departamento<br>"
        + (f"<span style='color:#6b7280'>{int(pts['lat_corregida'].sum())} con el signo de la latitud corregido</span><br>"
           if pts["lat_corregida"].any() else "")
        + (f"<span style='color:#6b7280'>{n_excluidas} filas sin coordenada válida en el Perú no se muestran</span>"
           if n_excluidas else "")
        + "</div>"
    )
    m.get_root().html.add_child(folium.Element(leyenda))
    return m


def main() -> int:
    pts, n_filas, sin_coord, fuera = cargar_puntos()
    m = construir_mapa(pts, n_filas, len(sin_coord) + len(fuera))
    SALIDA.parent.mkdir(exist_ok=True)
    m.save(SALIDA)

    print(f"Filas en el CSV:              {n_filas}")
    print(f"Puntos en el mapa:            {len(pts)}")
    print(f"  en otro departamento:       {int(pts['discrepancia'].sum())}")
    inter = pts[pts["lat_sin_interrogacion"]]
    print(f"  con '?' quitado de la lat.: {len(inter)}  en {sorted(inter['dep_gadm'].unique())}  IDs {inter['ID'].tolist()}")
    corr = pts[pts["lat_corregida"]]
    print(f"  con latitud corregida:      {len(corr)}  en {sorted(corr['dep_gadm'].unique())}  IDs {corr['ID'].tolist()}")
    print(f"  ubicaciones distintas:     {pts[['lon', 'lat']].drop_duplicates().shape[0]}")
    print(f"Excluidas sin coordenada:     {len(sin_coord)}  IDs {sin_coord['ID'].tolist()}")
    print(f"Excluidas fuera del Perú:     {len(fuera)}  IDs {fuera['ID'].tolist()}")
    if len(fuera):
        print("  coordenadas:", fuera[["LONGITUD", "LATITUD"]].drop_duplicates().values.tolist())
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
