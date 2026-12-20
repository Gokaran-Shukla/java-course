---
title: Lambdas and Functional Interfaces
part: Part III · The Standard Library
focus: ★★★ Core
time: 8 h
summary: Behaviour as a value; lambda syntax and target typing; functional interfaces and @FunctionalInterface; the java.util.function catalogue (Function, Predicate, Consumer, Supplier, UnaryOperator, BinaryOperator and the primitive specialisations); the four kinds of method reference; capturing variables, effectively final and closures; this in lambdas versus anonymous classes; composing functions with andThen, compose, and, or, negate; higher-order functions, currying and partial application; laziness with Supplier; memoisation; Optional in depth; how lambdas are implemented with invokedynamic. Project: a composable validation library with error accumulation.
---

A **lambda expression** is a short way to write a piece of behaviour as a value: something you can store in a variable, pass to a method or return from one. Lambdas arrived in Java 8 and changed how Java is written: sorting with `list.sort((a, b) -> …)`, filtering with `removeIf`, iterating with `forEach`, and the whole Streams API (Module 12) rest on them. This module explains the type rules behind lambdas, the standard functional interfaces, method references, and how to build programs by composing small functions.

## 11.1 From anonymous classes to lambdas

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<String> words = new ArrayList<>(List.of("banana", "fig", "cherry", "kiwi"));

        words.sort(new Comparator<String>() {                 // Java 7: an anonymous class
            @Override
            public int compare(String a, String b) {
                return Integer.compare(a.length(), b.length());
            }
        });
        System.out.println(words);

        words.sort((String a, String b) -> Integer.compare(b.length(), a.length()));   // explicit types
        System.out.println(words);

        words.sort((a, b) -> a.compareTo(b));                  // types inferred from the target
        System.out.println(words);

        words.sort(Comparator.comparing(String::length));      // a method reference
        System.out.println(words);

        Runnable hello = () -> System.out.println("no parameters");
        hello.run();
        Comparator<String> byLastChar = (a, b) -> {            // a block body needs return
            char x = a.charAt(a.length() - 1), y = b.charAt(b.length() - 1);
            return Character.compare(x, y);
        };
        words.sort(byLastChar);
        System.out.println(words);
    }
}
```

**Syntax:** `(parameters) -> expression` or `(parameters) -> { statements; }`. Parentheses can be dropped for a single parameter without a type (`s -> s.length()`); parameter types can be written, inferred, or given as `var`.

A lambda has no type of its own: its type comes from the **target**, the functional interface expected at that position. The same text `(a, b) -> a.compareTo(b)` could be a `Comparator<String>` or a `BiFunction<String, String, Integer>`, depending on where it appears.

## 11.2 Functional interfaces

A **functional interface** has exactly **one abstract method** (default and static methods don't count). Any such interface can be the target of a lambda. The `@FunctionalInterface` annotation asks the compiler to check that it really has one.

```java
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.function.UnaryOperator;

@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A a, B b, C c);
}

