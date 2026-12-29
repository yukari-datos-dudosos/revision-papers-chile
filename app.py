"""Sitio Streamlit con los dos informes de papers chilenos revisados.

Informe 1: hallazgos, uno por uno y con su evidencia.
Informe 2: panorama de la revisión de toda la base.

Uso:  streamlit run app.py
Lee solo los CSV de data/ y el README.md; no escribe nada.
"""
import re
from functools import partial
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).parent
DATOS = RAIZ / "data"

st.set_page_config(page_title="Papers chilenos revisados", page_icon="🔎", layout="wide")

AVISO = (
    "**Un hallazgo es una inconsistencia comprobable en lo publicado, no una acusación de fraude.** "
    "Casi todos admiten un error honesto. «Sin hallazgo confirmado» tampoco significa que un paper "
    "esté libre de problemas."
)

ESTADOS = {
    "revisado": "Revisado",
    "revisado_parcial": "Revisado parcial",
    "pendiente": "Pendiente",
    "retractado": "Retractado",
    "retractacion_por_confirmar": "Retractación por confirmar",
}
ESTADOS_DETALLE = {
    "revisado": "Se revisó el texto completo",
    "revisado_parcial": "El archivo no traía el cuerpo del texto",
    "pendiente": "No había texto completo disponible; se debe reintentar",
    "retractado": "Tiene un aviso de retractación confirmado",
    "retractacion_por_confirmar": "Solo OpenAlex lo marca como retractado",
}
RESULTADOS = {
    "con_hallazgo": "Con hallazgo",
    "sin_hallazgo_confirmado": "Sin hallazgo confirmado",
    "": "Sin resultado",
}
TIPOS = {"imagenes": "Imágenes", "referencias": "Referencias", "estadisticas": "Estadísticas"}
TIPOS_DETALLE = {
    "imagenes": "La misma imagen (o parte de ella) aparece como si fueran muestras distintas.",
    "referencias": "Citas con DOI de otro artículo o DOI inexistente, que no calzan con el título citado.",
    "estadisticas": "Valores p, estadísticos o intervalos que no cuadran con los datos publicados.",
}
DOI_ESTADOS = {"no_existe": "DOI inexistente", "de_otro_articulo": "DOI de otro artículo"}
ORDEN_CONFIANZA = {"alta": 0, "media": 1, "baja": 2}
PARAM_HALLAZGO = "doi"  # /?doi=<clave> abre ese hallazgo
GITHUB_USUARIO = "yukari-datos-dudosos"
GITHUB_PERFIL = f"https://github.com/{GITHUB_USUARIO}"
GITHUB_REPO = f"{GITHUB_PERFIL}/revision-papers-chile"
GITHUB_ISSUES = f"{GITHUB_REPO}/issues/new"


# ----------------------------------------------------------------------------- utilidades

def miles(n):
    return f"{int(n):,}".replace(",", ".")


def pct(a, b):
    return "—" if not b else f"{100 * a / b:.2f}".replace(".", ",") + " %"


def esc(texto):
    """Evita que Streamlit interprete $ como fórmula."""
    return str(texto).replace("$", r"\$")


def tarjeta(columna, etiqueta, valor, contexto, ayuda=None):
    """Métrica con su peso relativo debajo. Sin color ni flecha: no es bueno ni malo."""
    columna.metric(etiqueta, valor, delta=contexto, delta_color="off", delta_arrow="off",
                   help=ayuda, border=True)


def seccion_readme(titulo):
    ruta = RAIZ / "README.md"
    if not ruta.exists():
        return ""
    md = ruta.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.search(rf"^## {re.escape(titulo)}\n(.*?)(?=^## |\Z)", md, re.S | re.M)
    return m.group(1).strip() if m else ""


@st.cache_data
def leer(nombre):
    return pd.read_csv(DATOS / nombre, dtype=str, keep_default_na=False, encoding="utf-8")


