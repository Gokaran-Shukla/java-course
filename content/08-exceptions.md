---
title: Exceptions and Error Handling
part: Part II · Object-Oriented and Typed Design
focus: ★★★ Core
time: 8 h
summary: What happens when an exception is thrown and how the stack unwinds; the Throwable hierarchy, Error versus Exception; checked versus unchecked exceptions and the throws clause; try, catch, multi-catch and finally; try-with-resources, AutoCloseable and suppressed exceptions; writing custom exceptions; chaining causes; rethrowing, translating and wrapping; exceptions in overriding methods; designing APIs with exceptions, Optional and result types; fail-fast validation; assertions; common anti-patterns. Project: a robust CSV importer with line-level error reporting and resource cleanup.
---

Things go wrong: files are missing, input is malformed, networks drop, programs have bugs. Java's **exceptions** separate the code that detects a problem from the code that knows how to handle it, possibly many method calls away. This module explains exactly what happens when an exception is thrown, the difference between checked and unchecked exceptions, how to release resources reliably, and how to design error handling that helps rather than hides problems.

## 8.1 Throwing, catching and unwinding the stack

```java
class Main {
    static int parseAge(String text) {
        int age = Integer.parseInt(text);                 // may throw NumberFormatException
        if (age < 0 || age > 150) {
            throw new IllegalArgumentException("age out of range: " + age);
        }
        return age;
    }

    static double averageAge(String[] texts) {
        int sum = 0;
        for (String t : texts) {
            sum += parseAge(t);                           // an exception here leaves this method too
        }
        return (double) sum / texts.length;
    }

    public static void main(String[] args) {
        String[][] inputs = {{"30", "40"}, {"30", "forty"}, {"30", "-5"}};
        for (String[] in : inputs) {
            try {
                System.out.println("average: " + averageAge(in));
            } catch (NumberFormatException e) {
                System.out.println("not a number: " + e.getMessage());
            } catch (IllegalArgumentException e) {
                System.out.println("invalid: " + e.getMessage());
            } finally {
                System.out.println("  (finished one input)");
            }
        }
    }
}
```

When `throw` executes (or the JVM detects a problem, such as division by zero):