class Main {
    public static void main(String[] args) {
        Function<String, Integer> length = s -> s.length();
        Predicate<Integer> isEven = n -> n % 2 == 0;
        Consumer<String> shout = s -> System.out.println(s.toUpperCase() + "!");
        Supplier<Double> random = () -> 4.0;                   // chosen by a fair die roll
        UnaryOperator<String> twice = s -> s + s;
        BinaryOperator<Integer> max = (a, b) -> a >= b ? a : b;
        BiFunction<String, Integer, String> repeat = (s, n) -> s.repeat(n);
        IntBinaryOperator mul = (a, b) -> a * b;               // primitive: no boxing
        ToIntFunction<String> vowels = s -> s.replaceAll("[^aeiou]", "").length();
        TriFunction<Integer, Integer, Integer, Integer> clamp = (x, lo, hi) -> Math.max(lo, Math.min(hi, x));

        System.out.println(length.apply("lambda") + " " + isEven.test(42) + " " + random.get());
        shout.accept("hello");
        System.out.println(twice.apply("ab") + " " + max.apply(3, 9) + " " + repeat.apply("-", 5));
        System.out.println(mul.applyAsInt(6, 7) + " " + vowels.applyAsInt("functional") + " " + clamp.apply(15, 0, 10));
    }
}
```

| Interface | Method | Shape | Typical use |
|---|---|---|---|
| `Function<T,R>` | `R apply(T)` | T → R | transform (`map`) |
| `BiFunction<T,U,R>` | `R apply(T,U)` | (T, U) → R | combine two values |
| `UnaryOperator<T>` | `T apply(T)` | T → T | modify (`replaceAll`) |
| `BinaryOperator<T>` | `T apply(T,T)` | (T, T) → T | reduce (`merge`, `reduce`) |
| `Predicate<T>` | `boolean test(T)` | T → boolean | filter (`removeIf`) |
| `BiPredicate<T,U>` | `boolean test(T,U)` | (T, U) → boolean | |
| `Consumer<T>` | `void accept(T)` | T → () | side effect (`forEach`) |
| `BiConsumer<T,U>` | `void accept(T,U)` | (T, U) → () | `Map.forEach` |
| `Supplier<T>` | `T get()` | () → T | factory, lazy value |
| `Runnable` | `void run()` | () → () | a task (Module 23) |
| `Callable<V>` | `V call() throws Exception` | () → V | a task with a result |

Primitive specialisations avoid boxing: `IntFunction<R>`, `ToIntFunction<T>`, `IntPredicate`, `IntUnaryOperator`, `IntBinaryOperator`, `IntSupplier`, `IntConsumer`, and the same for `Long` and `Double`, plus conversions such as `IntToDoubleFunction`.

:::quiz single
Which functional interface fits `list.removeIf(...)`?
- [ ] `Function<E, Boolean>`
- [x] `Predicate<? super E>`
- [ ] `Consumer<E>`
- [ ] `Supplier<Boolean>`
> `removeIf` asks a yes/no question about each element, which is exactly what `Predicate.test` does.
:::

:::quiz multi
Which interfaces are functional interfaces (usable as lambda targets)?
- [x] `Runnable`
- [x] `Comparator<T>` (it has many default methods and one abstract `compare`)
- [ ] `List<T>`
- [x] `Callable<V>`
- [ ] An interface with two abstract methods
> `Comparator` also redeclares `equals(Object)`, but methods matching public `Object` methods don't count toward the single abstract method.
:::

## 11.3 Method references

When a lambda just calls an existing method, a **method reference** says the same thing more directly.

| Kind | Syntax | Equivalent lambda |
|---|---|---|
| static method | `Integer::parseInt` | `s -> Integer.parseInt(s)` |
| instance method of a particular object | `System.out::println` | `x -> System.out.println(x)` |
| instance method of an arbitrary object of a type | `String::toUpperCase` | `s -> s.toUpperCase()` |
| constructor | `ArrayList::new` | `() -> new ArrayList<>()` |

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;

class Main {
    record Point(int x, int y) {}

    static boolean isPalindrome(String s) {
        return new StringBuilder(s).reverse().toString().equals(s);
    }

    public static void main(String[] args) {
        List<String> words = new ArrayList<>(List.of("level", "java", "noon", "lambda"));
        words.removeIf(Main::isPalindrome);                       // static
        words.forEach(System.out::println);                       // bound instance method

        Function<String, String> upper = String::toUpperCase;     // unbound: first argument is the receiver
        BiFunction<String, String, Boolean> startsWith = String::startsWith;
        System.out.println(upper.apply("ref") + " " + startsWith.apply("lambda", "lam"));

        Supplier<List<String>> fresh = ArrayList::new;            // constructor
        BiFunction<Integer, Integer, Point> mk = Point::new;      // record constructor with two arguments
        Function<Integer, int[]> arr = int[]::new;                // array constructor
        List<String> l = fresh.get();
        l.add("x");
        System.out.println(l + " " + mk.apply(3, 4) + " " + arr.apply(5).length);

        Map<String, List<Integer>> index = new TreeMap<>();
        index.computeIfAbsent("evens", k -> new ArrayList<>()).add(2);
        index.computeIfAbsent("evens", k -> new ArrayList<>()).add(4);
        System.out.println(index);
    }
}
```

The *unbound* form is the subtle one: in `String::toUpperCase` used as a `Function<String, String>`, the function's argument becomes the object the method is called on.

:::exercise Method references everywhere
Complete class `Refs` so that each field is initialised with a **method reference** (no lambdas):

- `parse`: `Function<String, Integer>` that parses an integer;
- `trim`: `UnaryOperator<String>` that strips whitespace;
- `newList`: `Supplier<List<String>>` creating an empty `ArrayList`;
- `concat`: `BinaryOperator<String>` concatenating two strings;
- `isBlank`: `Predicate<String>`;
- `abs`: `IntUnaryOperator` giving the absolute value.

