# error_causes.ak — Sababaha khaladaadka iyo dib-u-tuurista (AkuuPy 0.6.0)
# Ku socodsii:  python main.py run examples/error_causes.ak

# A bare `tuur_qalad` inside `ugu_dambayn` re-raises the pending exception.
shaqo f():
    isku_day:
        tuur_qalad ValueError("asalka")
    ugu_dambayn:
        daabac("finally wuu shaqeeyay")
        tuur_qalad

isku_day:
    f()
haddii_qalad_dhaco ValueError as e:
    daabac("Dib u tuur:", e.args[0])

# `from None` suppresses a cause; `from e` chains one (shown by CLI errors).
shaqo g():
    isku_day:
        tuur_qalad KeyError("hoose")
    haddii_qalad_dhaco KeyError:
        tuur_qalad ValueError("sare") from None

isku_day:
    g()
haddii_qalad_dhaco ValueError as e:
    daabac("from None:", e.args[0])

# An exception raised in finally replaces an earlier pending exception.
isku_day:
    isku_day:
        tuur_qalad ValueError("kii hore")
    ugu_dambayn:
        tuur_qalad KeyError("kii dambe")
haddii_qalad_dhaco KeyError as e:
    daabac("Finally override:", e.args[0])
