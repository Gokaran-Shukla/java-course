---
title: Classes and Objects
part: Part I · Foundations
focus: ★★★ Core
time: 9 h
summary: Classes as blueprints and objects on the heap; fields, constructors, this, constructor chaining and initialisation order; instance versus static members; references, null and NullPointerException; encapsulation with private fields and access modifiers; getters, validation and invariants; immutability and defensive copies; equals, hashCode and toString and their contracts; object identity versus equality; nested, inner, local and anonymous classes; garbage collection and reachability. Project: a bank-account system with an audit log and invariant checking.
---

A **class** describes a kind of object: what data each object holds (its **fields**) and what it can do (its **methods**). An **object** is one instance of a class, created with `new` and stored on the **heap**. Variables never contain objects, only **references** to them. This module builds the mental model every later module relies on: what is on the stack, what is on the heap, which references point where, and when an object becomes garbage.

## 5.1 Classes, fields and constructors

```java
class Point {
    double x;                          // fields: each Point object has its own x and y
    double y;

    Point(double x, double y) {        // constructor: same name as the class, no return type
        this.x = x;                    // this.x is the field; x is the parameter
        this.y = y;
    }

    Point() {
        this(0, 0);                    // constructor chaining: must be the first statement
    }

    double distanceTo(Point other) {   // instance method: has access to this object's fields
        double dx = x - other.x, dy = y - other.y;
        return Math.sqrt(dx * dx + dy * dy);
    }

    void moveBy(double dx, double dy) {
        x += dx;
        y += dy;
    }
}

class Main {
    public static void main(String[] args) {
        Point a = new Point(3, 4);
        Point origin = new Point();
        System.out.println(a.distanceTo(origin));
        a.moveBy(1, -1);
        System.out.println(a.x + ", " + a.y);
    }
}
```

- `new Point(3, 4)` allocates an object on the heap, sets its fields to default values (`0.0`), runs the constructor, and returns a reference to it.
- A **constructor** has the class's name and no return type. If you write no constructor at all, the compiler adds a no-argument **default constructor**; as soon as you write one, it doesn't.
- `this` is a reference to the current object. `this.x = x` assigns the parameter to the field of the same name. `this(...)` calls another constructor of the same class.
- An **instance method** such as `distanceTo` is called on an object (`a.distanceTo(origin)`) and can read and change that object's fields.

:::mem new Point(3, 4): the object lives on the heap, the variable holds a reference
```java
Point a = new Point(3, 4);
Point b = a;
b.moveBy(1, 0);
Point c = new Point(4, 4);
a = c;
b = null;
```
@ 1 | new allocates a Point on the heap; a holds a reference to it
stack main
  a : Point -> #p1 *
heap
  #p1 : Point = x=3.0 | y=4.0 *
@ 2 | b = a copies the reference: ONE object, two references
stack main
  a : Point -> #p1
  b : Point -> #p1 *
heap
  #p1 : Point = x=3.0 | y=4.0
@ 3 | moving through b changes the shared object, so a sees x = 4 too
stack main
  a : Point -> #p1
  b : Point -> #p1
heap
  #p1 : Point = x=4.0 * | y=4.0
@ 4 | a second, separate object with the same field values
stack main
  a : Point -> #p1
  b : Point -> #p1
  c : Point -> #p2 *
heap
  #p1 : Point = x=4.0 | y=4.0
  #p2 : Point = x=4.0 | y=4.0 *
@ 5 | a now refers to #p2; #p1 is still reachable through b
stack main
  a : Point -> #p2 *
  b : Point -> #p1
  c : Point -> #p2
heap
  #p1 : Point = x=4.0 | y=4.0
  #p2 : Point = x=4.0 | y=4.0
@ 6 | the last reference to #p1 is gone: it is unreachable, and the garbage collector may reclaim it
stack main
  a : Point -> #p2
  b : Point -> null *
  c : Point -> #p2
heap
  #p1 (garbage) : Point = x=4.0 | y=4.0
  #p2 : Point = x=4.0 | y=4.0
:::

:::quiz single
`Point p = new Point(1, 2); Point q = p; q.x = 10;` What is `p.x`?
- [ ] `1.0`
- [x] `10.0`
- [ ] It doesn't compile
- [ ] `0.0`
> `q = p` copies the reference, so both variables name the same object.
:::

:::quiz multi
Which statements are true?
- [x] If a class declares a constructor with parameters, it no longer gets a default no-argument constructor
- [x] `this(...)` must be the first statement of a constructor
- [ ] A constructor must declare `void` as its return type
- [x] Fields not set by the constructor keep their default values (0, false, null)
- [ ] `new` returns the object itself, which is copied into the variable
> A constructor has no return type at all. `new` returns a reference.
:::

## 5.2 Initialisation order, static members and constants

