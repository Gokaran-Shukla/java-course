---
title: Types, Values and Operators
part: Part I · Foundations
focus: ★★★ Core
time: 8 h
summary: Java's eight primitive types and their exact sizes; two's-complement integers and silent overflow; Math.addExact and friends; IEEE 754 floating point, NaN and infinities, and why 0.1 + 0.2 is not 0.3; BigInteger and BigDecimal; char and Unicode; widening and narrowing conversions and casts; integer division and remainder; operator precedence, short-circuit logic, compound assignment's hidden cast; bitwise operators and shifts including >>>; wrapper classes, autoboxing and the Integer cache; == versus equals. Project: an exact money calculator with BigDecimal and banker's rounding.
---

Every value in a Java program has a **type**, and the type decides how many bits store it, which operations are allowed and what those operations mean. Java's type rules are stricter and more predictable than C's: every primitive has the same size on every platform, integer overflow wraps in a defined way, and evaluation order is left to right. Knowing exactly what these rules say prevents a whole class of bugs, from silent overflow to money calculations that lose a cent.

## 2.1 The eight primitive types

| Type | Size | Range | Default | Literal examples |
|---|---|---|---|---|
| `byte` | 8 bits | −128 … 127 | `0` | `(byte) 12` |
| `short` | 16 bits | −32 768 … 32 767 | `0` | `(short) 1000` |
| `int` | 32 bits | −2 147 483 648 … 2 147 483 647 | `0` | `42`, `0x2A`, `0b101010`, `1_000_000` |
| `long` | 64 bits | about ±9.22 × 10¹⁸ | `0L` | `42L`, `9_000_000_000L` |
| `float` | 32 bits | about ±3.4 × 10³⁸, 7 significant digits | `0.0f` | `3.14f` |
| `double` | 64 bits | about ±1.8 × 10³⁰⁸, 15–16 significant digits | `0.0` | `3.14`, `6.022e23` |
| `char` | 16 bits | `'\u0000'` … `'\uffff'` (unsigned) | `'\u0000'` | `'A'`, `'\n'`, `'\u03c0'` |
| `boolean` | (JVM-defined) | `true`, `false` | `false` | `true` |

The sizes are fixed by the language specification: an `int` is 32 bits on a phone, a laptop and a supercomputer. All integer types are **signed** except `char`. Everything else in Java (strings, arrays, your own classes) is a **reference type**: a variable of that type holds a reference to an object, never the object itself (Module 5).

```java
class Main {
    public static void main(String[] args) {
        System.out.println("byte:   " + Byte.MIN_VALUE + " .. " + Byte.MAX_VALUE);
        System.out.println("short:  " + Short.MIN_VALUE + " .. " + Short.MAX_VALUE);
        System.out.println("int:    " + Integer.MIN_VALUE + " .. " + Integer.MAX_VALUE);
        System.out.println("long:   " + Long.MIN_VALUE + " .. " + Long.MAX_VALUE);
        System.out.println("float:  " + Float.MIN_VALUE + " .. " + Float.MAX_VALUE);
        System.out.println("double: " + Double.MIN_VALUE + " .. " + Double.MAX_VALUE);
        System.out.println("char:   " + (int) Character.MIN_VALUE + " .. " + (int) Character.MAX_VALUE);
        long population = 8_100_000_000L;   // too big for int: needs the L suffix
        int mask = 0b1111_0000;
        int colour = 0xFF_80_00;
        System.out.println(population + " " + mask + " " + colour);
    }
}
```

Underscores in numeric literals are only for readability. An integer literal without `L` is an `int`, so `8_100_000_000` without the suffix is a compile error ("integer number too large"). `Float.MIN_VALUE` is the smallest *positive* float, not the most negative one: a common surprise.

:::quiz single
Which literal is a compile error?
- [ ] `long a = 5;`
- [x] `long b = 5_000_000_000;`
- [ ] `int c = 0x7FFF_FFFF;`
- [ ] `double d = 1e10;`
> `5_000_000_000` is an `int` literal (no `L`) and exceeds `Integer.MAX_VALUE`. `long a = 5;` is fine: the int `5` widens to `long`.
:::

## 2.2 Integers: two's complement and overflow

Java stores integers in **two's complement**: the top bit has weight −2ⁿ⁻¹ instead of +2ⁿ⁻¹. Move the slider and type values to see the bit patterns.

:::widget intbits bits=8 value=182
:::

Integer arithmetic **wraps around** silently on overflow. Unlike C, this is not undefined behaviour: it is exactly specified, and exactly wrong if you didn't expect it.

```java
class Main {
    public static void main(String[] args) {
        int big = Integer.MAX_VALUE;
        System.out.println(big + 1);                 // wraps to MIN_VALUE
        System.out.println(Math.abs(Integer.MIN_VALUE)); // still negative!
        int seconds = 70 * 365 * 24 * 60 * 60;       // overflows int
        long ok = 70L * 365 * 24 * 60 * 60;          // long arithmetic from the start
        System.out.println(seconds + " vs " + ok);
        try {
            Math.addExact(big, 1);
        } catch (ArithmeticException e) {
            System.out.println("addExact: " + e.getMessage());
        }
    }
}
```

