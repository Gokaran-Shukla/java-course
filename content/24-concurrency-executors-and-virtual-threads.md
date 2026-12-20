---
title: "Concurrency II: Executors, Futures and Virtual Threads"
part: Part V · The JVM, Performance and Concurrency
focus: ★★★ Core
time: 10 h
summary: Tasks instead of threads; ExecutorService, thread pools and their sizing; Callable and Future, invokeAll, timeouts, cancellation and orderly shutdown; CompletableFuture pipelines (thenApply, thenCompose, thenCombine, allOf, exception handling, timeouts); concurrent collections (ConcurrentHashMap with atomic compute and merge, CopyOnWriteArrayList, ConcurrentLinkedQueue, blocking queues); synchronisers (CountDownLatch, Semaphore, CyclicBarrier, Phaser); the fork/join framework, work stealing, RecursiveTask and the common pool behind parallel streams; virtual threads (Java 21): thread-per-request at scale, pinning and what not to pool; structured concurrency and scoped values. Project: a concurrent web crawler over a simulated network, comparing a fixed thread pool with virtual threads.
---

Module 23 dealt with threads and locks directly. Day-to-day concurrent Java uses higher-level tools from `java.util.concurrent` (designed by Doug Lea, Java 5) and, since Java 21, **virtual threads**. You describe **tasks**; executors decide which threads run them. Futures represent results that will arrive later. Concurrent collections and synchronisers replace most hand-written locking. This module covers them all and finishes by crawling a (simulated) website concurrently.

## 24.1 Executors and thread pools

Creating a platform thread is expensive (an OS thread with a stack of about 1 MB), so programs keep a **pool** of threads and submit **tasks** to it.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class Main {
    static long countPrimes(int from, int to) {
        long c = 0;
        for (int n = Math.max(2, from); n < to; n++) {
            boolean prime = true;
            for (int d = 2; (long) d * d <= n; d++) {
                if (n % d == 0) { prime = false; break; }
            }
            if (prime) c++;
        }
        return c;
    }

    public static void main(String[] args) throws InterruptedException, ExecutionException {
        int cores = Runtime.getRuntime().availableProcessors();
        try (ExecutorService pool = Executors.newFixedThreadPool(cores)) {        // Java 19+: AutoCloseable
            List<Callable<Long>> tasks = new ArrayList<>();
            int chunk = 250_000;
            for (int start = 0; start < 2_000_000; start += chunk) {
                final int s = start;
                tasks.add(() -> countPrimes(s, s + chunk));                         // a Callable returns a value
            }
            long t0 = System.nanoTime();
            long total = 0;
            for (Future<Long> f : pool.invokeAll(tasks)) {                          // run all, wait for all
                total += f.get();
            }
            System.out.printf("%d primes below 2 000 000 using %d threads in %d ms%n", total, cores, (System.nanoTime() - t0) / 1_000_000);

            Future<String> slow = pool.submit(() -> {
                Thread.sleep(5_000);
                return "finished";
            });
            try {
                System.out.println(slow.get(200, TimeUnit.MILLISECONDS));
            } catch (TimeoutException e) {
                System.out.println("timed out after 200 ms; cancelling: " + slow.cancel(true) + ", cancelled? " + slow.isCancelled());
            }

            Future<Integer> failing = pool.submit(() -> Integer.parseInt("not a number"));
            try {
                failing.get();
            } catch (ExecutionException e) {
                System.out.println("task failed with " + e.getCause());              // the task's exception is wrapped
            }
        }                                                                            // close(): shutdown + await termination
        System.out.println("pool closed");
    }
}
```

| Factory | Pool | Use |
|---|---|---|
| `newFixedThreadPool(n)` | n threads, unbounded queue | CPU-bound work (n ≈ number of cores) |
| `newCachedThreadPool()` | grows without limit, reuses idle threads | many short tasks (risky under load) |
| `newSingleThreadExecutor()` | one thread, tasks in order | serialising access to something |
| `newScheduledThreadPool(n)` | delayed and periodic tasks | timers, polling |
| `newWorkStealingPool()` | a `ForkJoinPool` | many small tasks |
| `newVirtualThreadPerTaskExecutor()` | a new virtual thread per task | I/O-bound work (24.6) |
| `new ThreadPoolExecutor(…)` | every parameter explicit: core/max size, queue, rejection policy | production services |

- `submit` returns a `Future`; `get()` blocks until the result is ready and rethrows the task's exception wrapped in an `ExecutionException`. `cancel(true)` interrupts the task if it's running.
- **Always shut executors down** (`shutdown()` then `awaitTermination`, or `close()` / try-with-resources in Java 19+). Pool threads are non-daemon, so a forgotten pool keeps the JVM alive.
- **Sizing:** for CPU-bound tasks, about as many threads as cores; for tasks that wait (I/O), more: threads ≈ cores × (1 + wait time / compute time), or simply virtual threads.
- An unbounded queue hides overload until memory runs out; production pools use **bounded queues** with a rejection policy (such as `CallerRunsPolicy`, which slows the submitter down: back-pressure).

:::quiz multi
Which statements are true?
- [x] `Future.get()` rethrows a task's exception wrapped in `ExecutionException`
- [x] An executor that is never shut down can keep the JVM from exiting
- [ ] `submit` runs the task on the calling thread
- [x] `cancel(true)` interrupts the task's thread if the task has started
- [ ] A fixed pool of 1000 threads is the best choice for CPU-heavy work on an 8-core machine
> For CPU-bound work, extra threads only add context switching; about one thread per core is right.
:::

:::exercise Parallel map with an executor
Write `static <T, R> List<R> parallelMap(List<T> items, Function<T, R> f, int threads)` in class `Par` that applies `f` to every item using a fixed thread pool of `threads` threads, returns the results **in input order**, shuts the pool down, and if any call of `f` throws, rethrows that exception's cause as a `RuntimeException` (wrapping checked ones) after cancelling the remaining tasks.

```java starter
import java.util.List;
import java.util.function.Function;

