---
title: Streams
part: Part III · The Standard Library
focus: ★★★ Core
time: 9 h
summary: Stream pipelines (source, intermediate operations, terminal operation); laziness, fusion and short-circuiting, traced step by step; filter, map, flatMap, mapMulti, distinct, sorted, limit, skip, takeWhile, dropWhile and peek; terminal operations (forEach, toList, reduce, count, min, max, anyMatch, findFirst); Collectors in depth (toMap, groupingBy with downstream collectors, partitioningBy, counting, summing, averaging, joining, mapping, filtering, teeing); IntStream, LongStream and DoubleStream, ranges and summary statistics; infinite streams with iterate and generate; statelessness and side effects; parallel streams and when they help; streams versus loops. Project: an analytics report over a dataset of earthquakes.
---

A **stream** is a sequence of elements processed by a **pipeline** of operations: "take these orders, keep the paid ones, group them by customer, sum their totals, sort descending, take the top five". Streams let you write data processing as a description of *what* to compute, while the library decides *how*: in one pass, lazily, stopping early when possible, and optionally in parallel. Streams build directly on lambdas (Module 11) and collections (Module 10).

## 12.1 Pipelines: source, intermediate and terminal operations

```java
import java.util.List;

class Main {
    record Order(String customer, double total, boolean paid) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("ada", 120.0, true), new Order("bob", 35.5, false),
                new Order("ada", 60.0, true), new Order("cy", 200.0, true),
                new Order("bob", 80.0, true), new Order("cy", 15.0, false));

        double paidTotal = orders.stream()               // 1. source
                .filter(Order::paid)                     // 2. intermediate: keep some
                .mapToDouble(Order::total)               //    intermediate: transform
                .sum();                                  // 3. terminal: produce a result
        System.out.println("paid total " + paidTotal);

        List<String> bigSpenders = orders.stream()
                .filter(o -> o.total() >= 80)
                .map(Order::customer)
                .distinct()
                .sorted()
                .toList();
        System.out.println(bigSpenders);

        // the same with a loop, for comparison
        java.util.TreeSet<String> names = new java.util.TreeSet<>();
        for (Order o : orders) {
            if (o.total() >= 80) {
                names.add(o.customer());
            }
        }
        System.out.println(names);
    }
}
```

A pipeline has three parts:

1. a **source**: `collection.stream()`, `Arrays.stream(array)`, `Stream.of(...)`, `IntStream.range(a, b)`, `Files.lines(path)`, `string.chars()`, `Stream.iterate(...)`;
2. zero or more **intermediate operations**, each returning a new stream (`filter`, `map`, `sorted`…);
3. exactly one **terminal operation**, which runs the pipeline and produces a result or a side effect (`toList`, `sum`, `forEach`, `collect`…).

A stream can be **consumed only once**: calling a second terminal operation on the same stream throws `IllegalStateException`. Streams don't store data and never modify their source.

:::quiz single
What happens here? `Stream<String> s = list.stream(); s.count(); s.count();`
- [ ] Both calls return the size
- [ ] The second call returns 0
- [x] The second call throws `IllegalStateException`: a stream can only be used once
- [ ] Compile error
> Create a new stream from the source each time you need one.
:::

## 12.2 Laziness and short-circuiting

Intermediate operations do **nothing** until a terminal operation runs. Then elements flow through the whole pipeline **one at a time** (operations are *fused*), and a short-circuiting operation can stop the flow early.

```java
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<String> words = List.of("apple", "kiwi", "banana", "fig", "cherry", "date");

        var pipeline = words.stream()
                .filter(w -> {
                    System.out.println("  filter " + w);
                    return w.length() > 3;
                })
                .map(w -> {
                    System.out.println("  map    " + w);
                    return w.toUpperCase();
                });
        System.out.println("pipeline built, nothing has run yet");

        String first = pipeline.filter(w -> w.startsWith("B")).findFirst().orElse("none");
        System.out.println("result: " + first + "  (cherry and date were never examined)");

        System.out.println(words.stream().anyMatch(w -> {
            System.out.println("  check " + w);
            return w.contains("an");
        }));
    }
}
```

