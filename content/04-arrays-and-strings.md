---
title: Arrays and Strings
part: Part I · Foundations
focus: ★★★ Core
time: 8 h
summary: Arrays as objects on the heap; creation, default values, length and bounds checking; array references and aliasing; copying (clone, Arrays.copyOf, System.arraycopy); the Arrays utility class (sort, binarySearch, fill, equals, toString, deepToString); multi-dimensional and jagged arrays; String immutability and the string pool; == versus equals; the essential String methods; StringBuilder and the cost of concatenation in loops; formatting, text blocks; chars, code points and Unicode. Project: a word-search puzzle solver and generator.
---

Arrays and strings are the first data structures every program needs. In Java both are **objects** living on the heap: an array variable holds a *reference* to the array, and a `String` variable holds a reference to an immutable string object. Understanding references now, before Module 5's classes, makes everything that follows easier: aliasing, copying, `==` versus `equals`, and why string concatenation in a loop is slow.

## 4.1 Arrays: creation, defaults and bounds

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        int[] scores = new int[5];                     // five zeros
        double[] weights = {0.2, 0.3, 0.5};            // initialiser
        String[] names = new String[3];                // three nulls
        boolean[] seen = new boolean[4];               // four falses
        char[] letters = {'j', 'a', 'v', 'a'};

        scores[0] = 90;
        scores[scores.length - 1] = 75;
        System.out.println(Arrays.toString(scores) + " length " + scores.length);
        System.out.println(Arrays.toString(weights) + " " + Arrays.toString(names) + " " + Arrays.toString(seen));
        System.out.println(new String(letters));
        System.out.println(scores);                    // type@hash, not the contents!

        try {
            scores[5] = 1;
        } catch (ArrayIndexOutOfBoundsException e) {
            System.out.println("caught: " + e.getMessage());
        }
        int[] empty = new int[0];                      // legal, and often useful
        System.out.println("empty has " + empty.length + " elements");
    }
}
```

- An array has a fixed **length**, chosen when it's created and available as the field `length` (not a method). Indices run from `0` to `length - 1`.
- New arrays are filled with **default values**: `0` for numbers, `false` for `boolean`, `'\u0000'` for `char` and `null` for references.
- **Every access is bounds-checked.** An index outside the range throws `ArrayIndexOutOfBoundsException` instead of silently reading or overwriting other memory, as C would.
- Printing an array directly prints its type and identity hash (`[I@1b6d3586`); use `Arrays.toString`.

:::quiz single
What does `new String[3]` contain?
- [ ] Three empty strings `""`
- [x] Three `null` references
- [ ] Nothing: its length is 0
- [ ] Three random strings
> Arrays of a reference type start full of `null`. Calling a method on one of those elements throws `NullPointerException`.
:::

## 4.2 Array references, aliasing and copying

An array variable holds a reference. Assigning it copies the **reference**, not the array, so both variables then refer to the same object: they are **aliases**.

:::mem Aliasing and copying an array
```java
int[] a = {1, 2, 3};
int[] b = a;
b[0] = 99;
int[] c = a.clone();
c[1] = 42;
a = null;
```
@ 1 | a refers to a new array object on the heap
stack main
  a : int[] -> #a1 *
heap
  #a1 : int[3] = 1 | 2 | 3
@ 2 | b = a copies the REFERENCE: both variables point at the same array
stack main
  a : int[] -> #a1
  b : int[] -> #a1 *
heap
  #a1 : int[3] = 1 | 2 | 3
@ 3 | a write through b is visible through a
stack main
  a : int[] -> #a1
  b : int[] -> #a1
heap
  #a1 : int[3] = 99 * | 2 | 3
@ 4 | clone() creates a NEW array with the same elements
stack main
  a : int[] -> #a1
  b : int[] -> #a1
  c : int[] -> #a2 *
heap
  #a1 : int[3] = 99 | 2 | 3
  #a2 : int[3] = 99 | 2 | 3 *
@ 5 | changing the copy leaves the original alone
stack main
  a : int[] -> #a1
  b : int[] -> #a1
  c : int[] -> #a2
heap
  #a1 : int[3] = 99 | 2 | 3
  #a2 : int[3] = 99 | 42 * | 3
@ 6 | a = null drops one reference; #a1 is still reachable through b, so it is NOT garbage
stack main
  a : int[] -> null *
  b : int[] -> #a1
  c : int[] -> #a2
heap
  #a1 : int[3] = 99 | 2 | 3
  #a2 : int[3] = 99 | 42 | 3
:::

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        int[] src = {5, 3, 8, 1, 9, 2};
        int[] full = src.clone();
        int[] firstThree = Arrays.copyOf(src, 3);
        int[] longer = Arrays.copyOf(src, 8);                 // padded with zeros
        int[] middle = Arrays.copyOfRange(src, 2, 5);         // indices 2, 3, 4
        int[] dest = new int[10];
        System.arraycopy(src, 0, dest, 4, src.length);        // (src, srcPos, dst, dstPos, length)
        System.out.println(Arrays.toString(full) + " " + Arrays.toString(firstThree));
        System.out.println(Arrays.toString(longer) + " " + Arrays.toString(middle));
        System.out.println(Arrays.toString(dest));

        System.out.println(src == full);                      // false: different objects
        System.out.println(src.equals(full));                 // false: arrays don't override equals!
        System.out.println(Arrays.equals(src, full));         // true: compares contents

        StringBuilder[] boxes = {new StringBuilder("x")};
        StringBuilder[] shallow = boxes.clone();
        shallow[0].append("y");                               // same StringBuilder object
        System.out.println(boxes[0]);                         // xy: the copy is shallow
    }
}
```

- `clone()`, `Arrays.copyOf`, `Arrays.copyOfRange` and `System.arraycopy` all make **shallow** copies: an array of references gets new slots pointing to the *same* objects.
- `System.arraycopy` handles overlapping ranges in the same array correctly, as if it copied through a temporary.
- Arrays don't override `equals`: `a.equals(b)` is the same as `a == b`. Use `Arrays.equals`, and `Arrays.deepEquals` for nested arrays.

:::quiz multi
After `int[] a = {1, 2}; int[] b = a; int[] c = Arrays.copyOf(a, 2); b[1] = 7;`, which are true?
- [x] `a[1] == 7`
- [ ] `c[1] == 7`
- [x] `a == b`
- [ ] `a == c`
- [x] `Arrays.equals(a, new int[] {1, 7})`
> `b` is an alias of `a`, so the write is visible through `a`. `c` is a separate copy taken before the write.
:::

:::exercise Rotate an array
Write `rotate(int[] a, int k)` in class `Rot` that rotates the array **in place** to the right by `k` positions (`{1,2,3,4,5}` rotated by 2 becomes `{4,5,1,2,3}`). `k` may be larger than the length or negative (rotate left). Use the triple-reversal trick: reverse all, then reverse the first `k` and the rest.

```java starter
class Rot {
    static void rotate(int[] a, int k) {
    }
}
```

```java solution
class Rot {
    static void rotate(int[] a, int k) {
        int n = a.length;
        if (n == 0) {
            return;
        }
        k = Math.floorMod(k, n);
        reverse(a, 0, n - 1);
        reverse(a, 0, k - 1);
        reverse(a, k, n - 1);
    }

    private static void reverse(int[] a, int i, int j) {
        while (i < j) {
            int t = a[i];
            a[i++] = a[j];
            a[j--] = t;
        }
    }
}
```

```java tests
import java.util.Arrays;

class Main {
    static int[] rot(int[] a, int k) {
        int[] c = a.clone();
        Rot.rotate(c, k);
        return c;
    }

    public static void main(String[] args) {
        Check.eq("rotate {1..5} by 2", () -> rot(new int[] {1, 2, 3, 4, 5}, 2), new int[] {4, 5, 1, 2, 3});
        Check.eq("rotate {1..5} by 7", () -> rot(new int[] {1, 2, 3, 4, 5}, 7), new int[] {4, 5, 1, 2, 3});
        Check.eq("rotate {1..5} by -1", () -> rot(new int[] {1, 2, 3, 4, 5}, -1), new int[] {2, 3, 4, 5, 1});
        Check.eq("rotate {1,2} by 0", () -> rot(new int[] {1, 2}, 0), new int[] {1, 2});
        Check.eq("rotate {} by 3", () -> rot(new int[] {}, 3), new int[] {});
        Check.ok("rotation is in place", () -> { int[] a = {1, 2, 3}; int[] same = a; Rot.rotate(a, 1); return same == a && Arrays.equals(a, new int[] {3, 1, 2}); });
        Check.done();
    }
}
```

**Line by line.** `Math.floorMod(k, n)` maps any `k` (negative, or larger than `n`) to `0..n-1`; rotating by `n` is the identity. Reversing the whole array puts the last `k` elements at the front but backwards; reversing each part again puts both parts in the right order. Each reversal swaps pairs moving inward, so the method uses O(1) extra memory and O(n) time. `a[i++] = a[j]` uses `i` and then increments it. The helper is `private`: it's an internal detail of `Rot` (Module 5).
:::

## 4.3 The Arrays utility class

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        int[] data = {42, 7, 19, 3, 88, 7, 25};
        Arrays.sort(data);                                    // dual-pivot quicksort for primitives
        System.out.println(Arrays.toString(data));
        System.out.println("index of 19: " + Arrays.binarySearch(data, 19));
        System.out.println("search for 20: " + Arrays.binarySearch(data, 20));   // -(insertion point) - 1

        String[] words = {"pear", "Apple", "fig", "banana"};
        Arrays.sort(words);                                   // natural order: uppercase before lowercase
        System.out.println(Arrays.toString(words));
        Arrays.sort(words, String.CASE_INSENSITIVE_ORDER);
        System.out.println(Arrays.toString(words));

        int[] filled = new int[5];
        Arrays.fill(filled, -1);
        Arrays.setAll(filled, i -> i * i);                    // squares
        System.out.println(Arrays.toString(filled));
        System.out.println(Arrays.stream(data).sum() + " " + Arrays.stream(data).max().getAsInt());
        System.out.println(Arrays.mismatch(new int[] {1, 2, 3}, new int[] {1, 2, 4}) + " "
                + Arrays.compare(new int[] {1, 2}, new int[] {1, 3}));
        System.out.println(Arrays.hashCode(new int[] {1, 2}) == Arrays.hashCode(new int[] {1, 2}));
    }
}
```

- `Arrays.sort` sorts primitives with a tuned dual-pivot quicksort (O(n log n) on average, not stable, which doesn't matter for primitives) and objects with **TimSort** (stable, O(n log n) worst case, very fast on partly sorted data).
- `binarySearch` requires a sorted array. If the key is absent, it returns `-(insertionPoint) - 1`, a negative number that also tells you where the key would go.
- `Arrays.asList`, `Arrays.stream` and `List.of` connect arrays to collections and streams (Modules 10 and 12).

:::widget sortviz alg=insertion n=24
:::

:::quiz single
`Arrays.binarySearch(new int[] {1, 3, 5, 7}, 4)` returns…
- [ ] `-1`
- [x] `-3`
- [ ] `2`
- [ ] It throws because 4 is missing
> 4 would be inserted at index 2, so the result is −2 − 1 = −3. The insertion point is recovered as `-(result + 1)`.
:::

:::exercise Merge two sorted arrays
Write `merge(int[] a, int[] b)` in class `Merge` that returns a new sorted array containing all elements of the sorted arrays `a` and `b`, in O(n + m) time, without calling `Arrays.sort`.

```java starter
class Merge {
    static int[] merge(int[] a, int[] b) {
        return new int[0];
    }
}
```

```java solution
class Merge {
    static int[] merge(int[] a, int[] b) {
        int[] out = new int[a.length + b.length];
        int i = 0, j = 0, k = 0;
        while (i < a.length && j < b.length) {
            out[k++] = a[i] <= b[j] ? a[i++] : b[j++];
        }
        while (i < a.length) {
            out[k++] = a[i++];
        }
        while (j < b.length) {
            out[k++] = b[j++];
        }
        return out;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("merge({1,4,9}, {2,3,10})", () -> Merge.merge(new int[] {1, 4, 9}, new int[] {2, 3, 10}), new int[] {1, 2, 3, 4, 9, 10});
        Check.eq("merge({}, {5})", () -> Merge.merge(new int[] {}, new int[] {5}), new int[] {5});
        Check.eq("merge({1,1}, {1})", () -> Merge.merge(new int[] {1, 1}, new int[] {1}), new int[] {1, 1, 1});
        Check.eq("merge({-5, 0}, {})", () -> Merge.merge(new int[] {-5, 0}, new int[] {}), new int[] {-5, 0});
        Check.ok("large inputs", () -> {
            int[] a = new int[100_000], b = new int[100_000];
            for (int i = 0; i < a.length; i++) { a[i] = 2 * i; b[i] = 2 * i + 1; }
            int[] m = Merge.merge(a, b);
            for (int i = 0; i < m.length; i++) { if (m[i] != i) return false; }
            return true;
        });
        Check.done();
    }
}
```

**Line by line.** Three indices walk the two inputs and the output. While both inputs have elements left, the smaller front element is copied; `a[i] <= b[j]` (rather than `<`) takes from `a` first on ties, which keeps the merge **stable**. When one input runs out, the remaining loop copies the rest of the other; only one of the two final loops does any work. This is the core step of merge sort (Module 18).
:::

## 4.4 Multi-dimensional and jagged arrays

Java has no true 2-D arrays: a `double[][]` is an **array of references to arrays**. Rows can therefore have different lengths ("jagged" arrays), and each row is a separate object.

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        int[][] grid = new int[3][4];                   // 3 rows of 4 zeros
        grid[1][2] = 7;
        System.out.println(Arrays.deepToString(grid));

        int[][] triangle = new int[5][];                // rows not yet created
        for (int r = 0; r < triangle.length; r++) {
            triangle[r] = new int[r + 1];
            triangle[r][0] = triangle[r][r] = 1;
            for (int c = 1; c < r; c++) {
                triangle[r][c] = triangle[r - 1][c - 1] + triangle[r - 1][c];
            }
        }
        for (int[] row : triangle) {
            System.out.println(Arrays.toString(row));
        }

        double[][] m = {{1, 2}, {3, 4}};
        double[][] shallow = m.clone();
        shallow[0][0] = 100;                            // shares row objects!
        System.out.println(m[0][0]);
        double[][] deep = new double[m.length][];
        for (int i = 0; i < m.length; i++) {
            deep[i] = m[i].clone();
        }
        deep[1][1] = -1;
        System.out.println(m[1][1] + " " + Arrays.deepToString(deep));
    }
}
```

