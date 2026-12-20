---
title: Performance and Benchmarking
part: Part V · The JVM, Performance and Concurrency
focus: ★★★ Core
time: 9 h
summary: A method for performance work (measure, find the bottleneck, change one thing, measure again); why naive timing lies (warm-up, dead-code elimination, constant folding, on-stack replacement, GC noise); writing a careful micro-benchmark harness and using JMH; profiling with JDK Flight Recorder and async-profiler, and reading flame graphs; the memory hierarchy and cache effects; data layout (arrays of structures versus structures of arrays); branch prediction; the cost of boxing, streams and megamorphic calls; strings and collections in hot paths; algorithmic improvements first; Amdahl's law and when parallelism helps. Project: optimising k-means clustering step by step, from a naive object-and-stream version to a cache-friendly parallel one, measuring each change.
---

"Make it work, make it right, make it fast", in that order. Most code is fast enough; the few places that aren't should be found by **measuring**, not guessing, and improved one measured step at a time. This module shows how to measure Java code correctly (harder than it looks, because the JIT and GC change what you're measuring), how to find where time goes, and which improvements actually matter on modern hardware: better algorithms first, then memory layout, then avoiding hidden overheads.

## 22.1 A method for performance work

1. **Define the goal** in numbers: "p99 latency under 50 ms", "process the daily file in under 10 minutes". Without a target you can't know when to stop.
2. **Measure the whole system** under realistic load, and keep the measurement reproducible.
3. **Profile** to find where time actually goes. The bottleneck is rarely where intuition says.
4. **Change one thing** and measure again, keeping the change only if it helps measurably. Keep correctness tests running.
5. **Stop** when the goal is met: every optimisation costs readability.

Typical sizes of improvement, roughly in order of how much they can give: a better **algorithm or data structure** (10× to 1000×), **avoiding unnecessary work** (caching, batching, doing less I/O: 2× to 100×), **memory layout and allocation** (2× to 10×), **parallelism** (up to the number of cores, if the work allows), micro-tuning (a few percent).

## 22.2 Why naive timing lies

```java
class Main {
    static double work(int n) {
        double s = 0;
        for (int i = 1; i <= n; i++) {
            s += Math.sqrt(i);
        }
        return s;
    }

    public static void main(String[] args) {
        for (int round = 1; round <= 6; round++) {               // warm-up effect
            long t0 = System.nanoTime();
            double r = work(1_000_000);
            long t1 = System.nanoTime();
            System.out.printf("round %d: %6.2f ms  (result %.0f)%n", round, (t1 - t0) / 1e6, r);
        }

        long t0 = System.nanoTime();
        for (int i = 0; i < 100_000_000; i++) {
            Math.sqrt(i);                                          // result unused: may be eliminated entirely
        }
        long t1 = System.nanoTime();
        System.out.printf("100 million unused sqrt calls: %.2f ms (suspiciously fast?)%n", (t1 - t0) / 1e6);

        t0 = System.nanoTime();
        double x = 0;
        for (int i = 0; i < 100_000_000; i++) {
            x += Math.sqrt(1234.5);                                // sqrt of a constant: computed once, not 100 million times
        }
        t1 = System.nanoTime();
        System.out.printf("100 million sqrt of a constant: %.2f ms, i.e. just the additions (x = %.1f)%n", (t1 - t0) / 1e6, x);
    }
}
```

What goes wrong in hand-written timing loops:

- **Warm-up**: the first rounds include interpretation and JIT compilation (Module 20). Measure only after the code is compiled, and report steady-state numbers separately from start-up.
- **Dead-code elimination**: a result that's never used lets the JIT delete the computation. Always consume results (sum them, print them, or use JMH's `Blackhole`).
- **Constant folding and hoisting**: computations on constants, or that don't change inside a loop, are done once; the second loop above costs only its 100 million dependent additions, not the square roots.
- **On-stack replacement**: a long loop inside `main` is compiled differently from the same code in a method called many times.
- **Noise**: GC pauses, other processes, CPU frequency scaling and thermal throttling. Repeat measurements and report a distribution (median, percentiles), not one number.
- `System.nanoTime()` is for measuring intervals (monotonic, nanosecond units, though not nanosecond accuracy); `System.currentTimeMillis()` is wall-clock time and can jump.

