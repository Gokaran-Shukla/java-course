---
title: "Concurrency I: Threads, Locks and the Memory Model"
part: Part V · The JVM, Performance and Concurrency
focus: ★★★ Core
time: 11 h
summary: Why concurrency is hard; creating, starting, joining and interrupting threads; race conditions and lost updates, with an interactive scheduler; atomicity, visibility and ordering; synchronized blocks and methods, monitors and reentrancy; the Java Memory Model and the happens-before relation; volatile and safe publication; immutability and thread confinement as the easiest thread safety; atomic variables, compare-and-set, LongAdder; ReentrantLock, tryLock, conditions, ReadWriteLock and StampedLock; deadlock, livelock and starvation, with lock ordering and timeouts; wait/notify and why to prefer higher-level tools; false sharing. Project: a concurrent bank with thousands of simultaneous transfers, deadlock-free locking, invariant checking under stress, and a comparison of locking strategies.
---

A **thread** is an independent path of execution within a program, with its own stack but sharing the heap with every other thread. Threads let a program use several CPU cores and keep working while it waits for slow operations. They also introduce the hardest class of bugs in programming: results that depend on timing, that appear once in a million runs, and that vanish when you add a print statement. This module covers the low-level foundations: threads, shared memory, locks and the **Java Memory Model**, which defines what one thread is guaranteed to see of another's writes. Module 24 builds on them with the high-level tools you'll use day to day.

## 23.1 Threads

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) throws InterruptedException {
        Runnable task = () -> {
            String name = Thread.currentThread().getName();
            long sum = 0;
            for (int i = 0; i < 1_000_000; i++) {
                sum += i;
            }
            System.out.println(name + " finished, sum = " + sum);
        };

        List<Thread> threads = new ArrayList<>();
        for (int i = 1; i <= 3; i++) {
            Thread t = new Thread(task, "worker-" + i);
            threads.add(t);
            t.start();                                    // start() runs task on a new thread; run() would not
        }
        for (Thread t : threads) {
            t.join();                                     // wait for it to finish
        }
        System.out.println("all workers done; main is " + Thread.currentThread().getName());

        Thread sleeper = Thread.ofPlatform().name("sleeper").start(() -> {
            try {
                Thread.sleep(10_000);
                System.out.println("woke up normally");
            } catch (InterruptedException e) {
                System.out.println("interrupted while sleeping: cleaning up and exiting");
            }
        });
        Thread.sleep(100);
        sleeper.interrupt();                              // a polite request to stop
        sleeper.join();
        System.out.println("sleeper state: " + sleeper.getState());

        Thread virtual = Thread.ofVirtual().start(() -> System.out.println("hello from a virtual thread: " + Thread.currentThread().isVirtual()));
        virtual.join();
    }
}
```

- `start()` creates a new thread that runs the `Runnable`; calling `run()` directly just runs it on the current thread.
- `join()` waits for a thread to finish. The JVM exits when all **non-daemon** threads have ended.
- The order in which the three workers finish is **not deterministic**: the OS scheduler decides. Run the example twice to see.
- **Interruption** is Java's cooperative cancellation: `interrupt()` sets a flag; blocking methods (`sleep`, `wait`, `join`, most blocking queue operations) respond by throwing `InterruptedException`. Code must check the flag (`Thread.currentThread().isInterrupted()`) or handle the exception, and should either stop or restore the flag with `Thread.currentThread().interrupt()`, never silently swallow it.
- **Virtual threads** (Java 21) are cheap threads managed by the JVM rather than the OS; Module 24 covers them.

:::quiz single
What is the difference between `t.start()` and `t.run()`?
- [ ] None
- [x] `start()` runs the task on a new thread; `run()` executes it on the calling thread like an ordinary method call
- [ ] `run()` is faster because it skips the scheduler
- [ ] `start()` waits for the task to finish
> Calling `run()` is a common bug: everything "works" but nothing runs concurrently.
:::

## 23.2 Race conditions

When threads share **mutable** state and at least one writes it, the result can depend on how their steps interleave: a **race condition**. The classic example is incrementing a shared counter. Be the scheduler and find a schedule that loses an update:

:::widget interleave
:::

```java
class Main {
    static volatile int unsafeCount = 0;          // volatile: visible, but ++ is still not atomic
    static int safeCount = 0;
    static final Object LOCK = new Object();

