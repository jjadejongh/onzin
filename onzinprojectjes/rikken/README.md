# Rikken Score Tracker

Houd tijdens een potje Rikken de stand bij voor vier spelers. De app toont wie deelt en wie als eerste biedt. Vul het winnende bod en het resultaat in om de puntenverdeling te bekijken voordat je de ronde opslaat.

## Installeren en starten

Gebruik Python 3.12 en uv. Vanuit de hoofdmap van de repository start je de app in PowerShell met het volgende commando. Bij de eerste start installeert uv de pakketten.

```powershell
uv run --directory onzinprojectjes/rikken streamlit run app.py
```

Sta je al in `onzinprojectjes/rikken`, gebruik dan het kortere commando.

```powershell
uv run streamlit run app.py
```

Met pip kun je de app vanuit de Rikken-map in een eigen virtuele omgeving starten.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open de URL uit de terminal, normaal [localhost:8501](http://localhost:8501). Als die poort al bezet is, gebruikt Streamlit de volgende vrije poort. Houd de terminal open tijdens het spelen. Met **Ctrl+C** stop je de server.

## Een spel klaarzetten

Vul de namen in de zijbalk in volgens de zitvolgorde aan tafel. Kies de eerste deler en controleer de instellingen. Op een telefoon open je de zijbalk via de pijltjes linksboven. Na **Spel starten** staan de plaatsen en spelregels vast. Via **Naam wijzigen** kun je een speler hernoemen met behoud van kleur en scores.

| Instelling | Standaard | Gebruik |
|---|---:|---|
| Basispunten | 10 | Waarde van een precies gehaald regulier bod |
| Punten per over- of onderslag | 3 | Extra punten per slag verschil |
| Pieken per tegenstander | 15 | Vast bedrag per tegenstander |
| Misère per tegenstander | 25 | Vast bedrag per tegenstander |
| Doelscore | 100 | Het spel eindigt zodra een speler na een ronde dit totaal bereikt of overschrijdt |
| Maatje krijgt geen minpunten bij verlies | Uit | De rikker betaalt beide tegenstanders volledig |
| Tegenstanders krijgen geen minpunten bij verlies | Uit | Bij winst van het duo krijgen de tegenstanders nul punten |

De twee uitzonderingen gelden alleen bij reguliere boden en kunnen tegelijk aanstaan. Alle waarden zijn hele punten. De doelscore is minstens 1.

## Een ronde invoeren

Iedere speler krijgt dertien kaarten. Een ronde heeft dertien slagen. Controleer eerst of iemand drie of vier azen heeft. Kies dan **Troela** bij **Rondetype**. In alle andere gevallen begint de speler na de deler met bieden. De deler biedt als laatste en schuift na elke opgeslagen ronde één stoel op, ook na Troela.

1. **Bieden.** Kies het winnende bod en de bieder. Aan tafel mag je ieder hoger bod doen en niveaus overslaan. Wie past, blijft die biedronde passen. Als de eerste drie spelers allemaal passen, kies je **Verplicht 7**. De tracker selecteert dan automatisch de deler als bieder.
2. **Spelen.** Kies voor een regulier bod de troef en een aas van een andere kaartsoort. Bij *beter* staat harten vast als troef. De bieder mag zelf de gevraagde aas niet hebben. Dat controleren de spelers aan tafel. De identiteit van het maatje blijft geheim tot de volgende stap. Bij Pieken en Misère speelt de bieder alleen en zonder troef.
3. **Resultaat.** Kies bij een regulier bod het maatje en vul het aantal slagen van het duo samen in. Bij Pieken en Misère vul je de slagen van de bieder in. Controleer de punten voor alle vier de spelers. Met **Terug** pas je de invoer aan. **Ronde opslaan** telt de punten mee en laat de volgende speler delen.

De biedrangorde van laag naar hoog is Rikken (8), Rikken beter, Pieken, 9, 9 beter, Misère, 10, 10 beter, 11, 11 beter, 12, 12 beter, 13 en 13 beter. Verplicht 7 is uitsluitend de uitkomst na drie keer passen.

### Troela

Bij Troela sla je de biedronde over. De partner maakt zich meteen bekend. De tracker kent de handen van de spelers niet, dus je geeft aan wie de partnerkaart heeft.

- **Troela (3 azen)**. Kies de speler met drie azen. De speler met de vierde aas is automatisch het maatje en noemt de kleur van die aas. Vul de vierde aas en de naam van het maatje in.
- **Troela (4 azen)**. Kies de speler met vier azen. Deze speler vraagt een koning naar keuze. Vul de gekozen koning in en wijs de speler aan die deze koning heeft.

Klik op **Maatje bevestigen**. Het maatje kiest de troef uit de drie andere kleuren. Bij de schoppen aas of schoppen koning als partnerkaart kan het maatje dus kiezen uit klaveren, ruiten en harten. Vul na het spelen de gezamenlijke slagen in. Bij beide vormen van Troela moet het duo **minstens 9 slagen** halen. Standaard betaalt het maatje mee bij verlies. Als het maatje is vrijgesteld, betaalt de troelaspeler het volledige bedrag aan elk van de twee tegenstanders.

## Puntentelling

Bij reguliere boden wint het duo als het minstens het geboden aantal slagen haalt. De waarde per tegenstander is **basispunten + aantal over- of onderslagen × punten per slag**. Voor *beter* en Verplicht 7 geldt dezelfde berekening. Standaard krijgen beide winnaars de waarde erbij en verliezen beide verliezers diezelfde waarde.

Bij een bod van 9 leveren de standaardbedragen de volgende scores op.

| Slagen duo | Variant | Rikker | Maatje | Tegenstander 1 | Tegenstander 2 |
|---:|---|---:|---:|---:|---:|
| 11 | Standaard | +16 | +16 | −16 | −16 |
| 9 | Standaard | +10 | +10 | −10 | −10 |
| 8 | Standaard | −13 | −13 | +13 | +13 |
| 8 | Maatje vrijgesteld | −26 | 0 | +13 | +13 |
| 7 | Maatje vrijgesteld | −32 | 0 | +16 | +16 |
| 10 | Tegenstanders vrijgesteld | +13 | +13 | 0 | 0 |

Bij een vrijgesteld maatje betaalt de rikker de volledige waarde tweemaal. Bij vrijgestelde tegenstanders krijgt het winnende duo de normale punten. De som van de vier rondescores kan daardoor positief zijn.

| Solobod | Voorwaarde voor winst | Bieder bij winst | Bieder bij verlies | Per tegenstander bij winst / verlies van de bieder |
|---|---|---:|---:|---:|
| Pieken | Precies 1 slag | +45 | −45 | −15 / +15 |
| Misère | Precies 0 slagen | +75 | −75 | −25 / +25 |

Bij een solobod is de inzet per tegenstander vast, ongeacht hoeveel slagen de bieder afwijkt.

## Stand, correcties en afsluiten

De ranglijst sorteert op totaalscore. De scoretabel houdt de zitvolgorde aan en markeert de hoogste totaalscore met goud. Schuif de tabel op een smal scherm horizontaal voor alle rondegegevens. In de grafiek kun je een lijn verbergen door op de spelersnaam te klikken. De stippellijn geeft de doelscore aan.

Kies **Gespeelde ronde corrigeren** onder de tabel voor een eerdere ronde. Wijzig de invoer en klik op **Correctie opslaan**. De app herberekent alle totalen, de ranglijst, de grafiek en de export. De rondes behouden hun nummer en deler. Als een correctie iedereen onder de doelscore brengt, gaat een automatisch geëindigd spel verder. Een handmatig beëindigd spel blijft afgesloten.

Met **Laatste ronde heropenen** in de zijbalk haal je de laatste ronde na bevestiging uit de stand. De invoer komt terug in de resultaatfase en vervangt de huidige conceptronde. Via **Terug** kun je ook het bod aanpassen.

De hoogste totaalscore wint, inclusief gedeelde winst bij een gelijke hoogste score. Je kunt ook **Spel beëindigen** kiezen en bevestigen. Alleen opgeslagen rondes tellen dan mee. Met **Nieuw spel starten** wis je na bevestiging de voortgang en kun je de spelers en instellingen opnieuw gebruiken.

## Opslag en CSV

De app bewaart de spelinstellingen, spelers, rondehistorie en conceptinvoer automatisch in `data/game_state.json` in deze projectmap. Na herladen kom je terug bij dezelfde stap. De app vervangt het bestand pas na een geslaagde schrijfactie. Als een ander venster intussen een nieuwere versie heeft opgeslagen, laadt de app die stand en kun je je laatste wijziging opnieuw invoeren.

Bewaar een afgerond spel vóór de reset via **Scores downloaden als CSV**. Het bestand `rikken-scores.csv` bevat per ronde vier rijen met de rollen, het bod, de spelgegevens en de ronde- en totaalscores. De export gebruikt puntkomma's en UTF-8 met BOM voor Excel.

## Projectstructuur en tests

De Streamlit-interface staat in `app.py` en de themabestanden in `.streamlit/`. In `src/` staan spelersbeheer, spelverloop, puntentelling, opslag en visualisatie. De tests in `tests/` gebruiken tijdelijke opslag.

Voer vanuit de hoofdmap de tests voor beide trackers afzonderlijk uit.

```powershell
uv run --directory onzinprojectjes/rikken python -m pytest -q
uv run --directory onzinprojectjes/boerenbridge python -m pytest -q
```

Vanuit de Rikken-map volstaat `uv run python -m pytest -q`. Gebruik bij een pip-installatie `python -m pytest -q`.
