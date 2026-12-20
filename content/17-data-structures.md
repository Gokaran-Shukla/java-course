---
title: Data Structures from Scratch
part: Part IV · Building Real Programs
focus: ★★★ Core
time: 10 h
summary: Building the structures behind the collections library and seeing what they cost; a growable array with amortised analysis; singly and doubly linked lists with sentinels and iterators; stacks, queues and a circular ring buffer; a hash table with open addressing and linear probing; a binary min-heap and heap operations; binary search trees, their degenerate cases, and an AVL tree with rotations; tries for prefix queries; union-find with path compression and union by rank; graph representations; bit sets; memory layout of Java objects and why arrays of primitives win. Project: a generic AVL-tree sorted map with in-order iteration and range queries, benchmarked against java.util.TreeMap.
---

Modules 9 and 10 *used* generic collections. This module **builds** them. Implementing a structure yourself is the best way to understand what its operations cost, why `ArrayList` beats `LinkedList`, why a hash table needs a good hash function, and how a balanced tree stays balanced. Each structure is written as a small, generic, well-encapsulated Java class, with the invariants that make it correct stated explicitly. These are also standard interview questions.

## 17.1 A growable array

`ArrayList` is an array plus a size. When the array is full, it allocates a bigger one and copies. Growing by a **constant factor** (here ×2) makes appends **amortised O(1)**: n appends cause copies of 1 + 2 + 4 + … + n < 2n elements in total.

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class DynArray<E> implements Iterable<E> {
    private Object[] data = new Object[2];
    private int size;
    long copies;                                 // instrumentation for the demo

    void add(E e) {
        if (size == data.length) {
            copies += size;
            data = Arrays.copyOf(data, data.length * 2);
        }
        data[size++] = e;
    }

    @SuppressWarnings("unchecked")
    E get(int i) {
        java.util.Objects.checkIndex(i, size);
        return (E) data[i];
    }

    @SuppressWarnings("unchecked")
    E removeLast() {
        if (size == 0) {
            throw new NoSuchElementException();
        }
        E e = (E) data[--size];
        data[size] = null;                       // don't keep garbage reachable
        if (size > 0 && size == data.length / 4) {
            data = Arrays.copyOf(data, data.length / 2);   // shrink at 1/4, not 1/2, to avoid thrashing
        }
        return e;
    }

    int size() {
        return size;
    }

    int capacity() {
        return data.length;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
            private int i = 0;

            public boolean hasNext() {
                return i < size;
            }

            @SuppressWarnings("unchecked")
            public E next() {
                if (i >= size) {
                    throw new NoSuchElementException();
                }
                return (E) data[i++];
            }
        };
    }
}

class Main {
    public static void main(String[] args) {
        DynArray<Integer> a = new DynArray<>();
        for (int n = 1; n <= 1_000_000; n++) {
            a.add(n);
            if (n == 10 || n == 1000 || n == 1_000_000) {
                System.out.printf("after %,9d adds: capacity %,9d, elements copied so far %,9d (%.2f per add)%n",
                        n, a.capacity(), a.copies, (double) a.copies / n);
            }
        }
        long sum = 0;
        for (int x : a) {
            sum += x;
        }
        System.out.println("sum " + sum + ", get(41) = " + a.get(41));
        while (a.size() > 10) {
            a.removeLast();
        }
        System.out.println("after removals: size " + a.size() + ", capacity " + a.capacity());
    }
}
```

The copies per add stay below 2, however many elements are added. Shrinking only when the array is a quarter full (not half) prevents a sequence of add/remove at the boundary from copying every time.

:::quiz single
If a dynamic array grew by a fixed amount (say +10 slots) instead of doubling, what would n appends cost?
- [ ] O(n), the same as doubling
- [x] O(n²), because each resize copies all elements and there are about n/10 resizes
- [ ] O(log n)
- [ ] O(n log n)
> Copies total 10 + 20 + … + n ≈ n²/20. Only geometric growth keeps the amortised cost constant.
:::

## 17.2 Linked lists

A linked list stores each element in a **node** with a reference to the next (and, for a doubly linked list, the previous) node. Insertion and removal at a known node are O(1); finding the i-th element is O(n). A **sentinel** node (a dummy head that's always present) removes special cases for the empty list.

:::mem Inserting into a singly linked list after a node
```java
Node c = new Node(30, null);
Node a = new Node(10, c);
Node b = new Node(20, null);
b.next = a.next;
a.next = b;
```
@ 2 | a list of two nodes: 10 → 30
stack main
  c : Node -> #n3
  a : Node -> #n1 *
heap
  #n1 : Node = value=10 | next->#n3
  #n3 : Node = value=30 | next->null
@ 3 | a new node, not yet linked
stack main
  c : Node -> #n3
  a : Node -> #n1
  b : Node -> #n2 *
heap
  #n1 : Node = value=10 | next->#n3
  #n2 : Node = value=20 | next->null *
  #n3 : Node = value=30 | next->null
@ 4 | first, point the new node at a's successor
stack main
  c : Node -> #n3
  a : Node -> #n1
  b : Node -> #n2
heap
  #n1 : Node = value=10 | next->#n3
  #n2 : Node = value=20 | next->#n3 *
  #n3 : Node = value=30 | next->null
@ 5 | then link a to the new node: 10 → 20 → 30. Doing these two steps in the other order would lose the rest of the list
stack main
  c : Node -> #n3
  a : Node -> #n1
  b : Node -> #n2
heap
  #n1 : Node = value=10 | next->#n2 *
  #n2 : Node = value=20 | next->#n3
  #n3 : Node = value=30 | next->null
:::

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class LinkedDeque<E> implements Iterable<E> {
    private static final class Node<E> {
        E value;
        Node<E> prev, next;

        Node(E value) {
            this.value = value;
        }
    }

    private final Node<E> sentinel = new Node<>(null);    // sentinel.next = first, sentinel.prev = last
    private int size;

    LinkedDeque() {
        sentinel.next = sentinel.prev = sentinel;         // an empty circular list
    }

    private void linkAfter(Node<E> at, E e) {
        Node<E> n = new Node<>(e);
        n.prev = at;
        n.next = at.next;
        at.next.prev = n;
        at.next = n;
        size++;
    }

    private E unlink(Node<E> n) {
        if (n == sentinel) {
            throw new NoSuchElementException();
        }
        n.prev.next = n.next;
        n.next.prev = n.prev;
        size--;
        return n.value;
    }

    void addFirst(E e) { linkAfter(sentinel, e); }

    void addLast(E e) { linkAfter(sentinel.prev, e); }

    E removeFirst() { return unlink(sentinel.next); }

    E removeLast() { return unlink(sentinel.prev); }

    int size() { return size; }

    void reverse() {                                      // swap prev/next in every node, including the sentinel
        Node<E> n = sentinel;
        do {
            Node<E> t = n.next;
            n.next = n.prev;
            n.prev = t;
            n = t;
        } while (n != sentinel);
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
            private Node<E> cur = sentinel.next;

            public boolean hasNext() { return cur != sentinel; }

            public E next() {
                if (cur == sentinel) throw new NoSuchElementException();
                E v = cur.value;
                cur = cur.next;
                return v;
            }
        };
    }

    @Override
    public String toString() {
        StringBuilder sb = new StringBuilder("[");
        for (E e : this) {
            sb.append(sb.length() > 1 ? ", " : "").append(e);
        }
        return sb.append(']').toString();
    }
}

class Main {
    public static void main(String[] args) {
        LinkedDeque<String> d = new LinkedDeque<>();
        d.addLast("b");
        d.addLast("c");
        d.addFirst("a");
        d.addLast("d");
        System.out.println(d + " size " + d.size());
        d.reverse();
        System.out.println("reversed " + d);
        System.out.println("removed " + d.removeFirst() + " and " + d.removeLast() + " → " + d);
    }
}
```

