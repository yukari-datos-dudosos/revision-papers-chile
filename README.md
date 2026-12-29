# Papers chilenos revisados

Registro de papers con al menos un autor de afiliación chilena, para revisar los nuevos sin repetir los anteriores. Corte inicial: 29 de diciembre de 2026.

Es un análisis de transparencia con fines de auditoría. Revisiones como esta se están haciendo en muchos lugares; aquí aplicamos el mismo análisis a la producción científica con autores en Chile, como un aporte a ese esfuerzo.

**Reclamos y correcciones:** [abre un issue](https://github.com/yukari-datos-dudosos/revision-papers-chile/issues/new?template=reclamo.yml). Todo reclamo se registra y se responde oficialmente como un issue, en público. Responsable: [yukari-datos-dudosos](https://github.com/yukari-datos-dudosos).

**Un hallazgo es una inconsistencia comprobable en lo publicado, no una acusación de fraude.** Casi todos admiten un error honesto. `sin_hallazgo_confirmado` tampoco significa que un paper esté libre de problemas.

## Archivos

| Archivo | Filas | Contenido |
|---|---:|---|
| `data/papers.csv` | 27.857 | Un paper por fila, con su estado de revisión |
| `data/hallazgos.csv` | 31 | Inconsistencias, con evidencia, confianza y explicación posible |
| `data/referencias_no_encontradas.csv` | 107 | Citas que no aparecieron en OpenAlex ni en Crossref |
| `data/corridas.csv` | 1 | Una fila por cada revisión |

Los CSV usan UTF-8 y coma como separador. Todos se cruzan por la columna `clave`: el DOI en minúsculas y sin `https://doi.org/`. Si no hay DOI, es el PMCID y, si tampoco hay, `SIN-DOI-` más el título.

### Estados en `papers.csv`

| Estado | Papers | Significado |
|---|---:|---|
| `revisado` | 25.962 | Se revisó el texto completo |
| `revisado_parcial` | 351 | El archivo no traía el cuerpo del texto |
| `pendiente` | 1.421 | No había texto completo disponible; se debe reintentar |
| `retractado` | 121 | Tiene un aviso de retractación confirmado |
| `retractacion_por_confirmar` | 2 | Solo OpenAlex lo marca como retractado |

`figuras_comparadas` indica si se compararon figuras de ese paper: se hizo en una selección, no en todos.

## Buscar papers nuevos

Requiere Python 3.9 o superior, sin instalar nada más:

```
python nuevos.py --dias 60
```

Consulta OpenAlex, descarta lo que ya está en `papers.csv` y deja en `nuevos.csv` los nuevos y los pendientes por reintentar. No modifica la base. La ventana es larga porque algunos papers se indexan semanas después de publicarse.

## Sitio web

`app.py` es un sitio en Streamlit con dos informes: los hallazgos con su evidencia y el panorama de toda la base. Lee los CSV de `data/` y no modifica nada.

Publicado en <https://yukari-datos-dudosos-revision-papers-chile-app-vsqwif.streamlit.app/>:

- [Informe 1 · Hallazgos](https://yukari-datos-dudosos-revision-papers-chile-app-vsqwif.streamlit.app/), en la raíz. Cada hallazgo tiene su enlace: `/?doi=<doi>` (también funciona `/hallazgos?doi=<doi>`).
- [Informe 2 · Revisión de la base](https://yukari-datos-dudosos-revision-papers-chile-app-vsqwif.streamlit.app/revision)

Se actualiza solo con cada push a `main`. Para correrlo en local:

```
pip install -r requirements.txt
streamlit run app.py
```

## Alcance y límites

- Cubre papers de 2020 a 2026 con PMCID en OpenAlex, más los retractados encontrados al cruzar con Retraction Watch.
- Se revisaron DOI citados, estadísticas, tablas y algunas figuras. Un programa marcó candidatos y los hallazgos se revisaron después uno por uno.
- Una referencia "no encontrada" puede existir en una fuente no indexada o con el título traducido.
- No se buscaron imágenes en espejo ni se revisaron datos crudos.
- No se ha contactado a autores ni revistas (`seguimiento` = `sin_contactar`).

## Fuentes

[OpenAlex](https://openalex.org/), [Crossref](https://www.crossref.org/), [PubMed Central](https://pmc.ncbi.nlm.nih.gov/) y [Retraction Watch](https://gitlab.com/crossref/retraction-watch-data). Cuando una imagen viene de otra publicación, `hallazgos.csv` incluye la URL original y su contexto.