1. An exception **object** is created, recording the current **stack trace**.
2. The JVM looks for a matching `catch` in the current method; if there is none, the method ends immediately and its frame is popped, and the search continues in the caller. This is **stack unwinding**.
3. The first `catch` clause whose type matches (the exception's class or a superclass) handles it, and execution continues after that `try` statement.
4. If no method catches it, the thread dies and the stack trace is printed (for the main thread, the program exits with status 1).

`catch` clauses are tried **in order**, so specific types must come before general ones: `NumberFormatException` is a subclass of `IllegalArgumentException`, and the compiler rejects a catch that can never be reached. A **`finally`** block runs however the `try` ends: normally, by an exception, or by `return`, `break` or `continue`.

:::mem An exception unwinds the stack until a handler is found
```java
static int parseAge(String text) {
    return Integer.parseInt(text);
}
static int sum(String[] t) {
    return parseAge(t[0]) + parseAge(t[1]);
}
public static void main(String[] args) {
    try {
        int s = sum(new String[] {"30", "x"});
    } catch (NumberFormatException e) {
        System.out.println("bad");
    }
}
```
@ 9 | main calls sum inside a try block
stack main
  args : String[] -> #a0
stack sum
  t : String[] -> #a1 *
heap
  #a0 : String[0] = 
  #a1 : String[2] = "30" | "x"
@ 5 | the second parseAge("x") call is running when parseInt throws
stack main
  args : String[] -> #a0
stack sum
  t : String[] -> #a1
stack parseAge
  text : String = "x" *
heap
  #a0 : String[0] = 
  #a1 : String[2] = "30" | "x"
  #e1 : NumberFormatException = message="For input string: \"x\"" *
@ 2 | parseAge has no catch: its frame is popped and the exception continues upward
stack main
  args : String[] -> #a0
stack sum
  t : String[] -> #a1
heap
  #a0 : String[0] = 
  #a1 : String[2] = "30" | "x"
  #e1 : NumberFormatException = message="For input string: \"x\""
@ 5 | sum has no catch either: its frame is popped too; the pending addition never happens
stack main
  args : String[] -> #a0
heap
  #a0 : String[0] = 
  #a1 (garbage) : String[2] = "30" | "x"
  #e1 : NumberFormatException = message="For input string: \"x\""
@ 11 | main's catch matches: e refers to the exception object, and execution continues in the handler
stack main
  args : String[] -> #a0
  e : NumberFormatException -> #e1 *
heap
  #a0 : String[0] = 
  #a1 (garbage) : String[2] = "30" | "x"
  #e1 : NumberFormatException = message="For input string: \"x\""
:::

:::quiz single
A method has `try { return 1; } finally { System.out.println("cleanup"); }`. What happens?
- [ ] It returns 1 without printing
- [x] It prints `cleanup`, then returns 1
- [ ] Compile error: no code may follow a return
- [ ] It prints `cleanup` and returns nothing
> `finally` runs on every way out of the `try`, including `return`. (Don't `return` from inside `finally` itself: it would silently discard any exception in flight.)
:::

## 8.2 The Throwable hierarchy: checked and unchecked

```text
Throwable
├── Error                          serious JVM problems: don't catch
│   ├── OutOfMemoryError
│   ├── StackOverflowError
│   └── AssertionError
└── Exception                      CHECKED (except RuntimeException and its subclasses)
    ├── IOException
    │   ├── FileNotFoundException
    │   └── NoSuchFileException (java.nio.file)
    ├── InterruptedException
    ├── ReflectiveOperationException
    └── RuntimeException           UNCHECKED
        ├── NullPointerException
        ├── IllegalArgumentException
        │   └── NumberFormatException
        ├── IllegalStateException
        ├── IndexOutOfBoundsException
        ├── ArithmeticException
        ├── ClassCastException
        ├── UnsupportedOperationException
        ├── ConcurrentModificationException
        └── UncheckedIOException     wraps an IOException
```

- **Checked exceptions** (subclasses of `Exception` but not of `RuntimeException`) represent conditions a correct program should *expect and recover from*: a missing file, a network timeout. The compiler forces every method that may throw one either to **catch** it or to **declare** it with `throws`.
- **Unchecked exceptions** (`RuntimeException` and its subclasses) usually signal **programming errors**: a null where none is allowed, a bad index, an illegal argument. They needn't be declared.
- **`Error`s** signal problems the application normally can't handle (out of memory, stack overflow). Don't catch them except at the very top level to log and exit.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class Main {
    static String firstLine(Path p) throws IOException {      // declares the checked exception
        return Files.readAllLines(p).get(0);
    }

    static String firstLineOr(Path p, String fallback) {
        try {
            return firstLine(p);
        } catch (IOException e) {                             // handles it
            return fallback + " (" + e.getClass().getSimpleName() + ")";
        }
    }

    public static void main(String[] args) throws IOException {
        Path tmp = Files.createTempFile("demo", ".txt");
        Files.writeString(tmp, "hello\nworld\n");
        System.out.println(firstLine(tmp));
        System.out.println(firstLineOr(Path.of("/no/such/file.txt"), "missing"));
        Files.delete(tmp);
    }
}
```

Removing `throws IOException` from `firstLine` gives the compile error "unreported exception IOException; must be caught or declared to be thrown". That is the compiler enforcing the checked-exception contract.

:::quiz multi
Which exceptions are **checked**?
- [x] `IOException`
- [ ] `NullPointerException`
- [x] `InterruptedException`
- [ ] `IllegalArgumentException`
- [ ] `ArithmeticException`
- [x] `ClassNotFoundException`
> Everything under `RuntimeException` is unchecked. `ClassNotFoundException` extends `ReflectiveOperationException`, a checked exception.
:::

:::quiz single
Which exception type should a method throw when it is called with an argument that violates its documented contract (say, a negative size)?
- [ ] `Exception`
- [ ] A custom checked exception
- [x] `IllegalArgumentException`
- [ ] `Error`
> Contract violations are programming errors in the caller, so an unchecked, standard exception with a clear message is the convention. Use `IllegalStateException` when the object isn't in a state that allows the call, and `NullPointerException` (via `Objects.requireNonNull`) for forbidden nulls.
:::

:::exercise Validating input with standard exceptions
Write `static int[] parseVector(String s, int expectedLength)` in class `Vec` that parses a comma-separated list of integers such as `"3, -1, 4"`. Throw `NullPointerException` (with a message) if `s` is null, `IllegalArgumentException` if `expectedLength` is negative or the number of values differs from it, and let a malformed number surface as `NumberFormatException` but with a message saying **which position** was bad.

```java starter
class Vec {
    static int[] parseVector(String s, int expectedLength) {
        return new int[0];
    }
}
```

```java solution
import java.util.Objects;

class Vec {
    static int[] parseVector(String s, int expectedLength) {
        Objects.requireNonNull(s, "input string");
        if (expectedLength < 0) {
            throw new IllegalArgumentException("expectedLength < 0: " + expectedLength);
        }
        String[] parts = s.isBlank() ? new String[0] : s.split(",");
        if (parts.length != expectedLength) {
            throw new IllegalArgumentException("expected " + expectedLength + " values, got " + parts.length);
        }
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            try {
                v[i] = Integer.parseInt(parts[i].strip());
            } catch (NumberFormatException e) {
                throw new NumberFormatException("position " + i + ": '" + parts[i].strip() + "' is not an integer");
            }
        }
        return v;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("parse three", () -> Vec.parseVector("3, -1, 4", 3), new int[] {3, -1, 4});
        Check.eq("parse empty", () -> Vec.parseVector("  ", 0), new int[] {});
        Check.throwsEx("null input", NullPointerException.class, () -> Vec.parseVector(null, 1));
        Check.throwsEx("wrong length", IllegalArgumentException.class, () -> Vec.parseVector("1,2", 3));
        Check.throwsEx("negative length", IllegalArgumentException.class, () -> Vec.parseVector("1", -1));
        Check.throwsEx("bad number", NumberFormatException.class, () -> Vec.parseVector("1,x,3", 3));
        Check.ok("message names the position", () -> {
            try { Vec.parseVector("1, 2, oops", 3); return false; }
            catch (NumberFormatException e) { return e.getMessage().contains("position 2") && e.getMessage().contains("oops"); }
        });
        Check.done();
    }
}
```

**Line by line.** `Objects.requireNonNull` fails fast with a message naming the parameter. The length check runs before any parsing, so the caller gets the most basic error first. Each number is parsed in its own `try`, so the catch knows the position; it throws a **new** `NumberFormatException` with a more useful message (a subclass of `IllegalArgumentException`, so callers catching that still work). A blank string is treated as zero values, because `"".split(",")` would give one empty element.
:::

## 8.3 try-with-resources

Files, sockets, database connections and locks must be **released** whether or not an exception occurs. Any object implementing `AutoCloseable` can be managed by **try-with-resources**, which calls `close()` automatically, in reverse order of opening.

```java
class Resource implements AutoCloseable {
    private final String name;
    private final boolean failOnClose;

    Resource(String name, boolean failOnClose) {
        this.name = name;
        this.failOnClose = failOnClose;
        System.out.println("open " + name);
    }

    void use(boolean fail) {
        System.out.println("use " + name);
        if (fail) {
            throw new IllegalStateException("failure while using " + name);
        }
    }

    @Override
    public void close() {
        System.out.println("close " + name);
        if (failOnClose) {
            throw new IllegalStateException("failure while closing " + name);
        }
    }
}

class Main {
    public static void main(String[] args) {
        try (Resource a = new Resource("A", false);
             Resource b = new Resource("B", true)) {
            a.use(false);
            b.use(true);                             // primary exception
        } catch (IllegalStateException e) {
            System.out.println("caught: " + e.getMessage());
            for (Throwable s : e.getSuppressed()) {  // B's close() failure is attached, not lost
                System.out.println("  suppressed: " + s.getMessage());
            }
        }
    }
}
```

- Resources are closed in **reverse** order (`B`, then `A`) after the block ends, *before* any `catch` or `finally` of the same statement runs.
- If the block throws and `close()` also throws, the close exception is **suppressed**: attached to the primary exception (`getSuppressed()`) instead of replacing it. With the old `try`/`finally` pattern, the close exception would hide the original one.
- Java 9 allows existing effectively final variables in the header: `try (in; out) { … }`.

The pre-Java-7 way, shown only so you recognise it in older code:

```java norun
BufferedReader r = new BufferedReader(new FileReader(path));
try {
    return r.readLine();
} finally {
    r.close();        // may throw and hide an exception from readLine()
}
```

:::quiz single
In `try (A a = …; B b = …) { … }`, in which order are the resources closed?
- [ ] `a`, then `b`
- [x] `b`, then `a`
- [ ] In parallel
- [ ] Only the one that was used last
> Reverse order of creation, like nested blocks: the later resource may depend on the earlier one.
:::

:::exercise A resource that tracks open handles
Write `class Handle implements AutoCloseable` with a static counter of currently open handles: the constructor increments it (but throws `IllegalArgumentException`, without incrementing, if the name is blank), `close()` decrements it exactly once even if called twice, and `static int open()` returns the count. Then write `static int countLines(String... texts)` in class `Lines` that opens one `Handle` per text using try-with-resources and returns the total number of lines (split on `\n`), even when a later text is blank (the exception must propagate *and* all handles opened so far must be closed).

```java starter
class Handle implements AutoCloseable {
    Handle(String name) {
    }

    @Override
    public void close() {
    }

    static int open() {
        return 0;
    }
}

class Lines {
    static int countLines(String... texts) {
        return 0;
    }
}
```

```java solution
class Handle implements AutoCloseable {
    private static int open = 0;
    private boolean closed = false;

    Handle(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }
        open++;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            open--;
        }
    }

    static int open() {
        return open;
    }
}