```java
class Counter {
    static int created = 0;                  // one per class, shared by all objects
    static final String KIND = "counter";    // a constant

    final int id;                            // must be assigned exactly once, in every constructor
    int value = 10;                          // field initialiser runs before the constructor body
    String label;

    {
        label = "counter #" + (created + 1); // instance initialiser block, also before the body
    }

    static {
        System.out.println("class Counter initialised");   // runs once, on first use
    }

    Counter() {
        created++;
        id = created;
        value += 5;                          // 10 from the initialiser, then 15
    }

    static int howMany() {                   // static method: no this, no instance fields
        return created;
    }
}

class Main {
    public static void main(String[] args) {
        System.out.println("before first use");
        Counter a = new Counter();
        Counter b = new Counter();
        System.out.println(a.id + " " + b.id + " " + a.value + " " + b.label);
        System.out.println(Counter.howMany() + " " + Counter.KIND);
    }
}
```

When `new Counter()` runs, the JVM:

1. loads and **initialises the class** if this is its first use: static field initialisers and `static` blocks run once, in source order;
2. allocates the object with all fields at their default values;
3. runs the constructor: first the superclass constructor (Module 6), then **instance field initialisers and initialiser blocks** in source order, then the rest of the constructor body.

**`static` members belong to the class**, not to any object: there is one `created` shared by all counters. Static methods have no `this`, so they can't read instance fields directly. Call them through the class name (`Counter.howMany()`).

A **`final` field** must be assigned exactly once by the end of every constructor; the compiler checks it. `static final` fields with constant values (`KIND`) are **compile-time constants**, conventionally written in `UPPER_SNAKE_CASE`.

:::quiz single
In a static method, which of these is a compile error?
- [ ] Calling another static method of the same class
- [ ] Reading a static field
- [x] Reading an instance field without an object reference
- [ ] Creating a new object of the class
> A static method runs without a current object, so there is no `this` whose fields it could read.
:::

:::exercise A unique-ID generator
Write class `Ticket` with a `static` counter so that each new ticket gets the next ID starting from 1000, a `final int id` and a `final String owner`, a constructor `Ticket(String owner)`, an instance method `id()` and a static method `issued()` returning how many tickets have been created. Reject a `null` or blank owner with `IllegalArgumentException` **without** consuming an ID.

```java starter
class Ticket {
    Ticket(String owner) {
    }

    int id() {
        return 0;
    }

    static int issued() {
        return 0;
    }
}
```

```java solution
class Ticket {
    private static int next = 1000;
    private static int count = 0;

    private final int id;
    private final String owner;

    Ticket(String owner) {
        if (owner == null || owner.isBlank()) {
            throw new IllegalArgumentException("owner required");
        }
        this.owner = owner.strip();
        this.id = next++;
        count++;
    }

    int id() {
        return id;
    }

    String owner() {
        return owner;
    }

    static int issued() {
        return count;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("first id", () -> new Ticket("Ada").id(), 1000);
        Check.eq("second id", () -> new Ticket("Grace").id(), 1001);
        Check.throwsEx("blank owner rejected", IllegalArgumentException.class, () -> new Ticket("  "));
        Check.throwsEx("null owner rejected", IllegalArgumentException.class, () -> new Ticket(null));
        Check.eq("rejected tickets don't use ids", () -> new Ticket("Linus").id(), 1002);
        Check.eq("issued()", () -> Ticket.issued(), 3);
        Check.done();
    }
}
```

**Line by line.** `next` and `count` are `static`: one copy for the class, shared by every ticket. Validation happens first, so a rejected owner throws before `next++` runs and the ID isn't used up. `next++` gives the current value and then increments. The `final` fields are assigned exactly once; the compiler would reject a constructor path that left one unassigned. Fields are `private` and read through methods, which is the subject of the next section.
:::

## 5.3 Encapsulation and access control

**Encapsulation** means hiding an object's fields and letting other code use it only through methods that preserve its **invariants** (rules that must always hold, such as "the balance is never negative").

| Modifier | Visible in the class | in the same package | in subclasses | everywhere |
|---|---|---|---|---|
| `private` | ✓ | | | |
| (none, "package-private") | ✓ | ✓ | | |
| `protected` | ✓ | ✓ | ✓ | |
| `public` | ✓ | ✓ | ✓ | ✓ |