```java starter
import java.util.List;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;

class Refs {
    static Function<String, Integer> parse = null;
    static UnaryOperator<String> trim = null;
    static Supplier<List<String>> newList = null;
    static BinaryOperator<String> concat = null;
    static Predicate<String> isBlank = null;
    static IntUnaryOperator abs = null;
}
```

```java solution
import java.util.ArrayList;
import java.util.List;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;

class Refs {
    static Function<String, Integer> parse = Integer::valueOf;
    static UnaryOperator<String> trim = String::strip;
    static Supplier<List<String>> newList = ArrayList::new;
    static BinaryOperator<String> concat = String::concat;
    static Predicate<String> isBlank = String::isBlank;
    static IntUnaryOperator abs = Math::abs;
}
```

```java tests
import java.util.ArrayList;

class Main {
    public static void main(String[] args) {
        Check.eq("parse", () -> Refs.parse.apply("-42"), -42);
        Check.eq("trim", () -> Refs.trim.apply("  hi  "), "hi");
        Check.ok("newList makes a fresh ArrayList", () -> Refs.newList.get() instanceof ArrayList && Refs.newList.get() != Refs.newList.get());
        Check.eq("concat", () -> Refs.concat.apply("lamb", "da"), "lambda");
        Check.ok("isBlank", () -> Refs.isBlank.test(" \t") && !Refs.isBlank.test("x"));
        Check.eq("abs", () -> Refs.abs.applyAsInt(-7), 7);
        Check.done();
    }
}
```

**Line by line.** `Integer::valueOf` returns an `Integer`, matching `Function<String, Integer>` (`Integer::parseInt` also works, its `int` result being boxed). `String::strip`, `String::isBlank` and `String::concat` are unbound references: for `concat`, the first argument is the receiver and the second is passed to the method. `ArrayList::new` picks the no-argument constructor because `Supplier.get` takes no arguments. `Math::abs` has overloads for `int`, `long`, `float` and `double`; the target `IntUnaryOperator` selects `abs(int)`.
:::

## 11.4 Capturing variables and closures

A lambda can use local variables from the enclosing method, but only if they are **final or effectively final** (never reassigned). The lambda captures their **values**. It can freely read and write fields, because those are reached through `this` or the class.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;
import java.util.function.Supplier;

class Main {
    private int counterField = 0;

    static IntSupplier makeCounter() {
        int[] count = {0};                          // a mutable box: the reference is effectively final
        return () -> ++count[0];                    // each call updates the captured array
    }

    void demo() {
        Runnable r = () -> counterField++;          // fields are fine: this is captured
        r.run();
        r.run();
        System.out.println("field = " + counterField);

        Runnable anon = new Runnable() {
            @Override
            public void run() {
                System.out.println("in anonymous class, this is a " + this.getClass().getName());
            }
        };
        Runnable lam = () -> System.out.println("in lambda, this is a " + this.getClass().getName());
        anon.run();                                 // an anonymous class has its own this
        lam.run();                                  // a lambda's this is the enclosing object
    }

