---
title: The Collections Framework
part: Part III · The Standard Library
focus: ★★★ Core
time: 10 h
summary: The Collection, List, Set, Queue, Deque and Map interfaces and their implementations; ArrayList versus LinkedList and amortised growth; HashSet, LinkedHashSet and TreeSet; HashMap internals (hashing, buckets, load factor, resizing, treeification) with an interactive model; LinkedHashMap and LRU caches; TreeMap and NavigableMap; ArrayDeque and PriorityQueue; sequenced collections (Java 21); iterators, fail-fast behaviour and ConcurrentModificationException; immutable and unmodifiable collections; the Collections and Map default methods (merge, computeIfAbsent, getOrDefault); choosing the right collection. Project: a book-search engine with an inverted index, prefix search and an LRU query cache.
---

The **Collections Framework** is the most used part of the Java library. It defines a small set of **interfaces** (what a list, set, queue or map *is*) and several **implementations** of each, with different performance trade-offs. Choosing well is mostly about knowing what each implementation does underneath: an array, a linked list, a hash table or a balanced tree. This module covers all the main types, shows how `HashMap` really works, and ends with a table for choosing.

## 10.1 The interfaces

```text
Iterable<E>
└── Collection<E>
    ├── SequencedCollection<E>            (Java 21: getFirst, getLast, reversed…)
    │   ├── List<E>        ArrayList, LinkedList, List.of(...)
    │   └── Deque<E>       ArrayDeque, LinkedList
    ├── Set<E>             HashSet
    │   ├── SequencedSet<E>  LinkedHashSet
    │   └── SortedSet<E> → NavigableSet<E>   TreeSet
    └── Queue<E>           PriorityQueue, ArrayDeque, LinkedList

Map<K,V>                   HashMap
├── SequencedMap<K,V>      LinkedHashMap
└── SortedMap<K,V> → NavigableMap<K,V>   TreeMap
```

**Declare variables with the interface type** and choose the implementation only where you create the object: `List<String> names = new ArrayList<>();`. Code that receives a `List` then works with any list, and you can switch implementations in one place.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

class Main {
    static void describe(Collection<String> c) {      // works for any collection
        System.out.println(c.getClass().getSimpleName() + " size=" + c.size()
                + " contains(\"b\")=" + c.contains("b") + " " + c);
    }

    public static void main(String[] args) {
        List<String> list = new ArrayList<>(List.of("b", "a", "b", "c"));
        Set<String> set = new HashSet<>(list);         // duplicates disappear
        describe(list);
        describe(set);
        list.removeIf(s -> s.equals("b"));             // default method on Collection
        list.addAll(set);
        System.out.println(list + " isEmpty=" + list.isEmpty());
        Object[] arr = list.toArray();
        String[] typed = list.toArray(String[]::new);
        System.out.println(arr.length + " " + typed[0].toUpperCase());
    }
}
```

## 10.2 Lists: ArrayList and LinkedList

A **`List`** is an ordered sequence with positions (indices) and duplicates allowed.

- **`ArrayList`** stores elements in an array. `get(i)` and `set(i, x)` are O(1). Adding at the end is **amortised O(1)**: when the array is full, it is replaced by one about 1.5 times larger and the elements are copied, so the copying cost averages out to a constant per add. Inserting or removing in the middle shifts everything after it: O(n).
- **`LinkedList`** is a doubly linked list. Adding or removing at either end, or at an iterator's position, is O(1), but `get(i)` walks the list: O(n). Each element also costs a node object (about 24–40 bytes of overhead).

In practice **`ArrayList` wins almost always**, even for insertions in the middle of moderate lists: shifting a contiguous array with `System.arraycopy` is very fast and cache-friendly, while following linked nodes scattered in memory is slow. Use `ArrayDeque` for queues and stacks, not `LinkedList`.

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;
import java.util.ListIterator;

class Main {
    static long time(Runnable r) {
        long t = System.nanoTime();
        r.run();
        return (System.nanoTime() - t) / 1_000_000;
    }

    public static void main(String[] args) {
        List<Integer> a = new ArrayList<>();
        List<Integer> l = new LinkedList<>();
        for (int i = 0; i < 50_000; i++) {
            a.add(i);
            l.add(i);
        }
        long ta = time(() -> { long s = 0; for (int i = 0; i < a.size(); i += 10) s += a.get(i); });
        long tl = time(() -> { long s = 0; for (int i = 0; i < l.size(); i += 10) s += l.get(i); });
        System.out.println("5 000 indexed gets: ArrayList " + ta + " ms, LinkedList " + tl + " ms");

        List<String> words = new ArrayList<>(List.of("alpha", "beta", "gamma", "delta"));
        words.add(1, "inserted");                 // shifts later elements right
        words.set(0, "ALPHA");
        words.remove("gamma");                    // remove(Object)
        words.remove(0);                          // remove(int index) — beware with List<Integer>!
        System.out.println(words + " indexOf(beta)=" + words.indexOf("beta"));
        System.out.println(words.subList(1, 3) + " first=" + words.getFirst() + " last=" + words.getLast());

        ListIterator<String> it = words.listIterator();
        while (it.hasNext()) {
            String w = it.next();
            if (w.length() > 5) {
                it.set(w.substring(0, 5) + "…");  // modify through the iterator
            }
        }
        System.out.println(words + " reversed " + words.reversed());
    }
}
```

