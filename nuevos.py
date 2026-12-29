"""Busca papers con afiliación chilena que todavía no están en data/papers.csv.

Uso:  python nuevos.py [--dias 60] [--salida nuevos.csv]
No modifica la base. Solo usa la biblioteca estándar.
"""
import argparse, csv, datetime as dt, json, pathlib, re, time, urllib.error, urllib.parse, urllib.request

BASE = pathlib.Path(__file__).parent / "data" / "papers.csv"
API = "https://api.openalex.org/works"


def doi(v):
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", (v or "").strip().lower())


def pmcid(v):
    n = re.search(r"(\d+)/?$", v or "")
    return "PMC" + n.group(1) if n else ""


def leer_base(ruta=BASE):
    """Devuelve {doi o pmcid: estado} de todo lo registrado."""
    vistos = {}
    with open(ruta, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            for k in (r["clave"], r["doi"], r["pmcid"]):
                if k:
                    vistos[k] = r["estado"]
    return vistos


def pedir(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError):
            if i == 4:
                raise
            time.sleep(2 * (i + 1))


def candidatos(desde, hasta):
    filtro = (f"authorships.institutions.country_code:CL,has_pmcid:true,"
              f"from_publication_date:{desde},to_publication_date:{hasta}")
    pagina = 1
    while True:
        q = urllib.parse.urlencode({"filter": filtro, "per-page": 100, "page": pagina,
                                    "select": "doi,title,publication_date,ids,primary_location,is_retracted"})
        r = pedir(f"{API}?{q}")
        yield from r["results"]
        if pagina * 100 >= r["meta"]["count"]:
            return
        pagina += 1
        if pagina > 100:
            raise SystemExit("Más de 10.000 resultados: usa una ventana más corta.")


def separar(trabajos, vistos):
    """Clasifica en nuevos, pendientes por reintentar y ya revisados, sin repetir."""
    nuevos, pendientes, estaban, en_lote = [], [], 0, set()
    for w in trabajos:
        d, p = doi(w.get("doi")), pmcid((w.get("ids") or {}).get("pmcid"))
        claves = {k for k in (d, p) if k}
        if not claves or claves & en_lote:
            continue
        en_lote |= claves
        estado = next((vistos[k] for k in (d, p) if k in vistos), None)
        fuente = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        fila = [d or p, d, p, w.get("title") or "", fuente, w.get("publication_date") or "",
                "si" if w.get("is_retracted") else "no"]
        if estado is None:
            nuevos.append(fila + ["nuevo"])
        elif estado == "pendiente":
            pendientes.append(fila + ["pendiente"])
        else:
            estaban += 1
    return nuevos, pendientes, estaban


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--dias", type=int, default=60, help="días hacia atrás según fecha de publicación")
    a.add_argument("--salida", default="nuevos.csv")
    a = a.parse_args()
    hoy = dt.date.today()
    nuevos, pendientes, estaban = separar(candidatos(hoy - dt.timedelta(days=a.dias), hoy), leer_base())
    with open(a.salida, "w", encoding="utf-8", newline="") as f:
        c = csv.writer(f, lineterminator="\n")
        c.writerow(["clave", "doi", "pmcid", "titulo", "revista", "fecha_publicacion", "retractado", "motivo"])
        c.writerows(nuevos + pendientes)
    print(f"Nuevos: {len(nuevos)}. Pendientes por reintentar: {len(pendientes)}. Ya estaban: {estaban}.")


if __name__ == "__main__":
    main()
