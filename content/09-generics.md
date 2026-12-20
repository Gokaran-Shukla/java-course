---
title: Generics
part: Part II · Object-Oriented and Typed Design
focus: ★★★ Core
time: 9 h
summary: Why generics exist; generic classes, interfaces and records; generic methods and type inference; the diamond operator; bounded type parameters and recursive bounds such as T extends Comparable<? super T>; invariance, and why List<Integer> is not a List<Number>; covariant arrays and ArrayStoreException; wildcards ? extends and ? super and the PECS rule; type erasure, bridge methods and what you can't do at run time; raw types and unchecked warnings; generic arrays and varargs heap pollution; type tokens and heterogeneous containers. Project: a generic graph library with BFS, Dijkstra and topological sort.
---

Before Java 5, collections held `Object`s: you could put anything in, and you had to cast everything coming out, discovering mistakes only at run time. **Generics** let a class or method be written once for *any* type, while the compiler checks that each use is consistent. `List<String>` can only hold strings, and `get` returns a `String`, no cast needed. This module explains how to write generic code, the rules of subtyping with generics (the source of most confusion), wildcards, and **type erasure**: the implementation trick that explains generics' limitations.

## 9.1 Why generics: type safety without casts

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    @SuppressWarnings({"rawtypes", "unchecked"})
    static void preGenerics() {
        List list = new ArrayList();                 // a raw List: holds Objects
        list.add("hello");
        list.add(42);                                // nothing stops this
        for (Object o : list) {
            try {
                String s = (String) o;               // cast needed, and it can fail
                System.out.println(s.toUpperCase());
            } catch (ClassCastException e) {
                System.out.println("ClassCastException at run time: " + e.getMessage());
            }
        }
    }

    public static void main(String[] args) {
        preGenerics();
        List<String> names = new ArrayList<>();      // diamond: the compiler infers <String>
        names.add("hello");
        // names.add(42);                            // compile error: int is not a String
        String first = names.get(0);                 // no cast
        System.out.println(first.toUpperCase());
    }
}
```

With generics, the mistake moves from a `ClassCastException` at run time, possibly far from the bug, to a **compile error** at the line that causes it. The **diamond** `<>` (Java 7) lets the compiler infer type arguments from the context.

## 9.2 Generic classes, interfaces and records

```java
import java.util.Arrays;
import java.util.NoSuchElementException;
import java.util.function.Function;

class Box<T> {                                       // T is a type parameter
    private T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    void set(T value) {
        this.value = value;
    }

    <R> Box<R> map(Function<? super T, ? extends R> f) {   // a generic method inside a generic class
        return new Box<>(f.apply(value));
    }
}

record Pair<A, B>(A first, B second) {               // a generic record
    Pair<B, A> swap() {
        return new Pair<>(second, first);
    }
}

interface Stack<E> extends Iterable<E> {             // a generic interface
    void push(E e);

    E pop();

    boolean isEmpty();
}

class ArrayStack<E> implements Stack<E> {
    private Object[] items = new Object[4];          // can't write new E[4] (see 9.6)
    private int size;

    @Override
    public void push(E e) {
        if (size == items.length) {
            items = Arrays.copyOf(items, size * 2);
        }
        items[size++] = e;
    }

    @Override
    @SuppressWarnings("unchecked")                    // safe: only Es are ever stored
    public E pop() {
        if (size == 0) {
            throw new NoSuchElementException();
        }
        E e = (E) items[--size];
        items[size] = null;                          // let the GC reclaim it
        return e;
    }

    @Override
    public boolean isEmpty() {
        return size == 0;
    }

    @Override
    @SuppressWarnings("unchecked")
    public java.util.Iterator<E> iterator() {
        return new java.util.Iterator<>() {
            int i = size;

            public boolean hasNext() {
                return i > 0;
            }

            public E next() {
                if (i == 0) {
                    throw new NoSuchElementException();
                }
                return (E) items[--i];
            }
        };
    }
}