The output shows each element going through `filter` and then `map` before the next element starts, not "filter everything, then map everything". `findFirst` stops the pipeline as soon as it has an answer. **Short-circuiting** operations: `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `limit`, `takeWhile`.

**Stateful** intermediate operations break this element-at-a-time flow: `sorted` must see every element before emitting the first, and `distinct` must remember everything it has seen.

:::flow How elements move through filter → map → findFirst
"apple" -> [filter: length > 3 ✓] -> [map: APPLE] -> [filter: starts with B ✗]
"kiwi" -> [filter ✓] -> [map: KIWI] -> [filter ✗]
"banana" -> [filter ✓] -> [map: BANANA] -> [filter ✓] -> [findFirst: done, stop]
:::

:::quiz multi
Which statements are true?
- [x] Without a terminal operation, `filter` and `map` lambdas never run
- [x] With `findFirst`, elements after the first match may never be processed
- [ ] `map` is applied to all elements before `filter` starts
- [x] `sorted()` has to consume the whole stream before passing anything on
- [ ] `limit(3)` on an infinite stream still runs forever
> `limit` short-circuits: `Stream.iterate(1, x -> x + 1).limit(3)` produces 1, 2, 3 and stops.
:::

## 12.3 Intermediate operations

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

class Main {
    record Course(String name, List<String> students) {}

    public static void main(String[] args) {
        List<Course> courses = List.of(
                new Course("Java", List.of("ada", "bob", "cy")),
                new Course("Fortran", List.of("bob", "dee")),
                new Course("Julia", List.of()));

        System.out.println(courses.stream().map(Course::name).toList());                       // map: 1 → 1
        System.out.println(courses.stream().flatMap(c -> c.students().stream()).distinct().sorted().toList()); // flatMap: 1 → many
        System.out.println(courses.stream()
                .<String>mapMulti((c, sink) -> c.students().forEach(s -> sink.accept(s + "@" + c.name())))
                .toList());

        System.out.println(Stream.of(5, 3, 9, 1, 7).sorted().toList() + " "
                + Stream.of(5, 3, 9, 1, 7).sorted(java.util.Comparator.reverseOrder()).limit(2).toList() + " "
                + Stream.of(5, 3, 9, 1, 7).skip(2).toList());

        List<Integer> readings = List.of(2, 4, 6, 7, 8, 10);
        System.out.println(readings.stream().takeWhile(x -> x % 2 == 0).toList() + " "     // stops at the first odd
                + readings.stream().dropWhile(x -> x % 2 == 0).toList());                   // starts at the first odd

        String sentence = "The quick brown fox jumps over the lazy dog";
        System.out.println(Arrays.stream(sentence.toLowerCase().split(" "))
                .filter(w -> w.length() > 3)
                .peek(w -> System.out.print("[" + w + "] "))        // debugging only
                .map(String::length)
                .toList());
    }
}
```