**Trap:** on a `List<Integer>`, `list.remove(1)` removes the element **at index 1**, not the value 1 (the `int` argument matches `remove(int)` exactly, phase 1 of overload resolution, Module 3). Write `list.remove(Integer.valueOf(1))` to remove a value.

:::quiz single
Why is adding to the end of an `ArrayList` "amortised O(1)" rather than always O(1)?
- [ ] Because the JIT sometimes optimises it away
- [x] Because occasionally the backing array is full and must be copied into a larger one (O(n)), but growing by a constant factor makes the average cost per add constant
- [ ] Because `ArrayList` is a linked list internally
- [ ] It's O(log n) on average
> With growth by a factor of 1.5, the total copying for n adds is a geometric series bounded by a constant times n.
:::

:::exercise Removing while iterating
Write `static void removeShort(List<String> words, int minLength)` in class `Prune` that removes, **in place**, every word shorter than `minLength`, and `static List<Integer> dedupeKeepOrder(List<Integer> xs)` returning a new list with duplicates removed, keeping the first occurrence of each value. Don't use a `for`-each loop that removes (it throws `ConcurrentModificationException`).

```java starter
import java.util.List;

class Prune {
    static void removeShort(List<String> words, int minLength) {
    }

    static List<Integer> dedupeKeepOrder(List<Integer> xs) {
        return xs;
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

class Prune {
    static void removeShort(List<String> words, int minLength) {
        words.removeIf(w -> w.length() < minLength);
    }

    static List<Integer> dedupeKeepOrder(List<Integer> xs) {
        return new ArrayList<>(new LinkedHashSet<>(xs));
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("removeShort", () -> { List<String> w = new ArrayList<>(List.of("a", "tree", "is", "green", "go")); Prune.removeShort(w, 3); return w; }, List.of("tree", "green"));
        Check.eq("removeShort removes nothing", () -> { List<String> w = new ArrayList<>(List.of("java")); Prune.removeShort(w, 1); return w; }, List.of("java"));
        Check.eq("dedupe keeps first occurrences", () -> Prune.dedupeKeepOrder(List.of(3, 1, 3, 2, 1, 4)), List.of(3, 1, 2, 4));
        Check.eq("dedupe of empty", () -> Prune.dedupeKeepOrder(List.of()), List.of());
        Check.ok("dedupe returns a modifiable new list", () -> { List<Integer> in = List.of(1, 1); List<Integer> out = Prune.dedupeKeepOrder(in); out.add(9); return out.size() == 2 && in.size() == 2; });
        Check.done();
    }
}
```

**Line by line.** `removeIf` takes a predicate and removes every matching element in one pass; for `ArrayList` it is O(n), compacting the array once, while calling `remove(i)` in a loop would be O(n²) and easy to get wrong (indices shift after each removal). `LinkedHashSet` keeps insertion order and ignores later duplicates, so copying the list into it and back into an `ArrayList` keeps the first occurrence of each value in its original order.
:::

## 10.3 Sets: HashSet, LinkedHashSet and TreeSet

A **`Set`** holds no duplicates, as defined by `equals` (and `hashCode` for hash sets, `compareTo` or a comparator for tree sets).

| | Order | add / contains / remove | Requires |
|---|---|---|---|
| `HashSet` | none (unpredictable) | O(1) average | `equals` + `hashCode` |
| `LinkedHashSet` | insertion order | O(1) average | `equals` + `hashCode` |
| `TreeSet` | sorted | O(log n) | `Comparable` or a `Comparator` |
| `EnumSet` | enum declaration order | O(1), a bit vector | enum elements |

```java
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

class Main {
    public static void main(String[] args) {
        List<String> input = List.of("kiwi", "apple", "fig", "apple", "banana", "cherry", "fig");
        System.out.println(new HashSet<>(input));
        System.out.println(new LinkedHashSet<>(input));
        TreeSet<String> sorted = new TreeSet<>(input);
        System.out.println(sorted);
        System.out.println("first " + sorted.first() + ", last " + sorted.last()
                + ", ceiling(c) " + sorted.ceiling("c") + ", headSet(cherry) " + sorted.headSet("cherry")
                + ", descending " + sorted.descendingSet());

        Set<Integer> a = new HashSet<>(List.of(1, 2, 3, 4)), b = Set.of(3, 4, 5);
        Set<Integer> union = new TreeSet<>(a);
        union.addAll(b);
        Set<Integer> inter = new TreeSet<>(a);
        inter.retainAll(b);
        Set<Integer> diff = new TreeSet<>(a);
        diff.removeAll(b);
        System.out.println("union " + union + " intersection " + inter + " difference " + diff);
        System.out.println("add returns " + a.add(1) + " for a duplicate");

        TreeSet<String> byLength = new TreeSet<>(java.util.Comparator.comparingInt(String::length));
        byLength.addAll(input);
        System.out.println(byLength + "  <- the comparator says equal lengths are duplicates!");
    }
}
```