    public static void main(String[] args) {
        IntSupplier c1 = makeCounter(), c2 = makeCounter();
        System.out.println(c1.getAsInt() + " " + c1.getAsInt() + " " + c1.getAsInt() + " | " + c2.getAsInt());

        int base = 10;
        // base++;                                  // would make base not effectively final: compile error below
        Supplier<Integer> plusBase = () -> base + 1;
        System.out.println(plusBase.get());

        List<Runnable> tasks = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            int copy = i;                           // a fresh effectively-final variable each iteration
            tasks.add(() -> System.out.print("task " + copy + " "));
        }
        tasks.forEach(Runnable::run);
        System.out.println();
        new Main().demo();
    }
}
```

- The rule exists because a lambda may run later, on another thread, after the method has returned and its stack frame is gone. Capturing the value is only unambiguous if the variable never changes.
- The one-element-array trick works, but shared mutable state captured by lambdas is a common source of concurrency bugs (Module 23). Prefer returning values, or fields of a proper object.
- Inside a lambda, **`this` means the enclosing object**; in an anonymous class, `this` is the anonymous object itself. Lambdas also can't shadow local variables of the enclosing scope.

:::quiz single
Why doesn't this compile? `int total = 0; list.forEach(x -> total += x);`
- [ ] `forEach` doesn't accept lambdas
- [x] `total` is modified inside the lambda, so it isn't effectively final
- [ ] `+=` isn't allowed in lambdas
- [ ] `x` has no type
> Use `int total = list.stream().mapToInt(Integer::intValue).sum();` (Module 12) or a plain `for` loop.
:::

## 11.5 Composing functions

Functional interfaces have **default methods** that build new functions from old ones.

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

class Main {
    record Product(String name, double price, boolean inStock) {}

    public static void main(String[] args) {
        Function<Double, Double> addTax = p -> p * 1.15;
        Function<Double, Double> discount = p -> p * 0.9;
        Function<Double, Long> toCents = p -> Math.round(p * 100);
        System.out.println(addTax.andThen(discount).andThen(toCents).apply(100.0));   // discount after tax
        System.out.println(addTax.compose(discount).apply(100.0));                    // discount first, then tax

        Predicate<Product> cheap = p -> p.price() < 20;
        Predicate<Product> available = Product::inStock;
        Predicate<Product> notCheap = cheap.negate();
        Predicate<Product> buyable = cheap.and(available).or(p -> p.name().startsWith("Gift"));
        List<Product> ps = List.of(new Product("Pen", 2.5, true), new Product("Lamp", 45, true),
                new Product("Mug", 12, false), new Product("Gift card", 50, false));
        System.out.println(ps.stream().filter(buyable).map(Product::name).toList());
        System.out.println(ps.stream().filter(notCheap.and(Predicate.not(Product::inStock))).map(Product::name).toList());

        UnaryOperator<String> trim = String::strip;
        Function<String, String> pipeline = trim.andThen(String::toLowerCase).andThen(s -> s.replace(' ', '-'));
        System.out.println(pipeline.apply("  Hello Lambda World "));
        System.out.println(Function.<Integer>identity().apply(7));

        BiFunction<Integer, Integer, Integer> add = Integer::sum;
        System.out.println(add.andThen(n -> n * n).apply(2, 3));

        Comparator<Product> order = Comparator.comparing(Product::inStock).reversed()
                .thenComparing(Product::price, Comparator.reverseOrder());
        System.out.println(ps.stream().sorted(order).map(Product::name).toList());
    }
}
```

- `f.andThen(g)` is "f, then g" (g ∘ f); `f.compose(g)` is "g, then f" (f ∘ g).
- `Predicate` has `and`, `or`, `negate`, and the static `Predicate.not(...)`, handy with method references.
- `Comparator` composition (Module 7) is the same idea.

:::exercise A function pipeline
Write `static Function<String, String> pipeline(List<UnaryOperator<String>> steps)` in class `Pipe` that composes the steps in order (the first step is applied first) into a single function, returning the identity function for an empty list; and `static Predicate<String> allOf(List<Predicate<String>> tests)` that is true when every test passes (true for an empty list).

```java starter
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

class Pipe {
    static Function<String, String> pipeline(List<UnaryOperator<String>> steps) {
        return s -> s;
    }

    static Predicate<String> allOf(List<Predicate<String>> tests) {
        return s -> false;
    }
}
```

```java solution
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

class Pipe {
    static Function<String, String> pipeline(List<UnaryOperator<String>> steps) {
        Function<String, String> f = Function.identity();
        for (UnaryOperator<String> step : steps) {
            f = f.andThen(step);
        }
        return f;
    }

    static Predicate<String> allOf(List<Predicate<String>> tests) {
        Predicate<String> p = s -> true;
        for (Predicate<String> t : tests) {
            p = p.and(t);
        }
        return p;
    }
}
```

```java tests
import java.util.List;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

class Main {
    public static void main(String[] args) {
        List<UnaryOperator<String>> steps = List.of(String::strip, String::toUpperCase, s -> s + "!");
        Check.eq("pipeline order", () -> Pipe.pipeline(steps).apply("  hi "), "HI!");
        Check.eq("order matters", () -> Pipe.pipeline(List.<UnaryOperator<String>>of(s -> s + "a", s -> s + "b")).apply(""), "ab");
        Check.eq("empty pipeline is identity", () -> Pipe.pipeline(List.of()).apply("same"), "same");
        List<Predicate<String>> tests = List.of(s -> !s.isEmpty(), s -> Character.isUpperCase(s.charAt(0)), s -> s.length() < 6);
        Check.ok("allOf passes", () -> Pipe.allOf(tests).test("Java"));
        Check.ok("allOf fails on one", () -> !Pipe.allOf(tests).test("Javascript"));
        Check.ok("allOf short-circuits on empty", () -> !Pipe.allOf(tests).test(""));
        Check.ok("allOf of nothing is true", () -> Pipe.allOf(List.of()).test("anything"));
        Check.done();
    }
}
```