:::quiz multi
Which practices make a micro-benchmark more trustworthy?
- [x] Running warm-up iterations before measuring
- [x] Consuming each result so the JIT can't remove the computation
- [ ] Measuring a single run as precisely as possible
- [x] Reporting the median and spread of many measurements
- [ ] Using `System.currentTimeMillis()` for short intervals
> One measurement can't distinguish signal from noise; `currentTimeMillis` has coarse resolution and can jump when the clock is adjusted.
:::

:::exercise A small benchmark harness
Write `static double[] bench(Runnable task, int warmups, int runs)` in class `Bench` that runs `task` `warmups` times without measuring, then `runs` times measuring each run with `System.nanoTime()`, and returns `{median, min, max}` in milliseconds. Also write `static String summary(double[] stats)` returning `"median X ms (min Y, max Z)"` with two decimals (use `Locale.ROOT`). Throw `IllegalArgumentException` if `runs < 1`.

```java starter
class Bench {
    static double[] bench(Runnable task, int warmups, int runs) {
        return new double[3];
    }

    static String summary(double[] stats) {
        return "";
    }
}
```

```java solution
import java.util.Arrays;
import java.util.Locale;

class Bench {
    static double[] bench(Runnable task, int warmups, int runs) {
        if (runs < 1) {
            throw new IllegalArgumentException("runs < 1");
        }
        for (int i = 0; i < warmups; i++) {
            task.run();
        }
        double[] ms = new double[runs];
        for (int i = 0; i < runs; i++) {
            long t0 = System.nanoTime();
            task.run();
            ms[i] = (System.nanoTime() - t0) / 1e6;
        }
        Arrays.sort(ms);
        double median = runs % 2 == 1 ? ms[runs / 2] : (ms[runs / 2 - 1] + ms[runs / 2]) / 2;
        return new double[] {median, ms[0], ms[runs - 1]};
    }

    static String summary(double[] s) {
        return String.format(Locale.ROOT, "median %.2f ms (min %.2f, max %.2f)", s[0], s[1], s[2]);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("median within min and max", () -> {
            double[] s = Bench.bench(() -> { double x = 0; for (int i = 0; i < 100_000; i++) x += Math.sqrt(i); if (x < 0) System.out.println(); }, 5, 9);
            return s[1] <= s[0] && s[0] <= s[2] && s[1] >= 0;
        });
        Check.ok("warm-ups are not measured", () -> {
            int[] calls = {0};
            Bench.bench(() -> calls[0]++, 7, 3);
            return calls[0] == 10;
        });
        Check.ok("detects a slower task", () -> {
            double fast = Bench.bench(() -> { try { Thread.sleep(1); } catch (InterruptedException e) { } }, 1, 5)[0];
            double slow = Bench.bench(() -> { try { Thread.sleep(15); } catch (InterruptedException e) { } }, 1, 5)[0];
            return slow > fast + 5;
        });
        Check.eq("summary format", () -> Bench.summary(new double[] {1.5, 0.25, 3}), "median 1.50 ms (min 0.25, max 3.00)");
        Check.throwsEx("runs 0", IllegalArgumentException.class, () -> Bench.bench(() -> {}, 0, 0));
        Check.done();
    }
}
```

**Line by line.** Warm-up runs give the JIT a chance to compile the task before measurement. Each measured run is timed separately so the distribution is visible; the **median** is robust to occasional outliers such as a GC pause, while min and max show the spread. Sorting the samples gives all three at once. Formatting with `Locale.ROOT` makes the output identical on every machine (Module 13). For real work, use JMH, which also forks a fresh JVM per benchmark, prevents dead-code elimination and reports confidence intervals.
:::

## 22.3 JMH and profilers

**JMH** (Java Microbenchmark Harness, from the OpenJDK team) handles warm-up, forking, dead-code elimination, and statistics for you:

```java norun
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
@State(Scope.Thread)
public class SumBench {
    @Param({"1000", "1000000"})
    int n;
    int[] data;

    @Setup
    public void setup() { data = new java.util.Random(1).ints(n).toArray(); }

    @Benchmark
    public long loop() {
        long s = 0;
        for (int x : data) s += x;
        return s;                                  // returned values are consumed by JMH
    }

    @Benchmark
    public long stream() { return java.util.Arrays.stream(data).asLongStream().sum(); }

    @Benchmark
    public void boxed(Blackhole bh) {
        java.util.List<Integer> list = new java.util.ArrayList<>(n);
        for (int x : data) list.add(x);
        bh.consume(list.stream().mapToLong(Integer::longValue).sum());
    }
}
```