```java
class Temperature {
    private double kelvin;                                 // hidden representation

    private Temperature(double kelvin) {
        if (kelvin < 0 || Double.isNaN(kelvin)) {
            throw new IllegalArgumentException("below absolute zero: " + kelvin + " K");
        }
        this.kelvin = kelvin;
    }

    static Temperature ofCelsius(double c) {               // static factory methods
        return new Temperature(c + 273.15);
    }

    static Temperature ofFahrenheit(double f) {
        return new Temperature((f - 32) * 5 / 9 + 273.15);
    }

    double celsius() {
        return kelvin - 273.15;
    }

    double fahrenheit() {
        return celsius() * 9 / 5 + 32;
    }

    void warmBy(double degrees) {
        Temperature checked = new Temperature(kelvin + degrees);   // reuse the validation
        kelvin = checked.kelvin;
    }

    @Override
    public String toString() {
        return String.format("%.2f °C", celsius());
    }
}

class Main {
    public static void main(String[] args) {
        Temperature t = Temperature.ofFahrenheit(98.6);
        System.out.println(t + " = " + t.fahrenheit() + " °F");
        t.warmBy(-10);
        System.out.println(t);
        try {
            Temperature.ofCelsius(-300);
        } catch (IllegalArgumentException e) {
            System.out.println(e.getMessage());
        }
    }
}
```

- The representation (Kelvin) is private, so it can change later (to Celsius, or a `long` of millikelvin) without breaking any caller.
- Every way of creating or changing a `Temperature` goes through the check, so an invalid temperature can never exist.
- **Static factory methods** such as `ofCelsius` have descriptive names, which constructors can't, and can return cached or subclass instances.
- Rule of thumb: make fields `private`, make classes and methods as inaccessible as possible, and widen access only when needed.

:::quiz single
Why make a field `private` and provide a method to change it, rather than making the field public?
- [ ] Private fields are faster to access
- [x] The class can check every change and keep its invariants, and can change its internal representation later
- [ ] Public fields can't be read by other classes
- [ ] Private fields use less memory
> Encapsulation is about control: the class is the only code that can put its fields into a given state.
:::

## 5.4 null and NullPointerException

A reference variable may hold **`null`**: "no object". Calling a method or reading a field through `null` throws `NullPointerException` (NPE), the most common exception in Java.

```java
import java.util.Objects;
import java.util.Optional;

class User {
    private final String name;
    private final String email;            // may be null: users without email

    User(String name, String email) {
        this.name = Objects.requireNonNull(name, "name");
        this.email = email;
    }

    Optional<String> email() {             // make "maybe absent" explicit in the type
        return Optional.ofNullable(email);
    }

    String domain() {
        return email().map(e -> e.substring(e.indexOf('@') + 1)).orElse("(none)");
    }
}

class Main {
    public static void main(String[] args) {
        User a = new User("Ada", "ada@example.org");
        User b = new User("Grace", null);
        System.out.println(a.domain() + " " + b.domain());
        System.out.println(b.email().isPresent() + " " + b.email().orElse("no email"));

        try {
            new User(null, "x@y.z");
        } catch (NullPointerException e) {
            System.out.println("NPE: " + e.getMessage());
        }

        String s = null;
        try {
            System.out.println(s.length());
        } catch (NullPointerException e) {
            System.out.println(e.getMessage());   // helpful NPE message (Java 14+)
        }
        System.out.println(Objects.requireNonNullElse(s, "default") + " " + Objects.toString(s, "?"));
    }
}
```

- `Objects.requireNonNull(x, "name")` fails **fast** with a clear message at the point where `null` entered, not later where it's used.
- Since Java 14, NPE messages say exactly what was null (`Cannot invoke "String.length()" because "<local4>" is null`).
- `Optional<T>` (Module 11) is a return type that says "there may be no value", forcing the caller to decide what to do. Don't use it for fields or parameters, and never return `null` from a method declared to return `Optional`.

:::quiz multi
Which of these throw `NullPointerException` when `s` is `null`?
- [x] `s.length()`
- [ ] `"abc".equals(s)`
- [x] `s.equals("abc")`
- [ ] `String t = s;`
- [x] `Objects.requireNonNull(s)`
- [ ] `System.out.println(s)`
> `println(null)` prints `null` (it uses `String.valueOf`). Copying a null reference is fine; dereferencing it isn't.
:::

## 5.5 equals, hashCode and toString

Every class inherits from `java.lang.Object`, whose `equals` compares **identity** (`==`), whose `hashCode` is an identity-based number, and whose `toString` prints `ClassName@hash`. For **value-like** classes, override all three.

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

final class Money {
    private final long cents;
    private final String currency;

    Money(long cents, String currency) {
        this.cents = cents;
        this.currency = Objects.requireNonNull(currency);
    }

    Money plus(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("currency mismatch");
        }
        return new Money(Math.addExact(cents, other.cents), currency);
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) {
            return true;
        }
        if (!(o instanceof Money m)) {               // pattern matching for instanceof (Java 16)
            return false;
        }
        return cents == m.cents && currency.equals(m.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(cents, currency);
    }

    @Override
    public String toString() {
        return String.format("%s %d.%02d", currency, cents / 100, Math.abs(cents % 100));
    }
}

