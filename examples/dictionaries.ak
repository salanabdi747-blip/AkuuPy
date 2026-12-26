# dictionaries.ak — Dikshinaro (dictionaries)
# Ku socodsii:  python main.py run examples/dictionaries.ak

arday = {
    "magac": "Akuu",
    "da": 20,
    "dal": "Somalia",
}

# Akhrinta qiimayaasha
daabac("Magac:", arday["magac"])
daabac("Dal:", arday.get("dal"))
daabac("Telefoon (ma jiro):", arday.get("telefoon", "lama hayo"))

# Cusboonaysiin iyo ku darid key cusub
arday["da"] = 21
arday["xirfad"] = ["Python", "AkuuPy"]
daabac("Ka dib cusboonaysiin:", arday)

# Hubin xubinnimada (membership)
daabac("'magac' waa key:", "magac" gudaha arday)
daabac("'telefoon' waa key:", "telefoon" gudaha arday)

# keys(), values(), items()
daabac("Keys:", list(arday.keys()))
daabac("Values:", list(arday.values()))
ku_celi key, qiime gudaha arday.items():
    daabac(" -", key, "=", qiime)

# Tirtirid ammaan ah: pop(key, default) iyo del
la_tiray = arday.pop("xirfad", "lama helin")
daabac("Xirfad la tiray:", la_tiray != "lama helin")
daabac("pop key aan jirin:", arday.pop("telefoon", "lama helin"))
del arday["da"]
daabac("Keys hadda:", list(arday.keys()))

# Dikshinar la dhex geliyey (nested)
xogta = {"arday": {"magac": "Hodan", "da": 22}, "fasalka": "10A"}
daabac("Ardayga 2aad:", xogta["arday"]["magac"], "- fasalka", xogta["fasalka"])