```text
Benchmark          (n)    Mode  Cnt      Score     Error  Units
SumBench.boxed     1000   avgt   10      6.412 ±   0.211  us/op
SumBench.boxed  1000000   avgt   10   9127.330 ± 412.005  us/op
SumBench.loop      1000   avgt   10      0.231 ±   0.004  us/op
SumBench.loop   1000000   avgt   10    238.115 ±   3.870  us/op
SumBench.stream    1000   avgt   10      0.274 ±   0.006  us/op
SumBench.stream 1000000   avgt   10    252.904 ±   5.112  us/op
```

(Illustrative results; your numbers depend on the machine.) The plain loop and the primitive stream are about equal; boxing every value costs over 30×.

**Profilers** show where a whole program spends time:

```bash
java -XX:StartFlightRecording=duration=60s,filename=app.jfr -jar app.jar   # JFR: built in, low overhead
jfr print --events jdk.ExecutionSample app.jfr | head                       # or open in JDK Mission Control
jfr view hot-methods app.jfr                                                 # Java 21+: quick summaries
./asprof -d 30 -f flame.html <pid>                                           # async-profiler: CPU and allocation flame graphs
```

A **flame graph** shows stack samples: each box is a method, its width is the fraction of samples in which it was on the stack, and its children are the methods it called. Wide boxes at the top of stacks are where CPU time is spent. Profile **allocation** too: a hot path that allocates heavily shows up as GC time.

## 22.4 Memory hierarchy and data layout

A modern CPU executes several instructions per nanosecond, but fetching data from main memory takes around 100 ns. Caches hide this latency:

| Level | Typical size | Latency |
|---|---|---|
| registers | a few hundred bytes | 0 |
| L1 cache | 32–64 KB per core | ~1 ns |
| L2 cache | 0.5–2 MB per core | ~4 ns |
| L3 cache | 8–64 MB shared | ~10–20 ns |
| main memory | GBs | ~80–100 ns |

Memory moves in **cache lines** of 64 bytes, and the hardware **prefetches** lines when it detects sequential access. So sequential access to contiguous data is fast, and pointer chasing through scattered objects is slow.

:::widget cachesim rows=8 cols=16
:::

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class Main {
    record Particle(double x, double y, double vx, double vy, double mass, String label) {}

    public static void main(String[] args) {
        int n = 2_000_000;
        List<Particle> objects = new ArrayList<>(n);                 // array of structures (references to objects)
        double[] xs = new double[n], vxs = new double[n];            // structure of arrays (just the fields we need)
        for (int i = 0; i < n; i++) {
            objects.add(new Particle(i, i, 1.0, 0.5, 2.0, "p" + i));
            xs[i] = i;
            vxs[i] = 1.0;
        }
        List<Particle> shuffled = new ArrayList<>(objects);
        Collections.shuffle(shuffled, new java.util.Random(1));      // same objects, scattered access order

        for (int round = 0; round < 3; round++) {
            long t0 = System.nanoTime();
            double s1 = 0;
            for (Particle p : objects) s1 += p.x() + p.vx();
            long t1 = System.nanoTime();
            double s2 = 0;
            for (Particle p : shuffled) s2 += p.x() + p.vx();
            long t2 = System.nanoTime();
            double s3 = 0;
            for (int i = 0; i < n; i++) s3 += xs[i] + vxs[i];
            long t3 = System.nanoTime();
            System.out.printf("objects in order %5.1f ms | objects shuffled %5.1f ms | primitive arrays %5.1f ms  (%b)%n",
                    (t1 - t0) / 1e6, (t2 - t1) / 1e6, (t3 - t2) / 1e6, s1 == s2 && s2 == s3);
        }
    }
}
```

The objects were allocated one after another, so iterating them in creation order is fairly cache-friendly; visiting the same objects in shuffled order makes nearly every access a cache miss. The **structure-of-arrays** version reads only the two fields it needs, densely packed, and the JIT can vectorise the loop. Game engines, scientific codes and analytical databases use this layout for exactly this reason.

## 22.5 Branch prediction and hidden overheads

CPUs **predict** which way each branch goes and execute speculatively; a misprediction costs around 15–20 cycles. Branches on random data are unpredictable.

```java
import java.util.Arrays;
import java.util.Random;

class Main {
    static long sumAbove(int[] data, int threshold) {
        long sum = 0;
        for (int x : data) {
            if (x >= threshold) {
                sum += x;
            }
        }
        return sum;
    }

