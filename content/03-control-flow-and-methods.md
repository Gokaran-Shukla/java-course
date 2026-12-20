---
title: Control Flow and Methods
part: Part I · Foundations
focus: ★★★ Core
time: 8 h
summary: if/else, the conditional operator, classic switch statements and fall-through, switch expressions with arrows and yield; while, do-while, for and the enhanced for; break, continue and labels; static methods, parameters and return values; pass-by-value for primitives and references; overloading and how the compiler picks an overload; varargs; recursion and the call stack, StackOverflowError; scope, final and effectively final; assertions. Project: a number-guessing game against a binary-search player, and the Collatz explorer.
---

Programs make decisions and repeat work. Java's control flow looks like C's, with two important modern additions: **switch expressions**, which return a value and cannot fall through by accident, and **pattern matching**, which Module 7 builds on. This module also covers **methods**: how arguments are passed (always by value, even for objects, which surprises many people), how overloading is resolved, and how each call gets its own frame on the thread's stack.

## 3.1 Decisions: if, else and the conditional operator

```java
class Main {
    static String classify(double bmi) {
        if (bmi < 18.5) {
            return "underweight";
        } else if (bmi < 25) {
            return "normal";
        } else if (bmi < 30) {
            return "overweight";
        } else {
            return "obese";
        }
    }

    public static void main(String[] args) {
        double[] values = {17.0, 22.4, 27.9, 31.2};
        for (double v : values) {
            System.out.println(v + " -> " + classify(v));
        }
        int n = 7;
        String parity = n % 2 == 0 ? "even" : "odd";
        System.out.println(n + " is " + parity);
    }
}
```

- The condition must be a `boolean`. Unlike C, `if (n)` with an `int` does not compile, and `if (x = 5)` is a type error, which prevents a classic bug.
- Always use braces, even for one statement. An `if` without braces controls only the next statement, and adding a second, indented line later silently changes the meaning.
- The **conditional operator** `cond ? a : b` is an expression; use it for short choices between values.

:::quiz single
Which of these compiles (with `int x = 3;`)?
- [ ] `if (x) { }`
- [ ] `if (x = 4) { }`
- [x] `if (x == 4) { }`
- [ ] `if (x) x++; else x--;`
> A condition must be of type `boolean`. `x = 4` is an assignment expression of type `int`.
:::

## 3.2 switch: statements, expressions and arrows

Java has two forms of `switch`, each usable as a statement or (since Java 14) as an expression that produces a value.

```java warn
class Main {
    static int daysIn(int month, boolean leap) {
        return switch (month) {
            case 4, 6, 9, 11 -> 30;
            case 2 -> leap ? 29 : 28;
            case 1, 3, 5, 7, 8, 10, 12 -> 31;
            default -> throw new IllegalArgumentException("bad month: " + month);
        };
    }

    static String sizeOf(String unit) {
        return switch (unit) {
            case "KB", "kB" -> "1e3 bytes";
            case "KiB" -> "1024 bytes";
            default -> {
                String clean = unit.strip().toUpperCase();
                yield clean.isEmpty() ? "?" : "unknown unit " + clean;
            }
        };
    }

    public static void main(String[] args) {
        System.out.println(daysIn(2, true) + " " + daysIn(11, false));
        System.out.println(sizeOf("KiB") + "; " + sizeOf(" mb "));

        int level = 2;
        switch (level) {                     // old style: colon labels fall through
            case 3:
                System.out.println("level 3 bonus");
            case 2:
                System.out.println("level 2 bonus");
            case 1:
                System.out.println("level 1 bonus");
                break;
            default:
                System.out.println("no bonus");
        }
    }
}
```

- **Arrow labels** (`case X ->`) run exactly one expression, block or `throw`, with **no fall-through**. Several constants can share a case: `case 4, 6, 9, 11`.
- A **switch expression** must be **exhaustive**: every possible value is covered (here by `default`). Inside a block, `yield` gives the block's value.
- **Colon labels** (`case X:`) fall through to the next case unless you `break`. Fall-through is occasionally useful (the bonus example prints levels 2 and 1) but is usually a bug. Prefer arrows in new code. `javac -Xlint` warns about every fall-through (`[fallthrough]`), which is why this example is marked as triggering a warning; if fall-through is intended, add `@SuppressWarnings("fallthrough")` to the method.
- You can switch on `int`-like types (`byte`, `short`, `char`, `int` and their wrappers), `String`, enums, and since Java 21 any type, using **patterns** (Module 7).