| Operation | Does |
|---|---|
| `filter(p)` | keep elements matching `p` |
| `map(f)`, `mapToInt(f)`… | transform each element |
| `flatMap(f)` | replace each element by a stream of elements, flattened |
| `mapMulti(f)` | like `flatMap`, pushing 0..n results into a consumer (cheaper for small counts) |
| `distinct()` | remove duplicates (by `equals`) |
| `sorted()`, `sorted(cmp)` | sort (stable for ordered streams) |
| `limit(n)`, `skip(n)` | first n / all but the first n |
| `takeWhile(p)`, `dropWhile(p)` | prefix while `p` holds / the rest |
| `peek(c)` | look at elements as they pass (debugging; don't rely on it for logic) |

:::exercise Stream transformations
Write in class `Tx`:

- `static List<String> initials(List<String> fullNames)`: for each name like `"ada king lovelace"`, the initials in uppercase (`"AKL"`), skipping blank names;
- `static List<Integer> squaresOfOdds(List<Integer> xs)`: squares of the odd numbers, sorted descending, without duplicates;
- `static List<Character> uniqueLetters(List<String> words)`: all distinct letters (lowercased) used in the words, sorted. Use `flatMap` or `mapMulti`.

```java starter
import java.util.List;

class Tx {
    static List<String> initials(List<String> fullNames) {
        return List.of();
    }

    static List<Integer> squaresOfOdds(List<Integer> xs) {
        return List.of();
    }

    static List<Character> uniqueLetters(List<String> words) {
        return List.of();
    }
}
```

```java solution
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

class Tx {
    static List<String> initials(List<String> fullNames) {
        return fullNames.stream()
                .filter(n -> !n.isBlank())
                .map(n -> Arrays.stream(n.strip().split("\\s+"))
                        .map(part -> part.substring(0, 1).toUpperCase())
                        .collect(Collectors.joining()))
                .toList();
    }

    static List<Integer> squaresOfOdds(List<Integer> xs) {
        return xs.stream()
                .filter(x -> x % 2 != 0)
                .map(x -> x * x)
                .distinct()
                .sorted(Comparator.reverseOrder())
                .toList();
    }

    static List<Character> uniqueLetters(List<String> words) {
        return words.stream()
                .flatMap(w -> w.toLowerCase().chars().mapToObj(c -> (char) c))
                .filter(Character::isLetter)
                .distinct()
                .sorted()
                .toList();
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("initials", () -> Tx.initials(List.of("ada king lovelace", "  grace hopper ", "", "linus")), List.of("AKL", "GH", "L"));
        Check.eq("squaresOfOdds", () -> Tx.squaresOfOdds(List.of(3, -3, 2, 5, 1, 4)), List.of(25, 9, 1));
        Check.eq("squaresOfOdds empty", () -> Tx.squaresOfOdds(List.of(2, 4)), List.of());
        Check.eq("uniqueLetters", () -> Tx.uniqueLetters(List.of("Java", "is", "fun!")), List.of('a', 'f', 'i', 'j', 'n', 's', 'u', 'v'));
        Check.done();
    }
}
```

**Line by line.** `initials` nests one stream inside another: for each name, the inner pipeline splits it into parts, keeps each first letter, and `Collectors.joining()` concatenates them into a `String`. In `squaresOfOdds`, `x % 2 != 0` (not `== 1`) also accepts negative odd numbers, whose remainder is −1; `distinct` then removes the duplicate 9 that 3 and −3 both produce. `uniqueLetters` turns each word into a stream of characters with `chars()` (an `IntStream` of UTF-16 code units), converts them back to `Character` objects, and `flatMap` merges all those streams into one.
:::

## 12.4 Terminal operations and reduction

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

class Main {
    public static void main(String[] args) {
        List<Integer> xs = List.of(4, 8, 15, 16, 23, 42);

        System.out.println(xs.stream().count() + " " + xs.stream().anyMatch(x -> x > 40)
                + " " + xs.stream().allMatch(x -> x > 0) + " " + xs.stream().noneMatch(x -> x == 7));
        System.out.println(xs.stream().min(Integer::compare).get() + " " + xs.stream().max(Integer::compare).get());
        Optional<Integer> firstOdd = xs.stream().filter(x -> x % 2 == 1).findFirst();
        System.out.println(firstOdd.orElse(-1));

        int sum = xs.stream().reduce(0, Integer::sum);              // identity + associative operator
        Optional<Integer> product = xs.stream().reduce((a, b) -> a * b);   // no identity: Optional
        int sumOfLengths = Stream.of("map", "filter", "reduce")
                .reduce(0, (acc, s) -> acc + s.length(), Integer::sum);   // accumulator + combiner
        System.out.println(sum + " " + product.get() + " " + sumOfLengths);

        List<Integer> unmodifiable = xs.stream().map(x -> x * 2).toList();       // Java 16
        System.out.println(unmodifiable);
        xs.stream().filter(x -> x > 15).forEach(x -> System.out.print(x + " "));
        System.out.println();
        Integer[] arr = xs.stream().toArray(Integer[]::new);
        System.out.println(arr.length);
    }
}
```

`reduce` combines elements pairwise. Its operator must be **associative** (`(a·b)·c = a·(b·c)`) and the identity must be neutral (`0` for `+`, `1` for `*`), so that the result is the same however the stream is split for parallel execution. `reduce(0, (a, b) -> a - b)` is wrong for exactly that reason.

Prefer specialised terminals when they exist: `sum()`, `count()`, `max()`, `toList()`, `collect(...)`.

:::quiz single
Why does `List.of(1, 2, 3, 4).parallelStream().reduce(0, (a, b) -> a - b)` give unpredictable results?
- [ ] Parallel streams are buggy
- [x] Subtraction isn't associative, so splitting the work and combining partial results changes the answer
- [ ] The identity should be 1
- [ ] `reduce` can't be used with parallel streams
> Sequentially it computes `((((0−1)−2)−3)−4) = −10`; in parallel, chunks reduced separately and then combined can give `2`, `−2` or other values.
:::

## 12.5 Collectors

`collect(Collector)` is the most flexible terminal operation. The `Collectors` class provides ready-made collectors, and they **compose**: `groupingBy` takes a *downstream* collector to apply to each group.

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

class Main {
    record Employee(String name, String dept, double salary, int age) {}

    public static void main(String[] args) {
        List<Employee> staff = List.of(
                new Employee("Ada", "eng", 9500, 36), new Employee("Bob", "ops", 6100, 52),
                new Employee("Cy", "eng", 8700, 29), new Employee("Dee", "sales", 7000, 41),
                new Employee("Eve", "eng", 11200, 45), new Employee("Fay", "ops", 5900, 24));

        Map<String, List<String>> namesByDept = staff.stream().collect(
                Collectors.groupingBy(Employee::dept, TreeMap::new, Collectors.mapping(Employee::name, Collectors.toList())));
        System.out.println(namesByDept);

        Map<String, Long> headcount = staff.stream().collect(Collectors.groupingBy(Employee::dept, Collectors.counting()));
        Map<String, Double> avgSalary = staff.stream().collect(Collectors.groupingBy(Employee::dept, TreeMap::new, Collectors.averagingDouble(Employee::salary)));
        System.out.println(new TreeMap<>(headcount) + " " + avgSalary);

        Map<Boolean, List<String>> over40 = staff.stream().collect(
                Collectors.partitioningBy(e -> e.age() > 40, Collectors.mapping(Employee::name, Collectors.toList())));
        System.out.println(over40);

        Map<String, Employee> topEarner = staff.stream().collect(Collectors.toMap(
                Employee::dept, Function.identity(),
                (a, b) -> a.salary() >= b.salary() ? a : b,            // merge function for duplicate keys
                TreeMap::new));
        topEarner.forEach((d, e) -> System.out.println(d + ": " + e.name()));

        String csv = staff.stream().map(Employee::name).collect(Collectors.joining(", ", "[", "]"));
        var stats = staff.stream().collect(Collectors.summarizingDouble(Employee::salary));
        System.out.println(csv + " " + stats);

        double spread = staff.stream().collect(Collectors.teeing(
                Collectors.maxBy(java.util.Comparator.comparingDouble(Employee::salary)),
                Collectors.minBy(java.util.Comparator.comparingDouble(Employee::salary)),
                (max, min) -> max.get().salary() - min.get().salary()));
        System.out.println("salary spread " + spread);
    }
}
```

| Collector | Result |
|---|---|
| `toList()`, `toSet()`, `toCollection(TreeSet::new)` | a collection |
| `toMap(keyFn, valueFn[, merge[, mapFactory]])` | a map (throws on duplicate keys without a merge function) |
| `groupingBy(classifier[, mapFactory][, downstream])` | `Map<K, List<T>>` or `Map<K, downstream result>` |
| `partitioningBy(predicate[, downstream])` | `Map<Boolean, …>` with both keys always present |
| `counting()`, `summingInt(f)`, `averagingDouble(f)`, `summarizingInt(f)` | numbers |
| `minBy(cmp)`, `maxBy(cmp)` | `Optional<T>` |
| `mapping(f, downstream)`, `filtering(p, downstream)`, `flatMapping(f, downstream)` | adapt elements before a downstream collector |
| `joining([sep[, prefix, suffix]])` | a `String` |
| `collectingAndThen(c, finisher)` | post-process a result (e.g. make it unmodifiable) |
| `teeing(c1, c2, merger)` | run two collectors and combine their results |

:::exercise Grouping with collectors
Given `record Sale(String region, String product, int units, double unitPrice)`, write in class `Report`:

- `static Map<String, Double> revenueByRegion(List<Sale> sales)`: total revenue (units × price) per region, keys sorted;
- `static Map<String, String> bestProductByRegion(List<Sale> sales)`: in each region, the product with the most units sold in total (ties: alphabetically first), keys sorted;
- `static String summary(List<Sale> sales)`: `"N sales, U units, avg price P"` with P to 2 decimals, the average unit price over all sales (`"0 sales, 0 units, avg price 0.00"` for none).

```java starter
import java.util.List;
import java.util.Map;

record Sale(String region, String product, int units, double unitPrice) {}

class Report {
    static Map<String, Double> revenueByRegion(List<Sale> sales) {
        return Map.of();
    }

    static Map<String, String> bestProductByRegion(List<Sale> sales) {
        return Map.of();
    }

    static String summary(List<Sale> sales) {
        return "";
    }
}
```

```java solution
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

record Sale(String region, String product, int units, double unitPrice) {}

class Report {
    static Map<String, Double> revenueByRegion(List<Sale> sales) {
        return sales.stream().collect(Collectors.groupingBy(Sale::region, TreeMap::new,
                Collectors.summingDouble(s -> s.units() * s.unitPrice())));
    }

    static Map<String, String> bestProductByRegion(List<Sale> sales) {
        Map<String, Map<String, Integer>> units = sales.stream().collect(Collectors.groupingBy(Sale::region, TreeMap::new,
                Collectors.groupingBy(Sale::product, Collectors.summingInt(Sale::units))));
        Map<String, String> best = new TreeMap<>();
        units.forEach((region, perProduct) -> best.put(region, perProduct.entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed().thenComparing(Map.Entry.comparingByKey()))
                .findFirst().orElseThrow().getKey()));
        return best;
    }

    static String summary(List<Sale> sales) {
        int units = sales.stream().mapToInt(Sale::units).sum();
        double avg = sales.stream().mapToDouble(Sale::unitPrice).average().orElse(0);
        return String.format("%d sales, %d units, avg price %.2f", sales.size(), units, avg);
    }
}
```

```java tests
import java.util.List;

class Main {
    static final List<Sale> SALES = List.of(
            new Sale("north", "pen", 10, 1.5), new Sale("south", "pad", 4, 3.0),
            new Sale("north", "pad", 2, 3.0), new Sale("north", "pen", 5, 1.5),
            new Sale("south", "ink", 4, 7.0), new Sale("east", "pen", 1, 2.0));

    public static void main(String[] args) {
        Check.eq("revenueByRegion", () -> Report.revenueByRegion(SALES).toString(), "{east=2.0, north=28.5, south=40.0}");
        Check.eq("bestProductByRegion", () -> Report.bestProductByRegion(SALES).toString(), "{east=pen, north=pen, south=ink}");
        Check.eq("summary", () -> Report.summary(SALES), "6 sales, 26 units, avg price 3.00");
        Check.eq("summary of none", () -> Report.summary(List.of()), "0 sales, 0 units, avg price 0.00");
        Check.done();
    }
}
```

**Line by line.** `groupingBy(Sale::region, TreeMap::new, summingDouble(...))` groups by region into a sorted map and sums each group's revenue in a single pass. For the best product, a *nested* `groupingBy` builds region → product → total units; then, per region, the product entries are sorted by units descending and name ascending, and the first one wins (the "south" region has a tie between `pad` and `ink`, both 4 units, which the name breaks). `mapToDouble(...).average()` returns an `OptionalDouble`, empty for no sales, hence `orElse(0)`.
:::

## 12.6 Primitive streams

`IntStream`, `LongStream` and `DoubleStream` avoid boxing and add numeric operations.

```java
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

class Main {
    public static void main(String[] args) {
        System.out.println(IntStream.range(0, 5).sum() + " " + IntStream.rangeClosed(1, 5).reduce(1, (a, b) -> a * b));
        IntSummaryStatistics st = IntStream.of(4, 8, 15, 16, 23, 42).summaryStatistics();
        System.out.println(st.getMin() + " " + st.getMax() + " " + st.getAverage() + " " + st.getSum());

        List<String> words = List.of("stream", "map", "filter");
        int totalLetters = words.stream().mapToInt(String::length).sum();      // Stream<String> -> IntStream
        List<Integer> boxed = IntStream.range(0, 4).boxed().toList();         // IntStream -> Stream<Integer>
        System.out.println(totalLetters + " " + boxed);

        long primes = IntStream.rangeClosed(2, 100_000)
                .filter(n -> IntStream.rangeClosed(2, (int) Math.sqrt(n)).noneMatch(d -> n % d == 0))
                .count();
        System.out.println("primes up to 100 000: " + primes);

        double pi = 4 * IntStream.range(0, 1_000_000).mapToDouble(k -> (k % 2 == 0 ? 1.0 : -1.0) / (2 * k + 1)).sum();
        System.out.println("Leibniz π ≈ " + pi);
        System.out.println("hello".chars().filter(c -> c == 'l').count() + " "
                + Stream.of("a", "bb", "ccc").mapToInt(String::length).max().getAsInt());
    }
}
```

`IntStream.range(a, b)` is the stream form of `for (int i = a; i < b; i++)`. Prefer primitive streams for numeric work: a `Stream<Integer>` boxes every element, which is several times slower and creates garbage.

:::exercise Number crunching with IntStream
Write in class `Num`:

- `static boolean isPerfect(int n)`: true if n equals the sum of its proper divisors (6 = 1 + 2 + 3);
- `static int[] perfectUpTo(int limit)`: all perfect numbers ≤ limit;
- `static double mean(int[] xs)` and `static double stdDev(int[] xs)` (population standard deviation), both `NaN` for an empty array.

Use `IntStream` (no explicit loops).

```java starter
class Num {
    static boolean isPerfect(int n) {
        return false;
    }

    static int[] perfectUpTo(int limit) {
        return new int[0];
    }

    static double mean(int[] xs) {
        return 0;
    }

    static double stdDev(int[] xs) {
        return 0;
    }
}
```

```java solution
import java.util.Arrays;
import java.util.stream.IntStream;

class Num {
    static boolean isPerfect(int n) {
        return n > 1 && IntStream.rangeClosed(1, n / 2).filter(d -> n % d == 0).sum() == n;
    }

    static int[] perfectUpTo(int limit) {
        return IntStream.rangeClosed(2, limit).filter(Num::isPerfect).toArray();
    }

    static double mean(int[] xs) {
        return Arrays.stream(xs).average().orElse(Double.NaN);
    }

    static double stdDev(int[] xs) {
        double m = mean(xs);
        return Math.sqrt(Arrays.stream(xs).mapToDouble(x -> (x - m) * (x - m)).average().orElse(Double.NaN));
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("6 is perfect", () -> Num.isPerfect(6));
        Check.ok("28 is perfect", () -> Num.isPerfect(28));
        Check.ok("12 is not", () -> !Num.isPerfect(12));
        Check.ok("1 is not", () -> !Num.isPerfect(1));
        Check.eq("perfect up to 10 000", () -> Num.perfectUpTo(10_000), new int[] {6, 28, 496, 8128});
        Check.close("mean", () -> Num.mean(new int[] {2, 4, 4, 4, 5, 5, 7, 9}), 5.0, 1e-12);
        Check.close("stdDev", () -> Num.stdDev(new int[] {2, 4, 4, 4, 5, 5, 7, 9}), 2.0, 1e-12);
        Check.ok("empty gives NaN", () -> Double.isNaN(Num.mean(new int[0])) && Double.isNaN(Num.stdDev(new int[0])));
        Check.done();
    }
}
```

**Line by line.** Proper divisors of n are at most n/2, so `rangeClosed(1, n / 2)` with a divisibility filter finds them all, and `sum()` adds them; `n > 1` excludes 1, whose only divisor is itself. `perfectUpTo` reuses `isPerfect` as a method reference and collects to an `int[]` with `toArray()`. `average()` returns `OptionalDouble`, which `orElse(Double.NaN)` turns into the requested result for empty input. The standard deviation is the square root of the mean squared deviation from the mean, computed in a second pass.
:::

## 12.7 Infinite streams, side effects and parallelism

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

class Main {
    public static void main(String[] args) {
        List<Long> powers = Stream.iterate(1L, x -> x * 3).limit(10).toList();
        List<Integer> collatz = Stream.iterate(27, n -> n != 1, n -> n % 2 == 0 ? n / 2 : 3 * n + 1).toList();
        System.out.println(powers + "  collatz(27) has " + collatz.size() + " terms");
        System.out.println(Stream.generate(() -> "ab").limit(3).collect(Collectors.joining()));

        java.util.List<Integer> unsafe = new java.util.ArrayList<>();
        String outcome;
        try {
            IntStream.range(0, 100_000).parallel().forEach(unsafe::add);  // WRONG: shared mutable state
            outcome = unsafe.size() + " elements";
        } catch (RuntimeException e) {
            outcome = e.getClass().getSimpleName();
        }
        List<Integer> safe = IntStream.range(0, 100_000).parallel().boxed().toList();
        System.out.println("forEach + ArrayList.add: " + outcome + " (expected 100000; varies from run to run); toList: " + safe.size());

        long t0 = System.nanoTime();
        long s1 = IntStream.rangeClosed(1, 20_000_000).mapToLong(i -> (long) i * i % 7).sum();
        long t1 = System.nanoTime();
        long s2 = IntStream.rangeClosed(1, 20_000_000).parallel().mapToLong(i -> (long) i * i % 7).sum();
        long t2 = System.nanoTime();
        System.out.printf("sequential %d ms, parallel %d ms on %d cores, same result %b%n",
                (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, Runtime.getRuntime().availableProcessors(), s1 == s2);
    }
}
```

- `Stream.iterate(seed, next)` is infinite; bound it with `limit` or `takeWhile`, or use the three-argument form `iterate(seed, hasNext, next)` (a `for` loop as a stream).
- **Lambdas in pipelines should be stateless and free of side effects.** Mutating an outside collection from `forEach` or `map` is a bug waiting for parallelism. Let collectors build results.
- **Parallel streams** split the source and process the parts on the common fork-join pool (Module 24). They help only when there is a lot of CPU work per element, the source splits well (arrays, `ArrayList`, `IntStream.range`; not `LinkedList` or `iterate`), and the operations are stateless and associative. For small data or I/O, they are usually slower. Measure (Module 22).

:::quiz multi
Which are good candidates for `.parallel()`?
- [x] Summing an expensive pure function over `IntStream.range(0, 50_000_000)`
- [ ] Processing 20 elements
- [ ] A pipeline whose `forEach` appends to a shared `ArrayList`
- [x] Filtering a large array with a CPU-heavy predicate and collecting with `toList()`
- [ ] Reading lines of a file one by one and calling a web service for each
> Parallelism needs plenty of independent CPU work and a splittable source; I/O-bound work needs different tools (virtual threads, Module 24).
:::

## 12.8 Streams or loops?

Use streams when the computation is a natural pipeline of transformations, filters and aggregations: they are concise, hard to get subtly wrong, and parallelisable. Use loops when you need to break out at complex conditions, mutate several local variables, handle checked exceptions, work with indices of neighbouring elements, or when profiling shows the stream version is slower in a hot path. Both compile to similar machine code after JIT optimisation for simple cases; boxing (`Stream<Integer>`) is the main performance trap.

:::exercise Sliding windows and pairs
Write in class `Win`:

- `static List<Double> movingAverage(List<Double> xs, int k)`: the averages of every window of `k` consecutive values (`IntStream.rangeClosed(0, n - k)` over the start indices); an empty list if `k > n`; `IllegalArgumentException` if `k < 1`;
- `static List<String> pairs(List<String> xs)`: all unordered pairs `"a-b"` with a before b in the list (i < j), in order, using a nested `IntStream` with `flatMap`/`mapToObj`.

```java starter
import java.util.List;

class Win {
    static List<Double> movingAverage(List<Double> xs, int k) {
        return List.of();
    }

    static List<String> pairs(List<String> xs) {
        return List.of();
    }
}
```

```java solution
import java.util.List;
import java.util.stream.IntStream;

class Win {
    static List<Double> movingAverage(List<Double> xs, int k) {
        if (k < 1) {
            throw new IllegalArgumentException("k < 1");
        }
        int n = xs.size();
        if (k > n) {
            return List.of();
        }
        return IntStream.rangeClosed(0, n - k)
                .mapToObj(start -> xs.subList(start, start + k).stream().mapToDouble(Double::doubleValue).average().orElseThrow())
                .toList();
    }

    static List<String> pairs(List<String> xs) {
        return IntStream.range(0, xs.size()).boxed()
                .flatMap(i -> IntStream.range(i + 1, xs.size()).mapToObj(j -> xs.get(i) + "-" + xs.get(j)))
                .toList();
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("moving average k=2", () -> Win.movingAverage(List.of(1.0, 3.0, 5.0, 7.0), 2), List.of(2.0, 4.0, 6.0));
        Check.eq("moving average k=n", () -> Win.movingAverage(List.of(1.0, 2.0, 6.0), 3), List.of(3.0));
        Check.eq("moving average k>n", () -> Win.movingAverage(List.of(1.0), 2), List.of());
        Check.throwsEx("k=0", IllegalArgumentException.class, () -> Win.movingAverage(List.of(1.0), 0));
        Check.eq("pairs", () -> Win.pairs(List.of("a", "b", "c")), List.of("a-b", "a-c", "b-c"));
        Check.eq("pairs of one", () -> Win.pairs(List.of("x")), List.of());
        Check.done();
    }
}
```

**Line by line.** Each window is the start index's `subList` view (no copying), averaged with a small inner stream; `orElseThrow` is safe because a window always has `k ≥ 1` elements. This version recomputes each window, O(n·k); a loop with a running sum is O(n), an example of when a loop beats a stream. In `pairs`, the outer `IntStream` is boxed so that `flatMap` can return a `Stream<String>` for each `i`; the inner range starts at `i + 1`, which produces each unordered pair once.
:::

## Challenge questions

**1.** Explain why `stream.map(...).filter(...).findFirst()` may call `map` fewer times than there are elements, while `stream.sorted().findFirst()` must look at all of them.

:::answer Answer
`map` and `filter` are stateless: each element passes through both independently, so the pipeline pulls elements one at a time and stops as soon as `findFirst` has a result. `sorted` is a stateful barrier: the smallest element could be the last one, so it must buffer and sort the whole input before it can emit anything. (Use `min(comparator)` instead of `sorted().findFirst()`: it is O(n) instead of O(n log n) and needs no buffer.)
:::

**2.** `Collectors.toMap(Person::city, Person::name)` throws `IllegalStateException: Duplicate key`. Why, and how do you fix it?

:::answer Answer
Two people live in the same city, and `toMap` without a merge function refuses to guess which name to keep. Supply a merge function, e.g. `(a, b) -> a + ", " + b` to join them, or use `groupingBy(Person::city, mapping(Person::name, toList()))` to get all names per city.
:::

**3.** Why is `list.stream().forEach(x -> result.add(f(x)))` considered bad style even for sequential streams?

:::answer Answer
It uses the stream only as a loop and moves the real work (building the result) into a side effect on external mutable state. That code breaks if someone adds `.parallel()` (`ArrayList` isn't thread-safe), obscures the intent, and gives up the library's ability to size and build the result efficiently. Write `List<R> result = list.stream().map(this::f).toList();` instead.
:::

## Module project: an earthquake analytics report

**Goal.** Analyse a dataset of earthquakes (time, place, region, magnitude, depth in km) given as CSV text, using streams only (no explicit loops):

- parse the lines into records, skipping malformed ones;
- count events per magnitude class (minor < 4, light < 5, moderate < 6, strong < 7, major ≥ 7);
- per region: count, maximum magnitude and mean depth, sorted by count descending;
- the five strongest events;
- the Gutenberg–Richter relation: for each integer magnitude M, the number of events with magnitude ≥ M, and its base-10 logarithm, which should fall roughly linearly with M;
- the correlation between magnitude and depth (Pearson's r), computed with `teeing` or a custom reduction.

:::answer Full solution with line-by-line explanation
```java
import java.util.Comparator;
import java.util.DoubleSummaryStatistics;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

record Quake(String time, String place, String region, double mag, double depth) {
    static Optional<Quake> parse(String line) {
        String[] f = line.split(",");
        if (f.length != 5) {
            return Optional.empty();
        }
        try {
            return Optional.of(new Quake(f[0].strip(), f[1].strip(), f[2].strip(),
                    Double.parseDouble(f[3].strip()), Double.parseDouble(f[4].strip())));
        } catch (NumberFormatException e) {
            return Optional.empty();
        }
    }

    String magClass() {
        return mag < 4 ? "1 minor" : mag < 5 ? "2 light" : mag < 6 ? "3 moderate" : mag < 7 ? "4 strong" : "5 major";
    }
}

class Main {
    static final String DATA = """
            2026-01-03T04:12,Hualien,Taiwan,5.8,22
            2026-01-07T19:40,Kermadec Islands,Pacific,6.9,35
            2026-01-11T08:02,Anchorage,Alaska,4.1,41
            2026-01-12T13:55,Valparaiso,Chile,7.3,30
            2026-01-15T01:20,Ridgecrest,California,3.2,8
            bad line without enough fields
            2026-01-19T22:31,Hokkaido,Japan,6.1,52
            2026-01-21T05:47,Kodiak,Alaska,5.2,18
            2026-01-24T11:09,Parkfield,California,2.9,10
            2026-01-27T16:33,Sendai,Japan,4.8,45
            2026-02-02T09:15,Arequipa,Peru,6.4,105
            2026-02-05T03:01,Tonga Trench,Pacific,5.6,210
            2026-02-08T14:44,San Juan Bautista,California,3.8,7
            2026-02-11T18:18,Iquique,Chile,5.9,28
            2026-02-14T07:27,Fairbanks,Alaska,3.5,15
            2026-02-17T21:52,Izu Islands,Japan,5.0,95
            2026-02-20T12:36,Santiago,Chile,4.4,90
            2026-02-23T00:05,Fiji,Pacific,7.6,560
            2026-02-26T15:58,Los Angeles,California,4.6,12
            2026-03-01T06:41,Kyushu,Japan,3.9,10
            2026-03-04T10:22,Aleutians,Alaska,6.6,33
            2026-03-07T23:13,Lima,Peru,4.9,60,extra
            2026-03-10T17:49,Osaka,Japan,2.7,9
            2026-03-13T02:30,Antofagasta,Chile,5.3,47
            2026-03-16T13:04,Tokyo Bay,Japan,4.2,38
            2026-03-19T20:20,Juneau,Alaska,2.8,5
            2026-03-22T09:55,Samoa,Pacific,5.1,15
            2026-03-25T04:38,Napa,California,4.0,11
            2026-03-28T16:16,Cusco,Peru,3.6,24
            2026-03-31T11:11,Taipei,Taiwan,4.3,7
            """;

    public static void main(String[] args) {
        List<Quake> qs = DATA.lines().map(Quake::parse).flatMap(Optional::stream).toList();
        long rejected = DATA.lines().count() - qs.size();
        System.out.println(qs.size() + " events parsed, " + rejected + " lines rejected\n");

        System.out.println("By magnitude class:");
        qs.stream().collect(Collectors.groupingBy(Quake::magClass, TreeMap::new, Collectors.counting()))
                .forEach((cls, n) -> System.out.printf("  %-10s %2d %s%n", cls.substring(2), n, "■".repeat(n.intValue())));

        System.out.println("\nBy region (most active first):");
        Map<String, DoubleSummaryStatistics> magStats = qs.stream()
                .collect(Collectors.groupingBy(Quake::region, Collectors.summarizingDouble(Quake::mag)));
        Map<String, Double> meanDepth = qs.stream()
                .collect(Collectors.groupingBy(Quake::region, Collectors.averagingDouble(Quake::depth)));
        magStats.entrySet().stream()
                .sorted(Map.Entry.<String, DoubleSummaryStatistics>comparingByValue(Comparator.comparingLong(DoubleSummaryStatistics::getCount))
                        .reversed().thenComparing(Map.Entry.comparingByKey()))
                .forEach(e -> System.out.printf("  %-11s n=%d  max M%.1f  mean depth %5.1f km%n",
                        e.getKey(), e.getValue().getCount(), e.getValue().getMax(), meanDepth.get(e.getKey())));

        System.out.println("\nFive strongest:");
        qs.stream().sorted(Comparator.comparingDouble(Quake::mag).reversed()).limit(5)
                .forEach(q -> System.out.printf("  M%.1f  %-17s %-10s %s, %3.0f km deep%n", q.mag(), q.place(), q.region(), q.time().substring(0, 10), q.depth()));

        System.out.println("\nGutenberg–Richter: N(≥M) and log10 N");
        IntStream.rangeClosed(2, 7).forEach(m -> {
            long n = qs.stream().filter(q -> q.mag() >= m).count();
            System.out.printf("  M≥%d %3d  log10 N = %.2f%n", m, n, n > 0 ? Math.log10(n) : Double.NaN);
        });

        double r = qs.stream().collect(Collectors.teeing(
                Collectors.summarizingDouble(Quake::mag),
                Collectors.summarizingDouble(Quake::depth),
                (sm, sd) -> {
                    double mx = sm.getAverage(), my = sd.getAverage();
                    double cov = qs.stream().mapToDouble(q -> (q.mag() - mx) * (q.depth() - my)).sum();
                    double vx = qs.stream().mapToDouble(q -> (q.mag() - mx) * (q.mag() - mx)).sum();
                    double vy = qs.stream().mapToDouble(q -> (q.depth() - my) * (q.depth() - my)).sum();
                    return cov / Math.sqrt(vx * vy);
                }));
        System.out.printf("%nPearson correlation between magnitude and depth: r = %.3f%n", r);

        String deepest = qs.stream().max(Comparator.comparingDouble(Quake::depth)).map(Quake::place).orElse("?");
        System.out.println("Deepest event: " + deepest);
    }
}
```

**Parsing without exceptions escaping.** `Quake.parse` returns `Optional<Quake>`, empty for malformed lines (wrong field count or unparsable numbers). `map(Quake::parse).flatMap(Optional::stream)` then keeps only the successful parses: each `Optional` becomes a stream of zero or one elements, and `flatMap` merges them. `String.lines()` streams the text block's lines.

**Classes.** The class label starts with a digit (`"3 moderate"`) so that a `TreeMap` sorts the classes from weakest to strongest; the digit is cut off when printing. `"■".repeat(n)` turns the counts into a bar chart.

**Per-region statistics** use two collectors over the same grouping: `summarizingDouble` gives count, min, max and average magnitude in one object, and `averagingDouble` gives the mean depth. The entries are then streamed and sorted by count descending with the region name as tie-breaker; the explicit type witness `Map.Entry.<String, DoubleSummaryStatistics>comparingByValue(...)` helps the compiler infer types through `.reversed()`.

**Gutenberg–Richter.** For each magnitude threshold, a fresh stream counts the events at or above it. In real catalogues `log10 N` falls by roughly 1 per unit of magnitude (the "b-value" is about 1); this tiny sample shows the same downward trend.

**Correlation with `teeing`.** Two summarising collectors run side by side and give the means; the merger then computes covariance and variances in further passes over the list. Pearson's r near 0 means no linear relation; a positive r means deeper quakes tend to be stronger. Here r ≈ 0.5, but most of it comes from one point, the 560 km deep M7.6 Fiji event: a reminder that a correlation coefficient is sensitive to outliers, so always look at the data too.

**Extensions.** Read a real catalogue (the USGS publishes CSV feeds) with `Files.lines` (Module 14); bin events by week with `java.time` (Module 13); fit the b-value by least squares on the Gutenberg–Richter table; run the per-region statistics in parallel and compare timings (Module 22).
:::