    static long sumAboveBranchless(int[] data, int threshold) {
        long sum = 0;
        for (int x : data) {
            int mask = (threshold - 1 - x) >> 31;           // -1 (all ones) if x >= threshold, else 0
            sum += x & mask;
        }
        return sum;
    }

    public static void main(String[] args) {
        int[] random = new Random(3).ints(5_000_000, 0, 256).toArray();
        int[] sorted = random.clone();
        Arrays.sort(sorted);
        for (int round = 0; round < 4; round++) {
            long t0 = System.nanoTime();
            long a = sumAbove(random, 128);
            long t1 = System.nanoTime();
            long b = sumAbove(sorted, 128);
            long t2 = System.nanoTime();
            long c = sumAboveBranchless(random, 128);
            long t3 = System.nanoTime();
            System.out.printf("random %5.1f ms | sorted %5.1f ms | branchless %5.1f ms  (%b)%n",
                    (t1 - t0) / 1e6, (t2 - t1) / 1e6, (t3 - t2) / 1e6, a == b && b == c);
        }
    }
}
```

Whether you see a big difference depends on the JIT: C2 often turns such an `if` into a **conditional move** or vectorised code, which removes the misprediction penalty entirely. That is the lesson: measure on your JVM rather than trusting folklore.

**Hidden overheads worth knowing:**

| Overhead | Where it appears | Remedy |
|---|---|---|
| boxing | `List<Integer>`, `Map<Long, …>`, `Stream<Integer>`, generic methods on numbers | primitive arrays, `IntStream`, `int`-specialised collections |
| allocation in hot loops | `String.format`, `+` in loops, iterators, varargs arrays, lambdas capturing values | `StringBuilder`, reuse buffers, plain loops in the hottest code |
| megamorphic calls | an interface call site that sees many classes (Module 20) | keep hot call sites mono- or bimorphic; switch over sealed types |
| exceptions for control flow | `try { parse } catch` on expected failures (Module 8) | validate first |
| contention | `synchronized` hot spots, shared counters (Module 23) | `LongAdder`, partitioning, less sharing |
| I/O without buffering | per-byte reads and writes (Module 14) | buffered streams, batch writes |

:::exercise Remove the boxing
The starter's `Stats.histogram` works but uses `Map<Integer, Integer>` and `Stream<Integer>`. Rewrite it to return the same `int[]` result (counts of values in `[0, buckets)`, ignoring values outside the range) without any boxing, and rewrite `Stats.meanOfSquares` to avoid boxing too. The tests check results and that the new version is at least twice as fast on large inputs.

```java starter
import java.util.HashMap;
import java.util.List;
import java.util.Map;

class Stats {
    static int[] histogram(int[] values, int buckets) {
        Map<Integer, Integer> counts = new HashMap<>();
        for (Integer v : values) {
            if (v >= 0 && v < buckets) {
                counts.merge(v, 1, Integer::sum);
            }
        }
        int[] out = new int[buckets];
        for (Map.Entry<Integer, Integer> e : counts.entrySet()) {
            out[e.getKey()] = e.getValue();
        }
        return out;
    }

    static double meanOfSquares(int[] values) {
        List<Integer> list = new java.util.ArrayList<>();
        for (int v : values) list.add(v);
        return list.stream().mapToDouble(v -> (double) v * v).average().orElse(0);
    }
}
```

```java solution
class Stats {
    static int[] histogram(int[] values, int buckets) {
        int[] out = new int[buckets];
        for (int v : values) {
            if (v >= 0 && v < buckets) {
                out[v]++;
            }
        }
        return out;
    }

    static double meanOfSquares(int[] values) {
        if (values.length == 0) {
            return 0;
        }
        double sum = 0;
        for (int v : values) {
            sum += (double) v * v;
        }
        return sum / values.length;
    }
}
```

```java tests
import java.util.Random;

class Main {
    static int[] slowHistogram(int[] values, int buckets) {
        java.util.Map<Integer, Integer> counts = new java.util.HashMap<>();
        for (Integer v : values) if (v >= 0 && v < buckets) counts.merge(v, 1, Integer::sum);
        int[] out = new int[buckets];
        counts.forEach((k, v) -> out[k] = v);
        return out;
    }