:::quiz single
In a switch **expression** with arrow labels, what happens after the matching case's code runs?
- [x] The switch ends; there is no fall-through
- [ ] Execution falls through to the next case unless there is a `break`
- [ ] The `default` case also runs
- [ ] The switch restarts with the next value
> Arrow labels never fall through. In switch expressions, `break` isn't even allowed to leave the switch; use `yield` in a block.
:::

:::quiz multi
Which statements about switch expressions are true?
- [x] They must cover all possible values (be exhaustive)
- [x] A case can list several constants separated by commas
- [x] A block case returns its value with `yield`
- [ ] They can only switch on `int`
- [ ] A case can't throw an exception
> `default -> throw new IllegalArgumentException(...)` is a common way to make a switch exhaustive.
:::

:::exercise Roman numerals
Write `value(char c)` in class `Roman` that returns the value of a Roman numeral letter (`I`=1, `V`=5, `X`=10, `L`=50, `C`=100, `D`=500, `M`=1000) using a switch expression, throwing `IllegalArgumentException` for anything else; then write `parse(String s)` that converts a numeral such as `"MCMXCIV"` to 1994 (a letter followed by a larger one is subtracted).

```java starter
class Roman {
    static int value(char c) {
        return 0;
    }

    static int parse(String s) {
        return 0;
    }
}
```

```java solution
class Roman {
    static int value(char c) {
        return switch (c) {
            case 'I' -> 1;
            case 'V' -> 5;
            case 'X' -> 10;
            case 'L' -> 50;
            case 'C' -> 100;
            case 'D' -> 500;
            case 'M' -> 1000;
            default -> throw new IllegalArgumentException("not a Roman numeral: " + c);
        };
    }

    static int parse(String s) {
        int total = 0;
        for (int i = 0; i < s.length(); i++) {
            int v = value(s.charAt(i));
            if (i + 1 < s.length() && v < value(s.charAt(i + 1))) {
                total -= v;
            } else {
                total += v;
            }
        }
        return total;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("value('X')", () -> Roman.value('X'), 10);
        Check.throwsEx("value('Z') throws", IllegalArgumentException.class, () -> Roman.value('Z'));
        Check.eq("parse(\"III\")", () -> Roman.parse("III"), 3);
        Check.eq("parse(\"IV\")", () -> Roman.parse("IV"), 4);
        Check.eq("parse(\"MCMXCIV\")", () -> Roman.parse("MCMXCIV"), 1994);
        Check.eq("parse(\"MMXXVI\")", () -> Roman.parse("MMXXVI"), 2026);
        Check.eq("parse(\"\")", () -> Roman.parse(""), 0);
        Check.done();
    }
}
```

**Line by line.** The switch expression maps each letter to its value and throws for anything else, so `value` can never return a wrong number silently. In `parse`, each letter is added unless the next letter is larger, in which case it is subtracted: in `CM`, `C` (100) comes before `M` (1000), so it contributes −100. The test `i + 1 < s.length()` comes first in the `&&`, so `charAt(i + 1)` is never called past the end.
:::

## 3.3 Loops

```java
class Main {
    public static void main(String[] args) {
        int n = 27, steps = 0;
        while (n != 1) {                         // test first
            n = n % 2 == 0 ? n / 2 : 3 * n + 1;
            steps++;
        }
        System.out.println("Collatz(27) reaches 1 after " + steps + " steps");

        int tries = 0;
        do {                                     // body runs at least once
            tries++;
        } while (tries < 0);
        System.out.println("do-while ran " + tries + " time(s)");

        for (int i = 0, j = 10; i < j; i += 3, j--) {
            System.out.print("(" + i + "," + j + ") ");
        }
        System.out.println();

        String[] names = {"Ada", "Grace", "Linus"};
        for (String name : names) {              // enhanced for: arrays and any Iterable
            System.out.print(name.toUpperCase() + " ");
        }
        System.out.println();

        outer:
        for (int r = 1; r <= 5; r++) {
            for (int c = 1; c <= 5; c++) {
                if (c > r) {
                    continue outer;              // next row
                }
                if (r * c > 12) {
                    break outer;                 // leave both loops
                }
                System.out.print(r * c + " ");
            }
        }
        System.out.println();
    }
}
```

- `while` tests before each iteration; `do … while` tests after, so its body always runs at least once.
- The classic `for` has an initialiser, a condition and an update; any of them may contain several comma-separated parts.
- The **enhanced for** (`for (T x : collection)`) works on arrays and on anything that implements `Iterable` (all collections, Module 10). You can't see the index, and you must not add to or remove from a collection while iterating it this way (Module 10 explains `ConcurrentModificationException`).
- `break` leaves the innermost loop or switch; `continue` skips to the next iteration. A **label** (`outer:`) lets either act on an outer loop.