class Main {
    public static void main(String[] args) {
        Box<String> b = new Box<>("generics");
        Box<Integer> len = b.map(String::length);
        System.out.println(b.get() + " has " + len.get() + " letters");

        Pair<String, Integer> p = new Pair<>("age", 36);
        Pair<Integer, String> q = p.swap();
        System.out.println(p + " -> " + q);

        Stack<Double> st = new ArrayStack<>();
        for (double d = 1; d <= 6; d++) {
            st.push(d * d);
        }
        for (double d : st) {
            System.out.print(d + " ");
        }
        System.out.println("| popped " + st.pop());
    }
}
```

- Type parameters are conventionally single capital letters: `T` (type), `E` (element), `K`/`V` (key/value), `R` (result), `A`/`B` for pairs.
- Type arguments must be **reference types**: `List<int>` is illegal; use `List<Integer>` (autoboxing, Module 2) or a specialised primitive structure.
- Writing `new ArrayStack<>()` with a variable of type `Stack<Double>` lets the compiler infer `Double`.

:::quiz multi
Which declarations compile?
- [x] `List<Integer> xs = new ArrayList<>();`
- [ ] `List<int> xs = new ArrayList<>();`
- [x] `Map<String, List<Integer>> m = new HashMap<>();`
- [x] `Pair<String, Pair<Integer, Integer>> nested = new Pair<>("a", new Pair<>(1, 2));`
- [ ] `Box<> b = new Box<>("x");`
> Primitive types can't be type arguments. The diamond goes on the right-hand side (`new Box<>`), never on the declared type.
:::

## 9.3 Generic methods and type inference

A method can have its own type parameters, declared before the return type.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.function.Predicate;

class Util {
    static <T> T firstOrDefault(List<T> list, T fallback) {
        return list.isEmpty() ? fallback : list.get(0);
    }

    static <T> List<T> filter(Collection<T> items, Predicate<T> keep) {
        List<T> out = new ArrayList<>();
        for (T t : items) {
            if (keep.test(t)) {
                out.add(t);
            }
        }
        return out;
    }

    static <T extends Comparable<T>> T max(List<T> list) {      // bounded: T must be comparable
        T best = list.get(0);
        for (T t : list) {
            if (t.compareTo(best) > 0) {
                best = t;
            }
        }
        return best;
    }

    @SafeVarargs
    static <T> List<T> listOf(T... items) {          // safe: only reads the array
        List<T> out = new ArrayList<>(items.length);
        for (T t : items) {
            out.add(t);
        }
        return out;
    }
}

class Main {
    public static void main(String[] args) {
        System.out.println(Util.firstOrDefault(List.of("x", "y"), "none"));
        System.out.println(Util.firstOrDefault(List.<String>of(), "none"));   // explicit type argument
        System.out.println(Util.filter(List.of(3, 8, 1, 9, 4), n -> n > 3));
        System.out.println(Util.max(List.of("pear", "apple", "zucchini", "fig")));
        System.out.println(Util.max(List.of(2.5, -1.0, 7.25)));
        List<Number> mixed = Util.listOf(1, 2.5, 3L);                       // T inferred as Number
        System.out.println(mixed);
    }
}
```

The compiler **infers** type arguments from the arguments and from the target type of the result. In `listOf(1, 2.5, 3L)` assigned to `List<Number>`, it picks `T = Number`, the common supertype that satisfies everything. Occasionally you must help it with an explicit witness: `List.<String>of()`.

:::exercise Generic helpers
Write in class `G`:

- `static <T> void swap(T[] a, int i, int j)`;
- `static <K, V> Map<V, K> invert(Map<K, V> m)` returning a new map from values to keys, throwing `IllegalArgumentException` if two keys share a value;
- `static <T extends Comparable<T>> boolean isSorted(List<T> list)` (non-decreasing order).

```java starter
import java.util.List;
import java.util.Map;

class G {
    static <T> void swap(T[] a, int i, int j) {
    }

    static <K, V> Map<V, K> invert(Map<K, V> m) {
        return null;
    }

    static <T extends Comparable<T>> boolean isSorted(List<T> list) {
        return false;
    }
}
```

```java solution
import java.util.HashMap;
import java.util.List;
import java.util.Map;

class G {
    static <T> void swap(T[] a, int i, int j) {
        T t = a[i];
        a[i] = a[j];
        a[j] = t;
    }

    static <K, V> Map<V, K> invert(Map<K, V> m) {
        Map<V, K> out = new HashMap<>();
        for (Map.Entry<K, V> e : m.entrySet()) {
            K previous = out.put(e.getValue(), e.getKey());
            if (previous != null) {
                throw new IllegalArgumentException("duplicate value " + e.getValue());
            }
        }
        return out;
    }

    static <T extends Comparable<T>> boolean isSorted(List<T> list) {
        for (int i = 1; i < list.size(); i++) {
            if (list.get(i - 1).compareTo(list.get(i)) > 0) {
                return false;
            }
        }
        return true;
    }
}
```

