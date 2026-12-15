# Bitcoin-alarm

Kijkt elk kwartier naar de bitcoinkoers in dollars en stuurt een pushbericht als de kans op een grote beweging hoog is, of als de koers al snel beweegt. Dit is een waarschuwing, geen koop- of verkoopadvies.

## Installeren (ongeveer 10 minuten)

1. **Telefoon:** installeer de app **ntfy** en abonneer je op een zelfbedachte, lange kanaalnaam. Wie de naam kent, kan meelezen, dus houd hem geheim en zet hem niet in deze bestanden.
2. **GitHub:** maak een account en een nieuwe repository. Kies **Public**: dan zijn de controles gratis. De bestanden zijn dan openbaar, je kanaalnaam niet.
3. **Bestanden:** kies *uploading an existing file* en upload `app.py`, `model.json`, `instellingen.json` en `README.md`. Klik op *Commit changes*.
4. **Planning:** kies *Add file > Create new file*. Typ als naam `.github/workflows/bitcoin.yml`, plak de inhoud van `bitcoin.yml` erin en klik op *Commit changes*.
5. **Kanaalnaam:** ga naar *Settings > Secrets and variables > Actions > New repository secret*. Naam: `NTFY_TOPIC`. Waarde: je kanaalnaam.
6. **Testen:** ga naar *Actions > Bitcoin-alarm > Run workflow*. Laat het vinkje bij het testbericht staan. Binnen een minuut of twee krijg je een bericht.

Daarna draait de app vanzelf.

## Instellingen aanpassen

Open `instellingen.json` op GitHub, klik op het potlood, wijzig een getal en klik op *Commit changes*.

| Instelling | Betekenis | Standaard |
|---|---|---|
| `beweging_procent` | Hoe groot de beweging moet zijn: 3, 4, 5, 6, 8 of 10 | 5 |
| `binnen_uren` | Binnen welke tijd: 6, 12, 24 of 48 | 24 |
| `melding_daling_vanaf_kans` | Melding als de kans op een daling minstens zoveel procent is | 25 |
| `melding_stijging_vanaf_kans` | Hetzelfde voor een stijging | 25 |
| `snelle_beweging_procent` | Melding als de koers in een uur zoveel procent beweegt | 3 |
| `weekbericht` | Elke zondag een bericht dat de app nog draait (`true` of `false`) | true |
| `trendmelding` | Melding als de grote trend draait (`true` of `false`) | true |
| `trend_dagen` | Over hoeveel dagen het gemiddelde telt, 10 tot en met 200 | 100 |
| `trend_marge_procent` | Hoe ver de koers erdoorheen moet, 0 tot en met 10 | 2 |

Wijzig je de beweging of de tijd, pas dan ook de kansgrens aan. Een beweging van 3% komt veel vaker voor dan een van 10%.

## Hoeveel meldingen krijg je?

Nagespeeld over januari 2023 tot december 2026, met een model dat alleen data tot en met 2022 kende (5% binnen 24 uur):

| Kansgrens | Kansmeldingen per jaar | Daarna echt 5% omhoog of omlaag |
|---|---|---|
| 15% | 64 | 31% |
| 20% | 36 | 38% |
| **25%** | **18** | **44%** |
| 30% | 8 | 44% |
| Willekeurig moment | | 12% |

Daarnaast waren er ongeveer 38 meldingen per jaar voor een snelle beweging van 3% in een uur.

## De trendmelding

Eens per dag vergelijkt de app de slotkoers (middernacht UTC) met het gemiddelde van de laatste 100 dagen. Je krijgt een bericht als de koers 2% boven dat gemiddelde sluit terwijl hij eronder zat, of andersom.

Nagespeeld over 2017 tot december 2026: 53 signalen, dus ongeveer 5 per jaar. Ongeveer 6 van de 10 bleken achteraf vals. De winst kwam van enkele grote bewegingen, vooral in jaren dat de koers hard daalde. Wie begin 2023 met 1 bitcoin begon, stond in december 2026 op ongeveer 1,3. Begin november was dat nog 0,8: de hele winst kwam van de laatste daling. Het is een signaal, geen advies.

## Wat de app niet kan

- **De richting voorspellen.** Bij meldingen had het model de kant in de test in 50 tot 55% van de gevallen goed. Daarom noemt de app beide kansen en kiest hij geen kant.
- **Een plotselinge schok zien aankomen.** De kans stijgt pas als de koers onrustig wordt.
- **Exact zijn.** Kansen boven 20% vielen in de test te hoog uit: waar het model gemiddeld 24% zei, was het in werkelijkheid 17%.

## Als er iets misgaat

- GitHub start geplande controles soms later of slaat er een over.
- Mislukt een controle, dan probeert de app het bij de volgende ronde opnieuw. Onder *Actions* zie je wat er misging.
- Geen zondagbericht gekregen? Kijk dan onder *Actions* of de planning nog aanstaat.

Koersdata: Coinbase, met Kraken als reserve. Het model is getraind op Bitstamp-koersen vanaf 2016 (github.com/ff137/bitstamp-btcusd-minute-data).