The last line is a classic trap: a `TreeSet` decides duplicates with its **comparator**, not `equals`. Two different words of the same length compare as 0, so only one survives. Add tie-breakers (`thenComparing(Comparator.naturalOrder())`) when sorting distinct objects.

:::quiz multi
Which statements are true?
- [x] A `TreeSet<String>` iterates in sorted order
- [ ] `HashSet` iterates in insertion order
- [x] `LinkedHashSet` iterates in insertion order
- [x] `Set.add` returns `false` if the element was already present
- [ ] A `TreeSet` uses `hashCode` to detect duplicates
> `HashSet`'s order depends on hash codes and table size and can change when it resizes; never rely on it.
:::

## 10.4 HashMap from the inside

A **`Map<K, V>`** associates keys with values; keys are unique. `HashMap` is a **hash table**: an array of *buckets*. To find a key's bucket, it computes `key.hashCode()`, mixes the high bits into the low bits (`h ^ (h >>> 16)`), and keeps the low bits with a mask: `index = (capacity − 1) & hash` (capacity is always a power of two). Keys in the same bucket form a chain, searched with `equals`.

Try it: put keys, watch which bucket they land in, create a collision, and add enough entries to trigger a resize.

:::widget hashmap cap=8
:::

- **Load factor 0.75:** when `size > 0.75 × capacity`, the table doubles and every entry is redistributed (each stays at index `i` or moves to `i + oldCapacity`). Pre-size a map you'll fill with many entries: `HashMap.newHashMap(expectedSize)` (Java 19).
- **Treeification:** if one bucket's chain grows to 8 entries (and the table has at least 64 buckets), it becomes a red-black tree, so even pathological collisions cost O(log n) rather than O(n). This defends against attacks that send many keys with the same hash.
- Average cost of `get`, `put`, `remove`: **O(1)**, provided `hashCode` spreads keys well.
- **Keys must not change** in a way that affects `equals`/`hashCode` while they are in the map; the entry would be stranded in the wrong bucket.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

class Main {
    public static void main(String[] args) {
        Map<String, Integer> stock = new HashMap<>();
        stock.put("apple", 10);
        stock.put("pear", 3);
        Integer old = stock.put("apple", 12);          // returns the previous value
        System.out.println("old " + old + ", now " + stock.get("apple") + ", kiwi " + stock.get("kiwi"));
        System.out.println(stock.getOrDefault("kiwi", 0) + " " + stock.containsKey("pear") + " " + stock.containsValue(3));

        String text = "the quick brown fox jumps over the lazy dog the end";
        Map<String, Integer> counts = new TreeMap<>();
        for (String w : text.split(" ")) {
            counts.merge(w, 1, Integer::sum);          // insert 1, or add 1 to the existing count
        }
        System.out.println(counts);

        Map<Character, java.util.List<String>> byInitial = new TreeMap<>();
        for (String w : text.split(" ")) {
            byInitial.computeIfAbsent(w.charAt(0), k -> new java.util.ArrayList<>()).add(w);
        }
        System.out.println(byInitial);

        stock.putIfAbsent("pear", 99);                 // no change: key exists
        stock.computeIfPresent("pear", (k, v) -> v - 1);
        stock.compute("plum", (k, v) -> v == null ? 1 : v + 1);
        stock.replaceAll((k, v) -> v * 10);
        for (Map.Entry<String, Integer> e : stock.entrySet()) {
            System.out.print(e.getKey() + "=" + e.getValue() + " ");
        }
        System.out.println();
        stock.entrySet().removeIf(e -> e.getValue() > 50);   // views write through to the map
        System.out.println(stock.keySet() + " " + stock.values());
    }
}
```

| Method | Meaning |
|---|---|
| `getOrDefault(k, d)` | value, or `d` if absent (no `null` surprises) |
| `putIfAbsent(k, v)` | put only if absent |
| `merge(k, v, f)` | put `v` if absent, else replace with `f(old, v)`; a `null` result removes the key |
| `computeIfAbsent(k, f)` | get, or create with `f(k)` and store: ideal for multimaps |
| `compute`, `computeIfPresent` | general update with a function of the key and the old value |
| `keySet()`, `values()`, `entrySet()` | **live views**: removing through them removes from the map |

:::quiz single
A class used as a `HashMap` key overrides `equals` but not `hashCode`. What happens?
- [ ] It works but more slowly
- [x] Two equal keys usually land in different buckets, so `get` with an equal-but-different key object returns `null`
- [ ] Compile error
- [ ] The map throws `IllegalStateException`
> `HashMap` looks in the bucket chosen by `hashCode` first and only then calls `equals` on the entries there.
:::

:::exercise Grouping and counting with Map methods
Write in class `Groups`:

- `static Map<Integer, List<String>> byLength(List<String> words)`: words grouped by length, each group in input order, keys sorted (use a `TreeMap` and `computeIfAbsent`);
- `static Map<Character, Integer> letterCounts(String s)`: count of each letter (case-insensitive, letters only) using `merge`;
- `static String mostFrequent(List<String> words)`: the most frequent word, ties broken by the alphabetically smallest; `null` for an empty list.

```java starter
import java.util.List;
import java.util.Map;

