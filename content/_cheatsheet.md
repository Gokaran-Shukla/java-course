# Cheat sheet

The essentials of the whole course on one page. Each section links back to its module.

## Run, compile, inspect ([Module 1](modules/01-how-java-works.html), [Module 15](modules/15-packages-modules-and-builds.html), [Module 20](modules/20-jvm-internals.html))

| Purpose | Command |
|---|---|
| run a single file directly (Java 11+) | `java Main.java` |
| compile, then run | `javac -Xlint:all -d out src/*.java` then `java -cp out Main` |
| run with assertions | `java -ea Main` |
| look at bytecode | `javap -c -p Main.class` |
| interactive shell | `jshell` |
| list a running JVM's threads / heap / flags | `jcmd <pid> Thread.print` · `jcmd <pid> GC.heap_info` · `jcmd <pid> VM.flags` |
| record a profile | `java -XX:StartFlightRecording=duration=60s,filename=app.jfr …` |
| custom runtime | `jlink --add-modules java.base,java.sql --strip-debug --output rt` |
| Maven / Gradle | `mvn -q test` · `mvn package` · `./gradlew test` · `./gradlew build` |

## Primitive types ([Module 2](modules/02-types-and-operators.html))

| Type | Bits | Range / notes | Literal |
|---|---|---|---|
| `byte` | 8 | −128 … 127 | `(byte) 7` |
| `short` | 16 | −32 768 … 32 767 | `(short) 7` |
| `char` | 16 | 0 … 65 535 (a UTF-16 code unit) | `'a'`, `'\u00e9'` |
| `int` | 32 | about ±2.1 × 10⁹; overflow wraps silently | `42`, `0x2A`, `0b101`, `1_000_000` |
| `long` | 64 | about ±9.2 × 10¹⁸ | `42L` |
| `float` | 32 | ~7 significant digits | `1.5f` |
| `double` | 64 | ~16 significant digits; `0.1 + 0.2 != 0.3` | `1.5`, `1e-9` |
| `boolean` | — | `true` / `false`, not a number | |

Checked arithmetic: `Math.addExact`, `Math.multiplyExact`, `Math.toIntExact`. Money: `BigDecimal` from a **string**. Exact integers: `BigInteger`. Compare doubles with a tolerance; `Double.compare` for ordering; `NaN != NaN`.

## Operators, tightest first ([Module 2](modules/02-types-and-operators.html))

postfix `x++` › unary `++x -x !x ~x (cast)` › `* / %` › `+ -` › `<< >> >>>` › `< <= > >= instanceof` › `== !=` › `&` › `^` › `|` › `&&` › `||` › `?:` › `-> = += …`

Traps: integer division truncates (`7 / 2 == 3`, `-7 / 2 == -3`); `%` keeps the dividend's sign; `==` on objects compares **references** (use `equals`); `"a" + 1 + 2` is `"a12"`; compound assignment casts silently (`b += 300` on a byte).

## Control flow ([Module 3](modules/03-control-flow-and-methods.html), [Module 7](modules/07-interfaces-records-enums-sealed.html))

```java norun
for (int i = 0; i < n; i++) { … }          for (var x : list) { … }          while (cond) { … }
outer: for (…) { for (…) { if (done) break outer; } }

String size = switch (n) {                  // switch expression: no fall-through, must be exhaustive
    case 0 -> "none";
    case 1, 2 -> "few";
    default -> { var s = "many"; yield s; }
};

double area = switch (shape) {              // pattern matching over a sealed hierarchy (Java 21)
    case Circle(double r) -> Math.PI * r * r;
    case Rect(double w, double h) when w == h -> w * w;
    case Rect(double w, double h) -> w * h;
};

if (obj instanceof String s && !s.isEmpty()) { … }     // type pattern binds s
```

## Classes, records, enums, sealed types ([Module 5](modules/05-classes-and-objects.html)–[7](modules/07-interfaces-records-enums-sealed.html))