**Line by line.** Both methods fold a list of functions into one, starting from a neutral element: the identity function for composition, and the always-true predicate for "and". Each iteration wraps the function built so far: `f.andThen(step)` creates a new function that runs `f` and then `step`. `Predicate.and` short-circuits like `&&`: for the empty string, the first test fails and `charAt(0)` in the second is never called, which is what the last-but-one test checks.
:::

## 11.6 Higher-order functions, currying and laziness

A **higher-order function** takes or returns functions. Returning functions lets you build configurable behaviour, as `Comparator.comparing` does.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Supplier;

class Main {
    static IntUnaryOperator adder(int n) {                 // returns a function
        return x -> x + n;
    }

    static Function<Integer, Function<Integer, Integer>> curriedMul = a -> b -> a * b;   // currying

    static <T> Supplier<T> lazy(Supplier<T> s) {           // compute at most once, on first use
        return new Supplier<>() {
            private T value;
            private boolean done;

            @Override
            public synchronized T get() {
                if (!done) {
                    value = s.get();
                    done = true;
                }
                return value;
            }
        };
    }

    static <A, R> Function<A, R> memoize(Function<A, R> f) {
        Map<A, R> cache = new HashMap<>();
        return a -> {
            R r = cache.get(a);
            if (r == null && !cache.containsKey(a)) {
                r = f.apply(a);
                cache.put(a, r);
            }
            return r;
        };
    }