The circular sentinel means `addFirst`, `addLast`, `removeFirst` and `removeLast` share two helpers with no `null` checks at all, which is how `java.util.LinkedList`-style code avoids edge-case bugs.

:::exercise Reverse a singly linked list
Given `final class ListNode { int val; ListNode next; }`, write in class `Lists`:

- `static ListNode reverse(ListNode head)`: reverse the list in place iteratively (O(n) time, O(1) extra memory) and return the new head;
- `static ListNode middle(ListNode head)`: the middle node (the second of two middles for even length) using a slow and a fast pointer;
- `static boolean hasCycle(ListNode head)`: Floyd's cycle detection.

```java starter
final class ListNode {
    int val;
    ListNode next;

    ListNode(int val, ListNode next) {
        this.val = val;
        this.next = next;
    }
}

class Lists {
    static ListNode reverse(ListNode head) {
        return head;
    }

    static ListNode middle(ListNode head) {
        return head;
    }

    static boolean hasCycle(ListNode head) {
        return false;
    }
}
```

```java solution
final class ListNode {
    int val;
    ListNode next;

    ListNode(int val, ListNode next) {
        this.val = val;
        this.next = next;
    }
}

class Lists {
    static ListNode reverse(ListNode head) {
        ListNode prev = null, cur = head;
        while (cur != null) {
            ListNode next = cur.next;
            cur.next = prev;
            prev = cur;
            cur = next;
        }
        return prev;
    }

    static ListNode middle(ListNode head) {
        ListNode slow = head, fast = head;
        while (fast != null && fast.next != null) {
            slow = slow.next;
            fast = fast.next.next;
        }
        return slow;
    }

    static boolean hasCycle(ListNode head) {
        ListNode slow = head, fast = head;
        while (fast != null && fast.next != null) {
            slow = slow.next;
            fast = fast.next.next;
            if (slow == fast) {
                return true;
            }
        }
        return false;
    }
}
```

```java tests
class Main {
    static ListNode of(int... xs) {
        ListNode head = null;
        for (int i = xs.length - 1; i >= 0; i--) head = new ListNode(xs[i], head);
        return head;
    }

    static String str(ListNode n) {
        StringBuilder sb = new StringBuilder();
        for (; n != null; n = n.next) sb.append(n.val).append(n.next != null ? "," : "");
        return sb.toString();
    }

    public static void main(String[] args) {
        Check.eq("reverse 1..5", () -> str(Lists.reverse(of(1, 2, 3, 4, 5))), "5,4,3,2,1");
        Check.eq("reverse single", () -> str(Lists.reverse(of(7))), "7");
        Check.ok("reverse empty", () -> Lists.reverse(null) == null);
        Check.eq("middle of 5", () -> Lists.middle(of(1, 2, 3, 4, 5)).val, 3);
        Check.eq("middle of 4", () -> Lists.middle(of(1, 2, 3, 4)).val, 3);
        Check.ok("no cycle", () -> !Lists.hasCycle(of(1, 2, 3)));
        Check.ok("cycle", () -> { ListNode h = of(1, 2, 3, 4); h.next.next.next.next = h.next; return Lists.hasCycle(h); });
        Check.ok("self loop", () -> { ListNode h = of(1); h.next = h; return Lists.hasCycle(h); });
        Check.done();
    }
}
```

