# Documentos públicos de la CNDC y la ANC

Índice y texto de los dictámenes, resoluciones y disposiciones que la Comisión Nacional de Defensa de la Competencia (CNDC) y la Autoridad Nacional de la Competencia (ANC) de Argentina publican en su [buscador oficial](https://cndc.produccion.gob.ar/buscador). Incluye concentraciones económicas, conductas anticompetitivas, investigaciones de mercado y opiniones consultivas.

El objetivo es poder buscar en el texto completo de los precedentes. El buscador oficial busca sobre todo por carátula y número, y los PDF escaneados no se pueden buscar.

**No es un sitio oficial.** El texto se extrae en forma automática y puede tener errores, sobre todo en los documentos escaneados, que se leen con reconocimiento de caracteres (OCR). Para citar, usá siempre el PDF oficial, cuyo enlace figura en el índice y al comienzo de cada archivo de texto.

## Contenido

| Ruta | Qué tiene |
|---|---|
| `datos/indice.csv` | Una fila por documento: `id` (número de nodo del sitio oficial), `tipo`, `caratula`, `dictamen`, `resolucion`, `fecha`, `pdf_url` (PDF oficial), `pdf_bytes`, `paginas`, `metodo_texto` (`pdftotext` u `ocr`), `palabras`, `actualizado` |
| `texto/<tipo>/<id>.txt` | Texto completo del documento, con una cabecera que indica carátula, dictamen, resolución, fecha y enlace al PDF oficial |
| `scripts/actualizar.py` | Proceso que recorre el buscador oficial y extrae los textos |
| `.github/workflows/actualizar.yml` | Programación automática del proceso |

Los PDF no se copian, para no duplicar los archivos oficiales y para mantener el repositorio liviano.

## Cómo buscar

- En GitHub: buscador del repositorio, por ejemplo `licitación path:texto/conductas`.
- Con una copia local: `grep -ril "transformadores" texto/concentraciones`.
- Para leer un archivo sin clonar: `https://raw.githubusercontent.com/iirachet87/anc-documentos-publicos/main/texto/<tipo>/<id>.txt`.

## Actualización

**Estado al 10/12/2026:** el índice está completo (4.183 documentos al 5/12/2026; 25 sin PDF). Los textos se cargan por lotes de unos 250 MB de PDF, del más reciente al más antiguo; la columna `metodo_texto` vacía indica que ese documento todavía no tiene texto.

El sitio de la CNDC rechaza los pedidos que llegan desde GitHub Actions (HTTP 403), por eso la actualización automática está suspendida. Mientras tanto, los PDF se bajan desde un navegador común, un pedido por vez y con 3 segundos de pausa, y el texto se extrae con `python3 scripts/actualizar.py --desde-carpeta <carpeta>`, donde la carpeta tiene la forma `<tipo>/<id>.pdf`. Los PDF no se suben al repositorio.

## Alcance

Solo documentos que la CNDC y la ANC ya publicaron en su sitio. No incluye expedientes en trámite, información confidencial ni material interno.