class Main {
    public static void main(String[] args) {
        Money a = new Money(1050, "EUR");
        Money b = new Money(1050, "EUR");
        System.out.println(a == b);                  // false: two objects
        System.out.println(a.equals(b));             // true: same value
        Set<Money> set = new HashSet<>();
        set.add(a);
        System.out.println(set.contains(b));         // true only because hashCode is overridden too
        System.out.println(a.plus(new Money(275, "EUR")));
    }
}
```

**The `equals` contract** (from the `Object` documentation): reflexive (`x.equals(x)`), symmetric, transitive, consistent over time, and `x.equals(null)` is `false`.

**The `hashCode` contract:** objects that are `equal` **must** have the same hash code. Hash-based collections (`HashMap`, `HashSet`) first look in the bucket chosen by `hashCode` and only then call `equals`; if you override `equals` without `hashCode`, equal objects land in different buckets and `contains` fails. Unequal objects *may* share a hash code (a collision), which only costs speed.

**`@Override`** asks the compiler to check that the method really overrides one in a supertype. Without it, writing `equals(Money o)` would silently create an *overload* that collections never call.

Module 7's **records** generate correct `equals`, `hashCode` and `toString` automatically for data classes like this one.

:::quiz single
A class overrides `equals` but not `hashCode`. What goes wrong?
- [ ] The class doesn't compile
- [ ] `equals` stops working
- [x] Equal objects can have different hash codes, so `HashSet` and `HashMap` may fail to find them
- [ ] Nothing; `hashCode` is only used for printing
> The contract requires equal objects to have equal hash codes. Breaking it breaks every hash-based collection.
:::

:::exercise A Fraction value class
Write `final class Fraction` with private final `num` and `den` (both `long`) always kept in **lowest terms** with a positive denominator; constructor `Fraction(long num, long den)` throwing `ArithmeticException` for a zero denominator; methods `plus`, `times` returning new fractions; and correct `equals`, `hashCode` and `toString` (`"3/4"`, or `"2"` when the denominator is 1).

```java starter
final class Fraction {
    Fraction(long num, long den) {
    }

    Fraction plus(Fraction o) {
        return this;
    }

    Fraction times(Fraction o) {
        return this;
    }
}
```

```java solution
final class Fraction {
    private final long num;
    private final long den;

    Fraction(long num, long den) {
        if (den == 0) {
            throw new ArithmeticException("zero denominator");
        }
        if (den < 0) {
            num = -num;
            den = -den;
        }
        long g = gcd(Math.abs(num), den);
        this.num = num / g;
        this.den = den / g;
    }

    private static long gcd(long a, long b) {
        while (b != 0) {
            long t = a % b;
            a = b;
            b = t;
        }
        return a == 0 ? 1 : a;
    }

    Fraction plus(Fraction o) {
        return new Fraction(num * o.den + o.num * den, den * o.den);
    }

    Fraction times(Fraction o) {
        return new Fraction(num * o.num, den * o.den);
    }

    @Override
    public boolean equals(Object o) {
        return o instanceof Fraction f && num == f.num && den == f.den;
    }

    @Override
    public int hashCode() {
        return Long.hashCode(num) * 31 + Long.hashCode(den);
    }

    @Override
    public String toString() {
        return den == 1 ? Long.toString(num) : num + "/" + den;
    }
}
```

```java tests
import java.util.HashSet;
import java.util.Set;

