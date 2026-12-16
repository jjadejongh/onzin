# Boerenbridge Score Tracker

Houd voorspellingen, slagen en scores lokaal bij. De app bewaart de lopende ronde en de scorehistorie automatisch in `data/game_state.json`. Open de app opnieuw om verder te spelen. Gebruik de zijbalk voor spelers, instellingen en spelbeheer.

## Installeren en starten

Open een terminal in de hoofdmap van het project (`Voor saus` of `onzin` na het klonen). Met uv worden de benodigde pakketten bij de eerste start geïnstalleerd.

```powershell
uv run --directory onzinprojectjes/boerenbridge streamlit run app.py
```

Sta je al in `onzinprojectjes/boerenbridge`, gebruik dan `uv run streamlit run app.py`.

Gebruik je liever pip, open dan `onzinprojectjes/boerenbridge` in een actieve Python 3.12-omgeving.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open de URL die in de terminal verschijnt, normaal [localhost:8501](http://localhost:8501). Als poort 8501 bezet is, kiest Streamlit automatisch de volgende vrije poort. De weergave volgt je systeemthema. Via het menu rechtsboven kun je wisselen tussen de lichte en donkere weergave.

## Een spel bijhouden

1. Voeg 2 tot en met 52 spelers toe. Het kaartspel bepaalt het maximum per speler: 52 gedeeld door het aantal spelers, naar beneden afgerond.
2. Stel het maximale aantal kaarten in. **Trapje op** loopt van één kaart naar het maximum. **Trapje op en af** loopt daarna terug naar één kaart en speelt de hoogste ronde eenmaal.
3. Bevestig de voorspellingen in biedvolgorde en voer de behaalde slagen in. Elke ronde schuift de eerste bieder één plek op in de oorspronkelijke spelerslijst. De behaalde slagen tellen samen op tot het aantal kaarten per speler. In de instellingen kun je verbieden dat de voorspellingen samen precies dat aantal zijn.
4. Een juiste voorspelling levert de ingestelde bonus plus de behaalde slagen maal de ingestelde punten per slag op. Voor iedere slag onder of boven de voorspelling wordt het ingestelde aantal punten per slag afgetrokken. Bij 3 punten per slag en 2 overslagen is de rondescore −6. In de tabel staat het verschil tussen behaalde en voorspelde slagen tussen haakjes.

Tijdens het spel kun je een speler hernoemen. Bij de start worden de deelnemers en spelregels vastgezet. Onder de tabel kun je beide invoervelden van een gespeelde ronde corrigeren of de scores als CSV downloaden. Via de zijbalk kun je de laatste ronde heropenen of na bevestiging een nieuw spel klaarzetten met dezelfde spelers en instellingen. Bij een gelijke hoogste score delen de spelers de eerste plaats.

Bij het hervatten van een opgeslagen spel rekent de app de eerder gespeelde rondes opnieuw uit met de minpuntenregel. De biedvolgorde volgt het rondenummer, ook bij aflopende rondes en bij het heropenen of corrigeren van een ronde.

De tabel gebruikt groen voor een juiste voorspelling, oranje voor een overslag, rood voor een onderslag en goud voor de hoogste totaalscore. Klik op een spelersnaam in de grafieklegenda om de lijn te verbergen of terug te tonen.

## Projectstructuur

- `app.py` bevat de Streamlit-interface.
- `src/game.py`, `src/players.py` en `src/scoring.py` bevatten de spelregels, spelers en puntentelling.
- `src/visualization.py` bouwt de tabel, ranglijst, Plotly-grafiek en CSV met Pandas.
- `src/storage.py` leest en schrijft de lokale spelgegevens onder `data/`.
- `.streamlit/` bevat de thema's, vormgeving en serverinstellingen.
- `tests/` bevat de automatische tests.

## Testen

```powershell
python -m pytest
```

Met uv kun je vanuit deze map testen met `uv run python -m pytest`.