@st.cache_data(show_spinner="Cargando los CSV…")
def cargar():
    papers = leer("papers.csv").copy()
    hallazgos = leer("hallazgos.csv").copy()
    refs = leer("referencias_no_encontradas.csv").copy()
    corridas = leer("corridas.csv").copy()

    papers["anio"] = pd.to_numeric(papers["fecha_publicacion"].str[:4], errors="coerce")
    papers["enlace"] = "https://doi.org/" + papers["doi"]
    sin_doi = papers["doi"] == ""
    papers.loc[sin_doi, "enlace"] = "https://pmc.ncbi.nlm.nih.gov/articles/" + papers.loc[sin_doi, "pmcid"] + "/"
    papers.loc[sin_doi & (papers["pmcid"] == ""), "enlace"] = ""
    papers["estado_txt"] = papers["estado"].map(ESTADOS).fillna(papers["estado"])
    papers["resultado_txt"] = papers["resultado"].map(RESULTADOS).fillna(papers["resultado"])

    extra = papers[["clave", "revista", "fecha_publicacion", "area", "pmcid", "enlace", "estado"]]
    hallazgos = hallazgos.merge(extra, on="clave", how="left").fillna("")
    hallazgos["tipo_txt"] = hallazgos["tipo"].map(TIPOS).fillna(hallazgos["tipo"])
    hallazgos["_orden"] = hallazgos["confianza"].map(ORDEN_CONFIANZA).fillna(9)
    hallazgos = hallazgos.sort_values(["_orden", "tipo", "titulo"]).drop(columns="_orden").reset_index(drop=True)

    refs["estado_doi_txt"] = refs["estado_doi"].map(DOI_ESTADOS).fillna(refs["estado_doi"])
    return papers, hallazgos, refs, corridas


def csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8")


# ----------------------------------------------------------------------------- informe 1

def enlace_hallazgo(clave):
    """URL compartible que abre el informe 1 con este hallazgo seleccionado."""
    # El informe 1 es la página por defecto: Streamlit la sirve en la raíz de la app.
    base = (st.context.url or "").rstrip("/")
    for ruta in ("/hallazgos", "/revision"):
        if base.endswith(ruta):
            base = base[: -len(ruta)]
    return f"{base}/?{urlencode({PARAM_HALLAZGO: clave})}"


def enlace_reclamo(r):
    """Abre un issue nuevo con el hallazgo ya identificado."""
    cuerpo = (
        f"**Hallazgo:** {r['titulo']}\n"
        f"**DOI:** {r['clave']}\n"
        f"**Enlace:** {enlace_hallazgo(r['clave'])}\n\n"
        "**Reclamo o corrección:**\n\n"
        "<!-- Explica qué está mal o qué falta. Si eres autor o autora del paper, indícalo. -->\n"
    )
    titulo = "Reclamo: " + r["clave"]
    return f"{GITHUB_ISSUES}?{urlencode({'title': titulo, 'body': cuerpo})}"


def etiquetas_hallazgo(r):
    """Tipo y confianza como etiquetas. Azul y gris: no son colores de estado."""
    partes = [f":violet-badge[{r['tipo_txt']}]",
              f":{'blue' if r['confianza'] == 'alta' else 'gray'}-badge[Confianza {r['confianza']}]"]
    if r["seguimiento"] == "corregido_por_la_revista":
        partes.append(":green-badge[:material/check: Corregido por la revista]")
    return " ".join(partes)


def tarjeta_hallazgo(r, refs, compartir=True):
    with st.container(border=True):
        st.markdown(f"#### {esc(r['titulo'])}")
        st.markdown(etiquetas_hallazgo(r))
        partes = []
        if r["revista"]:
            partes.append(esc(r["revista"]))
        if r["fecha_publicacion"]:
            partes.append(f"publicado {r['fecha_publicacion']}")
        partes.append(f"[{r['clave']}]({r['enlace']})" if r["enlace"] else r["clave"])
        st.caption(" · ".join(partes))

        st.markdown(f"**Qué se encontró.** {esc(r['detalle'])}")
        if r["explicacion_posible"]:
            st.markdown(f"**Explicación posible.** {esc(r['explicacion_posible'])}")

        if r["tipo"] == "referencias":
            filas = refs[refs["clave"] == r["clave"]]
            if len(filas):
                st.markdown(f"**Citas señaladas ({len(filas)}).**")
                st.dataframe(
                    filas[["numero_cita", "titulo_citado", "estado_doi_txt", "doi_citado",
                           "titulo_real_del_doi", "titulo_mas_parecido"]].rename(columns={
                        "numero_cita": "N.º", "titulo_citado": "Título citado", "estado_doi_txt": "Problema",
                        "doi_citado": "DOI citado", "titulo_real_del_doi": "Título real del DOI",
                        "titulo_mas_parecido": "Título más parecido encontrado"}),
                    hide_index=True, width="stretch")

        urls = r["url_figura"].split()
        if urls:
            st.markdown("**Figura.**")
            cols = st.columns(len(urls))
            for col, u in zip(cols, urls):
                with col:
                    st.image(u, width="stretch")
                    st.caption(f"[Abrir imagen original]({u})")
        if r["contexto_imagen"]:
            st.markdown(f"**Contexto de la imagen.** {esc(r['contexto_imagen'])}")
        if r["url_fuente_original"]:
            st.markdown(f"**Publicación de origen de la imagen:** [{r['url_fuente_original']}]({r['url_fuente_original']})")

        seg = r["seguimiento"].replace("_", " ")
        st.caption(f"Seguimiento: {seg} · registrado el {r['fecha']}")

        if compartir:
            st.markdown("**Enlace a este hallazgo** (cópialo con el botón a la derecha):")
            st.code(enlace_hallazgo(r["clave"]), language=None)
        st.markdown(f":material/flag: [Reclamar o corregir este hallazgo en GitHub]({enlace_reclamo(r)})")


