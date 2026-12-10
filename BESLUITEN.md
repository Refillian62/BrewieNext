# Besluiten

Belangrijke keuzes in dit project, nieuwste bovenaan.

## 2026-12-10 — Geen productieserver en geen web-UI-tests in deze ronde
- **Besluit:** Flask-ontwikkelserver op de Brewie en ontbrekende tests voor de webinterface blijven voorlopig zoals ze zijn.
- **Reden:** Gekozen scope: eerst veiligheid, beveiliging en Windows. Een andere server op de Brewie (ReLinux/Buildroot) kan niet getest worden zonder het apparaat.
- **Overwogen alternatief:** Alles in één keer oplossen; afgewezen omdat de kans groot is dat de installatie op de Brewie breekt zonder dat dat te controleren is.

## 2026-12-10 — Python-versies exact vastzetten, npm alleen veilig bijwerken
- **Besluit:** `requirements.txt` bevat exacte, samen geteste versies; flask-cors is verwijderd. npm-pakketten bijgewerkt met `npm audit fix` zonder `--force`.
- **Reden:** Met `>=`-versies kan een nieuwe release elders de app ongemerkt breken. `--force` kan grote versiesprongen doen die de app breken.
- **Overwogen alternatief:** Versies open laten (oude situatie) of `npm audit fix --force`; beide geven onvoorspelbare updates.

## 2026-12-10 — Netwerktoegang: host-lijst en zelfde-host-check, nog geen wachtwoord/token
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
