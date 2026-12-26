# strings.ak — Xarfaha (string operations)
# Ku socodsii:  python main.py run examples/strings.ak

magac = "  AKUU  "

daabac("Strip:", magac.strip())
daabac("Lower:", magac.lower())
daabac("Upper:", magac.upper())
daabac("Replace:", magac.replace("AKUU", "AkuuPy"))

qoraal = "AkuuPy waa luuqad cusub"
daabac("StartsWith 'Akuu':", qoraal.startswith("Akuu"))
daabac("EndsWith 'cusub':", qoraal.endswith("cusub"))
daabac("Find 'luuqad':", qoraal.find("luuqad"))
daabac("Find 'Python':", qoraal.find("Python"))
daabac("Count 'a':", qoraal.count("a"))
daabac("Capitalize:", "akuupy waa xiiso".capitalize())
daabac("Title:", "akuupy waa luuqad".title())

# Split iyo join
erayada = qoraal.split()
daabac("Split:", erayada)
daabac("Join:", " | ".join(erayada))
daabac("Split comma:", "a,b,c".split(","))

# Nadiifin (cleaning) iyo index()
cinwaan = "  Hodan  Ali  "
daabac("Nadiif:", " ".join(cinwaan.split()))
daabac("Index 'w':", qoraal.index("w"))