def resumir(texto, largo=150):
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= largo else texto[:largo].rsplit(" ", 1)[0] + "…"


def al_seleccionar_hallazgo(key, claves):
    """Solo corre cuando el lector selecciona o deselecciona: la URL sigue su elección."""
    filas = st.session_state[key]["selection"]["rows"]
    if filas:
        st.query_params[PARAM_HALLAZGO] = claves[filas[0]]
    elif PARAM_HALLAZGO in st.query_params:
        del st.query_params[PARAM_HALLAZGO]


def introduccion(papers, hallazgos, desplegada):
    """Qué es el sitio, cómo se hizo y cómo leerlo. Solo afirma lo que documenta el README."""
    cuenta = papers["estado"].value_counts()
    revisados = int(cuenta.get("revisado", 0) + cuenta.get("revisado_parcial", 0))
    pendientes = int(cuenta.get("pendiente", 0))

    st.title("Papers chilenos revisados")
    st.markdown(
        f"Este sitio reúne la revisión de **{miles(len(papers))} papers** publicados entre 2020 y 2026 "
        "con al menos un autor de afiliación chilena. En cada uno se buscaron **inconsistencias "
        "comprobables en lo publicado**: imágenes repetidas como si fueran muestras distintas, "
        "referencias cuyo DOI no corresponde a lo citado y estadísticas que no cuadran con sus propios datos. "
        f"Hasta ahora hay **{miles(len(hallazgos))} hallazgos**."
    )
    st.markdown(
        "**Por qué.** Es un análisis de transparencia con fines de auditoría. Revisiones como esta se "
        "están haciendo en muchos lugares; aquí aplicamos el mismo análisis a la producción científica "
        "con autores en Chile, como un aporte a ese esfuerzo."
    )
    st.info(AVISO)
    st.markdown(
        f":material/flag: **Reclamos y correcciones:** si eres autor o autora de alguno de estos papers, "
        f"o ves un error, [abre un issue en GitHub]({GITHUB_ISSUES}). Todo reclamo se registra y se "
        "responde oficialmente como un issue, en público. "
        f"Responsable: [{GITHUB_USUARIO}]({GITHUB_PERFIL}). "
        f"Los datos y el código están en [{GITHUB_REPO.split('github.com/')[1]}]({GITHUB_REPO})."
    )

    with st.expander("Cómo se hizo y cómo leer este sitio", expanded=desplegada):
        c1, c2, c3 = st.columns(3, gap="large")
        with c1:
            st.markdown("##### Qué se revisó")
            st.markdown(
                "Papers de 2020 a 2026 con texto completo en PubMed Central (con PMCID en OpenAlex), "
                "más los retractados encontrados al cruzar con Retraction Watch. "
                f"{miles(revisados)} tienen su texto revisado; {miles(pendientes)} esperan texto completo "
                "y se reintentarán."
            )
        with c2:
            st.markdown("##### Cómo se revisó")
            st.markdown(
                "Un programa marcó candidatos en los DOI citados, las estadísticas, las tablas y una "
                "selección de figuras. Después, cada candidato se revisó uno por uno, y solo quedó como "
                "hallazgo lo que se pudo comprobar con lo publicado."
            )
        with c3:
            st.markdown("##### Cómo leerlo")
            st.markdown(
                "**Informe 1** (esta página): cada hallazgo con su evidencia, nivel de confianza "
                "y una explicación posible. Cada uno tiene un enlace propio para compartirlo.  \n"
                "**Informe 2**: el panorama de toda la base, con lo revisado, lo pendiente y lo retractado."
            )
        st.caption(
            "Límites: no se buscaron imágenes en espejo ni se revisaron datos crudos, y una referencia "
            "«no encontrada» puede existir en una fuente no indexada. No se ha contactado a autores ni "
            "revistas. Fuentes: OpenAlex, Crossref, PubMed Central y Retraction Watch. "
            "El detalle está en Informe 2 → «Alcance y fuentes»."
        )