    public static void main(String[] args) {
        Check.eq("histogram", () -> Stats.histogram(new int[] {1, 3, 3, -1, 7, 0, 3}, 5), new int[] {1, 1, 0, 3, 0});
        Check.close("meanOfSquares", () -> Stats.meanOfSquares(new int[] {1, 2, 3}), 14.0 / 3, 1e-12);
        Check.close("meanOfSquares empty", () -> Stats.meanOfSquares(new int[0]), 0.0, 0);
        Check.close("no int overflow in squares", () -> Stats.meanOfSquares(new int[] {100_000}), 1e10, 1);
        Check.ok("at least twice as fast as the boxed version", () -> {
            int[] data = new Random(5).ints(3_000_000, 0, 1000).toArray();
            for (int i = 0; i < 3; i++) { Stats.histogram(data, 1000); slowHistogram(data, 1000); }
            long t0 = System.nanoTime();
            int[] a = Stats.histogram(data, 1000);
            long t1 = System.nanoTime();
            int[] b = slowHistogram(data, 1000);
            long t2 = System.nanoTime();
            return java.util.Arrays.equals(a, b) && (t2 - t1) > 2 * (t1 - t0);
        });
        Check.done();
    }
}
```

**Line by line.** When keys are small non-negative integers, an array indexed by the key **is** a map: `out[v]++` replaces hashing, boxing two `Integer`s, a `merge` call and an entry object. The loop over `int` values touches one contiguous array. In `meanOfSquares`, the list of `Integer` objects and the stream are unnecessary; a primitive loop does the same work without allocating. Casting to `double` before multiplying avoids `int` overflow for values above 46 340. The speed test compares against the original after warm-up; in practice the array version is typically 5–20× faster.
:::

## 22.6 Parallelism and Amdahl's law

If a fraction **p** of a program's work can run in parallel on **N** cores, the best possible speedup is 1 / ((1 − p) + p/N). The serial part sets a hard ceiling: with p = 90%, no number of cores gives more than 10×.

:::widget amdahl p=90 n=8
:::

Parallel streams and the fork-join framework (Module 24) parallelise CPU-bound work over the cores. They pay off when there is plenty of work per element, little shared mutable state, and a splittable data source; coordination costs (splitting, merging, contention, memory bandwidth) eat into the ideal speedup.

```java
import java.util.stream.IntStream;

