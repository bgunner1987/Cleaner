# Speicher-Ruhe

Kleine Home-Assistant-Integration gegen kurzes, regelmäßiges Stocken. Sie sorgt dafür, dass Pythons große
Speicherbereinigung nicht mehr ganz Home Assistant anhält.

## Warum

Gemessen am 24.12.2026 mit der Hänger-Sonde, eine Stunde lang direkt in Home Assistant (Python 3.14):

- Etwa alle 10 bis 15 Minuten stand Home Assistant 1,6 bis 1,75 Sekunden still.
- Alle vier Hänger über 1 Sekunde fielen genau auf eine große Speicherbereinigung von Python (Generation 2).
  Insgesamt lief sie fünfmal in der Stunde, zusammen 8,4 Sekunden.
- Keine Integration war schuld. Bei jedem Lauf geht Python alle Objekte im Speicher durch: die Zustände aller
  Entitäten, die Register und die geladenen Integrationen. Bei sehr vielen Entitäten dauert das entsprechend lange.

## Was sie macht

1. **10 Minuten nach dem Start** räumt sie einmal ganz auf und friert dann alles ein, was Home Assistant bis dahin
   angelegt hat (`gc.collect()`, dann `gc.freeze()`). Die Speicherbereinigung geht diese Objekte danach nicht mehr
   durch, sondern nur noch das, was später dazukommt.
2. **Jede Nacht um 3:30 Uhr** taut sie einmal auf, räumt auf und friert neu ein. So bleibt auch unter den alten
   Objekten kein Müll liegen, zum Beispiel nach dem Neuladen einer Integration. Dabei stockt Home Assistant einmal
   so lange wie vorher.
3. **Sensor** `sensor.speicher_ruhe_langste_pause`: die längste große Speicherbereinigung der letzten Stunde, in
   Sekunden. In der Verlaufsansicht sieht man direkt, ob es etwas bringt.

Die Attribute des Sensors:

| Attribut | Bedeutung |
|---|---|
| `laeufe_letzte_stunde` | Anzahl der großen Speicherbereinigungen in der letzten Stunde |
| `eingefrorene_objekte` | Anzahl der eingefrorenen Objekte |
| `eingefroren_um` | Zeitpunkt des letzten Einfrierens |
| `aufraeumen_dauerte_s` | Dauer des letzten Aufräumens vor dem Einfrieren |

## Ausschalten und entfernen

- **Ausschalten, ohne Neustart:** Einstellungen → Geräte & Dienste → Speicher-Ruhe → ⋮ → Deaktivieren. Dabei wird
  sofort alles aufgetaut, und Home Assistant verhält sich wieder wie vorher.
- **Ganz entfernen:** den Eintrag löschen und den Ordner `custom_components/speicher_ruhe` löschen, danach neu
  starten.

## Was es kostet

Unter den eingefrorenen Objekten wird bis zur nächsten Nacht kein Müll gesucht. Werden tagsüber alte Objekte frei, die
sich gegenseitig festhalten, bleibt ihr Speicher bis 3:30 Uhr belegt. Das passiert vor allem beim Neuladen von
Integrationen und ist meist wenig. Freigaben ohne solche Ringe laufen wie immer sofort.

## Installation

- Über HACS als benutzerdefiniertes Repository `https://github.com/bgunner1987/Cleaner` (Typ Integration).
  Danach neu starten und unter Geräte & Dienste „Speicher-Ruhe“ hinzufügen.
- Oder den Ordner `custom_components/speicher_ruhe` nach `/config/custom_components/` kopieren.

## Tests

```
python3 -m pytest tests -q
```

Die Tests laufen ohne Home Assistant, mit kleinen Platzhaltern in `tests/stubs`. Sie prüfen:

- Einfrieren nach dem Start und nächtliches Auffrischen.
- Dass beim Beenden alles wieder aufgetaut wird.
- Dass eine große Speicherbereinigung nach dem Einfrieren nur noch einen Bruchteil so lange dauert.