def informe_hallazgos(papers, hallazgos, refs):
    # Quien llega por el enlace de un hallazgo ve la intro breve y el método plegado.
    introduccion(papers, hallazgos, desplegada=not st.query_params.get(PARAM_HALLAZGO))

    st.header("Informe 1 · Hallazgos", divider="gray")

    total = len(hallazgos)
    revisados = int(papers["estado"].isin(["revisado", "revisado_parcial"]).sum())
    alta = int((hallazgos["confianza"] == "alta").sum())
    media = int((hallazgos["confianza"] == "media").sum())
    sin_contactar = int((hallazgos["seguimiento"] == "sin_contactar").sum())
    c = st.columns(4)
    tarjeta(c[0], "Hallazgos", miles(total), f"{pct(total, revisados)} de los revisados",
            "Mide lo que esta revisión logró detectar con sus métodos, no la calidad de la investigación chilena.")
    tarjeta(c[1], "Confianza alta", miles(alta), f"{pct(alta, total)} de los hallazgos")
    tarjeta(c[2], "Confianza media", miles(media), f"{pct(media, total)} de los hallazgos")
    tarjeta(c[3], "Sin contactar aún", miles(sin_contactar), f"de {miles(total)} hallazgos",
            "Ningún autor ni revista ha sido contactado, salvo los casos ya corregidos por la revista.")

    st.subheader("Resumen por tipo")
    resumen = pd.crosstab(hallazgos["tipo_txt"], hallazgos["confianza"])
    resumen["Total"] = resumen.sum(axis=1)
    resumen = resumen.reset_index().rename(columns={"tipo_txt": "Tipo"})
    resumen["Qué significa"] = resumen["Tipo"].map({TIPOS[k]: v for k, v in TIPOS_DETALLE.items()})
    st.dataframe(resumen, hide_index=True, width="stretch")

    seg = hallazgos["seguimiento"].value_counts()
    corregidos = int(seg.get("corregido_por_la_revista", 0))
    if corregidos:
        st.caption(f"{corregidos} hallazgo(s) ya fueron corregidos por la revista; "
                   "lo contado es la versión original.")

    st.subheader("Hallazgos")
    f1, f2, f3 = st.columns([2, 2, 3])
    tipos = f1.multiselect("Tipo", list(TIPOS.values()), default=list(TIPOS.values()))
    confs = f2.multiselect("Confianza", sorted(hallazgos["confianza"].unique(), key=lambda x: ORDEN_CONFIANZA.get(x, 9)),
                           default=sorted(hallazgos["confianza"].unique(), key=lambda x: ORDEN_CONFIANZA.get(x, 9)))
    texto = f3.text_input("Buscar en título, revista o descripción")

    f = hallazgos[hallazgos["tipo_txt"].isin(tipos) & hallazgos["confianza"].isin(confs)]
    if texto.strip():
        t = texto.strip().lower()
        base = (f["titulo"] + " " + f["revista"] + " " + f["detalle"] + " " + f["explicacion_posible"]).str.lower()
        f = f[base.str.contains(t, regex=False)]

    f = f.reset_index(drop=True)
    st.write(f"Mostrando **{len(f)}** de {total} hallazgos. "
             "Selecciona una fila para ver su evidencia completa y un enlace para compartirlo.")

    # La URL (?doi=…) es la fuente de verdad del hallazgo abierto.
    clave = st.query_params.get(PARAM_HALLAZGO)
    claves = f["clave"].tolist()
    # La clave de la tabla cambia con los filtros: así la selección no queda apuntando a otra fila.
    key = "tabla_hallazgos|" + "|".join(tipos) + "|" + "|".join(confs) + "|" + texto.strip().lower()
    compacta = pd.DataFrame({
        "Tipo": f["tipo_txt"],
        "Confianza": f["confianza"].str.capitalize(),
        "Título": f["titulo"],
        "Revista": f["revista"],
        "Año": f["fecha_publicacion"].str[:4],
        "Qué se encontró": f["detalle"].map(resumir),
    })
    st.dataframe(
        compacta, hide_index=True, width="stretch", key=key,
        on_select=partial(al_seleccionar_hallazgo, key, claves), selection_mode="single-row",
        selection_default={"selection": {"rows": [claves.index(clave)]}} if clave in claves else None,
        column_config={
            "Tipo": st.column_config.TextColumn(width="medium"),
            "Confianza": st.column_config.TextColumn(width="small"),
            "Título": st.column_config.TextColumn(width="large"),
            "Año": st.column_config.TextColumn(width="small"),
            "Qué se encontró": st.column_config.TextColumn(width="large"),
        })

    if clave:
        elegido = hallazgos[hallazgos["clave"] == clave]
        if elegido.empty:
            st.warning(f"El enlace apunta a un hallazgo que no está en la base: `{clave}`.")
        else:
            if clave not in claves:
                st.caption("Este hallazgo no coincide con los filtros actuales; se muestra igual porque viene del enlace.")
            for _, r in elegido.iterrows():
                tarjeta_hallazgo(r, refs)

    d1, d2 = st.columns([3, 2], vertical_alignment="center")
    todos = d1.toggle("Mostrar todos los hallazgos filtrados en detalle",
                      help="Útil para leerlos de corrido o imprimir la página.")
    d2.download_button("Descargar estos hallazgos (CSV)", csv_bytes(f.drop(columns=["tipo_txt"])),
                       file_name="hallazgos_filtrados.csv", mime="text/csv")
    if todos:
        for _, r in f.iterrows():
            if r["clave"] != clave:
                tarjeta_hallazgo(r, refs)

    with st.expander("Tabla completa de hallazgos (todas las columnas)"):
        st.dataframe(hallazgos.drop(columns=["tipo_txt"]), hide_index=True, width="stretch")