class Par {
    static <T, R> List<R> parallelMap(List<T> items, Function<T, R> f, int threads) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Function;

class Par {
    static <T, R> List<R> parallelMap(List<T> items, Function<T, R> f, int threads) {
        try (ExecutorService pool = Executors.newFixedThreadPool(threads)) {
            List<Future<R>> futures = new ArrayList<>(items.size());
            for (T item : items) {
                futures.add(pool.submit(() -> f.apply(item)));
            }
            List<R> results = new ArrayList<>(items.size());
            try {
                for (Future<R> fut : futures) {
                    results.add(fut.get());
                }
            } catch (ExecutionException e) {
                futures.forEach(fut -> fut.cancel(true));
                Throwable cause = e.getCause();
                throw cause instanceof RuntimeException re ? re : new RuntimeException(cause);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                futures.forEach(fut -> fut.cancel(true));
                throw new RuntimeException(e);
            }
            return results;
        }
    }
}
```

```java tests
import java.util.List;
import java.util.stream.IntStream;

class Main {
    public static void main(String[] args) {
        Check.eq("results in order", () -> Par.parallelMap(List.of("a", "bb", "ccc", "dddd"), String::length, 3), List.of(1, 2, 3, 4));
        Check.eq("many items", () -> Par.parallelMap(IntStream.range(0, 1000).boxed().toList(), x -> x * x, 4).get(999), 998_001);
        Check.ok("runs concurrently", () -> {
            long t0 = System.nanoTime();
            Par.parallelMap(List.of(1, 2, 3, 4), x -> { try { Thread.sleep(200); } catch (InterruptedException e) { } return x; }, 4);
            return (System.nanoTime() - t0) / 1_000_000 < 600;
        });
        Check.throwsEx("propagates failures", NumberFormatException.class, () -> Par.parallelMap(List.of("1", "x", "3"), Integer::parseInt, 2));
        Check.done();
    }
}
```

**Line by line.** Each item becomes a task; keeping the `Future`s in a list in input order and calling `get()` in that order returns results in order even though the tasks finish in any order. `ExecutionException` wraps whatever the task threw; the cause is rethrown as is if it's unchecked, so callers see the original `NumberFormatException`. On failure the remaining tasks are cancelled so the pool doesn't keep working for nothing. Try-with-resources closes the executor (shutdown and wait) whatever happens. Four 200 ms sleeps on four threads take about 200 ms, not 800.
:::

## 24.2 CompletableFuture

A `Future` can only be waited on. A **`CompletableFuture`** can be **composed**: attach what should happen when it completes, combine several, and handle errors, without blocking a thread.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

class Main {
    static void sleep(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    record User(int id, String name) {}

    static CompletableFuture<User> fetchUser(int id, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> { sleep(150); return new User(id, "user" + id); }, io);
    }

    static CompletableFuture<List<String>> fetchOrders(User u, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> { sleep(150); return List.of("order-" + u.id() + "a", "order-" + u.id() + "b"); }, io);
    }

    static CompletableFuture<Double> fetchRating(int id, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            sleep(100);
            if (id == 13) throw new IllegalStateException("rating service down");
            return 4.0 + id % 10 / 10.0;
        }, io);
    }

    public static void main(String[] args) {
        try (ExecutorService io = Executors.newVirtualThreadPerTaskExecutor()) {
            long t0 = System.nanoTime();
            CompletableFuture<String> summary = fetchUser(7, io)
                    .thenCompose(u -> fetchOrders(u, io).thenApply(orders -> u.name() + " has " + orders))      // dependent call
                    .thenCombine(fetchRating(7, io), (s, rating) -> s + ", rating " + rating)                     // independent: in parallel
                    .orTimeout(1, TimeUnit.SECONDS);
            System.out.println(summary.join() + "  (" + (System.nanoTime() - t0) / 1_000_000 + " ms)");

            CompletableFuture<String> withFallback = fetchRating(13, io)
                    .thenApply(r -> "rating " + r)
                    .exceptionally(ex -> "rating unavailable (" + ex.getCause().getMessage() + ")");
            System.out.println(withFallback.join());

            List<CompletableFuture<User>> many = List.of(1, 2, 3, 4, 5).stream().map(id -> fetchUser(id, io)).toList();
            t0 = System.nanoTime();
            CompletableFuture.allOf(many.toArray(CompletableFuture[]::new)).join();
            System.out.println(many.stream().map(CompletableFuture::join).map(User::name).toList()
                    + " fetched concurrently in " + (System.nanoTime() - t0) / 1_000_000 + " ms");

            Object first = CompletableFuture.anyOf(
                    CompletableFuture.supplyAsync(() -> { sleep(300); return "slow mirror"; }, io),
                    CompletableFuture.supplyAsync(() -> { sleep(50); return "fast mirror"; }, io)).join();
            System.out.println("first response from: " + first);
        }
    }
}
```

| Method | Meaning |
|---|---|
| `supplyAsync(supplier, executor)` / `runAsync` | start a task |
| `thenApply(f)` | transform the result (like `map`) |
| `thenCompose(f)` | chain a step that itself returns a `CompletableFuture` (like `flatMap`) |
| `thenCombine(other, f)` | combine two independent results |
| `thenAccept`, `thenRun` | consume the result, or just run something after |
| `allOf`, `anyOf` | wait for all, or the first |
| `exceptionally(f)`, `handle(f)`, `whenComplete(f)` | recover from or observe failure |
| `orTimeout(d)`, `completeOnTimeout(v, d)` | fail or substitute a value after a timeout |
| `join()` / `get()` | block for the result (`join` throws unchecked `CompletionException`) |

Always pass an **executor** for I/O work; without one, async tasks run on the common fork-join pool, which is sized for CPU work and shared by parallel streams.

:::exercise Fan out with a fallback
Write `static CompletableFuture<Map<String, Integer>> fetchAll(List<String> keys, Function<String, CompletableFuture<Integer>> fetch, int fallback)` in class `Fan` that starts all fetches at once and completes with a map (keys in input order) of each result, using `fallback` for any key whose fetch fails. It must never complete exceptionally because of a single failed key.

```java starter
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;

class Fan {
    static CompletableFuture<Map<String, Integer>> fetchAll(List<String> keys, Function<String, CompletableFuture<Integer>> fetch, int fallback) {
        return CompletableFuture.completedFuture(Map.of());
    }
}
```

```java solution
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;

class Fan {
    static CompletableFuture<Map<String, Integer>> fetchAll(List<String> keys, Function<String, CompletableFuture<Integer>> fetch, int fallback) {
        List<CompletableFuture<Integer>> futures = keys.stream()
                .map(k -> fetch.apply(k).exceptionally(ex -> fallback))
                .toList();
        return CompletableFuture.allOf(futures.toArray(CompletableFuture[]::new))
                .thenApply(ignored -> {
                    Map<String, Integer> out = new LinkedHashMap<>();
                    for (int i = 0; i < keys.size(); i++) {
                        out.put(keys.get(i), futures.get(i).join());
                    }
                    return out;
                });
    }
}
```

```java tests
import java.util.List;
import java.util.concurrent.CompletableFuture;

class Main {
    static CompletableFuture<Integer> fake(String k) {
        return CompletableFuture.supplyAsync(() -> {
            try { Thread.sleep(100); } catch (InterruptedException e) { }
            if (k.startsWith("bad")) throw new IllegalStateException("no " + k);
            return k.length();
        });
    }

    public static void main(String[] args) {
        Check.eq("all succeed, in order", () -> Fan.fetchAll(List.of("ccc", "a", "bb"), Main::fake, -1).join().toString(), "{ccc=3, a=1, bb=2}");
        Check.eq("failures replaced", () -> Fan.fetchAll(List.of("ok", "bad1", "fine"), Main::fake, -1).join().toString(), "{ok=2, bad1=-1, fine=4}");
        Check.ok("fetches run concurrently", () -> {
            long t0 = System.nanoTime();
            Fan.fetchAll(List.of("a", "b", "c", "d", "e", "f"), Main::fake, 0).join();
            return (System.nanoTime() - t0) / 1_000_000 < 450;
        });
        Check.eq("empty input", () -> Fan.fetchAll(List.of(), Main::fake, 0).join().size(), 0);
        Check.done();
    }
}
```

**Line by line.** All fetches are started before anything waits, so they run concurrently. Attaching `exceptionally(ex -> fallback)` to each future *individually* turns a failure into an ordinary value, so `allOf` (which would otherwise fail as soon as one input fails) always succeeds. When everything is done, `join()` on each future returns immediately; iterating `keys` and `futures` by index keeps the input order in a `LinkedHashMap`. Nothing blocks a thread until the caller decides to `join` the result.
:::

## 24.3 Concurrent collections

| Collection | Thread-safety mechanism | Use |
|---|---|---|
| `ConcurrentHashMap` | fine-grained locking per bin + CAS; lock-free reads | shared maps, counters, caches |
| `ConcurrentSkipListMap` / `Set` | lock-free skip list | sorted concurrent maps |
| `CopyOnWriteArrayList` | copies the array on every write; reads need no lock | listener lists: many reads, rare writes |
| `ConcurrentLinkedQueue` / `Deque` | lock-free linked nodes | non-blocking queues |
| `ArrayBlockingQueue`, `LinkedBlockingQueue` | locks + conditions; `put` and `take` block | producer–consumer with back-pressure |
| `PriorityBlockingQueue`, `DelayQueue` | blocking priority / delayed elements | schedulers |
| `Collections.synchronizedList(…)` | one lock around everything | legacy; iteration still needs manual locking |

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.LongAdder;

class Main {
    public static void main(String[] args) {
        String text = "the quick brown fox jumps over the lazy dog the fox ";
        List<String> documents = java.util.Collections.nCopies(2000, text);

        Map<String, Integer> counts = new ConcurrentHashMap<>();
        Map<String, LongAdder> adders = new ConcurrentHashMap<>();
        try (ExecutorService pool = Executors.newFixedThreadPool(4)) {
            for (String doc : documents) {
                pool.submit(() -> {
                    for (String w : doc.split(" ")) {
                        counts.merge(w, 1, Integer::sum);                             // atomic read-modify-write
                        adders.computeIfAbsent(w, k -> new LongAdder()).increment();  // even less contention
                    }
                });
            }
        }
        System.out.println("the=" + counts.get("the") + " fox=" + counts.get("fox") + " (expected 6000 and 4000)");
        System.out.println("adders agree: " + adders.get("the").sum() + " " + adders.get("fox").sum());

        ConcurrentHashMap<String, Integer> chm = new ConcurrentHashMap<>(counts);
        System.out.println("bulk ops: max count " + chm.reduceValues(1, Integer::max)
                + ", words with count > 2500: " + chm.search(1, (k, v) -> v > 2500 && !k.equals("the") ? k : null));
    }
}
```

**Never** combine individually atomic calls into a check-then-act sequence: `if (!map.containsKey(k)) map.put(k, v)` is a race even on a `ConcurrentHashMap`. Use the atomic compound methods: `putIfAbsent`, `computeIfAbsent`, `compute`, `merge`, `replace(k, old, new)`. The function passed to `compute*` runs while the map holds a lock on that bin, so it must be short and must not modify the map.

## 24.4 Synchronisers

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;

class Main {
    public static void main(String[] args) throws Exception {
        CountDownLatch ready = new CountDownLatch(3);                 // one-shot gate: wait until count reaches 0
        try (ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor()) {
            for (String svc : new String[] {"database", "cache", "search"}) {
                pool.submit(() -> {
                    Thread.sleep(50 + svc.length() * 10);
                    System.out.println("  " + svc + " is up");
                    ready.countDown();
                    return null;
                });
            }
            ready.await();
            System.out.println("all services ready: accepting requests");

            Semaphore permits = new Semaphore(2);                     // at most 2 concurrent calls to a fragile service
            AtomicInteger inside = new AtomicInteger(), peak = new AtomicInteger();
            for (int i = 0; i < 10; i++) {
                pool.submit(() -> {
                    permits.acquire();
                    try {
                        peak.accumulateAndGet(inside.incrementAndGet(), Math::max);
                        Thread.sleep(30);
                        inside.decrementAndGet();
                    } finally {
                        permits.release();
                    }
                    return null;
                });
            }
        }
        System.out.println("semaphore kept concurrency at most 2");

        CyclicBarrier barrier = new CyclicBarrier(3, () -> System.out.println("  -- all 3 workers finished a phase --"));
        try (ExecutorService pool = Executors.newFixedThreadPool(3)) {
            for (int w = 1; w <= 3; w++) {
                final int id = w;
                pool.submit(() -> {
                    for (int phase = 1; phase <= 2; phase++) {
                        Thread.sleep(id * 20L);
                        System.out.println("  worker " + id + " done with phase " + phase);
                        barrier.await();                              // wait for the others, then all continue
                    }
                    return null;
                });
            }
        }
    }
}
```

| Synchroniser | Purpose |
|---|---|
| `CountDownLatch(n)` | one or more threads wait until n events have happened (one-shot) |
| `CyclicBarrier(n, action)` | n threads wait for each other at a point, repeatedly (phases of a simulation) |
| `Semaphore(n)` | limit concurrent access to n permits (connection limits, rate limiting) |
| `Phaser` | a reusable barrier with a dynamic number of parties |
| `Exchanger` | two threads swap objects |

:::exercise A concurrency limiter
Write `final class Limiter` that runs tasks with at most `maxConcurrent` running at once, using a `Semaphore`: `<T> T call(Callable<T> task) throws Exception` blocks until a permit is free, runs the task, and always releases the permit; `int available()` returns free permits; `int peak()` returns the highest number of tasks ever running concurrently.

```java starter
import java.util.concurrent.Callable;

final class Limiter {
    Limiter(int maxConcurrent) {
    }

    <T> T call(Callable<T> task) throws Exception {
        return task.call();
    }

    int available() {
        return 0;
    }

    int peak() {
        return 0;
    }
}
```

```java solution
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;

final class Limiter {
    private final Semaphore permits;
    private final AtomicInteger running = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    Limiter(int maxConcurrent) {
        permits = new Semaphore(maxConcurrent);
    }

    <T> T call(Callable<T> task) throws Exception {
        permits.acquire();
        try {
            peak.accumulateAndGet(running.incrementAndGet(), Math::max);
            try {
                return task.call();
            } finally {
                running.decrementAndGet();
            }
        } finally {
            permits.release();
        }
    }

    int available() {
        return permits.availablePermits();
    }

    int peak() {
        return peak.get();
    }
}
```

```java tests
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class Main {
    public static void main(String[] args) {
        Check.eq("returns the task's value", () -> new Limiter(1).call(() -> "ok"), "ok");
        Check.ok("never exceeds the limit", () -> {
            Limiter lim = new Limiter(3);
            try (ExecutorService pool = Executors.newFixedThreadPool(10)) {
                for (int i = 0; i < 30; i++) pool.submit(() -> lim.call(() -> { Thread.sleep(20); return null; }));
            }
            return lim.peak() == 3 && lim.available() == 3;
        });
        Check.ok("permit released after an exception", () -> {
            Limiter lim = new Limiter(1);
            try { lim.call(() -> { throw new IllegalStateException(); }); } catch (Exception e) { }
            return lim.available() == 1;
        });
        Check.done();
    }
}
```

**Line by line.** `acquire` blocks while all permits are in use; `release` in a `finally` block guarantees the permit returns even if the task throws (otherwise each failure would permanently shrink the limit). The running counter and peak use atomics because many threads update them concurrently; `accumulateAndGet(…, Math::max)` updates the peak with a CAS loop. With ten pool threads and a limit of three, the peak is exactly three, and all permits are free again at the end.
:::

## 24.5 Fork/join and parallel streams

The **fork/join framework** runs divide-and-conquer tasks: a task splits itself into subtasks (`fork`), computes them, and combines their results (`join`). Each worker thread has its own deque of tasks; idle workers **steal** tasks from the other end of busy workers' deques, which balances load automatically.

```java
import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.RecursiveTask;

class Main {
    static final class Sum extends RecursiveTask<Long> {
        private final long[] a;
        private final int lo, hi;

        Sum(long[] a, int lo, int hi) { this.a = a; this.lo = lo; this.hi = hi; }

        @Override
        protected Long compute() {
            if (hi - lo <= 50_000) {                                  // small enough: do it directly
                long s = 0;
                for (int i = lo; i < hi; i++) s += a[i];
                return s;
            }
            int mid = (lo + hi) >>> 1;
            Sum left = new Sum(a, lo, mid), right = new Sum(a, mid, hi);
            left.fork();                                              // schedule the left half
            long r = right.compute();                                 // compute the right half in this thread
            return left.join() + r;
        }
    }

    static final class ParallelMergeSort extends RecursiveAction {
        private final int[] a, tmp;
        private final int lo, hi;

        ParallelMergeSort(int[] a, int[] tmp, int lo, int hi) { this.a = a; this.tmp = tmp; this.lo = lo; this.hi = hi; }

        @Override
        protected void compute() {
            if (hi - lo <= 8192) {
                Arrays.sort(a, lo, hi);
                return;
            }
            int mid = (lo + hi) >>> 1;
            invokeAll(new ParallelMergeSort(a, tmp, lo, mid), new ParallelMergeSort(a, tmp, mid, hi));
            System.arraycopy(a, lo, tmp, lo, hi - lo);
            for (int i = lo, j = mid, k = lo; k < hi; k++) {
                a[k] = (j >= hi || (i < mid && tmp[i] <= tmp[j])) ? tmp[i++] : tmp[j++];
            }
        }
    }

    public static void main(String[] args) {
        long[] data = new Random(1).longs(10_000_000, 0, 1000).toArray();
        ForkJoinPool pool = ForkJoinPool.commonPool();
        long t0 = System.nanoTime();
        long s = pool.invoke(new Sum(data, 0, data.length));
        System.out.printf("fork/join sum %d in %d ms (parallelism %d), check %b%n", s, (System.nanoTime() - t0) / 1_000_000,
                pool.getParallelism(), s == Arrays.stream(data).sum());

        int[] arr = new Random(2).ints(4_000_000).toArray();
        int[] copy = arr.clone();
        t0 = System.nanoTime();
        pool.invoke(new ParallelMergeSort(arr, new int[arr.length], 0, arr.length));
        long t1 = System.nanoTime();
        Arrays.parallelSort(copy);                                    // the JDK's own parallel sort
        long t2 = System.nanoTime();
        System.out.printf("parallel merge sort %d ms, Arrays.parallelSort %d ms, same result %b%n",
                (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, Arrays.equals(arr, copy));
    }
}
```

**Parallel streams** use the **common pool**, whose size is the number of cores minus one (the calling thread also works). Because the pool is shared by the whole JVM, never block inside a parallel stream (no I/O, no `Thread.sleep`, no waiting on futures): you'd starve every other user of the pool.

## 24.6 Virtual threads

A **platform thread** is a thin wrapper around an OS thread: about 1 MB of stack, and the OS can handle a few thousand. A server that dedicates one thread to each request ("thread-per-request", the simplest model to program) therefore runs out of threads long before it runs out of CPU, because most threads spend most of their time *waiting* for databases and networks.

A **virtual thread** (Java 21, JEP 444) is a thread implemented by the JVM: its stack lives on the heap and grows as needed, and when it blocks on I/O, a lock or `sleep`, the JVM **unmounts** it from its carrier (a platform thread in a small fork-join pool) and runs another virtual thread instead. Millions can exist at once. They are the same `java.lang.Thread` API, so existing blocking code works unchanged.

```java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

class Main {
    static void handle(AtomicInteger done) {
        try {
            Thread.sleep(Duration.ofMillis(100));                   // stands in for a database or HTTP call
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        done.incrementAndGet();
    }

    public static void main(String[] args) {
        int requests = 4_000;

        AtomicInteger d1 = new AtomicInteger();
        long t0 = System.nanoTime();
        try (ExecutorService pool = Executors.newFixedThreadPool(100)) {
            IntStream.range(0, requests).forEach(i -> pool.submit(() -> handle(d1)));
        }
        long platformMs = (System.nanoTime() - t0) / 1_000_000;

        AtomicInteger d2 = new AtomicInteger();
        t0 = System.nanoTime();
        try (ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor()) {
            IntStream.range(0, requests).forEach(i -> pool.submit(() -> handle(d2)));
        }
        long virtualMs = (System.nanoTime() - t0) / 1_000_000;

        System.out.printf("%d requests that each wait 100 ms:%n", requests);
        System.out.printf("  fixed pool of 100 platform threads: %,6d ms (%d done)%n", platformMs, d1.get());
        System.out.printf("  one virtual thread per request:     %,6d ms (%d done)%n", virtualMs, d2.get());
    }
}
```

With 100 platform threads, 4 000 requests run in 40 waves of 100 ms: about 4 seconds. With a virtual thread per request, they all wait at once: a little over 100 ms.

**Guidelines for virtual threads:**

- Use them for **I/O-bound**, mostly waiting work (servers, crawlers, calling many services). They don't make CPU-bound code faster: there are still only as many cores.
- **Don't pool them**; create one per task. Limit access to scarce resources with a `Semaphore`, not with a pool size.
- Avoid **pinning**: before Java 24, a virtual thread that blocks while inside a `synchronized` block holds on to its carrier thread (JEP 491 removed this in Java 24); prefer `ReentrantLock` around blocking calls on older versions. Native calls also pin.
- Be careful with large `ThreadLocal` caches: with a million threads, per-thread state multiplies. **Scoped values** (`ScopedValue`, final in Java 25) are the lightweight replacement for passing context.

**Structured concurrency** (`StructuredTaskScope`, a preview API in recent JDKs) treats a group of related subtasks as one unit: they're started in a scope, the scope waits for all of them, and if one fails the others are cancelled, so no task outlives its parent and errors can't be lost:

```java norun
// Preview API (Java 25): run with --enable-preview; the exact API is still evolving.
Response handle(Request req) throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        Subtask<User> user = scope.fork(() -> findUser(req.userId()));
        Subtask<List<Order>> orders = scope.fork(() -> findOrders(req.userId()));
        scope.join();                         // waits for both; if one fails, the other is cancelled and join throws
        return new Response(user.get(), orders.get());
    }
}
```

:::quiz multi
Which statements about virtual threads are true?
- [x] They let a server use one thread per request even with hundreds of thousands of concurrent requests
- [ ] They make CPU-bound computations faster
- [x] Blocking calls such as `Thread.sleep` or socket reads unmount them from their carrier thread
- [ ] They should be pooled like platform threads
- [x] Existing code that uses the `Thread` API and blocking I/O generally works with them unchanged
> Virtual threads are about *waiting* cheaply; CPU work still needs cores.
:::

## Challenge questions

**1.** Why should you not use a parallel stream to call a slow web service for each element of a list?

:::answer Answer
Parallel streams run on the common `ForkJoinPool`, sized for CPU work (cores − 1 threads) and shared by the whole JVM. Blocking calls tie up those few threads, so throughput is capped at a handful of concurrent requests, and every other parallel stream or `CompletableFuture` using the common pool stalls too. Use an executor sized for I/O, or, better, virtual threads (one per request, limited by a semaphore if the service needs protection).
:::

**2.** What is the difference between `thenApply` and `thenCompose`?

:::answer Answer
`thenApply(f)` transforms the result with a function returning a plain value: `CompletableFuture<T>` → `CompletableFuture<R>`. If `f` itself returns a `CompletableFuture<R>`, `thenApply` gives a nested `CompletableFuture<CompletableFuture<R>>`. `thenCompose(f)` is for exactly that case: it flattens, producing `CompletableFuture<R>` that completes when the inner future does. They correspond to `map` and `flatMap` on streams and `Optional`.
:::

**3.** A service handles requests on a fixed pool of 50 threads and calls a database that sometimes takes 10 seconds. Under load, response times explode even though CPU usage is low. Explain and suggest two fixes.

:::answer Answer
All 50 threads end up blocked waiting for slow database calls, so new requests queue behind them (thread starvation): the bottleneck is the number of threads, not the CPU. Fixes: (1) switch to virtual threads so waiting is cheap and every request can proceed, while protecting the database with a semaphore or connection-pool limit; (2) add timeouts to database calls (and circuit breakers), so slow calls fail fast instead of holding threads; also use separate pools (bulkheads) so slow dependencies can't starve unrelated work.
:::

## Module project: a concurrent web crawler

**Goal.** Crawl a **simulated** website (a generated graph of pages with random links and latencies, so the project runs anywhere without a network) starting from a seed page:

- fetch pages concurrently, never fetching the same URL twice (a concurrent "seen" set), up to a maximum depth;
- limit the number of simultaneous requests with a `Semaphore` (be polite to the server);
- give each fetch a timeout and count failures (the simulated server sometimes fails or hangs);
- know when the crawl is **finished** even though tasks spawn further tasks (a `Phaser` or an outstanding-task counter);
- run it twice, with a fixed pool of 16 platform threads and with virtual threads, and compare times.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Phaser;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

record Page(String url, int depth, List<String> links, int bytes) {}

final class FakeWeb {                                         // a deterministic simulated website
    private final int pages;
    private final long seed;