class Main {
    public static void main(String[] args) {
        Check.eq("6/8 prints 3/4", () -> new Fraction(6, 8).toString(), "3/4");
        Check.eq("3/-6 prints -1/2", () -> new Fraction(3, -6).toString(), "-1/2");
        Check.eq("4/2 prints 2", () -> new Fraction(4, 2).toString(), "2");
        Check.eq("0/5 prints 0", () -> new Fraction(0, 5).toString(), "0");
        Check.throwsEx("x/0 throws", ArithmeticException.class, () -> new Fraction(1, 0));
        Check.eq("1/2 + 1/3", () -> new Fraction(1, 2).plus(new Fraction(1, 3)).toString(), "5/6");
        Check.eq("2/3 * 9/4", () -> new Fraction(2, 3).times(new Fraction(9, 4)).toString(), "3/2");
        Check.ok("1/2 equals 2/4", () -> new Fraction(1, 2).equals(new Fraction(2, 4)));
        Check.ok("equals rejects other types", () -> !new Fraction(1, 2).equals("1/2"));
        Check.ok("works in a HashSet", () -> { Set<Fraction> s = new HashSet<>(); s.add(new Fraction(1, 3)); return s.contains(new Fraction(2, 6)); });
        Check.done();
    }
}
```

**Line by line.** The constructor normalises before assigning the `final` fields: it moves any minus sign to the numerator and divides both parts by their greatest common divisor, so every fraction has exactly one representation. That makes `equals` a simple field comparison and keeps `hashCode` consistent with it. Euclid's algorithm in `gcd` repeatedly replaces `(a, b)` with `(b, a % b)`; the `a == 0 ? 1` case handles `0/den` (gcd 0 would divide by zero). `plus` and `times` return new objects: `Fraction` is immutable. `equals` uses a pattern (`o instanceof Fraction f`) that tests the type and binds `f` in one step, and returns `false` for `null` or other types.
:::

## 5.6 Immutability and defensive copies

An **immutable** object can't change after construction. `String`, `Integer`, `BigDecimal`, `LocalDate` and records with immutable components are immutable. Immutable objects are simple to reason about, safe to share between threads and safe as `HashMap` keys.

Recipe: make the class `final` (so no subclass can add mutable state), make all fields `private final`, provide no setters, and **copy mutable inputs and outputs** so no outside reference can reach your internal state.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

final class Polygon {
    private final double[] xs;
    private final List<String> tags;

    Polygon(double[] xs, List<String> tags) {
        this.xs = xs.clone();                  // defensive copy IN
        this.tags = List.copyOf(tags);         // unmodifiable copy
    }

    double[] xs() {
        return xs.clone();                     // defensive copy OUT
    }

    List<String> tags() {
        return tags;                           // already unmodifiable: safe to share
    }

    @Override
    public String toString() {
        return Arrays.toString(xs) + " " + tags;
    }
}

class Main {
    public static void main(String[] args) {
        double[] coords = {0, 1, 2};
        List<String> tags = new ArrayList<>(List.of("triangle"));
        Polygon p = new Polygon(coords, tags);
        coords[0] = 99;                        // caller changes its own array...
        tags.add("modified");
        p.xs()[1] = 42;                        // ...and the copy we handed out
        System.out.println(p);                 // unaffected
        try {
            p.tags().add("hack");
        } catch (UnsupportedOperationException e) {
            System.out.println("tags are read-only");
        }
    }
}
```

:::exercise An immutable time interval
Write `final class Interval` holding a start and end time in minutes since midnight (`int`, 0 ≤ start ≤ end ≤ 1440, otherwise `IllegalArgumentException`) with methods `length()`, `overlaps(Interval o)` (touching at an endpoint doesn't count), `intersection(Interval o)` (returning `null` if they don't overlap) and `shift(int minutes)` returning a new interval (which must also be valid). Include `equals`, `hashCode` and `toString` (`"09:00-10:30"`).

```java starter
final class Interval {
    Interval(int start, int end) {
    }

    int length() {
        return 0;
    }

    boolean overlaps(Interval o) {
        return false;
    }

    Interval intersection(Interval o) {
        return null;
    }

    Interval shift(int minutes) {
        return this;
    }
}
```

```java solution
final class Interval {
    private final int start;
    private final int end;

    Interval(int start, int end) {
        if (start < 0 || end > 1440 || start > end) {
            throw new IllegalArgumentException("invalid interval " + start + ".." + end);
        }
        this.start = start;
        this.end = end;
    }

    int length() {
        return end - start;
    }

    boolean overlaps(Interval o) {
        return start < o.end && o.start < end;
    }

    Interval intersection(Interval o) {
        return overlaps(o) ? new Interval(Math.max(start, o.start), Math.min(end, o.end)) : null;
    }

    Interval shift(int minutes) {
        return new Interval(start + minutes, end + minutes);
    }

    @Override
    public boolean equals(Object o) {
        return o instanceof Interval i && start == i.start && end == i.end;
    }

    @Override
    public int hashCode() {
        return 31 * start + end;
    }

    @Override
    public String toString() {
        return String.format("%02d:%02d-%02d:%02d", start / 60, start % 60, end / 60, end % 60);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Interval morning = new Interval(540, 630);
        Check.eq("toString", () -> morning.toString(), "09:00-10:30");
        Check.eq("length", () -> morning.length(), 90);
        Check.ok("overlaps", () -> morning.overlaps(new Interval(600, 700)));
        Check.ok("touching doesn't overlap", () -> !morning.overlaps(new Interval(630, 700)));
        Check.eq("intersection", () -> morning.intersection(new Interval(600, 700)), new Interval(600, 630));
        Check.ok("no intersection is null", () -> morning.intersection(new Interval(0, 60)) == null);
        Check.eq("shift", () -> morning.shift(60).toString(), "10:00-11:30");
        Check.ok("shift returns a new object", () -> morning.shift(0) != morning && morning.toString().equals("09:00-10:30"));
        Check.throwsEx("end before start", IllegalArgumentException.class, () -> new Interval(100, 50));
        Check.throwsEx("shift past midnight", IllegalArgumentException.class, () -> morning.shift(900));
        Check.done();
    }
}
```

