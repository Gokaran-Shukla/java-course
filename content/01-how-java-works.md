---
title: How Java Works
part: Part I · Foundations
focus: ★★★ Core
time: 7 h
summary: Your first Java programs and what happens when you run them. Classes and the main method; compiling to bytecode with javac and running it on the Java Virtual Machine; class files, the class loader, the bytecode verifier, the interpreter and the JIT compiler; reading compiler errors and stack traces; variables, printing and formatting; reading input and command-line arguments; jshell, JDK versions and the Java ecosystem. Project: a text-statistics tool that reads any text and reports counts and a letter-frequency histogram.
---

Java was designed in the early 1990s at Sun Microsystems around one promise: **write once, run anywhere**. A Java compiler doesn't produce machine code for your processor. It produces **bytecode**, instructions for an imaginary machine, the **Java Virtual Machine** (JVM). Every platform has its own JVM, and the JVM turns bytecode into fast native code while the program runs. Three decades later, Java runs banking systems, Android apps, big-data platforms such as Hadoop, Spark and Kafka, scientific codes, and much of the web's back end. This module shows you what a Java program is and what actually happens between typing it and seeing its output.

## 1.1 Your first program

```java
class Main {
    public static void main(String[] args) {
        System.out.println("Hello, world!");
        System.out.println("2 + 3 = " + (2 + 3));
    }
}
```

Press **▶ Run**. Line by line:

- `class Main { … }` declares a **class**. All Java code lives inside classes (or other types such as interfaces and records, Module 7).
- `public static void main(String[] args)` is the **entry point**. The JVM looks for exactly this signature:
  - `public`: callable from outside the class;
  - `static`: belongs to the class itself, so it can be called without creating an object;
  - `void`: returns nothing;
  - `String[] args`: the command-line arguments.
- `System.out.println(...)` prints a line. `System` is a class in the standard library, `out` is a static field holding a `PrintStream` connected to standard output, and `println` is a method of that stream.
- `"2 + 3 = " + (2 + 3)` joins a string and a number. The parentheses matter: without them, `"2 + 3 = " + 2 + 3` would join left to right and print `2 + 3 = 23`.

Statements end with `;`, blocks are enclosed in `{ }`, and Java is **case-sensitive** (`System` and `system` are different names).

:::note Running Java on your own computer
Save the program as `Main.java` and run `java Main.java`. Since Java 11, the `java` launcher compiles and runs a single source file in one step. For larger programs you compile first, `javac Main.java`, which writes `Main.class`, and then run `java Main`.
:::

:::note Java 25: compact source files
Since Java 25, a single-file program may skip the class declaration and use an instance `main` method, and the new `IO` class offers simple console methods:

```java norun
void main() {
    IO.println("Hello, world!");
}
```

This course writes full classes, because every real program has them and every Java version supports them.
:::

:::quiz single
What does this print? `System.out.println("Total: " + 4 + 5);`
- [ ] `Total: 9`
- [x] `Total: 45`
- [ ] It doesn't compile
- [ ] `Total: 4 + 5`
> `+` is evaluated left to right. `"Total: " + 4` is the string `"Total: 4"`, and adding `5` appends `"5"`. Write `"Total: " + (4 + 5)` to add first.
:::

:::quiz multi
Which statements about `public static void main(String[] args)` are true?
- [x] `static` means it can run without any object of the class being created
- [x] `args` holds the command-line arguments as strings
- [ ] It must return an `int` exit status, as in C
- [x] The JVM starts the program by calling it
- [ ] Its name can be anything as long as it is `public static`
> To end with a non-zero exit status, a Java program calls `System.exit(status)`. The method must be called `main`.
:::

:::exercise A personal greeting
Write a static method `greet(String name)` in a class `Greeter` that returns the string `"Hello, NAME!"`, with the name inserted. If the name is empty, return `"Hello, world!"`.

```java starter
class Greeter {
    static String greet(String name) {
        return "";
    }
}
```

