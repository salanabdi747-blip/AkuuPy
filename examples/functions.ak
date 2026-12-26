# functions.ak — Shaqooyin (functions)
# Ku socodsii:  python main.py run examples/functions.ak

# Doodo badan (multiple parameters) iyo soo_celi (return)
shaqo isku_dar(a, b):
    soo_celi a + b

natiijo = isku_dar(10, 20)
daabac("10 + 20 =", natiijo)

# Doodo caadi ah (default arguments)
shaqo salaan(magac, erey = "Salaan"):
    soo_celi erey + ", " + magac + "!"

daabac(salaan("Akuu"))
daabac(salaan("Hodan", "Waad ku mahadsan tahay"))

# Doodo keyword ah
shaqo cabbir(ballac, dherer = 1):
    soo_celi ballac * dherer

daabac("Cabbirka 4:", cabbir(4))
daabac("Cabbirka 4 x 3:", cabbir(4, dherer = 3))

# Doorsoomayaal maxalli ah (local) iyo kuwa caalamiga ah (global)
shaqo labanlaab(n):
    # 'natiijo' waa doorsoome maxalli ah; wuxuu uga duwan yahay kan bannaanka
    natiijo = n * 2
    soo_celi natiijo

natiijo = 100
daabac("Natiijada shaqada:", labanlaab(21))
daabac("Natiijada bannaanka:", natiijo)

tirada_wicitaannada = 0

shaqo kordhi():
    global tirada_wicitaannada
    tirada_wicitaannada += 1
    soo_celi tirada_wicitaannada

daabac("Wicitaan 1:", kordhi())
daabac("Wicitaan 2:", kordhi())

# Recursion (wareeg iskeed ah) oo xad leh
shaqo factorial(n):
    haddii n <= 1:
        soo_celi 1
    soo_celi n * factorial(n - 1)

daabac("5! =", factorial(5))
daabac("10! =", factorial(10))

# Shaqo aan waxba soo celin (waxay soo celisaa None)
shaqo liiska_kudar(liiska, x):
    liiska.append(x)

ardayda = ["Akuu"]
liiska_kudar(ardayda, "Hodan")
daabac("Liiska:", ardayda)