    static long slowSquare(long n) {
        try {
            Thread.sleep(50);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return n * n;
    }

    public static void main(String[] args) {
        IntUnaryOperator plus5 = adder(5);
        System.out.println(plus5.applyAsInt(10) + " " + adder(-1).andThen(adder(3)).applyAsInt(0));

        Function<Integer, Integer> triple = curriedMul.apply(3);   // partial application
        System.out.println(triple.apply(7) + " " + curriedMul.apply(4).apply(5));

        Supplier<String> config = lazy(() -> {
            System.out.println("  (loading configuration…)");
            return "debug=false";
        });
        System.out.println("before first use");
        System.out.println(config.get());
        System.out.println(config.get());                          // no second load

        Function<Long, Long> fast = memoize(Main::slowSquare);
        long t = System.nanoTime();
        long s = 0;
        for (int i = 0; i < 10; i++) {
            s += fast.apply(12L);
        }
        System.out.printf("10 calls, sum %d, took %d ms (one real computation)%n", s, (System.nanoTime() - t) / 1_000_000);
    }
}
```

- **Currying** turns a function of two arguments into a function that takes the first and returns a function of the second; applying it to some arguments is **partial application**.
- A **`Supplier`** delays a computation until `get()` is called. `lazy` adds caching, so expensive initialisation happens at most once. It's `synchronized` so two threads can't both compute it (Module 23 covers cheaper options). `Logger.log(Level, Supplier<String>)` and `Objects.requireNonNull(x, Supplier<String>)` use suppliers so that a message is only built when it's needed.
- **Memoisation** caches a pure function's results. Don't use `computeIfAbsent` for recursive memoisation of a `HashMap` (the recursive call modifies the map during the computation, which throws `ConcurrentModificationException`); Module 18 shows alternatives.

:::exercise Retry with backoff as a higher-order function
Write `static <T> T retry(Supplier<T> action, int maxAttempts, LongConsumer sleeper)` in class `Retry`: call `action` until it succeeds (returns without throwing a `RuntimeException`), at most `maxAttempts` times; between attempts call `sleeper.accept(delayMs)` with delays 100, 200, 400, … (doubling). If every attempt fails, rethrow the **last** exception with the earlier ones added as suppressed exceptions. Throw `IllegalArgumentException` if `maxAttempts < 1`.

```java starter
import java.util.function.LongConsumer;
import java.util.function.Supplier;

class Retry {
    static <T> T retry(Supplier<T> action, int maxAttempts, LongConsumer sleeper) {
        return action.get();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;
import java.util.function.LongConsumer;
import java.util.function.Supplier;

class Retry {
    static <T> T retry(Supplier<T> action, int maxAttempts, LongConsumer sleeper) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts < 1");
        }
        List<RuntimeException> failures = new ArrayList<>();
        long delay = 100;
        for (int attempt = 1; ; attempt++) {
            try {
                return action.get();
            } catch (RuntimeException e) {
                failures.add(e);
                if (attempt == maxAttempts) {
                    for (int i = 0; i < failures.size() - 1; i++) {
                        e.addSuppressed(failures.get(i));
                    }
                    throw e;
                }
                sleeper.accept(delay);
                delay *= 2;
            }
        }
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("succeeds first time", () -> Retry.retry(() -> "ok", 3, ms -> {}), "ok");
        Check.eq("succeeds on third attempt, delays 100 and 200", () -> {
            int[] calls = {0};
            List<Long> delays = new ArrayList<>();
            String r = Retry.retry(() -> { if (++calls[0] < 3) throw new IllegalStateException("try " + calls[0]); return "done"; }, 5, delays::add);
            return r + " " + calls[0] + " " + delays;
        }, "done 3 [100, 200]");
        Check.ok("gives up with last exception and suppressed ones", () -> {
            int[] calls = {0};
            try {
                Retry.retry(() -> { throw new IllegalStateException("fail " + (++calls[0])); }, 3, ms -> {});
                return false;
            } catch (IllegalStateException e) {
                return e.getMessage().equals("fail 3") && e.getSuppressed().length == 2 && calls[0] == 3;
            }
        });
        Check.throwsEx("maxAttempts 0", IllegalArgumentException.class, () -> Retry.retry(() -> 1, 0, ms -> {}));
        Check.done();
    }
}
```

**Line by line.** The behaviour to retry is a `Supplier<T>`, and the waiting is a `LongConsumer`, so tests can pass a fake sleeper that records delays instead of actually sleeping: passing behaviour in makes code testable. The `for` loop has no condition and ends through `return` or `throw`. On the final failure, earlier exceptions are attached with `addSuppressed`, so none of the diagnostic information is lost. `delays::add` is a bound method reference to a `List<Long>`; the `long` delay is boxed to `Long`.
:::

## 11.7 Optional in depth

`Optional<T>` is a container holding either one value or nothing. Its methods take lambdas, so you can transform a possibly-absent value without `null` checks.

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;

class Main {
    record User(String name, String managerName) {}

    static final Map<String, User> USERS = Map.of(
            "ada", new User("ada", "grace"),
            "grace", new User("grace", null),
            "linus", new User("linus", "ada"));

    static Optional<User> find(String name) {
        return Optional.ofNullable(USERS.get(name));
    }

    static Optional<User> manager(User u) {
        return Optional.ofNullable(u.managerName()).flatMap(Main::find);
    }

    public static void main(String[] args) {
        for (String n : List.of("linus", "grace", "bob")) {
            String skip = find(n)
                    .flatMap(Main::manager)                 // Optional<User> -> Optional<User>
                    .flatMap(Main::manager)
                    .map(User::name)                        // User -> String
                    .map(String::toUpperCase)
                    .orElse("(none)");
            System.out.println(n + "'s manager's manager: " + skip);
        }

        Optional<String> o = Optional.of("value");
        System.out.println(o.isPresent() + " " + o.filter(s -> s.length() > 10).isEmpty());
        o.ifPresentOrElse(v -> System.out.println("got " + v), () -> System.out.println("nothing"));
        String expensive = Optional.<String>empty().orElseGet(() -> "computed only when empty");
        System.out.println(expensive + " " + Optional.empty().or(() -> Optional.of("fallback")).get());
        try {
            Optional.empty().orElseThrow();
        } catch (java.util.NoSuchElementException e) {
            System.out.println("orElseThrow: " + e.getMessage());
        }
        System.out.println(find("ada").stream().count() + find("nobody").stream().count());
    }
}
```

| Method | Use |
|---|---|
| `Optional.of(x)` / `ofNullable(x)` / `empty()` | create (`of` throws on `null`) |
| `map(f)` | transform the value if present |
| `flatMap(f)` | chain a function that itself returns `Optional` |
| `filter(p)` | keep the value only if it passes |
| `orElse(v)` / `orElseGet(supplier)` / `orElseThrow()` | extract with a fallback (`orElse` always evaluates `v`!) |
| `ifPresent(c)` / `ifPresentOrElse(c, r)` | act on it |
| `or(supplier)`, `stream()` | alternative `Optional`; 0- or 1-element stream |

**Guidelines:** use `Optional` as a **return type** for "maybe no result". Don't use it for fields, parameters or collection elements; don't return `null` from a method declared to return `Optional`; don't call `get()` without checking (prefer `orElseThrow()`, which says what you mean). For primitives, use `OptionalInt`, `OptionalLong` and `OptionalDouble`.

:::quiz single
What's the difference between `opt.orElse(compute())` and `opt.orElseGet(() -> compute())`?
- [ ] None
- [x] `orElse` always calls `compute()`, even when a value is present; `orElseGet` calls it only when the `Optional` is empty
- [ ] `orElseGet` caches the result
- [ ] `orElse` throws if empty
> Arguments are evaluated before a method is called, so `compute()` runs regardless. Pass a supplier to make it lazy.
:::

## 11.8 How lambdas work

A lambda is **not** compiled into an anonymous inner class. `javac` turns the body into a private static (or instance, if it uses `this`) method in the enclosing class and emits an **`invokedynamic`** instruction at the lambda's position. The first time it runs, a bootstrap method (`LambdaMetafactory`) generates a small class implementing the functional interface that calls that private method; later executions reuse it. A non-capturing lambda typically becomes a single shared instance; a capturing lambda creates a small object holding the captured values. The JIT usually inlines the whole call chain, so well-written functional code can be as fast as a loop (Module 22 shows when it isn't, mostly because of boxing).