class Lines {
    static int countLines(String... texts) {
        return count(texts, 0);
    }

    @SuppressWarnings("try")                  // h is used only for its open/close effect
    private static int count(String[] texts, int i) {
        if (i == texts.length) {
            return 0;
        }
        try (Handle h = new Handle(texts[i])) {
            return texts[i].split("\n", -1).length + count(texts, i + 1);
        }
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("counts lines", () -> Lines.countLines("a\nb", "c", "d\ne\nf"), 6);
        Check.eq("all handles closed after success", () -> Handle.open(), 0);
        Check.throwsEx("blank text propagates", IllegalArgumentException.class, () -> Lines.countLines("x", "y\nz", " "));
        Check.eq("all handles closed after failure", () -> Handle.open(), 0);
        Check.ok("close is idempotent", () -> { Handle h = new Handle("h"); h.close(); h.close(); return Handle.open() == 0; });
        Check.done();
    }
}
```

**Line by line.** The counter is incremented only after validation, so a failed constructor leaves nothing open (try-with-resources never calls `close` on a resource whose constructor threw). The `closed` flag makes `close` **idempotent**, as the `AutoCloseable` documentation recommends. `count` opens one handle per recursion level inside try-with-resources; when a deeper call throws, each level's `close` runs as the exception unwinds through it, so every handle is released. `javac -Xlint` warns when a resource is never used inside the block, so `@SuppressWarnings("try")` records that this one exists only for its open/close effect (Java 22 lets you write `Handle _ = …` instead). `split("\n", -1)` keeps trailing empty strings so a text ending in a newline counts its final empty line.
:::

## 8.4 Custom exceptions, chaining and translation

Define your own exception when callers need to **distinguish** a failure and react to it, or when it carries **extra data**.

```java
class InsufficientFundsException extends Exception {     // checked: callers must handle it
    private final long shortfallCents;

