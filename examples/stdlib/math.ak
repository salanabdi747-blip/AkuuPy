# math.ak — stdlib.xisaab (xisaabta saafiga ah)
# Ku socodsii:  python main.py run examples/stdlib/math.ak

soo_geli stdlib.xisaab as x

daabac("PI:", x.PI)
daabac("E:", x.E)
daabac("TAU:", x.TAU)
daabac("sqrt(16):", x.sqrt(16))
daabac("sqrt(2) ~:", round(x.sqrt(2), 4))
daabac("floor(3.7):", x.floor(3.7))
daabac("ceil(3.2):", x.ceil(3.2))
daabac("log10(1000):", x.log10(1000))
daabac("log2(8):", x.log2(8))
daabac("exp(0):", x.exp(0))
daabac("sin(0):", x.sin(0))
daabac("cos(0):", x.cos(0))
daabac("atan2(1, 1) ~:", round(x.atan2(1, 1), 4))
daabac("degrees(PI):", x.degrees(x.PI))
daabac("radians(180):", x.radians(180))

nan = float("nan")
inf = float("inf")
daabac("isfinite(1.5):", x.isfinite(1.5))
daabac("isnan(nan):", x.isnan(nan))
daabac("isinf(inf):", x.isinf(inf))

# AkuuPy 0.6.0 additions
daabac("isclose(1.0, 1.0 + 1e-10):", x.isclose(1.0, 1.0 + 1e-10))
daabac("isclose(1.0, 1.1):", x.isclose(1.0, 1.1))
daabac("trunc(3.7):", x.trunc(3.7))
daabac("trunc(-3.7):", x.trunc(-3.7))
daabac("gcd(48, 18):", x.gcd(48, 18))
daabac("lcm(21, 6):", x.lcm(21, 6))
daabac("hypot(3, 4):", x.hypot(3, 4))
daabac("factorial(6):", x.factorial(6))
daabac("comb(5, 2):", x.comb(5, 2))
daabac("perm(5, 2):", x.perm(5, 2))
daabac("fsum([0.1] * 10):", x.fsum([0.1] * 10))