    public static void main(String[] args) throws InterruptedException {
        Runnable unsafe = () -> {
            for (int i = 0; i < 5_000_000; i++) {
                unsafeCount++;                            // read, add, write: not atomic
            }
        };
        Runnable safe = () -> {
            for (int i = 0; i < 5_000_000; i++) {
                synchronized (LOCK) {
                    safeCount++;
                }
            }
        };
        Thread a = new Thread(unsafe), b = new Thread(unsafe);
        a.start(); b.start(); a.join(); b.join();
        Thread c = new Thread(safe), d = new Thread(safe);
        c.start(); d.start(); c.join(); d.join();
        System.out.println("unsynchronized: " + unsafeCount + " (expected 10000000)");
        System.out.println("synchronized:   " + safeCount);
    }
}
```

The unsynchronized count is usually well below ten million, and different on every run. The field is even `volatile`, which guarantees that every read sees the latest write (section 23.4), and the updates are *still* lost: two threads can read the same value before either writes. (Without `volatile`, the JIT may keep the counter in a register for the whole loop and write it back once, which hides the race in this demo without fixing it.) Races also hide in **check-then-act** sequences (`if (!map.containsKey(k)) map.put(k, v)`: another thread can put between the check and the act) and **read-modify-write** sequences (`count++`, `balance = balance - amount`).

Three distinct properties are at stake:

1. **Atomicity**: a compound action happens as one indivisible step.
2. **Visibility**: a write by one thread becomes visible to others. Without synchronisation, a thread may keep a value in a register or cache **forever**.
3. **Ordering**: the compiler and the CPU may reorder independent operations; another thread may observe them in a different order than the source code suggests.

## 23.3 synchronized

Every Java object has an intrinsic lock (a **monitor**). A `synchronized` block acquires the lock of the given object on entry and releases it on exit, even if an exception is thrown. Only one thread can hold a given lock at a time; others **block** until it's released.

```java
final class Account {
    private long balance;                       // guarded by "this"

    synchronized void deposit(long amount) {    // synchronized method = synchronized (this) { … }
        balance += amount;
    }

    synchronized boolean withdraw(long amount) {
        if (balance < amount) {                 // check-then-act, safe because the whole method holds the lock
            return false;
        }
        balance -= amount;
        return true;
    }

    synchronized long balance() {               // reads need the lock too, for visibility
        return balance;
    }

    synchronized void addInterest(double rate) {
        deposit(Math.round(balance * rate));    // reentrant: the thread already holds the lock
    }
}

class Main {
    public static void main(String[] args) throws InterruptedException {
        Account acct = new Account();
        acct.deposit(1_000);
        Thread[] ts = new Thread[8];
        int[] successes = new int[8];
        for (int i = 0; i < ts.length; i++) {
            final int id = i;
            ts[i] = new Thread(() -> {
                for (int k = 0; k < 100; k++) {
                    if (acct.withdraw(1)) successes[id]++;
                    acct.deposit(0);
                }
            });
            ts[i].start();
        }
        for (Thread t : ts) t.join();
        int total = 0;
        for (int s : successes) total += s;
        acct.addInterest(0.1);
        System.out.println("withdrawals " + total + ", balance " + acct.balance() + " (1000 - " + total + " + 10% interest)");
    }
}
```

- **Every** access to shared mutable state, reads included, must hold the **same** lock. Document which lock guards which field.
- Intrinsic locks are **reentrant**: a thread that holds a lock can acquire it again (so `addInterest` can call `deposit`).
- Keep critical sections short; never call unknown code (listeners, callbacks) while holding a lock, which invites deadlock.
- Lock on a private final object, not on `this` of a public class or on a `String` literal (other code could lock the same object).

:::quiz multi
Which statements are true?
- [x] Two `synchronized` methods of the same object can't run at the same time in different threads
- [ ] A `synchronized` method blocks all other methods of the object, including unsynchronized ones
- [x] Reading a shared field without synchronisation may see a stale value forever
- [x] A thread holding a lock can re-enter another block synchronized on the same lock
- [ ] `synchronized` on a `static` method locks the instance
> A static synchronized method locks the `Class` object. Unsynchronized methods ignore the lock entirely.
:::

:::exercise A thread-safe statistics accumulator
Write `final class SafeStats` that many threads can update concurrently: `void add(double x)`, `long count()`, `double mean()` (`NaN` when empty) and `double max()` (`-Infinity` when empty), plus `Snapshot snapshot()` returning a `record Snapshot(long count, double mean, double max)` whose three values are **consistent with each other** (taken at one moment). Use `synchronized`.

```java starter
record Snapshot(long count, double mean, double max) {}

final class SafeStats {
    void add(double x) {
    }

    long count() {
        return 0;
    }

    double mean() {
        return 0;
    }

    double max() {
        return 0;
    }

    Snapshot snapshot() {
        return null;
    }
}
```

```java solution
record Snapshot(long count, double mean, double max) {}

final class SafeStats {
    private final Object lock = new Object();
    private long count;
    private double sum;
    private double max = Double.NEGATIVE_INFINITY;