```java solution
class Greeter {
    static String greet(String name) {
        if (name.isEmpty()) {
            return "Hello, world!";
        }
        return "Hello, " + name + "!";
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("greet(\"Ada\")", () -> Greeter.greet("Ada"), "Hello, Ada!");
        Check.eq("greet(\"Gokaran\")", () -> Greeter.greet("Gokaran"), "Hello, Gokaran!");
        Check.eq("greet(\"\")", () -> Greeter.greet(""), "Hello, world!");
        Check.done();
    }
}
```

**Line by line.** `static` lets the tests call `Greeter.greet(...)` without creating a `Greeter` object. `name.isEmpty()` is a method of `String` that is true for `""`. The second `return` builds the result with `+`, which joins strings. A `return` ends the method immediately, so the empty case never reaches the second line.
:::

## 1.2 From source code to a running program

Running a Java program involves two separate tools and a runtime:

:::flow What happens when you run a Java program
Main.java -> [javac] -> Main.class (bytecode) -> [class loader] -> [bytecode verifier] -> [interpreter] -> running program
hot methods -> [JIT compiler (C1, then C2)] -> native machine code
:::

1. **`javac`, the compiler,** checks your program against the rules of the language (syntax, types, definite assignment, accessibility) and translates each class into a **class file** containing **bytecode**: compact instructions for a stack machine, such as `iload` (push an int variable), `iadd` (add the top two values) and `invokevirtual` (call a method).
2. **The class loader** finds class files when they are first needed (your own classes and the standard library's, which live in the JDK's module image), and loads them into the JVM.
3. **The verifier** checks that the bytecode is well-formed and type-safe: it can't forge pointers, overflow the operand stack, or jump into the middle of an instruction. That is a big part of why Java programs can't crash the JVM the way a C program can crash a process.
4. **The interpreter** starts executing bytecode immediately.
5. **The JIT (just-in-time) compiler** watches which methods run often ("hot" code) and compiles them to optimised **native machine code**, first quickly (the C1 compiler) and then aggressively (the C2 compiler), using information gathered while the program runs. A long-running Java program therefore gets *faster* as it warms up.

You can look at bytecode with `javap -c`. For this method

```java norun
static int add(int a, int b) {
    return a + b;
}
```

`javap -c Main.class` prints

```jbc
static int add(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: ireturn
```

Load parameter 0, load parameter 1, add, return the int on top of the stack. Module 20 reads bytecode in depth.

**The JVM also manages memory.** You create objects with `new`, and the **garbage collector** reclaims them when nothing refers to them any more (Module 21). There is no `free`, no dangling pointer and no buffer overflow: an array index out of range throws an exception instead of corrupting memory.

:::quiz single
What does `javac` produce?
- [ ] Native machine code for your processor
- [x] Class files containing bytecode for the Java Virtual Machine
- [ ] A Windows `.exe` file
- [ ] Assembly language
> Bytecode is the same on every platform; the JVM on each platform runs it. Native code is produced later, at run time, by the JIT compiler (or ahead of time by special tools such as GraalVM Native Image).
:::

:::quiz multi
Which statements are true?
- [x] The JIT compiler compiles frequently executed methods to native code while the program runs
- [x] The bytecode verifier rejects class files that would break type safety
- [ ] A Java program must be recompiled for every operating system
- [x] The garbage collector frees objects that are no longer reachable
- [ ] Bytecode is interpreted forever; Java never runs native code
> "Compile once, run anywhere" works because class files are portable and each platform's JVM does the native work.
:::

## 1.3 Reading compiler errors and stack traces

Two kinds of errors will follow you everywhere: **compile-time errors**, reported by `javac` before the program runs, and **exceptions**, thrown while it runs. Learn to read both now.

```java error
class Main {
    public static void main(String[] args) {
        int count = 10
        System.out.println(count);
    }
}
```

Press ▶ Run. The compiler reports the **file and line**, a message (`';' expected`), and a caret `^` under the place where it noticed the problem. Fix the first error first: one mistake often causes several follow-on errors.

Type errors are caught too:

```java error
class Main {
    public static void main(String[] args) {
        int age = "forty";
        System.out.println(age);
    }
}
```

`incompatible types: String cannot be converted to int`. Java is **statically typed**: every variable has a type known at compile time, and the compiler checks every assignment.

At run time, problems become **exceptions**. An uncaught exception prints a **stack trace** and ends the program with a non-zero exit status:

