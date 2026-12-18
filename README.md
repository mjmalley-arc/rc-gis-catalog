# RC GIS Mapping Resource Catalog

Single-page catalog app, served by GitHub Pages and embedded by URL in an ArcGIS Experience Builder Embed widget.

- `index.html`: the app. `CFG.MODE = 'local'` runs on the embedded demo copy (edits stay in the browser). `CFG.MODE = 'agol'` reads and writes the hosted table with the signed-in user's own ArcGIS token (OAuth 2.0 PKCE); set `CLIENT_ID`, `LAYER` and `NOTES` first.
- `scripts/migrate.py`: one-time schema migration (Category to Topics + Source).
- `scripts/notebook_link_check.py`: ArcGIS Notebook for scheduled link checks.