:::quiz single
How many times does the body run? `for (int i = 10; i > 0; i -= 3) { … }`
- [ ] 3
- [x] 4
- [ ] 10
- [ ] It never stops
> `i` takes the values 10, 7, 4 and 1, then becomes −2 and the condition fails.
:::

:::exercise Primes up to n
Write `primesUpTo(int n)` in class `Primes` that returns an `int[]` of all primes ≤ n in increasing order, using the **sieve of Eratosthenes**: a `boolean[]` where you cross out multiples of each prime, starting from its square.

```java starter
class Primes {
    static int[] primesUpTo(int n) {
        return new int[0];
    }
}
```

```java solution
class Primes {
    static int[] primesUpTo(int n) {
        if (n < 2) {
            return new int[0];
        }
        boolean[] composite = new boolean[n + 1];
        int count = 0;
        for (int p = 2; p <= n; p++) {
            if (composite[p]) {
                continue;
            }
            count++;
            for (long m = (long) p * p; m <= n; m += p) {
                composite[(int) m] = true;
            }
        }
        int[] result = new int[count];
        int k = 0;
        for (int p = 2; p <= n; p++) {
            if (!composite[p]) {
                result[k++] = p;
            }
        }
        return result;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("primesUpTo(1)", () -> Primes.primesUpTo(1), new int[] {});
        Check.eq("primesUpTo(2)", () -> Primes.primesUpTo(2), new int[] {2});
        Check.eq("primesUpTo(30)", () -> Primes.primesUpTo(30), new int[] {2, 3, 5, 7, 11, 13, 17, 19, 23, 29});
        Check.eq("count up to 1 000 000", () -> Primes.primesUpTo(1_000_000).length, 78498);
        Check.eq("last prime below 100 000", () -> { int[] p = Primes.primesUpTo(100_000); return p[p.length - 1]; }, 99991);
        Check.done();
    }
}
```

**Line by line.** `new boolean[n + 1]` creates an array of `false` values, indexed 0 to n. The outer loop skips numbers already crossed out; each survivor is prime. Crossing out starts at `p * p` because smaller multiples were already crossed out by smaller primes. The product is computed as a `long` because for `p` near 46 341, `p * p` overflows an `int` and would become negative, making the loop misbehave. A second pass copies the primes into an array of exactly the right size (`k++` uses `k` and then increments it).
:::

## 3.4 Methods: parameters, return values and pass-by-value

A **method** is a named block of code with parameters and an optional return value. A `static` method belongs to the class; Module 5 introduces instance methods, which belong to objects.

```java
class Main {
    /** Returns the hypotenuse of a right triangle with legs a and b. */
    static double hypot(double a, double b) {
        return Math.sqrt(a * a + b * b);
    }

    static void tryToChange(int x, int[] arr, StringBuilder sb, String s) {
        x = 99;                  // changes only the local copy
        arr[0] = 99;             // changes the array the caller also sees
        sb.append(" world");     // changes the shared object
        s = s + "!";             // makes a NEW string; the caller's s is unchanged
        arr = new int[] {-1};    // re-points the local reference only
    }

    public static void main(String[] args) {
        System.out.println(hypot(3, 4));
        int x = 1;
        int[] arr = {1, 2};
        StringBuilder sb = new StringBuilder("hello");
        String s = "hi";
        tryToChange(x, arr, sb, s);
        System.out.println(x + " " + arr[0] + " " + sb + " " + s);
    }
}
```

**Java always passes arguments by value.** For a primitive, the value is the number itself. For an object, the value is the **reference**: the method gets a copy of the arrow, pointing at the same object. So the method can change the *object* (the array element, the `StringBuilder`), but assigning a new object to its parameter only re-points its own copy of the arrow.

:::mem Pass-by-value: copies of references point to the same object
```java
static void tryToChange(int x, int[] arr) {
    x = 99;
    arr[0] = 99;
    arr = new int[] {-1};
}

public static void main(String[] args) {
    int x = 1;
    int[] arr = {1, 2};
    tryToChange(x, arr);
}
```
@ 8 | main's frame: x holds 1; arr holds a reference to an array object on the heap
stack main
  x : int = 1
  arr : int[] -> #a1 *
heap
  #a1 : int[2] = 1 | 2
@ 1 | the call copies the VALUES: x gets 1, and arr gets a copy of the reference
stack main
  x : int = 1
  arr : int[] -> #a1
stack tryToChange
  x : int = 1 *
  arr : int[] -> #a1 *
heap
  #a1 : int[2] = 1 | 2
@ 2 | x = 99 changes only tryToChange's copy
stack main
  x : int = 1
  arr : int[] -> #a1
