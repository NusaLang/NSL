<p align="center">
  <img src="docs/hero.svg" width="720" alt="NSL" />
</p>

# Nusantara

Nusantara is a programming language that compiles and runs itself — the lexer, parser, interpreter, and native x86-64 and ARM64 compiler are all written in Nusantara, bootstrapped once by a small C++ host. You can write keywords in English (`func`, `if`, `return`) or Indonesian (`fungsi`, `jika`, `hasil`) and mix them freely in the same file; blocks can use colons or braces.

```python
func fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)

for i in range(10):
    print(fib(i))
```

## Running a program

```bash
./nusa main.ns              # compile to a cached native binary and run it
./nusa build main.ns -o app # compile straight to a native ELF binary
./nusa build main.ns -o app --pack # compress the native ELF binary
./app                       # no runtime, no dependencies
```

`nusa main.ns` works like `go run`: the first run compiles, later runs start from the cache until the source or one of its imports changes. The compiler turns `.ns` source into x86-64 or ARM64 machine code — tagged integers, fixed-offset structs for classes, inline caches for field and method lookups — with its own assembler and ELF writer, so no `as`, `ld`, or C compiler is needed, on Linux or in Termux on Android. `nusa start` resolves `scripts.start` or `main` from `nusa.json` and uses the same native path. Native compile errors stop execution; there is no automatic interpreter fallback. Set `NusaInterp=1` only when explicitly running the interpreter. `nusa why file.ns` reports `native` or exits with the compile error. Native TCP currently accepts numeric IPv4 addresses and `localhost`; `net/http.ns` can serve HTTP natively with sequential handlers and a 1 MiB request header/body limit. Native error responses omit interpreter stack traces. DNS, IPv6, concurrent HTTP handlers, and direct `http_dengar` outside `net/http.ns` remain unsupported by the native backend.

## Benchmarks

Five workloads — `fib(20)`, a 20k-element array build, a 10k-entry map insert+lookup, a 5k-iteration string build, and a 10k object create+method call loop — run in every language below, min-of-N wall-clock milliseconds, log scale:

![benchmark results](docs/benchmark.png)

| Language | fib20 | array | map | string | oop |
|---|---:|---:|---:|---:|---:|
| Go 1.27 | 0.04 | 0.09 | 2.56 | 0.34 | <0.01 |
| **nusa** | **0.12** | **0.19** | **4.84** | **0.93** | **0.20** |
| LuaJIT 2.1 | 0.37 | 0.37 | 2.78 | 0.62 | 0.08 |
| Node.js 24 | 0.70 | 2.75 | 13.29 | 1.51 | 1.12 |
| Lua 5.5 | 0.60 | 1.41 | 10.13 | 1.69 | 5.44 |
| Ruby 3.4 | 0.72 | 1.56 | 25.49 | 3.24 | 5.96 |
| Python 3.14 | 1.30 | 1.68 | 7.44 | 1.20 | 3.73 |
| Perl 5.42 | 3.72 | 2.37 | 5.94 | 0.55 | 5.86 |

Measured on an Intel Core i5-7300U, Linux x86-64, runs interleaved. nusa is 2–3x off Go on `fib20`, `array`, `map`, and `string`, and faster than Node.js, Lua, Ruby, and Python on all five. LuaJIT is ahead on `map`, `string`, and `oop`, and Perl on `string`.

## Install

```bash
make build    # bootstrap core/main.ns into ./nusa
make test     # run every program in examples/ natively and in the interpreter, and require identical output
make install  # copy the binary to ~/.local/bin
```

## The language

| Indonesian | English | | Indonesian | English |
|---|---|---|---|---|
| `buat` | `let` / `var` | | `kelas` | `class` |
| `fungsi` | `func` | | `turunan` | `extends` |
| `jika` / `lain` / `kalau` | `if` / `else` / `elif` | | `dalam` | `in` |
| `selama` | `while` | | `coba` / `tangkap` | `try` / `except` |
| `untuk` | `for` | | `lempar` | `throw` |
| `hasil` | `return` | | `benar` / `salah` | `true` / `false` |
| `berhenti` / `lanjut` | `break` / `continue` | | `kosong` | `null` / `None` |
| `dan` / `atau` / `bukan` | `and` / `or` / `not` | | | |

Classes support default parameter values, inheritance, and three interchangeable names for the instance reference (`self`, `this`, `ini`):