    FakeWeb(int pages, long seed) { this.pages = pages; this.seed = seed; }

    Page fetch(String url, int depth) throws Exception {
        int id = Integer.parseInt(url.substring(url.lastIndexOf('/') + 1));
        Random r = new Random(seed * 31 + id);
        int latency = 20 + r.nextInt(60);
        if (r.nextInt(100) < 3) throw new IllegalStateException("HTTP 500 for " + url);
        if (r.nextInt(100) < 2) latency = 5_000;                // a hanging request
        Thread.sleep(latency);
        List<String> links = new ArrayList<>();
        for (int i = 0, n = 2 + r.nextInt(6); i < n; i++) links.add("https://site.example/page/" + r.nextInt(pages));
        return new Page(url, depth, links, 2_000 + r.nextInt(30_000));
    }
}

final class Crawler {
    private final FakeWeb web;
    private final ExecutorService pool;
    private final ExecutorService timeouts = Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore polite;
    private final int maxDepth;
    private final Set<String> seen = ConcurrentHashMap.newKeySet();
    private final Map<Integer, LongAdder> perDepth = new ConcurrentHashMap<>();
    final LongAdder bytes = new LongAdder();
    final AtomicInteger ok = new AtomicInteger(), failed = new AtomicInteger(), timedOut = new AtomicInteger(), peak = new AtomicInteger();
    private final AtomicInteger inFlight = new AtomicInteger();
    private final Phaser outstanding = new Phaser(1);           // party 0 = the main thread

