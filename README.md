# Azzurri LWC 2026

Pagina per telefono con i risultati degli italiani ai Mondiali di salvamento 2026 (Nazionale Open, Oceano e Piscina).

- `index.html` – la pagina. Il tasto **Aggiorna** ricarica `data.json`.
- `update.py` – legge i risultati da Liveheats e riscrive `data.json`.
- `../.github/workflows/lwc2026.yml` – esegue `update.py` ogni 5 minuti (7–20 ora sudafricana, 5–13 dicembre). Si può lanciare anche a mano da **Actions → LWC 2026 → Run workflow**.

Per vederla online: **Settings → Pages → Deploy from a branch → main / (root)**. Indirizzo: `https://fisioterapiamolinari.github.io/fisioexpert/lwc2026/`.
