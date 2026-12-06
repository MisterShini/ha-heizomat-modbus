# Heizomat (Heizocontrol TP20) für Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Validation](https://github.com/MisterShini/ha-heizomat-modbus/actions/workflows/validate.yaml/badge.svg)](https://github.com/MisterShini/ha-heizomat-modbus/actions/workflows/validate.yaml)

**Sprache:** [English](README.md) | Deutsch
<!-- ha-marketplace:exclude-end -->

![Heizomat Icon](custom_components/heizomat_modbus/brand/icon.png)

Lokale Integration für **Heizomat Hackschnitzel- und Biomasseheizungen** mit **Heizocontrol TP20**-Steuerung. Alle Messwerte bleiben direkt im eigenen Netzwerk, ohne Cloud und ohne laufende Zusatzkosten.

Nach der Einrichtung arbeitet die Integration im reinen Lesemodus. An deiner Heizung wird nichts verstellt, solange du den Schreibschutz-Schalter nicht selbst ausschaltest.

---

## Funktionsumfang

* **Messwerte im Überblick:** Kesseltemperatur, aktuelle Leistung, Puffer-Ladezustand und einzelne Pufferfühler (1 bis 8), Heizkreise 1 bis 3, Warmwasser (Boiler), Außentemperatur, Gebläse, Einschubzeiten sowie optional Solar und Partikelabscheider.
* **Klartext-Meldungen:** Fehler-, Tür-, Bunker-, Fühler- und Gebläsemeldungen erscheinen direkt als verständlicher Text statt nur als Zahlen-Code.
* **Aufgeräumte Sensorliste:** Nicht angeschlossene Fühler (etwa unbelegte Pufferfühler oder nicht vorhandene Heizkreise) zeigen keinen falschen Dummy-Wert von `399,9 °C` und werden beim Einrichten direkt ausgeblendet.
* **Optionale Steuerung der Kesseltemperatur:** Über einen eigenen Sicherheits-Schalter kannst du bei Bedarf eine gewünschte Kesseltemperatur (`1-95 °C`) vorgeben oder mit `0 °C` wieder die Heizungs-Automatik übernehmen lassen.

---

## Unterstützte Heizungen

| Komponente | Unterstützt | Hinweis |
| :--- | :--- | :--- |
| **Steuerung** | Heizomat Heizocontrol TP20 | Offizielle Schnittstelle TP20 Modbus (`PM-88-020-00044 V02 02/2024`, Firmware `HZC-TP20-PLC-HZG-01-2A-02-01-01`). |
| **Direkter Netzwerkanschluss** | Ja (Port `502`) | Heizung direkt oder per Routing im Heimnetz (Werk-IP der TP20 ist standardmäßig `192.168.250.101`). |
| **Heizomat Gateway (IXRouter3)** | Ja (Port `2701`) | Wird bei Port `0` (Automatik) selbstständig erkannt. |
| **Home Assistant** | `2026.3.0` oder neuer | Getestet unter Home Assistant Core `2026.12`. |

> **Hinweis für getrennte Netzwerke (IoT-VLAN):** Hängt die Heizung in einem eigenen Subnetz oder VLAN, funktioniert die automatische Netzsuche nicht über Netzgrenzen hinweg. Trage dann beim Einrichten direkt die IP-Adresse der Heizung ein.

---

## Installation

### Home Assistant Marketplace (empfohlen)

1. Öffne in Home Assistant **Einstellungen > Marketplace** (auf älteren Versionen **HACS**).
2. Suche nach **Heizomat (Heizocontrol TP20)** und wähle **Herunterladen**.
3. Starte Home Assistant nach Aufforderung neu.

### Benutzerdefiniertes Repository (Fallback)