**Loop order matters for speed.** Each row is a contiguous block of memory, so iterating row by row (`for r … for c … a[r][c]`) walks memory sequentially and uses the CPU cache well; iterating column by column jumps between row objects. For large numeric matrices, a single flat `double[rows * cols]` indexed as `a[r * cols + c]` is faster still (Module 22).

:::widget cachesim rows=8 cols=16
:::

:::exercise Transpose and multiply
Write in class `Mat`:

- `transpose(double[][] a)`: a new matrix with rows and columns swapped (`a` is rectangular, possibly 0 rows);
- `multiply(double[][] a, double[][] b)`: the matrix product, throwing `IllegalArgumentException` if the inner dimensions don't match. Use the i-k-j loop order for cache-friendly access.

```java starter
class Mat {
    static double[][] transpose(double[][] a) {
        return a;
    }

    static double[][] multiply(double[][] a, double[][] b) {
        return a;
    }
}
```

```java solution
class Mat {
    static double[][] transpose(double[][] a) {
        int rows = a.length, cols = rows == 0 ? 0 : a[0].length;
        double[][] t = new double[cols][rows];
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                t[c][r] = a[r][c];
            }
        }
        return t;
    }

    static double[][] multiply(double[][] a, double[][] b) {
        int n = a.length, m = b.length, p = m == 0 ? 0 : b[0].length;
        for (double[] row : a) {
            if (row.length != m) {
                throw new IllegalArgumentException("inner dimensions differ: " + row.length + " vs " + m);
            }
        }
        double[][] c = new double[n][p];
        for (int i = 0; i < n; i++) {
            for (int k = 0; k < m; k++) {
                double aik = a[i][k];
                for (int j = 0; j < p; j++) {
                    c[i][j] += aik * b[k][j];
                }
            }
        }
        return c;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("transpose 2x3", () -> Mat.transpose(new double[][] {{1, 2, 3}, {4, 5, 6}}), new double[][] {{1, 4}, {2, 5}, {3, 6}});
        Check.eq("transpose of empty", () -> Mat.transpose(new double[0][0]).length, 0);
        Check.eq("multiply 2x2", () -> Mat.multiply(new double[][] {{1, 2}, {3, 4}}, new double[][] {{5, 6}, {7, 8}}), new double[][] {{19, 22}, {43, 50}});
        Check.eq("multiply 1x3 by 3x1", () -> Mat.multiply(new double[][] {{1, 2, 3}}, new double[][] {{4}, {5}, {6}}), new double[][] {{32}});
        Check.throwsEx("dimension mismatch", IllegalArgumentException.class, () -> Mat.multiply(new double[][] {{1, 2}}, new double[][] {{1, 2}}));
        Check.done();
    }
}
```