# ----------------------------------------------------------------------------- informe 2

def pestana_resumen(papers, corridas):
    total = len(papers)
    cuenta = papers["estado"].value_counts()
    revisados = int(cuenta.get("revisado", 0) + cuenta.get("revisado_parcial", 0))
    con = int((papers["resultado"] == "con_hallazgo").sum())

    pendientes = int(cuenta.get("pendiente", 0))
    retractados = int(cuenta.get("retractado", 0) + cuenta.get("retractacion_por_confirmar", 0))
    c = st.columns(5)
    tarjeta(c[0], "Papers registrados", miles(total), "con autor de afiliación chilena")
    tarjeta(c[1], "Revisados", miles(revisados), f"{pct(revisados, total)} del total",
            "Texto completo o parcial.")
    tarjeta(c[2], "Pendientes", miles(pendientes), f"{pct(pendientes, total)} del total",
            "Sin texto completo disponible; se deben reintentar.")
    tarjeta(c[3], "Retractados", miles(retractados), f"{pct(retractados, total)} del total",
            "Incluye 2 que solo OpenAlex marca como retractados y aún no se confirman.")
    tarjeta(c[4], "Con hallazgo", miles(con), f"{pct(con, revisados)} de los revisados",
            "Mide lo que esta revisión logró detectar con sus métodos, no la calidad de la investigación chilena.")

    st.subheader("Estado de revisión")
    tabla = pd.DataFrame({
        "Estado": [ESTADOS.get(k, k) for k in cuenta.index],
        "Papers": cuenta.values,
        "%": [pct(v, total) for v in cuenta.values],
        "Significado": [ESTADOS_DETALLE.get(k, "") for k in cuenta.index],
    })
    izq, der = st.columns([3, 2])
    izq.dataframe(tabla, hide_index=True, width="stretch")
    der.bar_chart(pd.Series(cuenta.values, index=[ESTADOS.get(k, k) for k in cuenta.index], name="Papers"),
                  horizontal=True, sort=False)

    st.subheader("Resultado entre los papers revisados")
    rev = papers[papers["estado"].isin(["revisado", "revisado_parcial"])]
    sin = int((rev["resultado"] == "sin_hallazgo_confirmado").sum())
    st.markdown(
        f"De **{miles(len(rev))}** papers revisados, **{miles(con)}** ({pct(con, len(rev))}) tienen al menos un hallazgo "
        f"y **{miles(sin)}** quedaron como «sin hallazgo confirmado». "
        "Esa proporción mide lo que esta revisión logró detectar con sus métodos, "
        "**no la calidad de la investigación chilena**."
    )

    fig = papers["figuras_comparadas"].value_counts()
    st.markdown(
        f"Figuras comparadas: **{miles(fig.get('si', 0))}** papers con comparación de figuras; "
        f"**{miles(fig.get('no', 0))}** sin ella. Se hizo en una selección, no en todos."
    )

    st.subheader("Corridas de revisión")
    st.dataframe(corridas.rename(columns={
        "fecha": "Fecha", "ventana": "Ventana", "candidatos": "Candidatos", "ya_estaban": "Ya estaban",
        "nuevos": "Nuevos", "revisados": "Revisados", "pendientes": "Pendientes", "hallazgos": "Hallazgos",
        "nota": "Nota"}), hide_index=True, width="stretch")