    Crawler(FakeWeb web, ExecutorService pool, int maxConcurrent, int maxDepth) {
        this.web = web;
        this.pool = pool;
        this.polite = new Semaphore(maxConcurrent);
        this.maxDepth = maxDepth;
    }

    void crawl(String seed) {
        submit(seed, 0);
        outstanding.arriveAndAwaitAdvance();                    // wait until every registered task has arrived
        timeouts.shutdownNow();                                 // interrupt any fetch still hanging
    }

    private void submit(String url, int depth) {
        if (depth > maxDepth || !seen.add(url)) return;         // atomic "check and mark": no duplicates
        outstanding.register();                                 // one more task to wait for
        pool.submit(() -> {
            try {
                Page p = fetchWithTimeout(url, depth);
                if (p != null) {
                    ok.incrementAndGet();
                    bytes.add(p.bytes());
                    perDepth.computeIfAbsent(depth, d -> new LongAdder()).increment();
                    for (String link : p.links()) submit(link, depth + 1);
                }
            } finally {
                outstanding.arriveAndDeregister();              // this task is done
            }
        });
    }

    private Page fetchWithTimeout(String url, int depth) {
        java.util.concurrent.Future<Page> f = null;
        try {
            polite.acquire();
            try {
                peak.accumulateAndGet(inFlight.incrementAndGet(), Math::max);
                f = timeouts.submit(() -> web.fetch(url, depth));
                return f.get(500, TimeUnit.MILLISECONDS);
            } finally {
                inFlight.decrementAndGet();
                polite.release();
            }
        } catch (TimeoutException e) {
            f.cancel(true);                                     // interrupt the hung request
            timedOut.incrementAndGet();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Exception e) {
            failed.incrementAndGet();
        }
        return null;
    }

