# Subir y desplegar / Deploy

## 1. GitHub

Crear un repositorio vacío llamado `opc2-api`, sin inicializar README. Descomprimir este paquete y abrir PowerShell en la carpeta que contiene README.md. Sustituir TU_USUARIO por el usuario real en config/project.json, propiedad github_repository, por ejemplo `"TU_USUARIO/opc2-api"`. Mantener public_catalog_enabled en false.

```powershell
git init
git add .
git status --short
git commit -m "Initial OPC2 API repository"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/opc2-api.git
git push -u origin main
```

Asegúrate de que no aparezcan `review/`, `imports/`, credenciales o archivos de producción privados en git status. No uses git add -f. El paquete no contiene el catálogo privado. La API previa sigue funcionando localmente desde su ZIP de revisión.

## 2. GitHub Actions

En Actions, el workflow **Validate OPC2 API (demo only)** ejecuta pruebas y genera un artifact de demo con ambas versiones. No despliega, no tiene permisos de escritura y no ejecuta contenido de Issues. Los cambios se aprueban por commit y la producción permanece cerrada.

## 3. Cloudflare Pages (cuando quieras mostrar la demo)

Conectar el repositorio desde Workers & Pages mediante integración Git. Rama main. Sin framework. Configurar el comando de build:

```sh
python -m pip install -r requirements.txt && python scripts/prepare_site.py --mode demo
```

Directorio de salida: `public`. Configurar Python 3.12 si el entorno lo requiere. No agregar Functions. La publicación de este modo incluye solo datos ficticios, logo y Explorer.

La API completa no se despliega aún. Los datos estáticos no necesitan un servidor dedicado.

## 4. Producción (solo tras autorizar datos y medios)

El mantenedor dispone de un registro privado `data/production-games.json` (mapa serial → ficha v1 validada), con fuentes por campo. Elaborar un `data/production-approval.json` a partir de `data/production-approval.example.json`. Marcar approved solamente después de revisar el conjunto exacto, registrar su SHA-256, las URLs de fuentes y las URLs multimedia con autorización explícita. Añadir los hashes de las correcciones de `corrections/approved/` que se aprobaron manualmente. No subir los archivos privados sin certeza de sus derechos. La opción `public_catalog_enabled` debe ser true de manera intencional.

```powershell
py scripts/prepare_site.py --mode production
```

El generador bloquea la producción si falta el registro, cambió el hash, hay fuentes o medios sin autorización documentada, o hay correcciones sin aprobar. Este control comprueba el registro declarado por el mantenedor; no determina por sí mismo si una licencia es válida. La generación de producción es local y manual. Para automatizar el despliegue real, configurar posteriormente un entorno autorizado y credenciales de despliegue en los secretos de GitHub/Cloudflare; **no en el código**. Revisar el resultado antes de publicar el manifiesto nuevo. Si se actualiza un catálogo real, mantener objetos inmutables anteriores disponibles mientras se propaga el manifiesto.

## Documentación oficial

- [GitHub Issue forms](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms)
- [GitHub Actions Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
- [Cloudflare Pages Git integration](https://developers.cloudflare.com/pages/configuration/git-integration/)


## 5. Donaciones (opcional)

La sección en ambos README ya está preparada. Cuando tengas un enlace de pago oficial, actualiza ambos README y copia `docs/FUNDING.example.yml` a `.github/FUNDING.yml` con una cuenta real. GitHub mostrará el botón Sponsor si está correctamente configurado. No se incluyen enlaces, cuentas de pago ni patrocinadores inventados.