**Line by line.** `transpose` allocates `cols × rows` and copies `a[r][c]` to `t[c][r]`; the conditional handles a matrix with no rows, where `a[0]` would throw. `multiply` validates first, so a mismatch fails fast with a clear message. In the i-k-j order, the inner loop runs along row `k` of `b` and row `i` of `c`, both contiguous, and `a[i][k]` is loaded once into a local variable; the textbook i-j-k order walks down a *column* of `b`, touching a different row object every step. For large matrices the difference is several times in speed.
:::

## 4.5 Strings: immutable objects and the string pool

A `String` is an immutable sequence of UTF-16 `char`s. "Immutable" means no method ever changes a string: `toUpperCase`, `replace`, `concat` and `substring` all return **new** strings. That makes strings safe to share between variables, threads and hash tables.

```java
class Main {
    public static void main(String[] args) {
        String s = "Java";
        String upper = s.toUpperCase();
        System.out.println(s + " " + upper);           // s is unchanged

        String a = "hello";
        String b = "hello";                             // same literal: same pooled object
        String c = new String("hello");                 // a distinct object
        String d = "hel" + "lo";                        // constant expression: computed at compile time, pooled
        String part = "hel";
        String e = part + "lo";                         // computed at run time: a new object
        System.out.println((a == b) + " " + (a == c) + " " + (a == d) + " " + (a == e));
        System.out.println(a.equals(c) + " " + a.equals(e) + " " + (a == e.intern()));
        System.out.println("Hello".equalsIgnoreCase("HELLO") + " " + "apple".compareTo("banana"));

        String maybe = null;
        System.out.println("hello".equals(maybe));      // false, and no NullPointerException
        System.out.println(java.util.Objects.equals(maybe, null));
    }
}
```