    void add(double x) {
        synchronized (lock) {
            count++;
            sum += x;
            if (x > max) {
                max = x;
            }
        }
    }

    long count() {
        synchronized (lock) {
            return count;
        }
    }

    double mean() {
        synchronized (lock) {
            return count == 0 ? Double.NaN : sum / count;
        }
    }

    double max() {
        synchronized (lock) {
            return max;
        }
    }

    Snapshot snapshot() {
        synchronized (lock) {
            return new Snapshot(count, count == 0 ? Double.NaN : sum / count, max);
        }
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.ok("empty", () -> { SafeStats s = new SafeStats(); return s.count() == 0 && Double.isNaN(s.mean()) && s.max() == Double.NEGATIVE_INFINITY; });
        Check.eq("single thread", () -> { SafeStats s = new SafeStats(); s.add(2); s.add(4); s.add(9); return s.snapshot(); }, new Snapshot(3, 5.0, 9.0));
        Check.ok("8 threads × 100 000 adds lose nothing", () -> {
            SafeStats s = new SafeStats();
            List<Thread> ts = new ArrayList<>();
            for (int t = 0; t < 8; t++) { final int id = t; ts.add(new Thread(() -> { for (int i = 0; i < 100_000; i++) s.add(id); })); }
            ts.forEach(Thread::start);
            for (Thread t : ts) { try { t.join(); } catch (InterruptedException e) { return false; } }
            Snapshot snap = s.snapshot();
            return snap.count() == 800_000 && Math.abs(snap.mean() - 3.5) < 1e-9 && snap.max() == 7;
        });
        Check.done();
    }
}
```

**Line by line.** The three fields together form one piece of state with an invariant (mean = sum / count), so every method touches them under the **same** lock, readers included: without the lock, a reader could see the new `count` with the old `sum`. `snapshot()` reads all three in one critical section, so the record is consistent; calling `count()`, `mean()` and `max()` one after another could interleave with `add`s from other threads. The lock is a private object, so no outside code can hold it and interfere.
:::

## 23.4 The Java Memory Model

The **Java Memory Model** (JMM, JSR 133, Java 5) specifies when a write by one thread is guaranteed to be visible to a read by another. The key concept is **happens-before**: if action X happens-before action Y, then X's effects are visible to Y. Within one thread, each action happens-before the next one in program order. Across threads, happens-before is established by:

| Rule | Writes before… | are visible after… |
|---|---|---|
| monitor lock | releasing a lock (end of `synchronized`) | a later acquisition of the same lock |
| volatile | writing a `volatile` field | a later read of that field |
| thread start | `t.start()` | anything in `t` |
| thread join | everything in `t` | `t.join()` returning |
| final fields | the end of a constructor (for `final` fields) | any thread that sees the object reference (if `this` didn't escape) |
| concurrent library | e.g. putting into a `ConcurrentHashMap` or `BlockingQueue` | the corresponding get/take |

Happens-before is **transitive**. Without such an edge, there is a **data race**, and the program may see surprising values: stale values, writes in a different order than issued, even a partly constructed object.

```java
class Main {
    static boolean stopFlag = false;             // NOT volatile
    static volatile boolean volatileFlag = false;