stack tryToChange
  x : int = 99 *
  arr : int[] -> #a1
heap
  #a1 : int[2] = 1 | 2
@ 3 | arr[0] = 99 writes into the shared array object: main will see it
stack main
  x : int = 1
  arr : int[] -> #a1
stack tryToChange
  x : int = 99
  arr : int[] -> #a1
heap
  #a1 : int[2] = 99 * | 2
@ 4 | arr = new int[]{-1} re-points the LOCAL reference to a new array; main's arr is unaffected
stack main
  x : int = 1
  arr : int[] -> #a1
stack tryToChange
  x : int = 99
  arr : int[] -> #a2 *
heap
  #a1 : int[2] = 99 | 2
  #a2 : int[1] = -1 *
@ 10 | the method returns: its frame is popped. The array #a2 is now unreachable garbage
stack main
  x : int = 1
  arr : int[] -> #a1
heap
  #a1 : int[2] = 99 | 2
  #a2 (garbage) : int[1] = -1
:::

:::quiz single
After `tryToChange(x, arr, sb, s)` above, what does `main` print?
- [ ] `99 99 hello world hi!`
- [x] `1 99 hello world hi`
- [ ] `1 1 hello hi`
- [ ] `99 -1 hello world hi!`
> Primitives and re-assigned references don't change in the caller; changes made *through* a reference to a shared, mutable object do. `String` is immutable, so `s + "!"` creates a new object.
:::

:::exercise Swap inside an array
A method can't swap two of the caller's `int` variables, but it can swap two elements of an array the caller passes. Write `swap(int[] a, int i, int j)` and `reverse(int[] a)` (in place, using `swap`) in class `Arr`.

```java starter
class Arr {
    static void swap(int[] a, int i, int j) {
    }

    static void reverse(int[] a) {
    }
}
```

```java solution
class Arr {
    static void swap(int[] a, int i, int j) {
        int t = a[i];
        a[i] = a[j];
        a[j] = t;
    }

    static void reverse(int[] a) {
        for (int i = 0, j = a.length - 1; i < j; i++, j--) {
            swap(a, i, j);
        }
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("swap({1,2,3}, 0, 2)", () -> { int[] a = {1, 2, 3}; Arr.swap(a, 0, 2); return a; }, new int[] {3, 2, 1});
        Check.eq("reverse({1,2,3,4})", () -> { int[] a = {1, 2, 3, 4}; Arr.reverse(a); return a; }, new int[] {4, 3, 2, 1});
        Check.eq("reverse({7})", () -> { int[] a = {7}; Arr.reverse(a); return a; }, new int[] {7});
        Check.eq("reverse({})", () -> { int[] a = {}; Arr.reverse(a); return a; }, new int[] {});
        Check.done();
    }
}
```

**Line by line.** `swap` needs a temporary variable `t` so that the first value isn't lost when it is overwritten. Both methods change the array object the caller passed, so the caller sees the result; they return `void`. `reverse` walks two indices toward each other and stops when they meet, so the middle element of an odd-length array stays put, and empty arrays do nothing.
:::

## 3.5 Overloading and varargs

Several methods may share a name if their **parameter lists differ**. The compiler chooses one at compile time from the argument types (the return type plays no part).

```java
class Main {
    static String describe(int x) { return "int " + x; }
    static String describe(long x) { return "long " + x; }
    static String describe(double x) { return "double " + x; }
    static String describe(Integer x) { return "Integer " + x; }
    static String describe(Object x) { return "Object " + x; }

    static int sum(int... values) {          // varargs: values is an int[]
        int total = 0;
        for (int v : values) {
            total += v;
        }
        return total;
    }

    public static void main(String[] args) {
        byte b = 1;
        System.out.println(describe(b));     // byte widens to int
        System.out.println(describe(5L));
        System.out.println(describe(5f));    // float widens to double
        Integer boxed = 7;
        System.out.println(describe(boxed));
        System.out.println(describe("hi"));  // String is an Object
        System.out.println(sum() + " " + sum(1) + " " + sum(1, 2, 3) + " " + sum(new int[] {4, 5}));
        System.out.println(String.format("%s has %d items", "cart", 3)); // format is varargs too
    }
}
```

The compiler looks for an applicable method in three phases, stopping at the first that finds one:

1. without boxing or varargs (exact match or **widening** primitives, subtype references);
2. allowing **boxing and unboxing**;
3. allowing **varargs**.

Within a phase, it picks the **most specific** method. So `describe(b)` with a `byte` picks `describe(int)` (widening, phase 1) rather than `describe(Object)` (which would need boxing), and `sum(1, 2, 3)` is the only varargs call needed. Ambiguous calls are compile errors.

