# Maareynta khaladaadka (exception handling) ee AkuuPy 0.3

shaqo qaybi(a, b):
    haddii b == 0:
        tuur_qalad ZeroDivisionError("eber laguma qaybin karo")
    soo_celi a / b

shaqo hubi_tirada(qoraal):
    soo_celi int(qoraal)

isku_day:
    daabac("Qaybinta:", qaybi(10, 2))
    daabac("Qaybinta:", qaybi(10, 0))
haddii_qalad_dhaco ZeroDivisionError as e:
    daabac("Qabtay ZeroDivisionError:", e)
ugu_dambayn:
    daabac("ugu_dambayn 1 wuu shaqeeyay")

isku_day:
    daabac(hubi_tirada("42"))
    daabac(hubi_tirada("abc"))
haddii_qalad_dhaco ValueError as e:
    daabac("Qabtay ValueError")
haddii_qalad_dhaco Exception as e:
    daabac("Qabtay Exception kale")
ugu_dambayn:
    daabac("ugu_dambayn 2 wuu shaqeeyay")

isku_day:
    liiska = [1, 2, 3]
    daabac(liiska[9])
haddii_qalad_dhaco (IndexError, KeyError) as e:
    daabac("Qabtay IndexError ama KeyError")
ugu_dambayn:
    daabac("ugu_dambayn 3 wuu shaqeeyay")

shaqo celi_khalad():
    isku_day:
        tuur_qalad ValueError("khalad gudaha ah")
    haddii_qalad_dhaco ValueError:
        daabac("Gudaha: waa la qabtay")
        tuur_qalad
    ugu_dambayn:
        daabac("Gudaha: ugu_dambayn")

isku_day:
    celi_khalad()
haddii_qalad_dhaco ValueError as e:
    daabac("Dibadda: waa la qabtay:", e)

daabac("Barnaamijku wuu dhammaaday")
