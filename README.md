# Documentos públicos de la CNDC y la ANC

Índice y texto de los dictámenes, resoluciones y disposiciones que la Comisión Nacional de Defensa de la Competencia (CNDC) y la Autoridad Nacional de la Competencia (ANC) de Argentina publican en el sitio [cndc.produccion.gob.ar](https://cndc.produccion.gob.ar/): el buscador de dictámenes y resoluciones (que incluye diligencias preliminares y solicitudes de opinión del art. 28) y la sección de fallos judiciales; y los buscadores temáticos de [argentina.gob.ar/defensadelacompetencia](https://www.argentina.gob.ar/defensadelacompetencia/buscadores) (jurisprudencia, multas por notificación tardía, multas por conductas, soluciones conductuales y estructurales, dictámenes destacados, investigaciones de mercado y boletines de jurisprudencia). Incluye concentraciones económicas, conductas anticompetitivas, investigaciones de mercado, opiniones consultivas y sentencias.

El objetivo es poder buscar en el texto completo de los precedentes. El buscador oficial busca sobre todo por carátula y número, y los PDF escaneados no se pueden buscar.

**No es un sitio oficial.** El texto se extrae en forma automática y puede tener errores, sobre todo en los documentos escaneados, que se leen con reconocimiento de caracteres (OCR). Para citar, usá siempre el PDF oficial, cuyo enlace figura en el índice y al comienzo de cada archivo de texto.

## Contenido

| Ruta | Qué tiene |
|---|---|
| `datos/indice.csv` | Una fila por documento (no por expediente). Columnas: `id` (número de nodo del sitio oficial; en fallos, `fallo-` y el nombre del PDF), `tipo`, `caratula`, `dictamen`, `resolucion`, `fecha`, `pdf_url` (PDF oficial), `pdf_bytes`, `paginas`, `metodo_texto` (`pdftotext`, `ocr` o `duplicado_de:<id>`), `palabras`, `actualizado`, `expediente` (normalizado: CONC n, COND n, OPI n, IM n, DP n, RP n; "C. n" se lee como COND n), `industria` y `tipo_concentracion` (clasificación del buscador avanzado oficial), `fuentes`, `sha1` (huella del PDF) y `nota` |
| `texto/<tipo>/<id>.txt` | Texto completo del documento, con una cabecera que indica carátula, dictamen, resolución, fecha y enlace al PDF oficial |
| `scripts/actualizar.py` | Proceso que recorre el buscador oficial y extrae los textos |
| `scripts/importar_navegador.py` | Incorpora el relevamiento del buscador avanzado y de la sección de fallos hecho desde un navegador |
| `.github/workflows/actualizar.yml` | Programación automática del proceso |

Los PDF no se copian, para no duplicar los archivos oficiales y para mantener el repositorio liviano.

## Cómo se evitan los duplicados

- Un registro por documento; la clave es el id de nodo del sitio oficial.
- Los documentos de un mismo expediente (dictamen, resolución, sentencia) se vinculan por `expediente`, no se fusionan.
- 129 fallos que el buscador lista como documentos sin tipo y sin PDF se fusionaron con la fila correspondiente de la sección de fallos (`fuentes` indica ambos orígenes).
- Si dos registros enlazan un PDF idéntico (mismo `sha1`), el texto se guarda una sola vez y el otro queda como `duplicado_de:<id>`, con una `nota`. Caso detectado: CONC 1985 (Newsan) enlaza el PDF de CONC 1983 (Amber Equityco); el documento de CONC 1985 no está publicado.
- Los buscadores temáticos de argentina.gob.ar se cruzaron con el índice por URL y por nombre de archivo: de 554 PDF enlazados, 195 ya estaban (se les sumó la fuente y los datos de la tabla en `datos_anc`) y 359 son documentos nuevos. De estos, 316 comparten expediente con documentos ya indexados y quedan vinculados por `expediente`; al extraer el texto, 33 resultaron idénticos por `sha1` a documentos ya indexados y quedaron marcados como `duplicado_de` (sin texto repetido). Dos enlaces del buscador de argentina.gob.ar devuelven error 404 (`metodo_texto = error_descarga`).
- Se excluyó una entrada ajena al sitio cargada en el buscador ("Sektor Pertanian Indonesia").

## Cómo buscar

- En GitHub: buscador del repositorio, por ejemplo `licitación path:texto/conductas`.
- Con una copia local: `grep -ril "transformadores" texto/concentraciones`.
- Para leer un archivo sin clonar: `https://raw.githubusercontent.com/iirachet87/anc-documentos-publicos/main/texto/<tipo>/<id>.txt`.

## Actualización

**Estado al 10/12/2026:** carga completa. El índice tiene 4.769 documentos (2.213 concentraciones, 1.611 conductas, 493 opiniones consultivas, 367 fallos, 42 diligencias preliminares, 32 documentos de investigaciones de mercado, 7 solicitudes de opinión del art. 28, 3 boletines de jurisprudencia y 1 sin clasificar). Tienen texto 4.619 (3.023 por `pdftotext` y 1.596 por OCR); 122 son PDF idénticos a otro registro (`duplicado_de`), 25 no tienen PDF publicado y 3 enlaces oficiales devuelven error 404.

El sitio de la CNDC rechaza los pedidos que llegan desde GitHub Actions (HTTP 403), por eso la actualización automática está suspendida. Mientras tanto, los PDF se bajan desde un navegador común, un pedido por vez y con 3 segundos de pausa, y el texto se extrae con `python3 scripts/actualizar.py --desde-carpeta <carpeta>`, donde la carpeta tiene la forma `<tipo>/<id>.pdf`. Los PDF no se suben al repositorio.

## Alcance

Solo documentos que la CNDC y la ANC ya publicaron en su sitio. No incluye expedientes en trámite, información confidencial ni material interno.