- `Math.abs(Integer.MIN_VALUE)` is `Integer.MIN_VALUE`, because +2 147 483 648 doesn't fit.
- `70 * 365 * 24 * 60 * 60` is computed in `int` and overflows *before* being stored. Writing `70L` makes the first multiplication `long`, and the rest follow.
- `Math.addExact`, `subtractExact`, `multiplyExact`, `negateExact`, `toIntExact` and `incrementExact` throw `ArithmeticException` instead of wrapping. Use them where overflow would be a bug.

:::mem Overflow: the bits keep going, the meaning flips
```java
int a = 2147483647;
int b = a + 1;
long c = a + 1L;
```
@ 1 | a holds the largest int: 0111…1 in binary
stack main
  a : int = 2147483647 *
@ 2 | a + 1 in 32-bit arithmetic gives 1000…0, which two's complement reads as −2³¹
stack main
  a : int = 2147483647
  b : int = -2147483648 *
@ 3 | a + 1L: a is widened to long first, so the sum fits
stack main
  a : int = 2147483647
  b : int = -2147483648
  c : long = 2147483648 *
:::

:::quiz single
What does `System.out.println((byte) 200);` print?
- [ ] `200`
- [x] `-56`
- [ ] `127`
- [ ] It throws an exception
> A cast to `byte` keeps the low 8 bits: 200 is `11001000`, which as a signed byte is 200 − 256 = −56. Narrowing casts never throw; they silently discard bits.
:::

:::quiz multi
Which expressions evaluate to a negative number?
- [x] `Integer.MAX_VALUE + 1`
- [x] `Math.abs(Integer.MIN_VALUE)`
- [ ] `Long.MAX_VALUE / 2`
- [x] `(int) 3_000_000_000L`
- [ ] `Integer.MAX_VALUE + 1L`
> The `long` versions have room for the result. `(int) 3_000_000_000L` keeps the low 32 bits, giving 3 000 000 000 − 2³² = −1 294 967 296.
:::

:::exercise Overflow-safe factorial
Write `factorial(int n)` in class `MathUtil` that returns n! as a `long`, and throws `ArithmeticException` if the result doesn't fit in a `long` (n = 21 already overflows) or if `n` is negative. Use `Math.multiplyExact`.

```java starter
class MathUtil {
    static long factorial(int n) {
        long r = 1;
        for (int i = 2; i <= n; i++) {
            r *= i;
        }
        return r;
    }
}
```

```java solution
class MathUtil {
    static long factorial(int n) {
        if (n < 0) {
            throw new ArithmeticException("negative argument: " + n);
        }
        long r = 1;
        for (int i = 2; i <= n; i++) {
            r = Math.multiplyExact(r, i);
        }
        return r;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("factorial(0)", () -> MathUtil.factorial(0), 1L);
        Check.eq("factorial(5)", () -> MathUtil.factorial(5), 120L);
        Check.eq("factorial(20)", () -> MathUtil.factorial(20), 2432902008176640000L);
        Check.throwsEx("factorial(21) overflows", ArithmeticException.class, () -> MathUtil.factorial(21));
        Check.throwsEx("factorial(-1)", ArithmeticException.class, () -> MathUtil.factorial(-1));
        Check.done();
    }
}
```

**Line by line.** The negative check throws straight away: `throw new ArithmeticException(...)` creates an exception object and throws it. `Math.multiplyExact(r, i)` (here the `long, long` overload, because `i` widens) returns the product or throws if it overflows. The starter's `r *= i` silently wraps at 21!, giving a negative "factorial".
:::

## 2.3 Floating point: double, float and their surprises

`double` and `float` follow **IEEE 754**: a sign, an exponent and a binary fraction. Most decimal fractions, such as 0.1, have no exact binary representation, so they are stored as the nearest representable value.

:::widget floatbits value=0.1
:::

```java
class Main {
    public static void main(String[] args) {
        System.out.println(0.1 + 0.2);                    // 0.30000000000000004
        System.out.println(0.1 + 0.2 == 0.3);             // false
        System.out.println(Math.abs(0.1 + 0.2 - 0.3) < 1e-9);
        System.out.println(1.0 / 0);                       // Infinity
        System.out.println(-1.0 / 0);                      // -Infinity
        System.out.println(0.0 / 0);                       // NaN
        double nan = Double.NaN;
        System.out.println(nan == nan);                    // false!
        System.out.println(Double.isNaN(nan));
        System.out.println(Double.compare(nan, nan));     // 0: compare treats NaN as equal to itself
        System.out.println((float) 0.1 == 0.1);            // false: different precision
        System.out.println(1e16 + 1 - 1e16);               // 0.0: the 1 was lost
        System.out.println(0.1f + " " + new java.math.BigDecimal(0.1));
    }
}
```

- Never compare computed floating-point values with `==`; compare with a tolerance.
- Floating-point division by zero does **not** throw: it gives ±`Infinity`, or `NaN` ("not a number") for 0/0. Integer division by zero throws `ArithmeticException`.
- `NaN` is not equal to anything, including itself. Use `Double.isNaN`.
- Large and small values don't mix: `1e16 + 1` can't represent the `1` because a `double` only holds about 16 significant digits.
- `new BigDecimal(0.1)` reveals the exact value stored for `0.1`: 0.1000000000000000055511151231257827…

**Use `double` by default** for scientific and engineering computation; `float` only to save memory in large arrays (graphics, machine learning). Use `BigDecimal` for **money** and anything that must be exact in decimal.