def pestana_distribucion(papers):
    st.subheader("Papers pendientes por año de publicación")
    reciente = papers[papers["anio"] >= 2020]
    por_estado = pd.crosstab(reciente["anio"].astype(int).astype(str), reciente["estado"])
    por_estado.index.name = "Año"
    por_estado["Total"] = por_estado.sum(axis=1)
    por_estado["% pendiente"] = (100 * por_estado.get("pendiente", 0) / por_estado["Total"]).round(1)
    mayor, menor = por_estado["% pendiente"].idxmax(), por_estado["% pendiente"].idxmin()
    st.markdown(
        "De los papers publicados cada año, qué porcentaje todavía no tiene texto completo revisado. "
        f"Va de **{str(por_estado.loc[mayor, '% pendiente']).replace('.', ',')} %** en {mayor} "
        f"a **{str(por_estado.loc[menor, '% pendiente']).replace('.', ',')} %** en {menor}."
    )
    st.bar_chart(por_estado["% pendiente"], y_label="% de los papers del año", sort=False)
    with st.expander("Ver como tabla (todos los estados por año)"):
        st.dataframe(
            por_estado.rename(columns=ESTADOS).reset_index(), hide_index=True, width="stretch",
            column_config={"% pendiente": st.column_config.NumberColumn("% pendiente", format="%.1f")})
    st.caption("Los retractados están en la pestaña «Retractados y pendientes». "
               f"No se incluyen {int((papers['anio'] < 2020).sum())} papers anteriores a 2020 "
               "(retractados encontrados al cruzar con Retraction Watch).")

    st.subheader("Áreas")
    n = st.slider("Cantidad de áreas a mostrar", 5, 40, 15)
    por_area = papers.assign(area=papers["area"].replace("", "Sin área")).groupby("area").agg(
        Papers=("clave", "size"),
        Revisados=("estado", lambda s: int(s.isin(["revisado", "revisado_parcial"]).sum())),
        Pendientes=("estado", lambda s: int((s == "pendiente").sum())),
        Retractados=("estado", lambda s: int(s.isin(["retractado", "retractacion_por_confirmar"]).sum())),
        Con_hallazgo=("resultado", lambda s: int((s == "con_hallazgo").sum())),
    ).sort_values("Papers", ascending=False)
    st.bar_chart(por_area["Papers"].head(n), horizontal=True, sort=False)
    st.dataframe(por_area.head(n).reset_index().rename(columns={"area": "Área", "Con_hallazgo": "Con hallazgo"}),
                 hide_index=True, width="stretch")

    st.subheader("Revistas")
    m = st.slider("Cantidad de revistas a mostrar", 5, 50, 20)
    por_revista = papers.assign(revista=papers["revista"].replace("", "Sin revista")).groupby("revista").agg(
        Papers=("clave", "size"),
        Pendientes=("estado", lambda s: int((s == "pendiente").sum())),
        Retractados=("estado", lambda s: int(s.isin(["retractado", "retractacion_por_confirmar"]).sum())),
        Con_hallazgo=("resultado", lambda s: int((s == "con_hallazgo").sum())),
    ).sort_values("Papers", ascending=False)
    st.dataframe(por_revista.head(m).reset_index().rename(columns={"revista": "Revista", "Con_hallazgo": "Con hallazgo"}),
                 hide_index=True, width="stretch")