**Line by line.** Reversal walks the list once with three references: `prev` (the already reversed part), `cur`, and `next` saved before `cur.next` is overwritten, the same "save before you overwrite" rule as in the memory diagram. The **slow/fast pointer** technique moves one pointer one step and the other two steps: when the fast one reaches the end, the slow one is in the middle. In a cycle, the fast pointer gains one step per iteration on the slow one, so they must meet inside the cycle (Floyd's "tortoise and hare"); without a cycle, the fast pointer reaches `null`.
:::

## 17.3 Stacks, queues and the ring buffer

A **stack** (LIFO) is just a dynamic array used at one end. A **queue** (FIFO) needs O(1) at both ends; a **ring buffer** (circular array) provides that without nodes: indices wrap around modulo the capacity. `ArrayDeque` is a ring buffer that grows.

:::exercise A fixed-capacity ring buffer
Write `final class RingBuffer` holding at most `capacity` `int`s with `offer(int x)` (returns `false` when full), `poll()` (throws `java.util.NoSuchElementException` when empty), `peek()`, `size()`, `isFull()`, and `toString()` listing elements from oldest to newest, like `"[3, 4, 5]"`. Use an `int[]` with a head index and a size; never shift elements.

```java starter
final class RingBuffer {
    RingBuffer(int capacity) {
    }

    boolean offer(int x) {
        return false;
    }

    int poll() {
        return 0;
    }

    int peek() {
        return 0;
    }

    int size() {
        return 0;
    }

    boolean isFull() {
        return false;
    }
}
```

```java solution
import java.util.NoSuchElementException;

final class RingBuffer {
    private final int[] buf;
    private int head, size;

    RingBuffer(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity < 1");
        }
        buf = new int[capacity];
    }

    boolean offer(int x) {
        if (size == buf.length) {
            return false;
        }
        buf[(head + size) % buf.length] = x;
        size++;
        return true;
    }

    int poll() {
        int x = peek();
        head = (head + 1) % buf.length;
        size--;
        return x;
    }

    int peek() {
        if (size == 0) {
            throw new NoSuchElementException("empty");
        }
        return buf[head];
    }

    int size() {
        return size;
    }

    boolean isFull() {
        return size == buf.length;
    }

    @Override
    public String toString() {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < size; i++) {
            sb.append(i > 0 ? ", " : "").append(buf[(head + i) % buf.length]);
        }
        return sb.append(']').toString();
    }
}
```

```java tests
import java.util.NoSuchElementException;

class Main {
    public static void main(String[] args) {
        Check.eq("FIFO order", () -> { RingBuffer r = new RingBuffer(3); r.offer(1); r.offer(2); r.offer(3); return "" + r.poll() + r.poll() + r.poll(); }, "123");
        Check.ok("full rejects", () -> { RingBuffer r = new RingBuffer(2); return r.offer(1) && r.offer(2) && !r.offer(3) && r.isFull(); });
        Check.eq("wraps around", () -> { RingBuffer r = new RingBuffer(3); for (int i = 1; i <= 3; i++) r.offer(i); r.poll(); r.poll(); r.offer(4); r.offer(5); return r.toString(); }, "[3, 4, 5]");
        Check.eq("many cycles", () -> { RingBuffer r = new RingBuffer(4); long s = 0; for (int i = 0; i < 1000; i++) { r.offer(i); if (r.isFull()) s += r.poll(); } return s + r.size(); }, 496_509L);
        Check.throwsEx("poll empty", NoSuchElementException.class, () -> new RingBuffer(1).poll());
        Check.done();
    }
}
```

**Line by line.** The elements occupy `size` consecutive slots starting at `head`, wrapping past the end of the array, so the next free slot is `(head + size) % capacity`. Polling advances `head` and shrinks `size`; nothing moves. Ring buffers are used for audio, network packets and logging because they never allocate after construction and both operations are O(1). (`ArrayDeque` uses a power-of-two capacity so that `% length` can be computed as `& (length − 1)`.)
:::

## 17.4 A hash table with open addressing

`HashMap` chains colliding entries in buckets (Module 10). **Open addressing** stores entries directly in the array and, on a collision, **probes** the following slots. Linear probing is very cache-friendly; it needs a lower load factor and **tombstones** (markers for deleted entries, so probe chains aren't broken).

```java
import java.util.Objects;

final class ProbingMap<K, V> {
    private static final Object TOMBSTONE = new Object();
    private Object[] keys = new Object[8];
    private Object[] vals = new Object[8];
    private int size, used;                              // used = live entries + tombstones
    long probes;

    private int slot(Object key) {
        int h = key.hashCode() * 0x9E3779B9;             // Fibonacci hashing: scramble all bits
        return h >>> (Integer.numberOfLeadingZeros(keys.length) + 1);   // keep the top log2(capacity) bits
    }

    @SuppressWarnings("unchecked")
    V get(K key) {
        for (int i = slot(key); keys[i] != null; i = (i + 1) & (keys.length - 1)) {
            probes++;
            if (keys[i] != TOMBSTONE && keys[i].equals(key)) {
                return (V) vals[i];
            }
        }
        return null;
    }

    void put(K key, V value) {
        Objects.requireNonNull(key);
        if (used + 1 > keys.length / 2) {                // keep the table at most half full
            resize(keys.length * 2);
        }
        int firstTomb = -1;
        int i = slot(key);
        for (; keys[i] != null; i = (i + 1) & (keys.length - 1)) {
            if (keys[i] == TOMBSTONE) {
                if (firstTomb < 0) firstTomb = i;
            } else if (keys[i].equals(key)) {
                vals[i] = value;
                return;
            }
        }
        if (firstTomb >= 0) {
            i = firstTomb;                               // reuse a deleted slot
        } else {
            used++;
        }
        keys[i] = key;
        vals[i] = value;
        size++;
    }

    boolean remove(K key) {
        for (int i = slot(key); keys[i] != null; i = (i + 1) & (keys.length - 1)) {
            if (keys[i] != TOMBSTONE && keys[i].equals(key)) {
                keys[i] = TOMBSTONE;
                vals[i] = null;
                size--;
                return true;
            }
        }
        return false;
    }

    @SuppressWarnings("unchecked")
    private void resize(int cap) {
        Object[] oldK = keys, oldV = vals;
        keys = new Object[cap];
        vals = new Object[cap];
        size = used = 0;
        for (int i = 0; i < oldK.length; i++) {
            if (oldK[i] != null && oldK[i] != TOMBSTONE) {
                put((K) oldK[i], (V) oldV[i]);           // tombstones are dropped
            }
        }
    }

    int size() { return size; }

    int capacity() { return keys.length; }
}

class Main {
    record BadKey(int id) {
        @Override
        public int hashCode() { return id % 4; }         // a terrible hash function
    }

    public static void main(String[] args) {
        ProbingMap<String, Integer> m = new ProbingMap<>();
        for (int i = 0; i < 10_000; i++) {
            m.put("key" + i, i);
        }
        m.remove("key42");
        m.probes = 0;
        long sum = 0;
        for (int i = 0; i < 10_000; i++) {
            Integer v = m.get("key" + i);
            sum += v == null ? 0 : v;
        }
        System.out.printf("good hash: size %d, capacity %d, %.2f probes per lookup, sum %d%n", m.size(), m.capacity(), m.probes / 10_000.0, sum);

        ProbingMap<BadKey, Integer> bad = new ProbingMap<>();
        for (int i = 0; i < 2_000; i++) {
            bad.put(new BadKey(i), i);
        }
        bad.probes = 0;
        for (int i = 0; i < 2_000; i++) {
            bad.get(new BadKey(i));
        }
        System.out.printf("bad hash:  %.1f probes per lookup (everything clusters in a few slots)%n", bad.probes / 2_000.0);
    }
}
```

Linear probing is sensitive to keys whose hash codes are *consecutive* (`"key1"`, `"key2"`… have nearly consecutive `String` hash codes), because they fill neighbouring slots and form long runs. Multiplying by an odd constant derived from the golden ratio (**Fibonacci hashing**) and keeping the *top* bits scatters them. With that and a table at most half full, a lookup takes about one or two probes on average. With a hash that maps every key to one of four values, all keys pile into one long cluster and each lookup scans hundreds of slots: O(n) per operation. Hash tables are only as good as their hash function.

## 17.5 Binary heaps

A **binary heap** is a complete binary tree stored in an **array**, with the *heap property*: every parent is ≤ its children (a min-heap). The children of index `i` are `2i + 1` and `2i + 2`; its parent is `(i − 1) / 2`. Insertion adds at the end and **sifts up**; removing the minimum moves the last element to the root and **sifts down**. Both are O(log n). `PriorityQueue` is exactly this.

```text
array:  [ 1 | 3 | 2 | 7 | 4 | 5 | 8 ]
index:    0   1   2   3   4   5   6

tree:         1
            /   \
           3     2
          / \   / \
         7   4 5   8
```

:::exercise A binary min-heap
Write `final class MinHeap` of `int`s backed by an `int[]` that grows when full, with `push(int x)`, `pop()` (remove and return the minimum, `NoSuchElementException` if empty), `peek()`, `size()`, and a static `heapSort(int[] a)` that returns a new sorted array by pushing everything and popping n times. Also write `static MinHeap heapify(int[] a)` that builds a heap in **O(n)** by sifting down every non-leaf from the last one to the root.

```java starter
final class MinHeap {
    void push(int x) {
    }

    int pop() {
        return 0;
    }

    int peek() {
        return 0;
    }

    int size() {
        return 0;
    }

    static int[] heapSort(int[] a) {
        return a;
    }

    static MinHeap heapify(int[] a) {
        return new MinHeap();
    }
}
```

```java solution
import java.util.Arrays;
import java.util.NoSuchElementException;

final class MinHeap {
    private int[] h = new int[8];
    private int n;

    void push(int x) {
        if (n == h.length) {
            h = Arrays.copyOf(h, n * 2);
        }
        h[n] = x;
        siftUp(n++);
    }

    int pop() {
        int min = peek();
        h[0] = h[--n];
        siftDown(0);
        return min;
    }

    int peek() {
        if (n == 0) {
            throw new NoSuchElementException("empty heap");
        }
        return h[0];
    }

    int size() {
        return n;
    }

    private void siftUp(int i) {
        while (i > 0) {
            int p = (i - 1) / 2;
            if (h[p] <= h[i]) {
                return;
            }
            swap(i, p);
            i = p;
        }
    }

    private void siftDown(int i) {
        while (true) {
            int l = 2 * i + 1, r = l + 1, m = i;
            if (l < n && h[l] < h[m]) m = l;
            if (r < n && h[r] < h[m]) m = r;
            if (m == i) {
                return;
            }
            swap(i, m);
            i = m;
        }
    }

    private void swap(int i, int j) {
        int t = h[i];
        h[i] = h[j];
        h[j] = t;
    }

    static int[] heapSort(int[] a) {
        MinHeap heap = heapify(a);
        int[] out = new int[a.length];
        for (int i = 0; i < out.length; i++) {
            out[i] = heap.pop();
        }
        return out;
    }

    static MinHeap heapify(int[] a) {
        MinHeap heap = new MinHeap();
        heap.h = Arrays.copyOf(a, Math.max(8, a.length));
        heap.n = a.length;
        for (int i = a.length / 2 - 1; i >= 0; i--) {
            heap.siftDown(i);
        }
        return heap;
    }
}
```

```java tests
import java.util.Arrays;
import java.util.NoSuchElementException;
import java.util.Random;

class Main {
    public static void main(String[] args) {
        Check.eq("pops in order", () -> { MinHeap h = new MinHeap(); for (int x : new int[] {5, 3, 8, 1, 9, 2}) h.push(x); StringBuilder s = new StringBuilder(); while (h.size() > 0) s.append(h.pop()); return s.toString(); }, "123589");
        Check.eq("heapSort", () -> MinHeap.heapSort(new int[] {4, -1, 7, 4, 0}), new int[] {-1, 0, 4, 4, 7});
        Check.eq("heapSort empty", () -> MinHeap.heapSort(new int[0]), new int[0]);
        Check.ok("heapSort agrees with Arrays.sort on random data", () -> {
            Random r = new Random(1);
            for (int t = 0; t < 50; t++) { int[] a = r.ints(r.nextInt(200), -1000, 1000).toArray(); int[] b = a.clone(); Arrays.sort(b); if (!Arrays.equals(MinHeap.heapSort(a), b)) return false; }
            return true;
        });
        Check.eq("heapify peek", () -> MinHeap.heapify(new int[] {9, 4, 7, 1, 8}).peek(), 1);
        Check.throwsEx("pop empty", NoSuchElementException.class, () -> new MinHeap().pop());
        Check.done();
    }
}
```

**Line by line.** `siftUp` swaps a new element with its parent while it is smaller, restoring the heap property along one path from leaf to root: O(log n). `siftDown` moves the root's replacement down, always swapping with the **smaller** child so that the new parent is ≤ both children. `heapify` starts from the last internal node (`n/2 − 1`) because leaves are already heaps; most nodes are near the bottom and sift down only a short way, so the total work is O(n), not O(n log n). Heap sort is O(n log n) in the worst case, uses no recursion, but is not stable.
:::

## 17.6 Binary search trees and AVL balancing

A **binary search tree** (BST) keeps every key in the left subtree smaller than the node's key and every key in the right subtree larger. Search, insert and delete follow one path from the root: O(height). For random insertions, the height is about 2.99 log₂ n; for **sorted** insertions, the tree degenerates into a linked list of height n.

An **AVL tree** (Adelson-Velsky and Landis, 1962) stores each node's height and keeps the heights of every node's two subtrees within 1 of each other. After an insertion, at most two **rotations** restore balance, so the height is always O(log n) (at most about 1.44 log₂ n).

```text
right rotation at y (left-left case)          left-right case: rotate left at x, then right at z

        y                x                        z               z              y
       / \              / \                      / \             / \            / \
      x   C    ──►     A   y                    x   D   ──►     y   D   ──►    x   z
     / \                  / \                  / \             / \            / \ / \
    A   B                B   C                A   y           x   C          A  B C  D
                                                 / \         / \
                                                B   C       A   B
```

```java
class Main {
    static final class Node {
        final int key;
        Node left, right;
        int height = 1;

        Node(int key) {
            this.key = key;
        }
    }

    static int h(Node n) { return n == null ? 0 : n.height; }

    static void update(Node n) { n.height = 1 + Math.max(h(n.left), h(n.right)); }

    static Node rotateRight(Node y) {
        Node x = y.left;
        y.left = x.right;
        x.right = y;
        update(y);
        update(x);
        return x;
    }

    static Node rotateLeft(Node x) {
        Node y = x.right;
        x.right = y.left;
        y.left = x;
        update(x);
        update(y);
        return y;
    }

    static Node insertPlain(Node n, int key) {
        if (n == null) return new Node(key);
        if (key < n.key) n.left = insertPlain(n.left, key);
        else if (key > n.key) n.right = insertPlain(n.right, key);
        update(n);
        return n;
    }

    static Node insertAvl(Node n, int key) {
        if (n == null) return new Node(key);
        if (key < n.key) n.left = insertAvl(n.left, key);
        else if (key > n.key) n.right = insertAvl(n.right, key);
        else return n;
        update(n);
        int balance = h(n.left) - h(n.right);
        if (balance > 1) {                                   // left heavy
            if (key > n.left.key) n.left = rotateLeft(n.left);   // left-right case
            return rotateRight(n);
        }
        if (balance < -1) {                                  // right heavy
            if (key < n.right.key) n.right = rotateRight(n.right); // right-left case
            return rotateLeft(n);
        }
        return n;
    }

    static void print(Node n, String indent, StringBuilder out) {
        if (n == null) return;
        print(n.right, indent + "    ", out);
        out.append(indent).append(n.key).append('\n');
        print(n.left, indent + "    ", out);
    }

    public static void main(String[] args) {
        Node plain = null, avl = null;
        for (int k = 1; k <= 1000; k++) {                    // sorted input: the worst case for a plain BST
            if (k <= 900) plain = insertPlain(plain, k);     // (stop early: deep recursion)
            avl = insertAvl(avl, k);
        }
        System.out.println("plain BST height after 900 sorted inserts: " + h(plain));
        System.out.println("AVL height after 1000 sorted inserts: " + h(avl) + " (log2(1000) ≈ 10)");

        Node small = null;
        for (int k : new int[] {10, 20, 30, 40, 50, 25}) {
            small = insertAvl(small, k);
        }
        StringBuilder sb = new StringBuilder();
        print(small, "", sb);
        System.out.println("AVL tree after inserting 10, 20, 30, 40, 50, 25 (rotated 90°, root on the left):\n" + sb);
    }
}
```

`java.util.TreeMap` uses a **red-black tree**, another self-balancing BST with a looser balance rule (fewer rotations on update, height ≤ 2 log₂ n). The module project builds a complete AVL map.

:::quiz multi
Which statements about binary search trees are true?
- [x] An in-order traversal visits keys in sorted order
- [x] Inserting keys in sorted order into an unbalanced BST produces height n
- [ ] An AVL tree may become a linked list for some insertion orders
- [x] A rotation preserves the in-order sequence of keys
- [ ] Balanced trees give O(1) lookups
> Rotations rearrange parent-child links but keep every key between its left and right subtrees, which is why they can fix balance without breaking the BST property.
:::

## 17.7 Tries and union-find

A **trie** (prefix tree) stores strings character by character along paths from the root; all strings with a common prefix share a path. Lookups and prefix queries take O(length of the key), independent of how many strings are stored. Autocomplete, spell checkers and IP routing tables use tries.

**Union-find** (disjoint-set union) maintains a partition of elements into groups, supporting `union(a, b)` and `find(a)` (a representative of a's group). With **path compression** and **union by rank**, both run in nearly O(1) amortised time (the inverse Ackermann function, below 5 for any practical n). It's the heart of Kruskal's minimum spanning tree algorithm and of connectivity questions.

:::exercise A trie with prefix counting
Write `final class Trie` for lowercase words `a`–`z` with `insert(String w)`, `contains(String w)`, `countWithPrefix(String p)` (how many inserted words start with `p`, counting duplicates once each time inserted) and `List<String> wordsWithPrefix(String p)` in alphabetical order. Each node holds an array of 26 children, a count of words passing through it and a count of words ending at it.

```java starter
import java.util.List;

final class Trie {
    void insert(String w) {
    }

    boolean contains(String w) {
        return false;
    }

    int countWithPrefix(String p) {
        return 0;
    }

    List<String> wordsWithPrefix(String p) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;

final class Trie {
    private static final class Node {
        final Node[] next = new Node[26];
        int pass, end;
    }

    private final Node root = new Node();

    void insert(String w) {
        Node n = root;
        n.pass++;
        for (char c : w.toCharArray()) {
            int i = c - 'a';
            if (n.next[i] == null) {
                n.next[i] = new Node();
            }
            n = n.next[i];
            n.pass++;
        }
        n.end++;
    }

    private Node walk(String p) {
        Node n = root;
        for (int k = 0; k < p.length() && n != null; k++) {
            n = n.next[p.charAt(k) - 'a'];
        }
        return n;
    }

    boolean contains(String w) {
        Node n = walk(w);
        return n != null && n.end > 0;
    }

    int countWithPrefix(String p) {
        Node n = walk(p);
        return n == null ? 0 : n.pass;
    }

    List<String> wordsWithPrefix(String p) {
        List<String> out = new ArrayList<>();
        Node n = walk(p);
        if (n != null) {
            collect(n, new StringBuilder(p), out);
        }
        return out;
    }

    private void collect(Node n, StringBuilder prefix, List<String> out) {
        if (n.end > 0) {
            out.add(prefix.toString());
        }
        for (int i = 0; i < 26; i++) {
            if (n.next[i] != null) {
                prefix.append((char) ('a' + i));
                collect(n.next[i], prefix, out);
                prefix.setLength(prefix.length() - 1);
            }
        }
    }
}
```

```java tests
import java.util.List;

class Main {
    static Trie sample() {
        Trie t = new Trie();
        for (String w : List.of("car", "card", "care", "cart", "cat", "dog", "do", "car")) t.insert(w);
        return t;
    }

    public static void main(String[] args) {
        Check.ok("contains", () -> sample().contains("card") && sample().contains("do") && !sample().contains("ca"));
        Check.eq("countWithPrefix car", () -> sample().countWithPrefix("car"), 5);
        Check.eq("countWithPrefix c", () -> sample().countWithPrefix("c"), 6);
        Check.eq("countWithPrefix empty", () -> sample().countWithPrefix(""), 8);
        Check.eq("countWithPrefix missing", () -> sample().countWithPrefix("x"), 0);
        Check.eq("wordsWithPrefix car", () -> sample().wordsWithPrefix("car"), List.of("car", "card", "care", "cart"));
        Check.eq("wordsWithPrefix d", () -> sample().wordsWithPrefix("d"), List.of("do", "dog"));
        Check.done();
    }
}
```

**Line by line.** Every node on a word's path increments `pass`, so `pass` at the node for a prefix is the number of inserted words with that prefix (the root's `pass` counts all words, which answers the empty prefix). `end` counts words ending exactly there, distinguishing `"car"` from the prefix of `"card"`. `walk` follows a prefix and returns `null` as soon as a letter is missing. `collect` performs a depth-first traversal in child order a–z, which yields words alphabetically; it reuses one `StringBuilder`, appending a letter before descending and removing it after (backtracking).
:::

:::exercise Union-find and connected components
Write `final class UnionFind` over elements `0..n-1` with `find(int x)` (with path compression), `union(int a, int b)` (union by rank, returning `false` if already joined), `connected(a, b)` and `components()` (the current number of groups). Then write `static int islands(char[][] grid)` counting groups of `'#'` cells connected horizontally or vertically, using `UnionFind`.

```java starter
final class UnionFind {
    UnionFind(int n) {
    }

    int find(int x) {
        return x;
    }

    boolean union(int a, int b) {
        return false;
    }

    boolean connected(int a, int b) {
        return false;
    }

    int components() {
        return 0;
    }

    static int islands(char[][] grid) {
        return 0;
    }
}
```

```java solution
final class UnionFind {
    private final int[] parent, rank;
    private int count;

    UnionFind(int n) {
        parent = new int[n];
        rank = new int[n];
        count = n;
        for (int i = 0; i < n; i++) {
            parent[i] = i;
        }
    }

    int find(int x) {
        while (parent[x] != x) {
            parent[x] = parent[parent[x]];          // path halving: point to the grandparent
            x = parent[x];
        }
        return x;
    }

    boolean union(int a, int b) {
        int ra = find(a), rb = find(b);
        if (ra == rb) {
            return false;
        }
        if (rank[ra] < rank[rb]) {
            int t = ra;
            ra = rb;
            rb = t;
        }
        parent[rb] = ra;                            // attach the shorter tree under the taller
        if (rank[ra] == rank[rb]) {
            rank[ra]++;
        }
        count--;
        return true;
    }

    boolean connected(int a, int b) {
        return find(a) == find(b);
    }

    int components() {
        return count;
    }

    static int islands(char[][] grid) {
        int rows = grid.length, cols = rows == 0 ? 0 : grid[0].length, land = 0;
        UnionFind uf = new UnionFind(rows * cols);
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (grid[r][c] != '#') {
                    continue;
                }
                land++;
                if (r + 1 < rows && grid[r + 1][c] == '#' && uf.union(r * cols + c, (r + 1) * cols + c)) land--;
                if (c + 1 < cols && grid[r][c + 1] == '#' && uf.union(r * cols + c, r * cols + c + 1)) land--;
            }
        }
        return land;
    }
}
```

```java tests
class Main {
    static char[][] g(String... rows) {
        char[][] out = new char[rows.length][];
        for (int i = 0; i < rows.length; i++) out[i] = rows[i].toCharArray();
        return out;
    }

    public static void main(String[] args) {
        Check.ok("union and connected", () -> { UnionFind u = new UnionFind(5); u.union(0, 1); u.union(3, 4); return u.connected(0, 1) && !u.connected(1, 3) && u.components() == 3; });
        Check.ok("union twice returns false", () -> { UnionFind u = new UnionFind(3); return u.union(0, 2) && !u.union(2, 0); });
        Check.ok("long chain stays fast", () -> { UnionFind u = new UnionFind(1_000_000); for (int i = 1; i < 1_000_000; i++) u.union(i - 1, i); return u.components() == 1 && u.connected(0, 999_999); });
        Check.eq("islands", () -> UnionFind.islands(g("##..#", "#...#", "..#..", ".....", "#.###")), 5);
        Check.eq("one big island", () -> UnionFind.islands(g("###", "#.#", "###")), 1);
        Check.eq("no land", () -> UnionFind.islands(g("...", "...")), 0);
        Check.done();
    }
}
```

**Line by line.** Each group is a tree in the `parent` array; a root is its own parent and represents the group. `find` uses **path halving**, a one-pass form of path compression that makes every node on the path skip to its grandparent, flattening the tree as a side effect of each query. **Union by rank** attaches the shallower tree under the deeper one, so trees stay shallow; together, the two tricks make a million unions on a chain essentially instant. In `islands`, every land cell starts as its own island; each successful union between neighbouring land cells merges two islands into one, so the count goes down by one.
:::

## 17.8 What structures cost in memory

On a 64-bit JVM with compressed references (the default for heaps under 32 GB), every object has a **12-byte header** and sizes are rounded up to a multiple of 8 bytes. That makes small objects expensive:

| Data | Approximate memory for 1 million `int` values |
|---|---|
| `int[]` | 4 MB (4 bytes each) |
| `ArrayList<Integer>` | 4 MB of references + 16 MB of `Integer` objects ≈ 20 MB |
| `LinkedList<Integer>` | 24 MB of nodes + 16 MB of `Integer`s ≈ 40 MB |
| `HashSet<Integer>` | ≈ 50–60 MB (entry nodes, table, boxes) |

Arrays of primitives are also **contiguous**, so iterating them streams through the CPU cache, while lists of objects jump around memory. For large numeric data, prefer primitive arrays, `BitSet` for sets of small integers (1 bit per possible value), or specialised libraries (fastutil, Eclipse Collections) with primitive collections. Project Valhalla's **value classes** aim to give objects array-like layouts in a future Java.

:::quiz single
Why is iterating over an `int[]` of a million elements typically several times faster than iterating over an `ArrayList<Integer>` of the same values?
- [ ] `ArrayList` checks bounds and arrays don't
- [x] The `int[]` holds the values contiguously, while the list holds references to separately allocated `Integer` objects that must be dereferenced and are spread through memory
- [ ] Generics are slower at run time
- [ ] The JIT can't compile loops over lists
> Both check bounds (often eliminated by the JIT). The difference is memory layout and indirection: cache misses dominate.
:::

## Challenge questions

**1.** Why does `java.util.HashMap` use separate chaining while many high-performance hash maps (in C++, Rust, Go) use open addressing?

:::answer Answer
Open addressing keeps entries in flat arrays, so probes walk adjacent memory and hit the cache, and it avoids allocating a node per entry; that is ideal when keys and values can be stored inline (primitives or structs). In Java, keys and values are references to objects anyway, and `HashMap` must tolerate poor `hashCode` implementations from arbitrary user classes: chaining degrades gracefully (and, since Java 8, buckets become balanced trees), while open addressing with clustering can collapse badly. Chaining also makes deletion simple (no tombstones) and allows higher load factors.
:::

**2.** An AVL tree and a red-black tree both guarantee O(log n) operations. Why might a library prefer one over the other?

:::answer Answer
AVL trees are more strictly balanced (height ≤ ~1.44 log₂ n versus ≤ 2 log₂ n), so lookups touch slightly fewer nodes: good for read-heavy workloads. Red-black trees need fewer rotations on insertion and deletion (at most two or three, versus possibly O(log n) rotations for AVL deletes), so they are cheaper for write-heavy workloads, and their colour bit fits in spare bits. Java's `TreeMap`, C++'s `std::map` and the Linux kernel use red-black trees; databases often use B-trees instead, because each node holding many keys matches disk pages and cache lines.
:::

**3.** `ArrayDeque` refuses `null` elements. Why is that a sensible design?

:::answer Answer
`poll()` and `peek()` return `null` to mean "the deque is empty". If `null` could also be an element, callers couldn't tell an empty deque from one whose head is `null`. Internally, `ArrayDeque` also uses `null` slots to recognise unused positions in its circular array. Rejecting `null` keeps both the API and the implementation unambiguous (the `Queue` interface documentation recommends this for all implementations).
:::

## Module project: an AVL-tree sorted map

**Goal.** Implement `AvlMap<K extends Comparable<? super K>, V>`, a generic sorted map with:

- `put`, `get`, `containsKey`, `remove` (with rebalancing after deletion as well), `size`, `height`;
- `firstKey`, `lastKey`, `floorKey(k)` (greatest key ≤ k) and `ceilingKey(k)`;
- an **iterator** over entries in key order that uses an explicit stack (O(h) memory);
- `range(lo, hi)`: the entries with `lo ≤ key < hi`, visiting only the relevant subtrees;
- a self-check `isValid()` verifying the BST ordering, the stored heights and the AVL balance at every node.

Test it against `java.util.TreeMap` with thousands of random operations, and compare timings.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Random;
import java.util.TreeMap;

final class AvlMap<K extends Comparable<? super K>, V> implements Iterable<Map.Entry<K, V>> {
    private static final class Node<K, V> {
        final K key;
        V value;
        Node<K, V> left, right;
        int height = 1;

        Node(K key, V value) {
            this.key = key;
            this.value = value;
        }
    }

    private Node<K, V> root;
    private int size;

    private static int h(Node<?, ?> n) { return n == null ? 0 : n.height; }

    private static void update(Node<?, ?> n) { n.height = 1 + Math.max(h(n.left), h(n.right)); }

    private static <K, V> Node<K, V> rotateRight(Node<K, V> y) {
        Node<K, V> x = y.left;
        y.left = x.right;
        x.right = y;
        update(y);
        update(x);
        return x;
    }

    private static <K, V> Node<K, V> rotateLeft(Node<K, V> x) {
        Node<K, V> y = x.right;
        x.right = y.left;
        y.left = x;
        update(x);
        update(y);
        return y;
    }

    private static <K, V> Node<K, V> rebalance(Node<K, V> n) {
        update(n);
        int b = h(n.left) - h(n.right);
        if (b > 1) {
            if (h(n.left.left) < h(n.left.right)) n.left = rotateLeft(n.left);
            return rotateRight(n);
        }
        if (b < -1) {
            if (h(n.right.right) < h(n.right.left)) n.right = rotateRight(n.right);
            return rotateLeft(n);
        }
        return n;
    }

    void put(K key, V value) {
        root = put(root, java.util.Objects.requireNonNull(key), value);
    }

    private Node<K, V> put(Node<K, V> n, K key, V value) {
        if (n == null) {
            size++;
            return new Node<>(key, value);
        }
        int c = key.compareTo(n.key);
        if (c < 0) n.left = put(n.left, key, value);
        else if (c > 0) n.right = put(n.right, key, value);
        else {
            n.value = value;
            return n;
        }
        return rebalance(n);
    }

    V get(K key) {
        Node<K, V> n = root;
        while (n != null) {
            int c = key.compareTo(n.key);
            if (c == 0) return n.value;
            n = c < 0 ? n.left : n.right;
        }
        return null;
    }

    boolean containsKey(K key) {
        Node<K, V> n = root;
        while (n != null) {
            int c = key.compareTo(n.key);
            if (c == 0) return true;
            n = c < 0 ? n.left : n.right;
        }
        return false;
    }

    void remove(K key) {
        root = remove(root, key);
    }

    private Node<K, V> remove(Node<K, V> n, K key) {
        if (n == null) return null;
        int c = key.compareTo(n.key);
        if (c < 0) n.left = remove(n.left, key);
        else if (c > 0) n.right = remove(n.right, key);
        else {
            size--;
            if (n.left == null) return n.right;
            if (n.right == null) return n.left;
            Node<K, V> succ = n.right;                       // smallest key in the right subtree
            while (succ.left != null) succ = succ.left;
            Node<K, V> repl = new Node<>(succ.key, succ.value);
            size++;                                          // the recursive removal below decrements again
            repl.right = remove(n.right, succ.key);
            repl.left = n.left;
            n = repl;
        }
        return rebalance(n);
    }

    int size() { return size; }

    int height() { return h(root); }

    K firstKey() {
        if (root == null) throw new NoSuchElementException();
        Node<K, V> n = root;
        while (n.left != null) n = n.left;
        return n.key;
    }

    K lastKey() {
        if (root == null) throw new NoSuchElementException();
        Node<K, V> n = root;
        while (n.right != null) n = n.right;
        return n.key;
    }

    K floorKey(K k) {
        K best = null;
        for (Node<K, V> n = root; n != null; ) {
            int c = k.compareTo(n.key);
            if (c == 0) return n.key;
            if (c < 0) n = n.left;
            else { best = n.key; n = n.right; }
        }
        return best;
    }

    K ceilingKey(K k) {
        K best = null;
        for (Node<K, V> n = root; n != null; ) {
            int c = k.compareTo(n.key);
            if (c == 0) return n.key;
            if (c > 0) n = n.right;
            else { best = n.key; n = n.left; }
        }
        return best;
    }

    List<Map.Entry<K, V>> range(K lo, K hi) {
        List<Map.Entry<K, V>> out = new ArrayList<>();
        range(root, lo, hi, out);
        return out;
    }

    private void range(Node<K, V> n, K lo, K hi, List<Map.Entry<K, V>> out) {
        if (n == null) return;
        boolean geLo = n.key.compareTo(lo) >= 0, ltHi = n.key.compareTo(hi) < 0;
        if (geLo) range(n.left, lo, hi, out);                // left subtree may hold keys ≥ lo
        if (geLo && ltHi) out.add(Map.entry(n.key, n.value));
        if (ltHi) range(n.right, lo, hi, out);               // right subtree may hold keys < hi
    }

    @Override
    public Iterator<Map.Entry<K, V>> iterator() {
        return new Iterator<>() {
            private final Deque<Node<K, V>> stack = new ArrayDeque<>();

            {
                pushLeft(root);
            }

            private void pushLeft(Node<K, V> n) {
                for (; n != null; n = n.left) stack.push(n);
            }

            public boolean hasNext() { return !stack.isEmpty(); }

            public Map.Entry<K, V> next() {
                if (stack.isEmpty()) throw new NoSuchElementException();
                Node<K, V> n = stack.pop();
                pushLeft(n.right);
                return Map.entry(n.key, n.value);
            }
        };
    }

    boolean isValid() {
        return check(root, null, null) >= 0;
    }

    private int check(Node<K, V> n, K min, K max) {          // returns height, or -1 if invalid
        if (n == null) return 0;
        if ((min != null && n.key.compareTo(min) <= 0) || (max != null && n.key.compareTo(max) >= 0)) return -1;
        int l = check(n.left, min, n.key), r = check(n.right, n.key, max);
        if (l < 0 || r < 0 || Math.abs(l - r) > 1 || n.height != 1 + Math.max(l, r)) return -1;
        return n.height;
    }
}

class Main {
    public static void main(String[] args) {
        AvlMap<String, Integer> words = new AvlMap<>();
        for (String w : "the quick brown fox jumps over the lazy dog and the cat".split(" ")) {
            Integer old = words.get(w);
            words.put(w, old == null ? 1 : old + 1);
        }
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<String, Integer> e : words) sb.append(e.getKey()).append('=').append(e.getValue()).append(' ');
        System.out.println(sb.toString().strip());
        System.out.println("first " + words.firstKey() + ", last " + words.lastKey() + ", floor(m) " + words.floorKey("m")
                + ", ceiling(m) " + words.ceilingKey("m") + ", range [c, l): " + words.range("c", "l"));

        Random rnd = new Random(2026);
        AvlMap<Integer, Integer> avl = new AvlMap<>();
        TreeMap<Integer, Integer> ref = new TreeMap<>();
        for (int op = 0; op < 200_000; op++) {
            int k = rnd.nextInt(20_000);
            switch (rnd.nextInt(3)) {
                case 0, 1 -> { avl.put(k, op); ref.put(k, op); }
                default -> { avl.remove(k); ref.remove(k); }
            }
        }
        boolean same = avl.size() == ref.size();
        Iterator<Map.Entry<Integer, Integer>> a = avl.iterator();
        for (Map.Entry<Integer, Integer> e : ref.entrySet()) {
            Map.Entry<Integer, Integer> x = a.next();
            same &= x.getKey().equals(e.getKey()) && x.getValue().equals(e.getValue());
        }
        for (int q = 0; q < 1000; q++) {
            int k = rnd.nextInt(21_000);
            same &= java.util.Objects.equals(avl.floorKey(k), ref.floorKey(k)) && java.util.Objects.equals(avl.ceilingKey(k), ref.ceilingKey(k));
        }
        System.out.printf("after 200 000 random operations: size %d, height %d (log2 n ≈ %.1f), valid %b, agrees with TreeMap %b%n",
                avl.size(), avl.height(), Math.log(avl.size()) / Math.log(2), avl.isValid(), same);

        for (int round = 0; round < 3; round++) {
            long t0 = System.nanoTime();
            AvlMap<Integer, Integer> m1 = new AvlMap<>();
            for (int i = 0; i < 500_000; i++) m1.put(i * 7919 % 1_000_003, i);
            long t1 = System.nanoTime();
            TreeMap<Integer, Integer> m2 = new TreeMap<>();
            for (int i = 0; i < 500_000; i++) m2.put(i * 7919 % 1_000_003, i);
            long t2 = System.nanoTime();
            System.out.printf("round %d: 500 000 inserts: AvlMap %d ms, TreeMap %d ms%n", round + 1, (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000);
        }
    }
}
```

**Insertion** recurses down to the right position, then on the way back up each ancestor recomputes its height and, if its subtrees differ in height by more than one, rotates. `rebalance` handles all four cases: it chooses a double rotation when the heavy child leans the "inside" way (left-right or right-left), detected by comparing the child's subtree heights. That formulation works for deletion too, where the key that caused the imbalance isn't available.

**Deletion** of a node with two children replaces it by its **in-order successor** (the smallest key of the right subtree) and removes the successor from the right subtree. Because `key` is `final`, the solution builds a replacement node instead of overwriting the key; the `size++` compensates for the second decrement during the recursive removal. Every node on the path back to the root is rebalanced.

**Ordered queries.** `floorKey` walks down from the root, remembering the last key smaller than the target each time it goes right; `ceilingKey` is the mirror image. Both are O(log n). `range` prunes: it descends left only if the current key is ≥ `lo` (smaller keys can't qualify) and right only if it is < `hi`, so it touches O(log n + k) nodes for k results.

**The iterator** simulates in-order recursion with an explicit stack: it pushes the leftmost path; each `next` pops a node and pushes the leftmost path of its right subtree. Memory is O(height), and each node is pushed and popped exactly once, so a full iteration is O(n).

**Testing against a reference.** 200 000 random puts and removes are applied to both `AvlMap` and `TreeMap`, then their contents are compared entry by entry along with random floor and ceiling queries; `isValid` independently checks ordering, stored heights and the balance condition at every node. This is property-based testing (Module 16) with `TreeMap` as the oracle. The timing comparison runs three rounds so the JIT can warm up (Module 22); a straightforward AVL tree lands within a few times the JDK's heavily tuned red-black tree, with the first round often distorted by warm-up.

**Extensions.** Implement `java.util.NavigableMap` by extending `AbstractMap`; add order statistics (store subtree sizes to answer "the k-th smallest key" and "how many keys < x" in O(log n)); make `remove` iterative; compare with a skip list or a B-tree.
:::
