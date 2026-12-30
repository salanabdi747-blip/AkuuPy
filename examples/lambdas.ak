# lambdas.ak — Lambda expressions iyo closures (AkuuPy 0.6.0)
# Ku socodsii:  python main.py run examples/lambdas.ak

double = lambda x: x * 2
add = lambda a, b = 10: a + b
daabac("Double:", double(21))
daabac("Add defaults:", add(5), add(5, 7))

# Lambdas work with existing callback APIs such as sorted()/list.sort().
pairs = [(2, "b"), (1, "a"), (3, "c")]
daabac("By number:", sorted(pairs, key=lambda p: p[0]))
daabac("By letter:", sorted(pairs, key=lambda p: p[1]))

numbers = [4, 1, 3, 2]
numbers.sort(key=lambda value: -value)
daabac("Sorted descending:", numbers)

# Closures capture enclosing variables and stay interpreter-owned values.
shaqo make_counter(start):
    count = [start]
    shaqo bump():
        count[0] += 1
        soo_celi count[0]
    soo_celi lambda: (bump(), count[0])[1]

counter = make_counter(10)
daabac("Counter:", counter(), counter(), counter())

# Recursive lambdas use the normal call path and execution limits.
factorial = lambda n: 1 if n <= 1 else n * factorial(n - 1)
daabac("6! =", factorial(6))
