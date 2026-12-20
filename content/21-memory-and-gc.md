---
title: Memory and Garbage Collection
part: Part V · The JVM, Performance and Concurrency
focus: ★★★ Core
time: 9 h
summary: How objects are laid out in memory (headers, compressed references, alignment) and how big they really are; allocation with thread-local buffers; reachability and GC roots; the basic algorithms (mark-sweep, mark-compact, copying, reference counting and why Java doesn't use it); generational collection and the weak generational hypothesis, with an interactive model; the HotSpot collectors (Serial, Parallel, G1, ZGC, Shenandoah), pauses versus throughput, and choosing and sizing them; reading GC logs; soft, weak and phantom references, WeakHashMap and Cleaner; finding memory leaks with heap histograms and dumps; OutOfMemoryError variants; allocation-conscious coding. Project: a garbage-collector simulator comparing mark-sweep, copying and generational strategies on the same workload.
---

Java programs allocate freely with `new` and never free anything; the **garbage collector** finds objects that are no longer reachable and reclaims their memory. That automation removes whole classes of bugs (dangling pointers, double frees, most leaks), but memory still matters: it determines how much hardware a service needs, and GC pauses can dominate latency. This module explains how much memory objects really use, how collectors decide what is garbage, how modern collectors keep pauses short, and how to find leaks.

## 21.1 How big is an object?

On a 64-bit HotSpot JVM with a heap under 32 GB, **compressed references** (4-byte pointers) and **compressed class pointers** are on by default. Every object starts with a **header**: an 8-byte *mark word* (identity hash code, lock state, GC age) and a 4-byte class pointer. Object sizes are rounded up to a multiple of **8 bytes**.

| Object | Layout | Size |
|---|---|---|
| `new Object()` | 12-byte header | 16 bytes |
| `Integer` | header + `int` | 16 bytes |
| `Long` | 12-byte header + 4 bytes padding + 8-byte `long` | 24 bytes |
| `int[0]` | header + 4-byte length | 16 bytes |
| `int[10]` | 16 + 40 | 56 bytes |
| `String "hello"` | `String` (24 bytes: header, `byte[]` ref, hash, coder) + `byte[5]` (16 + 5 → 24) | 48 bytes |
| `ArrayList` of 10 `Integer`s | list (24) + `Object[10]` (56) + 10 × 16 | 240 bytes |
| `HashMap` entry | `Node`: header + hash + key + value + next = 32 bytes, plus the table slot and the key/value objects | ≥ 36 bytes per entry |

Since Java 9, strings that contain only Latin-1 characters store one byte per character (**compact strings**). Project Lilliput (an experimental option in recent JDKs) shrinks headers to 8 bytes.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

class Main {
    static long used() {
        Runtime rt = Runtime.getRuntime();
        for (int i = 0; i < 3; i++) {
            System.gc();
        }
        return rt.totalMemory() - rt.freeMemory();
    }

    static void measure(String what, int n, Supplier<Object> make) {
        Object[] keep = new Object[n];                 // keep everything reachable while we measure
        long before = used();
        for (int i = 0; i < n; i++) {
            keep[i] = make.get();
        }
        long after = used();
        System.out.printf("%-34s ≈ %5.1f bytes each%n", what, (after - before) / (double) n);
        if (keep[n - 1] == null) System.out.println();
    }

    public static void main(String[] args) {
        int n = 200_000;
        int[] counter = {0};
        measure("new Object()", n, Object::new);
        measure("Long (distinct values)", n, () -> Long.valueOf(1_000_000L + counter[0]++));
        measure("int[10]", n, () -> new int[10]);
        measure("String of 8 ASCII chars", n, () -> "s" + (1_000_000 + counter[0]++));
        measure("ArrayList with 10 Integers (≥128)", n / 10, () -> {
            List<Integer> l = new ArrayList<>(10);
            for (int i = 0; i < 10; i++) l.add(1000 + i + counter[0]++);
            return l;
        });
        measure("HashMap<Integer,Integer>, 10 entries", n / 10, () -> {
            Map<Integer, Integer> m = new HashMap<>();
            for (int i = 0; i < 10; i++) m.put(1000 + i + counter[0]++, i + 1000);
            return m;
        });
    }
}
```

The measurements are approximate (other threads allocate too), but they show the point: a `HashMap` of ten boxed integers costs hundreds of bytes, while ten `int`s in an array cost forty. For millions of small values, layout dominates memory use.

:::quiz single
Approximately how much heap does an `ArrayList<Integer>` holding one million distinct values above 127 use?
- [ ] 4 MB
- [ ] 8 MB
- [x] About 20 MB
- [ ] About 100 MB
> 4 bytes per reference in the backing array (≈ 4 MB, more if it grew past the needed size) plus a 16-byte `Integer` per value (16 MB). An `int[]` would use 4 MB.
:::

## 21.2 Allocation is cheap

Most allocations take a few nanoseconds. Each thread gets a **thread-local allocation buffer** (TLAB) inside the young generation and allocates by **bumping a pointer**: check there's room, advance the pointer, write the header. No locks, no searching for free blocks. Zeroing the fields is often combined with other work. And if **escape analysis** proves an object never leaves a method, the JIT may not allocate it at all (Module 20).

So in modern Java, **short-lived objects are cheap**; the real costs are memory bandwidth when the allocation rate is very high, and GC work for objects that **survive**. Object pools for ordinary objects usually make things worse (they keep objects alive longer, into the old generation); pooling pays off only for genuinely expensive resources such as threads, connections and large direct buffers.

## 21.3 Reachability and the basic algorithms

An object is **live** if it is reachable by following references from a **GC root**:

- local variables and operand-stack entries in every live thread's frames;
- static fields of loaded classes;
- JNI references and other JVM internals (monitors in use, class loaders).

Everything else is garbage, **including cycles** of objects that refer to each other but are unreachable from any root.

| Algorithm | How it works | Pros | Cons |
|---|---|---|---|
| reference counting | each object counts incoming references; free at zero | immediate reclamation | can't free cycles; counter updates on every assignment; thread contention |
| mark-sweep | mark everything reachable, then sweep the heap freeing unmarked objects | no copying | fragmentation; sweep is proportional to heap size |
| mark-compact | mark, then slide live objects together | no fragmentation | several passes; moving objects means updating references |
| copying | copy live objects from one space to another, then discard the old space wholesale | cost proportional to **live** data only; compacts for free | needs spare space; expensive when most objects survive |

Java has never used reference counting, which is why `a.next = b; b.next = a;` is not a leak.

## 21.4 Generational collection

Measurements of real programs show that **most objects die young** (the *weak generational hypothesis*): iterators, temporary strings, boxed numbers, request objects. Collectors exploit this by dividing the heap:

- the **young generation** (Eden plus two *survivor* spaces) is collected often by **copying**: only survivors are touched, and Eden is then empty in one step;
- objects that survive a few young collections are **promoted** to the **old generation**, which is collected rarely, with mark-compact or concurrently.

To collect the young generation without scanning the whole old generation, the JVM tracks old-to-young references with a **card table** updated by a *write barrier*: a few machine instructions the JIT adds to every reference store.

Allocate objects, drop references to the temporaries, and watch minor collections copy survivors, age them and promote the long-lived ones:

:::widget gcgen tenure=3
:::

## 21.5 The HotSpot collectors

| Collector | Flag | Design | Typical pauses | Best for |
|---|---|---|---|---|
| Serial | `-XX:+UseSerialGC` | single-threaded, stop-the-world | proportional to live data | small heaps, containers with 1 CPU |
| Parallel | `-XX:+UseParallelGC` | multi-threaded, stop-the-world | 100 ms – seconds on big heaps | batch jobs: maximum **throughput** |
| **G1** (default) | `-XX:+UseG1GC` | heap split into ~2048 equal **regions**; collects the regions with most garbage first; mostly concurrent marking | aims for a target, default `-XX:MaxGCPauseMillis=200` | general purpose, heaps of GBs |
| **ZGC** | `-XX:+UseZGC` | concurrent marking *and* relocation using coloured pointers and load barriers; generational since Java 21 | **under 1 ms**, independent of heap size (up to 16 TB) | latency-sensitive services, huge heaps |
| Shenandoah | `-XX:+UseShenandoahGC` | concurrent compaction with forwarding pointers | a few ms | low latency (in many OpenJDK builds) |
| Epsilon | `-XX:+UseEpsilonGC` | allocates, never collects | none (until OOM) | benchmarking, very short-lived programs |

The fundamental trade-off is between **throughput** (fraction of CPU time spent running the application rather than collecting), **latency** (pause lengths), and **footprint** (heap size needed). Concurrent collectors buy short pauses with extra CPU work and barriers in the application code; giving any collector more heap reduces how often it must work.

**Sizing basics:** `-Xmx` sets the maximum heap (by default, 1/4 of physical or container memory); setting `-Xms` equal to `-Xmx` avoids resizing. In containers, the JVM reads the cgroup memory limit; `-XX:MaxRAMPercentage=75` is a common setting.

**GC logging** shows what the collector is doing:

```bash
java -Xlog:gc -Xmx512m Main
# [0.512s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 25M->3M(256M) 4.210ms
# [2.103s][info][gc] GC(7) Pause Young (Concurrent Start) (G1 Humongous Allocation) 180M->160M(256M) 12.4ms
# [2.150s][info][gc] GC(8) Concurrent Mark Cycle 45.1ms
java -Xlog:gc*:file=gc.log:time,uptime,level,tags Main    # detailed log for analysis tools
```

Each line gives the heap occupancy before and after the collection, the heap size, and the pause time.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

class Main {
    record Event(long id, String kind, double value) {}

    public static void main(String[] args) {
        List<Event> retained = new ArrayList<>();
        long sum = 0;
        long t0 = System.nanoTime();
        for (long i = 0; i < 5_000_000; i++) {
            Event e = new Event(i, i % 3 == 0 ? "click" : "view", i * 0.5);   // mostly short-lived
            sum += e.kind().length();
            if (i % 1000 == 0) {
                retained.add(e);                                                // a few survive
            }
        }
        long ms = (System.nanoTime() - t0) / 1_000_000;
        System.out.println("allocated 5 000 000 events in " + ms + " ms, retained " + retained.size() + " (sum " + sum + ")");
        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("  %-28s collections: %4d, total time: %4d ms%n", gc.getName(), gc.getCollectionCount(), gc.getCollectionTime());
        }
    }
}
```

Five million objects (roughly 200 MB of allocation) cost only a handful of young collections totalling a few milliseconds, because almost none of them survive.

:::quiz multi
Which statements about modern GC are true?
- [x] Short-lived objects are cheap because young collections only touch survivors
- [x] ZGC keeps pauses around a millisecond by relocating objects concurrently
- [ ] A larger heap always makes GC pauses longer
- [x] G1 divides the heap into regions and collects those with the most garbage first
- [ ] `System.gc()` guarantees that all garbage is collected immediately
> A larger heap usually means *fewer* collections; with stop-the-world collectors, a full collection of a larger live set takes longer, but young pauses depend on survivors, not heap size.
:::

## 21.6 Reference types and caches

`java.lang.ref` provides references that **don't keep their target alive**:

| Type | Cleared when | Use |
|---|---|---|
| strong (normal) | never while reachable | everything |
| `SoftReference` | memory is low (before an `OutOfMemoryError`) | memory-sensitive caches (use with care) |
| `WeakReference` | the target is no longer strongly reachable, at the next GC | metadata attached to objects you don't own; canonicalising maps |
| `PhantomReference` | after the target is finalized and about to be reclaimed | post-mortem cleanup (via `Cleaner`) |

```java
import java.lang.ref.Cleaner;
import java.lang.ref.WeakReference;
import java.util.Map;
import java.util.WeakHashMap;

class Main {
    static final Cleaner CLEANER = Cleaner.create();

    static final class NativeBuffer implements AutoCloseable {
        private static final class State implements Runnable {      // must not refer back to NativeBuffer
            final String name;
            State(String name) { this.name = name; }
            @Override public void run() { System.out.println("  cleaner released " + name); }
        }

        private final Cleaner.Cleanable cleanable;

        NativeBuffer(String name) {
            cleanable = CLEANER.register(this, new State(name));
        }

        @Override
        public void close() {
            cleanable.clean();                                       // explicit and idempotent
        }
    }

    static void gcAndWait() throws InterruptedException {
        for (int i = 0; i < 5; i++) {
            System.gc();
            Thread.sleep(50);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Object big = new byte[10_000_000];
        WeakReference<Object> weak = new WeakReference<>(big);
        System.out.println("before: weak.get() is " + (weak.get() == null ? "null" : "present"));
        big = null;                                                  // drop the last strong reference
        gcAndWait();
        System.out.println("after GC: weak.get() is " + (weak.get() == null ? "null (collected)" : "still present"));

        Map<Object, String> metadata = new WeakHashMap<>();          // keys held weakly
        Object key1 = new Object(), key2 = new Object();
        metadata.put(key1, "first");
        metadata.put(key2, "second");
        key1 = null;
        gcAndWait();
        System.out.println("WeakHashMap size after dropping one key: " + metadata.size() + " " + metadata.values());

        try (NativeBuffer b = new NativeBuffer("buffer A")) {
            System.out.println("using " + b.getClass().getSimpleName() + " A");
        }
        new NativeBuffer("buffer B");                                // forgotten: the cleaner is a safety net
        gcAndWait();
        if (key2 == null) System.out.println();
    }
}
```

- `WeakHashMap` is right for associating data with objects whose lifetime you don't control; its entries disappear when the key is collected. It is **not** a general-purpose cache: entries vanish at the next GC regardless of how useful they are.
- For caches, prefer explicit size or time limits (an LRU `LinkedHashMap`, or a library such as Caffeine) over soft references, whose clearing policy is unpredictable.
- **`Cleaner`** (Java 9) replaces the deprecated `finalize()`: it runs an action after the object becomes phantom-reachable. Use it only as a safety net; always release resources explicitly with `close()`. The cleanup action must not reference the object itself (as the nested `State` class ensures), or it would keep it alive forever.

## 21.7 Memory leaks and OutOfMemoryError

A Java memory leak is an object that is **still reachable but no longer needed**. Common causes:

- static collections that only grow (caches without eviction, registries);
- listeners and callbacks registered and never removed (Module 19);
- `ThreadLocal` values in thread pools, where threads live forever;
- inner-class instances holding an outer object (Module 5);
- long-lived objects referencing large structures they no longer need (a `subList` view of a huge list, an exception holding a large context).

```java exit
import java.util.ArrayList;
import java.util.List;

class Main {
    static final List<byte[]> HISTORY = new ArrayList<>();          // a "cache" that never evicts

    static void handleRequest(int i) {
        byte[] payload = new byte[1 << 20];                         // 1 MB per request
        payload[0] = (byte) i;
        HISTORY.add(payload);                                        // the leak: kept forever
    }

    public static void main(String[] args) {
        long max = Runtime.getRuntime().maxMemory() >> 20;
        System.out.println("max heap " + max + " MB; handling requests…");
        try {
            for (int i = 0; ; i++) {
                handleRequest(i);
                if (i % 256 == 0) System.out.println("  " + i + " requests, " + HISTORY.size() + " MB retained");
            }
        } catch (OutOfMemoryError e) {
            int n = HISTORY.size();
            HISTORY.clear();                                         // free memory so we can report
            System.out.println("OutOfMemoryError after " + n + " requests: " + e.getMessage());
            System.exit(1);
        }
    }
}
```

**Diagnosing:**

```bash
jcmd <pid> GC.class_histogram | head -20     # which classes use the most memory, right now
jcmd <pid> GC.heap_dump /tmp/heap.hprof      # full heap dump; analyse with Eclipse MAT or VisualVM
java -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/tmp Main   # dump automatically at OOM
jcmd <pid> VM.native_memory summary          # with -XX:NativeMemoryTracking=summary: off-heap usage
```

In a heap dump, look at the **dominator tree** ("which object, if freed, would free the most memory?") and the **path to GC roots** of suspicious objects: it shows the chain of references keeping them alive. `OutOfMemoryError` messages say which area ran out: `Java heap space`, `GC overhead limit exceeded` (almost all time spent in GC), `Metaspace` (too many classes, often a class-loader leak), `Direct buffer memory`, or `unable to create native thread`.

:::quiz multi
Which can cause memory leaks in Java?
- [x] A static `Map` used as a cache with no eviction
- [ ] Two objects referring to each other after both become unreachable from roots
- [x] Registering a listener object on a long-lived event source and never unregistering it
- [x] A `ThreadLocal` value set in a thread-pool thread and never removed
- [ ] Creating many short-lived temporary objects in a loop
> Unreachable cycles are collected; temporaries cost allocation and young-GC time, but don't leak.
:::

:::exercise A bounded cache that can't leak
Write `final class BoundedCache<K, V>` with a maximum number of entries, evicting the **least recently used** entry when full, and counting hits, misses and evictions. Methods: `V get(K key, Function<? super K, ? extends V> loader)` (returns the cached value or loads, stores and returns it), `int size()`, `String stats()` returning `"hits=H misses=M evictions=E"`. Use a `LinkedHashMap` in access order.

```java starter
import java.util.function.Function;

final class BoundedCache<K, V> {
    BoundedCache(int maxEntries) {
    }

    V get(K key, Function<? super K, ? extends V> loader) {
        return loader.apply(key);
    }

    int size() {
        return 0;
    }

    String stats() {
        return "";
    }
}
```

```java solution
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Function;

final class BoundedCache<K, V> {
    private final int maxEntries;
    private int hits, misses, evictions;
    private final LinkedHashMap<K, V> map;

    BoundedCache(int maxEntries) {
        if (maxEntries < 1) {
            throw new IllegalArgumentException("maxEntries < 1");
        }
        this.maxEntries = maxEntries;
        this.map = new LinkedHashMap<>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                boolean evict = size() > BoundedCache.this.maxEntries;
                if (evict) {
                    evictions++;
                }
                return evict;
            }
        };
    }

    V get(K key, Function<? super K, ? extends V> loader) {
        V v = map.get(key);
        if (v != null) {
            hits++;
            return v;
        }
        misses++;
        v = loader.apply(key);
        map.put(key, v);
        return v;
    }

    int size() {
        return map.size();
    }

    String stats() {
        return "hits=" + hits + " misses=" + misses + " evictions=" + evictions;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("hits and misses", () -> {
            BoundedCache<Integer, String> c = new BoundedCache<>(10);
            for (int i = 0; i < 3; i++) for (int k = 0; k < 5; k++) c.get(k, String::valueOf);
            return c.stats();
        }, "hits=10 misses=5 evictions=0");
        Check.eq("LRU eviction", () -> {
            BoundedCache<String, Integer> c = new BoundedCache<>(2);
            c.get("a", String::length); c.get("b", String::length); c.get("a", String::length); c.get("c", String::length);
            int[] loads = {0};
            c.get("a", k -> { loads[0]++; return 1; });     // still cached: b was least recently used
            c.get("b", k -> { loads[0]++; return 1; });     // evicted, reloaded
            return loads[0] + " " + c.stats();
        }, "1 hits=2 misses=4 evictions=2");
        Check.ok("size never exceeds the bound", () -> {
            BoundedCache<Integer, int[]> c = new BoundedCache<>(100);
            for (int i = 0; i < 100_000; i++) c.get(i, k -> new int[100]);
            return c.size() == 100;
        });
        Check.done();
    }
}
```

**Line by line.** An access-ordered `LinkedHashMap` moves an entry to the end on every `get`, so the eldest entry is always the least recently used; `removeEldestEntry` is called after every insertion and evicts when the map exceeds the bound. The anonymous subclass reaches the enclosing cache's fields through `BoundedCache.this`. Because the size is capped, the cache can't grow without limit, whatever the key distribution: the third test streams 100 000 distinct keys through it and memory stays constant. (A `null` value from the loader would be re-loaded each time; production caches such as Caffeine handle that, time-based expiry and concurrency.)
:::

:::exercise Mark and sweep
Model a heap as `List<Obj>` where `final class Obj { final String name; final List<Obj> refs = new ArrayList<>(); boolean marked; }`. Write in class `Gc`:

- `static void mark(List<Obj> roots)`: mark every object reachable from the roots, using an explicit stack (no recursion, so deep chains can't overflow the Java stack);
- `static List<String> sweep(List<Obj> heap)`: remove unmarked objects from the heap, return their names in heap order, and clear the marks of the survivors for the next cycle.

```java starter
import java.util.ArrayList;
import java.util.List;

final class Obj {
    final String name;
    final List<Obj> refs = new ArrayList<>();
    boolean marked;

    Obj(String name) {
        this.name = name;
    }
}

class Gc {
    static void mark(List<Obj> roots) {
    }

    static List<String> sweep(List<Obj> heap) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;

final class Obj {
    final String name;
    final List<Obj> refs = new ArrayList<>();
    boolean marked;

    Obj(String name) {
        this.name = name;
    }
}

class Gc {
    static void mark(List<Obj> roots) {
        Deque<Obj> stack = new ArrayDeque<>(roots);
        while (!stack.isEmpty()) {
            Obj o = stack.pop();
            if (o.marked) {
                continue;
            }
            o.marked = true;
            for (Obj r : o.refs) {
                if (!r.marked) {
                    stack.push(r);
                }
            }
        }
    }

    static List<String> sweep(List<Obj> heap) {
        List<String> freed = new ArrayList<>();
        for (Iterator<Obj> it = heap.iterator(); it.hasNext(); ) {
            Obj o = it.next();
            if (o.marked) {
                o.marked = false;
            } else {
                freed.add(o.name);
                it.remove();
            }
        }
        return freed;
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("collects unreachable objects and cycles", () -> {
            Obj a = new Obj("a"), b = new Obj("b"), c = new Obj("c"), d = new Obj("d"), e = new Obj("e"), f = new Obj("f");
            a.refs.add(b); b.refs.add(c); c.refs.add(a);        // reachable cycle
            d.refs.add(e); e.refs.add(d);                       // unreachable cycle
            List<Obj> heap = new ArrayList<>(List.of(a, b, c, d, e, f));
            Gc.mark(List.of(a));
            return Gc.sweep(heap) + " left " + heap.size();
        }, "[d, e, f] left 3");
        Check.ok("marks are cleared for the next cycle", () -> {
            Obj a = new Obj("a"), b = new Obj("b");
            a.refs.add(b);
            List<Obj> heap = new ArrayList<>(List.of(a, b));
            Gc.mark(List.of(a)); Gc.sweep(heap);
            a.refs.clear();
            Gc.mark(List.of(a));
            return Gc.sweep(heap).equals(List.of("b")) && !a.marked;
        });
        Check.ok("a chain of a million objects doesn't overflow the stack", () -> {
            List<Obj> heap = new ArrayList<>();
            Obj head = new Obj("0"), cur = head;
            heap.add(head);
            for (int i = 1; i < 1_000_000; i++) { Obj n = new Obj("" + i); cur.refs.add(n); cur = n; heap.add(n); }
            Gc.mark(List.of(head));
            return Gc.sweep(heap).isEmpty() && heap.size() == 1_000_000;
        });
        Check.done();
    }
}
```

**Line by line.** Marking is a graph traversal from the roots; an explicit `ArrayDeque` stack replaces recursion so a million-long linked list doesn't cause a `StackOverflowError` (real collectors use explicit *mark stacks* for exactly this reason). The `marked` flag prevents revisiting objects, which also makes cycles harmless. Sweeping walks the whole heap once: unmarked objects are removed through the iterator (safe removal during iteration, Module 10), and survivors have their marks reset. The unreachable `d`–`e` cycle is collected, which reference counting could never do.
:::

## Challenge questions

**1.** Why are young-generation collections fast even when the young generation is large?

:::answer Answer
They use copying collection, whose cost is proportional to the number of **surviving** objects, not to the size of the space: live objects are found by tracing from roots (and from old-to-young references recorded in the card table), copied to a survivor space or promoted, and then Eden is reused wholesale without touching the dead objects. Since most young objects are already dead at collection time, there's little to copy.
:::

**2.** A service has a 4 GB heap with 3.5 GB of long-lived cached data and suffers long G1 pauses. Name three remedies.

:::answer Answer
(1) Shrink the live set: store the cache more compactly (primitive arrays, fewer boxed objects), bound it with eviction, or move it off-heap (direct buffers, an external cache). (2) Give the collector headroom: a larger heap so the old generation isn't nearly full, which forces frequent mixed and full collections. (3) Switch to a concurrent low-pause collector such as generational ZGC, whose pauses don't grow with the live set. Also check GC logs for humongous allocations (objects over half a G1 region) and premature promotion, and tune `MaxGCPauseMillis` only after measuring.
:::

**3.** Why is `finalize()` deprecated, and what replaces it?

:::answer Answer
Finalizers run at an unpredictable time (or never), on an unspecified thread; they slow down allocation and collection; they can resurrect objects by storing `this` somewhere; and exceptions in them are silently ignored. Resources released by finalizers can be exhausted long before the GC runs. The replacements are explicit release with `AutoCloseable` and try-with-resources (the main mechanism) and `java.lang.ref.Cleaner` as a safety net for resources a user forgets to close.
:::

## Module project: a garbage-collector simulator

**Goal.** Simulate three collection strategies on the **same** synthetic workload and compare how much work each does:

- a workload of "requests" that allocate objects, most of which die quickly, while a few are added to a long-lived structure that slowly turns over;
- a **mark-sweep** collector that traces from the roots and then scans the whole heap;
- a **copying** (semi-space) collector that copies live objects to the other half;
- a **generational** collector: a copying young generation with promotion after N survivals, plus a mark-sweep old generation collected only when it fills;
- for each: the number of collections, objects traced and copied, objects swept, the largest single pause (in work units), and the total work.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Random;

final class SimObj {
    final int id;
    final List<SimObj> refs = new ArrayList<>(2);
    int age;
    boolean mark;
    boolean old;

    SimObj(int id) { this.id = id; }
}

abstract class Collector {
    final String name;
    long collections, traced, copied, swept, totalWork, maxPause;
    final List<SimObj> roots = new ArrayList<>();

    Collector(String name) { this.name = name; }

    abstract void allocate(SimObj o);

    abstract int heapCount();

    void pause(long work) {
        collections++;
        totalWork += work;
        maxPause = Math.max(maxPause, work);
    }

    static List<SimObj> trace(List<SimObj> from, java.util.function.Predicate<SimObj> follow) {
        List<SimObj> live = new ArrayList<>();
        Deque<SimObj> stack = new ArrayDeque<>(from);
        while (!stack.isEmpty()) {
            SimObj o = stack.pop();
            if (o.mark || !follow.test(o)) continue;
            o.mark = true;
            live.add(o);
            stack.addAll(o.refs);
        }
        return live;
    }

    String report() {
        return String.format("%-13s collections %4d | traced %8d | copied %8d | swept %8d | max pause %6d | total work %9d",
                name, collections, traced, copied, swept, maxPause, totalWork);
    }
}

final class MarkSweep extends Collector {
    private final List<SimObj> heap = new ArrayList<>();
    private final int capacity;

    MarkSweep(int capacity) { super("mark-sweep"); this.capacity = capacity; }

    void allocate(SimObj o) {
        if (heap.size() >= capacity) collect();
        heap.add(o);
    }

    private void collect() {
        List<SimObj> live = trace(roots, o -> true);
        int before = heap.size();
        heap.removeIf(o -> !o.mark);                        // sweep: visits every object in the heap
        live.forEach(o -> o.mark = false);
        traced += live.size();
        swept += before;
        pause(live.size() + before);
    }

    int heapCount() { return heap.size(); }
}

final class Copying extends Collector {
    private List<SimObj> from = new ArrayList<>();
    private final int semispace;

    Copying(int capacity) { super("copying"); this.semispace = capacity / 2; }   // half the memory is always empty

    void allocate(SimObj o) {
        if (from.size() >= semispace) collect();
        from.add(o);
    }

    private void collect() {
        List<SimObj> live = trace(roots, o -> true);         // cost: live objects only
        live.forEach(o -> o.mark = false);
        from = new ArrayList<>(live);                        // "to-space" becomes the new from-space
        traced += live.size();
        copied += live.size();
        pause(2L * live.size());
        if (from.size() >= semispace) throw new IllegalStateException("out of memory");
    }

    int heapCount() { return from.size(); }
}

final class Generational extends Collector {
    private List<SimObj> young = new ArrayList<>();
    private final List<SimObj> old = new ArrayList<>();
    private final List<SimObj> remembered = new ArrayList<>();   // old objects that point to young ones (card table)
    private final int youngCap, oldCap, tenure;
    long minor, major;

    Generational(int capacity, int tenure) {
        super("generational");
        this.youngCap = capacity / 8;
        this.oldCap = capacity - 2 * youngCap;
        this.tenure = tenure;
    }

    void allocate(SimObj o) {
        if (young.size() >= youngCap) minorGc();
        young.add(o);
    }

    void writeBarrier(SimObj holder, SimObj target) {      // called on every reference store
        if (holder.old && !target.old) remembered.add(holder);
    }

    private void minorGc() {
        List<SimObj> starts = new ArrayList<>(roots);
        for (SimObj o : remembered) starts.addAll(o.refs);
        List<SimObj> live = trace(starts, o -> !o.old);     // don't trace into the old generation
        List<SimObj> survivors = new ArrayList<>();
        for (SimObj o : live) {
            o.mark = false;
            if (++o.age >= tenure) {
                if (old.size() >= oldCap) majorGc();
                o.old = true;
                old.add(o);
            } else {
                survivors.add(o);
            }
        }
        remembered.clear();
        for (SimObj o : old) for (SimObj r : o.refs) if (!r.old) { remembered.add(o); break; }
        young = survivors;
        minor++;
        traced += live.size();
        copied += live.size();
        pause(2L * live.size());
    }

    private void majorGc() {
        List<SimObj> live = trace(roots, o -> true);
        int before = old.size();
        old.removeIf(o -> !o.mark);
        live.forEach(o -> o.mark = false);
        major++;
        traced += live.size();
        swept += before;
        pause(live.size() + before);
    }

    int heapCount() { return young.size() + old.size(); }

    @Override
    String report() { return super.report() + String.format("  (%d minor, %d major)", minor, major); }
}

class Main {
    static void workload(Collector c, long seed) {
        Random rnd = new Random(seed);
        int id = 0;
        List<SimObj> cache = new ArrayList<>();             // the long-lived structure
        SimObj cacheRoot = new SimObj(id++);
        c.allocate(cacheRoot);
        c.roots.add(cacheRoot);
        for (int request = 0; request < 20_000; request++) {
            List<SimObj> temps = new ArrayList<>();
            for (int k = 0; k < 20; k++) {                  // each request allocates 20 objects
                SimObj o = new SimObj(id++);
                c.allocate(o);
                if (!temps.isEmpty() && rnd.nextBoolean()) o.refs.add(temps.get(rnd.nextInt(temps.size())));
                temps.add(o);
                c.roots.add(o);                             // alive while the request runs
            }
            if (rnd.nextInt(10) == 0) {                     // 10% of requests store something long-lived
                SimObj keep = temps.get(rnd.nextInt(temps.size()));
                cacheRoot.refs.add(keep);
                if (c instanceof Generational g) g.writeBarrier(cacheRoot, keep);
                cache.add(keep);
                if (cache.size() > 300) {                   // old cache entries slowly expire
                    SimObj gone = cache.remove(0);
                    cacheRoot.refs.remove(gone);
                }
            }
            c.roots.removeAll(temps);                       // the request finishes: temporaries are garbage
        }
    }

    public static void main(String[] args) {
        int capacity = 8_000;
        List<Collector> collectors = List.of(new MarkSweep(capacity), new Copying(capacity), new Generational(capacity, 3));
        for (Collector c : collectors) {
            workload(c, 42);
            System.out.println(c.report());
        }
        System.out.println("\n400 000 objects allocated; about 2 000 ever become long-lived, of which at most 300 are alive at a time.");
    }
}
```

**The workload** mimics a server: each request allocates 20 objects (some referencing each other), keeps them reachable through the roots while it runs, and then drops them; one request in ten adds an object to a long-lived cache whose oldest entries expire. That gives the classic shape: very high allocation, very low survival, a small long-lived set.

**Shared machinery.** Every collector traces with the same explicit-stack algorithm (as in the mark-sweep exercise) and records "work units": objects traced plus objects swept or copied, a proxy for pause time.

**Mark-sweep** collects when its heap is full, traces the live objects and then **sweeps every object**, live or dead. With a large heap of mostly garbage, the sweep dominates: work grows with heap size.

**Copying** gives each half of the memory to allocation in turn. A collection traces and copies only the **live** objects, then abandons the whole from-space; dead objects cost nothing. The price is that half the memory is always empty, so it collects twice as often.

**Generational** combines them: a small young space collected by copying very frequently, with objects promoted after surviving `tenure` collections, and a mark-sweep old generation collected only when it fills. A **write barrier** records old objects that point to young ones (the remembered set, standing in for the card table), so minor collections can treat those references as extra roots without tracing the old generation.

**What the numbers show.** Mark-sweep's total work is dominated by sweeping dead objects; copying does far less work per collection because so little survives; the generational collector does the least work overall, with the smallest typical pauses, because it spends effort only on young survivors and rarely touches the old generation. That is why every production JVM collector is generational (and why ZGC became generational in Java 21).

**Extensions.** Vary the survival rate and watch copying lose its advantage when most objects survive; add compaction to the old generation and count moved objects; model concurrent marking by letting the "application" run between incremental marking steps with a snapshot-at-the-beginning barrier.
:::