```java tests
import java.util.List;
import java.util.Map;

class Main {
    public static void main(String[] args) {
        Check.eq("swap strings", () -> { String[] a = {"a", "b", "c"}; G.swap(a, 0, 2); return String.join("", a); }, "cba");
        Check.eq("invert", () -> G.invert(Map.of("one", 1, "two", 2)), Map.of(1, "one", 2, "two"));
        Check.throwsEx("invert with duplicates", IllegalArgumentException.class, () -> G.invert(Map.of("a", 1, "b", 1)));
        Check.ok("sorted ints", () -> G.isSorted(List.of(1, 2, 2, 5)));
        Check.ok("unsorted strings", () -> !G.isSorted(List.of("b", "a")));
        Check.ok("empty and single", () -> G.isSorted(List.<Integer>of()) && G.isSorted(List.of("x")));
        Check.done();
    }
}
```

**Line by line.** `swap` works for any reference type because it only moves `T`s around. In `invert`, `Map.put` returns the previous value for that key (or `null`), which detects duplicate values without a separate lookup; the return type `Map<V, K>` is checked by the compiler to have keys and values swapped. `isSorted` needs `compareTo`, which only exists if `T` is `Comparable<T>`: the **bound** `T extends Comparable<T>` makes the call legal and makes `isSorted(List.of(new Object()))` a compile error.
:::

## 9.4 Subtyping: invariance, covariant arrays and wildcards

`Integer` is a subtype of `Number`. Is `List<Integer>` a subtype of `List<Number>`? **No.** Generic types are **invariant**. If they weren't, this would compile:

```java error
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<Integer> ints = new ArrayList<>();
        List<Number> nums = ints;          // compile error: incompatible types
        nums.add(3.14);                    // ...because this would put a Double into a List<Integer>
        Integer i = ints.get(0);
    }
}
```

**Arrays are covariant**, a decision from Java 1.0: `Integer[]` *is* a subtype of `Number[]`. The hole this opens is caught at run time, element by element:

```java exit
class Main {
    public static void main(String[] args) {
        Integer[] ints = {1, 2, 3};
        Number[] nums = ints;              // compiles: arrays are covariant
        System.out.println("about to store a Double into an Integer[]");
        nums[0] = 3.14;                    // ArrayStoreException at run time
    }
}
```

Every store into an array of references is checked at run time, which is one reason generic code prefers lists.

**Wildcards** recover flexibility safely:

| Type | Accepts | You may **read** as | You may **write** |
|---|---|---|---|
| `List<Number>` | exactly `List<Number>` | `Number` | `Number`s |
| `List<? extends Number>` | `List<Number>`, `List<Integer>`, `List<Double>`… | `Number` | nothing (except `null`) |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | `Object` | `Integer`s |
| `List<?>` | any list | `Object` | nothing (except `null`) |

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

class Main {
    static double sum(Collection<? extends Number> xs) {        // a PRODUCER of Numbers
        double s = 0;
        for (Number n : xs) {
            s += n.doubleValue();
        }
        return s;
    }

    static void fillWithSquares(List<? super Integer> out, int n) {   // a CONSUMER of Integers
        for (int i = 1; i <= n; i++) {
            out.add(i * i);
        }
    }

    static <T> void copy(List<? super T> dst, List<? extends T> src) { // the shape of Collections.copy
        for (T t : src) {
            dst.add(t);
        }
    }

    static int countNulls(List<?> xs) {                                // don't care about the type
        int c = 0;
        for (Object o : xs) {
            if (o == null) {
                c++;
            }
        }
        return c;
    }