    String report() {
        return String.format("%d pages ok, %d failed, %d timed out, %.1f MB, peak concurrency %d, pages per depth %s",
                ok.get(), failed.get(), timedOut.get(), bytes.sum() / 1e6, peak.get(), new java.util.TreeMap<>(perDepth));
    }
}

class Main {
    public static void main(String[] args) {
        FakeWeb web = new FakeWeb(2_000, 7);
        String seed = "https://site.example/page/0";

        long t0 = System.nanoTime();
        try (ExecutorService platform = Executors.newFixedThreadPool(16)) {
            Crawler c = new Crawler(web, platform, 64, 4);
            c.crawl(seed);
            System.out.printf("16 platform threads: %5d ms | %s%n", (System.nanoTime() - t0) / 1_000_000, c.report());
        }

        t0 = System.nanoTime();
        try (ExecutorService virtual = Executors.newVirtualThreadPerTaskExecutor()) {
            Crawler c = new Crawler(web, virtual, 64, 4);
            c.crawl(seed);
            System.out.printf("virtual threads:     %5d ms | %s%n", (System.nanoTime() - t0) / 1_000_000, c.report());
        }
    }
}
```

**The simulated web** derives everything about a page (latency, links, size, whether it fails or hangs) from a seeded `Random` keyed by the page number, so both runs see exactly the same site and the results are comparable.

**No duplicates.** `seen` is a concurrent set (`ConcurrentHashMap.newKeySet()`), and `seen.add(url)` is an atomic check-and-insert: of several threads discovering the same link simultaneously, exactly one gets `true` and fetches it.

**Knowing when to stop.** A crawl's tasks create more tasks, so "wait for all submitted tasks" isn't enough. A `Phaser` counts outstanding tasks: each `submit` registers a party before scheduling the task, and each task deregisters in `finally` when done (after registering its children). The main thread, party 0, waits in `arriveAndAwaitAdvance` until the count drops to zero, which can only happen when no task is running or scheduled.

**Politeness and timeouts.** A `Semaphore` caps simultaneous requests at 64 whatever the executor. Each fetch runs in a separate virtual thread whose `Future` is awaited for at most 500 ms; a hanging request is cancelled (its thread interrupted), counted as a timeout, and the crawl moves on. (A production crawler would also cancel the hung request and respect `robots.txt` and per-host rate limits.)

**Thread-safe statistics** use `LongAdder` and atomics, and per-depth counts use `computeIfAbsent` on a `ConcurrentHashMap`.

**Platform versus virtual.** With 16 platform threads, at most 16 fetches can be waiting at a time, because each waiting fetch occupies a pool thread; the semaphore's limit of 64 is never reached. With virtual threads, every discovered page gets its own thread and up to 64 requests are in flight, limited only by politeness, so the same crawl finishes noticeably faster. The peak-concurrency figure in the report shows the difference directly.

**Extensions.** Use `HttpClient` (Module 26) to crawl a real site you control; add per-host semaphores; write results to a file as they arrive through a `BlockingQueue` and a single writer thread; replace the `Phaser` with structured concurrency (preview) scopes per depth level.
:::