def tabla_papers(df):
    cols = ["titulo", "revista", "fecha_publicacion", "area", "estado_txt", "resultado_txt",
            "figuras_comparadas", "enlace"]
    return df[cols].rename(columns={
        "titulo": "Título", "revista": "Revista", "fecha_publicacion": "Fecha", "area": "Área",
        "estado_txt": "Estado", "resultado_txt": "Resultado", "figuras_comparadas": "Figuras comparadas",
        "enlace": "Enlace"})


def por_anio(df):
    con_anio = df[df["anio"].notna()]
    return con_anio.groupby(con_anio["anio"].astype(int).astype(str)).size()


CONFIG_ENLACE = {"Enlace": st.column_config.LinkColumn("Enlace", display_text="abrir")}


def pestana_retractados_pendientes(papers):
    st.subheader("Retractados")
    retr = papers[papers["estado"].isin(["retractado", "retractacion_por_confirmar"])]
    st.markdown(
        f"**{miles(len(retr))}** papers: {miles((retr['estado'] == 'retractado').sum())} con aviso de retractación "
        f"confirmado y {miles((retr['estado'] == 'retractacion_por_confirmar').sum())} que solo OpenAlex marca como retractados."
    )
    anual = por_anio(retr)
    if len(anual):
        st.bar_chart(anual.rename("Retractados por año de publicación"))
    st.dataframe(tabla_papers(retr), hide_index=True, width="stretch", column_config=CONFIG_ENLACE)

    st.subheader("Pendientes de reintento")
    pend = papers[papers["estado"] == "pendiente"]
    st.markdown(f"**{miles(len(pend))}** papers sin texto completo disponible. Deben reintentarse con `nuevos.py`.")
    anual = por_anio(pend)
    if len(anual):
        st.bar_chart(anual.rename("Pendientes por año de publicación"))
    st.dataframe(tabla_papers(pend), hide_index=True, width="stretch", column_config=CONFIG_ENLACE)
    st.download_button("Descargar pendientes (CSV)", csv_bytes(pend.drop(columns=["estado_txt", "resultado_txt"])),
                       file_name="pendientes.csv", mime="text/csv")


def pestana_referencias(papers, refs):
    st.subheader("Referencias no encontradas")
    st.markdown(
        "Citas que no aparecieron en OpenAlex ni en Crossref. "
        "**Una referencia «no encontrada» puede existir en una fuente no indexada o con el título traducido.**"
    )
    tipos = refs["estado_doi"].value_counts()
    otro, inexistente = int(tipos.get("de_otro_articulo", 0)), int(tipos.get("no_existe", 0))
    c = st.columns(3)
    tarjeta(c[0], "Citas señaladas", miles(len(refs)), f"en {miles(refs['clave'].nunique())} papers")
    tarjeta(c[1], "DOI de otro artículo", miles(otro), f"{pct(otro, len(refs))} de las citas",
            "El DOI existe, pero corresponde a un artículo distinto del título citado.")
    tarjeta(c[2], "DOI inexistente", miles(inexistente), f"{pct(inexistente, len(refs))} de las citas",
            "El DOI citado no existe en Crossref.")

    nombres = papers.set_index("clave")["titulo"]
    por_paper = refs.groupby("clave").agg(
        Citas=("numero_cita", "size"),
        DOI_inexistente=("estado_doi", lambda s: int((s == "no_existe").sum())),
        DOI_de_otro_articulo=("estado_doi", lambda s: int((s == "de_otro_articulo").sum())),
    ).reset_index()
    por_paper.insert(1, "Título", por_paper["clave"].map(nombres).fillna(""))
    por_paper = por_paper.sort_values("Citas", ascending=False).rename(columns={
        "clave": "Clave", "DOI_inexistente": "DOI inexistente", "DOI_de_otro_articulo": "DOI de otro artículo"})
    st.dataframe(por_paper, hide_index=True, width="stretch")

    st.subheader("Todas las citas")
    st.dataframe(refs.drop(columns=["estado_doi_txt"]), hide_index=True, width="stretch")
    st.download_button("Descargar referencias (CSV)", csv_bytes(refs.drop(columns=["estado_doi_txt"])),
                       file_name="referencias_no_encontradas.csv", mime="text/csv")