A **varargs** parameter (`int... values`) must be last; inside the method it's an array, and the caller can pass a list of values, nothing at all, or an existing array.

:::quiz single
With overloads `f(long x)` and `f(Integer x)`, which does `f(5)` call?
- [x] `f(long)`, because widening is tried before boxing
- [ ] `f(Integer)`, because it's an exact box of int
- [ ] It's ambiguous: compile error
- [ ] Neither; `f(5)` doesn't compile
> Phase 1 (no boxing) finds `f(long)` by widening `int` to `long`, so phase 2 never runs.
:::

:::exercise Statistics with varargs
Write two varargs methods in class `Stat`: `mean(double... xs)`, returning the mean, and `range(double... xs)`, returning max − min. Both throw `IllegalArgumentException` when no values are given.

```java starter
class Stat {
    static double mean(double... xs) {
        return 0;
    }

    static double range(double... xs) {
        return 0;
    }
}
```

```java solution
class Stat {
    static double mean(double... xs) {
        if (xs.length == 0) {
            throw new IllegalArgumentException("no values");
        }
        double sum = 0;
        for (double x : xs) {
            sum += x;
        }
        return sum / xs.length;
    }

    static double range(double... xs) {
        if (xs.length == 0) {
            throw new IllegalArgumentException("no values");
        }
        double lo = xs[0], hi = xs[0];
        for (double x : xs) {
            lo = Math.min(lo, x);
            hi = Math.max(hi, x);
        }
        return hi - lo;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.close("mean(1, 2, 3, 4)", () -> Stat.mean(1, 2, 3, 4), 2.5, 1e-12);
        Check.close("mean(5)", () -> Stat.mean(5), 5.0, 1e-12);
        Check.close("mean(array)", () -> Stat.mean(new double[] {2, 4}), 3.0, 1e-12);
        Check.throwsEx("mean() throws", IllegalArgumentException.class, () -> Stat.mean());
        Check.close("range(3, -1, 7.5)", () -> Stat.range(3, -1, 7.5), 8.5, 1e-12);
        Check.close("range(-2, -9)", () -> Stat.range(-2, -9), 7.0, 1e-12);
        Check.throwsEx("range() throws", IllegalArgumentException.class, () -> Stat.range());
        Check.done();
    }
}
```

**Line by line.** Inside each method, `xs` is an ordinary `double[]`, so `xs.length` and the enhanced `for` work as usual. The `int` arguments in `mean(1, 2, 3, 4)` widen to `double`. `range` starts both extremes at the first element rather than at `0` (which would be wrong for all-negative data) or at `Double.MIN_VALUE` (which is the smallest *positive* double, a classic trap).
:::

## 3.6 Recursion and the call stack

Each method call pushes a **frame** onto the current thread's stack, holding its parameters, local variables and the return address. When the method returns, the frame is popped. A **recursive** method calls itself, and each active call has its own frame.

```java
class Main {
    static long fib(int n) {
        return n < 2 ? n : fib(n - 1) + fib(n - 2);   // exponential time!
    }

    static long fibIter(int n) {
        long a = 0, b = 1;
        for (int i = 0; i < n; i++) {
            long t = a + b;
            a = b;
            b = t;
        }
        return a;
    }

    static int depth = 0;

    static void dive() {
        depth++;
        dive();
    }

    public static void main(String[] args) {
        System.out.println(fib(30) + " " + fibIter(90));
        try {
            dive();
        } catch (StackOverflowError e) {
            System.out.println("StackOverflowError after about " + depth + " frames");
        }
    }
}
```

:::mem factorial(3): frames pile up, then unwind
```java
static long factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

public static void main(String[] args) {
    long r = factorial(3);
}
```
@ 9 | main calls factorial(3)
stack main
  r : long = ?
stack factorial
  n : int = 3 *
@ 5 | 3 > 1, so factorial(2) is called; this frame waits with "3 * ?" pending
stack main
  r : long = ?
stack factorial
  n : int = 3
stack factorial
  n : int = 2 *
@ 5 | factorial(1) pushes a third frame
stack main
  r : long = ?
stack factorial
  n : int = 3
stack factorial
  n : int = 2
stack factorial
  n : int = 1 *
@ 3 | the base case returns 1; its frame is popped, and 2 * 1 = 2 is returned next
stack main
  r : long = ?
stack factorial
  n : int = 3
stack factorial
  n : int = 2
@ 5 | 3 * 2 = 6 is returned to main
stack main
  r : long = ?
stack factorial
  n : int = 3
@ 9 | r receives 6; only main's frame remains
stack main
  r : long = 6 *
:::