    InsufficientFundsException(String account, long shortfallCents) {
        super("account " + account + " is short by " + shortfallCents + " cents");
        this.shortfallCents = shortfallCents;
    }

    long shortfall() {
        return shortfallCents;
    }
}

class StorageException extends RuntimeException {        // unchecked, wraps lower-level causes
    StorageException(String message, Throwable cause) {
        super(message, cause);
    }
}

class Main {
    static void withdraw(String account, long balance, long amount) throws InsufficientFundsException {
        if (amount > balance) {
            throw new InsufficientFundsException(account, amount - balance);
        }
        System.out.println("withdrew " + amount + " from " + account);
    }

    static String loadConfig(String key) {
        try {
            return java.nio.file.Files.readString(java.nio.file.Path.of("/etc/nonexistent/" + key));
        } catch (java.io.IOException e) {
            throw new StorageException("cannot load config '" + key + "'", e);   // translate, keep the cause
        }
    }

    public static void main(String[] args) {
        try {
            withdraw("AC1", 5000, 2000);
            withdraw("AC1", 3000, 4500);
        } catch (InsufficientFundsException e) {
            System.out.println(e.getMessage() + "; ask for " + e.shortfall() + " more");
        }
        try {
            loadConfig("db.properties");
        } catch (StorageException e) {
            System.out.println(e.getMessage());
            System.out.println("  caused by " + e.getCause());
        }
    }
}
```

- Extend `Exception` for a checked exception or `RuntimeException` for an unchecked one. Provide constructors taking a message and a **cause**.
- `Throwable` implements `Serializable`, so `javac -Xlint:serial` asks every exception class for a `serialVersionUID`. The course's runner turns that warning off (`-Xlint:all,-serial`); in production code that serialises exceptions, declare `private static final long serialVersionUID = 1L;`.
- **Exception translation:** a higher layer catches a low-level exception (`IOException`) and throws one that makes sense at its own level of abstraction (`StorageException`), passing the original as the **cause**. Stack traces then show both, under `Caused by:`.
- **Never lose the cause.** `throw new StorageException(e.getMessage())` throws away the original stack trace.
- Prefer **standard exceptions** (`IllegalArgumentException`, `IllegalStateException`, `UnsupportedOperationException`, `NoSuchElementException`) when they fit; everyone knows what they mean.

:::exercise A checked exception with data
Write a checked exception `ParseException` (extend `Exception`) with fields `line` and `column` (both `int`), accessors, and a message formatted as `"line L, column C: <detail>"`. Then write `static int[] position(String text, int offset)` in class `Pos` that returns `{line, column}` (both 1-based) of a character offset in a multi-line text, and `static void expectDigit(String text, int offset) throws ParseException` that throws a `ParseException` at that position if the character there isn't a digit.

```java starter
class ParseException extends Exception {
    ParseException(int line, int column, String detail) {
        super(detail);
    }
}

class Pos {
    static int[] position(String text, int offset) {
        return new int[] {1, 1};
    }

    static void expectDigit(String text, int offset) throws ParseException {
    }
}
```

```java solution
class ParseException extends Exception {
    private final int line;
    private final int column;

    ParseException(int line, int column, String detail) {
        super("line " + line + ", column " + column + ": " + detail);
        this.line = line;
        this.column = column;
    }