```jbc
// words.forEach(w -> System.out.println(w)) compiles to roughly:
invokedynamic #0:accept:()Ljava/util/function/Consumer;   // bootstrap: LambdaMetafactory.metafactory
invokeinterface java/util/List.forEach:(Ljava/util/function/Consumer;)V
...
private static void lambda$main$0(java.lang.String w)    // the lambda body
```

:::quiz multi
Which statements about lambdas are true?
- [x] A lambda's body is compiled into a private method of the enclosing class
- [ ] Each lambda produces a separate `.class` file at compile time, like an anonymous class
- [x] Inside a lambda, `this` refers to the enclosing instance
- [x] A lambda that captures no variables can be reused as a single instance
- [ ] Lambdas can only be assigned to `java.util.function` interfaces
> Any functional interface works as a target, including your own and older ones like `Runnable` and `Comparator`.
:::

## Challenge questions

**1.** Why must captured local variables be effectively final, when fields needn't be?

:::answer Answer
A local variable lives in a stack frame that disappears when the method returns, but the lambda can outlive it (stored, returned, run on another thread). Java therefore copies the variable's value into the lambda object when it is created. If the variable could change afterwards, the copy and the original would silently disagree, so the language forbids changes. A field lives in a heap object (or the class); the lambda captures `this` (or nothing, for statics) and reads the field's current value each time, so there is nothing to get out of sync. That doesn't make shared mutable fields thread-safe, of course.
:::

**2.** `Comparator.comparing(Person::name)` — explain how this method reference turns into a `Comparator`.

:::answer Answer
`comparing` is a higher-order function: `static <T, U extends Comparable<? super U>> Comparator<T> comparing(Function<? super T, ? extends U> keyExtractor)`. The unbound reference `Person::name` is the `Function<Person, String>`. `comparing` returns a new lambda, `(a, b) -> keyExtractor.apply(a).compareTo(keyExtractor.apply(b))`, which is a `Comparator<Person>`. So one function (extract a key) is turned into another (compare two people by that key).
:::

**3.** Rewrite `if (user != null && user.getAddress() != null && user.getAddress().getCity() != null) return user.getAddress().getCity().toUpperCase(); else return "UNKNOWN";` with `Optional`, and say when you would *not* do that.

:::answer Answer
`return Optional.ofNullable(user).map(User::getAddress).map(Address::getCity).map(String::toUpperCase).orElse("UNKNOWN");` Each `map` returns an empty `Optional` if the previous step produced `null`. Don't do it in a tight inner loop where the extra allocations matter, or when a `null` at some level is a bug that should fail loudly rather than be silently mapped to a default; better still, design the types so those references can't be null.
:::

## Module project: a composable validation library

**Goal.** Build a small library for validating objects, where rules are **functions** that can be combined:

- `Rule<T>` is a functional interface returning a list of error messages (empty means valid);
- factory methods build rules from a predicate and a message, or check a field (`field(User::email, notBlank("email"))`);
- combinators: `and` (run both, **accumulate** all errors), `when(condition, rule)`, `forEach` for list fields, and `not`;
- validate a `record User(String name, String email, int age, List<String> roles)` and report every problem at once, rather than stopping at the first.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

@FunctionalInterface
interface Rule<T> {
    List<String> check(T value);

    default Rule<T> and(Rule<? super T> other) {
        return v -> {
            List<String> errors = new ArrayList<>(check(v));
            errors.addAll(other.check(v));
            return errors;
        };
    }

    static <T> Rule<T> of(Predicate<? super T> ok, String message) {
        return v -> ok.test(v) ? List.of() : List.of(message);
    }