<!-- ha-marketplace:exclude-start -->
[![Repository im Home Assistant Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MisterShini&repository=ha-heizomat-modbus&category=integration)
<!-- ha-marketplace:exclude-end -->

Falls die Integration noch nicht im Standardkatalog gelistet ist:

1. Öffne **Einstellungen > Marketplace** (Menü oben rechts > **Benutzerdefinierte Repositories**).
2. Repository-URL `https://github.com/MisterShini/ha-heizomat-modbus` (Kategorie: **Integration**) hinzufügen.
3. **Heizomat (Heizocontrol TP20)** herunterladen und Home Assistant neu starten.

### Einrichtung

1. Unter **Einstellungen > Geräte & Dienste > Integration hinzufügen** nach **Heizomat (Heizocontrol TP20)** suchen. (Erkennt Home Assistant die Heizung per DHCP im selben Netz, erscheint sie direkt dort zur Bestätigung.)
2. Trage die **IP-Adresse** deiner Heizung ein und bestätige mit **Absenden**.
   * Hängt die Heizung im selben Subnetz wie Home Assistant, kannst du das Feld auch leer lassen, um automatisch danach zu suchen.
   * Port (`502` direkt oder `2701` über IXRouter3) und Geräte-ID (`1`) passen im Standardfall automatisch. Das Abfrageintervall beträgt standardmäßig `15 Sekunden` (und kann bei Bedarf über das Home-Assistant-Systemmenü bzw. `homeassistant.update_entity` gesteuert werden).

<details>
<summary>Erweiterte Einstellungen (nur für Sonderfälle)</summary>

| Feld | Standard | Bedeutung |
| :--- | :---: | :--- |
| **Netzwerk-Port** | `0` (Auto) | `0` prüft automatisch Port `502` (Direkt) und `2701` (IXRouter3-Gateway). |
| **Geräte-ID am Bus (Slave)** | `1` | Interne Bus-Adresse der Steuerung. Bei Heizomat immer `1`, außer mehrere Kessel teilen sich einen gemeinsamen Umsetzer. |

</details>

---

## Kesseltemperatur optional steuern (Sicherheit & Schalter)

Auf der Geräteseite stehen zwei Steuer-Entitäten bereit:

1. **Schalter "Zieltemperatur-Steuerung freigeben"** (Standard: **AUS**)
   * Solange dieser Schalter auf **AUS** steht, ist die Heizung schreibgeschützt. Die Eingabe für die Zieltemperatur ist dann gesperrt ("nicht verfügbar"), sodass nichts versehentlich verstellt werden kann.
   * Nach dem Einschalten auf **EIN** wird das Temperaturfeld sofort freigegeben, ohne dass die Integration neu geladen werden muss.
2. **Zahl "Wunsch-Kesseltemperatur (0 °C = Automatik)"** (`0-95 °C`)
   * **`0 °C`**: Deaktiviert die externe Vorgabe. Die Heizung regelt wieder komplett selbstständig nach ihrem internen Programm.
   * **`1-95 °C`**: Gibt eine eigene Zieltemperatur vor (begrenzt auf das in der Heizung hinterlegte Maximum).

### Verhalten bei Neustart & Vorrangregeln der Heizung
* **Nach einem Neustart oder Stromausfall:** Die TP20-Steuerung speichert extern gesetzte Zieltemperaturen nicht dauerhaft und setzt den Wert beim Neustart auf `0` (Automatik) zurück. Wenn du unter **Konfigurieren (Optionen)** den Punkt **Zieltemperatur nach Neustart der Heizung beibehalten** aktivierst, sendet Home Assistant deine letzte Wunschtemperatur automatisch neu, solange der Freigabe-Schalter eingeschaltet ist.
* **Vorrang an der Anlage:** Ein angeschlossenes externes `0-10 V`-Steuersignal sowie die Kaminkehrer-Funktion haben an der Heizung immer Vorrang und überschreiben Vorgaben aus Home Assistant.

---

## Wichtige Entitäten im Überblick

* **Kessel & Verbrennung:** Kesseltemperatur, Aktive Kessel-Solltemperatur, Kesselleistung (`%`), Betriebsart, Betriebszustand, Abgastemperatur, Rücklauftemperatur / Rücklauf (Mischer), Restsauerstoff (`% O2`), Unterdruck (`Pa`), Kesselkreispumpe (`%`), Gebläse (`Primär 1/2`, `Sekundär 1`, `Saugzug 1/2`), Einschub Laufzeit & Pause (`s`).
* **Puffer, Heizkreise & Warmwasser:** Puffer-Ladezustand (`%`), Puffer Betriebsart & Zustand (Lädt / Entlädt), Puffertemperaturen `1-8`, Außentemperatur (aktuell und Mittelwert), Heizkreis `1-3` Vorlauf, Warmwasser (Boiler).
* **Solar & Partikelabscheider (falls angeschlossen):** Solar Kollektor, Speicher, Vor- und Rücklauf; Partikelabscheider Betriebsart, Soll-/Ist-Spannung (`kV`), Strom (`mA`).
* **Diagnose & Meldungen:** Störung / Alarm (Haupt-Binärsensor mit Liste `active_messages`), Kesseltür offen, Hackschnitzelbunker leer, Brenner läuft, Puffer wird geladen sowie *Aktive Fehler*, *Aktive Störungen*, *Aktive Warnungen* und *Aktive Gebläse-Warnungen*.

---

## Praxis-Beispiele für Automationen

### 1. Push-Nachricht erst bei echtem Ausfall (über 30 Minuten)
Verhindert Meldungen beim kurzen Öffnen der Tür zum Nachlegen oder Entaschen:

```yaml
alias: "Heizomat: Alarm bei Ausfall länger als 30 Minuten"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.heizomat_storung_problem
    to: "on"
    for: "00:30:00"
  - trigger: numeric_state
    entity_id: sensor.heizomat_kesseltemperatur
    below: 50
    for: "00:30:00"
actions:
  - action: notify.mobile_app_dein_handy
    data:
      title: "Heizomat Störung (> 30 Min.)"
      message: >
        Kessel: {{ states('sensor.heizomat_kesseltemperatur') }} °C,
        Meldungen: {{ (state_attr('binary_sensor.heizomat_storung_problem', 'active_messages') or []) | join(', ') }}.
```

### 2. Hinweis wenn der Hackschnitzelbunker leer ist
```yaml
alias: "Heizomat: Bunker leer melden"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.heizomat_bunker_leer
    to: "on"
    for: "00:05:00"
actions:
  - action: notify.mobile_app_dein_handy
    data:
      title: "Heizomat: Bunker nachfüllen"
      message: "Der Hackschnitzelbunker meldet seit 5 Minuten leer."
```

---

## Fehlerbehebung & Entfernen

* **Keine Heizung bei der automatischen Suche gefunden:** Befinden sich Home Assistant und die Heizung in getrennten Netzen (VLANs), trage die IP-Adresse direkt ein und prüfe in deiner Firewall, ob Home Assistant auf TCP-Port `502` (bzw. `2701`) zugreifen darf.
* **Einzelne Fühler sind deaktiviert (z. B. Puffer 4-8 oder Heizkreis 2-3):** Nicht belegte Eingänge melden intern den Platzhalterwert `399,9 °C`. Diese werden beim Start ausgeblendet, damit keine falschen Werte in Verläufen landen. Wird ein Fühler später nachgerüstet, kannst du die Entität in Home Assistant jederzeit wieder aktivieren.
* **Integration entfernen:** Unter **Einstellungen > Geräte & Dienste > Heizomat (Heizocontrol TP20)** über das Drei-Punkte-Menü löschen. Gerät und Entitäten werden dabei komplett entfernt.

---

<details>
<summary>Technischer Anhang (Modbus-Details & Tests)</summary>

* **Protokoll:** Eingebauter `asyncio` Modbus-TCP-Client ohne externe `pymodbus`-Abhängigkeit (`FC 03` Read Holding Registers, optional `FC 06` Write Single Register auf `00041`).
* **Auto-Probing:** Nicht vorhandene Register (z. B. `00029` Rauchgasgebläse 2 oder `00034` auf kleineren Anlagen) werden über Exception `0x02` erkannt und dauerhaft übersprungen.
* **Fingerprint-Prüfung:** Beim Suchen prüft die Integration schreibgeschützt `r8-11`, `r40-41`, `r51`, `r211` und die TP20-Lücke `r18` (`EXC 0x02`), sodass fremde Modbus-Geräte (wie Wallboxen oder Wechselrichter) nicht fälschlich erkannt werden.
* **Tests & Live-Abgleich (rein lesend):**
  ```bash
  python -m unittest discover -s tests -v
  python scripts/verify_live.py --host <HEIZOMAT_IP> --port 502 --slave 1
  ```

</details>
