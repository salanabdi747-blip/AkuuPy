# tuples.ak — Tuples (liisaska aan beddeli karin)
# Ku socodsii:  python main.py run examples/tuples.ak

midabada = ("casaan", "buluug", "cagaar")

daabac("Midabka 1aad:", midabada[0])
daabac("Midabka ugu dambeeya:", midabada[-1])
daabac("Qayb (1:3):", midabada[1:3])
daabac("Lambarrada:", len(midabada))
daabac("'buluug' waa midab:", "buluug" gudaha midabada)
daabac("'madow' waa midab:", "madow" gudaha midabada)

# Wareeg (iteration)
ku_celi midab gudaha midabada:
    daabac(" -", midab)

# Kala furid (unpacking)
casaan, buluug, cagaar = midabada
daabac("Kala furid:", casaan, buluug, cagaar)

# Tuple-yada la dhex geliyey iyo count/index
tirooyin = (3, 1, 4, 1, 5, 1)
daabac("Tirada 1:", tirooyin.count(1))
daabac("Index-ka 4:", tirooyin.index(4))
daabac("Index-ka ugu horreeya ee 1:", tirooyin.index(1))

# Tuples-ku waa immutable: midabada[0] = "jaalle" wuxuu keeni lahaa TypeError.
# Liis (list) oo ku jira tuple-ka waa la beddeli karaa:
xogta = ("Akuu", ["Python", "AkuuPy"])
xogta[1].append("Somali")
daabac("Xogta:", xogta)

# Tuple madhan iyo kan hal xuban
madhan = ()
hal = ("keliya",)
daabac("Madhan:", madhan, "| Hal:", hal)