:::quiz multi
Which statements about `double` are true?
- [x] `0.0 / 0` evaluates to `NaN` rather than throwing
- [ ] `Double.NaN == Double.NaN` is `true`
- [x] `0.1 + 0.2 == 0.3` is `false`
- [x] `1 / 0` (both `int`) throws `ArithmeticException`
- [ ] `double` stores every decimal fraction with two digits exactly
> Only integer division by zero throws. NaN compares unequal to everything, itself included.
:::

:::exercise Nearly equal
Write `nearlyEqual(double a, double b)` in class `Fp` that returns `true` when `a` and `b` are equal to within a **relative** tolerance of `1e-9` (relative to the larger magnitude), or within an absolute tolerance of `1e-12` near zero. `NaN` is never nearly equal to anything; equal infinities are equal.

```java starter
class Fp {
    static boolean nearlyEqual(double a, double b) {
        return a == b;
    }
}
```

```java solution
class Fp {
    static boolean nearlyEqual(double a, double b) {
        if (Double.isNaN(a) || Double.isNaN(b)) {
            return false;
        }
        if (a == b) {
            return true;              // also handles equal infinities
        }
        if (Double.isInfinite(a) || Double.isInfinite(b)) {
            return false;
        }
        double diff = Math.abs(a - b);
        if (diff <= 1e-12) {
            return true;
        }
        double scale = Math.max(Math.abs(a), Math.abs(b));
        return diff <= 1e-9 * scale;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("0.1 + 0.2 vs 0.3", () -> Fp.nearlyEqual(0.1 + 0.2, 0.3));
        Check.ok("1e20 vs 1e20 + 1e5", () -> Fp.nearlyEqual(1e20, 1e20 + 1e5));
        Check.ok("1.0 vs 1.001 are different", () -> !Fp.nearlyEqual(1.0, 1.001));
        Check.ok("tiny values near zero", () -> Fp.nearlyEqual(1e-15, -1e-15));
        Check.ok("NaN never equal", () -> !Fp.nearlyEqual(Double.NaN, Double.NaN));
        Check.ok("Infinity equals Infinity", () -> Fp.nearlyEqual(Double.POSITIVE_INFINITY, Double.POSITIVE_INFINITY));
        Check.ok("Infinity vs MAX_VALUE", () -> !Fp.nearlyEqual(Double.POSITIVE_INFINITY, Double.MAX_VALUE));
        Check.done();
    }
}
```

**Line by line.** NaN is handled first so that no later comparison can accidentally succeed. `a == b` catches exact matches, including the case where both are the same infinity. Any remaining infinity can't be nearly equal to anything: without that check, `Infinity - MAX_VALUE` is `Infinity`, and so is the relative tolerance, so the comparison would wrongly succeed. The absolute test handles values near zero, where a relative tolerance is meaningless. Otherwise the allowed difference scales with the larger magnitude, so `1e20` and `1e20 + 1e5` (a relative difference of 10⁻¹⁵) count as equal while `1.0` and `1.001` do not.
:::

## 2.4 Exact arithmetic: BigInteger and BigDecimal

`java.math.BigInteger` holds integers of any size; `java.math.BigDecimal` holds decimal numbers exactly, as an unscaled integer and a scale (number of digits after the point). Both are **immutable**: every operation returns a new object.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.math.RoundingMode;