class Groups {
    static Map<Integer, List<String>> byLength(List<String> words) {
        return null;
    }

    static Map<Character, Integer> letterCounts(String s) {
        return null;
    }

    static String mostFrequent(List<String> words) {
        return null;
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

class Groups {
    static Map<Integer, List<String>> byLength(List<String> words) {
        Map<Integer, List<String>> out = new TreeMap<>();
        for (String w : words) {
            out.computeIfAbsent(w.length(), k -> new ArrayList<>()).add(w);
        }
        return out;
    }

    static Map<Character, Integer> letterCounts(String s) {
        Map<Character, Integer> out = new TreeMap<>();
        for (char c : s.toLowerCase().toCharArray()) {
            if (Character.isLetter(c)) {
                out.merge(c, 1, Integer::sum);
            }
        }
        return out;
    }

    static String mostFrequent(List<String> words) {
        Map<String, Integer> counts = new HashMap<>();
        for (String w : words) {
            counts.merge(w, 1, Integer::sum);
        }
        String best = null;
        int bestCount = 0;
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            int c = e.getValue();
            if (c > bestCount || (c == bestCount && e.getKey().compareTo(best) < 0)) {
                best = e.getKey();
                bestCount = c;
            }
        }
        return best;
    }
}
```

```java tests
import java.util.List;
import java.util.Map;

class Main {
    public static void main(String[] args) {
        Check.eq("byLength", () -> Groups.byLength(List.of("fig", "kiwi", "pea", "plum", "banana")).toString(), "{3=[fig, pea], 4=[kiwi, plum], 6=[banana]}");
        Check.eq("letterCounts", () -> Groups.letterCounts("Hello, World!").toString(), "{d=1, e=1, h=1, l=3, o=2, r=1, w=1}");
        Check.eq("mostFrequent", () -> Groups.mostFrequent(List.of("b", "a", "b", "c", "a", "b")), "b");
        Check.eq("mostFrequent tie", () -> Groups.mostFrequent(List.of("pear", "fig", "pear", "fig")), "fig");
        Check.ok("mostFrequent of empty is null", () -> Groups.mostFrequent(List.of()) == null);
        Check.done();
    }
}
```

**Line by line.** `computeIfAbsent` returns the existing list for a length, or creates, stores and returns a new one, so the whole multimap update is one line. `merge(c, 1, Integer::sum)` inserts 1 for a new letter or adds 1 to the existing count. `TreeMap` keeps keys sorted, which makes the printed output predictable. In `mostFrequent`, the tie-breaking comparison only runs when `c == bestCount`, which can't happen while `best` is still `null` (counts are at least 1), so `compareTo(best)` is safe.
:::

## 10.5 LinkedHashMap, TreeMap and NavigableMap

**`LinkedHashMap`** is a `HashMap` that also links its entries in **insertion order** (or, optionally, **access order**). With access order and the `removeEldestEntry` hook, it becomes an **LRU cache** in a few lines.

**`TreeMap`** is a red-black tree: keys are kept **sorted**, and all operations are O(log n). Its `NavigableMap` methods answer ordered questions: the greatest key ≤ x (`floorKey`), the smallest key ≥ x (`ceilingKey`), and sub-maps by range.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

class LruCache<K, V> extends LinkedHashMap<K, V> {
    private final int capacity;

    LruCache(int capacity) {
        super(16, 0.75f, true);                 // true = access order
        this.capacity = capacity;
    }

    @Override
    protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
        return size() > capacity;               // evict the least recently used entry
    }
}

class Main {
    public static void main(String[] args) {
        LruCache<String, Integer> cache = new LruCache<>(3);
        cache.put("a", 1);
        cache.put("b", 2);
        cache.put("c", 3);
        cache.get("a");                         // a becomes most recently used
        cache.put("d", 4);                      // evicts b, the least recently used
        System.out.println(cache);

        NavigableMap<Integer, String> grades = new TreeMap<>(Map.of(90, "A", 80, "B", 70, "C", 60, "D", 0, "F"));
        for (int score : new int[] {95, 83, 70, 61, 12}) {
            System.out.print(score + "→" + grades.floorEntry(score).getValue() + " ");
        }
        System.out.println();

        TreeMap<String, Integer> population = new TreeMap<>();
        population.put("Jeddah", 4_700_000);
        population.put("Riyadh", 7_700_000);
        population.put("Dammam", 1_300_000);
        population.put("Makkah", 2_400_000);
        population.put("Madinah", 1_500_000);
        System.out.println(population.firstKey() + " .. " + population.lastKey());
        System.out.println("cities from J to Mz: " + population.subMap("J", true, "Mz", true).keySet());
        System.out.println("descending: " + population.descendingMap().keySet());
        System.out.println("pollFirstEntry: " + population.pollFirstEntry() + ", left " + population.size());
    }
}
```

:::quiz single
`NavigableMap<Integer, String> m` holds keys 10, 20 and 30. What does `m.floorKey(25)` return?
- [ ] 30
- [x] 20
- [ ] 25
- [ ] `null`
> `floorKey` is the greatest key ≤ the argument; `ceilingKey(25)` would be 30, `lowerKey(20)` would be 10.
:::

:::exercise Time-based lookups with TreeMap
Write `class PriceHistory` that records prices at timestamps (`long` seconds) with `record(long time, double price)` and answers `priceAt(long time)`: the most recent price recorded **at or before** that time, throwing `java.util.NoSuchElementException` if there is none; and `double average(long from, long to)`: the average of prices recorded in `[from, to]` (inclusive), `Double.NaN` if none.

```java starter
class PriceHistory {
    void record(long time, double price) {
    }

    double priceAt(long time) {
        return 0;
    }

    double average(long from, long to) {
        return 0;
    }
}
```

```java solution
import java.util.Map;
import java.util.NavigableMap;
import java.util.NoSuchElementException;
import java.util.TreeMap;

class PriceHistory {
    private final NavigableMap<Long, Double> prices = new TreeMap<>();

    void record(long time, double price) {
        prices.put(time, price);
    }

    double priceAt(long time) {
        Map.Entry<Long, Double> e = prices.floorEntry(time);
        if (e == null) {
            throw new NoSuchElementException("no price at or before " + time);
        }
        return e.getValue();
    }

    double average(long from, long to) {
        var window = prices.subMap(from, true, to, true);
        if (window.isEmpty()) {
            return Double.NaN;
        }
        double sum = 0;
        for (double p : window.values()) {
            sum += p;
        }
        return sum / window.size();
    }
}
```

```java tests
import java.util.NoSuchElementException;

class Main {
    static PriceHistory sample() {
        PriceHistory h = new PriceHistory();
        h.record(100, 10.0);
        h.record(300, 12.0);
        h.record(200, 11.0);
        h.record(500, 15.0);
        return h;
    }

    public static void main(String[] args) {
        Check.close("priceAt exact time", () -> sample().priceAt(200), 11.0, 1e-12);
        Check.close("priceAt between", () -> sample().priceAt(450), 12.0, 1e-12);
        Check.close("priceAt after last", () -> sample().priceAt(9999), 15.0, 1e-12);
        Check.throwsEx("priceAt before first", NoSuchElementException.class, () -> sample().priceAt(50));
        Check.close("average 100..300", () -> sample().average(100, 300), 11.0, 1e-12);
        Check.close("average 250..600", () -> sample().average(250, 600), 13.5, 1e-12);
        Check.ok("average of empty window is NaN", () -> Double.isNaN(sample().average(301, 499)));
        Check.done();
    }
}
```

**Line by line.** A `TreeMap` keyed by time keeps prices sorted however they were recorded (the third record arrives out of order). `floorEntry(time)` finds the latest entry at or before `time` in O(log n), or `null` if every entry is later. `subMap(from, true, to, true)` is a **view** of the inclusive range, found in O(log n) without copying; iterating its `values()` visits only that window.
:::

## 10.6 Queues, deques and priority queues

```java
import java.util.ArrayDeque;
import java.util.Comparator;
import java.util.Deque;
import java.util.PriorityQueue;
import java.util.Queue;

class Main {
    record Job(String name, int priority) {}

    public static void main(String[] args) {
        Queue<String> fifo = new ArrayDeque<>();        // queue: add at the tail, remove at the head
        fifo.offer("first");
        fifo.offer("second");
        fifo.offer("third");
        System.out.println(fifo.poll() + " then " + fifo.peek() + "; left " + fifo);

        Deque<Integer> stack = new ArrayDeque<>();      // stack: push and pop at the head
        for (int i = 1; i <= 4; i++) {
            stack.push(i);
        }
        System.out.println("pop " + stack.pop() + ", stack now " + stack);

        Deque<Character> window = new ArrayDeque<>();   // double-ended: both ends
        for (char c : "sliding".toCharArray()) {
            window.offerLast(c);
            if (window.size() > 3) {
                window.pollFirst();
            }
            System.out.print(window + " ");
        }
        System.out.println();

        PriorityQueue<Job> jobs = new PriorityQueue<>(Comparator.comparingInt(Job::priority).reversed());
        jobs.add(new Job("backup", 2));
        jobs.add(new Job("security patch", 9));
        jobs.add(new Job("newsletter", 1));
        jobs.add(new Job("outage", 10));
        System.out.println("internal order (a heap, not sorted): " + jobs);
        while (!jobs.isEmpty()) {
            System.out.print(jobs.poll().name() + " | ");
        }
        System.out.println();
    }
}
```

| Operation | Throws on failure | Returns a special value |
|---|---|---|
| insert | `add(e)` | `offer(e)` → `false` |
| remove head | `remove()` | `poll()` → `null` |
| examine head | `element()` | `peek()` → `null` |

- **`ArrayDeque`** is a circular array: O(1) at both ends, faster than `LinkedList` and than the legacy `Stack` class (which is synchronised and extends `Vector`). It rejects `null` elements.
- **`PriorityQueue`** is a binary heap: `offer` and `poll` are O(log n), `peek` is O(1). Its iteration order and `toString` are **not** sorted; only repeated `poll` yields elements in priority order.

:::exercise Merge k sorted lists
Write `static List<Integer> mergeSorted(List<List<Integer>> lists)` in class `KMerge` that merges k sorted lists into one sorted list in O(N log k) time, using a `PriorityQueue` holding one "cursor" (list index and position) per list.

```java starter
import java.util.List;

class KMerge {
    static List<Integer> mergeSorted(List<List<Integer>> lists) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;

class KMerge {
    private record Cursor(int list, int pos, int value) {}

    static List<Integer> mergeSorted(List<List<Integer>> lists) {
        PriorityQueue<Cursor> pq = new PriorityQueue<>((a, b) -> Integer.compare(a.value(), b.value()));
        for (int i = 0; i < lists.size(); i++) {
            if (!lists.get(i).isEmpty()) {
                pq.add(new Cursor(i, 0, lists.get(i).get(0)));
            }
        }
        List<Integer> out = new ArrayList<>();
        while (!pq.isEmpty()) {
            Cursor c = pq.poll();
            out.add(c.value());
            List<Integer> src = lists.get(c.list());
            if (c.pos() + 1 < src.size()) {
                pq.add(new Cursor(c.list(), c.pos() + 1, src.get(c.pos() + 1)));
            }
        }
        return out;
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("three lists", () -> KMerge.mergeSorted(List.of(List.of(1, 4, 9), List.of(2, 3, 10), List.of(5))), List.of(1, 2, 3, 4, 5, 9, 10));
        Check.eq("with empty lists", () -> KMerge.mergeSorted(List.of(List.of(), List.of(7), List.of())), List.of(7));
        Check.eq("no lists", () -> KMerge.mergeSorted(List.of()), List.of());
        Check.eq("duplicates", () -> KMerge.mergeSorted(List.of(List.of(1, 1), List.of(1))), List.of(1, 1, 1));
        Check.ok("1000 lists of 100", () -> {
            List<List<Integer>> ls = new ArrayList<>();
            for (int i = 0; i < 1000; i++) { List<Integer> l = new ArrayList<>(); for (int j = 0; j < 100; j++) l.add(j * 1000 + i); ls.add(l); }
            List<Integer> m = KMerge.mergeSorted(ls);
            for (int i = 0; i < m.size(); i++) if (m.get(i) != i) return false;
            return m.size() == 100_000;
        });
        Check.done();
    }
}
```

**Line by line.** The heap holds at most one cursor per input list, so it never has more than k entries, and each `poll`/`add` costs O(log k). Each cursor is a small private record carrying the list number, the position and the value (so comparisons don't need to look the value up again). After emitting the smallest value, the cursor advances in its own list if any elements remain. Every one of the N values passes through the heap once: O(N log k) overall.
:::

## 10.7 Iterators and fail-fast behaviour

Every collection provides an `Iterator`. Most JDK collections are **fail-fast**: if the collection is structurally modified (elements added or removed) while you iterate, other than through the iterator itself, the next `next()` throws **`ConcurrentModificationException`**. This catches bugs early; it is a best-effort check, not a thread-safety mechanism.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<Integer> xs = new ArrayList<>(List.of(1, 2, 3, 4, 5, 6));
        try {
            for (Integer x : xs) {
                if (x % 2 == 0) {
                    xs.remove(x);                 // modifies the list behind the iterator's back
                }
            }
        } catch (ConcurrentModificationException e) {
            System.out.println("ConcurrentModificationException");
        }

        xs = new ArrayList<>(List.of(1, 2, 3, 4, 5, 6));
        Iterator<Integer> it = xs.iterator();
        while (it.hasNext()) {
            if (it.next() % 2 == 0) {
                it.remove();                      // the safe way: remove through the iterator
            }
        }
        System.out.println(xs);
    }
}
```

The enhanced `for` loop uses an iterator behind the scenes, which is why removing inside it fails. Use `Iterator.remove`, `removeIf`, or build a new collection.

## 10.8 Immutable and unmodifiable collections

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;

class Main {
    public static void main(String[] args) {
        List<String> fixed = List.of("a", "b", "c");        // immutable: no add, remove or set
        Set<Integer> s = Set.of(3, 1, 2);
        Map<String, Integer> m = Map.of("one", 1, "two", 2);
        try {
            fixed.add("d");
        } catch (UnsupportedOperationException e) {
            System.out.println("List.of is immutable");
        }
        try {
            List.of("x", null);
        } catch (NullPointerException e) {
            System.out.println("List.of rejects nulls");
        }

        List<String> source = new ArrayList<>(List.of("x", "y"));
        List<String> view = Collections.unmodifiableList(source);   // read-only VIEW
        List<String> copy = List.copyOf(source);                     // independent immutable COPY
        source.add("z");
        System.out.println("view sees " + view + ", copy keeps " + copy);
        System.out.println(s.size() + " " + m.get("two"));
    }
}
```

