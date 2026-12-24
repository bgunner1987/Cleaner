GEPLANT = []
def async_call_later(hass, sek, cb): GEPLANT.append(("spaeter", sek, cb)); return lambda: None
def async_track_time_change(hass, cb, hour=None, minute=None, second=None): GEPLANT.append(("uhr", (hour, minute), cb)); return lambda: None