- Every recursion needs a **base case** that doesn't recurse, and every recursive call must move toward it.
- The default thread stack (often 512 KB–1 MB) holds some thousands to tens of thousands of frames. Too deep a recursion throws **`StackOverflowError`**: an `Error`, not an `Exception`, which you normally shouldn't catch. The JVM does **not** eliminate tail calls, so prefer loops for deep linear recursion; `java -Xss` raises the stack size.
- Naive `fib` recomputes the same values exponentially many times (fib(30) makes 2.7 million calls). Module 18 fixes this with **memoisation** and dynamic programming.

:::widget bigo
:::

:::exercise Recursive power and digit sum
Write in class `Rec`:

- `pow(long base, int exp)`: base^exp for exp ≥ 0 using **fast exponentiation** (square the result of `pow(base, exp / 2)`), so it needs only O(log exp) multiplications;
- `digitSum(long n)`: the sum of the decimal digits of n ≥ 0, recursively.

```java starter
class Rec {
    static long pow(long base, int exp) {
        long r = 1;
        for (int i = 0; i < exp; i++) {
            r *= base;
        }
        return r;
    }

    static int digitSum(long n) {
        return 0;
    }
}
```

```java solution
class Rec {
    static long pow(long base, int exp) {
        if (exp == 0) {
            return 1;
        }
        long half = pow(base, exp / 2);
        long sq = half * half;
        return exp % 2 == 0 ? sq : sq * base;
    }

    static int digitSum(long n) {
        if (n < 10) {
            return (int) n;
        }
        return (int) (n % 10) + digitSum(n / 10);
    }
}
```

```java tests
class Main {
    static int calls = 0;

    public static void main(String[] args) {
        Check.eq("pow(2, 10)", () -> Rec.pow(2, 10), 1024L);
        Check.eq("pow(3, 0)", () -> Rec.pow(3, 0), 1L);
        Check.eq("pow(-2, 5)", () -> Rec.pow(-2, 5), -32L);
        Check.eq("pow(7, 22)", () -> Rec.pow(7, 22), 3909821048582988049L);
        Check.ok("pow(1, 2_000_000_000) is fast", () -> { long t = System.nanoTime(); long r = Rec.pow(1, 2_000_000_000); return r == 1 && System.nanoTime() - t < 200_000_000L; });
        Check.eq("digitSum(0)", () -> Rec.digitSum(0), 0);
        Check.eq("digitSum(9875)", () -> Rec.digitSum(9875), 29);
        Check.eq("digitSum(Long.MAX_VALUE)", () -> Rec.digitSum(Long.MAX_VALUE), 88);
        Check.done();
    }
}
```

**Line by line.** `pow` halves the exponent at each level, so a call with exponent 2 000 000 000 recurses only about 31 levels deep; the starter's loop would do two billion multiplications. One recursive call is stored in `half` and reused: calling `pow(base, exp / 2)` twice would bring back exponential work. Odd exponents need one extra factor of `base`. `digitSum` peels off the last digit with `% 10` and recurses on the rest with `/ 10`; the base case is a single digit.
:::

## 3.7 Scope, final and assertions

```java
class Main {
    static final double G = 9.81;            // a constant: static final, UPPER_CASE

    public static void main(String[] args) {
        final int limit = 3;                 // can't be reassigned
        // limit = 4;                        // compile error
        int total = 0;
        for (int i = 0; i < limit; i++) {
            int square = i * i;              // scope: this loop body only
            total += square;
        }
        // System.out.println(square);       // compile error: out of scope
        System.out.println(total);

        int base = 10;                       // never reassigned: "effectively final"
        Runnable r = () -> System.out.println("lambda sees base = " + base);
        r.run();

        double t = 2.0;
        double fall = 0.5 * G * t * t;
        assert fall > 0 : "distance must be positive";
        System.out.printf("fall in %.1f s: %.2f m%n", t, fall);
    }
}
```