    int line() {
        return line;
    }

    int column() {
        return column;
    }
}

class Pos {
    static int[] position(String text, int offset) {
        int line = 1, col = 1;
        for (int i = 0; i < offset; i++) {
            if (text.charAt(i) == '\n') {
                line++;
                col = 1;
            } else {
                col++;
            }
        }
        return new int[] {line, col};
    }

    static void expectDigit(String text, int offset) throws ParseException {
        char c = text.charAt(offset);
        if (!Character.isDigit(c)) {
            int[] p = position(text, offset);
            throw new ParseException(p[0], p[1], "expected a digit but found '" + c + "'");
        }
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        String text = "abc\nde1\nx";
        Check.eq("position of 'a'", () -> Pos.position(text, 0), new int[] {1, 1});
        Check.eq("position of '1'", () -> Pos.position(text, 6), new int[] {2, 3});
        Check.eq("position of 'x'", () -> Pos.position(text, 8), new int[] {3, 1});
        Check.ok("digit passes", () -> { try { Pos.expectDigit(text, 6); return true; } catch (ParseException e) { return false; } });
        Check.ok("non-digit throws with position", () -> {
            try { Pos.expectDigit(text, 5); return false; }
            catch (ParseException e) { return e.line() == 2 && e.column() == 2 && e.getMessage().equals("line 2, column 2: expected a digit but found 'e'"); }
        });
        Check.ok("it is a checked exception", () -> !RuntimeException.class.isAssignableFrom(ParseException.class));
        Check.done();
    }
}
```

**Line by line.** The exception stores its data in `final` fields and builds the full message for `super`, so `getMessage()` and stack traces are informative without extra work. Because `ParseException` extends `Exception`, `expectDigit` must declare `throws ParseException`, and every caller must catch or declare it, as the tests do with `try`/`catch` inside the lambdas (a `BooleanSupplier` can't throw checked exceptions). `position` scans from the start, restarting the column after each newline.
:::

## 8.5 Exceptions and inheritance; checked exceptions and lambdas

An overriding method **may not throw broader checked exceptions** than the method it overrides (callers using the supertype wouldn't be prepared for them). It may throw fewer, narrower ones, or any unchecked exceptions.

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import java.util.function.Function;

interface Source {
    String read(String name) throws IOException;
}

class MemorySource implements Source {
    @Override
    public String read(String name) {                 // narrower: throws nothing checked
        return "content of " + name;
    }
}

class StrictSource implements Source {
    @Override
    public String read(String name) throws FileNotFoundException {   // a subclass of IOException: allowed
        throw new FileNotFoundException(name);
    }
}

class Main {
    @FunctionalInterface
    interface IOFunction<T, R> {
        R apply(T t) throws IOException;
    }

    static <T, R> Function<T, R> unchecked(IOFunction<T, R> f) {   // adapter for lambdas
        return t -> {
            try {
                return f.apply(t);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        };
    }

    public static void main(String[] args) {
        Source strict = new StrictSource();
        Source mem = new MemorySource();
        List<String> names = List.of("a.txt", "b.txt");
        System.out.println(names.stream().map(unchecked(mem::read)).toList());
        try {
            System.out.println(names.stream().map(unchecked(strict::read)).toList());
        } catch (UncheckedIOException e) {
            System.out.println("failed: " + e.getCause());
        }
    }
}
```

Standard functional interfaces such as `Function` don't declare checked exceptions, so a lambda that throws `IOException` can't be passed to `stream().map(...)` directly. The usual remedies are to handle the exception inside the lambda, or to wrap it in an unchecked exception such as `UncheckedIOException` (as the adapter does) and unwrap it outside.

:::quiz single
An interface method is declared `void save() throws IOException`. Which implementation does **not** compile?
- [ ] `public void save() { }`
- [ ] `public void save() throws FileNotFoundException { }`
- [x] `public void save() throws Exception { }`
- [ ] `public void save() throws IOException, IllegalStateException { }`
> `Exception` is broader than `IOException`. Unchecked exceptions such as `IllegalStateException` can always be listed or thrown.
:::

## 8.6 Designing error handling

**Exceptions, `Optional` or a result type?**

| Situation | Use |
|---|---|
| Caller passed invalid arguments (a bug) | unchecked exception, thrown early (`IllegalArgumentException`, `NullPointerException`) |
| An expected, recoverable failure the caller must think about | checked exception, or a sealed `Result` type (Module 7) |
| "Not found" is a normal outcome of a lookup | `Optional<T>` return value |
| Environmental failure deep in a stack the caller can't fix locally | unchecked wrapper with a cause; handle at a boundary (request handler, main loop) |
| Internal invariant that can only fail through a bug in *this* code | `assert`, or `IllegalStateException` |

**Anti-patterns to avoid:**