    public static void main(String[] args) throws InterruptedException {
        Thread spinner = new Thread(() -> {
            long spins = 0;
            while (!volatileFlag) {               // reads the volatile field each time
                spins++;
            }
            System.out.println("spinner saw the volatile flag after " + (spins > 0 ? "many" : "no") + " spins");
        });
        spinner.start();
        Thread.sleep(200);
        volatileFlag = true;                      // visible to the spinner
        spinner.join(2000);
        System.out.println("spinner finished: " + !spinner.isAlive());

        Thread stuck = new Thread(() -> {
            while (!stopFlag) {                   // the JIT may hoist this read out of the loop: an infinite loop
                Thread.onSpinWait();
            }
        });
        stuck.setDaemon(true);                    // so the JVM can exit even if it never stops
        stuck.start();
        Thread.sleep(200);
        stopFlag = true;
        stuck.join(1000);
        System.out.println("non-volatile spinner " + (stuck.isAlive() ? "is STILL RUNNING (never saw the write)" : "happened to see the write this time"));
    }
}
```

Whether the non-volatile loop ever stops depends on the JIT: once compiled, the read of `stopFlag` may be hoisted out of the loop because nothing in the loop could change it **in this thread**. That's legal under the JMM. A race that "works on my machine" is still a bug.

**`volatile`** guarantees visibility and ordering for a single variable (a volatile write happens-before every later read of it), but **not atomicity** of compound actions: `volatileCount++` is still a race. Use it for flags, and for **safe publication** of an immutable object: once a reference is written to a volatile field, a reader that sees the reference also sees the fully constructed object.

:::quiz single
A `volatile int counter` is incremented by two threads with `counter++`. Is the final count correct?
- [ ] Yes: volatile makes it thread-safe
- [x] No: volatile guarantees visibility, but `++` is still a non-atomic read-modify-write
- [ ] Yes, but only on x86
- [ ] It doesn't compile
> Use `AtomicInteger.incrementAndGet()`, a lock, or `LongAdder`.
:::

## 23.5 Immutability, confinement and atomics

The easiest thread-safe state is state that isn't shared or isn't mutable:

- **Immutable objects** (records with immutable components, `String`, `List.of`) can be shared freely: there is nothing to race on. `final` fields also get the JMM's initialisation-safety guarantee.
- **Thread confinement**: data touched by only one thread needs no locking: local variables, objects created and used within a task, `ThreadLocal` values.

When you do need a shared mutable variable, **atomic classes** (`java.util.concurrent.atomic`) offer lock-free operations built on the CPU's **compare-and-set** (CAS) instruction: "if the value is still X, set it to Y, atomically; tell me whether it worked".

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;

class Main {
    record Range(int lo, int hi) {}

    public static void main(String[] args) throws InterruptedException {
        AtomicInteger atomic = new AtomicInteger();
        LongAdder adder = new LongAdder();
        AtomicReference<Range> range = new AtomicReference<>(new Range(0, 0));

        Runnable task = () -> {
            for (int i = 0; i < 500_000; i++) {
                atomic.incrementAndGet();
                adder.increment();
            }
            for (int i = 0; i < 1000; i++) {
                int v = (int) (Math.random() * 10_000) - 5_000;
                range.updateAndGet(r -> new Range(Math.min(r.lo(), v), Math.max(r.hi(), v)));   // CAS loop inside
            }
        };
        Thread[] ts = new Thread[4];
        for (int i = 0; i < 4; i++) (ts[i] = new Thread(task)).start();
        for (Thread t : ts) t.join();
        System.out.println("AtomicInteger " + atomic.get() + ", LongAdder " + adder.sum() + ", range " + range.get());

        AtomicInteger x = new AtomicInteger(5);
        System.out.println(x.compareAndSet(5, 8) + " " + x.get() + " " + x.compareAndSet(5, 9) + " " + x.get()
                + " " + x.getAndAdd(2) + " " + x.accumulateAndGet(3, Math::max));
    }
}
```

- `incrementAndGet`, `addAndGet`, `updateAndGet(f)` and `accumulateAndGet` retry CAS in a loop until it succeeds. The function passed to `updateAndGet` may run several times, so it must be side-effect-free.
- **`LongAdder`** spreads updates over several cells to avoid contention, and sums them when read: much faster than `AtomicLong` for counters that many threads update and rarely read.
- `AtomicReference` with immutable values (the `Range` record) gives lock-free updates of several fields at once.