```java norun
final class Point {                                     // a classic class: state + behaviour
    private final double x, y;
    Point(double x, double y) { this.x = x; this.y = y; }
    @Override public boolean equals(Object o) { return o instanceof Point p && x == p.x && y == p.y; }
    @Override public int hashCode() { return Objects.hash(x, y); }   // equals and hashCode go together
}

record Range(int lo, int hi) {                          // immutable data carrier: constructor, accessors, equals,
    Range { if (lo > hi) throw new IllegalArgumentException(); }   // hashCode, toString for free; compact constructor validates
    int length() { return hi - lo; }
}

enum Planet { MERCURY(3.303e23), EARTH(5.976e24); final double mass; Planet(double m) { mass = m; } }

sealed interface Shape permits Circle, Rect {}          // closed set of subtypes → exhaustive switches
record Circle(double r) implements Shape {}
record Rect(double w, double h) implements Shape {}
```

| Access | class | package | subclass | world |
|---|---|---|---|---|
| `private` | ✓ | | | |
| (none) | ✓ | ✓ | | |
| `protected` | ✓ | ✓ | ✓ | |
| `public` | ✓ | ✓ | ✓ | ✓ |

Prefer composition to inheritance, interfaces to abstract classes, immutable objects, and `final` fields. Override with `@Override`. Static methods aren't polymorphic; fields aren't either.

## Exceptions ([Module 8](modules/08-exceptions.html))

- **Checked** (`IOException`, `SQLException`): must be caught or declared. **Unchecked** (`RuntimeException` subclasses): programming errors and invalid arguments. **Errors** (`OutOfMemoryError`, `StackOverflowError`): don't catch.
- `try (var in = Files.newBufferedReader(p)) { … }` closes resources in reverse order, even on exceptions; suppressed exceptions are kept.
- Wrap with a cause: `throw new StorageException("saving " + id, e)`. Never swallow (`catch (Exception e) {}`).
- Validate early: `Objects.requireNonNull(x, "x")`, `if (n < 0) throw new IllegalArgumentException("n < 0: " + n)`.

## Generics ([Module 9](modules/09-generics.html))

```java norun
static <T extends Comparable<? super T>> T max(Collection<? extends T> items) { … }
```

**PECS**: *producer* `extends`, *consumer* `super` (`Collections.copy(List<? super T> dst, List<? extends T> src)`). Type arguments are **erased** at run time: no `new T()`, no `instanceof List<String>`, no generic arrays; pass a `Class<T>` or a `Supplier<T>` instead.

## Collections ([Module 10](modules/10-collections.html))

| Need | Use | Cost |
|---|---|---|
| list, index access | `ArrayList` | get O(1), add at end amortised O(1), insert in middle O(n) |
| queue / stack / deque | `ArrayDeque` | O(1) at both ends (not `Stack`, not `LinkedList`) |
| priority queue | `PriorityQueue` | offer/poll O(log n), peek O(1) |
| set / map, no order | `HashSet` / `HashMap` | O(1) expected; needs good `equals`/`hashCode` |
| insertion order | `LinkedHashSet` / `LinkedHashMap` | O(1); LRU cache with `accessOrder` + `removeEldestEntry` |
| sorted, ranges | `TreeSet` / `TreeMap` | O(log n); `floor`, `ceiling`, `headMap`, `subSet` |
| concurrent map | `ConcurrentHashMap` | lock-striped; `merge`, `compute` are atomic per key |
| immutable | `List.of`, `Set.of`, `Map.of`, `List.copyOf` | no nulls; throws on modification |

Useful map idioms: `counts.merge(word, 1, Integer::sum)`, `groups.computeIfAbsent(k, x -> new ArrayList<>()).add(v)`, `map.getOrDefault(k, 0)`. Don't modify a collection while iterating it (use `removeIf` or an `Iterator`).

## Lambdas and functional interfaces ([Module 11](modules/11-lambdas-and-functional-interfaces.html))

| Interface | Method | Example |
|---|---|---|
| `Supplier<T>` | `T get()` | `ArrayList::new` |
| `Consumer<T>` | `void accept(T)` | `System.out::println` |
| `Function<T,R>` | `R apply(T)` | `String::length` |
| `BiFunction<T,U,R>` | `R apply(T,U)` | `Math::max` |
| `Predicate<T>` | `boolean test(T)` | `String::isBlank` |
| `UnaryOperator<T>` / `BinaryOperator<T>` | | `String::trim` / `Integer::sum` |
| primitive versions | `IntFunction`, `ToIntFunction`, `IntBinaryOperator`, … | avoid boxing |

