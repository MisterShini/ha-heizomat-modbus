# Heizomat Heizung (Heizocontrol TP20) für Home Assistant

[![Validation](https://github.com/RapsM/ha-heizomat-modbus/actions/workflows/validate.yaml/badge.svg)](https://github.com/RapsM/ha-heizomat-modbus/actions/workflows/validate.yaml)

Verbinde deine **Heizomat Hackschnitzel- oder Biomasseheizung** mit **Heizocontrol TP20**-Steuerung direkt und **zu 100 % lokal** mit Home Assistant — ganz ohne Cloud, ohne Zusatzhardware und ohne dass du wissen musst, was „Modbus“ ist.

> **Sicher ab Werk:** Nach der Einrichtung arbeitet die Integration im **reinen Lesemodus**. Es werden keinerlei Einstellungen an deiner Heizung verändert, bis du die optionale Zieltemperatur-Steuerung bewusst selbst entsperrst.

---

## Was kann diese Integration?

* **Alles auf einen Blick:** Kesseltemperatur, aktuelle Leistung, Puffer-Ladezustand & einzelne Pufferfühler (1–8), Heizkreise 1–3, Warmwasser-Boiler, Außentemperatur, Saugzug-/Luftgebläse, Einschubzeiten sowie optional Solar & Partikelabscheider.
* **Klartext-Störungsmeldungen statt Kryptischer Codes:** Alle Fehler-, Tür-, Bunker-, Fühler- und Gebläsemeldungen werden automatisch in verständlichen deutschen Klartext übersetzt (z. B. *„Kesseltür offen“*, *„Hackschnitzelbunker leer“*).
* **Saubere Sensorliste:** Nicht angeschlossene Fühler (z. B. fehlende Heizkreise oder unbelegte Pufferfühler) zeigen keinen Fantasiewert (`399,9 °C`), sondern werden direkt beim Einrichten automatisch ausgeblendet.
* **Optional Zieltemperatur anpassen:** Mit einem eingebauten Sicherheits-Schalter kannst du bei Bedarf die gewünschte Kesseltemperatur (`1–95 °C`) über Home Assistant vorgeben oder mit `0 °C` wieder der Heizungs-Automatik überlassen.

---

## Unterstützte Heizungen & Voraussetzungen

| Komponente | Unterstützt | Hinweis |
| :--- | :--- | :--- |
| **Steuerung** | **Heizomat Heizocontrol TP20** | Basis: offizielle Schnittstelle *TP20 Modbus* (`PM-88-020-00044 · V02 · 02/2024`, Firmware `HZC-TP20-PLC-HZG-01-2A-02-01-01`). |
| **Direkter Netzwerkanschluss** | Ja (Port `502`) | Heizung hängt direkt oder per Routing im Heimnetz (Standard-Werk-IP der TP20 ist `192.168.250.101`). |
| **Heizomat Gateway (IXRouter3)** | Ja (Port `2701`) | Wird automatisch erkannt, wenn das Feld **Netzwerk-Port** auf `0` bleibt. |
| **Home Assistant** | `2024.12.0` oder neuer | Getestet mit Home Assistant Core `2026.11`. |

> **Wichtig bei getrennten Heimnetzen (IoT-VLAN):** Wenn deine Heizung in einem eigenen Gäste-/IoT-Netz hängt, funktioniert die automatische Netzwerksuche technisch bedingt nicht über Netzgrenzen hinweg. In diesem Fall trägst du einfach direkt die IP-Adresse der Heizung ein — alles andere wird trotzdem automatisch erkannt.

---

## Installation (HACS / Marketplace)

1. Öffne in Home Assistant **HACS** → Menü oben rechts (`⋮`) → **Benutzerdefinierte Repositories**.
2. Füge die URL `https://github.com/RapsM/ha-heizomat-modbus` als Kategorie **Integration** hinzu.
3. Lade **Heizomat Heizung (Heizocontrol TP20)** herunter und starte Home Assistant einmal neu.

### Einrichtung Schritt für Schritt (in 1 Minute)

1. Gehe zu **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **Heizomat Heizung**. *(Wird die Heizung per DHCP im selben Netz entdeckt, erscheint sie dort oft schon automatisch zur 1-Klick-Bestätigung.)*
2. Trage im Standardfall **nur die IP-Adresse deiner Heizung** ein (z. B. aus deiner FRITZ!Box oder am Touch-Display unter *Netzwerk*).
   * *Tipp:* Wenn die Heizung im selben Netzwerk wie Home Assistant hängt, kannst du das Feld auch **leer lassen** — Home Assistant durchsucht das Netz dann selbstständig.
3. Klicke auf **Absenden** — fertig! Port (`502` direkt oder `2701` über IXRouter3), interne Bus-Adresse (`1`) und Abfrageintervall (`15 Sekunden`) werden automatisch passend gewählt.

<details>
<summary>Was bedeuten die „Erweiterten Einstellungen“? (Nur bei Sonderfällen nötig)</summary>

| Feld | Standard | Verständliche Bedeutung |
| :--- | :---: | :--- |
| **Anzeigename** | `Heizomat` | Frei wählbarer Gerätename (praktisch, wenn du zwei Kessel besitzt). |
| **Netzwerk-Port** | `0` (Auto) | `0` prüft automatisch Port `502` (Direkt) und `2701` (IXRouter3-Gateway). |
| **Geräte-ID am Bus (Slave)** | `1` | Interne Adressnummer der Kesselsteuerung. Bei Heizomat immer `1` (muss nur geändert werden, wenn mehrere Geräte am selben Umsetzer hängen). |
| **Aktualisierung (Sekunden)** | `15` | Wie oft Home Assistant frische Werte abholt (die Heizung erneuert ihre Werte intern alle 2 Sekunden). |

</details>

---

## Kesseltemperatur optional steuern (Schalter & Sicherheit)

Auf der Geräteseite deiner Heizung findest du zwei Steuer-Entitäten:

1. **`switch` – „Zieltemperatur-Steuerung freigeben“** *(ab Werk **AUS**)*
   * Solange dieser Schalter **AUS** ist, ist die Heizung komplett schreibgeschützt (`Wunsch-Kesseltemperatur` ist gesperrt/`nicht verfügbar`). Ein versehentliches Verstellen im Dashboard oder durch Sprachbefehle ist unmöglich.
   * Erst wenn du diesen Schalter **EIN**schaltest, wird die Solltemperatur-Vorgabe freigegeben — ganz ohne Neustart der Integration.
2. **`number` – „Wunsch-Kesseltemperatur (0 °C = Automatik)“** (`0–95 °C`)
   * **`0 °C`**: Schaltet die externe Vorgabe über das Netzwerk ab — deine Heizung regelt wieder komplett nach ihrem normalen Zeit-/Heizprogramm.
   * **`1–95 °C`**: Gibt der Heizung eine eigene Zieltemperatur vor (begrenzt durch die an der Steuerung eingestellte Maximaltemperatur).

### Gut zu wissen: Prioritäten & Neustart-Verhalten
* **Was nach einem Stromausfall / Neustart der Heizung passiert:** Aus Sicherheitsgründen speichert die TP20-Steuerung eine per Netzwerk gesetzte Wunsch-Temperatur nicht dauerhaft und fällt nach einem Neustart auf `0` (Automatik) zurück. Wenn du möchtest, dass Home Assistant deinen Wunschwert danach automatisch wiederherstellt, setze unter **Konfigurieren (Optionen)** den Haken **„Eigene Zieltemperatur nach Heizungs-Neustart beibehalten“**.
* **Was an der Heizung selbst immer Vorrang hat:** Ein angeschlossenes **externes 0–10 V-Signal** sowie die **Kaminkehrer-Funktion** überschreiben die Netzwerkvorgabe jederzeit.

---

## Übersicht der wichtigsten Entitäten

### Sensoren & Zustände
* **Kessel & Verbrennung:** Kesseltemperatur, Aktive Kessel-Solltemperatur, Kesselleistung (`%`), Betriebsart, Betriebszustand, Abgastemperatur, Rücklauftemperatur / Rücklauf (Mischer), Restsauerstoff (`% O₂`), Unterdruck (`Pa`), Kesselkreispumpe (`%`), Gebläse (`Primär 1/2`, `Sekundär 1`, `Saugzug 1/2`), Einschub Laufzeit & Pause (`s`).
* **Puffer, Heizkreise & Warmwasser:** Puffer-Ladezustand (`%`), Puffer-Betriebsart & Zustand (*Lädt* / *Entlädt*), Puffertemperaturen `1–8` (nur angeschlossene Fühler standardmäßig aktiv), Außentemperatur (aktuell & Ø), Heizkreis `1–3` Vorlauf, Warmwasser (Boiler).
* **Solar & Partikelabscheider (automatisch aktiv, falls verbaut):** Solar Kollektor, Speicher, Vor-/Rücklauf; Partikelabscheider Betriebsart, Soll-/Ist-Spannung (`kV`), Strom (`mA`).
* **Diagnose & Meldungen:** *Aktive Fehler*, *Aktive Störungen*, *Aktive Warnungen*, *Aktive Gebläse-Warnungen* sowie *Anzahl Pufferfühler* und *Betriebszustand Code*.

### Binärsensoren (Ja/Nein)
* **Störung / Alarm** *(Hauptalarm mit Klartext-Attribut `active_messages`)*, **Kesseltür offen**, **Hackschnitzelbunker leer**, **Brenner läuft**, **Puffer wird geladen**, plus getrennte Diagnose-Sensoren für Fehler, Tür-/Zugstörungen, Warnungen und Gebläsewarnungen.

---

## Praxis-Beispiele für Automationen

### 1. Push-Warnung nur bei echtem Heizungsausfall (> 30 Minuten)
Vermeidet Fehlalarme beim kurzen Nachlegen oder Entaschen (wenn die Kesseltür nur kurz geöffnet wird):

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

### 2. Hinweis „Hackschnitzelbunker leer“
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

## Fehlerbehebung & Bekannte Grenzen

* **„Keine Heizomat Heizung bei der Suche gefunden“:** Stehen Home Assistant und die Heizung in verschiedenen Netzen/VLANs? Trage dann direkt die IP-Adresse der Heizung ein (bei Firewall-Regeln muss Home Assistant auf TCP-Port `502` bzw. `2701` zugreifen dürfen).
* **Einige Sensoren (z. B. Puffer 4–8, Heizkreis 2–3, Solar) sind deaktiviert:** Das ist normal. Die TP20 meldet nicht angeschlossene Temperaturfühler mit dem internen Dummy-Wert `399,9 °C`. Diese Integration erkennt das automatisch, zeigt keine falschen `399,9 °C` an und legt ungenutzte Fühler deaktiviert ab. Sobald du später einen Fühler nachrüstest, kannst du ihn in Home Assistant unter *Entitäten* jederzeit aktivieren.
* **Integration entfernen:** Unter *Einstellungen → Geräte & Dienste → Heizomat Heizung → ⋮ → Löschen* entfernen. Alle zugehörigen Entitäten und das Gerät werden sauber entfernt.

---

<details>
<summary>Technischer Anhang (für Entwickler & Modbus-Details)</summary>

* **Protokoll:** Pure-`asyncio` Modbus-TCP-Client ohne externe `pymodbus`-Abhängigkeit (`FC 03` Read Holding Registers, optional `FC 06` Write Single Register auf `00041`).
* **Auto-Probing:** Optionale Register ohne Hardware-Bestückung (z. B. `00029` Rauchgasgebläse 2 oder `00034` auf kleineren Anlagen) werden beim ersten Poll über Modbus Exception `0x02` erkannt und anschließend sauber übersprungen.
* **TP20-Fingerprint:** Bei der Auto-Suche prüft die Integration schreibgeschützt `r8–11`, `r40–41`, `r51`, `r211` sowie die typische Registerlücke `r18` (`EXC 0x02`), um andere Modbus-Geräte (z. B. Wallboxen oder Wechselrichter) sicher auszuschließen.
* **Tests & Live-Diagnose (100 % rein lesend):**
  ```bash
  python -m unittest discover -s tests -v
  python scripts/verify_live.py --host 192.168.20.56 --port 502 --slave 1
  ```

</details>