- A variable's **scope** is the block (`{ … }`) where it's declared. Java doesn't let an inner variable shadow a local variable of an enclosing block in the same method.
- Local variables must be **definitely assigned** before use; the compiler checks every path.
- `final` on a variable forbids reassignment (the *object* it refers to can still be mutated). `static final` fields are constants.
- **Effectively final** variables (never reassigned) can be used inside lambdas and inner classes (Module 11).
- `assert cond : message;` throws `AssertionError` if `cond` is false, but **only when assertions are enabled** with `java -ea` (the course's runner enables them). Use assertions for internal invariants, never for checking user input.

:::quiz multi
Which statements are true?
- [x] `final int[] a = {1}; a[0] = 2;` compiles
- [ ] `final int[] a = {1}; a = new int[2];` compiles
- [x] A local variable must be assigned before it is read
- [ ] `assert` statements always run
- [x] A variable declared inside a `for` body isn't visible after the loop
> `final` makes the *reference* unchangeable, not the array it points to. Assertions are off unless the JVM is started with `-ea`.
:::

:::exercise Validate a triangle
Write `kind(int a, int b, int c)` in class `Triangle` that returns `"equilateral"`, `"isosceles"`, `"scalene"` or `"invalid"` (any side ≤ 0, or one side ≥ the sum of the other two). Use `long` arithmetic for the sums so huge sides don't overflow.

```java starter
class Triangle {
    static String kind(int a, int b, int c) {
        return "";
    }
}
```

```java solution
class Triangle {
    static String kind(int a, int b, int c) {
        if (a <= 0 || b <= 0 || c <= 0) {
            return "invalid";
        }
        if ((long) a + b <= c || (long) a + c <= b || (long) b + c <= a) {
            return "invalid";
        }
        if (a == b && b == c) {
            return "equilateral";
        }
        if (a == b || b == c || a == c) {
            return "isosceles";
        }
        return "scalene";
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("kind(3, 3, 3)", () -> Triangle.kind(3, 3, 3), "equilateral");
        Check.eq("kind(3, 3, 5)", () -> Triangle.kind(3, 3, 5), "isosceles");
        Check.eq("kind(3, 4, 5)", () -> Triangle.kind(3, 4, 5), "scalene");
        Check.eq("kind(1, 2, 3)", () -> Triangle.kind(1, 2, 3), "invalid");
        Check.eq("kind(0, 4, 4)", () -> Triangle.kind(0, 4, 4), "invalid");
        Check.eq("kind(MAX, MAX, 5)", () -> Triangle.kind(Integer.MAX_VALUE, Integer.MAX_VALUE, 5), "isosceles");
        Check.eq("kind(MAX, MAX - 1, 1)", () -> Triangle.kind(Integer.MAX_VALUE, Integer.MAX_VALUE - 1, 1), "invalid");
        Check.done();
    }
}
```

**Line by line.** Validity is checked first so that the classification only runs on real triangles. `(long) a + b` converts `a` before adding, so `b` is widened too and the sum can't overflow; with `int`, `MAX_VALUE + MAX_VALUE` would wrap to −2 and make a valid triangle look invalid. The equilateral test comes before the isosceles test because every equilateral triangle also has two equal sides.
:::

## Challenge questions

**1.** Why does Java forbid `if (x = 0)` while C allows it?

:::answer Answer
In Java, the condition of `if`, `while`, `do` and `for` must have type `boolean`, and an assignment `x = 0` has the type of `x` (`int`). C treats any non-zero integer as true, so a mistyped `=` compiles and silently changes `x`. Java only allows the mistake for `boolean` variables (`if (done = true)`), which is one reason to write `if (done)` instead.
:::

**2.** A recursive method works for small inputs but throws `StackOverflowError` for n = 100 000 with a linear recursion. Give two fixes.

:::answer Answer
(1) Rewrite it as a loop, keeping the state in local variables (or an explicit stack, an `ArrayDeque`, for tree-shaped recursion). (2) Run it on a thread with a bigger stack, `new Thread(null, task, "deep", 256L << 20).start()`, or start the JVM with `-Xss`. The JVM doesn't perform tail-call elimination, so even a tail-recursive method needs one frame per call. A loop is almost always the right fix.
:::

**3.** Given `static void m(double d)` and `static void m(Object o)`, which runs for `m(5)`, `m(5L)`, `m('a')` and `m(Integer.valueOf(5))`?

:::answer Answer
`m(double)` for the first three: `int`, `long` and `char` all widen to `double` in phase 1, before boxing would be considered. `m(Integer.valueOf(5))` passes a reference, and phase 1 finds `m(Object)` by subtyping; unboxing to `int` and widening to `double` would need phase 2, so it isn't chosen.
:::

## Module project: a guessing game, and a Collatz explorer

**Part A, the game.** The computer thinks of a number from 1 to 100; a *player* guesses, and gets "higher", "lower" or "correct". Write a `Player` strategy that always finds the number in at most 7 guesses using **binary search**, play it against every secret from 1 to 100, and report the worst and average number of guesses. Use a seeded `java.util.Random` for a sample game against a random secret.

**Part B, the explorer.** For each start value up to a limit read from input, compute the Collatz sequence length; report the start with the longest sequence, the largest value reached on any path (use `long`, since values exceed the start enormously), and a histogram of lengths in bins of 20.

:::answer Full solution with line-by-line explanation
```java
import java.util.Random;
import java.util.Scanner;

class Main {
    // ---------- Part A: the guessing game ----------
    static int answer(int secret, int guess) {      // -1: go lower, +1: go higher, 0: correct
        return Integer.compare(secret, guess);
    }

    static int play(int secret, boolean verbose) {
        int lo = 1, hi = 100, guesses = 0;
        while (true) {
            int guess = (lo + hi) >>> 1;
            guesses++;
            int r = answer(secret, guess);
            if (verbose) {
                System.out.printf("  guess %d: %d -> %s%n", guesses, guess,
                        r == 0 ? "correct" : r > 0 ? "higher" : "lower");
            }
            if (r == 0) {
                return guesses;
            } else if (r > 0) {
                lo = guess + 1;
            } else {
                hi = guess - 1;
            }
        }
    }

    // ---------- Part B: Collatz ----------
    static int collatzLength(long n, long[] peak) {
        int steps = 0;
        while (n != 1) {
            n = (n & 1) == 0 ? n >> 1 : 3 * n + 1;
            peak[0] = Math.max(peak[0], n);
            steps++;
        }
        return steps;
    }

    public static void main(String[] args) {
        Random rng = new Random(2026);
        int secret = 1 + rng.nextInt(100);
        System.out.println("Sample game, secret = " + secret);
        play(secret, true);

        int worst = 0, total = 0;
        for (int s = 1; s <= 100; s++) {
            int g = play(s, false);
            worst = Math.max(worst, g);
            total += g;
        }
        System.out.printf("Over all 100 secrets: worst %d guesses, average %.2f%n%n", worst, total / 100.0);

        Scanner in = new Scanner(System.in);
        int limit = in.nextInt();
        int bestStart = 1, bestLen = 0;
        long[] peak = {1};
        long peakStart = 1, peakValue = 1;
        int[] bins = new int[20];
        for (int start = 1; start <= limit; start++) {
            peak[0] = start;
            int len = collatzLength(start, peak);
            if (len > bestLen) {
                bestLen = len;
                bestStart = start;
            }
            if (peak[0] > peakValue) {
                peakValue = peak[0];
                peakStart = start;
            }
            bins[Math.min(len / 20, bins.length - 1)]++;
        }
        System.out.printf("Collatz up to %d: longest from %d (%d steps); highest peak %d (from %d)%n",
                limit, bestStart, bestLen, peakValue, peakStart);
        int max = 0;
        for (int b : bins) {
            max = Math.max(max, b);
        }
        for (int i = 0; i < bins.length; i++) {
            if (bins[i] == 0) {
                continue;
            }
            String label = i == bins.length - 1 ? (i * 20) + "+" : (i * 20) + "-" + (i * 20 + 19);
            System.out.printf("%9s %6d %s%n", label, bins[i], "#".repeat((int) Math.ceil(50.0 * bins[i] / max)));
        }
    }
}
```

```stdin
100000
```

**`answer` and the game loop.** `Integer.compare(secret, guess)` returns a negative, zero or positive number, which the code reads as lower, correct or higher. The loop keeps the invariant "the secret is in `[lo, hi]`" and halves that range every guess. `(lo + hi) >>> 1` computes the midpoint with an unsigned shift, a habit worth keeping because `(lo + hi) / 2` overflows when `lo + hi` exceeds `Integer.MAX_VALUE` (a famous bug in Java's own `Arrays.binarySearch`, fixed in 2006). Since 2⁷ = 128 ≥ 100, at most 7 guesses are ever needed, which the exhaustive check confirms.

**`while (true)`.** The loop has no condition; it ends through `return`. The compiler knows a `while (true)` loop without `break` never completes normally, so it doesn't demand a `return` after it.

**Seeded randomness.** `new Random(2026)` gives the same sequence every run, which makes the sample game reproducible. `nextInt(100)` returns 0–99, hence `1 +`.

**Collatz.** Values are `long`, because the sequence for a start below 100 000 already peaks above 2 × 10⁹, beyond `int`. `(n & 1) == 0` tests for even numbers, `n >> 1` halves. The method returns the length and reports the peak through a one-element array `peak`: Java has no out-parameters, and a mutable holder is the simplest workaround (a small `record` result type is cleaner, Module 7).

**The histogram.** Lengths are binned in groups of 20 with `len / 20`, and `Math.min` puts everything above 380 into the last bin. Bars are scaled to the largest bin.

**Extensions.** Let a human play against the computer by reading guesses from `System.in`; generalise the game to a range of 1 to *n* and print the theoretical worst case ⌈log₂(n + 1)⌉; cache Collatz lengths in an `int[]` so that a sequence stops as soon as it reaches a smaller start value (this makes Part B about ten times faster).
:::