:::exercise A lock-free stack
Write `final class LockFreeStack<E>` (Treiber's stack) with `push(E e)`, `pop()` (returning `null` when empty) and `size()`, using an `AtomicReference<Node<E>>` for the top and a CAS loop in `push` and `pop`; nodes are immutable (`record Node<E>(E value, Node<E> next)`). Keep the size in an `AtomicInteger`. The tests push and pop from several threads at once and check nothing is lost or duplicated.

```java starter
final class LockFreeStack<E> {
    void push(E e) {
    }

    E pop() {
        return null;
    }

    int size() {
        return 0;
    }
}
```

```java solution
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

final class LockFreeStack<E> {
    private record Node<E>(E value, Node<E> next) {}

    private final AtomicReference<Node<E>> top = new AtomicReference<>();
    private final AtomicInteger size = new AtomicInteger();

    void push(E e) {
        while (true) {
            Node<E> old = top.get();
            Node<E> n = new Node<>(e, old);
            if (top.compareAndSet(old, n)) {
                size.incrementAndGet();
                return;
            }
        }
    }

    E pop() {
        while (true) {
            Node<E> old = top.get();
            if (old == null) {
                return null;
            }
            if (top.compareAndSet(old, old.next())) {
                size.decrementAndGet();
                return old.value();
            }
        }
    }

    int size() {
        return size.get();
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentLinkedQueue;

class Main {
    static void joinAll(List<Thread> ts) {
        ts.forEach(Thread::start);
        for (Thread t : ts) {
            try { t.join(); } catch (InterruptedException e) { throw new IllegalStateException(e); }
        }
    }

    public static void main(String[] args) {
        Check.eq("LIFO single-threaded", () -> { LockFreeStack<String> s = new LockFreeStack<>(); s.push("a"); s.push("b"); return s.pop() + s.pop() + s.pop(); }, "banull");
        Check.ok("concurrent pushes are all kept", () -> {
            LockFreeStack<Integer> s = new LockFreeStack<>();
            List<Thread> ts = new ArrayList<>();
            for (int t = 0; t < 4; t++) { final int base = t * 100_000; ts.add(new Thread(() -> { for (int i = 0; i < 100_000; i++) s.push(base + i); })); }
            joinAll(ts);
            Set<Integer> seen = new HashSet<>();
            Integer v;
            while ((v = s.pop()) != null) if (!seen.add(v)) return false;
            return seen.size() == 400_000 && s.size() == 0;
        });
        Check.ok("concurrent pushes and pops lose nothing", () -> {
            LockFreeStack<Integer> s = new LockFreeStack<>();
            ConcurrentLinkedQueue<Integer> popped = new ConcurrentLinkedQueue<>();
            List<Thread> ts = new ArrayList<>();
            for (int t = 0; t < 4; t++) {
                final int base = t * 50_000;
                ts.add(new Thread(() -> { for (int i = 0; i < 50_000; i++) { s.push(base + i); Integer x = s.pop(); if (x != null) popped.add(x); } }));
            }
            joinAll(ts);
            Integer v;
            while ((v = s.pop()) != null) popped.add(v);
            return popped.size() == 200_000 && new HashSet<>(popped).size() == 200_000;
        });
        Check.done();
    }
}
```

**Line by line.** `push` reads the current top, builds a new node pointing to it, and tries to swing `top` from the old node to the new one with `compareAndSet`. If another thread changed `top` in between, the CAS fails and the loop retries with the fresh value: nothing is ever locked, and some thread always makes progress (**lock-free**). `pop` swings `top` to the next node. Nodes are immutable records, so a node seen by one thread can't be altered by another. In Java, garbage collection also prevents the notorious *ABA problem* of lock-free stacks in C (a node freed and reused at the same address), because a node can't be reused while any thread still references it.
:::

## 23.6 Explicit locks

`java.util.concurrent.locks` offers locks with more features than `synchronized`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class BoundedBuffer<T> {                          // the classic producer–consumer buffer
    private final Deque<T> items = new ArrayDeque<>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notFull = lock.newCondition();
    private final Condition notEmpty = lock.newCondition();

    BoundedBuffer(int capacity) { this.capacity = capacity; }

    void put(T t) throws InterruptedException {
        lock.lock();
        try {
            while (items.size() == capacity) {            // always wait in a loop: spurious wake-ups happen
                notFull.await();                          // releases the lock while waiting
            }
            items.addLast(t);
            notEmpty.signal();
        } finally {
            lock.unlock();                                // always unlock in finally
        }
    }

    T take() throws InterruptedException {
        lock.lock();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }
            T t = items.removeFirst();
            notFull.signal();
            return t;
        } finally {
            lock.unlock();
        }
    }
}

final class Config {
    private final ReentrantReadWriteLock rw = new ReentrantReadWriteLock();
    private String value = "v1";

    String read() {
        rw.readLock().lock();                             // many readers at once
        try { return value; } finally { rw.readLock().unlock(); }
    }

    void write(String v) {
        rw.writeLock().lock();                            // exclusive
        try { value = v; } finally { rw.writeLock().unlock(); }
    }
}

