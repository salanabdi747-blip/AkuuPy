# Fasalada iyo walxaha (classes and objects) ee AkuuPy 0.3

fasal Bangi:
    bangiyada = 0

    shaqo __init__(self, milkiile, lacag):
        self.milkiile = milkiile
        self.lacag = lacag
        Bangi.bangiyada += 1

    shaqo sheeg(self):
        soo_celi f"{self.milkiile}: ${self.lacag}"

    shaqo dhigo(self, qadar):
        self.lacag += qadar
        soo_celi self.lacag

    shaqo qaado(self, qadar):
        haddii qadar > self.lacag:
            tuur_qalad ValueError("lacag ku filan ma jirto")
        self.lacag -= qadar
        soo_celi self.lacag

b1 = Bangi("Amina", 100)
b2 = Bangi("Hodan", 50)
daabac(b1.sheeg())
daabac(b2.sheeg())
daabac("Bangi dhigo:", b1.dhigo(25))
daabac("Bangi qaado:", b1.qaado(40))
daabac("Tirada bangiyada:", Bangi.bangiyada)
daabac("Milkiilaha b1:", b1.milkiile)

isku_day:
    b2.qaado(500)
haddii_qalad_dhaco ValueError as e:
    daabac("Khalad:", e)