- String **literals** are stored once in the **string pool** and shared, so `"hello" == "hello"` is `true`. Strings built at run time are new objects, so `==` (identity) gives misleading results. **Always compare strings with `equals`.**
- `"literal".equals(variable)` is null-safe; `variable.equals("literal")` throws if `variable` is `null`. `Objects.equals(a, b)` handles `null` on both sides.
- `compareTo` orders strings lexicographically by `char` value (negative, zero or positive), so uppercase letters sort before lowercase. For human-language ordering use `java.text.Collator`.

:::quiz single
Which comparison is the correct way to test whether two strings have the same characters?
- [ ] `s1 == s2`
- [x] `s1.equals(s2)`
- [ ] `s1.compareTo(s2) == true`
- [ ] `s1.hashCode() == s2.hashCode()`
> `==` compares references. Equal hash codes don't imply equal strings (different strings can collide). `compareTo` returns an `int`.
:::

:::quiz multi
Which statements about `String` are true?
- [x] `s.toUpperCase()` returns a new string and leaves `s` unchanged
- [x] Two identical string literals in the same program refer to the same object
- [ ] `s.concat("x")` appends to `s` in place
- [x] Because strings are immutable, they can be shared safely between threads
- [ ] `new String("a") == "a"` is `true`
> `new String(...)` always creates a distinct object, so `==` with the pooled literal is false.
:::

