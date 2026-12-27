<p align="center">
  <img src="assets/opc2-api-logo.png" alt="OPC2 API" width="760">
</p>

<h1 align="center">OPC2 API</h1>

<p align="center">
  A static, versioned metadata catalog for PlayStation 2 game libraries.<br>
  Built for OPC2, with offline synchronization and community-assisted corrections.
</p>

<p align="center">
  <a href="README.es.md">Español</a> ·
  <a href="docs/ARCHITECTURE.md">API architecture</a> ·
  <a href="docs/CONTRIBUTING.md">Contribute</a> ·
  <a href="docs/DEPLOYMENT.md">Deployment</a>
</p>

## Overview

OPC2 API organizes game information by disc serial and relates regional editions through a normalized title catalog. It is designed to work with statically hosted JSON, without a dedicated API server or API keys in the client.

The **public beta** contains real metadata for 12,917 PS2 editions from credited sources. It is generated in the `gh-pages` branch. Values labelled "(sin contrastar)" come from a single source or an unconfirmed record, and the catalog can contain errors. It contains no covers, game ROMs or other third-party media.

| Feature | Status |
|---|---|
| Serial-based lookup and regional editions | Implemented |
| Versioned JSON and SHA-256 verification | Implemented |
| Offline client cache and incremental updates | Implemented |
| Field-level provenance and fallback media | Implemented |
| Community correction proposals through GitHub | Ready to configure |
| Automated demo build and tests | Implemented |
| Public beta with real metadata | Available |
| Covers and other media | Pending permission |
| Native OPC2 / Godot integration | Planned |
| Gameplay videos | Planned |

## Catalog development

The public beta covers 12,917 editions and 11,345 title records: developers for 85.8%, player counts for 69.4% and release dates for 65.7%. These are not counts of unique retail games, and do not certify the accuracy of every field. Each record names the source of every field, and [`DATA-LICENSES.txt`](https://github.com/AkiraXleb/opc2-api/blob/gh-pages/DATA-LICENSES.txt) lists the terms of each source.

## Get started

Requirements: Python 3.12 recommended.

```bash
python -m pip install -r requirements.txt
python scripts/prepare_site.py --mode demo
python -m http.server 8000 --directory public
```

Open:

| Route | Purpose |
|---|---|
| [localhost:8000/](http://localhost:8000/) | Demo homepage |
| [localhost:8000/v2/explorer.html](http://localhost:8000/v2/explorer.html) | API Explorer 2.0 |
| [localhost:8000/api.html](http://localhost:8000/api.html) | Human-readable API documentation |
| [localhost:8000/fuentes.html](http://localhost:8000/fuentes.html) | Source rights and credits |
| [localhost:8000/retirada.html](http://localhost:8000/retirada.html) | Removal requests |
| [localhost:8000/v2/index.json](http://localhost:8000/v2/index.json) | Versioned manifest |
| [localhost:8000/index.json](http://localhost:8000/index.json) | Compatibility API v1 |

The bundled demo uses identifiers such as `DEMO-00001`, which are fictional identifiers.
When using the private review as well, serve the demo on a different local port, such as 8003, to keep browser storage separated by origin.

### Offline client

```bash
python scripts/catalog_v2.py --cache cache-opc2 sync http://localhost:8000/v2/
python scripts/catalog_v2.py --cache cache-opc2 get DEMO-00001
```

After synchronization, the Python client can read cached metadata without a network connection. The browser Explorer can cache the catalog, subject to browser storage and service-worker availability. External media are not cached for offline use.

The private beta requires a current manifest during each session. To query it locally, run `python scripts/catalog_v2.py --cache cache-opc2/beta get SLUS-21050 --url http://localhost:8002/v2/` while the beta server is running. A known incomplete update blocks use of stale cached metadata.

## Community corrections

A correction can be proposed through a GitHub Issue. From the Explorer, configure the repository slug in `config/project.json` to enable a prefilled GitHub issue. Users review the proposal and submit it with their GitHub account.

Corrections are **never applied directly from an Issue**. Maintainers check the evidence, record approval and regenerate the catalog. See [the contribution process](docs/CONTRIBUTING.md).

## Deployment and data rights

GitHub Actions validates the demo and produces a downloadable build artifact. Static hosting can serve the generated `public/` directory. The public beta uses only the sources listed in `config/public-beta.json`. Production generation is explicitly blocked until the maintainer reviews the actual source and media permissions and records approval for the exact dataset.

See [deployment instructions](docs/DEPLOYMENT.md) and [source attribution](docs/SOURCES.md).

OPC2 API is an independent project and is not affiliated with Sony Interactive Entertainment, PlayStation, PCSX2 or the listed metadata providers. Third-party marks and artwork belong to their respective owners.

## Source credits and opt-out

Every record names and links its sources. If you created or maintain a source used here, you can opt out with the
[opt-out form](https://github.com/AkiraXleb/opc2-api/issues/new?template=source-removal.yml). A reason is optional.
Once we confirm that you maintain the source, its data and links are removed from the catalog.

## License and credits

The original source code and associated documentation in this revision are available under the [PolyForm Noncommercial License 1.0.0](LICENSE).

**Created by AkiraXleb and OPC2 contributors.** Noncommercial use, modification and redistribution are permitted under the license. The required copyright and creator notice in [NOTICE](NOTICE), together with the license terms or their URL, must accompany copies, including modified copies.

Commercial sale and other commercial uses outside the license's permitted purposes require separate authorization from the applicable rights holders. The license includes specific permissions for certain nonprofit, educational and public institutions. This is source-available software, not OSI-approved open source. Voluntary visible credit is appreciated.

The OPC2 name and logo are project branding outside the software license. Third-party data and media remain subject to their own rights. This change does not revoke permissions already granted for earlier versions.

## Support the project

OPC2 API is developed to make PS2 library metadata accessible and easier to maintain. If the project is useful to you, voluntary donations can support its development, maintenance, and infrastructure.

**Donation links are not available yet.** They will be added here when an official funding account is ready. Donations are always optional and do not gate access to the software.

You can also support the project by reporting incorrect data, contributing code, or starring the repository.

## Source rights validation / Validación de permisos

[Source policy and audit guide / Guía de auditoría](docs/RIGHTS.md). Production remains blocked pending explicit authorization.