```java norun
try { doWork(); } catch (Exception e) { }                     // 1. swallowing: the failure vanishes

try { doWork(); } catch (Exception e) { e.printStackTrace(); } // 2. "log and continue" with broken state

catch (IOException e) { throw new RuntimeException(e.getMessage()); }  // 3. losing the cause and stack trace

try { return list.get(i); } catch (IndexOutOfBoundsException e) { return null; }  // 4. exceptions for control flow

catch (Throwable t) { … }                                     // 5. catching Errors (OutOfMemoryError…)
```

**Good practices:**

- **Fail fast:** validate arguments at the start of public methods and constructors, with messages that name the bad value.
- **Catch at the right level:** where you can do something useful (retry, use a default, report to the user), usually at a boundary, not in every method.
- **Keep objects consistent:** if a method throws, the object should be unchanged if possible (**failure atomicity**): check everything before modifying anything, or work on a copy.
- **Exceptions are not free:** creating one fills in a stack trace, so don't use them for ordinary control flow in hot loops.

:::quiz multi
Which are anti-patterns?
- [x] `catch (Exception e) {}` with an empty body
- [ ] `catch (FileNotFoundException e) { return Optional.empty(); }` in a lookup method
- [x] `throw new RuntimeException("failed")` inside a `catch` that ignores the caught exception
- [x] Catching `OutOfMemoryError` to continue processing
- [ ] Re-throwing as a domain-specific exception with the original as the cause
> Translating a "file absent" failure into an empty `Optional` can be perfectly reasonable when absence is a normal outcome.
:::

:::exercise Failure atomicity
Write `class Inventory` with a private `Map<String, Integer>` of stock levels, `add(String sku, int qty)` (qty > 0, else `IllegalArgumentException`) and `removeAll(Map<String, Integer> order)` that removes every line of an order, but **either removes all lines or none**: if any SKU is unknown (`NoSuchElementException`) or has too little stock (`IllegalStateException`), throw and leave the inventory unchanged. Add `int stock(String sku)` (0 if unknown).

```java starter
import java.util.Map;

class Inventory {
    void add(String sku, int qty) {
    }

    void removeAll(Map<String, Integer> order) {
    }

    int stock(String sku) {
        return 0;
    }
}
```

```java solution
import java.util.HashMap;
import java.util.Map;
import java.util.NoSuchElementException;

class Inventory {
    private final Map<String, Integer> stock = new HashMap<>();

    void add(String sku, int qty) {
        if (qty <= 0) {
            throw new IllegalArgumentException("quantity must be positive: " + qty);
        }
        stock.merge(sku, qty, Integer::sum);
    }

    void removeAll(Map<String, Integer> order) {
        for (Map.Entry<String, Integer> line : order.entrySet()) {     // phase 1: check everything
            Integer have = stock.get(line.getKey());
            if (have == null) {
                throw new NoSuchElementException("unknown SKU " + line.getKey());
            }
            if (line.getValue() <= 0) {
                throw new IllegalArgumentException("bad quantity for " + line.getKey());
            }
            if (have < line.getValue()) {
                throw new IllegalStateException("only " + have + " of " + line.getKey());
            }
        }
        for (Map.Entry<String, Integer> line : order.entrySet()) {     // phase 2: can't fail
            stock.merge(line.getKey(), -line.getValue(), Integer::sum);
        }
    }

    int stock(String sku) {
        return stock.getOrDefault(sku, 0);
    }
}
```

```java tests
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.NoSuchElementException;

class Main {
    static Inventory sample() {
        Inventory inv = new Inventory();
        inv.add("apple", 10);
        inv.add("pear", 3);
        inv.add("apple", 5);
        return inv;
    }

    public static void main(String[] args) {
        Check.eq("add merges", () -> sample().stock("apple"), 15);
        Check.eq("successful order", () -> { Inventory i = sample(); i.removeAll(Map.of("apple", 4, "pear", 3)); return i.stock("apple") * 100 + i.stock("pear"); }, 1100);
        Check.throwsEx("bad quantity on add", IllegalArgumentException.class, () -> sample().add("kiwi", 0));
        Check.throwsEx("unknown SKU", NoSuchElementException.class, () -> sample().removeAll(Map.of("kiwi", 1)));
        Check.ok("insufficient stock leaves everything unchanged", () -> {
            Inventory i = sample();
            Map<String, Integer> order = new LinkedHashMap<>();
            order.put("apple", 2);
            order.put("pear", 9);
            try { i.removeAll(order); return false; }
            catch (IllegalStateException e) { return i.stock("apple") == 15 && i.stock("pear") == 3; }
        });
        Check.done();
    }
}
```

