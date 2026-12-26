# conditions.ak — Go'aanno (if / elif / else)
# Ku socodsii:  python main.py run examples/conditions.ak

dhibco = 84

haddii dhibco >= 90:
    grade = "A+"
haddii_kale_haddii dhibco >= 80:
    grade = "A"
haddii_kale_haddii dhibco >= 60:
    grade = "B"
haddii_kale:
    grade = "F"

daabac("Dhibcaha:", dhibco)
daabac("Grade-ka:", grade)

# Shuruudo isku dhafan: iyo (and), ama (or), ma (not)
daabac("Waa lagu gudbay:", dhibco >= 60 iyo ma (dhibco < 0))
daabac("Grade wanaagsan:", grade == "A" ama grade == "A+")

# Qiimaha saddex-geesoodka ah (ternary / if-expression)
xaalad = "sax" haddii dhibco >= 60 haddii_kale "lid"
daabac("Xaaladda:", xaalad)

# Run / Been iyo haddii_kale oo fudud
waa_xiis = Run
haddii waa_xiis:
    daabac("Haddii ... wuu shaqeeyaa.")
haddii_kale:
    daabac("Lama arkin.")