class Main {
    public static void main(String[] args) {
        BigInteger f = BigInteger.ONE;
        for (int i = 2; i <= 30; i++) {
            f = f.multiply(BigInteger.valueOf(i));
        }
        System.out.println("30! = " + f);
        System.out.println("2^100 = " + BigInteger.TWO.pow(100));

        BigDecimal a = new BigDecimal("0.1");      // from a String: exact
        BigDecimal b = new BigDecimal("0.2");
        System.out.println(a.add(b));               // 0.3
        System.out.println(a.add(b).compareTo(new BigDecimal("0.3")) == 0);

        BigDecimal price = new BigDecimal("19.99");
        BigDecimal withTax = price.multiply(new BigDecimal("1.0825")).setScale(2, RoundingMode.HALF_EVEN);
        System.out.println(withTax);

        System.out.println(BigDecimal.ONE.divide(BigDecimal.valueOf(3), MathContext.DECIMAL64));
        System.out.println(new BigDecimal("2.50").equals(new BigDecimal("2.5")));   // false: scales differ
        System.out.println(new BigDecimal("2.50").compareTo(new BigDecimal("2.5"))); // 0
    }
}
```

- Build `BigDecimal` from **strings** (or `BigDecimal.valueOf(double)`, which goes through the double's shortest decimal form), never `new BigDecimal(0.1)`.
- `divide` throws `ArithmeticException` for non-terminating results such as 1/3 unless you give a scale and rounding mode or a `MathContext`.
- `equals` compares value **and scale** (`2.50` ≠ `2.5`); `compareTo` compares numeric value only.
- `RoundingMode.HALF_EVEN` ("banker's rounding") rounds ties to the even neighbour, which avoids a systematic upward bias over many roundings; `HALF_UP` is the school rule.

:::quiz single
`new BigDecimal("1.10").equals(new BigDecimal("1.1"))` is…
- [ ] `true`, because the values are equal
- [x] `false`, because `equals` also compares the scale
- [ ] a compile error
- [ ] an exception
> Use `compareTo(...) == 0` to compare `BigDecimal` values numerically. The difference matters for `HashSet` and `HashMap` keys too.
:::

## 2.5 Characters and Unicode

A `char` is a 16-bit unsigned number: a **UTF-16 code unit**. Characters in the Basic Multilingual Plane (Latin, Greek, Cyrillic, most CJK) fit in one `char`; others, such as many emoji, need two (a **surrogate pair**). Strings are sequences of `char`s (Module 4).

```java
class Main {
    public static void main(String[] args) {
        char c = 'A';
        System.out.println(c + 1);              // 66: char promoted to int
        System.out.println((char) (c + 1));     // B
        char pi = '\u03c0';
        System.out.println(pi + " is code " + (int) pi);
        System.out.println(Character.isLetter('é') + " " + Character.isDigit('7') + " " + Character.toUpperCase('ß'));
        String smile = "I \uD83D\uDE00 Java";   // U+1F600 as a surrogate pair
        System.out.println(smile.length() + " chars, " + smile.codePointCount(0, smile.length()) + " code points");
        smile.codePoints().forEach(cp -> System.out.print(Character.getName(cp).toLowerCase() + "; "));
        System.out.println();
        System.out.println('a' + 'b');          // 195, not "ab"
        System.out.println("" + 'a' + 'b');     // ab
    }
}
```

`'a' + 'b'` adds the two code numbers, because arithmetic promotes `char` to `int`. Only when a `String` is involved does `+` concatenate.

:::widget ascii
:::

:::exercise Caesar cipher
Write `shift(String s, int k)` in class `Caesar` that shifts each letter `k` places along the alphabet, wrapping around and keeping case, and leaves every other character unchanged. `k` can be negative or larger than 26.

```java starter
class Caesar {
    static String shift(String s, int k) {
        return s;
    }
}
```

```java solution
class Caesar {
    static String shift(String s, int k) {
        int n = Math.floorMod(k, 26);
        StringBuilder sb = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c >= 'a' && c <= 'z') {
                sb.append((char) ('a' + (c - 'a' + n) % 26));
            } else if (c >= 'A' && c <= 'Z') {
                sb.append((char) ('A' + (c - 'A' + n) % 26));
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("shift(\"abc\", 1)", () -> Caesar.shift("abc", 1), "bcd");
        Check.eq("shift(\"xyz\", 3)", () -> Caesar.shift("xyz", 3), "abc");
        Check.eq("shift(\"Hello, World!\", 13)", () -> Caesar.shift("Hello, World!", 13), "Uryyb, Jbeyq!");
        Check.eq("shift(\"abc\", -1)", () -> Caesar.shift("abc", -1), "zab");
        Check.eq("shift(\"Java 25\", 52)", () -> Caesar.shift("Java 25", 52), "Java 25");
        Check.eq("shift(\"Zz\", -27)", () -> Caesar.shift("Zz", -27), "Yy");
        Check.done();
    }
}
```

**Line by line.** `Math.floorMod(k, 26)` gives a result in `0..25` even for negative `k`, unlike `%`, whose result takes the sign of the left operand (`-1 % 26` is `-1`). `c - 'a'` is the letter's position 0–25; adding `n` and taking `% 26` wraps around; adding back `'a'` and casting to `char` gives the new letter. A `StringBuilder` collects the result efficiently (Module 4).
:::

## 2.6 Conversions and casts

**Widening** conversions (to a type that can hold every value) happen automatically: `byte → short → int → long → float → double`, and `char → int`. **Narrowing** needs an explicit cast and may lose information.

```java warn
class Main {
    public static void main(String[] args) {
        int i = 123_456_789;
        float f = i;                         // widening, but float has only 24 bits of precision
        System.out.println(i + " -> " + f + " -> " + (int) f);
        long big = 1L << 62;
        double d = big;
        System.out.println((long) d == big);

        double x = 3.99;
        System.out.println((int) x);         // 3: truncates toward zero
        System.out.println((int) -3.99);     // -3
        System.out.println(Math.round(x) + " " + Math.floor(-3.5) + " " + Math.ceil(-3.5) + " " + Math.rint(2.5));
        System.out.println((int) 1e20);      // saturates at Integer.MAX_VALUE
        System.out.println((int) Double.NaN); // 0

        byte b = 10;
        b += 300;                            // compound assignment hides a cast to byte
        System.out.println(b);
        short s = 1;
        // s = s + 1;                        // error: s + 1 is an int
        s++;
        System.out.println(s);
    }
}
```

- `int → float` and `long → double` are "widening" but can lose **precision**: `123456789` becomes `1.23456792E8`.
- Casting a floating value to an integer type **truncates toward zero**, and values out of range **saturate** at the minimum or maximum; `NaN` becomes `0`.
- `Math.round` rounds half up (to a `long` for doubles); `Math.rint` rounds half to even.
- **Binary numeric promotion:** in `a op b`, `byte`, `short` and `char` operands are promoted to `int` first; if either operand is `long`, `float` or `double`, the other is converted to that type.
- **Compound assignment hides a cast:** `b += 300` means `b = (byte) (b + 300)`, so it compiles and wraps to `54`, while `s = s + 1` doesn't compile. Since Java 20, `javac -Xlint` warns about it (`[lossy-conversions]`), which is why this example is marked as triggering a warning.

:::quiz single
What does `(int) -7.9` evaluate to?
- [ ] `-8`
- [x] `-7`
- [ ] `-7.9`
- [ ] It is a compile error
> Casting truncates toward zero. Use `Math.floor` for rounding down (−8.0).
:::

:::quiz single
`byte b = 100; b += 100;` What is `b`?
- [ ] 200
- [ ] It doesn't compile
- [x] −56
- [ ] 127
> `b += 100` is `b = (byte) (b + 100)`. 200 doesn't fit in a byte, so it wraps to 200 − 256 = −56.
:::

## 2.7 Operators, precedence and evaluation order

| Precedence (high → low) | Operators |
|---|---|
| postfix | `x++` `x--` |
| unary | `++x` `--x` `+` `-` `~` `!` `(type)` |
| multiplicative | `*` `/` `%` |
| additive | `+` `-` |
| shift | `<<` `>>` `>>>` |
| relational | `<` `>` `<=` `>=` `instanceof` |
| equality | `==` `!=` |
| bitwise | `&` then `^` then `\|` |
| logical | `&&` then `\|\|` |
| conditional | `? :` |
| assignment | `=` `+=` `-=` … (right-associative) |

Two rules make Java more predictable than C:

1. **Operands are evaluated left to right**, fully, before the operation. `i++ + i++` is well defined (though still unreadable).
2. **`&&` and `||` short-circuit**: the right operand is evaluated only if needed. `&` and `|` on booleans always evaluate both sides.

```java
class Main {
    static int calls = 0;

