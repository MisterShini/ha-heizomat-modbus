# Heizomat Heizocontrol TP20 (Modbus) for Home Assistant

[![HACS Validation](https://github.com/RapsM/ha-heizomat-modbus/actions/workflows/validate.yaml/badge.svg)](https://github.com/RapsM/ha-heizomat-modbus/actions/workflows/validate.yaml)

Custom Integration (HACS / Marketplace) zur lokalen Anbindung von **Heizomat Hackschnitzel- und Biomasseheizungen** mit **Heizocontrol TP20** Steuerung über **Modbus TCP** in Home Assistant.

> Basierend auf der offiziellen Bedienungsanleitung *Heizocontrol TP20 Modbus* (`HZC-TP20-PLC-HZG-01-2A-02-01-01`, `PM-88-020-00044 · V02 · 02/2024`).

---

## Features / Funktionen

- **Zero External Dependencies:** Eingebauter `asyncio` Modbus-TCP-Client (FC `03` & optional FC `06`) ohne externe `pymodbus`-Versionskonflikte.
- **Auto-Discovery & Ein-Feld-Setup:**
  - **Passive DHCP-Erkennung** für IXRouter3 (`C0:D3:91:*` / `ixrouter*`) und Heizocontrol (`heizomat*` / `heizocontrol*`) mit automatischer Verifizierung per TP20-Modbus-Fingerprint (verhindert Fehlzuordnungen von Wallboxen/Wechselrichtern).
  - **Minimal-Setup:** IP-Adresse allein genügt – Port (`502` / `2701`), Slave-ID (`1`) und Standardwerte werden automatisch genutzt; leeres Feld startet einen **aktiven lokalen Subnetz-Scan**.
- **Read-Only by Default + Live-Schreibschutzschalter (`switch`):** Ein integrierter Konfigurationsschalter (*Schreibzugriff Kesselsolltemperatur*) ist standardmäßig **aus** (`off`) und sperrt die Sollwert-Entität (`number` für Register `00041`) bis zum expliziten Entsperren – ohne Integrations-Neustart.
- **Automatisches Register-Probing:** Optionale Register (z. B. `00029` Rauchgasgebläse 2 oder `00034` Gebläse-Warnungen RGG 2 auf kleineren Anlagen) mit Modbus-Exception `0x02` (*Illegal Data Address*) werden beim Start erkannt und sauber übersprungen.
- **Saubere Sensor-Erkennung:** Nicht angeschlossene Temperaturfühler (`399` / `3999` laut Herstellerprotokoll) liefern `unknown`/`None` statt Fantasiewerten `399,9 °C` und werden im Standard deaktiviert angelegt.
- **Hochauflösende Werte:** Verwendet automatisch die `+200`-Nachkommaregister (`211–215`, `222–224`, `252–259`, `265`) für `0,1`-Auflösung.
- **Vollständige Bitfeld-Klartextdekodierung:** Alle 12 Fehler-, Störungs-, Warn- und Gebläseregister (`0, 1, 2, 3, 4, 5, 6, 7, 31, 32, 33, 34`) werden in Klartextmeldungen übersetzt.
- **Diagnostics:** Integrierter Diagnose-Download mit geschwärztem Host, aktiven Registerblöcken, Rohwerten und dekodierten Meldungen.

---

## Unterstützte Verbindungen

| Modus | Standard-IP | Port | Hinweis |
| :--- | :--- | :---: | :--- |
| **Direkt (ohne Gateway)** | `192.168.250.101` (oder Routen/NAT im Heimnetz) | `502` | Direkter Modbus-TCP-Server der TP20 |
| **Mit Heizomat Gateway (IXRouter3)** | DHCP-IP des IXRouter3 im Heimnetz | `2701` | Port `2701` routet auf `192.168.250.101:502` |

Serverseitige Aktualisierungsrate der TP20: **2 Sekunden** (empfohlenes Abfrageintervall in HA: `10–15 s`, Minimum `2 s`).

---

## Installation über HACS (Custom Repository)

1. In Home Assistant **HACS** öffnen → Menü oben rechts → **Benutzerdefinierte Repositories**.
2. Repository-URL `https://github.com/RapsM/ha-heizomat-modbus` als Kategorie **Integration** hinzufügen.
3. **Heizomat Heizocontrol TP20 (Modbus)** herunterladen und Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Heizomat** suchen und IP-Adresse, Port (`502` oder `2701`) sowie Slave-ID (`1`) eintragen.

---

## Entitäten-Übersicht

### Sensoren (Standardmäßig aktiv für angeschlossene Komponenten)
- **Kessel:** Kesseltemperatur (`r211`), Kesselsolltemperatur (`r40`), Kesselleistung (`r10`), Betriebsart (`r8`), Betriebszustand (`r9`), Kesselkreispumpe (`r50`)
- **Verbrennung & Gebläse:** Abgastemperatur (`r212`), Rücklauftemperatur (`r213`), Rücklauftemperatur Mischer (`r214`), Restsauerstoff O₂ (`r215`), Unterdruck (`r222`), Primärgebläse 1/2 (`r16`, `r17`), Sekundärgebläse 1 (`r19`), Rauchgasgebläse 1/2 (`r21`, `r29`), Einschub Takt (`r223`), Einschub Pause (`r224`)
- **Puffer & Heizkreise:** Anzahl Pufferfühler (`r51`), Puffertemperatur 1–8 (`r252–r259`), Puffer Ladezustand (`r265`), Puffer Betriebsart (`r61`), Puffer Betriebszustand (`r63`), Heizkreis 1–3 Vorlauf (`r72–r74`), Boiler (`r78`), Außentemperatur (`r70`), Mittlere Außentemperatur (`r71`)
- **Solar & Partikelabscheider (falls vorhanden):** Solar Kollektor/Speicher/Rücklauf/Vorlauf (`r81–r84`), Partikelabscheider Betriebsart (`r100`), Soll-/Istspannung in kV (`r101`, `r102`), Iststrom in mA (`r103`)
- **Diagnose:** Status-Code (`r9`), Aktive Fehler, Aktive Störungen, Aktive Warnungen, Aktive Gebläsewarnungen

### Binary Sensoren
- `problem` (Sammelstörung aus `r0, r1, r31, r2` oder `r9 == 100`, mit Attribut `active_messages` & `active_registers`)
- `error_active`, `fault_active`, `warning_active`, `fan_warning_active`
- `door_switch` (`r2` Bit 0 – Türschalter), `bunker_empty` (`r31` Bit 10 – Bunker leer)
- `buffer_charging` (`r63 == 1`), `burner_active` (`r9` in aktiven Brennphasen)

### Optional: Schreibzugriff (`enable_write: true`)
Nur wenn in der Konfiguration aktiviert, wird zusätzlich eine `number`-Entität für Register `00041` (*Kesselsolltemperatur Modbus-Vorgabe*, `0–95 °C`) bereitgestellt:
- `1–95 °C` setzt die Modbus-Solltemperaturvorgabe.
- `0` schaltet die Modbus-Vorgabe ab.
- **Hinweis (laut TP20-Handbuch Abs. 1.9):** Der Wert in Register `00041` wird bei Neustart der TP20 nicht dauerhaft gespeichert (`0`). Externe 0–10 V-Signale und die Kaminkehrerfunktion besitzen höhere Priorität. Über die Integrationsoption *Sollwert periodisch erneut senden* (`reapply_setpoint`) kann HA eine gesetzte Vorgabe bei `r41 == 0` automatisch erneuern.

---

## Entwicklung & Tests

```bash
python -m unittest discover -s tests -v
python scripts/verify_live.py --host 192.168.20.56 --port 502 --slave 1
```
