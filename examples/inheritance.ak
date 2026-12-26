# Dhaxal (inheritance) iyo super() ee AkuuPy 0.3

fasal Xayawaan:
    nooc = "xayawaan"

    shaqo __init__(self, magac):
        self.magac = magac

    shaqo hadal(self):
        soo_celi f"{self.magac} waa {self.nooc}"

fasal Bisad(Xayawaan):
    nooc = "bisad"

    shaqo __init__(self, magac, cod):
        super().__init__(magac)
        self.cod = cod

    shaqo hadal(self):
        soo_celi super().hadal() + f" - cod: {self.cod}"

fasal Ey(Xayawaan):
    nooc = "ey"

    shaqo hadal(self):
        soo_celi f"{self.magac} waa {self.nooc} daacad ah"

x = Xayawaan("Xayawaan")
b = Bisad("Mimi", "miyaw")
e = Ey("Laacib")
daabac(x.hadal())
daabac(b.hadal())
daabac(e.hadal())
daabac("Bisad nooc:", Bisad.nooc, "| Xayawaan nooc:", Xayawaan.nooc)
daabac("b.magac:", b.magac)
