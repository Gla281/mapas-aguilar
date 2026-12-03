"""Descarga las fuentes del proyecto a datos/ y descomprime los .zip.

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python.exe scripts\\descargar_datos.py            # salta lo ya descargado
    .venv\\Scripts\\python.exe scripts\\descargar_datos.py --forzar   # vuelve a bajar todo

Solo usa la biblioteca estándar. Si una descarga falla, sigue con las demás y
al final informa cuál falló y por qué.
"""

import argparse
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"

URLS = [
    # PCM - compromisos en espacios de diálogo. CSV con separador ";" y latin-1.
    # datosabiertos.gob.pe exige el "www." y rechaza clientes que no parecen navegador.
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    # GADM 4.1 - límites de departamentos (nivel 1) y distritos (nivel 3).
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    # WorldPop - población estimada por celda de 1 km, 2000 y 2020.
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]

# Encabezado de navegador genérico: los portales del Estado peruano devuelven 418/403 sin él.
CABECERAS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Accept": "*/*",
}


def nombre_local(url: str) -> str:
    return urllib.request.unquote(url.rsplit("/", 1)[-1])


def tamano(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.1f} {unidad}" if unidad != "B" else f"{n} B"
        n /= 1024


def descargar(url: str, destino: Path) -> None:
    parcial = destino.with_name(destino.name + ".part")
    req = urllib.request.Request(url, headers=CABECERAS)
    with urllib.request.urlopen(req, timeout=60) as resp, open(parcial, "wb") as f:
        esperado = resp.headers.get("Content-Length")
        while bloque := resp.read(1024 * 1024):
            f.write(bloque)
    recibido = parcial.stat().st_size
    if esperado is not None and recibido != int(esperado):
        parcial.unlink()
        raise IOError(f"descarga incompleta: {recibido} de {esperado} bytes")
    parcial.replace(destino)


def descomprimir(zip_path: Path) -> list[Path]:
    """Extrae en datos/, rechazando rutas que salgan de la carpeta."""
    extraidos = []
    with zipfile.ZipFile(zip_path) as z:
        for miembro in z.infolist():
            objetivo = (DATOS / miembro.filename).resolve()
            if DATOS.resolve() not in objetivo.parents:
                raise ValueError(f"ruta sospechosa dentro del zip: {miembro.filename}")
            z.extract(miembro, DATOS)
            if not miembro.is_dir():
                extraidos.append(objetivo)
    return extraidos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--forzar", action="store_true", help="vuelve a descargar aunque el archivo exista")
    args = ap.parse_args()

    DATOS.mkdir(exist_ok=True)
    fallos = []

    for url in URLS:
        destino = DATOS / nombre_local(url)
        try:
            if destino.exists() and not args.forzar:
                print(f"ya existe   {destino.name}  ({tamano(destino.stat().st_size)})")
            else:
                print(f"bajando     {destino.name} ...", flush=True)
                descargar(url, destino)
                print(f"listo       {destino.name}  ({tamano(destino.stat().st_size)})")
            if destino.suffix == ".zip":
                for p in descomprimir(destino):
                    print(f"  extraído  {p.name}  ({tamano(p.stat().st_size)})")
        except urllib.error.HTTPError as e:
            fallos.append((destino.name, f"HTTP {e.code} {e.reason}"))
        except urllib.error.URLError as e:
            fallos.append((destino.name, f"error de conexión: {e.reason}"))
        except Exception as e:  # zip corrupto, disco lleno, descarga cortada...
            fallos.append((destino.name, f"{type(e).__name__}: {e}"))

    if fallos:
        print("\nFALLARON:")
        for nombre, motivo in fallos:
            print(f"  {nombre}: {motivo}")
        return 1
    print("\nTodo descargado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
