# comprehensions.ak — Liis, set iyo dict comprehensions (AkuuPy 0.6.0)
# Ku socodsii:  python main.py run examples/comprehensions.ak

numbers = range(10)
daabac("Squares:", [n * n for n in numbers])
daabac("Even squares:", [n * n for n in range(10) if n % 2 == 0])

# Multiple for clauses and filters; evaluated left to right.
daabac("Pairs:", [(a, b) for a in range(3) for b in range(3) if a < b])
daabac("Filtered products:", [a * 10 + b for a in [1, 2] if a > 1 for b in [3, 4] if b % 2 == 0])

# Set and dictionary comprehensions.
daabac("Remainders:", {n % 4 for n in range(10)})
daabac("Square map:", {n: n * n for n in range(5) if n > 1})

# Loop variables are scoped to the comprehension; outer values are kept.
i = 99
squares = [i * i for i in range(4)]
daabac("No leakage:", i, squares)

# Nested comprehensions build nested controlled lists.
matrix = [[row * 3 + column for column in range(3)] for row in range(2)]
daabac("Matrix:", matrix)
