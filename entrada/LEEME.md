# Carga de documentos nuevos

Subí acá, en un mismo envío ("Add file" y después "Upload files"):

1. `nuevos.csv`, con las columnas `id,tipo,caratula,dictamen,resolucion,fecha,pdf_url`.
2. Un `.zip` con los PDF, cada uno llamado `<id>.pdf`. La carga por el navegador admite hasta 25 MB por archivo.

El resto corre solo: se extrae el texto, se suma al índice y esta carpeta queda vacía. El resultado se ve en la pestaña "Actions". Si algo no cierra, no se cambia nada y GitHub avisa que la corrida falló.

**Este repositorio es público: sólo documentos ya publicados por la autoridad.**