class Main {
    static boolean isPrime(int n) {
        if (n < 2) return false;
        for (int d = 2; (long) d * d <= n; d++) {
            if (n % d == 0) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        int cores = Runtime.getRuntime().availableProcessors();
        for (int round = 0; round < 2; round++) {
            long t0 = System.nanoTime();
            long seq = IntStream.range(0, 1_500_000).filter(Main::isPrime).count();
            long t1 = System.nanoTime();
            long par = IntStream.range(0, 1_500_000).parallel().filter(Main::isPrime).count();
            long t2 = System.nanoTime();
            System.out.printf("%d primes: sequential %d ms, parallel %d ms on %d cores (speedup %.1f×)%n",
                    seq, (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, cores, (double) (t1 - t0) / (t2 - t1));
            if (seq != par) System.out.println("mismatch!");
        }
    }
}
```

:::quiz single
A job takes 100 s; 20 s of it is reading input that can't be parallelised, the rest parallelises perfectly. What's the best possible time on 8 cores?
- [ ] 12.5 s
- [x] 30 s
- [ ] 20 s
- [ ] 80 s
> 20 s serial + 80 s / 8 = 30 s: a 3.3× speedup, far from 8×. Speeding up the input reading would help more than adding cores.
:::

:::exercise A faster duplicate finder
`Dupes.firstDuplicate(int[] a)` must return the first value (in array order) that has already appeared earlier, or −1. The starter is O(n²). Write an O(n) version for arbitrary `int` values, and a version `firstDuplicateSmall(int[] a, int maxValue)` for values known to be in `[0, maxValue]` that uses a `java.util.BitSet` (or `boolean[]`) instead of a hash set. Inputs in the tests have up to 200 000 elements.

```java starter
class Dupes {
    static int firstDuplicate(int[] a) {
        for (int j = 0; j < a.length; j++) {
            for (int i = 0; i < j; i++) {
                if (a[i] == a[j]) {
                    return a[j];
                }
            }
        }
        return -1;
    }

    static int firstDuplicateSmall(int[] a, int maxValue) {
        return firstDuplicate(a);
    }
}
```

```java solution
import java.util.BitSet;
import java.util.HashSet;
import java.util.Set;

class Dupes {
    static int firstDuplicate(int[] a) {
        Set<Integer> seen = new HashSet<>(a.length * 2);
        for (int x : a) {
            if (!seen.add(x)) {
                return x;
            }
        }
        return -1;
    }

    static int firstDuplicateSmall(int[] a, int maxValue) {
        BitSet seen = new BitSet(maxValue + 1);
        for (int x : a) {
            if (seen.get(x)) {
                return x;
            }
            seen.set(x);
        }
        return -1;
    }
}
```

```java tests
import java.util.Random;

class Main {
    public static void main(String[] args) {
        Check.eq("first duplicate", () -> Dupes.firstDuplicate(new int[] {5, 1, 7, 1, 5}), 1);
        Check.eq("none", () -> Dupes.firstDuplicate(new int[] {3, -2, 9}), -1);
        Check.eq("negative values", () -> Dupes.firstDuplicate(new int[] {-4, 8, -4}), -4);
        Check.eq("small version", () -> Dupes.firstDuplicateSmall(new int[] {2, 0, 4, 0, 2}, 10), 0);
        Check.ok("large input is fast", () -> {
            int n = 200_000;
            int[] a = new int[n];
            for (int i = 0; i < n; i++) a[i] = i;
            a[n - 1] = 123_456;                                  // the only duplicate is at the very end
            long t0 = System.nanoTime();
            int r1 = Dupes.firstDuplicate(a), r2 = Dupes.firstDuplicateSmall(a, n);
            return r1 == 123_456 && r2 == 123_456 && System.nanoTime() - t0 < 2_000_000_000L;
        });
        Check.done();
    }
}
```

**Line by line.** The quadratic version compares every pair: 2 × 10¹⁰ comparisons for 200 000 elements, far too slow. Remembering seen values in a `HashSet` makes each check O(1) on average, so the whole scan is O(n); `Set.add` returns `false` for an existing element, combining test and insert. When values are known to be small, a `BitSet` uses one **bit** per possible value (25 KB for 200 000 values, versus several MB for a `HashSet<Integer>`), involves no hashing or boxing, and is the fastest option. Choosing the algorithm and the data structure gave a far bigger win than any micro-optimisation could.
:::

## Challenge questions

**1.** A colleague "optimises" a method by replacing a stream pipeline with a hand-written loop, and the benchmark shows no change. Give three possible reasons.

:::answer Answer
(1) The method wasn't the bottleneck: the time is spent elsewhere (I/O, a database call, GC), so profile first. (2) The JIT already compiled the stream to code as good as the loop: for primitive streams with simple lambdas, C2 inlines everything and the difference often disappears. (3) The benchmark is flawed: no warm-up, the result is dead-code-eliminated in both versions, or noise is larger than the difference. Measuring the whole application under realistic load, with a profiler, would show which one it is.
:::

**2.** Why can adding threads make a program *slower*?

:::answer Answer
Coordination costs can exceed the parallel gain: splitting and merging work, thread creation and scheduling, contention on locks or shared counters, cache-line bouncing when threads write to data on the same cache line (false sharing, Module 23), and saturating memory bandwidth so that cores wait on RAM. If the work per element is small or the data source doesn't split well, the overhead dominates. Amdahl's law also says that the serial fraction doesn't shrink.
:::

**3.** Why does iterating a `LinkedList` tend to be much slower than an `ArrayList`, even though both are O(n)?

:::answer Answer
Big-O ignores constants, and here the constant is dominated by memory access. An `ArrayList` holds references in one contiguous array, so the CPU prefetches them efficiently; each `LinkedList` node is a separate object that may be anywhere in memory, so each step is a dependent load (the next address is only known after the current node arrives), often missing the cache. Each node also costs extra memory, so fewer fit in cache.
:::

## Module project: optimising k-means clustering

**Goal.** **k-means** groups n points into k clusters: start with k centres; repeatedly assign each point to its nearest centre, then move each centre to the mean of its points; stop when nothing changes. Implement it four ways on the same 150 000 random 2-D points with k = 16, measure each, and check they agree:

1. **naive**: `record Point(double x, double y)`, `List<Point>`, streams with `Collectors.groupingBy`, `Math.sqrt` distances;
2. **loops**: same objects, plain loops, squared distances (no `sqrt`), sums accumulated per cluster in arrays;
3. **structure of arrays**: `double[] xs, ys`, an `int[] assignment`;
4. **parallel**: version 3 with the assignment step split across cores using `IntStream.range(...).parallel()`, merging per-thread partial sums.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

record Point(double x, double y) {}

final class KMeans {
    static final int ITERATIONS = 10;                       // fixed, so every version does the same work

    static double[][] naive(List<Point> pts, double[][] init) {
        List<Point> centres = new ArrayList<>();
        for (double[] c : init) centres.add(new Point(c[0], c[1]));
        for (int it = 0; it < ITERATIONS; it++) {
            final List<Point> cs = centres;
            Map<Integer, List<Point>> groups = pts.stream().collect(Collectors.groupingBy(p ->
                    IntStream.range(0, cs.size()).boxed()
                            .min((a, b) -> Double.compare(dist(p, cs.get(a)), dist(p, cs.get(b)))).orElseThrow()));
            List<Point> next = new ArrayList<>(cs);
            groups.forEach((k, g) -> next.set(k, new Point(
                    g.stream().mapToDouble(Point::x).average().orElseThrow(),
                    g.stream().mapToDouble(Point::y).average().orElseThrow())));
            centres = next;
        }
        return centres.stream().map(p -> new double[] {p.x(), p.y()}).toArray(double[][]::new);
    }

    static double dist(Point a, Point b) { return Math.sqrt((a.x() - b.x()) * (a.x() - b.x()) + (a.y() - b.y()) * (a.y() - b.y())); }

    static double[][] loops(List<Point> pts, double[][] init) {
        int k = init.length;
        double[] cx = new double[k], cy = new double[k];
        for (int c = 0; c < k; c++) { cx[c] = init[c][0]; cy[c] = init[c][1]; }
        for (int it = 0; it < ITERATIONS; it++) {
            double[] sx = new double[k], sy = new double[k];
            int[] n = new int[k];
            for (Point p : pts) {
                int best = 0;
                double bestD = Double.MAX_VALUE;
                for (int c = 0; c < k; c++) {
                    double dx = p.x() - cx[c], dy = p.y() - cy[c], d = dx * dx + dy * dy;   // no sqrt: same ordering
                    if (d < bestD) { bestD = d; best = c; }
                }
                sx[best] += p.x(); sy[best] += p.y(); n[best]++;
            }
            for (int c = 0; c < k; c++) if (n[c] > 0) { cx[c] = sx[c] / n[c]; cy[c] = sy[c] / n[c]; }
        }
        return toCentres(cx, cy);
    }

    static double[][] soa(double[] xs, double[] ys, double[][] init) {
        int k = init.length, n = xs.length;
        double[] cx = new double[k], cy = new double[k];
        for (int c = 0; c < k; c++) { cx[c] = init[c][0]; cy[c] = init[c][1]; }
        int[] assign = new int[n];
        for (int it = 0; it < ITERATIONS; it++) {
            for (int i = 0; i < n; i++) assign[i] = nearest(xs[i], ys[i], cx, cy);
            double[] sx = new double[k], sy = new double[k];
            int[] cnt = new int[k];
            for (int i = 0; i < n; i++) { int a = assign[i]; sx[a] += xs[i]; sy[a] += ys[i]; cnt[a]++; }
            for (int c = 0; c < k; c++) if (cnt[c] > 0) { cx[c] = sx[c] / cnt[c]; cy[c] = sy[c] / cnt[c]; }
        }
        return toCentres(cx, cy);
    }

    static int nearest(double x, double y, double[] cx, double[] cy) {
        int best = 0;
        double bestD = Double.MAX_VALUE;
        for (int c = 0; c < cx.length; c++) {
            double dx = x - cx[c], dy = y - cy[c], d = dx * dx + dy * dy;
            if (d < bestD) { bestD = d; best = c; }
        }
        return best;
    }

    static double[][] parallel(double[] xs, double[] ys, double[][] init) {
        int k = init.length, n = xs.length, chunks = Runtime.getRuntime().availableProcessors() * 4;
        double[] cx = new double[k], cy = new double[k];
        for (int c = 0; c < k; c++) { cx[c] = init[c][0]; cy[c] = init[c][1]; }
        for (int it = 0; it < ITERATIONS; it++) {
            final double[] fcx = cx.clone(), fcy = cy.clone();
            double[][] partial = IntStream.range(0, chunks).parallel().mapToObj(ch -> {
                double[] acc = new double[3 * k];             // per-chunk sums: no shared mutable state
                for (int i = (int) ((long) n * ch / chunks), end = (int) ((long) n * (ch + 1) / chunks); i < end; i++) {
                    int a = nearest(xs[i], ys[i], fcx, fcy);
                    acc[3 * a] += xs[i]; acc[3 * a + 1] += ys[i]; acc[3 * a + 2]++;
                }
                return acc;
            }).toArray(double[][]::new);
            for (int c = 0; c < k; c++) {
                double sx = 0, sy = 0, cnt = 0;
                for (double[] acc : partial) { sx += acc[3 * c]; sy += acc[3 * c + 1]; cnt += acc[3 * c + 2]; }
                if (cnt > 0) { cx[c] = sx / cnt; cy[c] = sy / cnt; }
            }
        }
        return toCentres(cx, cy);
    }

    static double[][] toCentres(double[] cx, double[] cy) {
        double[][] out = new double[cx.length][];
        for (int c = 0; c < cx.length; c++) out[c] = new double[] {cx[c], cy[c]};
        return out;
    }
}

class Main {
    static double maxDiff(double[][] a, double[][] b) {
        double m = 0;
        for (int i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i][0] - b[i][0]) + Math.abs(a[i][1] - b[i][1]));
        return m;
    }

    public static void main(String[] args) {
        int n = 150_000, k = 16;
        Random rnd = new Random(11);
        double[] xs = new double[n], ys = new double[n];
        List<Point> pts = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {                          // 16 Gaussian blobs
            int blob = rnd.nextInt(k);
            xs[i] = (blob % 4) * 10 + rnd.nextGaussian();
            ys[i] = (blob / 4) * 10 + rnd.nextGaussian();
            pts.add(new Point(xs[i], ys[i]));
        }
        double[][] init = new double[k][];
        for (int c = 0; c < k; c++) init[c] = new double[] {xs[c * 997], ys[c * 997]};

        double[][] ref = null;
        String[] names = {"1 naive (objects + streams)", "2 loops over objects", "3 structure of arrays", "4 parallel SoA"};
        double[] best = new double[4];
        Arrays.fill(best, Double.MAX_VALUE);
        for (int round = 0; round < 2; round++) {
            for (int v = 0; v < 4; v++) {
                if (v == 0 && round > 0) continue;            // the naive version is slow: run it once
                long t0 = System.nanoTime();
                double[][] r = switch (v) {
                    case 0 -> KMeans.naive(pts, init);
                    case 1 -> KMeans.loops(pts, init);
                    case 2 -> KMeans.soa(xs, ys, init);
                    default -> KMeans.parallel(xs, ys, init);
                };
                best[v] = Math.min(best[v], (System.nanoTime() - t0) / 1e6);
                if (ref == null) ref = r;
                else if (maxDiff(ref, r) > 1e-6) System.out.println("results differ for " + names[v] + ": " + maxDiff(ref, r));
            }
        }
        for (int v = 0; v < 4; v++) {
            System.out.printf("%-30s %8.1f ms   %5.1f× faster than naive%n", names[v], best[v], best[0] / best[v]);
        }
        System.out.printf("cores: %d; first centre: (%.2f, %.2f)%n", Runtime.getRuntime().availableProcessors(), ref[0][0], ref[0][1]);
    }
}
```

**A fixed amount of work.** Every version runs exactly 10 iterations from the same initial centres, so they compute the same centres (checked by `maxDiff`) and the timings compare like with like. Each version's best time over the rounds is reported, after warm-up.

**1 → 2: remove algorithmic waste.** The naive version builds a boxed `IntStream` per point to find the nearest centre, calls `sqrt`, groups points into new lists every iteration, and makes extra passes to average. The loop version compares **squared** distances (the nearest centre is the same, and `sqrt` is skipped), and accumulates sums per cluster in arrays during the same pass: no grouping, no intermediate collections, no boxing. This is usually the biggest single gain.

**2 → 3: fix the data layout.** Points as records in a list cost a reference plus a 32-byte object each, read via pointers. Two `double[]` arrays hold exactly the coordinates, contiguously: half the memory traffic, perfect prefetching, and a loop the JIT may vectorise.

**3 → 4: use the cores.** The assignment step is independent for each point, so it parallelises. Each chunk accumulates **its own** partial sums (no shared mutable state, no locks, no false sharing), and the k sums are merged afterwards, a tiny serial step. More chunks than cores balance the load. The speedup is limited by core count and by memory bandwidth (Amdahl).

**What to expect.** Typical results are roughly 5 to 30 times faster from version 1 to version 3, and a further gain roughly proportional to the number of cores for version 4, but measure on your own machine: on a 2-core sandbox the parallel gain is small.

**Extensions.** Stop early when no assignment changes; use k-means++ initialisation; add a fifth version with `jdk.incubator.vector` SIMD; profile version 1 with JFR and see where allocation happens; benchmark all versions with JMH instead of the hand-written harness.
:::