**Line by line.** All validation lives in the constructor, and every method that produces an interval calls the constructor, so invalid intervals can never exist (`shift(900)` fails there). Two half-open intervals overlap exactly when each starts before the other ends; with strict `<`, intervals that only touch don't overlap. The intersection runs from the later start to the earlier end. `toString` uses `%02d` for zero-padded hours and minutes.
:::

## 5.7 Nested, inner, local and anonymous classes

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class Playlist {
    private final String name;
    private final List<Song> songs = new ArrayList<>();

    Playlist(String name) {
        this.name = name;
    }

    static class Song {                       // static nested class: no link to a Playlist
        final String title;
        final int seconds;

        Song(String title, int seconds) {
            this.title = title;
            this.seconds = seconds;
        }
    }

    class Cursor {                            // inner class: each Cursor belongs to a Playlist
        private int index = 0;

        boolean hasNext() {
            return index < songs.size();      // can read the outer object's fields
        }

        String next() {
            return name + ": " + songs.get(index++).title;
        }
    }

    void add(String title, int seconds) {
        songs.add(new Song(title, seconds));
    }

    Cursor cursor() {
        return new Cursor();                  // this.new Cursor()
    }

    int totalSeconds() {
        class Adder {                         // local class: visible only in this method
            int sum = 0;

            void add(Song s) {
                sum += s.seconds;
            }
        }
        Adder a = new Adder();
        songs.forEach(a::add);
        return a.sum;
    }

    List<Song> byLength() {
        List<Song> copy = new ArrayList<>(songs);
        copy.sort(new Comparator<Song>() {    // anonymous class (a lambda is shorter, Module 11)
            @Override
            public int compare(Song x, Song y) {
                return Integer.compare(x.seconds, y.seconds);
            }
        });
        return copy;
    }
}

class Main {
    public static void main(String[] args) {
        Playlist p = new Playlist("Focus");
        p.add("Clair de Lune", 302);
        p.add("Gymnopédie No. 1", 186);
        p.add("Spiegel im Spiegel", 480);
        Playlist.Cursor c = p.cursor();
        while (c.hasNext()) {
            System.out.println(c.next());
        }
        System.out.println(p.totalSeconds() + " s; shortest: " + p.byLength().get(0).title);
        Playlist.Song s = new Playlist.Song("Solo", 60);   // no Playlist needed
        System.out.println(s.title);
    }
}
```

| Kind | Declared | Has a reference to an outer instance? | Typical use |
|---|---|---|---|
| static nested | in a class, `static` | no | helper types that belong with the outer class (`Map.Entry`) |
| inner | in a class, not `static` | yes (`Outer.this`) | iterators and views over the outer object |
| local | inside a method | yes, if in an instance method; can use effectively final locals | small one-off helpers |
| anonymous | an expression `new T() { … }` | as for local | one-off implementations; mostly replaced by lambdas |

Prefer **static** nested classes unless you need the outer instance: an inner class silently keeps its outer object alive, which can cause memory leaks.

:::quiz single
Why does Effective Java advise "favour static member classes over non-static"?
- [ ] Static nested classes run faster
- [x] Each inner-class instance holds a hidden reference to its outer instance, wasting memory and possibly keeping the outer object from being garbage-collected
- [ ] Inner classes can't access private members of the outer class
- [ ] Static nested classes can be instantiated without `new`
> Both kinds can access the outer class's private members; only inner classes carry an implicit `Outer.this` reference.
:::

## 5.8 Object lifetime and garbage collection

Java has no `delete` or `free`. An object stays alive while it is **reachable**: when a chain of references leads to it from a **GC root** (local variables in active stack frames, static fields, and a few JVM internals). Once no such chain exists, the object is garbage, and the **garbage collector** reclaims its memory at some later time. Cycles of objects that reference each other but are unreachable from any root are collected too.

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    static final List<byte[]> CACHE = new ArrayList<>();      // a static field is a GC root

    static long usedMb() {
        Runtime rt = Runtime.getRuntime();
        return (rt.totalMemory() - rt.freeMemory()) >> 20;
    }

    public static void main(String[] args) {
        for (int i = 0; i < 200; i++) {
            byte[] temp = new byte[1 << 20];                  // 1 MB, garbage after each iteration
            temp[0] = 1;
        }
        System.out.println("after temporary allocations, roughly " + usedMb() + " MB in use");
        for (int i = 0; i < 50; i++) {
            CACHE.add(new byte[1 << 20]);                     // still reachable: can't be collected
        }
        System.gc();                                          // a hint only
        System.out.println("with 50 MB cached, roughly " + usedMb() + " MB in use");
        CACHE.clear();                                        // drop the references...
        System.gc();
        System.out.println("after clearing, roughly " + usedMb() + " MB in use");
    }
}
```