    static boolean check(boolean v) {
        calls++;
        return v;
    }

    public static void main(String[] args) {
        System.out.println(7 / 2 + " " + -7 / 2 + " " + 7 % 3 + " " + -7 % 3 + " " + Math.floorMod(-7, 3));
        System.out.println(5.5 % 2);                  // % works on doubles too: 1.5

        int i = 5;
        int r = i++ + ++i;                            // 5 + 7, i ends at 7
        System.out.println("r=" + r + " i=" + i);

        String s = null;
        if (s != null && s.length() > 3) {            // safe: right side skipped
            System.out.println("long");
        }
        boolean x = check(false) && check(true);
        System.out.println(x + ", calls=" + calls);   // calls = 1
        boolean y = check(false) & check(true);
        System.out.println(y + ", calls=" + calls);   // calls = 3

        int max = 3 > 2 ? 3 : 2;
        int a, b, c;
        a = b = c = 9;                                // assignment is right-associative
        System.out.println(max + " " + a + b + c);
    }
}
```

- Integer `/` **truncates toward zero** (`-7 / 2` is `-3`), and `%` takes the sign of the **dividend** (`-7 % 3` is `-1`). `Math.floorDiv` and `Math.floorMod` round toward negative infinity instead, which is what you want for wrapping indices and clock arithmetic.
- `i++` yields the old value and then increments; `++i` increments and yields the new value.

:::quiz multi
Which expressions are `true`?
- [x] `-7 / 2 == -3`
- [ ] `-7 % 3 == 2`
- [x] `Math.floorMod(-7, 3) == 2`
- [x] `(10 & 6) == 2`
- [ ] `(1 << 3) == 6`
> `10 & 6` is `1010 & 0110 = 0010`. `1 << 3` is 8.
:::

:::exercise Leap years and day numbers
Write two methods in class `Cal`:

- `isLeap(int year)`: Gregorian rule (divisible by 4, except centuries, except those divisible by 400);
- `dayOfYear(int year, int month, int day)`: the 1-based day number within the year (1 January is 1, 31 December is 365 or 366).

```java starter
class Cal {
    static boolean isLeap(int year) {
        return year % 4 == 0;
    }

