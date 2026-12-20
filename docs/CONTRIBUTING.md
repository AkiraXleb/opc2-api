# Correcciones / Corrections

1. Habilitar Issues en el repositorio de GitHub.
2. Configurar `github_repository` en `config/project.json`, por ejemplo `"TU_USUARIO/opc2-api"`.
3. Abrir una propuesta desde Issues o el botón **Proponer corrección** del Explorer. La propuesta se prellena en GitHub; el usuario confirma el envío. Si no se configuró el repositorio, se exporta JSON local.
4. El mantenedor contrastará serial, edición, dato propuesto y evidencia. El contenido de un Issue es entrada no confiable, no debe ejecutarse ni aplicarse directamente.
5. Si se acepta, el mantenedor crea un archivo conforme a [correction.example.json](correction.example.json) en `corrections/approved/`. El campo `value` es JSON: cadena para nombre, región y fecha; array de cadenas para desarrolladores/capturas; entero para jugadores; objeto de esquema para rating; URL HTTPS para medios. La fecha usa AAAA-MM-DD.
6. Registrar el SHA-256 del archivo en `approved_corrections` de la aprobación privada, y verificar la URL de evidencia, la fuente y los campos correspondientes. Para una URL multimedia se requiere autorización de uso independiente.
7. Regenerar la producción localmente cuando las fuentes estén autorizadas, comprobar el resultado y publicar únicamente el directorio resultante. No hay cambios automáticos por etiquetar un Issue; el flujo CI solo genera demo mientras se revisan permisos.

No incluir credenciales, información personal, ROMs, enlaces a descargas de juegos ni contenidos que no tengas derecho a compartir. Las propuestas son públicas. Rechazar datos ambiguos en lugar de inventarlos.

## Licencia de contribuciones / Contribution license

Las contribuciones de código y documentación se ofrecen bajo la licencia del proyecto ([PolyForm Noncommercial 1.0.0](../LICENSE)). Conserva los avisos de autoría aplicables y aporta únicamente material que tengas derecho a compartir. Si se requiere un permiso comercial adicional, deberá acordarse con los titulares correspondientes.

Code and documentation contributions are offered under the project's license. Retain applicable attribution notices and submit only material you have permission to share. Additional commercial permissions require agreement from the relevant rights holders.
