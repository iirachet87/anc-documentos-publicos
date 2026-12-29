# Documentos públicos de la CNDC y la ANC

Índice y texto de los dictámenes, resoluciones, opiniones y fallos que la Comisión Nacional de Defensa de la Competencia (CNDC) y la Autoridad Nacional de la Competencia (ANC) de Argentina publicaron en sus sitios oficiales, con el enlace a cada PDF oficial.

Este repositorio contiene sólo material ya publicado por la autoridad:

- `datos/indice.csv`: un registro por documento, con carátula, número de dictamen y resolución, fecha, expediente, enlace al PDF oficial y los filtros del buscador oficial (industria y tipo de concentración).
- **Fechas:** `fecha` es la que muestra el buscador oficial, que a veces no es la del acto. `fecha_acto` es la del encabezado de la resolución o disposición, y `fecha_control` dice si coinciden (`coincide`, `distinta`, `agregada`, `revisar` o `sin_comprobar`). Para citar o filtrar vale `fecha_acto` y, si está vacía, `fecha`. La completa y la controla `scripts/fecha_acto.py`; lo revisado a mano está en `datos/fechas_revisadas.csv`.
- `texto/<tipo>/<id>.txt`: texto extraído de cada PDF (pdftotext; OCR con Tesseract cuando el PDF es una imagen). Puede tener errores de reconocimiento: ante cualquier duda, vale el PDF oficial.
- `scripts/`: los programas que descargan el índice y los PDF del sitio oficial, un pedido por vez y con pausa.

Cuando el sitio oficial publica el mismo documento más de una vez, el texto se guarda una sola vez, en la copia más completa. Los demás registros siguen en el índice con su enlace oficial y `metodo_texto = duplicado_de:<id>`. Al 22/12/2026 hay 4.771 registros y 4.330 textos.

Fuentes: buscador de la CNDC (cndc.produccion.gob.ar), su sección de fallos y los buscadores temáticos de argentina.gob.ar. El texto oficial es siempre el del PDF publicado por la autoridad.
