# loops.ak — Wareegyada iyo shaqooyinka (loops & functions)
# Ku socodsii:  python main.py run examples/loops.ak

# 1) for-loop: isku darka tirooyinka 1 ilaa 5
wadar = 0
ku_celi tiro gudaha range(1, 6):
    wadar += tiro
daabac("Wadarta 1..5:", wadar)

# 2) while-loop: tirada xarfaha ee qoraalka
qoraal = "AkuuPy"
tiro = 0
inta tiro < len(qoraal):
    tiro += 1
daabac("Qoraalku wuxuu leeyahay", tiro, "xaraf.")

# 3) shaqo (function) + recursion: factorial
shaqo factorial(n):
    haddii n <= 1:
        soo_celi 1
    soo_celi n * factorial(n - 1)

daabac("5! =", factorial(5))

# 4) shaqo kale: Fibonacci
shaqo fib(n):
    haddii n < 2:
        soo_celi n
    soo_celi fib(n - 1) + fib(n - 2)

natiijo = []
ku_celi i gudaha range(8):
    natiijo.append(fib(i))
daabac("Fibonacci(0..7):", natiijo)