**Line by line.** `removeAll` works in two phases. The first validates every line without changing anything and throws at the first problem; the second applies the changes, and nothing in it can fail. That is the simplest route to failure atomicity: the order with too many pears would otherwise remove the apples first and leave the inventory half-updated. `Map.merge(key, value, Integer::sum)` adds to an existing count or inserts a new one; `getOrDefault` avoids a `null` for unknown items (Module 10).
:::

## Challenge questions

**1.** What does this method return, and why is it dangerous? `static int f() { try { throw new RuntimeException("boom"); } finally { return 42; } }`

:::answer Answer
It returns 42, and the `RuntimeException` disappears without a trace. A `return` (or `throw`, `break` or `continue`) inside `finally` overrides how the `try` block ended, discarding the exception in flight. `javac -Xlint` warns about it ("finally clause cannot complete normally"). Never leave a `finally` block abruptly.
:::

**2.** Why does the Java community argue about checked exceptions? Give one argument on each side.

:::answer Answer
**For:** they make recoverable failures part of the method's signature, so the compiler ensures callers consider them (you can't forget that opening a file can fail). **Against:** they compose poorly with lambdas and streams, encourage wrapping or swallowing just to satisfy the compiler, and leak implementation details through layers (a method's `throws SQLException` exposes that it uses a database). Most newer JVM languages (Kotlin, Scala) have no checked exceptions; modern Java APIs often use unchecked exceptions or result types, while keeping checked exceptions for I/O.
:::

**3.** A loop processes a million records and occasionally hits a bad one, which it handles with `try { … } catch (NumberFormatException e) { skip; }`. Profiling shows the exception handling is slow. Why, and what would you do?

:::answer Answer
Creating an exception captures the whole stack trace (`fillInStackTrace`), which walks the stack and allocates; for a cheap operation like parsing, that can dominate the cost when failures are frequent. Validate first (check characters before calling `parseInt`, or write a small parser that returns a sentinel or `OptionalInt`), so the common path never throws. Exceptions should be for exceptional cases, not for an expected 10% of the input.
:::

## Module project: a robust CSV importer

**Goal.** Import a CSV file of sensor readings (`station,timestamp,temperature,humidity`) and produce per-station statistics. The importer must:

- handle a missing file with a clear, checked exception translated into a user-facing error;
- report **every** bad line (wrong number of fields, unparsable numbers, out-of-range values, unknown station format) with its line number, and keep going;
- stop with an error if more than 20% of lines are bad;
- always close the file, even on failure (try-with-resources);
- print a summary per station: count, min, max and mean temperature, and the number of rejected lines by reason.

:::answer Full solution with line-by-line explanation
```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

record Reading(String station, String time, double temperature, double humidity) {}

final class BadLineException extends Exception {
    final int lineNo;
    final String reason;

    BadLineException(int lineNo, String reason, String detail) {
        super("line " + lineNo + ": " + reason + " (" + detail + ")");
        this.lineNo = lineNo;
        this.reason = reason;
    }
}

final class ImportFailedException extends RuntimeException {
    ImportFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class Importer {
    private final List<BadLineException> errors = new ArrayList<>();

    static Reading parse(int lineNo, String line) throws BadLineException {
        String[] f = line.split(",", -1);
        if (f.length != 4) {
            throw new BadLineException(lineNo, "field count", f.length + " fields");
        }
        String station = f[0].strip();
        if (!station.matches("[A-Z]{3}-\\d{2}")) {
            throw new BadLineException(lineNo, "station id", "'" + station + "'");
        }
        double t = number(lineNo, f[2], "temperature");
        double h = number(lineNo, f[3], "humidity");
        if (t < -90 || t > 60) {
            throw new BadLineException(lineNo, "temperature range", t + " °C");
        }
        if (h < 0 || h > 100) {
            throw new BadLineException(lineNo, "humidity range", h + " %");
        }
        return new Reading(station, f[1].strip(), t, h);
    }

    private static double number(int lineNo, String text, String what) throws BadLineException {
        try {
            return Double.parseDouble(text.strip());
        } catch (NumberFormatException e) {
            throw new BadLineException(lineNo, what + " format", "'" + text.strip() + "'");
        }
    }

    List<Reading> importFile(Path path) {
        List<Reading> readings = new ArrayList<>();
        int lineNo = 0;
        try (BufferedReader in = Files.newBufferedReader(path)) {
            String header = in.readLine();
            lineNo++;
            if (header == null || !header.strip().equals("station,timestamp,temperature,humidity")) {
                throw new ImportFailedException("unexpected header: " + header, null);
            }
            String line;
            while ((line = in.readLine()) != null) {
                lineNo++;
                if (line.isBlank()) {
                    continue;
                }
                try {
                    readings.add(parse(lineNo, line));
                } catch (BadLineException e) {
                    errors.add(e);
                }
            }
        } catch (NoSuchFileException e) {
            throw new ImportFailedException("file not found: " + path, e);
        } catch (IOException e) {
            throw new ImportFailedException("could not read " + path, e);
        }
        int total = readings.size() + errors.size();
        if (total > 0 && errors.size() * 5 > total) {
            throw new ImportFailedException(errors.size() + " of " + total + " lines are bad (more than 20%)", null);
        }
        return readings;
    }

    List<BadLineException> errors() {
        return errors;
    }
}

class Main {
    static Path writeSample() {
        try {
            Path p = Files.createTempFile("readings", ".csv");
            Files.writeString(p, """
                    station,timestamp,temperature,humidity
                    KAU-01,2026-12-20T08:00,22.5,61
                    KAU-01,2026-12-20T09:00,24.1,58
                    RUH-02,2026-12-20T08:00,14.0,30
                    RUH-02,2026-12-20T09:00,abc,29
                    KAU-01,2026-12-20T10:00,26.8,55
                    jed-3,2026-12-20T08:00,28.0,70
                    RUH-02,2026-12-20T10:00,17.2,27,extra
                    RUH-02,2026-12-20T11:00,19.9,25

                    KAU-01,2026-12-20T11:00,27.4,140
                    RUH-02,2026-12-20T12:00,21.3,22
                    KAU-01,2026-12-20T12:00,28.0,50
                    RUH-02,2026-12-20T13:00,22.0,21
                    KAU-01,2026-12-20T13:00,28.9,49
                    RUH-02,2026-12-20T14:00,22.6,20
                    """);
            return p;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = writeSample();
        Importer importer = new Importer();
        try {
            List<Reading> rs = importer.importFile(file);
            Map<String, double[]> stats = new TreeMap<>();     // station -> {count, min, max, sum}
            for (Reading r : rs) {
                double[] s = stats.computeIfAbsent(r.station(), k -> new double[] {0, Double.MAX_VALUE, -Double.MAX_VALUE, 0});
                s[0]++;
                s[1] = Math.min(s[1], r.temperature());
                s[2] = Math.max(s[2], r.temperature());
                s[3] += r.temperature();
            }
            System.out.println("Imported " + rs.size() + " readings");
            stats.forEach((st, s) -> System.out.printf("  %s: n=%d  min %.1f  max %.1f  mean %.2f °C%n", st, (int) s[0], s[1], s[2], s[3] / s[0]));
        } catch (ImportFailedException e) {
            System.out.println("IMPORT FAILED: " + e.getMessage());
            if (e.getCause() != null) {
                System.out.println("  cause: " + e.getCause());
            }
        } finally {
            Files.deleteIfExists(file);
        }
        System.out.println("Rejected lines: " + importer.errors().size());
        Map<String, Integer> byReason = new TreeMap<>();
        for (BadLineException e : importer.errors()) {
            System.out.println("  " + e.getMessage());
            byReason.merge(e.reason, 1, Integer::sum);
        }
        System.out.println("By reason: " + byReason);

        try {
            new Importer().importFile(Path.of("/does/not/exist.csv"));
        } catch (ImportFailedException e) {
            System.out.println("IMPORT FAILED: " + e.getMessage() + " (cause: " + e.getCause().getClass().getSimpleName() + ")");
        }
    }
}
```

**Two kinds of exceptions for two jobs.** `BadLineException` is checked: `parse` declares it, and the import loop *must* handle it, which it does by recording the error and moving on. `ImportFailedException` is unchecked: it ends the whole import, and `main` handles it at the top level. Each wraps its cause, so nothing is lost.

**Parsing one line.** `split(",", -1)` keeps empty trailing fields, so `"a,b,c,"` correctly reports 4 fields with an empty humidity. Validation goes from cheapest to most specific: field count, station format (a regular expression, Module 13), number formats (via a helper that converts `NumberFormatException` into a `BadLineException` naming the field), and finally physical ranges.

**Resource safety.** `Files.newBufferedReader` opens the file inside try-with-resources, so it is closed on every path: normal completion, a bad header, or an I/O error. `NoSuchFileException` is caught before the more general `IOException` and translated into a friendly message; both keep the original as the cause.

**The error budget.** After reading, the importer compares the error count with the total; `errors.size() * 5 > total` means "more than 20%" without floating-point arithmetic. The sample has 14 data lines and 4 bad ones (28%), so the import fails, but the report of rejected lines is still printed because the errors were collected along the way. Remove two bad lines from the sample to see the statistics instead.

**Statistics.** `TreeMap` keeps stations sorted; `computeIfAbsent` creates each station's accumulator on first use (Module 10); `merge` counts rejections by reason.

**`finally` for cleanup of the temporary file** runs whether the import succeeded or failed.

**Extensions.** Accept the file name and the error threshold as command-line arguments; write rejected lines to a separate `errors.csv`; parse timestamps with `java.time.LocalDateTime` and reject out-of-order readings (Module 13); process a directory of files in parallel (Module 24).
:::