- **`List.of`, `Set.of`, `Map.of`, `copyOf`** create **immutable** collections: compact, thread-safe, and they reject `null`. `Set.of` and `Map.of` also reject duplicates, and their iteration order is deliberately unspecified.
- **`Collections.unmodifiableList(x)`** returns a read-only **view**: callers can't modify it, but changes to the underlying list show through.
- Return immutable collections from your APIs, or copies, so callers can't corrupt your object's state (Module 5).

:::quiz multi
Which statements are true?
- [x] `List.of(1, 2).add(3)` throws `UnsupportedOperationException`
- [x] `Collections.unmodifiableList(list)` reflects later changes made to `list`
- [ ] `List.copyOf(list)` reflects later changes made to `list`
- [x] `Map.of("a", 1, "a", 2)` throws `IllegalArgumentException`
- [ ] `Set.of` iterates in insertion order
> `copyOf` takes a snapshot. `Map.of` rejects duplicate keys at creation.
:::

## 10.9 Choosing a collection

| You need… | Use | Key costs |
|---|---|---|
| a growable sequence, indexed access | `ArrayList` | get O(1), add at end amortised O(1) |
| a queue or a stack | `ArrayDeque` | O(1) at both ends |
| always the smallest/largest next | `PriorityQueue` | offer/poll O(log n) |
| fast membership | `HashSet` | O(1) average |
| membership, keeping insertion order | `LinkedHashSet` | O(1) average |
| sorted, range queries | `TreeSet` / `TreeMap` | O(log n) |
| key → value lookup | `HashMap` | O(1) average |
| key → value, predictable order or LRU | `LinkedHashMap` | O(1) average |
| enum keys or elements | `EnumMap` / `EnumSet` | O(1), very compact |
| fixed data, safe to share | `List.of` / `Map.of` / `copyOf` | immutable |
| many threads | `ConcurrentHashMap`, `CopyOnWriteArrayList`… | Module 24 |

