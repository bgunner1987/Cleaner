# Speicher-Ruhe

Kleine Home-Assistant-Integration gegen kurzes, regelmäßiges Stocken. Sie sorgt dafür, dass Pythons große
Speicherbereinigung nicht mehr ganz Home Assistant anhält.

Home Assistant ist in [Python](https://www.python.org/) geschrieben. Python räumt seinen Speicher selbst auf, mit der
[Garbage Collection](https://docs.python.org/3.14/library/gc.html). Die Integration arbeitet nur mit diesem eingebauten
Werkzeug. Sie verbindet sich mit keinem Gerät und keinem Dienst und braucht keine zusätzlichen Pakete.

## Warum

Gemessen am 24.12.2026 mit der Hänger-Sonde, eine Stunde lang direkt in Home Assistant (Python 3.14):

- Etwa alle 10 bis 15 Minuten stand Home Assistant 1,6 bis 1,75 Sekunden still.
- Alle vier Hänger über 1 Sekunde fielen genau auf eine große Speicherbereinigung von Python (Generation 2).
  Insgesamt lief sie fünfmal in der Stunde, zusammen 8,4 Sekunden.
- Keine Integration war schuld. Bei jedem Lauf geht Python alle Objekte im Speicher durch: die Zustände aller
  Entitäten, die Register und die geladenen Integrationen. Bei sehr vielen Entitäten dauert das entsprechend lange.

## Wofür das gut ist

- **Weniger Stocken zwischendurch:** Lichter, Taster und Automationen warten nicht mehr sekundenlang, wenn Python gerade
  aufräumt. Das merkt man vor allem bei sehr vielen Entitäten.
- **Ursache eingrenzen:** Steht Home Assistant immer wieder kurz still, zeigt der Sensor, ob die Speicherbereinigung
  dahintersteckt. Bleibt er klein, liegt es an etwas anderem.

## Was sie macht

1. **10 Minuten nach dem Start** räumt sie einmal ganz auf und friert dann alles ein, was Home Assistant bis dahin
   angelegt hat (`gc.collect()`, dann `gc.freeze()`). Die Speicherbereinigung geht diese Objekte danach nicht mehr
   durch, sondern nur noch das, was später dazukommt. Wird die Integration im laufenden Betrieb hinzugefügt oder neu
   geladen, zählen die 10 Minuten ab da.
2. **Jede Nacht um 3:30 Uhr** taut sie einmal auf, räumt auf und friert neu ein. So bleibt auch unter den alten
   Objekten kein Müll liegen, zum Beispiel nach dem Neuladen einer Integration. Dabei stockt Home Assistant einmal
   so lange wie vorher.
3. **Sensor „Längste Pause“** (`sensor.speicher_ruhe_langste_pause`): die längste große Speicherbereinigung der letzten
   Stunde, in Sekunden. In der Verlaufsansicht sieht man direkt, ob es etwas bringt. Er gehört zum Gerät
   „Speicher-Ruhe“ und steht dort unter Diagnose.

Die Einstellungen von Pythons Speicherbereinigung (Schwellen, an/aus) ändert sie nicht.

Die Attribute des Sensors:

| Attribut | Bedeutung |
|---|---|
| `laeufe_letzte_stunde` | Anzahl der großen Speicherbereinigungen in der letzten Stunde |
| `eingefrorene_objekte` | Anzahl der eingefrorenen Objekte |
| `eingefroren_um` | Zeitpunkt des letzten Einfrierens |
| `aufraeumen_dauerte_s` | Dauer des letzten Aufräumens vor dem Einfrieren |

Läuft Home Assistant bei der ersten Einrichtung nicht auf Deutsch, heißt der Sensor „Longest pause“ und bekommt eine
passende `entity_id`. Vorhandene Sensoren behalten ihre `entity_id`.

## Wie oft die Werte neu sind

Python meldet der Integration jede große Speicherbereinigung selbst. Der Sensor liest das einmal pro Minute aus und
zusätzlich sofort nach jedem Einfrieren. Die gemerkten Läufe gelten bis zum nächsten Neustart oder Neuladen.

<!-- ha-marketplace:exclude-start -->
## Installation

Nötig ist Home Assistant 2026.12 oder neuer.

- Über den Marketplace: **Einstellungen → Marketplace** öffnen und das Repository
  `https://github.com/bgunner1987/Cleaner` über seinen Link hinzufügen („Add from link“). Danach neu starten.
- Oder den Ordner `custom_components/speicher_ruhe` nach `/config/custom_components/` kopieren und neu starten.
<!-- ha-marketplace:exclude-end -->

## Einrichten

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen** öffnen.
2. „Speicher-Ruhe“ suchen und bestätigen.

Es gibt nichts einzugeben und keine Optionen. Die Integration lässt sich nur einmal hinzufügen. Eigene Aktionen,
Auslöser und Bedingungen bringt sie nicht mit.

## Beispiel: Nachricht bei langer Pause

Meldet sich, wenn tagsüber trotz Einfrieren eine große Speicherbereinigung länger als eine Sekunde gedauert hat. Die
Zeit nach 3:30 Uhr ist ausgenommen, weil der nächtliche Lauf eine Stunde lang im Sensor steht.

```yaml
alias: Speicher-Ruhe meldet lange Pause
triggers:
  - trigger: numeric_state
    entity_id: sensor.speicher_ruhe_langste_pause
    above: 1
conditions:
  - condition: time
    after: "05:00:00"
    before: "03:29:00"
actions:
  - action: persistent_notification.create
    data:
      title: Speicher-Ruhe
      message: >-
        Home Assistant stand {{ states('sensor.speicher_ruhe_langste_pause') }} Sekunden still.
```

Nach einem Neustart kommt die Nachricht meist einmal, weil in den ersten 10 Minuten noch nichts eingefroren ist.

## Was es kostet und was nicht geht

- Unter den eingefrorenen Objekten wird bis zur nächsten Nacht kein Müll gesucht. Werden tagsüber alte Objekte frei, die
  sich gegenseitig festhalten, bleibt ihr Speicher bis 3:30 Uhr belegt. Das passiert vor allem beim Neuladen von
  Integrationen und ist meist wenig. Freigaben ohne solche Ringe laufen wie immer sofort.
- Zwei Pausen bleiben: beim ersten Einfrieren 10 Minuten nach dem Start und nachts um 3:30 Uhr. Dabei muss Python
  einmal alles durchgehen. In einen eigenen Thread verlegen hilft nicht, weil Python währenddessen alle Threads anhält.
- Was nach dem Einfrieren dazukommt, wird weiter durchgegangen. Je mehr das bis zur Nacht wird, desto länger dauern die
  Läufe. Es kann auch öfter große Läufe geben als vorher, dafür sind sie kurz.
- Gegen Stocken mit anderer Ursache hilft die Integration nicht, etwa eine langsame Datenbank oder eine Integration, die
  Home Assistant blockiert.
- Die Uhrzeit und die Wartezeit sind fest eingebaut.

## Wenn etwas nicht stimmt

**Der Sensor zeigt nach dem Start oder nach 3:30 Uhr eine lange Pause.**
Das ist das Aufräumen vor dem Einfrieren. Nach einer Stunde fällt es aus dem Wert heraus.

**`eingefrorene_objekte` ist 0 und `eingefroren_um` leer.**
Seit dem Start sind noch keine 10 Minuten vergangen. Bleibt es dabei, die Integration neu laden und weitere 10 Minuten
warten.

**Home Assistant stockt weiter, aber der Sensor bleibt klein.**
Dann ist es nicht die Speicherbereinigung. Im Protokoll nach anderen Hinweisen suchen.

**Der Speicherverbrauch wächst tagsüber.**
Die Integration neu laden: Dabei wird alles aufgetaut, und Python kann wieder überall aufräumen. Eingefroren wird
10 Minuten später neu.

Für eine Fehlermeldung hilft die Diagnose: **Einstellungen → Geräte & Dienste → Speicher-Ruhe → ⋮ → Diagnose
herunterladen**. Darin stehen nur die Python-Version und Zahlen zur Speicherbereinigung, nichts Persönliches.

## Ausschalten und entfernen

- **Ausschalten, ohne Neustart:** Einstellungen → Geräte & Dienste → Speicher-Ruhe → ⋮ → Deaktivieren. Dabei wird
  sofort alles aufgetaut, und Home Assistant verhält sich wieder wie vorher.
- **Ganz entfernen:** den Eintrag löschen, dann die Integration im Marketplace entfernen oder den Ordner
  `custom_components/speicher_ruhe` löschen, danach neu starten. Sonst bleibt nichts zurück.

## Tests

```
python3 -m pip install -r requirements_test.txt
python3 -m pytest -q
```

Die Tests laufen mit echtem Home Assistant und der echten Speicherbereinigung von Python. Sie prüfen unter anderem:

- Einfrieren nach dem Start und nächtliches Auffrischen.
- Dass beim Beenden alles wieder aufgetaut wird.
- Dass eine große Speicherbereinigung nach dem Einfrieren nur noch einen Bruchteil so lange dauert.
- Dass eine Speicherbereinigung mitten im Auslesen Home Assistant nicht anhält.