```python
class Animal:
    func __init__(self, name, sound = "a sound"):
        self.name = name
        self.sound = sound
    func speak(self):
        print(self.name, "makes", self.sound)

class Dog(Animal):
    func __init__(self, name):
        self.name = name
        self.sound = "a bark"

Dog("Rex").speak()  # Rex makes a bark
```

### Functions

```python
func greet(name, greeting = "Halo", punct = "!"):
    return greeting + ", " + name + punct

greet("Ana")                       # defaults
greet("Budi", punct = "?")         # keyword arguments
func total(*numbers):              # variadic, and **options for keywords
    ...
total(*[1, 2, 3])                  # spread
```

Functions are values. `lambda x: x * x` and nested functions capture the variables around them.

### Variables and scope

An assignment updates the variable of that name when one is already visible: a parameter, a variable of an enclosing function, or a module variable. Otherwise it creates a new local. `buat` always declares a new variable in the current block, and `global name` is accepted for readers coming from Python. See `examples/scopes.ns`.

### Modules

```python
import shop.cart                  # shop/cart.ns or shop/cart/index.ns
from shop.cart import add, total
import .price as price            # next to this file; ..x is the folder above
module = impor(name)              # any text, decided while the program runs
```

A name is looked up next to the importing file, next to the main script, in every `nusa_packages` folder from there up to the root (this is where `nusa get` puts packages), in each folder of `NusaPath` (colon separated), and finally in the standard library. Each file runs once, the first time it is imported, and every import of it shares the same module. Cycles are fine: a module sees what the other has defined so far. `__name__` is `"__main__"` in the file you run, so `if __name__ == "__main__":` works. Native builds support imports written as `name = impor("literal")` at the top of a file; other import forms report a native build error. See `examples/imports.ns`.

### Classes

Single inheritance with `super()`, class attributes, `@property` with `.setter`, `@staticmethod`, `@classmethod`. Special methods work as in Python: `__add__` and the other arithmetic and comparison operators, `__eq__`, `__len__`, `__getitem__`/`__setitem__`, `__contains__`, `__iter__`, `__call__`, `__bool__`, `__str__`, `__repr__`, `__enter__`/`__exit__` for `with`. Builtin error classes (`Exception`, `ValueError`, `KeyError`, ...) can be subclassed and caught by type: `catch NotFound as e:`. See `examples/objects.ns`.

### Text, collections, errors

- `f"{value:.2f}"`, `"{x}"`-free templates in backticks, slices with steps (`s[::-1]`), `in` on text, lists, and maps.
- Comprehensions (`[n * n for n in xs if n > 1]`, `{k: v for ...}`), tuple assignment (`a, b = b, a`), `for key, value in pairs`.
- `try`/`catch`/`finally` with `throw`. Errors raised by the runtime are maps with a `pesan` field. A missing map key reads as `kosong`. `import name`, `from name import x`, decorators, and `print(a, b, sep = "-", end = "")` work as in Python.
- Numbers follow Python. `int` has no limit and never loses digits (`9223372036854775807 + 1` is `9223372036854775808`); `float` is an IEEE double and prints as Python does (`1.0`, `1e+16`, `0.30000000000000004`). `1` and `1.0` are different types, `/` always gives a float, `//` and `%` round toward minus infinity, and `int` and `float` compare exactly (`9007199254740993 == 9007199254740992.0` is false). Native code keeps ints in a register up to 62 bits and switches to exact big numbers beyond that, so native and interpreter print the same digits. See `examples/numbers.ns`.

## Standard library highlights

`runCommand(cmd, args)` spawns a process straight through `fork`/`execve`/`pipe`/`waitpid` in the native backend, with no shell in between — argument lists can't be reinterpreted as shell syntax. File access is `readFile`, `writeFile`, and `fileExists`. `impor()` pulls in another `.ns` file, and the native compiler resolves and inlines it statically at compile time. `gcInfo()` and `gcForce()` use the interpreter's host garbage collector; native builds reject them. Native binaries use a bounded arena and do not reclaim allocations during execution.

## Repository layout

```
core/        lexer, parser, AST, interpreter, CLI entry point
compiler/    native x86-64 and ARM64 compiler, runtime, and built-in assembler; guard.ns lowers the AST and rejects what native code cannot do exactly
std/         standard library (process, filesystem, i18n, ...)
net/         HTTP and socket modules
crypto/      hashing and crypto modules
media/       audio/image processing modules
lib/         additional pure-.ns utility modules
examples/    small programs showing the language, one feature each
```

## License

Apache-2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