```java error
class Main {
    static int average(int[] values) {
        int sum = 0;
        for (int v : values) {
            sum += v;
        }
        return sum / values.length;
    }

    public static void main(String[] args) {
        System.out.println(average(new int[] {2, 4, 6}));
        System.out.println(average(new int[] {}));
    }
}
```

Read a stack trace **from the top**: the first line names the exception (`java.lang.ArithmeticException: / by zero`), and each `at` line is one method call, innermost first, with the file and line number. Here `average` failed, called from `main`. The first line in *your* code is usually where to look.

:::quiz single
In a stack trace, which `at` line shows where the exception was thrown?
- [x] The first one, just below the exception's name
- [ ] The last one
- [ ] The one mentioning `main`
- [ ] The trace doesn't show it
> The trace lists the call stack from the innermost frame (where the exception happened) out to `main` (or to the thread's start).
:::

:::exercise Safe average
Write `average(int[] values)` in class `Stats` that returns the average as a `double`, or `0.0` for an empty array, avoiding both the division-by-zero exception and integer division.

```java starter
class Stats {
    static double average(int[] values) {
        int sum = 0;
        for (int v : values) {
            sum += v;
        }
        return sum / values.length;
    }
}
```

```java solution
class Stats {
    static double average(int[] values) {
        if (values.length == 0) {
            return 0.0;
        }
        long sum = 0;
        for (int v : values) {
            sum += v;
        }
        return (double) sum / values.length;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.close("average({1, 2})", () -> Stats.average(new int[] {1, 2}), 1.5, 1e-12);
        Check.close("average({2, 4, 6})", () -> Stats.average(new int[] {2, 4, 6}), 4.0, 1e-12);
        Check.close("average({})", () -> Stats.average(new int[] {}), 0.0, 1e-12);
        Check.close("average of two huge values", () -> Stats.average(new int[] {Integer.MAX_VALUE, Integer.MAX_VALUE}), 2147483647.0, 1e-6);
        Check.done();
    }
}
```

**Line by line.** The empty-array check comes first, so the division never sees zero. The starter's `sum / values.length` is **integer division** (`3 / 2` is `1`), so the solution casts: `(double) sum` converts the sum before dividing, which makes the division floating-point. The sum is a `long` because adding two large `int`s overflows (Module 2): the last test sums two copies of `Integer.MAX_VALUE`.
:::

## 1.4 Variables, values and printing

```java
class Main {
    public static void main(String[] args) {
        int year = 2026;                 // a whole number
        double pi = 3.141592653589793;   // a floating-point number
        boolean ready = true;
        char grade = 'A';                // a single UTF-16 character
        String name = "Ada Lovelace";    // a reference to a String object
        var count = 42;                  // var: the compiler infers int

        System.out.println(name + " was born in " + (year - 211));
        System.out.printf("pi to 4 places: %.4f, ready=%b, grade=%c, count=%d%n", pi, ready, grade, count);
        System.out.println(String.format("[%8s] [%-8s] [%08.3f]", "right", "left", pi));

        String poem = """
            Roses are red,
              indentation is kept,
            relative to the closing quotes.
            """;
        System.out.print(poem);
    }
}
```

- A **variable** has a type, a name and a value. `int`, `double`, `boolean` and `char` are **primitive types** (Module 2): the variable holds the value itself. `String` is a **reference type**: the variable holds a reference to an object on the heap (Module 5).
- `var` (Java 10) asks the compiler to infer the type from the initialiser. The variable is still statically typed: `count` is an `int` forever.
- `printf` and `String.format` use format specifiers: `%d` integer, `%f` floating-point (`%.4f`: 4 decimals), `%s` string, `%b` boolean, `%c` char, `%n` the platform's newline, widths such as `%8s` (right-aligned) and `%-8s` (left-aligned), and `%08.3f` (zero-padded).
- A **text block** (`"""`, Java 15) is a multi-line string. Indentation common to all lines (measured from the closing `"""`) is removed.
- `//` starts a comment to the end of the line; `/* … */` spans lines; `/** … */` is a Javadoc comment that documentation tools read.

:::quiz single
After `var x = 10;`, what is the type of `x`?
- [ ] It has no type until it is used
- [x] `int`, inferred from the initialiser, and fixed from then on
- [ ] `Object`
- [ ] `var` is a type that can hold anything
> `var` is local type inference, not dynamic typing. `x = "ten";` would still be a compile error.
:::

:::exercise Seconds to a clock
Write `format(int seconds)` in class `Clock` that returns a string `H:MM:SS`, with hours unpadded and minutes and seconds two digits, for example `3725` → `"1:02:05"` and `59` → `"0:00:59"`. Use `/`, `%` and `String.format`.

```java starter
class Clock {
    static String format(int seconds) {
        return "";
    }
}
```

```java solution
class Clock {
    static String format(int seconds) {
        int hours = seconds / 3600;
        int minutes = (seconds % 3600) / 60;
        int secs = seconds % 60;
        return String.format("%d:%02d:%02d", hours, minutes, secs);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("format(3725)", () -> Clock.format(3725), "1:02:05");
        Check.eq("format(59)", () -> Clock.format(59), "0:00:59");
        Check.eq("format(0)", () -> Clock.format(0), "0:00:00");
        Check.eq("format(86399)", () -> Clock.format(86399), "23:59:59");
        Check.eq("format(360000)", () -> Clock.format(360000), "100:00:00");
        Check.done();
    }
}
```

**Line by line.** Integer division `/` discards the remainder, so `seconds / 3600` is the number of whole hours. `seconds % 3600` is what's left after removing them, and dividing that by 60 gives whole minutes. `seconds % 60` is the leftover seconds. `%02d` prints an integer at least two characters wide, padded with zeros.
:::

## 1.5 Input: standard input and command-line arguments

Programs read data from **standard input** (the keyboard, a file redirected with `<`, or the "Program input" box under each runnable example) and from **command-line arguments**.

```java
import java.util.Scanner;

class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt();
        long total = 0;
        int max = Integer.MIN_VALUE;
        for (int i = 0; i < n; i++) {
            int x = in.nextInt();
            total += x;
            max = Math.max(max, x);
        }
        in.nextLine();                        // finish the line after the last number
        String label = in.nextLine();
        System.out.printf("%s: %d numbers, total %d, max %d%n", label, n, total, max);
        System.out.println("command-line arguments: " + args.length);
    }
}
```

```stdin
5
12 7 30 -4 18
weekly sales
```

- `import java.util.Scanner;` lets you write `Scanner` instead of the full name `java.util.Scanner`. Classes in `java.lang` (`String`, `System`, `Math`, `Integer`) are imported automatically.
- `new Scanner(System.in)` creates a scanner reading standard input. `nextInt()` reads the next whitespace-separated integer; `nextLine()` reads the rest of the current line.
- The extra `in.nextLine()` consumes the line break after the numbers. Forgetting it is the most common `Scanner` bug: the next `nextLine()` returns an empty string.
- For large inputs, `BufferedReader` is much faster than `Scanner` (Module 14).

:::exercise Sum the arguments
Write `sum(String[] args)` in class `Args` that returns the sum of all arguments that are valid integers, as a `long`, skipping any that aren't (such as `"abc"`). Use `Long.parseLong`, which throws `NumberFormatException` for invalid text, and catch it.

```java starter
class Args {
    static long sum(String[] args) {
        long total = 0;
        return total;
    }
}
```

```java solution
class Args {
    static long sum(String[] args) {
        long total = 0;
        for (String a : args) {
            try {
                total += Long.parseLong(a.trim());
            } catch (NumberFormatException e) {
                // not a number: skip it
            }
        }
        return total;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("sum({\"1\", \"2\", \"3\"})", () -> Args.sum(new String[] {"1", "2", "3"}), 6L);
        Check.eq("sum({\"10\", \"abc\", \"-4\"})", () -> Args.sum(new String[] {"10", "abc", "-4"}), 6L);
        Check.eq("sum({})", () -> Args.sum(new String[] {}), 0L);
        Check.eq("sum({\" 7 \", \"9999999999\"})", () -> Args.sum(new String[] {" 7 ", "9999999999"}), 10000000006L);
        Check.done();
    }
}
```

**Line by line.** The enhanced `for` loop visits each string. `trim()` removes surrounding spaces, so `" 7 "` parses. `Long.parseLong` converts text to a `long` and throws `NumberFormatException` for anything else; the `catch` block deliberately does nothing, which skips that argument. Exceptions are covered properly in Module 8; here they are a simple "try this, and if it fails do that".
:::

## 1.6 jshell, JDK versions and the ecosystem

**jshell** (Java 9) is an interactive shell: type expressions and see results immediately, without classes or `main`.

```text
$ jshell
jshell> 7 / 2
$1 ==> 3
jshell> 7 / 2.0
$2 ==> 3.5
jshell> "Java".repeat(3)
$3 ==> "JavaJavaJava"
jshell> /exit
```

**The JDK and the JVM.** The **JDK** (Java Development Kit) contains the compiler `javac`, the launcher `java`, tools such as `javap`, `jshell`, `jdb` (debugger), `jcmd` and `jfr` (diagnostics), and the standard library. Distributions (Eclipse Temurin, Oracle JDK, Amazon Corretto, Azul Zulu, Red Hat build of OpenJDK) all build from the open-source **OpenJDK** project.

**Versions.** A new Java version ships every six months, in March and September. Every two years one is a **long-term support (LTS)** release that vendors maintain for years: Java 17 (2021), 21 (2023) and **25 (2025)**. New features often arrive first as *preview* features, enabled with `--enable-preview`, before becoming permanent.

**The language and the platform.** "Java" is three things: the **language** (defined by the Java Language Specification), the **JVM** (defined by the JVM Specification), and the **standard library** (`java.base` and other modules). Other languages compile to JVM bytecode too, notably Kotlin, Scala and Clojure, and share the same libraries and runtime.

:::quiz multi
Which statements are true?
- [x] Java 25 is a long-term-support release
- [x] Kotlin and Scala programs also run on the JVM
- [ ] OpenJDK and Oracle JDK are unrelated code bases
- [x] jshell evaluates Java expressions interactively
- [ ] A new Java version is released once every five years
> Since Java 10 (2018) the release cadence has been every six months, with an LTS every two years since Java 17.
:::

:::exercise Count the vowels
Write `vowels(String s)` in class `Text` that counts the vowels `a e i o u` in a string, ignoring case. Use `toLowerCase()`, `charAt(i)` and a loop, or `indexOf`.

```java starter
class Text {
    static int vowels(String s) {
        return 0;
    }
}
```

```java solution
class Text {
    static int vowels(String s) {
        String lower = s.toLowerCase();
        int count = 0;
        for (int i = 0; i < lower.length(); i++) {
            char c = lower.charAt(i);
            if ("aeiou".indexOf(c) >= 0) {
                count++;
            }
        }
        return count;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("vowels(\"Java\")", () -> Text.vowels("Java"), 2);
        Check.eq("vowels(\"AEIOU xyz\")", () -> Text.vowels("AEIOU xyz"), 5);
        Check.eq("vowels(\"\")", () -> Text.vowels(""), 0);
        Check.eq("vowels(\"rhythm\")", () -> Text.vowels("rhythm"), 0);
        Check.eq("vowels(\"Write once, run anywhere\")", () -> Text.vowels("Write once, run anywhere"), 8);
        Check.done();
    }
}
```

**Line by line.** `toLowerCase()` returns a new string (strings are immutable, Module 4), so the comparison only needs lowercase vowels. `charAt(i)` returns the `char` at position `i`, from `0` to `length() - 1`. `"aeiou".indexOf(c)` returns the position of `c` in the vowel string, or `-1` if it isn't there, which is a compact membership test.
:::

## Challenge questions

**1.** Why can the same `Main.class` file run on Windows, Linux and macOS, while a compiled C program can't?

:::answer Answer
The class file contains bytecode for the JVM's abstract machine, not instructions for a particular processor or operating-system calling convention. Each platform has a JVM that understands the same bytecode format (defined by the JVM Specification) and implements the standard library on top of that platform's system calls. A C compiler instead emits the target's machine code and links against its system libraries, so the executable only runs where those match.
:::

**2.** A program prints `x = 10` when it should print `x = 7`, and contains the line `System.out.println("x = " + a + b);` with `a = 1` and `b = 0`. Explain.

:::answer Answer
String concatenation is evaluated left to right. `"x = " + a` gives `"x = 1"`, and `+ b` appends `"0"`, giving `"x = 10"`. The author meant `"x = " + (a + b)`, which would still print `x = 1` here; the intended `7` suggests different values, but the lesson is the same: once the left operand of `+` is a `String`, every following `+` is concatenation until parentheses change the order.
:::

**3.** What do you expect to happen to the speed of a CPU-heavy loop during the first second of a Java program's life, and why?

:::answer Answer
It speeds up. The loop starts in the interpreter. After it has run enough iterations, the JVM's profiling triggers JIT compilation, first by C1 (fast compile, moderate optimisation) and then by C2 (slower compile, aggressive optimisation using the gathered profile). Long loops can even switch to compiled code in the middle of running, through on-stack replacement. This warm-up is why Java benchmarks must run code many times before measuring (Module 22).
:::

## Module project: a text-statistics tool

**Goal.** Read any text from standard input and print:

- the number of lines, words and characters (like the Unix `wc` command);
- the longest word;
- a histogram of letter frequencies (case-insensitive, letters `a`–`z` only), with bars scaled so the most common letter gets 40 `#` characters, listing only letters that occur.

Use only what this module covered plus arrays: `Scanner` or reading line by line, `String` methods, loops and `printf`.

:::answer Full solution with line-by-line explanation
```java
import java.util.Scanner;

class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int lines = 0, words = 0, chars = 0;
        String longest = "";
        int[] counts = new int[26];

        while (in.hasNextLine()) {
            String line = in.nextLine();
            lines++;
            chars += line.length() + 1;              // +1 for the newline
            for (String w : line.trim().split("\\s+")) {
                if (w.isEmpty()) {
                    continue;
                }
                words++;
                String clean = w.replaceAll("[^A-Za-z']", "");
                if (clean.length() > longest.length()) {
                    longest = clean;
                }
            }
            for (int i = 0; i < line.length(); i++) {
                char c = Character.toLowerCase(line.charAt(i));
                if (c >= 'a' && c <= 'z') {
                    counts[c - 'a']++;
                }
            }
        }

        System.out.printf("lines: %d, words: %d, characters: %d%n", lines, words, chars);
        System.out.println("longest word: " + longest);

        int max = 0;
        for (int c : counts) {
            max = Math.max(max, c);
        }
        for (int i = 0; i < 26; i++) {
            if (counts[i] == 0) {
                continue;
            }
            int bar = (int) Math.round(40.0 * counts[i] / max);
            System.out.printf("%c %4d %s%n", (char) ('a' + i), counts[i], "#".repeat(bar));
        }
    }
}
```

```stdin
It was the best of times, it was the worst of times,
it was the age of wisdom, it was the age of foolishness,
it was the epoch of belief, it was the epoch of incredulity.
```

**Reading input.** `hasNextLine()` is true while input remains, so the loop processes every line, however many there are. `chars` adds one for each line's newline, as `wc -c` would count it.

**Words.** `line.trim().split("\\s+")` splits on runs of whitespace (a regular expression, Module 13). Trimming first avoids an empty first element when a line starts with spaces, and the `isEmpty` check skips the single empty string that an empty line produces. `replaceAll("[^A-Za-z']", "")` strips punctuation such as the comma in `times,` before comparing lengths, keeping apostrophes inside words.

**Letter counts.** An `int[26]` array has one counter per letter. `c - 'a'` converts a letter to an index from 0 to 25, because `char` values are numbers (their UTF-16 codes) and the letters are consecutive. `Character.toLowerCase` makes the count case-insensitive.

**The histogram.** The scale factor `40.0 * counts[i] / max` uses `40.0` so the arithmetic is floating-point; `Math.round` rounds to the nearest whole number of characters. `"#".repeat(bar)` builds the bar, and `(char) ('a' + i)` turns the index back into a letter for printing.

**Extensions.** Sort the histogram by frequency (Module 10), report the 10 most frequent words with a `HashMap<String, Integer>`, and read a file given as a command-line argument with `Files.readAllLines` (Module 14).
:::
