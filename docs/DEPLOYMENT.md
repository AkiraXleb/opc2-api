# Subir y desplegar / Deploy

## 1. GitHub

Antes de preparar una publicación, confirmar con el mantenedor la copia de trabajo, la rama y el remoto del repositorio `opc2-api`. Abrir PowerShell en la carpeta que contiene README.md. Mantener `public_catalog_enabled` en `false` mientras se revisan los permisos.

```powershell
git status --short
git branch --show-current
git remote -v
git status --ignored --short
```

Si la carpeta carece de `.git`, coordinar primero la incorporación al repositorio existente. Preparar exclusivamente archivos fuente revisados de forma individual y comprobar `git diff --cached --name-only` antes de un commit. Excluir `private/`, `review/`, `imports/`, cachés, credenciales y archivos de producción. Los avisos de terceros requeridos deben acompañar los artefactos correspondientes según sus derechos. La publicación y el despliegue requieren autorización explícita.

## 2. GitHub Actions

En Actions, el workflow **Validate OPC2 API (demo only)** ejecuta pruebas y genera un artifact de demo con ambas versiones. No despliega, no tiene permisos de escritura y no ejecuta contenido de Issues. Los cambios se aprueban por commit y la producción permanece cerrada.

## 3. Cloudflare Pages (cuando quieras mostrar la demo)

Conectar el repositorio desde Workers & Pages mediante integración Git. Rama main. Sin framework. Configurar el comando de build:

```sh
python -m pip install -r requirements.txt && python scripts/prepare_site.py --mode demo
```

Directorio de salida: `public`. Configurar Python 3.12 si el entorno lo requiere. No agregar Functions. La publicación de este modo incluye solo datos ficticios, logo y Explorer.

Los datos estáticos no necesitan un servidor dedicado.

## Beta pública con datos reales

`config/public-beta.json` enumera las fuentes incluidas. El mantenedor genera el sitio en su equipo, porque necesita las evidencias privadas:

```powershell
py scripts/build_public_beta.py
```

El resultado queda en `public-beta/`, que Git ignora. La generación se detiene si encuentra rutas privadas, correos, claves o textos de la revisión privada. Para publicarlo, reemplazar todo el contenido de la rama `gh-pages` por el de esa carpeta. En GitHub, Settings > Pages > Deploy from a branch > `gh-pages` / root.

Para retirar una fuente, quitarla de `config/public-beta.json` (o marcarla `denied` en `config/source-policy.json`), regenerar y volver a publicar. Este modo no cambia `public_catalog_enabled`.

## 4. Producción (solo tras autorizar datos y medios)

El mantenedor dispone de un registro privado `data/production-games.json` (mapa serial → ficha v1 validada), con fuentes por campo. Elaborar un `data/production-approval.json` a partir de `data/production-approval.example.json`. Marcar approved solamente después de revisar el conjunto exacto, registrar su SHA-256 y el SHA-256 de config/source-policy.json (policy_sha256), las URLs de fuentes y las URLs multimedia con autorización explícita. Añadir los hashes de las correcciones de `corrections/approved/` que se aprobaron manualmente. No subir los archivos privados sin certeza de sus derechos. La opción `public_catalog_enabled` debe ser true de manera intencional.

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

Antes de aprobar la producción, consultar [validación de permisos](RIGHTS.md).