Comparators: `Comparator.comparing(Person::last).thenComparing(Person::first).reversed()`; `Comparator.nullsLast(...)`. Lambdas capture only **effectively final** variables.

## Streams ([Module 12](modules/12-streams.html))

```java norun
Map<String, Long> byDept = people.stream()
        .filter(p -> p.age() >= 18)
        .collect(Collectors.groupingBy(Person::dept, TreeMap::new, Collectors.counting()));

int total = orders.stream().mapToInt(Order::qty).sum();
String csv = names.stream().sorted().collect(Collectors.joining(", ", "[", "]"));
Optional<Person> oldest = people.stream().max(Comparator.comparingInt(Person::age));
List<String> words = lines.stream().flatMap(l -> Arrays.stream(l.split("\\s+"))).distinct().toList();
```

Streams are lazy and single-use; intermediate ops build a pipeline, a terminal op runs it. No side effects in lambdas. `parallel()` only for large, CPU-bound, splittable work. `Optional` is for return values: use `map`, `orElse`, `orElseThrow`, never `get()` without checking.

## Text, regex, time ([Module 13](modules/13-text-regex-and-time.html))

- `StringBuilder` in loops; `String.join`, `"%d items".formatted(n)`, text blocks `"""…"""`, `strip()`, `lines()`, `repeat()`.
- `Pattern p = Pattern.compile("(?<key>\\w+)=(?<val>\\d+)")` once (static final); `Matcher m = p.matcher(s); while (m.find()) m.group("key")`. Beware nested quantifiers (ReDoS).
- `java.time`: `Instant` (a moment, UTC), `LocalDate`/`LocalDateTime` (no zone), `ZonedDateTime` (with zone), `Duration` (seconds/nanos) vs `Period` (days/months). Format with `DateTimeFormatter.ISO_LOCAL_DATE`. Never `Date`/`Calendar` in new code.

## Files and I/O ([Module 14](modules/14-io-and-nio.html))

```java norun
List<String> lines = Files.readAllLines(path);                          // small files
try (Stream<String> s = Files.lines(path)) { … }                        // large files, lazily
try (BufferedWriter w = Files.newBufferedWriter(path)) { w.write(…); }  // always buffered, always UTF-8 by default (18+)
Files.writeString(path, text);   Files.createDirectories(dir);   Files.move(tmp, target, ATOMIC_MOVE);
try (Stream<Path> walk = Files.walk(root)) { walk.filter(Files::isRegularFile)… }
```

Write to a temporary file and move it into place for crash-safe saves. Binary: `DataOutputStream` (big-endian), `ByteBuffer.order(...)`.

## Testing ([Module 16](modules/16-testing.html))

JUnit 5: `@Test`, `@ParameterizedTest @CsvSource`, `assertEquals(expected, actual)`, `assertThrows(X.class, () -> …)`, `assertAll(...)`. Test behaviour, not implementation; one reason to fail per test; arrange–act–assert; fakes over mocks where possible; property-based tests (jqwik) for invariants; measure coverage with JaCoCo but don't worship it.

## Algorithms at a glance ([Module 17](modules/17-data-structures.html), [Module 18](modules/18-algorithms.html))

| Task | Tool | Cost |
|---|---|---|
| sort | `Arrays.sort` (dual-pivot quicksort for primitives; stable TimSort for objects), `list.sort(cmp)` | O(n log n) |
| search sorted array | `Arrays.binarySearch` / `Collections.binarySearch` | O(log n) |
| shortest path, unweighted | BFS with `ArrayDeque` | O(V + E) |
| shortest path, weighted ≥ 0 | Dijkstra with `PriorityQueue` | O((V + E) log V) |
| top k of n | `PriorityQueue` of size k | O(n log k) |
| connectivity | union–find with path compression | ~O(1) per operation |
| overlapping subproblems | dynamic programming (table or memoised recursion) | |

## Design principles ([Module 19](modules/19-design-patterns.html))