    public static void main(String[] args) {
        List<Integer> ints = List.of(1, 2, 3);
        List<Double> doubles = List.of(0.5, 0.25);
        System.out.println(sum(ints) + " " + sum(doubles));

        List<Number> numbers = new ArrayList<>();
        List<Object> objects = new ArrayList<>();
        fillWithSquares(numbers, 4);
        fillWithSquares(objects, 2);
        copy(objects, doubles);
        System.out.println(numbers + " " + objects);
        System.out.println(countNulls(java.util.Arrays.asList("a", null, "b", null)));
    }
}
```

**PECS: Producer `extends`, Consumer `super`.** If a parameter *produces* `T`s that your method reads, declare it `? extends T`; if it *consumes* `T`s that your method writes, declare it `? super T`. If it does both, use plain `T`. Wildcards belong in **parameters**, not return types (a caller can't do much with a returned `List<? extends Number>`).

:::quiz single
Which method signature can accept a `List<Integer>`, a `List<Double>` and a `List<Number>` and read numbers from them?
- [ ] `void f(List<Number> xs)`
- [x] `void f(List<? extends Number> xs)`
- [ ] `void f(List<? super Number> xs)`
- [ ] `void f(List<Integer> xs)`
> `List<? super Number>` accepts `List<Number>` and `List<Object>`, but not `List<Integer>`.
:::

:::quiz multi
Given `List<? extends Number> xs`, which statements compile?
- [x] `Number n = xs.get(0);`
- [ ] `xs.add(Integer.valueOf(1));`
- [x] `xs.add(null);`
- [ ] `Integer i = xs.get(0);`
- [x] `Object o = xs.get(0);`
> The list might be a `List<Double>`, so adding an `Integer` can't be allowed, and reading only guarantees a `Number`.
:::

:::exercise PECS in practice
Write in class `Col`:

- `static <T> void addAll(Collection<? super T> dst, Iterable<? extends T> src)` that adds every element of `src` to `dst` and returns nothing;
- `static <T extends Comparable<? super T>> T maxOf(Iterable<? extends T> items)` returning the largest element, throwing `java.util.NoSuchElementException` when empty.

The tests call `maxOf` with a list of `java.sql.Timestamp`-like subclasses, so the recursive bound must use `? super T`.

```java starter
import java.util.Collection;

class Col {
    static <T> void addAll(Collection<? super T> dst, Iterable<? extends T> src) {
    }

    static <T extends Comparable<? super T>> T maxOf(Iterable<? extends T> items) {
        return null;
    }
}
```

```java solution
import java.util.Collection;
import java.util.Iterator;
import java.util.NoSuchElementException;

class Col {
    static <T> void addAll(Collection<? super T> dst, Iterable<? extends T> src) {
        for (T t : src) {
            dst.add(t);
        }
    }