def pestana_explorador(papers):
    st.subheader("Explorador de los papers registrados")
    f1, f2, f3 = st.columns(3)
    estados = f1.multiselect("Estado", list(ESTADOS.values()))
    resultados = f2.multiselect("Resultado", [v for v in RESULTADOS.values()])
    areas = f3.multiselect("Área", sorted(a for a in papers["area"].unique() if a))
    g1, g2 = st.columns([2, 3])
    lo, hi = int(papers["anio"].min()), int(papers["anio"].max())
    anios = g1.slider("Año de publicación", lo, hi, (lo, hi))
    texto = g2.text_input("Buscar en título, revista o DOI")

    f = papers[(papers["anio"] >= anios[0]) & (papers["anio"] <= anios[1])]
    if estados:
        f = f[f["estado_txt"].isin(estados)]
    if resultados:
        f = f[f["resultado_txt"].isin(resultados)]
    if areas:
        f = f[f["area"].isin(areas)]
    if texto.strip():
        t = texto.strip().lower()
        f = f[(f["titulo"] + " " + f["revista"] + " " + f["clave"]).str.lower().str.contains(t, regex=False)]

    st.write(f"**{miles(len(f))}** de {miles(len(papers))} papers.")
    st.dataframe(tabla_papers(f), hide_index=True, width="stretch", column_config=CONFIG_ENLACE)
    st.download_button("Descargar selección (CSV)", csv_bytes(f.drop(columns=["estado_txt", "resultado_txt"])),
                       file_name="papers_filtrados.csv", mime="text/csv")


def informe_revision(papers, refs, corridas):
    st.title("Informe 2 · Revisión de la base")
    st.markdown("Panorama de todos los papers con afiliación chilena registrados: cuántos se revisaron, "
                "cuáles faltan, cuáles están retractados y qué se encontró.")
    st.info(AVISO)

    t1, t2, t3, t4, t5, t6 = st.tabs(
        ["Resumen", "Año, área y revista", "Retractados y pendientes", "Referencias no encontradas",
         "Explorador", "Alcance y fuentes"])
    with t1:
        pestana_resumen(papers, corridas)
    with t2:
        pestana_distribucion(papers)
    with t3:
        pestana_retractados_pendientes(papers)
    with t4:
        pestana_referencias(papers, refs)
    with t5:
        pestana_explorador(papers)
    with t6:
        st.subheader("Alcance y límites")
        st.markdown(seccion_readme("Alcance y límites") or "Ver README.md.")
        st.subheader("Fuentes")
        st.markdown(seccion_readme("Fuentes") or "OpenAlex, Crossref, PubMed Central y Retraction Watch.")
        st.subheader("Cómo se leen los datos")
        st.markdown(
            "Los CSV se cruzan por la columna `clave`: el DOI en minúsculas y sin `https://doi.org/`. "
            "Si no hay DOI, es el PMCID y, si tampoco hay, `SIN-DOI-` más el título."
        )


# ----------------------------------------------------------------------------- navegación

def pagina_hallazgos():
    papers, hallazgos, refs, _ = cargar()
    informe_hallazgos(papers, hallazgos, refs)


def pagina_hallazgos_alias():
    pagina_hallazgos()


def pagina_revision():
    papers, _, refs, corridas = cargar()
    informe_revision(papers, refs, corridas)


def main():
    papers, hallazgos, refs, _ = cargar()

    # El informe 1 es la página por defecto y vive en la raíz (/); su url_path no se usa.
    # /hallazgos es un alias oculto del mismo informe, para los enlaces ya compartidos.
    navegacion = st.navigation([
        st.Page(pagina_hallazgos, title="Informe 1 · Hallazgos", icon="🔎", url_path="informe-hallazgos",
                default=True),
        st.Page(pagina_revision, title="Informe 2 · Revisión de la base", icon="📊", url_path="revision"),
        st.Page(pagina_hallazgos_alias, title="Informe 1 · Hallazgos", icon="🔎", url_path="hallazgos",
                visibility="hidden"),
    ])

    st.sidebar.caption("Corte inicial: 29 de diciembre de 2026.")
    st.sidebar.caption(
        f"{miles(len(papers))} papers · {miles(len(hallazgos))} hallazgos · "
        f"{miles(len(refs))} referencias no encontradas")
    st.sidebar.caption("Datos: OpenAlex, Crossref, PubMed Central y Retraction Watch.")
    st.sidebar.caption(f"Reclamos y correcciones: [abrir un issue]({GITHUB_ISSUES}) · "
                       f"[Datos y código]({GITHUB_REPO})")

    navegacion.run()


# Streamlit ejecuta el script como __main__; al importarlo (pruebas) no arranca solo.
if __name__ == "__main__":
    main()