SOLID; program to interfaces; inject dependencies through constructors; immutable values; small classes with one reason to change. Modern Java replaces many patterns: **strategy** → a lambda; **visitor** → sealed types + `switch`; **builder** → a record with a static factory or a builder for many optional fields; **singleton** → an enum or a single injected instance; **observer** → listeners as `Consumer`s.

## The JVM, memory and GC ([Module 20](modules/20-jvm-internals.html)–[22](modules/22-performance.html))

| Area | Holds | Flag |
|---|---|---|
| heap | objects, arrays | `-Xms` `-Xmx`, `-XX:MaxRAMPercentage=75` in containers |
| thread stacks | frames, locals | `-Xss` |
| metaspace | class metadata | `-XX:MaxMetaspaceSize` |

| Collector | Flag | Good for |
|---|---|---|
| G1 (default) | `-XX:+UseG1GC` | balanced throughput and pause times |
| ZGC | `-XX:+UseZGC` | sub-millisecond pauses, large heaps |
| Parallel | `-XX:+UseParallelGC` | batch throughput |
| Serial | `-XX:+UseSerialGC` | tiny heaps, single core |

Classes load lazily; methods are interpreted, then JIT-compiled (C1, then C2) when hot, with inlining and escape analysis. Benchmark with **JMH**, never with a `nanoTime` loop around cold code. Profile before optimising (JFR, async-profiler). Allocation is cheap; retaining memory is not.

## Concurrency ([Module 23](modules/23-concurrency-threads-and-memory-model.html), [Module 24](modules/24-concurrency-executors-and-virtual-threads.html))

```java norun
try (var ex = Executors.newVirtualThreadPerTaskExecutor()) {          // one cheap thread per blocking task
    List<Future<String>> fs = urls.stream().map(u -> ex.submit(() -> fetch(u))).toList();
    for (var f : fs) results.add(f.get());
}
CompletableFuture.supplyAsync(this::load, pool).thenApply(this::parse).orTimeout(2, SECONDS).exceptionally(e -> fallback);
```

- **Happens-before**: unlock → later lock, `volatile` write → read, `Thread.start` → thread's actions, thread's actions → `join`. Without one, another thread may never see your write.
- Shared mutable state needs `synchronized`, a `Lock`, atomics (`AtomicLong`, `LongAdder`) or a concurrent collection. Better: don't share; confine or make immutable.
- Avoid deadlock by acquiring locks in one global order; never call unknown code while holding a lock.
- `ExecutorService`: fixed pool for CPU work (≈ number of cores), virtual threads for blocking I/O. Always shut down (try-with-resources). Handle `InterruptedException` by restoring the flag.

## Reflection, networking, native ([Module 25](modules/25-reflection-and-annotations.html), [Module 26](modules/26-networking-and-http.html), [Module 28](modules/28-native-code-ffm-and-jni.html))

- Reflection: `cls.getDeclaredFields()`, `m.invoke(obj, args)` (unwrap `InvocationTargetException`), annotations with `@Retention(RUNTIME)`; cache lookups; prefer `MethodHandle`s on hot paths.
- HTTP client: one shared `HttpClient`; set connect and request timeouts; check `statusCode()`; retry only idempotent requests, with exponential backoff and jitter.
- Sockets: close everything; set `setSoTimeout`; bound every input; one virtual thread per connection.
- FFM (Java 22+): `Arena.ofConfined()` → `arena.allocate(layout)`; `Linker.nativeLinker().downcallHandle(symbol, FunctionDescriptor.of(ret, args…))`; run with `--enable-native-access=ALL-UNNAMED`.

## Production checklist ([Module 29](modules/29-java-in-practice.html))

- SQL only through `PreparedStatement` parameters; transactions for multi-step changes; a connection pool; migrations with Flyway/Liquibase.
- Structured logs (JSON) with levels used consistently and a trace ID per request; log exceptions once; never log secrets.
- Configuration layered (defaults → file → environment → arguments), read once, typed, validated, failing fast.
- Metrics: counters, gauges and **percentile** latencies; liveness and readiness checks; tracing with OpenTelemetry.
- Graceful shutdown on SIGTERM; set container memory with `MaxRAMPercentage`; consider jlink, AOT cache or native image for start-up.