class Main {
    public static void main(String[] args) throws InterruptedException {
        BoundedBuffer<Integer> buf = new BoundedBuffer<>(4);
        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 10; i++) buf.put(i);
                buf.put(-1);                              // "poison pill": tells the consumer to stop
            } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        });
        Thread consumer = new Thread(() -> {
            try {
                int sum = 0;
                for (int x; (x = buf.take()) != -1; ) sum += x;
                System.out.println("consumer received sum " + sum);
            } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        });
        producer.start(); consumer.start(); producer.join(); consumer.join();

        ReentrantLock lock = new ReentrantLock();
        lock.lock();
        Thread other = new Thread(() -> {
            try {
                boolean got = lock.tryLock(100, TimeUnit.MILLISECONDS);   // give up instead of waiting forever
                System.out.println("other thread got the lock within 100 ms: " + got);
                if (got) lock.unlock();
            } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        });
        other.start();
        other.join();
        lock.unlock();

        Config cfg = new Config();
        cfg.write("v2");
        System.out.println("config " + cfg.read());
    }
}
```

| Feature | `synchronized` | `ReentrantLock` |
|---|---|---|
| automatic release | yes, at block exit | no: `unlock()` in `finally` |
| try with timeout / interruptible wait for the lock | no | `tryLock`, `tryLock(timeout)`, `lockInterruptibly` |
| several wait conditions | one per object (`wait`/`notify`) | any number of `Condition`s |
| fairness option | no | `new ReentrantLock(true)` |
| readers in parallel | no | `ReentrantReadWriteLock`, `StampedLock` (optimistic reads) |

Prefer `synchronized` for simple cases (it's shorter and can't be left locked) and use explicit locks when you need their features. Even better, use the ready-made concurrent structures of Module 24: `ArrayBlockingQueue` is a tested version of `BoundedBuffer`.

**`wait`/`notify`** are the original monitor methods behind conditions: call them only while holding the object's lock, always `wait` in a `while` loop that re-checks the condition, and prefer `notifyAll`. In new code, use `Condition`s or higher-level tools.

## 23.7 Deadlock, livelock and starvation

A **deadlock** occurs when threads wait for each other in a cycle: thread 1 holds lock A and waits for B, while thread 2 holds B and waits for A. Neither can proceed, ever.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

class Main {
    static final ReentrantLock A = new ReentrantLock(), B = new ReentrantLock();

    static boolean transfer(ReentrantLock first, ReentrantLock second, String who) throws InterruptedException {
        if (!first.tryLock(200, TimeUnit.MILLISECONDS)) return false;
        try {
            Thread.sleep(50);                                     // make the bad interleaving likely
            if (!second.tryLock(200, TimeUnit.MILLISECONDS)) {
                System.out.println("  " + who + " gave up waiting for its second lock (would have deadlocked)");
                return false;
            }
            try {
                return true;
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println("opposite lock order:");
        Thread t1 = new Thread(() -> { try { transfer(A, B, "t1 (A then B)"); } catch (InterruptedException e) { } });
        Thread t2 = new Thread(() -> { try { transfer(B, A, "t2 (B then A)"); } catch (InterruptedException e) { } });
        t1.start(); t2.start(); t1.join(); t2.join();

        System.out.println("same global lock order:");
        boolean[] ok = new boolean[2];
        Thread t3 = new Thread(() -> { try { ok[0] = transfer(A, B, "t3"); } catch (InterruptedException e) { } });
        Thread t4 = new Thread(() -> { try { ok[1] = transfer(A, B, "t4"); } catch (InterruptedException e) { } });
        t3.start(); t4.start(); t3.join(); t4.join();
        System.out.println("  both completed: " + (ok[0] && ok[1]));
    }
}
```

With `synchronized` instead of `tryLock`, the first pair would hang forever; `jcmd <pid> Thread.print` would report "Found one Java-level deadlock". Remedies:

1. **Lock ordering**: always acquire locks in one global order (for example by account ID). Then no cycle can form.
2. **Timeouts**: `tryLock(timeout)`, back off and retry.
3. **Fewer locks**: coarser locking, immutable data, message passing between threads.

**Livelock**: threads keep reacting to each other and retrying without progress (two people stepping aside in a corridor). Randomised back-off fixes it. **Starvation**: a thread never gets a resource because others always win; fair locks and bounded waiting help.

:::quiz multi
Which of these prevent deadlock when transferring money between two accounts, each with its own lock?
- [x] Always locking the account with the smaller ID first
- [ ] Locking the source account first, then the destination
- [x] Using `tryLock` with a timeout and retrying after a random back-off
- [x] Using one global lock for all transfers
- [ ] Making the balance fields `volatile`
> "Source first" deadlocks when A→B and B→A transfers run at the same time. A global lock is safe but serialises all transfers.
:::

## 23.8 False sharing

Cache coherence works on 64-byte **cache lines**. If two threads write to *different* variables that happen to sit on the *same* line, each write invalidates the other core's copy, and the line bounces between cores: **false sharing**.

```java
import java.util.concurrent.atomic.AtomicLongArray;

class Main {
    static final int THREADS = 2, N = 20_000_000;

    public static void main(String[] args) throws InterruptedException {
        AtomicLongArray packed = new AtomicLongArray(THREADS);        // adjacent: same cache line
        AtomicLongArray padded = new AtomicLongArray(THREADS * 16);   // 16 longs = 128 bytes apart
        for (int round = 0; round < 3; round++) {
            System.out.printf("adjacent counters: %4d ms, padded counters: %4d ms%n", run(packed, 1), run(padded, 16));
        }
    }

    static long run(AtomicLongArray counters, int stride) throws InterruptedException {
        Thread[] ts = new Thread[THREADS];
        long t0 = System.nanoTime();
        for (int t = 0; t < THREADS; t++) {
            final int idx = t * stride;
            ts[t] = new Thread(() -> {
                for (int i = 0; i < N; i++) {
                    counters.incrementAndGet(idx);       // each thread updates only its own element
                }
            });
            ts[t].start();
        }
        for (Thread th : ts) th.join();
        return (System.nanoTime() - t0) / 1_000_000;
    }
}
```

