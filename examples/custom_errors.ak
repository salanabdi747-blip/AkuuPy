# Khaladaad gaar ah oo ka dhaxla Exception

fasal KhaladLacag(Exception):
    shaqo __init__(self, fariin, lacagta):
        super().__init__(fariin)
        self.lacagta = lacagta

fasal KhaladLacagYar(KhaladLacag):
    shaqo __init__(self, lacagta):
        super().__init__("lacagta aad rabto waa yar tahay", lacagta)

shaqo bixi(lacagta_la_hayo, lacagta):
    haddii lacagta > lacagta_la_hayo:
        haddii lacagta - lacagta_la_hayo < 10:
            tuur_qalad KhaladLacagYar(lacagta)
        tuur_qalad KhaladLacag("lacag ku filan ma jirto", lacagta)
    soo_celi lacagta_la_hayo - lacagta

isku_day:
    daabac("Haraaga:", bixi(100, 30))
    daabac("Haraaga:", bixi(20, 28))
haddii_qalad_dhaco KhaladLacagYar as e:
    daabac("Yar:", e, "| lacagta:", e.lacagta)
haddii_qalad_dhaco KhaladLacag as e:
    daabac("KhaladLacag:", e, "| lacagta:", e.lacagta)

isku_day:
    daabac("Haraaga:", bixi(20, 100))
haddii_qalad_dhaco KhaladLacag as e:
    daabac("Waa la qabtay KhaladLacag:", e, "| lacagta:", e.lacagta)
haddii_qalad_dhaco Exception:
    daabac("Ma dhicin")

daabac("Dhamaad")