## Challenge questions

**1.** Why must `HashMap`'s capacity be a power of two, and why does it XOR the high 16 bits of the hash into the low bits?

:::answer Answer
With a power-of-two capacity, `hash % capacity` can be computed as `hash & (capacity − 1)`, a single fast AND instead of a division. But that keeps only the low bits, so hash codes that differ only in their high bits (common for some key types, such as floats or objects whose identity hashes are aligned) would all collide. `h ^ (h >>> 16)` folds the high bits into the low ones cheaply, so they influence the bucket index.
:::

**2.** A `TreeMap<Person, Integer>` uses a comparator that compares only by surname. What goes wrong when you add two people with the same surname?

:::answer Answer
The second `put` finds a key that compares as equal (comparator returns 0), so it **replaces the value** of the existing entry instead of adding a new one; the map thinks they're the same key. Tree-based collections use the comparator for equality, so the comparator must be "consistent with equals" for distinct objects to stay distinct: add tie-breakers (first name, then an ID).
:::

**3.** `List<Integer> xs = new ArrayList<>(List.of(10, 20, 30)); xs.remove(1);` What is `xs`, and why?

:::answer Answer
`[10, 30]`. The argument `1` is an `int`, which exactly matches `remove(int index)` in the first phase of overload resolution, before boxing would be considered for `remove(Object)`. To remove the value 1, write `xs.remove(Integer.valueOf(1))` (here that would remove nothing, since 1 isn't in the list).
:::

## Module project: a book-search engine

**Goal.** Build a small full-text search engine over a list of books (title, author, year, description):

- an **inverted index** `Map<String, Set<Integer>>` from each word to the IDs of the books containing it (lowercased, punctuation stripped, common stop words ignored);
- **AND** queries (`"java concurrency"` → books containing all words), ranked by how many times the words occur;
- **prefix search** for autocomplete (`"conc"` → `concurrency`, `concepts`…) using a `TreeMap`'s range view;
- an **LRU cache** of the last 3 queries' results, reporting cache hits;
- statistics: the 5 most common indexed words, using a `PriorityQueue`.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

record Book(int id, String title, String author, int year, String text) {}

final class SearchEngine {
    private static final Set<String> STOP = Set.of("a", "an", "and", "the", "of", "in", "to", "for", "with", "on", "is", "how");
    private final List<Book> books = new ArrayList<>();
    private final TreeMap<String, Map<Integer, Integer>> index = new TreeMap<>();   // word -> (book id -> count)
    private final Map<String, List<Book>> cache = new LinkedHashMap<>(16, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, List<Book>> eldest) {
            return size() > 3;
        }
    };
    private int hits, misses;

    static List<String> tokens(String text) {
        List<String> out = new ArrayList<>();
        for (String raw : text.toLowerCase().split("[^\\p{L}\\p{N}]+")) {
            if (!raw.isEmpty() && !STOP.contains(raw)) {
                out.add(raw);
            }
        }
        return out;
    }

    void add(Book b) {
        books.add(b);
        for (String w : tokens(b.title() + " " + b.author() + " " + b.text())) {
            index.computeIfAbsent(w, k -> new HashMap<>()).merge(b.id(), 1, Integer::sum);
        }
        cache.clear();                                   // results may have changed
    }

    List<Book> search(String query) {
        String key = String.join(" ", new TreeSet<>(tokens(query)));   // normalised cache key
        List<Book> cached = cache.get(key);
        if (cached != null) {
            hits++;
            return cached;
        }
        misses++;
        List<String> words = tokens(query);
        Map<Integer, Integer> score = null;
        for (String w : words) {
            Map<Integer, Integer> postings = index.getOrDefault(w, Map.of());
            if (score == null) {
                score = new HashMap<>(postings);
            } else {
                score.keySet().retainAll(postings.keySet());              // AND: keep books containing w too
                for (Map.Entry<Integer, Integer> e : score.entrySet()) {
                    e.setValue(e.getValue() + postings.get(e.getKey()));
                }
            }
        }
        List<Book> result = new ArrayList<>();
        if (score != null) {
            final Map<Integer, Integer> s = score;
            List<Integer> ids = new ArrayList<>(s.keySet());
            ids.sort(Comparator.comparing((Integer id) -> s.get(id)).reversed().thenComparing(id -> id));
            for (int id : ids) {
                result.add(books.get(id));
            }
        }
        List<Book> frozen = List.copyOf(result);
        cache.put(key, frozen);
        return frozen;
    }

    List<String> complete(String prefix, int limit) {
        String p = prefix.toLowerCase();
        List<String> out = new ArrayList<>();
        for (String w : index.subMap(p, true, p + Character.MAX_VALUE, false).keySet()) {
            out.add(w);
            if (out.size() == limit) {
                break;
            }
        }
        return out;
    }

    List<String> topWords(int k) {
        PriorityQueue<Map.Entry<String, Integer>> pq = new PriorityQueue<>(Map.Entry.comparingByValue());
        for (var e : index.entrySet()) {
            int total = 0;
            for (int c : e.getValue().values()) {
                total += c;
            }
            pq.add(Map.entry(e.getKey(), total));
            if (pq.size() > k) {
                pq.poll();                                           // drop the smallest: keep the top k
            }
        }
        List<String> out = new ArrayList<>();
        while (!pq.isEmpty()) {
            var e = pq.poll();
            out.add(0, e.getKey() + "×" + e.getValue());
        }
        return out;
    }

    String cacheStats() {
        return "cache hits " + hits + ", misses " + misses + ", cached keys " + cache.keySet();
    }
}