- You can't free an object, only make it unreachable. A **memory leak** in Java is an object that is still reachable but no longer needed: a growing static collection, a listener never removed, an inner-class instance holding its outer object.
- `System.gc()` is only a request. Never rely on finalisation for cleanup; release resources such as files and sockets explicitly with `try`-with-resources (Module 8).
- Module 21 explains how generational collectors (G1, ZGC) work and how to tune them.

:::quiz multi
Which objects are eligible for garbage collection?
- [x] An object referenced only by a local variable of a method that has returned
- [ ] An object referenced from a `static` field
- [x] Two objects that reference each other but that nothing else references
- [ ] An object referenced from an element of a reachable `ArrayList`
- [x] An object whose only reference was set to `null`
> Reachability from GC roots is all that matters; reference cycles don't keep objects alive.
:::

## Challenge questions

**1.** Two `Point` objects with the same coordinates are put in a `HashSet`, and `size()` is 2. What is missing, and what else might go wrong if `Point` is mutable?

:::answer Answer
`Point` doesn't override `equals` and `hashCode`, so the set uses identity. After adding both methods, a second problem appears if points are mutable: changing a point's coordinates *after* inserting it changes its hash code, so the set looks in the wrong bucket and can't find or remove it any more. Objects used as hash keys should be immutable, or at least not mutated while in the collection.
:::

**2.** Why can't a `static` method call an instance method directly, while an instance method can call a static method?

:::answer Answer
An instance method needs a receiver object (`this`) to run on. A static method is invoked on the class and has no `this`, so the compiler has no object to call the instance method on; it must be given one (`obj.method()`). An instance method can always call a static method because static methods need no receiver.
:::

**3.** A class `Cache` has `private final Map<String, String> data = new HashMap<>();` and a method `Map<String, String> data() { return data; }`. Is `Cache` immutable? How would you fix it?

:::answer Answer
No. `final` only means the `data` field always refers to the same map; the map itself can be modified, and the getter hands that mutable map to any caller. Fix it by copying the contents into an unmodifiable map (`Map.copyOf(source)`) in the constructor and returning that, or returning `Collections.unmodifiableMap(data)` if the class itself must still change it internally.
:::

## Module project: a bank-account system with an audit log

**Goal.** Model a small bank:

- `Account`: an ID, an owner and a balance in **cents** (`long`), with `deposit`, `withdraw` and an **audit log** of transactions. Invariants: the balance is never negative and always equals the sum of the logged transactions.
- `Transaction`: immutable, with a sequence number, a kind, an amount and the resulting balance.
- `Bank`: creates accounts with unique IDs, finds them by ID, and performs **atomic transfers** (either both sides change or neither does).

Process commands from standard input (`open`, `deposit`, `withdraw`, `transfer`, `statement`), report errors without crashing, and verify every account's invariant at the end.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Scanner;

final class Transaction {
    private final int seq;
    private final String kind;
    private final long amount;          // signed: + for money in, - for money out
    private final long balanceAfter;

    Transaction(int seq, String kind, long amount, long balanceAfter) {
        this.seq = seq;
        this.kind = kind;
        this.amount = amount;
        this.balanceAfter = balanceAfter;
    }

    long amount() {
        return amount;
    }

    @Override
    public String toString() {
        return String.format("#%-3d %-12s %12s  balance %12s", seq, kind, Bank.fmt(amount), Bank.fmt(balanceAfter));
    }
}

final class Account {
    private final String id;
    private final String owner;
    private long balance;
    private final List<Transaction> log = new ArrayList<>();

    Account(String id, String owner) {
        this.id = id;
        this.owner = owner;
    }

    String id() {
        return id;
    }

    long balance() {
        return balance;
    }