## 4.6 Essential String methods

```java
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        String s = "  The quick brown fox  ";
        String t = s.strip();
        System.out.println("[" + t + "] length " + t.length());
        System.out.println(t.charAt(4) + " " + t.indexOf("quick") + " " + t.indexOf('o') + " " + t.lastIndexOf('o') + " " + t.indexOf("cat"));
        System.out.println(t.substring(4, 9) + "|" + t.substring(10));        // [begin, end)
        System.out.println(t.contains("brown") + " " + t.startsWith("The") + " " + t.endsWith("fox"));
        System.out.println(t.replace('o', '0') + " | " + t.replace("quick", "slow"));
        System.out.println(t.toLowerCase() + " | " + t.toUpperCase());
        System.out.println(Arrays.toString(t.split(" ")) + " " + Arrays.toString("a,b,,c,".split(",")));
        System.out.println(String.join("-", "2026", "12", "20") + " " + "ab".repeat(3));
        System.out.println("".isEmpty() + " " + "   ".isBlank() + " " + "line1\nline2\n".lines().count());
        System.out.println(String.valueOf(3.5) + String.valueOf(true) + " " + "%d items".formatted(4));
        char[] cs = t.toCharArray();
        Arrays.sort(cs);
        System.out.println(new String(cs).strip());
    }
}
```

| Method | What it does |
|---|---|
| `length()`, `charAt(i)`, `isEmpty()`, `isBlank()` | size, one `char`, empty or whitespace-only |
| `indexOf(x)`, `lastIndexOf(x)`, `contains(x)` | search (−1 if absent) |
| `substring(begin, end)` | characters from `begin` up to, **not including**, `end` |
| `startsWith`, `endsWith`, `equals`, `equalsIgnoreCase`, `compareTo` | comparisons |
| `toUpperCase`, `toLowerCase`, `strip`, `trim`, `replace`, `repeat` | transformations (new strings) |
| `split(regex)`, `String.join(sep, …)`, `lines()` | splitting and joining |
| `String.valueOf(x)`, `formatted(...)`, `String.format(...)` | conversions and formatting |
| `chars()`, `codePoints()`, `toCharArray()` | access to the characters |

`split` takes a **regular expression** (Module 13), so `"a.b".split(".")` returns an empty array: `.` matches every character. Use `split("\\.")`. Trailing empty strings are dropped (`"a,b,,c,".split(",")` has four elements, not five).

:::exercise Palindromes and anagrams
Write in class `Words`:

- `isPalindrome(String s)`: true if `s` reads the same backwards, **ignoring case and non-letters** (`"A man, a plan, a canal: Panama"` is a palindrome);
- `areAnagrams(String a, String b)`: true if the two strings use the same letters the same number of times, ignoring case and non-letters.

```java starter
class Words {
    static boolean isPalindrome(String s) {
        return false;
    }

    static boolean areAnagrams(String a, String b) {
        return false;
    }
}
```

```java solution
class Words {
    static boolean isPalindrome(String s) {
        int i = 0, j = s.length() - 1;
        while (i < j) {
            char a = s.charAt(i), b = s.charAt(j);
            if (!Character.isLetter(a)) {
                i++;
            } else if (!Character.isLetter(b)) {
                j--;
            } else if (Character.toLowerCase(a) != Character.toLowerCase(b)) {
                return false;
            } else {
                i++;
                j--;
            }
        }
        return true;
    }

    static boolean areAnagrams(String a, String b) {
        int[] count = new int[26];
        for (char c : a.toLowerCase().toCharArray()) {
            if (c >= 'a' && c <= 'z') {
                count[c - 'a']++;
            }
        }
        for (char c : b.toLowerCase().toCharArray()) {
            if (c >= 'a' && c <= 'z') {
                count[c - 'a']--;
            }
        }
        for (int n : count) {
            if (n != 0) {
                return false;
            }
        }
        return true;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("racecar", () -> Words.isPalindrome("racecar"));
        Check.ok("A man, a plan, a canal: Panama", () -> Words.isPalindrome("A man, a plan, a canal: Panama"));
        Check.ok("\"Java\" is not", () -> !Words.isPalindrome("Java"));
        Check.ok("empty string", () -> Words.isPalindrome(""));
        Check.ok("!!", () -> Words.isPalindrome("!!"));
        Check.ok("listen / silent", () -> Words.areAnagrams("listen", "silent"));
        Check.ok("Dormitory / dirty room!", () -> Words.areAnagrams("Dormitory", "dirty room!"));
        Check.ok("aab / abb are not", () -> !Words.areAnagrams("aab", "abb"));
        Check.ok("abc / abcd are not", () -> !Words.areAnagrams("abc", "abcd"));
        Check.done();
    }
}
```

**Line by line.** `isPalindrome` walks two indices inward without building any new string, skipping non-letters on either side and comparing letters case-insensitively; it returns as soon as a mismatch appears. `areAnagrams` counts letters up for `a` and down for `b` in one 26-element array; the strings are anagrams exactly when every count ends at zero. This is O(n), better than sorting both strings, which is O(n log n). (Both methods treat only `a`–`z` as letters in the anagram test; Unicode-aware versions would use a `Map<Integer, Integer>` of code points.)
:::

