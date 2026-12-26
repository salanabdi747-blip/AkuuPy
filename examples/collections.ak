# collections.ak — Liisaska (lists)
# Ku socodsii:  python main.py run examples/collections.ak

ardayda = ["Akuu", "Hodan", "Axmed"]

# Ku daridda: append, extend, insert
ardayda.append("Maryan")
ardayda.extend(["Cabdulle", "Sagal"])
ardayda.insert(1, "Deeqa")

daabac("Ardayda:", ardayda)
daabac("Tirada:", len(ardayda))

# Helitaanka iyo beddelidda curiyeyaasha (indexing / updating)
daabac("Ardayga ugu horreeya:", ardayda[0])
daabac("Ardayga ugu dambeeya:", ardayda[-1])
ardayda[0] = "AkuuPy"
daabac("Ka dib beddelidda:", ardayda[0])

# Tirtiridda: remove (qiimaha) iyo pop (index-ka)
ardayda.remove("Axmed")
la_saaray = ardayda.pop()
daabac("La saaray:", la_saaray)
daabac("Ardayda hadda:", ardayda)

# Kala habaynta: sort (kor / hoos) iyo reverse
tirooyin = [5, 2, 9, 1, 7]
tirooyin.sort()
daabac("Sort:", tirooyin)
tirooyin.sort(reverse=Run)
daabac("Sort (hoos):", tirooyin)
tirooyin.reverse()
daabac("Reverse:", tirooyin)

# Wareeg (iteration)
wadar = 0
ku_celi n gudaha tirooyin:
    wadar += n
daabac("Wadarta:", wadar)

# Liisaska la dhex geliyey (nested) iyo slice
shax = [[1, 2], [3, 4]]
shax[1].append(5)
daabac("Shax:", shax)
daabac("Qayb (slice 1:3):", tirooyin[1:3])