    static <T extends Comparable<? super T>> T maxOf(Iterable<? extends T> items) {
        Iterator<? extends T> it = items.iterator();
        if (!it.hasNext()) {
            throw new NoSuchElementException("empty");
        }
        T best = it.next();
        while (it.hasNext()) {
            T t = it.next();
            if (t.compareTo(best) > 0) {
                best = t;
            }
        }
        return best;
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;

class Animal implements Comparable<Animal> {
    final int weight;
    Animal(int weight) { this.weight = weight; }
    public int compareTo(Animal o) { return Integer.compare(weight, o.weight); }
}

class Cat extends Animal {                       // Comparable<Animal>, not Comparable<Cat>
    Cat(int weight) { super(weight); }
}

class Main {
    public static void main(String[] args) {
        Check.eq("addAll Integers into Numbers", () -> { List<Number> dst = new ArrayList<>(List.of(0.5)); Col.addAll(dst, List.of(1, 2)); return dst.toString(); }, "[0.5, 1, 2]");
        Check.eq("maxOf strings", () -> Col.maxOf(List.of("kiwi", "apple", "zebra", "mango")), "zebra");
        Check.eq("maxOf cats (Comparable via superclass)", () -> Col.maxOf(List.of(new Cat(3), new Cat(9), new Cat(4))).weight, 9);
        Check.throwsEx("empty", NoSuchElementException.class, () -> Col.maxOf(List.<Integer>of()));
        Check.done();
    }
}
```

**Line by line.** In `addAll`, the source *produces* `T`s (`? extends T`) and the destination *consumes* them (`? super T`), so the method accepts, for example, integers flowing into a `List<Number>`. In `maxOf`, the bound `T extends Comparable<? super T>` is the one used throughout the JDK (`Collections.max`): `Cat` is not `Comparable<Cat>`, it inherits `Comparable<Animal>`, and `? super T` accepts a comparison defined on a supertype. With the simpler bound `T extends Comparable<T>`, `maxOf` of a list of cats would not compile.
:::

## 9.5 Type erasure

Generics are a **compile-time** feature. The compiler checks types, inserts casts, and then **erases** type parameters: in the bytecode, `List<String>` and `List<Integer>` are both just `List`, `T` becomes its bound (`Object` if unbounded, `Comparable` for `T extends Comparable<T>`). This kept compatibility with pre-generic code and libraries in 2004, at the cost of some limitations.

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    static <T extends Comparable<T>> T larger(T a, T b) {   // erases to Comparable larger(Comparable, Comparable)
        return a.compareTo(b) >= 0 ? a : b;
    }

    public static void main(String[] args) {
        List<String> strings = new ArrayList<>();
        List<Integer> ints = new ArrayList<>();
        System.out.println(strings.getClass() == ints.getClass());     // true: one class at run time
        System.out.println(strings.getClass().getName());

        String s = larger("pear", "apple");                         // the compiler inserts a cast to String
        System.out.println(s);

        Object o = ints;
        if (o instanceof List<?> l) {                               // can test List<?>, not List<Integer>
            System.out.println("a list of size " + l.size());
        }
    }
}
```

**What erasure rules out** (each is a compile error):

| You can't… | because at run time… | Workaround |
|---|---|---|
| `new T()` | `T` is unknown | pass a `Supplier<T>` or `Class<T>` |
| `new T[n]` | the array needs a real element type | `Object[]` plus casts, or `Array.newInstance(cls, n)` |
| `x instanceof List<String>` | only `List` exists | `instanceof List<?>`, then check elements |
| overload `f(List<String>)` and `f(List<Integer>)` | both erase to `f(List)` | different names |
| `static T field` | statics are shared by all parameterisations | |
| `catch (T e)` / generic exception classes | catching needs a real type | |

**Bridge methods.** When a generic class is subclassed with a concrete type argument, the compiler generates *bridge methods* so that overriding still works after erasure. For `class Name implements Comparable<Name> { int compareTo(Name o) … }`, the class also gets a synthetic `compareTo(Object o)` that casts and calls `compareTo(Name)`.

:::quiz multi
Which compile?
- [ ] `class Box<T> { T make() { return new T(); } }`
- [x] `class Box<T> { java.util.function.Supplier<T> s; T make() { return s.get(); } }`
- [ ] `if (list instanceof List<String>) {}` where `list` is an `Object`
- [x] `if (obj instanceof List<?> l) {}`
- [ ] Two methods `void f(List<String> a)` and `void f(List<Integer> a)` in one class
> The last two clash after erasure ("name clash: … have the same erasure").
:::

## 9.6 Raw types, unchecked warnings and heap pollution

A **raw type** is a generic type used without type arguments (`List` instead of `List<String>`). It exists only for compatibility with pre-2004 code. Using it switches off generic type checking and produces **unchecked warnings**, which you should treat as errors unless you can prove the code safe.

```java warn
import java.util.ArrayList;
import java.util.List;

class Main {
    static void addSomething(List list) {          // raw parameter: anything goes
        list.add(123);                              // unchecked warning
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        addSomething(names);                        // the List<String> now holds an Integer: heap pollution
        try {
            String s = names.get(0);                // the cast inserted here fails
            System.out.println(s);
        } catch (ClassCastException e) {
            System.out.println("ClassCastException far from the bug: " + e.getMessage());
        }
    }
}
```

**Heap pollution** is a variable of a parameterised type referring to an object that isn't of that type. The failure appears later, at a cast the compiler inserted, far from the cause.

**Generic varargs** create the same risk, because `T...` is really an array `T[]`, which erasure turns into `Object[]`. The compiler warns at the declaration; once you have checked that the method only *reads* the array and never stores into it or lets it escape, annotate the method with `@SafeVarargs` (as `List.of` and `Arrays.asList` are).

`@SuppressWarnings("unchecked")` should be placed on the **smallest possible scope** (a single declaration), with a comment explaining why the cast is safe, as in `ArrayStack.pop` in 9.2.

:::quiz single
Why does `String s = names.get(0);` throw `ClassCastException` above, when `names` is a `List<String>`?
- [ ] `get` is broken for raw lists
- [x] The compiler inserted a cast to `String` at that call; the list really contains an `Integer` because a raw-typed method put it there
- [ ] Generics are checked at run time and detected the problem
- [ ] `ArrayList` checks element types on `get`
> After erasure, `ArrayList` stores `Object`s and never checks. The only check is the inserted cast at the point of use.
:::

## 9.7 Type tokens and heterogeneous containers

Because of erasure, a `Class<T>` object is often passed to code that needs the type at run time. `Class<T>` is itself generic: `String.class` has type `Class<String>`, and `cls.cast(o)` returns a `T`. This enables **type-safe heterogeneous containers**: a map whose values have different types, keyed by type.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Favorites {
    private final Map<Class<?>, Object> map = new HashMap<>();

    <T> void put(Class<T> type, T value) {
        map.put(Objects.requireNonNull(type), type.cast(value));   // cast() rejects raw-type abuse
    }

    <T> T get(Class<T> type) {
        return type.cast(map.get(type));
    }
}

class Main {
    public static void main(String[] args) {
        Favorites f = new Favorites();
        f.put(String.class, "Java");
        f.put(Integer.class, 0xCAFEBABE);
        f.put(Class.class, Favorites.class);
        String s = f.get(String.class);                      // no cast at the call site
        int i = f.get(Integer.class);
        Class<?> c = f.get(Class.class);
        System.out.printf("%s %x %s%n", s, i, c.getSimpleName());
    }
}
```

`0xCAFEBABE` is the magic number at the start of every `.class` file, which Module 20 explains.

:::exercise A typed registry with suppliers
Write `class Registry` with `<T> void register(Class<T> type, Supplier<? extends T> factory)` and `<T> T create(Class<T> type)` that calls the registered factory and returns a new instance, throwing `IllegalArgumentException` if nothing is registered for the type. A second registration for the same type replaces the first.

```java starter
import java.util.function.Supplier;

class Registry {
    <T> void register(Class<T> type, Supplier<? extends T> factory) {
    }

    <T> T create(Class<T> type) {
        return null;
    }
}
```

```java solution
import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;

class Registry {
    private final Map<Class<?>, Supplier<?>> factories = new HashMap<>();

    <T> void register(Class<T> type, Supplier<? extends T> factory) {
        factories.put(type, factory);
    }

    <T> T create(Class<T> type) {
        Supplier<?> f = factories.get(type);
        if (f == null) {
            throw new IllegalArgumentException("nothing registered for " + type.getSimpleName());
        }
        return type.cast(f.get());
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("creates a StringBuilder", () -> { Registry r = new Registry(); r.register(StringBuilder.class, () -> new StringBuilder("hi")); return r.create(StringBuilder.class).append("!").toString(); }, "hi!");
        Check.ok("new instance each time", () -> { Registry r = new Registry(); r.register(StringBuilder.class, StringBuilder::new); return r.create(StringBuilder.class) != r.create(StringBuilder.class); });
        Check.eq("subtype factory for interface", () -> { Registry r = new Registry(); r.register(List.class, ArrayList::new); return r.create(List.class).size(); }, 0);
        Check.eq("re-registration replaces", () -> { Registry r = new Registry(); r.register(String.class, () -> "a"); r.register(String.class, () -> "b"); return r.create(String.class); }, "b");
        Check.throwsEx("missing type", IllegalArgumentException.class, () -> new Registry().create(Integer.class));
        Check.done();
    }
}
```

**Line by line.** The map stores `Supplier<?>`, because each value has a different type argument. The generic signature of `register` guarantees that the supplier for `Class<T>` produces `T`s (or subtypes, thanks to `? extends T`), so the map is consistent even though its own type can't say so. `create` restores the static type with `type.cast`, a checked cast that throws `ClassCastException` if the invariant were ever broken, rather than allowing heap pollution. `StringBuilder::new` and `ArrayList::new` are constructor references (Module 11).
:::

## Challenge questions

**1.** Why are arrays covariant but generics invariant? What would go wrong if `List<Integer>` were a subtype of `List<Number>`?

:::answer Answer
Arrays were made covariant in Java 1.0 so that methods like `Arrays.sort(Object[])` could accept any array before generics existed; the safety hole is plugged by a run-time check on every store (`ArrayStoreException`). Generic types are erased, so the JVM *can't* check element types at run time. If `List<Integer>` were a `List<Number>`, you could add a `Double` through the `List<Number>` view, and a later `Integer i = ints.get(0)` would fail with a `ClassCastException` far from the bug. Invariance prevents that at compile time; wildcards give back safe read-only (`? extends`) or write-only (`? super`) covariance.
:::

**2.** Why is the signature of `Collections.max` `<T extends Object & Comparable<? super T>> T max(Collection<? extends T> coll)`? Explain each part.

:::answer Answer
`Comparable<? super T>` allows types that inherit their comparison from a supertype (a `Cat` comparable as an `Animal`). `Collection<? extends T>` accepts a collection of any subtype of `T` (PECS: the collection produces elements). The odd `Object &` part is for compatibility: an intersection bound erases to its *first* bound, so this makes the erased signature `Object max(Collection)`, identical to the pre-generics version; with only `Comparable` it would have erased to `Comparable max(Collection)` and broken binary compatibility with old compiled code.
:::

**3.** You need a generic method that creates an array `T[]` of a given size. Write two correct ways to do it.

:::answer Answer
Pass the element class and use reflection: `static <T> T[] newArray(Class<T> cls, int n) { @SuppressWarnings("unchecked") T[] a = (T[]) java.lang.reflect.Array.newInstance(cls, n); return a; }`. Or take an `IntFunction<T[]>` generator, as `Stream.toArray` and `Collection.toArray` do: `static <T> T[] newArray(IntFunction<T[]> gen, int n) { return gen.apply(n); }`, called as `newArray(String[]::new, 10)`. Both create an array whose run-time element type really is `T`, so no heap pollution is possible.
:::

## Module project: a generic graph library

**Goal.** Write a generic `Graph<V>` of vertices of any type `V` with weighted, directed edges, and generic algorithms:

- `bfs(start)`: vertices in breadth-first order;
- `shortestPath(from, to)`: Dijkstra's algorithm, returning an `Optional<Path<V>>` holding the vertex list and the total weight;
- `topologicalOrder()`: an `Optional` order for a directed acyclic graph (empty if there is a cycle), using Kahn's algorithm;
- a generic `<V, R> Graph<R> mapVertices(Function<? super V, ? extends R> f)`.

Use it with `String` city names for routes, and with a `record Task(String name, int hours)` for a build plan.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.function.Function;

record Edge<V>(V to, double weight) {}

record Path<V>(List<V> vertices, double weight) {}

final class Graph<V> {
    private final Map<V, List<Edge<V>>> adj = new LinkedHashMap<>();

    Graph<V> addVertex(V v) {
        adj.computeIfAbsent(v, k -> new ArrayList<>());
        return this;
    }

    Graph<V> addEdge(V from, V to, double weight) {
        if (weight < 0) {
            throw new IllegalArgumentException("negative weight");
        }
        addVertex(from);
        addVertex(to);
        adj.get(from).add(new Edge<>(to, weight));
        return this;
    }

    Graph<V> addBoth(V a, V b, double weight) {
        return addEdge(a, b, weight).addEdge(b, a, weight);
    }

    Set<V> vertices() {
        return Collections.unmodifiableSet(adj.keySet());
    }

    List<V> bfs(V start) {
        List<V> order = new ArrayList<>();
        Set<V> seen = new LinkedHashSet<>();
        Deque<V> queue = new ArrayDeque<>();
        queue.add(start);
        seen.add(start);
        while (!queue.isEmpty()) {
            V v = queue.poll();
            order.add(v);
            for (Edge<V> e : adj.getOrDefault(v, List.of())) {
                if (seen.add(e.to())) {
                    queue.add(e.to());
                }
            }
        }
        return order;
    }

    Optional<Path<V>> shortestPath(V from, V to) {
        record Entry<T>(T vertex, double dist) {}
        Map<V, Double> dist = new HashMap<>();
        Map<V, V> prev = new HashMap<>();
        PriorityQueue<Entry<V>> pq = new PriorityQueue<>((a, b) -> Double.compare(a.dist(), b.dist()));
        dist.put(from, 0.0);
        pq.add(new Entry<>(from, 0.0));
        while (!pq.isEmpty()) {
            Entry<V> cur = pq.poll();
            if (cur.dist() > dist.get(cur.vertex())) {
                continue;                                    // stale queue entry
            }
            if (cur.vertex().equals(to)) {
                break;
            }
            for (Edge<V> e : adj.getOrDefault(cur.vertex(), List.of())) {
                double nd = cur.dist() + e.weight();
                if (nd < dist.getOrDefault(e.to(), Double.POSITIVE_INFINITY)) {
                    dist.put(e.to(), nd);
                    prev.put(e.to(), cur.vertex());
                    pq.add(new Entry<>(e.to(), nd));
                }
            }
        }
        if (!dist.containsKey(to)) {
            return Optional.empty();
        }
        List<V> path = new ArrayList<>();
        for (V v = to; v != null; v = prev.get(v)) {
            path.add(v);
        }
        Collections.reverse(path);
        return Optional.of(new Path<>(path, dist.get(to)));
    }

    Optional<List<V>> topologicalOrder() {
        Map<V, Integer> inDegree = new LinkedHashMap<>();
        for (V v : adj.keySet()) {
            inDegree.putIfAbsent(v, 0);
            for (Edge<V> e : adj.get(v)) {
                inDegree.merge(e.to(), 1, Integer::sum);
            }
        }
        Deque<V> ready = new ArrayDeque<>();
        inDegree.forEach((v, d) -> {
            if (d == 0) {
                ready.add(v);
            }
        });
        List<V> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            V v = ready.poll();
            order.add(v);
            for (Edge<V> e : adj.get(v)) {
                if (inDegree.merge(e.to(), -1, Integer::sum) == 0) {
                    ready.add(e.to());
                }
            }
        }
        return order.size() == adj.size() ? Optional.of(order) : Optional.empty();
    }

    <R> Graph<R> mapVertices(Function<? super V, ? extends R> f) {
        Graph<R> g = new Graph<>();
        Map<V, R> image = new HashMap<>();
        for (V v : adj.keySet()) {
            R r = f.apply(v);
            image.put(v, r);
            g.addVertex(r);
        }
        adj.forEach((v, edges) -> edges.forEach(e -> g.addEdge(image.get(v), image.get(e.to()), e.weight())));
        return g;
    }
}

record Task(String name, int hours) {}

class Main {
    public static void main(String[] args) {
        Graph<String> roads = new Graph<String>()
                .addBoth("Jeddah", "Thuwal", 95)
                .addBoth("Thuwal", "Rabigh", 60)
                .addBoth("Jeddah", "Makkah", 80)
                .addBoth("Makkah", "Taif", 90)
                .addBoth("Jeddah", "Madinah", 420)
                .addBoth("Rabigh", "Madinah", 310)
                .addVertex("Riyadh");
        System.out.println("BFS from Jeddah: " + roads.bfs("Jeddah"));
        for (String dest : List.of("Madinah", "Taif", "Riyadh")) {
            String result = roads.shortestPath("Thuwal", dest)
                    .map(p -> String.join(" → ", p.vertices()) + " (" + p.weight() + " km)")
                    .orElse("unreachable");
            System.out.println("Thuwal to " + dest + ": " + result);
        }

        Task design = new Task("design", 8), code = new Task("code", 30), test = new Task("test", 12),
                docs = new Task("docs", 6), release = new Task("release", 2);
        Graph<Task> plan = new Graph<Task>()
                .addEdge(design, code, 0).addEdge(design, docs, 0)
                .addEdge(code, test, 0).addEdge(test, release, 0).addEdge(docs, release, 0);
        plan.topologicalOrder().ifPresentOrElse(
                order -> System.out.println("build order: " + order.stream().map(Task::name).toList()),
                () -> System.out.println("cycle!"));
        Graph<String> names = plan.mapVertices(t -> t.name() + "(" + t.hours() + "h)");
        System.out.println("mapped vertices: " + names.vertices());
        plan.addEdge(release, design, 0);
        System.out.println("after adding release → design: " + plan.topologicalOrder().map(List::toString).orElse("no order: the plan has a cycle"));
    }
}
```

**Generic data.** `Graph<V>` stores an adjacency map from each vertex to its outgoing `Edge<V>` records. Any type with sensible `equals` and `hashCode` works as a vertex, which is why records (`Task`) and strings are ideal. `LinkedHashMap` keeps insertion order so the output is reproducible.

**Fluent building.** `addVertex`, `addEdge` and `addBoth` return `this`, so a graph can be built in one expression. Because `new Graph<String>()` is the receiver of a chained call, the type argument is written explicitly; the diamond can't infer it there.

**BFS** uses an `ArrayDeque` as a queue; `Set.add` returns `false` for vertices already seen, which combines the test and the insert.

**Dijkstra.** A **local record** `Entry<T>` (declared inside the method) holds queue entries. The `PriorityQueue` always yields the closest unprocessed vertex. Instead of a decrease-key operation, a better distance just adds a new entry, and outdated ("stale") entries are skipped when polled. The path is rebuilt by following `prev` back from the target. Returning `Optional<Path<V>>` makes "unreachable" an explicit outcome (Riyadh has no roads in this graph).

**Kahn's topological sort** counts incoming edges, repeatedly takes vertices with none left, and decrements their successors. If a cycle exists, some vertices never reach in-degree zero, so the order is shorter than the vertex count and the method returns `Optional.empty()`.

**`mapVertices`** shows a generic method on a generic class with its own type parameter `R`, and PECS in the function type: it accepts functions that take any supertype of `V` and return any subtype of `R`. The `Graph<Task>` becomes a `Graph<String>` with the same edges.

**Extensions.** Add `Graph.undirected()` and connected components; implement A* with a heuristic `ToDoubleBiFunction<V, V>`; compute the critical path (longest path) of the task graph weighted by hours; make `Graph` implement `Iterable<V>`.
:::