## 4.7 StringBuilder and the cost of concatenation

Because strings are immutable, `s = s + x` in a loop creates a **new string every iteration**, copying all the characters so far. Building an n-character string this way costs O(n²). A `StringBuilder` is a mutable, growable character buffer: appending is amortised O(1).

```java
class Main {
    public static void main(String[] args) {
        int n = 20_000;

        long t0 = System.nanoTime();
        String slow = "";
        for (int i = 0; i < n; i++) {
            slow += i % 10;                       // copies the whole string each time
        }
        long t1 = System.nanoTime();

        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < n; i++) {
            sb.append(i % 10);
        }
        String fast = sb.toString();
        long t2 = System.nanoTime();

        System.out.printf("concatenation: %d ms, StringBuilder: %d ms, same result: %b%n",
                (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, slow.equals(fast));

        StringBuilder edit = new StringBuilder("Hello world");
        edit.insert(5, ",").append('!').replace(0, 5, "Goodbye").reverse();
        System.out.println(edit + " (length " + edit.length() + ")");
        edit.reverse().setCharAt(0, 'g');
        edit.deleteCharAt(edit.length() - 1).setLength(7);
        System.out.println(edit);
    }
}
```

- `StringBuilder` methods (`append`, `insert`, `delete`, `replace`, `reverse`) modify the builder and return it, so calls can be **chained**.
- A single expression like `"a" + x + "b" + y` is fine: the compiler turns it into one efficient concatenation. The problem is only repeated concatenation in a **loop**.
- `StringBuffer` is an older, synchronised version; prefer `StringBuilder`.

:::quiz single
Why is `s += x` inside a loop of n iterations slow for large n?
- [ ] Because `+=` on strings is a synchronised operation
- [x] Because each iteration creates a new string and copies all the previous characters, giving O(n²) total work
- [ ] Because strings are stored on the stack
- [ ] It isn't slow; the JIT removes the loop
> Immutability forces a full copy per iteration. `StringBuilder` grows its internal array geometrically, so appends are amortised O(1).
:::

:::exercise Run-length encoding
Write `encode(String s)` in class `Rle` that compresses runs of the same character as count followed by character (`"aaabccdddd"` → `"3a1b2c4d"`) and `decode(String s)` that reverses it (counts may have several digits, such as `"12x"`). Use `StringBuilder` for both.

```java starter
class Rle {
    static String encode(String s) {
        return s;
    }

    static String decode(String s) {
        return s;
    }
}
```

```java solution
class Rle {
    static String encode(String s) {
        StringBuilder out = new StringBuilder();
        int i = 0;
        while (i < s.length()) {
            char c = s.charAt(i);
            int j = i;
            while (j < s.length() && s.charAt(j) == c) {
                j++;
            }
            out.append(j - i).append(c);
            i = j;
        }
        return out.toString();
    }

    static String decode(String s) {
        StringBuilder out = new StringBuilder();
        int count = 0;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (Character.isDigit(c)) {
                count = count * 10 + (c - '0');
            } else {
                out.repeat(c, count);
                count = 0;
            }
        }
        return out.toString();
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("encode(\"aaabccdddd\")", () -> Rle.encode("aaabccdddd"), "3a1b2c4d");
        Check.eq("encode(\"\")", () -> Rle.encode(""), "");
        Check.eq("encode(\"xxxxxxxxxxxx\")", () -> Rle.encode("xxxxxxxxxxxx"), "12x");
        Check.eq("decode(\"3a1b2c4d\")", () -> Rle.decode("3a1b2c4d"), "aaabccdddd");
        Check.eq("decode(\"12x1y\")", () -> Rle.decode("12x1y"), "xxxxxxxxxxxxy");
        Check.eq("round trip", () -> Rle.decode(Rle.encode("Mississippi!!")), "Mississippi!!");
        Check.done();
    }
}
```

**Line by line.** `encode` finds each run with an inner loop that advances `j` while the character repeats; `j - i` is the run's length. Appending an `int` to a `StringBuilder` appends its decimal digits. `decode` accumulates a multi-digit count (`count * 10 + digit`) and, at each non-digit, appends that character `count` times with `StringBuilder.repeat` (Java 21), then resets the count. The format can't encode digits themselves as data, which a real codec would handle with an escape character.
:::

## 4.8 Characters, code points and text blocks

```java
class Main {
    public static void main(String[] args) {
        String word = "naïve café";
        int letters = 0, vowels = 0;
        for (char c : word.toCharArray()) {
            if (Character.isLetter(c)) {
                letters++;
            }
            if ("aeiouAEIOU".indexOf(c) >= 0) {
                vowels++;
            }
        }
        System.out.println(letters + " letters, " + vowels + " plain vowels");

        String emoji = "go 🚀 Java";
        System.out.println(emoji.length() + " chars vs " + emoji.codePointCount(0, emoji.length()) + " code points");
        StringBuilder rev = new StringBuilder(emoji).reverse();   // reverse() keeps surrogate pairs together
        System.out.println(rev);

        String json = """
            {
              "name": "Ada",
              "langs": ["Java", "Fortran"]
            }
            """;
        System.out.print(json);
        String oneLine = """
            This is a long sentence \
            written on two lines.""";
        System.out.println(oneLine);
    }
}
```