The threads share no data, yet the adjacent version is typically several times slower: every atomic increment needs the cache line in exclusive mode, so the line ping-pongs between the two cores. (With plain `long[]` elements the JIT may keep each counter in a register and hide the effect; results vary with the machine.) The JDK uses padding internally (the `@Contended` annotation in `LongAdder` and `ConcurrentHashMap`'s counters).

## Challenge questions

**1.** Why is double-checked locking broken without `volatile`?

```java norun
static Helper instance;
static Helper get() {
    if (instance == null) {
        synchronized (Holder.class) {
            if (instance == null) instance = new Helper();
        }
    }
    return instance;
}
```

:::answer Answer
The first `instance == null` check reads the field without synchronisation, so there is no happens-before edge between the writing thread's construction of `Helper` and the reading thread's use of it. The JIT or CPU may make the reference visible before the constructor's writes to the object's fields, so a second thread can see a non-null `instance` whose fields still hold default values. Declaring `instance` `volatile` creates the needed edge (volatile write happens-before volatile read). Simpler: use the holder idiom (Module 20) or an `enum`.
:::

**2.** A `HashMap` is shared between threads without synchronisation. Name three distinct ways this can go wrong.

:::answer Answer
(1) Lost updates: two concurrent `put`s into the same bucket or during a resize can drop entries. (2) Visibility: a reader may never see an entry another thread put, or see a partially updated internal structure, causing `null`s or exceptions. (3) Structural corruption: concurrent resizes have historically created cycles in bucket chains, making `get` loop forever (pre-Java 8), and can still throw `ConcurrentModificationException` or corrupt the size. Use `ConcurrentHashMap` (Module 24).
:::

**3.** Why should `InterruptedException` almost never be caught and ignored?

:::answer Answer
Interruption is how other code (an executor shutting down, a user cancelling, a timeout) asks a thread to stop. Catching the exception clears the thread's interrupted flag; ignoring it means the request is lost and the thread keeps running, so cancellations and shutdowns hang. Either propagate the exception (declare `throws InterruptedException`) or, if you can't, restore the flag with `Thread.currentThread().interrupt()` so callers further up can see it, and then stop the current work.
:::

## Module project: a concurrent bank

**Goal.** Build a bank of 1 000 accounts whose balances must always sum to the same total, while many threads perform random transfers concurrently. Compare three locking strategies:

1. **one global lock** for every transfer (simple, safe, serialises everything);
2. **one lock per account**, acquired in **ID order** to avoid deadlock;
3. **lock striping**: 64 locks shared by the accounts (each account uses lock `id % 64`), acquired in stripe order.

For each strategy: run 8 threads × 200 000 random transfers, check that no balance goes negative and the total is unchanged, and report throughput. Also include a fourth, deliberately **unsafe** strategy with no locks and show the invariant breaking.

:::answer Full solution with line-by-line explanation
```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.locks.ReentrantLock;

interface Bank {
    boolean transfer(int from, int to, long amount);

    long total();

    String name();
}

abstract class BaseBank implements Bank {
    final long[] balances;

    BaseBank(int n, long initial) {
        balances = new long[n];
        java.util.Arrays.fill(balances, initial);
    }

    boolean move(int from, int to, long amount) {          // call only while holding the right locks
        if (balances[from] < amount) {
            return false;
        }
        balances[from] -= amount;
        balances[to] += amount;
        return true;
    }

    public long total() {                                   // called when no transfers are running
        long sum = 0;
        for (long b : balances) sum += b;
        return sum;
    }

    long negatives() {
        long n = 0;
        for (long b : balances) if (b < 0) n++;
        return n;
    }
}

final class UnsafeBank extends BaseBank {
    UnsafeBank(int n, long initial) { super(n, initial); }

    public boolean transfer(int from, int to, long amount) { return move(from, to, amount); }

    public String name() { return "no locking (UNSAFE)"; }
}

final class GlobalLockBank extends BaseBank {
    private final Object lock = new Object();

    GlobalLockBank(int n, long initial) { super(n, initial); }

    public boolean transfer(int from, int to, long amount) {
        synchronized (lock) {
            return move(from, to, amount);
        }
    }

    public String name() { return "one global lock"; }
}

final class PerAccountBank extends BaseBank {
    private final ReentrantLock[] locks;

    PerAccountBank(int n, long initial) {
        super(n, initial);
        locks = new ReentrantLock[n];
        for (int i = 0; i < n; i++) locks[i] = new ReentrantLock();
    }

    public boolean transfer(int from, int to, long amount) {
        if (from == to) return false;
        ReentrantLock first = locks[Math.min(from, to)], second = locks[Math.max(from, to)];   // global order: by id
        first.lock();
        try {
            second.lock();
            try {
                return move(from, to, amount);
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    }

    public String name() { return "lock per account (ordered)"; }
}

final class StripedBank extends BaseBank {
    private final Object[] stripes;

    StripedBank(int n, long initial, int stripeCount) {
        super(n, initial);
        stripes = new Object[stripeCount];
        for (int i = 0; i < stripeCount; i++) stripes[i] = new Object();
    }

    public boolean transfer(int from, int to, long amount) {
        if (from == to) return false;
        int a = from % stripes.length, b = to % stripes.length;
        if (a == b) {
            synchronized (stripes[a]) {
                return move(from, to, amount);
            }
        }
        synchronized (stripes[Math.min(a, b)]) {
            synchronized (stripes[Math.max(a, b)]) {
                return move(from, to, amount);
            }
        }
    }

    public String name() { return "64 lock stripes (ordered)"; }
}

class Main {
    static final int ACCOUNTS = 1000, THREADS = 8, TRANSFERS = 200_000;
    static final long INITIAL = 1_000;

    static void run(BaseBank bank) throws InterruptedException {
        long expected = bank.total();
        long[] done = new long[THREADS];
        Thread[] ts = new Thread[THREADS];
        long t0 = System.nanoTime();
        for (int t = 0; t < THREADS; t++) {
            final int id = t;
            ts[t] = new Thread(() -> {
                ThreadLocalRandom rnd = ThreadLocalRandom.current();
                for (int i = 0; i < TRANSFERS; i++) {
                    if (bank.transfer(rnd.nextInt(ACCOUNTS), rnd.nextInt(ACCOUNTS), rnd.nextInt(1, 200))) done[id]++;
                }
            });
            ts[t].start();
        }
        for (Thread th : ts) th.join();
        double secs = (System.nanoTime() - t0) / 1e9;
        long ok = 0;
        for (long d : done) ok += d;
        long total = bank.total();
        System.out.printf("%-28s %6.0f k transfers/s | %,9d succeeded | total %s | negative balances: %d%n",
                bank.name(), THREADS * TRANSFERS / secs / 1000, ok,
                total == expected ? "unchanged ✓" : "CHANGED by " + (total - expected) + " ✗", bank.negatives());
    }

    public static void main(String[] args) throws InterruptedException {
        for (int round = 0; round < 2; round++) {
            System.out.println("round " + (round + 1) + ":");
            run(new GlobalLockBank(ACCOUNTS, INITIAL));
            run(new PerAccountBank(ACCOUNTS, INITIAL));
            run(new StripedBank(ACCOUNTS, INITIAL, 64));
            run(new UnsafeBank(ACCOUNTS, INITIAL));
        }
    }
}
```

**One shared core.** All strategies use the same `move` method, which checks the balance and updates both accounts; what differs is which locks are held while it runs. The **invariant** (the sum of all balances never changes, and no balance goes negative) is checked after all threads have been joined, which guarantees, by the join rule of the memory model, that the main thread sees every write.

**Global lock.** Simple and obviously correct, but only one transfer can run at a time; with 8 threads, most of them wait.

**Per-account locks.** Two transfers on four distinct accounts run in parallel. To avoid deadlock (A→B and B→A at the same time), both locks are taken in **ascending ID order** regardless of transfer direction, so a cycle of waiting threads can't form. Nested `try`/`finally` blocks release both locks on every path.

**Lock striping** is the compromise used by `ConcurrentHashMap` (before Java 8) and many caches: far fewer lock objects than accounts, but enough that unrelated transfers rarely collide. Two accounts in the same stripe need only one lock (intrinsic locks are reentrant, but taking the same stripe twice in order would still be fine).

**The unsafe bank** shows the race: concurrent read-modify-write sequences on the same account interleave, money is created or destroyed, and balances go negative because the check and the update aren't atomic. It may occasionally get lucky on a small run; correctness can't be shown by testing alone, which is why reasoning about happens-before matters.

**Throughput** depends on the machine: with few cores, the global lock may even win because acquiring two uncontended locks costs more than one; with many cores, finer-grained locking pulls ahead.

**Extensions.** Use `tryLock` with timeouts and count retries; make reading the total safe *while* transfers run (lock all stripes in order, or use a `StampedLock` snapshot); replace balances with `AtomicLongArray` and implement transfers with CAS (harder than it looks: both accounts must change together); measure with JMH and different thread counts.
:::