class Main {
    public static void main(String[] args) {
        SearchEngine se = new SearchEngine();
        se.add(new Book(0, "Java Concurrency in Practice", "Brian Goetz", 2006,
                "Threads, locks, the Java memory model and concurrency utilities for Java programs."));
        se.add(new Book(1, "Effective Java", "Joshua Bloch", 2018,
                "Best practices for the Java platform: generics, enums, lambdas, streams and concurrency."));
        se.add(new Book(2, "Modern Java in Action", "Urma, Fusco, Mycroft", 2018,
                "Lambdas, streams, functional programming and reactive concepts in modern Java."));
        se.add(new Book(3, "The Art of Computer Programming", "Donald Knuth", 1968,
                "Fundamental algorithms, sorting and searching, combinatorial concepts."));

        for (String q : List.of("java concurrency", "streams lambdas", "Concurrency JAVA", "sorting", "python", "java")) {
            List<Book> r = se.search(q);
            System.out.printf("%-20s -> %s%n", q, r.stream().map(Book::title).toList());
        }
        System.out.println(se.cacheStats());
        System.out.println("complete(\"con\") = " + se.complete("con", 5));
        System.out.println("complete(\"jav\") = " + se.complete("jav", 5));
        System.out.println("top words: " + se.topWords(5));
    }
}
```

**Tokenising.** The regular expression `[^\p{L}\p{N}]+` splits on any run of characters that are neither letters nor digits in any script, so punctuation disappears and accented words survive. Stop words are filtered with a `Set.of`, an O(1) lookup.

**The inverted index** maps each word to a *posting map* from book ID to the number of occurrences. `computeIfAbsent` creates posting maps on demand and `merge` counts occurrences, so `add` is two lines of real work. The outer map is a `TreeMap` because prefix search needs sorted keys.

**AND queries.** The first word's postings are copied into `score`. For each further word, `score.keySet().retainAll(...)` removes books that lack it, working through the live key-set view, and the remaining scores are increased through `Map.Entry.setValue`. Results are sorted by score descending, then by ID for a stable order.

**The LRU cache** is an anonymous subclass of an access-ordered `LinkedHashMap`. Queries are normalised into a key (the sorted set of tokens), so `"Concurrency JAVA"` hits the cache entry created by `"java concurrency"`. Cached lists are immutable copies (`List.copyOf`), so a caller can't corrupt them; adding a book clears the cache because results could change.

**Prefix search.** All words starting with `p` lie in the key range from `p` (inclusive) up to `p` followed by the largest `char`; `subMap` returns that range as a view in O(log n), and the loop stops at `limit` entries.

**Top-k with a min-heap.** A priority queue ordered by count keeps only the k largest entries: whenever it grows past k, the smallest is removed. That costs O(n log k), better than sorting everything when k is small. Polling the heap yields ascending counts, so each word is inserted at the front of the output list.

**Extensions.** Support OR and NOT queries; rank with TF-IDF (rarer words count more); add phrase search by storing word positions in the postings; make the engine thread-safe with `ConcurrentHashMap` (Module 24).
:::