- `length()` counts UTF-16 **code units**. A character outside the Basic Multilingual Plane, such as 🚀 (U+1F680), takes two `char`s. Use `codePoints()` and `codePointCount` when you mean "characters" in the Unicode sense.
- In a text block, a `\` at the end of a line joins it to the next, and `\s` keeps a trailing space.

:::exercise Title case
Write `titleCase(String s)` in class `Fmt` that capitalises the first letter of every word and lowercases the rest, where words are separated by one or more spaces, preserving the spacing. Small words `a`, `an`, `the`, `of`, `and`, `in` stay lowercase unless they are the first word.

```java starter
class Fmt {
    static String titleCase(String s) {
        return s;
    }
}
```

```java solution
class Fmt {
    private static final String[] SMALL = {"a", "an", "the", "of", "and", "in"};

    private static boolean isSmall(String w) {
        for (String x : SMALL) {
            if (x.equals(w)) {
                return true;
            }
        }
        return false;
    }

    static String titleCase(String s) {
        StringBuilder out = new StringBuilder(s.length());
        boolean firstWord = true;
        int i = 0;
        while (i < s.length()) {
            if (s.charAt(i) == ' ') {
                out.append(' ');
                i++;
                continue;
            }
            int j = i;
            while (j < s.length() && s.charAt(j) != ' ') {
                j++;
            }
            String w = s.substring(i, j).toLowerCase();
            if (firstWord || !isSmall(w)) {
                w = Character.toUpperCase(w.charAt(0)) + w.substring(1);
            }
            out.append(w);
            firstWord = false;
            i = j;
        }
        return out.toString();
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("the lord of the rings", () -> Fmt.titleCase("the lord of the rings"), "The Lord of the Rings");
        Check.eq("JAVA AND fortran", () -> Fmt.titleCase("JAVA AND fortran"), "Java and Fortran");
        Check.eq("spacing kept", () -> Fmt.titleCase("  a  tale  "), "  A  Tale  ");
        Check.eq("empty", () -> Fmt.titleCase(""), "");
        Check.eq("single letter", () -> Fmt.titleCase("x"), "X");
        Check.done();
    }
}
```

**Line by line.** The loop copies each run of spaces unchanged, so spacing is preserved. For each word, `substring(i, j)` extracts it and lowercases it; then the first character is uppercased and joined with the rest unless the word is small and not the first. `SMALL` is a `private static final` array: a class-level constant (Module 5). A `Set<String>` would make `isSmall` O(1), which matters for longer lists (Module 10).
:::

## Challenge questions

**1.** Why does Java make `String` immutable? Give three concrete benefits.

:::answer Answer
(1) **Sharing and pooling:** literals can be stored once and shared, and `substring` results or hash-table keys can't be changed behind your back. (2) **Thread safety:** immutable objects can be read by many threads with no synchronisation. (3) **Security and correctness:** a string passed to a method that checks it (a file path, a class name, a permission) can't be modified after the check. (4) **Caching:** `String` caches its hash code, which makes it a fast `HashMap` key. The cost is that building strings piece by piece creates garbage, which `StringBuilder` addresses.
:::

**2.** `int[][] a = new int[1000][1000];` How many objects does this create, and why does it matter?

:::answer Answer
1001: one outer array of 1000 references, and 1000 row arrays of 1000 `int`s each. Each object has a header (12–16 bytes) and the rows are separate allocations that may not be adjacent in memory. For large numeric work, a flat `int[1_000_000]` is one object, uses slightly less memory, and gives perfectly sequential access, so libraries for linear algebra use flat arrays.
:::

**3.** A method receives `String[] parts` and does `parts = Arrays.copyOf(parts, parts.length + 1); parts[parts.length - 1] = "x";`. Why doesn't the caller see the new element?

:::answer Answer
Arrays have fixed length, so `copyOf` creates a new, longer array and the method re-points its own parameter at it. The caller's variable still refers to the original array. To "grow" an array for the caller, return the new one, or use an `ArrayList<String>`, which grows by itself (Module 10).
:::

## Module project: a word-search solver and generator

**Goal.** Given a grid of letters and a list of words, find each word in any of the 8 directions (horizontal, vertical, diagonal, forwards and backwards) and print its start position and direction, then print the grid with found letters in uppercase and others replaced by `.`. Then **generate** a new puzzle: place a list of words at random positions and directions in an empty grid (allowing overlaps that share the same letter), and fill the rest with random letters, using a seeded `Random`.

:::answer Full solution with line-by-line explanation
```java
import java.util.Arrays;
import java.util.Random;

class Main {
    static final int[] DR = {0, 0, 1, -1, 1, 1, -1, -1};
    static final int[] DC = {1, -1, 0, 0, 1, -1, 1, -1};
    static final String[] DIR_NAMES = {"E", "W", "S", "N", "SE", "SW", "NE", "NW"};