    void deposit(long cents, String kind) {
        if (cents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        balance = Math.addExact(balance, cents);
        log.add(new Transaction(log.size() + 1, kind, cents, balance));
    }

    void withdraw(long cents, String kind) {
        if (cents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (cents > balance) {
            throw new IllegalStateException("insufficient funds in " + id + ": balance " + Bank.fmt(balance));
        }
        balance -= cents;
        log.add(new Transaction(log.size() + 1, kind, -cents, balance));
    }

    boolean invariantHolds() {
        long sum = 0;
        for (Transaction t : log) {
            sum += t.amount();
        }
        return balance >= 0 && sum == balance;
    }

    void printStatement() {
        System.out.println("Statement for " + id + " (" + owner + ")");
        for (Transaction t : log) {
            System.out.println("  " + t);
        }
    }
}

final class Bank {
    private final Map<String, Account> accounts = new LinkedHashMap<>();
    private int nextId = 1;

    static String fmt(long cents) {
        String sign = cents < 0 ? "-" : "";
        long a = Math.abs(cents);
        return String.format("%s%d.%02d", sign, a / 100, a % 100);
    }

    static long parseCents(String text) {
        java.math.BigDecimal d = new java.math.BigDecimal(text);
        try {
            return d.movePointRight(2).longValueExact();
        } catch (ArithmeticException e) {
            throw new IllegalArgumentException("amounts have at most 2 decimal places: " + text);
        }
    }

    Account open(String owner) {
        String id = String.format("AC%04d", nextId++);
        Account a = new Account(id, owner);
        accounts.put(id, a);
        return a;
    }

    Account find(String id) {
        Account a = accounts.get(id);
        if (a == null) {
            throw new IllegalArgumentException("no such account: " + id);
        }
        return a;
    }

    void transfer(String from, String to, long cents) {
        Account src = find(from), dst = find(to);
        if (src == dst) {
            throw new IllegalArgumentException("cannot transfer to the same account");
        }
        src.withdraw(cents, "transfer out");   // may throw: then nothing has changed
        dst.deposit(cents, "transfer in");     // can't fail: amount already validated
    }

    Iterable<Account> all() {
        return accounts.values();
    }
}

class Main {
    public static void main(String[] args) {
        Bank bank = new Bank();
        Scanner in = new Scanner(System.in);
        while (in.hasNextLine()) {
            String line = in.nextLine().strip();
            if (line.isEmpty() || line.startsWith("#")) {
                continue;
            }
            String[] w = line.split("\\s+");
            try {
                switch (w[0]) {
                    case "open" -> System.out.println("opened " + bank.open(w[1]).id() + " for " + w[1]);
                    case "deposit" -> bank.find(w[1]).deposit(Bank.parseCents(w[2]), "deposit");
                    case "withdraw" -> bank.find(w[1]).withdraw(Bank.parseCents(w[2]), "withdrawal");
                    case "transfer" -> bank.transfer(w[1], w[2], Bank.parseCents(w[3]));
                    case "statement" -> bank.find(w[1]).printStatement();
                    default -> System.out.println("unknown command: " + w[0]);
                }
            } catch (IllegalArgumentException | IllegalStateException | ArithmeticException e) {
                System.out.println("error in '" + line + "': " + e.getMessage());
            } catch (ArrayIndexOutOfBoundsException e) {
                System.out.println("error in '" + line + "': missing argument");
            }
        }
        for (Account a : bank.all()) {
            System.out.printf("%s balance %s, invariant %s%n", a.id(), Bank.fmt(a.balance()), a.invariantHolds() ? "OK" : "BROKEN");
        }
    }
}
```

```stdin
open Ada
open Grace
deposit AC0001 250.00
deposit AC0002 80.5
withdraw AC0001 30.25
transfer AC0001 AC0002 100
transfer AC0002 AC0001 500
withdraw AC0001 -5
deposit AC0003 10
deposit AC0001 1.005
transfer AC0001
statement AC0001
statement AC0002
```

**`Transaction`** is immutable: all fields are `private final`, set once, with no setters. Amounts are signed so that a balance can be rebuilt by summing the log, which is what the invariant check does.

**`Account`** keeps `balance` private. The only ways to change it are `deposit` and `withdraw`, which validate the amount, update the balance and append to the log together, so the invariant "balance = sum of log" can't be broken from outside. `Math.addExact` guards against overflow. Insufficient funds throw `IllegalStateException` ("the object's state doesn't allow this") and invalid amounts `IllegalArgumentException`.

**Money as cents.** `parseCents` goes through `BigDecimal`: `movePointRight(2)` turns `"80.5"` into `8050` exactly, and `longValueExact` throws `ArithmeticException` for fractions of a cent such as `1.005`; `parseCents` turns that into an `IllegalArgumentException` with a message a user understands. (A non-numeric amount makes the `BigDecimal` constructor throw `NumberFormatException`, a subclass of `IllegalArgumentException`.)

**`Bank.transfer`** withdraws first. If the withdrawal throws (unknown account, insufficient funds), nothing has changed; if it succeeds, the deposit can't fail because the amount was already validated. That ordering makes the transfer atomic without any rollback code. (With several threads, Module 23's locks would be needed too.)

**`LinkedHashMap`** keeps accounts in opening order for the final report (Module 10). `find` turns a missing ID into a clear exception instead of letting `null` escape.

**The command loop** catches the expected exceptions per line, so one bad command doesn't stop the program; `multi-catch` (`A | B | C`) handles several exception types with one block (Module 8).

**Extensions.** Add interest accounts with a monthly rate (Module 6's inheritance); add overdraft limits; store the log in a file and replay it on start-up (Module 14); make transfers thread-safe and test them with many concurrent threads (Module 23).
:::
