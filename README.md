# Billetsystem 2026 Demo

En lys og interaktiv demo af et billetsystem med API-first backend, SQLite-persistens og tre frontends:

- `Web Booking` til gæstekøb og reservationer
- `Member Lounge` til medlemskab, medlemspris og loyalitetsflow
- `Box Office / POS` til skrankesalg, reservationsafhentning og scanning

Alt brugeren gør i frontend bliver gemt i serverens database og vist i dashboardet som KPI'er, grafer og live event-log.

## Bygget til

- GitHub som almindeligt kildekode-repo
- Render som Python web service
- Lokal demo uden eksterne Python-afhængigheder

## Lokal kørsel

1. Gå til projektmappen:

   ```bash
   cd /Users/mads/Documents/Billetsystem
   ```

2. Start serveren:

   ```bash
   python3 app.py
   ```

3. Åbn derefter:

   [http://localhost:8000](http://localhost:8000)

## Data og persistens

- SQLite database: `data/billetsystem.db`
- Importeret kravspec: `data/requirements.json`
- Hvis databasen slettes, bliver demo-data genskabt ved næste opstart

## Excel-import

Kravspecifikationen er udtrukket fra Excel og gemt som JSON, så appen kan deployes uden den originale `.xlsx`.

For at regenerere data fra en ny Excel-fil:

```bash
python3 scripts/extract_requirements.py "/sti/til/Kravspec 2026.xlsx" "data/requirements.json"
```

## Render

Projektet indeholder allerede en `render.yaml`, så appen kan deployes som en Render Blueprint.

Standardopsætning:

- Runtime: `python`
- Start command: `python3 app.py`
- Databasefil på Render: `/opt/render/project/src/data/billetsystem.db`

Vigtigt:

- SQLite gemmer data lokalt i appens filsystem, hvilket er fint til demo og test.
- Hvis data også skal overleve redeploys og container-genstarter på Render, skal vi bagefter enten:
  - tilføje en persistent disk, eller
  - flytte databasen til Render Postgres.

## Struktur

```text
app.py                     HTTP-server og routing
billetsystem/database.py   SQLite, seed-data, API-logik
billetsystem/demo_data.py  Demoindhold og oplevelsesdefinitioner
static/                    HTML, CSS og JavaScript frontend
data/requirements.json     Importeret kravspec
scripts/extract_requirements.py
render.yaml
```