    @SafeVarargs
    static <T> Rule<T> all(Rule<? super T>... rules) {
        return v -> {
            List<String> errors = new ArrayList<>();
            for (Rule<? super T> r : rules) {
                errors.addAll(r.check(v));
            }
            return errors;
        };
    }

    static <T, F> Rule<T> field(String name, Function<? super T, ? extends F> getter, Rule<? super F> rule) {
        return v -> {
            List<String> errors = new ArrayList<>();
            for (String e : rule.check(getter.apply(v))) {
                errors.add(name + ": " + e);
            }
            return errors;
        };
    }

    static <T> Rule<T> when(Predicate<? super T> condition, Rule<? super T> rule) {
        return v -> condition.test(v) ? new ArrayList<>(rule.check(v)) : List.of();
    }

    static <E> Rule<List<E>> forEach(Rule<? super E> rule) {
        return list -> {
            List<String> errors = new ArrayList<>();
            for (int i = 0; i < list.size(); i++) {
                for (String e : rule.check(list.get(i))) {
                    errors.add("[" + i + "] " + e);
                }
            }
            return errors;
        };
    }
}

final class Rules {
    static Rule<String> notBlank() {
        return Rule.of(s -> s != null && !s.isBlank(), "must not be blank");
    }

    static Rule<String> maxLength(int n) {
        return Rule.of(s -> s == null || s.length() <= n, "must be at most " + n + " characters");
    }

    static Rule<String> matches(String regex, String what) {
        return Rule.of(s -> s != null && s.matches(regex), "must be " + what);
    }

    static Rule<Integer> between(int lo, int hi) {
        return Rule.of(x -> x >= lo && x <= hi, "must be between " + lo + " and " + hi);
    }

    static <E> Rule<List<E>> notEmpty() {
        return Rule.of(l -> !l.isEmpty(), "must not be empty");
    }
}

record User(String name, String email, int age, List<String> roles) {}

class Main {
    static final Rule<User> USER = Rule.<User>all(
            Rule.field("name", User::name, Rules.notBlank().and(Rules.maxLength(20))),
            Rule.field("email", User::email, Rules.matches("[^@\\s]+@[^@\\s]+\\.[a-z]{2,}", "an email address")),
            Rule.field("age", User::age, Rules.between(0, 130)),
            Rule.field("roles", User::roles, Rules.<String>notEmpty()
                    .and(Rule.forEach(Rules.matches("[a-z]+", "lowercase letters only")))),
            Rule.when(u -> u.roles().contains("admin"),
                    Rule.field("age (admin)", User::age, Rules.between(18, 130))));

    public static void main(String[] args) {
        List<User> users = List.of(
                new User("Ada", "ada@example.org", 36, List.of("admin", "dev")),
                new User("", "not-an-email", 150, List.of()),
                new User("A very long name indeed, too long", "kid@school.edu", 15, List.of("admin", "Guest!")));
        for (User u : users) {
            List<String> errors = USER.check(u);
            System.out.println(u.name().isBlank() ? "(blank name)" : u.name());
            if (errors.isEmpty()) {
                System.out.println("  valid");
            }
            errors.forEach(e -> System.out.println("  ✗ " + e));
        }
    }
}
```

**A rule is just a function** from a value to a list of messages, so `Rule<T>` is a functional interface and every rule in the program is a lambda. Returning *all* errors instead of throwing at the first lets a form show every problem at once (**error accumulation**).

**Combinators.** `and` is a default method that builds a new rule running both and concatenating their errors. `all` does the same for any number of rules (`@SafeVarargs` because it only reads the generic array). `field` adapts a rule about a field's type `F` into a rule about the whole object `T`, using a getter such as `User::email`, and prefixes messages with the field name. `when` applies a rule only if a condition holds (an admin must be an adult). `forEach` lifts a rule about elements to a rule about lists, labelling each error with the index.

**Wildcards make rules reusable.** `Rule<? super F>` lets a rule written for a supertype (say, `Rule<Object>` that checks for non-null) be applied to any field, and `Function<? super T, ? extends F>` accepts getters declared on supertypes: PECS from Module 9.

**Primitive fields.** `User::age` returns `int`, which is boxed to `Integer` to match `Rule<Integer>`.

**Extensions.** Add `Rule.not(rule, message)`; return structured errors (a record with field path and code) instead of strings, so messages can be translated; add `Rule.any(...)` (valid if at least one rule passes); build rules for nested objects (an `Address` inside `User`) with `field`; compare the design with exceptions (Module 8) and with the `Result` type of Module 7.
:::
