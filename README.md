# Documentos públicos de la CNDC y la ANC

Índice y texto de los dictámenes, resoluciones y disposiciones que la Comisión Nacional de Defensa de la Competencia (CNDC) y la Autoridad Nacional de la Competencia (ANC) de Argentina publican en el sitio [cndc.produccion.gob.ar](https://cndc.produccion.gob.ar/): el buscador de dictámenes y resoluciones (que incluye diligencias preliminares y solicitudes de opinión del art. 28) y la sección de fallos judiciales; y los buscadores temáticos de [argentina.gob.ar/defensadelacompetencia](https://www.argentina.gob.ar/defensadelacompetencia/buscadores) (jurisprudencia, multas por notificación tardía, multas por conductas, soluciones conductuales y estructurales, dictámenes destacados, investigaciones de mercado y boletines de jurisprudencia). Incluye concentraciones económicas, conductas anticompetitivas, investigaciones de mercado, opiniones consultivas y sentencias.

El objetivo es poder buscar en el texto completo de los precedentes. El buscador oficial busca sobre todo por carátula y número, y los PDF escaneados no se pueden buscar.

**No es un sitio oficial.** El texto se extrae en forma automática y puede tener errores, sobre todo en los documentos escaneados, que se leen con reconocimiento de caracteres (OCR). Para citar, usá siempre el PDF oficial, cuyo enlace figura en el índice y al comienzo de cada archivo de texto.

## Contenido

| Ruta | Qué tiene |
|---|---|
| `datos/indice.csv` | Una fila por documento (no por expediente). Columnas: `id` (número de nodo del sitio oficial; en fallos, `fallo-` y el nombre del PDF), `tipo`, `caratula`, `dictamen`, `resolucion`, `fecha`, `pdf_url` (PDF oficial), `pdf_bytes`, `paginas`, `metodo_texto` (`pdftotext`, `ocr` o `duplicado_de:<id>`), `palabras`, `actualizado`, `expediente` (normalizado: CONC n, COND n, OPI n, IM n, DP n, RP n; "C. n" se lee como COND n), `industria` y `tipo_concentracion` (clasificación del buscador avanzado oficial), `tipo_conducta`, `ambito_conducta`, `conducta_denunciada`, `conducta_resuelta`, `incisos_citados`, `resultado` y las columnas `multa_*` (extracción automática, ver abajo), `fuentes`, `sha1` (huella del PDF) y `nota` |
| `texto/<tipo>/<id>.txt` | Texto completo del documento, con una cabecera que indica carátula, dictamen, resolución, fecha y enlace al PDF oficial |
| `scripts/actualizar.py` | Proceso que recorre el buscador oficial y extrae los textos |
| `scripts/importar_navegador.py` | Incorpora el relevamiento del buscador avanzado y de la sección de fallos hecho desde un navegador |
| `scripts/clasificar_conductas.py` | Extrae de conductas y diligencias preliminares el tipo de conducta denunciada y resuelta, los incisos citados, el resultado y la multa |
| `datos/revision/muestra_tipo_conducta.csv` | Muestra de 72 documentos para revisar a mano esa extracción contra los PDF |
| `.github/workflows/actualizar.yml` | Programación automática del proceso |

Los PDF no se copian, para no duplicar los archivos oficiales y para mantener el repositorio liviano.

## Cómo se evitan los duplicados

- Un registro por documento; la clave es el id de nodo del sitio oficial.
- Los documentos de un mismo expediente (dictamen, resolución, sentencia) se vinculan por `expediente`, no se fusionan.
- 129 fallos que el buscador lista como documentos sin tipo y sin PDF se fusionaron con la fila correspondiente de la sección de fallos (`fuentes` indica ambos orígenes).
- Si dos registros enlazan un PDF idéntico (mismo `sha1`), el texto se guarda una sola vez y el otro queda como `duplicado_de:<id>`, con una `nota`. Caso detectado: CONC 1985 (Newsan) enlaza el PDF de CONC 1983 (Amber Equityco); el documento de CONC 1985 no está publicado.
- Los buscadores temáticos de argentina.gob.ar se cruzaron con el índice por URL y por nombre de archivo: de 554 PDF enlazados, 195 ya estaban (se les sumó la fuente y los datos de la tabla en `datos_anc`) y 359 son documentos nuevos. De estos, 316 comparten expediente con documentos ya indexados y quedan vinculados por `expediente`; al extraer el texto, 33 resultaron idénticos por `sha1` a documentos ya indexados y quedaron marcados como `duplicado_de` (sin texto repetido). Dos enlaces del buscador de argentina.gob.ar devuelven error 404 (`metodo_texto = error_descarga`).
- Se excluyó una entrada ajena al sitio cargada en el buscador ("Sektor Pertanian Indonesia").

## Clasificación de conductas por tipo, resultado y multa

`python3 scripts/clasificar_conductas.py` completa estas columnas para conductas y diligencias preliminares. Es una extracción por reglas de texto, no una calificación jurídica ni una lectura humana de cada documento: sirve para acotar búsquedas, y todo dato que se vaya a citar se verifica en el PDF oficial.

| Columna | Qué tiene | De dónde sale |
|---|---|---|
| `conducta_denunciada` | Etiquetas de la conducta denunciada | Carátula y primeros 6.000 caracteres, más los incisos citados ahí |
| `conducta_resuelta` | Etiquetas de lo que se imputa, sanciona o analiza al resolver | Conclusión del dictamen, articulado (parte resolutiva que sigue a la conclusión) y "resuelve" |
| `incisos_citados` | Artículos e incisos de fondo citados, con su ley (ej. `25.156 art.2 d`) | Texto completo de esas partes; la ley es la que se cita al lado o, si no, la del expediente |
| `resultado` | `sancion`, `compromiso`, `prescripcion`, `archivo`, `imputacion`, `cautelar` (incluye órdenes de cese) o `procesal` (planteos, recursos, nulidades, remisión de actuaciones) | Conclusión y articulado; si no se reconocen, los últimos 3.000 caracteres |
| `multa_montos`, `multa_total` | Montos de multa en pesos nominales de la fecha del documento, sin actualizar | Conclusión o articulado (el que tenga más montos, nunca los dos sumados) |
| `multa_montos_um`, `multa_total_um` | Multas expresadas en unidades móviles (Ley 27.442) | Ídem |
| `multa_notas` | "a cada uno", "por día", "moneda anterior al peso de 1992", "monto tomado de las letras" (cifras truncadas en el texto) o "posible error de OCR en un monto" (otro documento del expediente da el monto multiplicado por 10, 100 o 1.000) | Ídem |
| `multa_ley` | Ley con que se aplicó la multa | Ley citada junto al artículo de la sanción o, si no, la del expediente |
| `multa_fecha_ref`, `multa_total_pesos_1992`, `multa_total_constante`, `multa_base` | Total de la multa en pesos de 1992 en adelante (montos anteriores convertidos de la moneda de la época; UM convertidas con el valor vigente en la fecha, 2018-2026 completo) y en pesos constantes del mes `multa_base` | `scripts/actualizar_multas.py`, con la serie `datos/ipc_empalme.csv` |
| `tipo_conducta`, `ambito_conducta` | Unión de denunciada y resuelta, y ámbito horizontal o unilateral | Para la búsqueda |

- **Etiquetas:** horizontales `precios_concertados`, `reparto_mercado`, `licitaciones`, `intercambio_informacion`, `limitacion_oferta`, `entidad_profesional`, `cargos_simultaneos` y `acuerdo_otro`; unilaterales `negativa_venta`, `discriminacion`, `exclusividad`, `ventas_atadas`, `precios_predatorios`, `precios_excesivos`, `precio_reventa`, `condiciones_comerciales`, `obstaculizar_acceso` y `abuso_otro`. Las `_otro` son residuales: el texto habla de un acuerdo o de un abuso de posición dominante sin una conducta específica reconocible.
- **Tabla de incisos:** art. 41 de la Ley 22.262, art. 2 de la Ley 25.156 y arts. 2 y 3 de la Ley 27.442, verificados el 11/12/2026 contra InfoLeg (leyes 25.156 y 27.442) y contra la reproducción de la Ley 22.262 de la Revista del IBRAC (fuente secundaria). Está en `INCISOS` dentro del script.
- **Resultado al 11/12/2026:** sobre 1.653 documentos, 910 con conducta denunciada, 478 con conducta resuelta, 191 con incisos citados y 120 con multa extraída. Resultados: archivo 1204, sancion 135, sin dato 110, procesal 73, compromiso 60, cautelar 40, prescripcion 18, imputacion 13.
- **Controles hechos:** las multas de COND 1142 (gelatinas: $ 10.000.000 a cada laboratorio y $ 200.000 por persona humana), COND 697 (oxígeno), COND 506 (cemento, $ 309,7 millones en total en la resolución) y COND 1637 (molinos) coinciden con las resoluciones. **La precisión general no está medida:** para eso está la muestra de `datos/revision/`, que se revisa contra los PDF.
- **Límites conocidos:** errores de OCR en montos (se corrigen cuando el monto en letras muestra que las cifras están truncadas, como en COND 1142); una etiqueta en la parte final no prueba la conducta, hay que leerla con el resultado; "por día" puede referirse a la multa por incumplir lo ordenado y no a la sanción principal.
- **Pesos constantes:** `datos/ipc_empalme.csv` encadena el IPC-GBA del INDEC (serie histórica empalmada, hasta dic-2006), el IPC de San Luis (ene-2007 a jul-2012), el IPC de la Ciudad de Buenos Aires (ago-2012 a dic-2016) y el IPC nacional del INDEC (desde ene-2017), criterio que sugirió el INDEC al declarar la emergencia estadística. Las series originales están en `datos/fuentes_ipc/` y la serie se rehace con `python3 scripts/armar_ipc.py`. Control: la variación anual da 1.343,9% en 1990, 84,0% en 1991, 40,9% en 2002, 24,8% en 2017 y 211,4% en 2023, igual que las cifras oficiales.
- Después de cada actualización del índice hay que correr `clasificar_conductas.py` y luego `actualizar_multas.py`; cuando se publique un IPC nuevo, primero `armar_ipc.py` con las series actualizadas.

## Lista de casos

`datos/casos.csv` tiene una fila por caso (expediente) y `datos/documentos_caso.csv` dice a qué caso pertenece cada documento. Los arma `python3 scripts/casos.py . datos`.

- **Caso = sigla y número** (CONC, COND, OPI, DP, IM, RP). Nunca se fusionan dos siglas distintas.
- **Expediente de cada documento:** el del índice; si falta, el que figura en la carátula; si no, el de los primeros 4.000 caracteres del texto (incluye la forma "(C. 431)" en conductas y concentraciones).
- **Documentos sin sigla:** se asignan por número de expediente ministerial (064-, S01:, EX-) cuando ese número corresponde a una sola sigla. Si no, forman un caso propio (`MIN …` o `DOC …`).
- **Fallos:** van al caso que revisan cuando el fallo cita el expediente de la autoridad (192 de 367). Los demás quedan como causa propia (`FALLO …`).
- **Casos relacionados:** siglas que comparten número ministerial, por ejemplo una OPI que derivó en una notificación (`casos_relacionados`).
- **Materia:** sale del tipo de documento, no de la sigla, porque hasta 2018 las investigaciones de mercado se numeraban como conductas (C. 967, C. 999, C. 1014, etc.).
- **Límite:** los 287 casos `MIN`/`DOC` de concentraciones, conductas y OPI son documentos sin número de expediente identificable. Algunos pueden pertenecer a un caso ya listado, así que el total de casos de esas materias es un máximo.

## Cómo buscar

- En GitHub: buscador del repositorio, por ejemplo `licitación path:texto/conductas`.
- Con una copia local: `grep -ril "transformadores" texto/concentraciones`.
- Para leer un archivo sin clonar: `https://raw.githubusercontent.com/iirachet87/anc-documentos-publicos/main/texto/<tipo>/<id>.txt`.

## Actualización

**Estado al 11/12/2026:** carga completa. El índice tiene 4.769 documentos (2.213 concentraciones, 1.611 conductas, 493 opiniones consultivas, 367 fallos, 42 diligencias preliminares, 32 documentos de investigaciones de mercado, 7 solicitudes de opinión del art. 28, 3 boletines de jurisprudencia y 1 sin clasificar). Tienen texto 4.619 (3.023 por `pdftotext` y 1.596 por OCR); 122 son PDF idénticos a otro registro (`duplicado_de`), 25 no tienen PDF publicado y 3 enlaces oficiales devuelven error 404.

El sitio de la CNDC rechaza los pedidos que llegan desde GitHub Actions (HTTP 403), por eso la actualización automática está suspendida. Mientras tanto, los PDF se bajan desde un navegador común, un pedido por vez y con 3 segundos de pausa, y el texto se extrae con `python3 scripts/actualizar.py --desde-carpeta <carpeta>`, donde la carpeta tiene la forma `<tipo>/<id>.pdf`. Los PDF no se suben al repositorio.

## Alcance

Solo documentos que la CNDC y la ANC ya publicaron en su sitio. No incluye expedientes en trámite, información confidencial ni material interno.
