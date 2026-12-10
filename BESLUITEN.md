# Besluiten

Belangrijke keuzes in dit project, nieuwste bovenaan.

## 2026-12-10 — Nederlandse vertaling via vertaallijsten in de app
- **Besluit:** Een EN | NL-schakelaar vertaalt zowel de app-teksten als de teksten uit de brouwprogramma's. De programmabestanden blijven Engels; de app zoekt de Nederlandse tekst op in een lijst. De editor toont en bewerkt de originele Engelse brontekst. Het touchscreen volgt de taal die in de studio gekozen is.
- **Reden:** Keuze van de gebruiker. Updates van de maker blijven werken; ontbrekende vertalingen vallen terug op Engels en een test meldt ze.
- **Overwogen alternatief:** Alleen app-teksten (programmateksten zoals "Mash temperature" bleven dan Engels) of de programmabestanden zelf vertalen (botst met elke update van de maker).

## 2026-12-10 — Schermen rechts schaalbaar in plaats van een apart dashboard
- **Besluit:** De touchscreen-kopieën in de browser schalen mee met een versleepbare kolom (320 px tot 65 % van het venster) en kunnen groot geopend worden (⤢). Het touchscreen van de Brewie zelf blijft ongewijzigd.
- **Reden:** De schermen rechts waren te klein om mee te werken. Schalen houdt ze exact gelijk aan het echte touchscreen, met het minste risico.
- **Overwogen alternatief:** Een apart browser-dashboard (modernst, maar een tweede ontwerp dat kan afwijken van het echte scherm) of een inklapbare kolom met een machine-tabblad.

## 2026-12-10 — Web-UI-tests met Vitest
- **Besluit:** Unit- en componenttests voor de webinterface met Vitest 5, jsdom en Testing Library; `npm run verify` draait ze mee.
- **Reden:** Vitest hoort bij Vite (dat het project al gebruikt), is gratis en draait zonder browser-download, ook op Windows.
- **Overwogen alternatief:** End-to-end-tests met Playwright; vraagt een browser-download en is zwaarder om op je eigen pc te draaien. Wel eenmalig gebruikt om de koppelflow te controleren.

## 2026-12-10 — Waitress als productieserver, met terugval
- **Besluit:** De backend draait met Waitress als die geïnstalleerd is, anders met de Flask-ontwikkelserver plus waarschuwing (`EDITOR_SERVER`).
- **Reden:** Waitress is pure Python, werkt op Windows en zit in Buildroot (`BR2_PACKAGE_PYTHON_WAITRESS`). De terugval voorkomt dat een Brewie-image zonder Waitress niet meer start.
- **Overwogen alternatief:** Gunicorn; werkt niet op Windows. Waitress verplicht maken; breekt bestaande images.
- **Vervangt deels:** 2026-12-10 — Geen productieserver en geen web-UI-tests in deze ronde

## 2026-12-10 — Koppelen met code op het touchscreen
- **Besluit:** Browsers op het thuisnetwerk moeten eenmalig koppelen: het touchscreen toont een 6-cijferige code (2 minuten geldig), de browser krijgt daarna een token. Alleen een hash van het token wordt bewaard.
- **Reden:** Keuze van de gebruiker. Beschermt ook tegen apparaten op het eigen netwerk die een header vervalsen, zonder gedeeld wachtwoord.
- **Overwogen alternatief:** Vast wachtwoord in een configbestand (gedeeld, vaak niet gewijzigd) of alleen het touchscreen mag wijzigen (geen bewerken vanaf de pc op de echte machine).
- **Bekende beperking:** Apparaten loskoppelen kan nu alleen via de API op de Brewie zelf of doordat een browser zichzelf vergeet; een beheerscherm op het touchscreen ontbreekt nog.
- **Vervangt:** 2026-12-10 — Netwerktoegang: … nog geen wachtwoord/token (het token-gedeelte)

## 2026-12-10 — Geen productieserver en geen web-UI-tests in deze ronde
- **Vervangen door:** 2026-12-10 — Waitress als productieserver; 2026-12-10 — Web-UI-tests met Vitest
- **Besluit:** Flask-ontwikkelserver op de Brewie en ontbrekende tests voor de webinterface blijven voorlopig zoals ze zijn.
- **Reden:** Gekozen scope: eerst veiligheid, beveiliging en Windows. Een andere server op de Brewie (ReLinux/Buildroot) kan niet getest worden zonder het apparaat.
- **Overwogen alternatief:** Alles in één keer oplossen; afgewezen omdat de kans groot is dat de installatie op de Brewie breekt zonder dat dat te controleren is.

## 2026-12-10 — Python-versies exact vastzetten, npm alleen veilig bijwerken
- **Besluit:** `requirements.txt` bevat exacte, samen geteste versies; flask-cors is verwijderd. npm-pakketten bijgewerkt met `npm audit fix` zonder `--force`.
- **Reden:** Met `>=`-versies kan een nieuwe release elders de app ongemerkt breken. `--force` kan grote versiesprongen doen die de app breken.
- **Overwogen alternatief:** Versies open laten (oude situatie) of `npm audit fix --force`; beide geven onvoorspelbare updates.

## 2026-12-10 — Netwerktoegang: host-lijst en zelfde-host-check, nog geen wachtwoord/token
- **Vervangen door:** 2026-12-10 — Koppelen met code op het touchscreen (aanvulling)
- **Besluit:** De API weigert publieke DNS-namen (tegen DNS-rebinding), CORS staat alleen pagina's van dezelfde host toe, en elke wijziging (ook procedures, recepten en UI-status) vereist de eigen UI of de Brewie zelf.
- **Reden:** Dit sluit aanvallen via een kwaadaardige website af zonder dat de webinterface aangepast hoeft te worden.
- **Overwogen alternatief:** Inloggen met een token; dat beschermt ook tegen apparaten op het eigen netwerk, maar vraagt een aanpassing van de webinterface en de kiosk. Uitgesteld; risico gedocumenteerd.

## 2026-12-10 — Verwarming: temperatuurgrens in plaats van standaard waterniveaugrens
- **Besluit:** De verwarming schakelt uit en blijft geblokkeerd als een tank 105 °C (instelbaar) of meer meet. De minimale waterniveaugrens bestaat wel, maar staat standaard uit (`BREWIE_MIN_BOIL_VOLUME_L`).
- **Reden:** De B20 meet geen waterniveau in de maischketel en alleen een relatief volume in de kookketel. Een standaard niveaugrens zou elke brouwsessie blokkeren of niets betekenen. Water kan niet veel heter worden dan het kookpunt, dus een hogere meting wijst op een droge tank of een defecte sensor.
- **Overwogen alternatief:** Een niveaugrens met vaste standaardwaarde (eerste keuze van de gebruiker); niet betrouwbaar met de sensoren van de B20. Geen van beide is getest op een echte machine.

## 2026-12-10 — Eigen fork, Engelse comments en commits
- **Besluit:** Wijzigingen staan in een eigen fork van `aircable/BrewieNext`, op branch `fixes/safety-security-windows`, met Engelse code-comments en commitberichten.
- **Reden:** Het bestaande project is volledig Engelstalig; zo kan de maintainer de fixes beoordelen en overnemen. Afwijking van de vaste afspraak (Nederlands) is bewust.
- **Overwogen alternatief:** Alleen lokaal werken of Nederlandse comments; lastiger bij te werken en niet aan te bieden aan de maintainer.
