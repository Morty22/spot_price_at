# Strom Spot AT

Home-Assistant-Integration für den **österreichischen Strom-Spotpreis** (EPEX Day-Ahead, Gebotszone AT, 15-Minuten-Raster) über die **ENTSO-E Transparency Platform**.

Aus dem Spotpreis rechnet sie den Preis, den du pro kWh wirklich zahlst:

```
Energiepreis brutto = (Spotpreis netto + Lieferanten-Aufschlag netto) × (1 + USt)
Gesamtpreis brutto  = Energiepreis brutto + Netzgebühr brutto (normal oder SNAP)
```

Dazu gibt es einen Einspeisepreis (z. B. OeMAG-Marktpreis) für das Energie-Dashboard.

## Entitäten

| Entität | Inhalt |
|---|---|
| `sensor.…_aktueller_gesamtpreis` | Gesamtpreis inkl. Netz und USt (EUR/kWh). Attribut `prices_next_24h` mit den nächsten 96 Viertelstunden |
| `sensor.…_aktueller_energiepreis_brutto` | Spot + Aufschlag inkl. USt, ohne Netz |
| `sensor.…_aktueller_spotpreis_netto` | reiner Börsenpreis |
| `sensor.…_aktuelle_netzgebuhr_brutto` | Netzgebühr, berücksichtigt SNAP |
| `sensor.…_gunstigste_nachste_stunde` | günstigster 1-h-Block ab jetzt (Attribute `best_block_start/end`) |
| `sensor.…_heute/morgen_gunstigster/teuerster_gesamtpreis` | Tages-Minimum/-Maximum |
| `binary_sensor.…_snap_aktiv` | SNAP-Netztarif gerade aktiv |
| `number.…_oemag_marktpreis` | Einspeisepreis in ct/kWh, monatlich von Hand setzen |
| `sensor.…_aktueller_einspeisepreis` | derselbe Wert in EUR/kWh – als Einspeisepreis im Energie-Dashboard verwenden |

Die Preisliste `prices_next_24h` wird nicht in die Recorder-Datenbank geschrieben, steht aber in Templates und Karten (z. B. apexcharts-card) zur Verfügung.

## Installation

**Marketplace (HA 2026.11+):** Einstellungen → Marketplace → *Aus Link hinzufügen* → `https://github.com/Morty22/spot_price_at`

**HACS:** HACS → ⋮ → Benutzerdefinierte Repositories → URL `https://github.com/Morty22/spot_price_at`, Typ *Integration*

Danach Home Assistant neu starten und unter *Einstellungen → Geräte & Dienste → Integration hinzufügen → Strom Spot AT* einrichten.

Einen kostenlosen ENTSO-E-Token bekommst du nach Registrierung auf [transparency.entsoe.eu](https://transparency.entsoe.eu/) (E-Mail an transparency@entsoe.eu mit Betreff „Restful API access“).

## Einstellungen

Alle Preise in **ct/kWh**. Änderbar jederzeit unter *Strom Spot AT → Konfigurieren* (z. B. Lieferantenwechsel oder neue Netzentgelte zum 1. Jänner).

| Feld | Beispiel (Energie Steiermark SteirerStrom Spot, Energienetze Steiermark) |
|---|---|
| Lieferanten-Aufschlag netto | 1,2 |
| Netzgebühr normal brutto | 9,976 |
| Netzgebühr SNAP brutto | 8,216 |
| Umsatzsteuer | 20 % |
| SNAP-Zeitraum | 01.04.–30.09., 10–16 Uhr |

Fixe Monatsbeträge (Grundpauschale, Messentgelt, Leistungspauschale) sind nicht Teil der Integration, weil das Energie-Dashboard nur Preise pro kWh verrechnet.

## Upgrade von 0.3.x

Bestehende Einrichtungen werden automatisch übernommen: Entitäts-IDs bleiben gleich, die alten Werte in EUR/kWh werden in ct/kWh umgerechnet. Neu ab 1.0.0: funktionierender Optionsdialog, Einspeisepreis, Aktualisierung exakt zur Viertelstunde, Lücken in ENTSO-E-Daten werden korrekt aufgefüllt, Preisliste nur noch an einem Sensor.

## Lizenz

MIT