    /** Returns {row, col, dir} of the first match, or null. */
    static int[] find(char[][] g, String word) {
        for (int r = 0; r < g.length; r++) {
            for (int c = 0; c < g[r].length; c++) {
                for (int d = 0; d < 8; d++) {
                    if (fits(g, word, r, c, d, false)) {
                        return new int[] {r, c, d};
                    }
                }
            }
        }
        return null;
    }

    /** Checks (or, if place is true, writes) word at (r, c) in direction d. */
    static boolean fits(char[][] g, String word, int r, int c, int d, boolean place) {
        int endR = r + DR[d] * (word.length() - 1), endC = c + DC[d] * (word.length() - 1);
        if (endR < 0 || endR >= g.length || endC < 0 || endC >= g[0].length) {
            return false;
        }
        for (int i = 0; i < word.length(); i++) {
            char existing = g[r + DR[d] * i][c + DC[d] * i];
            char wanted = word.charAt(i);
            if (place ? existing != '.' && existing != wanted : Character.toLowerCase(existing) != wanted) {
                return false;
            }
        }
        if (place) {
            for (int i = 0; i < word.length(); i++) {
                g[r + DR[d] * i][c + DC[d] * i] = word.charAt(i);
            }
        }
        return true;
    }

    static void print(char[][] g) {
        for (char[] row : g) {
            StringBuilder sb = new StringBuilder();
            for (char ch : row) {
                sb.append(ch).append(' ');
            }
            System.out.println(sb.toString().stripTrailing());
        }
    }

    public static void main(String[] args) {
        String[] rows = {
            "txpdydjap",
            "kwvdbhdwh",
            "cewjvbset",
            "auvpmyaap",
            "tejaapcwh",
            "sulnzmlvk",
            "bqpkftadp",
            "bgxjfwsgn",
            "njavazsyp",
        };
        char[][] grid = new char[rows.length][];
        for (int i = 0; i < rows.length; i++) {
            grid[i] = rows[i].toCharArray();
        }
        String[] words = {"java", "stack", "queue", "hash", "map", "heap", "class", "lambda"};

        char[][] marked = new char[grid.length][grid[0].length];
        for (char[] row : marked) {
            Arrays.fill(row, '.');
        }
        for (String w : words) {
            int[] hit = find(grid, w);
            if (hit == null) {
                System.out.printf("%-7s not found%n", w);
                continue;
            }
            System.out.printf("%-7s at row %d, col %d, direction %s%n", w, hit[0], hit[1], DIR_NAMES[hit[2]]);
            for (int i = 0; i < w.length(); i++) {
                marked[hit[0] + DR[hit[2]] * i][hit[1] + DC[hit[2]] * i] = Character.toUpperCase(w.charAt(i));
            }
        }
        print(marked);

        System.out.println("\nGenerated puzzle:");
        Random rng = new Random(42);
        int size = 10;
        char[][] fresh = new char[size][size];
        for (char[] row : fresh) {
            Arrays.fill(row, '.');
        }
        String[] toPlace = {"object", "string", "thread", "module", "record", "switch", "array"};
        for (String w : toPlace) {
            boolean placed = false;
            for (int attempt = 0; attempt < 1000 && !placed; attempt++) {
                placed = fits(fresh, w, rng.nextInt(size), rng.nextInt(size), rng.nextInt(8), true);
            }
            System.out.println((placed ? "placed " : "could not place ") + w);
        }
        for (char[] row : fresh) {
            for (int c = 0; c < size; c++) {
                if (row[c] == '.') {
                    row[c] = (char) ('a' + rng.nextInt(26));
                }
            }
        }
        print(fresh);
        for (String w : toPlace) {
            System.out.print(w + (find(fresh, w) != null ? " ✓  " : " ✗  "));
        }
        System.out.println();
    }
}
```

**Directions as data.** The arrays `DR` and `DC` hold the row and column step for each of the 8 directions. One loop over `d` then replaces eight copies of nearly identical code, and `DIR_NAMES` gives each direction a label.

**`find`.** Three nested loops try every start cell and direction. The first match is returned as a small `int[]` holding row, column and direction, or `null` when the word is absent. (Module 7's records give a cleaner way to return several values.)

**`fits` does double duty.** It first computes where the word would end and rejects positions that run off the grid, so the letter loop never goes out of bounds. In search mode it compares lowercase letters. In place mode a cell is acceptable if it's empty (`'.'`) or already holds the same letter, which allows words to cross. Letters are written only after the whole word has been checked, so a failed placement leaves the grid untouched.

**Marking.** A second grid starts full of `'.'` (`Arrays.fill` on each row), and found words are copied into it in uppercase, which produces the answer key.

**Generation.** Each word gets up to 1000 random attempts; `placed` ends the loop early. Remaining empty cells get random letters. A final self-check runs the solver on the generated puzzle; the random filler can occasionally create a second, accidental occurrence, which doesn't break the puzzle.

**Extensions.** Read the grid and word list from standard input; report *all* occurrences, not just the first; place longer words first to improve the success rate; export the puzzle as an HTML table.
:::