    static int dayOfYear(int year, int month, int day) {
        return 0;
    }
}
```

```java solution
class Cal {
    static boolean isLeap(int year) {
        return (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
    }

    static int dayOfYear(int year, int month, int day) {
        int[] lengths = {31, isLeap(year) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
        int n = day;
        for (int m = 1; m < month; m++) {
            n += lengths[m - 1];
        }
        return n;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("2024 is leap", () -> Cal.isLeap(2024));
        Check.ok("1900 is not leap", () -> !Cal.isLeap(1900));
        Check.ok("2000 is leap", () -> Cal.isLeap(2000));
        Check.ok("2026 is not leap", () -> !Cal.isLeap(2026));
        Check.eq("dayOfYear(2026, 1, 1)", () -> Cal.dayOfYear(2026, 1, 1), 1);
        Check.eq("dayOfYear(2026, 3, 1)", () -> Cal.dayOfYear(2026, 3, 1), 60);
        Check.eq("dayOfYear(2024, 3, 1)", () -> Cal.dayOfYear(2024, 3, 1), 61);
        Check.eq("dayOfYear(2024, 12, 31)", () -> Cal.dayOfYear(2024, 12, 31), 366);
        Check.eq("dayOfYear(2026, 12, 20)", () -> Cal.dayOfYear(2026, 12, 20), 354);
        Check.done();
    }
}
```

**Line by line.** In `isLeap`, `&&` binds tighter than `||`, so the expression reads "(divisible by 4 and not by 100) or divisible by 400"; the parentheses just make that explicit. In `dayOfYear`, the array initialiser uses the conditional operator to choose February's length. The loop adds the lengths of all complete months before `month`; indices are `m - 1` because arrays start at 0. In real code use `java.time.LocalDate.of(y, m, d).getDayOfYear()` (Module 13).
:::

## 2.8 Bitwise operators and shifts

| Operator | Meaning | Example (8 bits shown) |
|---|---|---|
| `&` | AND | `1100 & 1010 = 1000` |
| `\|` | OR | `1100 \| 1010 = 1110` |
| `^` | XOR | `1100 ^ 1010 = 0110` |
| `~` | NOT | `~00001100 = 11110011` |
| `<<` | shift left (× 2ᵏ) | `0011 << 2 = 1100` |
| `>>` | arithmetic shift right (keeps the sign) | `-8 >> 1 = -4` |
| `>>>` | logical shift right (fills with zeros) | `-8 >>> 28 = 15` |

:::widget bitops a=182 b=108 op=&
:::

```java
class Main {
    public static void main(String[] args) {
        int flags = 0;
        final int READ = 1, WRITE = 1 << 1, EXEC = 1 << 2;
        flags |= READ | EXEC;                        // set bits
        System.out.println("can write? " + ((flags & WRITE) != 0));
        flags &= ~EXEC;                              // clear a bit
        flags ^= WRITE;                              // toggle a bit
        System.out.println(Integer.toBinaryString(flags));

        System.out.println(-8 >> 1);                 // -4
        System.out.println(-8 >>> 1);                // 2147483644
        System.out.println(1 << 33);                 // 2: int shifts use only the low 5 bits of the count
        System.out.println(1L << 33);                // 8589934592

        int x = 0b1011_0100;
        System.out.println(Integer.bitCount(x) + " " + Integer.numberOfTrailingZeros(x) + " " + Integer.highestOneBit(x)
                + " " + Integer.toHexString(Integer.reverse(x)) + " " + Integer.rotateLeft(x, 4));
        int lo = x & -x;                             // isolate the lowest set bit
        System.out.println("lowest set bit: " + lo);
        System.out.println(Integer.toUnsignedString(-1) + " " + Integer.divideUnsigned(-1, 2));
    }
}
```

- Java has no unsigned `int`, but `>>>`, `Integer.toUnsignedString`, `Integer.compareUnsigned` and `Integer.divideUnsigned` let you treat an `int` as unsigned.
- Shift counts are taken **mod 32** for `int` and **mod 64** for `long`: `1 << 33` is `2`, not `0`.
- `Integer.bitCount`, `numberOfLeadingZeros`, `numberOfTrailingZeros`, `highestOneBit`, `reverse` and `rotateLeft` compile to single CPU instructions on modern JVMs.

:::exercise Power of two and bit tricks
Write in class `Bits`:

- `isPowerOfTwo(long x)`: true for 1, 2, 4, …; false for 0 and negatives;
- `nextPowerOfTwo(int x)`: the smallest power of two ≥ x, for 1 ≤ x ≤ 2³⁰;
- `swapNibbles(int b)`: for 0 ≤ b ≤ 255, swap the high and low 4 bits (`0xAB → 0xBA`).

```java starter
class Bits {
    static boolean isPowerOfTwo(long x) {
        return false;
    }

    static int nextPowerOfTwo(int x) {
        return 0;
    }

    static int swapNibbles(int b) {
        return b;
    }
}
```

```java solution
class Bits {
    static boolean isPowerOfTwo(long x) {
        return x > 0 && (x & (x - 1)) == 0;
    }

    static int nextPowerOfTwo(int x) {
        if (x <= 1) {
            return 1;
        }
        return Integer.highestOneBit(x - 1) << 1;
    }

    static int swapNibbles(int b) {
        return ((b & 0x0F) << 4) | ((b & 0xF0) >>> 4);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("isPowerOfTwo(1)", () -> Bits.isPowerOfTwo(1));
        Check.ok("isPowerOfTwo(1024)", () -> Bits.isPowerOfTwo(1024));
        Check.ok("isPowerOfTwo(2^62)", () -> Bits.isPowerOfTwo(1L << 62));
        Check.ok("!isPowerOfTwo(0)", () -> !Bits.isPowerOfTwo(0));
        Check.ok("!isPowerOfTwo(96)", () -> !Bits.isPowerOfTwo(96));
        Check.ok("!isPowerOfTwo(Long.MIN_VALUE)", () -> !Bits.isPowerOfTwo(Long.MIN_VALUE));
        Check.eq("nextPowerOfTwo(1)", () -> Bits.nextPowerOfTwo(1), 1);
        Check.eq("nextPowerOfTwo(17)", () -> Bits.nextPowerOfTwo(17), 32);
        Check.eq("nextPowerOfTwo(64)", () -> Bits.nextPowerOfTwo(64), 64);
        Check.eq("swapNibbles(0xAB)", () -> Bits.swapNibbles(0xAB), 0xBA);
        Check.eq("swapNibbles(0x0F)", () -> Bits.swapNibbles(0x0F), 0xF0);
        Check.done();
    }
}
```

**Line by line.** A power of two has exactly one set bit; `x - 1` flips that bit and sets every bit below it, so `x & (x - 1)` is zero exactly for powers of two (and for zero, which the `x > 0` test excludes, along with `Long.MIN_VALUE`, whose single set bit is the sign bit). For the next power, `highestOneBit(x - 1)` is the largest power of two strictly below `x`, and doubling it gives the answer; subtracting 1 first makes exact powers map to themselves. The nibble swap masks out each half, moves it, and ORs the halves together.
:::

## 2.9 Wrapper classes, boxing and `==`

Each primitive has a **wrapper class** in `java.lang`: `Byte`, `Short`, `Integer`, `Long`, `Float`, `Double`, `Character`, `Boolean`. Generic collections can only hold objects, so a `List<Integer>` holds `Integer` objects. Java converts automatically between the two: **autoboxing** (`int → Integer`) and **unboxing** (`Integer → int`).

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<Integer> list = new ArrayList<>();
        list.add(42);                              // autoboxing: Integer.valueOf(42)
        int first = list.get(0);                   // unboxing: intValue()

        Integer a = 127, b = 127;
        Integer c = 128, d = 128;
        System.out.println(a == b);                // true: cached object
        System.out.println(c == d);                // false: two different objects
        System.out.println(c.equals(d));           // true: same value
        System.out.println(c.intValue() == d);     // true: one side is primitive, so == compares values

        Integer missing = null;
        try {
            int oops = missing;                    // unboxing null
            System.out.println(oops);
        } catch (NullPointerException e) {
            System.out.println("NullPointerException while unboxing");
        }

        System.out.println(Integer.parseInt("-123") + Integer.valueOf("77") + first);
        System.out.println(Integer.toString(255, 2) + " " + Integer.toHexString(255) + " " + Integer.parseInt("ff", 16));
        System.out.println(Long.MAX_VALUE + " " + Character.getNumericValue('7') + " " + Boolean.parseBoolean("TRUE"));
    }
}
```

- `Integer.valueOf` (used by autoboxing) returns **cached** objects for values from −128 to 127, so `==` happens to work for small values and fails for large ones. **Always compare wrapper objects with `equals`** (or unbox first).
- Unboxing `null` throws `NullPointerException`. This happens silently in code such as `int count = map.get(key);` when the key is missing.
- In a hot loop, boxing creates garbage objects: prefer `int[]` or `IntStream` to `List<Integer>` for large numeric data (Module 22).

:::quiz single
`Long x = 1000L, y = 1000L;` What does `x == y` evaluate to (on a standard JVM with default settings)?
- [ ] `true`, because the values are equal
- [x] `false`, because they are two distinct `Long` objects
- [ ] A compile error
- [ ] A `NullPointerException`
> `==` on references compares identity. Only −128…127 are guaranteed to be cached. Use `x.equals(y)` or `x.longValue() == y`.
:::

:::quiz multi
Which lines can throw `NullPointerException`?
- [x] `Integer n = null; int m = n;`
- [ ] `Integer n = null; Integer m = n;`
- [x] `Integer n = null; if (n == 5) {}`
- [ ] `Integer n = null; if (n == null) {}`
- [x] `Integer n = null; n++;`
> Comparing a wrapper with a primitive (`n == 5`) unboxes the wrapper. Copying or comparing references to `null` doesn't.
:::

:::exercise Parse with a default
Write `parseOr(String s, int fallback)` in class `Parse` that parses `s` as a decimal `int` (allowing surrounding spaces and a leading `+` or `-`) and returns `fallback` when `s` is `null`, empty, not a number, or out of `int` range.

```java starter
class Parse {
    static int parseOr(String s, int fallback) {
        return Integer.parseInt(s);
    }
}
```

```java solution
class Parse {
    static int parseOr(String s, int fallback) {
        if (s == null) {
            return fallback;
        }
        try {
            return Integer.parseInt(s.strip());
        } catch (NumberFormatException e) {
            return fallback;
        }
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("parseOr(\"42\", 0)", () -> Parse.parseOr("42", 0), 42);
        Check.eq("parseOr(\"  -7 \", 0)", () -> Parse.parseOr("  -7 ", 0), -7);
        Check.eq("parseOr(\"+15\", 0)", () -> Parse.parseOr("+15", 0), 15);
        Check.eq("parseOr(\"abc\", -1)", () -> Parse.parseOr("abc", -1), -1);
        Check.eq("parseOr(\"\", 9)", () -> Parse.parseOr("", 9), 9);
        Check.eq("parseOr(null, 9)", () -> Parse.parseOr(null, 9), 9);
        Check.eq("parseOr(\"3000000000\", 1)", () -> Parse.parseOr("3000000000", 1), 1);
        Check.eq("parseOr(\"12.5\", 1)", () -> Parse.parseOr("12.5", 1), 1);
        Check.done();
    }
}
```

**Line by line.** The `null` check comes first, because calling `strip()` on `null` would throw `NullPointerException`. `strip()` removes leading and trailing whitespace (it is Unicode-aware, unlike the older `trim()`). `Integer.parseInt` accepts an optional sign and decimal digits, and throws `NumberFormatException` for empty strings, non-digits and values outside the `int` range, so one `catch` covers every failure.
:::

## Challenge questions

**1.** A loop `for (byte b = 0; b < 200; b++)` never ends. Why?

:::answer Answer
A `byte` can't exceed 127. After 127, `b++` (which is `b = (byte) (b + 1)`) wraps to −128, so `b < 200` is always true. The comparison promotes `b` to `int`, but no `byte` value ever reaches 200. Use an `int` loop counter.
:::

**2.** Why does `System.out.println(0.1f + 0.2f == 0.3f);` print `true`, while the `double` version prints `false`?

:::answer Answer
Luck of rounding. In `float`, the nearest representable values of 0.1 and 0.2 happen to add (with rounding to the nearest `float`) to exactly the `float` nearest to 0.3. In `double`, the rounded sum lands one unit in the last place above the `double` nearest to 0.3. Neither type represents these decimals exactly; the lesson is still to compare with a tolerance and never to rely on exact equality of computed values.
:::

**3.** `Map<String, Integer> counts` is missing the key `"x"`. What happens with `int n = counts.get("x");` and how do you avoid it?

:::answer Answer
`get` returns `null` for a missing key, and assigning it to an `int` unboxes it, throwing `NullPointerException`. Use `counts.getOrDefault("x", 0)`, or keep the result as `Integer` and check for `null`, or use `counts.merge(key, 1, Integer::sum)` when counting (Module 10).
:::

**4.** Explain why `(int) (char) -1` is `65535` but `(int) (short) -1` is `-1`.

:::answer Answer
Both casts to a 16-bit type keep the low 16 bits of −1, which are all ones (`0xFFFF`). `char` is unsigned, so widening it to `int` zero-extends to 65535. `short` is signed, so widening sign-extends to `0xFFFFFFFF`, which is −1.
:::

## Module project: an exact money calculator

**Goal.** Build a small calculator for shopping receipts that never loses a cent. It reads lines of the form

```text
item <name> <quantity> <unit price>
discount <percent>
tax <percent>
```

and prints a receipt: one line per item with its subtotal, then the subtotal, the discount, the tax (applied after the discount), and the total, all to two decimal places with **banker's rounding** (`HALF_EVEN`) applied once per line and once for discount and tax. Use `BigDecimal` throughout; compare with what `double` would have given.

:::answer Full solution with line-by-line explanation
```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

class Main {
    static final BigDecimal HUNDRED = new BigDecimal("100");

    static BigDecimal money(BigDecimal x) {
        return x.setScale(2, RoundingMode.HALF_EVEN);
    }

    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        BigDecimal subtotal = BigDecimal.ZERO;
        BigDecimal discountPct = BigDecimal.ZERO;
        BigDecimal taxPct = BigDecimal.ZERO;
        double naive = 0.0;

        while (in.hasNext()) {
            String kind = in.next();
            switch (kind) {
                case "item" -> {
                    String name = in.next();
                    int qty = in.nextInt();
                    String priceText = in.next();
                    BigDecimal line = money(new BigDecimal(priceText).multiply(BigDecimal.valueOf(qty)));
                    subtotal = subtotal.add(line);
                    naive += qty * Double.parseDouble(priceText);
                    System.out.printf("%-12s %3d x %8s = %10s%n", name, qty, priceText, line);
                }
                case "discount" -> discountPct = new BigDecimal(in.next());
                case "tax" -> taxPct = new BigDecimal(in.next());
                default -> System.out.println("unknown line type: " + kind);
            }
        }

        BigDecimal discount = money(subtotal.multiply(discountPct).divide(HUNDRED));
        BigDecimal afterDiscount = subtotal.subtract(discount);
        BigDecimal tax = money(afterDiscount.multiply(taxPct).divide(HUNDRED));
        BigDecimal total = afterDiscount.add(tax);

        System.out.println("-".repeat(44));
        System.out.printf("%-30s %13s%n", "subtotal", subtotal);
        System.out.printf("%-30s %13s%n", "discount " + discountPct + "%", discount.negate());
        System.out.printf("%-30s %13s%n", "tax " + taxPct + "%", tax);
        System.out.printf("%-30s %13s%n", "TOTAL", total);

        double naiveTotal = naive * (1 - discountPct.doubleValue() / 100) * (1 + taxPct.doubleValue() / 100);
        System.out.println("double arithmetic would give " + naiveTotal);
    }
}
```

```stdin
item coffee 3 4.35
item bagel 2 2.10
item juice 1 3.99
item notebook 7 1.15
discount 10
tax 8.25
```

**The rounding helper.** `money` sets the scale to two decimal places with `HALF_EVEN`. Every amount that appears on the receipt passes through it exactly once, so the printed lines add up to the printed totals.

**Parsing.** `in.next()` reads the next whitespace-separated token. The `switch` uses **arrow labels** (Module 3): each case runs only its own block, with no fall-through. Prices stay as text until `new BigDecimal(priceText)`, so `4.35` is exactly four point three five.

**Line totals.** `BigDecimal.valueOf(qty)` turns the `int` quantity into a `BigDecimal`. Multiplying two decimals adds their scales (2 + 0), and `money` normalises the result.

**Discount and tax.** `divide(HUNDRED)` is exact here because dividing by 100 always terminates; in general you would pass a scale and rounding mode. The tax is computed on the discounted amount, as the specification says, and rounded once.

**The comparison line.** The `double` version accumulates binary rounding errors and prints a long tail of digits; the exact version prints cents. In finance, the rules for when and how to round are often set by law or contract, which is why `BigDecimal` makes you state the scale and rounding mode explicitly.

**Extensions.** Support per-item tax rates; print totals in another currency with `java.text.NumberFormat.getCurrencyInstance(Locale)`; split the bill between *n* people so the shares add up exactly (give the leftover cents to the first few people).
:::
