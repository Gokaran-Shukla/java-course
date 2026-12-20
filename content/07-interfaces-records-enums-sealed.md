---
title: Interfaces, Records, Enums and Sealed Types
part: Part II · Object-Oriented and Typed Design
focus: ★★★ Core
time: 10 h
summary: Interfaces as contracts; implementing several interfaces; default, static and private interface methods and the rules for conflicting defaults; functional interfaces; Comparable and Comparator; records for immutable data, compact constructors and validation; enums with fields, methods, constant-specific bodies, EnumSet and EnumMap; sealed classes and interfaces; pattern matching with instanceof, switch patterns, record deconstruction patterns, guards and exhaustiveness; algebraic data types and data-oriented programming. Project: an expression evaluator and simplifier built from sealed records.
---

Modern Java offers a precise vocabulary for modelling data and behaviour. **Interfaces** describe what a type can *do*. **Records** describe plain immutable *data* in one line. **Enums** describe a fixed set of *constants*. **Sealed** types say "a value is exactly one of these kinds", and **pattern matching** lets `switch` take such values apart safely, with the compiler checking that every case is handled. Together they support a style called **data-oriented programming**, which is often clearer than deep class hierarchies.

## 7.1 Interfaces: contracts a class promises to fulfil

```java
interface Drawable {
    void draw();                                       // implicitly public abstract
}

interface Resizable {
    void resize(double factor);

    double MAX_FACTOR = 10;                            // implicitly public static final
}

class Icon implements Drawable, Resizable {            // a class can implement many interfaces
    private double size = 16;

    @Override
    public void draw() {
        System.out.println("icon of size " + size);
    }

    @Override
    public void resize(double factor) {
        if (factor <= 0 || factor > MAX_FACTOR) {
            throw new IllegalArgumentException("bad factor " + factor);
        }
        size *= factor;
    }
}

class Label implements Drawable {
    private final String text;

    Label(String text) {
        this.text = text;
    }

    @Override
    public void draw() {
        System.out.println("label: " + text);
    }
}

class Main {
    static void drawAll(Drawable... items) {            // works for any Drawable
        for (Drawable d : items) {
            d.draw();
        }
    }

    public static void main(String[] args) {
        Icon icon = new Icon();
        icon.resize(2);
        drawAll(icon, new Label("Save"), () -> System.out.println("a lambda is a Drawable too"));
        Resizable r = icon;                             // the same object, seen through another interface
        r.resize(0.5);
        icon.draw();
    }
}
```

- An **interface** declares methods without (necessarily) implementing them. A class `implements` it and must provide every abstract method, or be declared abstract itself.
- Interface methods are `public` by default, so implementations must be `public` too. Fields in interfaces are always `public static final` constants.
- A class extends at most one class but may implement **any number of interfaces**: an `Icon` is both `Drawable` and `Resizable`.
- An interface with exactly one abstract method is a **functional interface**, and a lambda can implement it (Module 11), as the third argument to `drawAll` shows.
- **Program to interfaces:** declare variables and parameters with interface types (`List`, `Drawable`), so any implementation can be substituted.

:::quiz multi
Which statements about interfaces are true?
- [x] A class can implement several interfaces
- [x] Fields declared in an interface are `public static final`
- [ ] An interface can have instance fields that each implementing object stores
- [x] A method implementing an interface method must be `public`
- [ ] You can write `new Drawable()` to create an instance of an interface
> Interfaces have no instance state and can't be instantiated directly (an anonymous class or lambda creates an implementing object).
:::

## 7.2 Default, static and private methods

Since Java 8, interfaces can contain **code**: `default` methods (inherited by implementing classes, which may override them), `static` methods (utilities called through the interface name), and since Java 9 `private` methods shared by the others.

```java
interface Greeter {
    String name();

    default String greet() {                    // implementations get this for free
        return "Hello, " + decorate(name());
    }

    default String greetLoudly() {
        return greet().toUpperCase() + "!";
    }

    private String decorate(String n) {         // helper, not part of the API
        return "*" + n + "*";
    }

    static Greeter of(String n) {               // factory
        return () -> n;
    }
}

interface Polite {
    default String greet() {
        return "Good day";
    }
}

class Butler implements Greeter, Polite {
    @Override
    public String name() {
        return "Jeeves";
    }

    @Override
    public String greet() {                     // conflict: Greeter.greet vs Polite.greet
        return Polite.super.greet() + ". " + Greeter.super.greet();
    }
}

class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.of("Ada").greet());
        System.out.println(Greeter.of("Ada").greetLoudly());
        System.out.println(new Butler().greet());
    }
}
```

**Resolving conflicts between default methods:**

1. **Classes win:** a method declared in the class or inherited from a superclass beats any interface default.
2. **More specific interfaces win:** if `B extends A` and both provide a default, `B`'s is used.
3. Otherwise the class **must** override the method, and can call a particular version with `InterfaceName.super.method()`.

Default methods let interfaces **evolve**: Java 8 added `forEach`, `stream` and `removeIf` to `Collection` without breaking every implementation in existence.

:::quiz single
A class inherits `void hello()` from its superclass and a default `hello()` from an interface it implements. Which runs?
- [x] The superclass's method: class methods take priority over interface defaults
- [ ] The interface's default method
- [ ] Compile error: ambiguous
- [ ] Both, superclass first
> Rule 1, "classes win", ensures adding a default method to an interface can't change the behaviour of existing classes that already had the method.
:::

## 7.3 Comparable and Comparator

Two interfaces define ordering. **`Comparable<T>`** gives a class its *natural order* via `compareTo`; **`Comparator<T>`** is a separate object describing *an* order, and can be built and combined from small pieces.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class Version implements Comparable<Version> {
    final int major, minor, patch;

    Version(String s) {
        String[] p = s.split("\\.");
        major = Integer.parseInt(p[0]);
        minor = p.length > 1 ? Integer.parseInt(p[1]) : 0;
        patch = p.length > 2 ? Integer.parseInt(p[2]) : 0;
    }

    @Override
    public int compareTo(Version o) {               // negative, zero or positive
        if (major != o.major) {
            return Integer.compare(major, o.major);
        }
        if (minor != o.minor) {
            return Integer.compare(minor, o.minor);
        }
        return Integer.compare(patch, o.patch);
    }

    @Override
    public String toString() {
        return major + "." + minor + "." + patch;
    }
}

class Main {
    record Person(String name, int age, String city) {}

    public static void main(String[] args) {
        List<Version> vs = new ArrayList<>();
        for (String s : new String[] {"1.10", "1.2.3", "1.2", "0.9.9", "2"}) {
            vs.add(new Version(s));
        }
        vs.sort(null);                                  // null = natural order (Comparable)
        System.out.println(vs);

        List<Person> people = new ArrayList<>(List.of(
                new Person("Ada", 36, "London"), new Person("Alan", 41, "Wilmslow"),
                new Person("Grace", 85, "Arlington"), new Person("Linus", 36, "Portland")));
        people.sort(Comparator.comparingInt(Person::age)
                .thenComparing(Person::name, Comparator.reverseOrder()));
        people.forEach(p -> System.out.println(p.age() + " " + p.name()));
        System.out.println(people.stream().max(Comparator.comparing(p -> p.city().length())).get().city());
    }
}
```

- `compareTo` must be **consistent**: antisymmetric (`sgn(a.compareTo(b)) == -sgn(b.compareTo(a))`), transitive, and ideally consistent with `equals`.
- **Never compare by subtraction** (`return a - b;`): it overflows for large values of opposite sign. Use `Integer.compare`.
- `Comparator.comparing(keyExtractor)`, `comparingInt`, `thenComparing`, `reversed()`, `reverseOrder()` and `nullsFirst` build orderings declaratively; `Person::age` is a **method reference** (Module 11).
- The `record` declared inside `Main` is explained next.

:::exercise Sorting with comparators
Write `static List<String> sortWords(List<String> words)` in class `Sorter` that returns a **new** list sorted by length (shortest first), then case-insensitively alphabetically, then by natural order (so `"Apple"` comes before `"apple"`). Don't modify the input list.

```java starter
import java.util.List;

class Sorter {
    static List<String> sortWords(List<String> words) {
        return words;
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class Sorter {
    static List<String> sortWords(List<String> words) {
        List<String> copy = new ArrayList<>(words);
        copy.sort(Comparator.comparingInt(String::length)
                .thenComparing(String.CASE_INSENSITIVE_ORDER)
                .thenComparing(Comparator.naturalOrder()));
        return copy;
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("by length, then alphabetically", () -> Sorter.sortWords(List.of("pear", "fig", "banana", "kiwi", "Fig")), List.of("Fig", "fig", "kiwi", "pear", "banana"));
        Check.eq("case-insensitive before natural", () -> Sorter.sortWords(List.of("bb", "Ab", "aa", "AB")), List.of("aa", "AB", "Ab", "bb"));
        Check.eq("empty list", () -> Sorter.sortWords(List.of()), List.of());
        Check.ok("input not modified", () -> { List<String> in = new ArrayList<>(List.of("bbb", "a")); Sorter.sortWords(in); return in.get(0).equals("bbb"); });
        Check.done();
    }
}
```

**Line by line.** `new ArrayList<>(words)` copies the input, so the caller's list (which may even be unmodifiable, like `List.of`) is untouched. The comparator is a chain: `comparingInt(String::length)` compares lengths; when they tie, `thenComparing(String.CASE_INSENSITIVE_ORDER)` compares ignoring case; when *that* ties (`"Fig"` vs `"fig"`), natural order puts uppercase first because `'F'` (70) < `'f'` (102). `List.sort` is stable, but an explicit tie-breaker makes the result independent of input order.
:::

## 7.4 Records: immutable data in one line

A **record** (Java 16) is a class whose purpose is to carry data. From one line, the compiler generates private final fields, a constructor, accessor methods, and correct `equals`, `hashCode` and `toString`.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record Point(double x, double y) {
    static final Point ORIGIN = new Point(0, 0);         // static members are allowed

    Point {                                               // compact constructor: validate / normalise
        if (Double.isNaN(x) || Double.isNaN(y)) {
            throw new IllegalArgumentException("NaN coordinate");
        }
        if (x == 0.0) {
            x = 0.0;                                      // turn -0.0 into 0.0 so equals behaves
        }
        if (y == 0.0) {
            y = 0.0;
        }
    }

    double distanceTo(Point o) {                          // ordinary methods are allowed
        return Math.hypot(x - o.x, y - o.y);
    }

    Point withX(double newX) {                            // "wither": records are immutable
        return new Point(newX, y);
    }
}

record Range(int lo, int hi) {
    Range {
        if (lo > hi) {
            throw new IllegalArgumentException("lo > hi: " + lo + " > " + hi);
        }
    }

    Range(int single) {                                   // extra constructors must delegate
        this(single, single);
    }
}

record Team(String name, List<String> members) {
    Team {
        members = List.copyOf(members);                   // defensive, unmodifiable copy
    }
}

class Main {
    public static void main(String[] args) {
        Point p = new Point(3, 4);
        System.out.println(p + " x=" + p.x() + " dist=" + p.distanceTo(Point.ORIGIN));
        System.out.println(p.equals(new Point(3, 4)) + " " + p.withX(-0.0).equals(new Point(0, 4)));
        Set<Point> set = new HashSet<>(List.of(p, new Point(3, 4), new Point(1, 1)));
        System.out.println(set.size());
        System.out.println(new Range(5) + " " + new Range(1, 9));
        try {
            new Range(9, 1);
        } catch (IllegalArgumentException e) {
            System.out.println(e.getMessage());
        }
        Team t = new Team("core", new java.util.ArrayList<>(List.of("Ada", "Linus")));
        System.out.println(t);
    }
}
```

- The **components** (`x`, `y`) become `private final` fields with accessors named `x()` and `y()` (not `getX()`).
- The **compact constructor** (`Point { … }`) runs before the fields are assigned and can validate or reassign the *parameters*.
- Records are implicitly `final`, can't extend a class (they extend `java.lang.Record`), and can't declare instance fields beyond their components. They **can** implement interfaces, have static members, methods, and nested types.
- Records are **shallowly** immutable: a `List` component is still mutable unless you copy it, as `Team` does.
- Use records for data transfer objects, keys, results with several values, and the cases of sealed hierarchies.

:::quiz multi
What does the compiler generate for `record Pair(String a, int b) {}`?
- [x] `private final` fields `a` and `b`
- [x] Accessor methods `a()` and `b()`
- [ ] Setter methods `setA` and `setB`
- [x] `equals`, `hashCode` and `toString` based on the components
- [ ] A no-argument constructor
> The only generated constructor is the canonical one, taking all components. Records have no setters.
:::

:::exercise A validated record
Write `record Email(String local, String domain)` with a compact constructor that rejects `null` or blank parts and any `@` in either part (`IllegalArgumentException`), and lowercases the domain. Add a static factory `parse(String s)` that splits at the **last** `@`, and an instance method `address()` returning `local@domain`.

```java starter
record Email(String local, String domain) {
}
```

```java solution
record Email(String local, String domain) {
    Email {
        if (local == null || local.isBlank() || domain == null || domain.isBlank()) {
            throw new IllegalArgumentException("missing part");
        }
        if (local.contains("@") || domain.contains("@")) {
            throw new IllegalArgumentException("'@' inside a part");
        }
        domain = domain.toLowerCase();
    }

    static Email parse(String s) {
        int at = s.lastIndexOf('@');
        if (at < 0) {
            throw new IllegalArgumentException("no '@' in " + s);
        }
        return new Email(s.substring(0, at), s.substring(at + 1));
    }

    String address() {
        return local + "@" + domain;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("parse and print", () -> Email.parse("Ada.Lovelace@Example.ORG").address(), "Ada.Lovelace@example.org");
        Check.eq("components", () -> Email.parse("x@y.z").local(), "x");
        Check.ok("domain lowercased in equals", () -> new Email("a", "B.com").equals(new Email("a", "b.com")));
        Check.throwsEx("no @", IllegalArgumentException.class, () -> Email.parse("nobody"));
        Check.throwsEx("two @", IllegalArgumentException.class, () -> Email.parse("a@b@c.com"));
        Check.throwsEx("empty local", IllegalArgumentException.class, () -> Email.parse("@c.com"));
        Check.throwsEx("null domain", IllegalArgumentException.class, () -> new Email("a", null));
        Check.done();
    }
}
```

**Line by line.** The compact constructor validates the parameters and then reassigns `domain`; the compiler assigns the (possibly modified) parameters to the fields at the end. Every way of creating an `Email`, including `parse`, goes through it, so no invalid `Email` can exist. Splitting at the *last* `@` means `"a@b@c.com"` becomes local `"a@b"`, which the constructor then rejects. Because the domain is normalised before the fields are set, the generated `equals` treats `B.com` and `b.com` as equal.
:::

## 7.5 Enums: a fixed set of constants with behaviour

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

enum Planet {
    MERCURY(3.303e23, 2.4397e6), EARTH(5.976e24, 6.37814e6), JUPITER(1.9e27, 7.1492e7);

    static final double G = 6.67300e-11;
    private final double mass;          // kg
    private final double radius;        // m

    Planet(double mass, double radius) {    // enum constructors are implicitly private
        this.mass = mass;
        this.radius = radius;
    }

    double surfaceGravity() {
        return G * mass / (radius * radius);
    }
}

enum Op {
    ADD("+") {
        int apply(int a, int b) { return a + b; }
    },
    SUB("-") {
        int apply(int a, int b) { return a - b; }
    },
    MUL("*") {
        int apply(int a, int b) { return a * b; }
    };

    final String symbol;

    Op(String symbol) {
        this.symbol = symbol;
    }

    abstract int apply(int a, int b);       // each constant provides its own body
}

enum Day { MON, TUE, WED, THU, FRI, SAT, SUN }

class Main {
    public static void main(String[] args) {
        for (Planet p : Planet.values()) {
            System.out.printf("%-8s g = %5.2f m/s², ordinal %d%n", p, p.surfaceGravity(), p.ordinal());
        }
        for (Op op : Op.values()) {
            System.out.println("7 " + op.symbol + " 3 = " + op.apply(7, 3));
        }
        Day d = Day.valueOf("SAT");
        String kind = switch (d) {
            case SAT, SUN -> "weekend";
            case MON, TUE, WED, THU, FRI -> "weekday";       // exhaustive: no default needed
        };
        System.out.println(d + " is a " + kind + "; compareTo(FRI) = " + d.compareTo(Day.FRI));

        Set<Day> weekend = EnumSet.of(Day.SAT, Day.SUN);
        Set<Day> workdays = EnumSet.complementOf(EnumSet.copyOf(weekend));
        Map<Day, Integer> hours = new EnumMap<>(Day.class);
        for (Day w : workdays) {
            hours.put(w, 8);
        }
        hours.put(Day.FRI, 6);
        System.out.println(workdays + " " + hours);
    }
}
```

- An `enum` is a class with a fixed set of instances, created once when the class is initialised. Compare enum values with `==`; it is safe and fast.
- Enums can have fields, constructors (always private), methods, and **constant-specific bodies** that override an abstract method per constant.
- Every enum has `values()`, `valueOf(String)`, `name()`, `ordinal()` and a natural order (declaration order). Don't persist `ordinal()`: reordering constants changes it.
- A `switch` over an enum can be **exhaustive** without `default`; if someone later adds a constant, the switch expression stops compiling, pointing at every place that must handle it.
- **`EnumSet`** (a bit vector) and **`EnumMap`** (an array indexed by ordinal) are the fastest sets and maps for enum keys.
- An enum with a single constant (`enum Registry { INSTANCE; … }`) is the simplest correct **singleton**.

:::quiz single
Why is `switch (day) { case SAT, SUN -> …; case MON, TUE, WED, THU, FRI -> …; }` as a switch *expression* better than one with a `default` branch?
- [ ] It runs faster
- [x] If a new constant is added to the enum, the compiler reports the switch as no longer exhaustive
- [ ] `default` isn't allowed with enums
- [ ] It's the only way to switch on an enum
> With `default`, a new constant silently falls into the default branch. Exhaustiveness checking turns that into a compile error you can't miss.
:::

:::exercise Traffic-light state machine
Write `enum Light` with constants `RED`, `GREEN`, `AMBER`, each holding its duration in seconds (30, 25, 5), a method `next()` returning the following state (RED → GREEN → AMBER → RED) using a switch expression, and a static method `stateAt(int seconds)` returning the light shown `seconds` after a cycle starts at `RED` (the cycle repeats every 60 s).

```java starter
enum Light {
    RED, GREEN, AMBER;

    Light next() {
        return this;
    }

    static Light stateAt(int seconds) {
        return RED;
    }
}
```

```java solution
enum Light {
    RED(30), GREEN(25), AMBER(5);

    final int seconds;

    Light(int seconds) {
        this.seconds = seconds;
    }

    Light next() {
        return switch (this) {
            case RED -> GREEN;
            case GREEN -> AMBER;
            case AMBER -> RED;
        };
    }

    static int cycle() {
        int total = 0;
        for (Light l : values()) {
            total += l.seconds;
        }
        return total;
    }

    static Light stateAt(int seconds) {
        int t = Math.floorMod(seconds, cycle());
        Light l = RED;
        while (t >= l.seconds) {
            t -= l.seconds;
            l = l.next();
        }
        return l;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("RED.next()", () -> Light.RED.next(), Light.GREEN);
        Check.eq("AMBER.next()", () -> Light.AMBER.next(), Light.RED);
        Check.eq("stateAt(0)", () -> Light.stateAt(0), Light.RED);
        Check.eq("stateAt(29)", () -> Light.stateAt(29), Light.RED);
        Check.eq("stateAt(30)", () -> Light.stateAt(30), Light.GREEN);
        Check.eq("stateAt(57)", () -> Light.stateAt(57), Light.AMBER);
        Check.eq("stateAt(60) wraps", () -> Light.stateAt(60), Light.RED);
        Check.eq("stateAt(3600 + 31)", () -> Light.stateAt(3631), Light.GREEN);
        Check.done();
    }
}
```

**Line by line.** Each constant passes its duration to the private constructor. `next()` switches on `this`; because it is an exhaustive switch expression over the enum, adding a fourth light without updating it is a compile error. `cycle()` sums the durations, so changing a duration needs no other edits. `stateAt` reduces the time into one cycle with `floorMod`, then walks through the states, subtracting each duration until the remaining time falls inside the current one.
:::

## 7.6 Sealed classes and interfaces

A **sealed** type (Java 17) lists exactly which classes may extend or implement it. Every permitted subclass must be `final`, `sealed` itself, or explicitly `non-sealed`.

```java
sealed interface Shape permits Circle, Square, Rectangle {}

record Circle(double r) implements Shape {}

record Square(double side) implements Shape {}

record Rectangle(double w, double h) implements Shape {}

sealed abstract class Account permits Checking, Savings {
    final long cents;

    Account(long cents) {
        this.cents = cents;
    }
}

final class Checking extends Account {
    Checking(long cents) {
        super(cents);
    }
}

non-sealed class Savings extends Account {      // anyone may extend Savings
    Savings(long cents) {
        super(cents);
    }
}

class Main {
    static double area(Shape s) {
        return switch (s) {                     // exhaustive: the compiler knows all Shapes
            case Circle c -> Math.PI * c.r() * c.r();
            case Square q -> q.side() * q.side();
            case Rectangle r -> r.w() * r.h();
        };
    }

    public static void main(String[] args) {
        Shape[] shapes = {new Circle(1), new Square(2), new Rectangle(2, 3)};
        for (Shape s : shapes) {
            System.out.printf("%s -> %.3f%n", s, area(s));
        }
        Account a = new Savings(1000);
        System.out.println(a instanceof Savings);
    }
}
```

Sealing serves two purposes:

1. **Modelling:** it states that a `Shape` is *exactly* a circle, square or rectangle; nothing else can appear later from another library.
2. **Exhaustiveness:** a `switch` over a sealed type needs no `default`, and adding a fourth shape makes every non-exhaustive switch a compile error.

A sealed interface whose permitted subtypes are records is an **algebraic data type** (a "sum of products"): a value is *one of* several cases, and each case is a *tuple* of named fields. Languages such as Haskell, OCaml, Rust and Scala have long used this style; Java now supports it natively.

:::quiz multi
Which statements about `sealed interface Shape permits Circle, Square {}` are true?
- [x] Only `Circle` and `Square` may implement `Shape` directly
- [x] Each of them must be `final`, `sealed` or `non-sealed`
- [x] A `switch` over a `Shape` covering `Circle` and `Square` needs no `default`
- [ ] `Circle` and `Square` must be records
- [ ] Sealed types can't have methods
> Records are implicitly `final`, which is why they fit sealed hierarchies so neatly, but ordinary final classes work too.
:::

## 7.7 Pattern matching: instanceof, switch, records and guards

Patterns test a value's shape and extract parts of it in one step.

```java
sealed interface Json permits JNull, JBool, JNum, JStr, JArr, JObj {}

record JNull() implements Json {}

record JBool(boolean value) implements Json {}

record JNum(double value) implements Json {}

record JStr(String value) implements Json {}

record JArr(java.util.List<Json> items) implements Json {}

record JObj(java.util.Map<String, Json> fields) implements Json {}

class Main {
    static String render(Json j) {
        return switch (j) {
            case JNull n -> "null";
            case JBool(boolean b) -> String.valueOf(b);                    // record pattern
            case JNum(double d) when d == Math.rint(d) && Math.abs(d) < 1e15 -> String.valueOf((long) d);  // guard
            case JNum(double d) -> String.valueOf(d);
            case JStr(String s) -> '"' + s.replace("\\", "\\\\").replace("\"", "\\\"") + '"';
            case JArr(var items) -> {
                StringBuilder sb = new StringBuilder("[");
                for (int i = 0; i < items.size(); i++) {
                    sb.append(i > 0 ? "," : "").append(render(items.get(i)));
                }
                yield sb.append(']').toString();
            }
            case JObj(var fields) -> {
                StringBuilder sb = new StringBuilder("{");
                fields.forEach((k, v) -> sb.append(sb.length() > 1 ? "," : "").append('"').append(k).append("\":").append(render(v)));
                yield sb.append('}').toString();
            }
        };
    }

    static String classify(Object o) {
        return switch (o) {
            case null -> "null!";                                          // switch can handle null
            case Integer i when i < 0 -> "negative int " + i;
            case Integer i -> "int " + i;
            case String s when s.isBlank() -> "blank string";
            case String s -> "string of length " + s.length();
            case int[] arr -> "int array of " + arr.length;
            default -> "something else: " + o.getClass().getSimpleName();
        };
    }

    public static void main(String[] args) {
        var map = new java.util.LinkedHashMap<String, Json>();
        map.put("name", new JStr("Ada \"Countess\" Lovelace"));
        map.put("born", new JNum(1815));
        map.put("ratio", new JNum(0.5));
        map.put("languages", new JArr(java.util.List.of(new JStr("Analytical Engine"), new JNull())));
        map.put("famous", new JBool(true));
        System.out.println(render(new JObj(map)));

        for (Object o : new Object[] {-4, 7, "  ", "Java", new int[3], 2.5, null}) {
            System.out.println(classify(o));
        }

        Object obj = new JNum(42);
        if (obj instanceof JNum(double v) && v > 40) {                     // record pattern in instanceof
            System.out.println("a JNum above 40: " + v);
        }
    }
}
```

- **Type patterns** `case Integer i` test the type and bind a variable. **Record patterns** `case JBool(boolean b)` also deconstruct the record into its components, and nest: `case Line(Point(var x1, var y1), Point p2)`.
- **Guards** (`when` condition) refine a case. Cases are tested **top to bottom**, so a more specific case must come before a more general one; the compiler rejects a case that can never match ("dominated").
- Pattern `switch` can match `null` explicitly; without `case null`, a `null` selector throws `NullPointerException` as before.
- Over a sealed type, the switch is exhaustive without `default`. Over `Object`, a `default` is required.

:::quiz single
What is wrong with this switch over an `Object o`? `case Integer i -> …; case Integer i when i > 0 -> …; default -> …;`
- [ ] Nothing
- [x] The second case is dominated by the first (it can never match), which is a compile error
- [ ] Guards aren't allowed on `Integer`
- [ ] `default` must come first
> Put the guarded, more specific case first.
:::

:::exercise Pattern-matching a tiny instruction set
A sealed interface `Instr` has records `Push(int value)`, `Add()`, `Mul()`, `Dup()`, `Swap()` and `Jz(int target)` (pop; if zero, jump to instruction `target`). Write `static int run(List<Instr> program)` in class `Vm` that executes the program on an `int` stack (an `ArrayDeque<Integer>`) using a pattern-matching switch, and returns the top of the stack at the end. Stop after 10 000 steps with `IllegalStateException`.

```java starter
import java.util.List;

sealed interface Instr permits Push, Add, Mul, Dup, Swap, Jz {}
record Push(int value) implements Instr {}
record Add() implements Instr {}
record Mul() implements Instr {}
record Dup() implements Instr {}
record Swap() implements Instr {}
record Jz(int target) implements Instr {}

class Vm {
    static int run(List<Instr> program) {
        return 0;
    }
}
```

```java solution
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

sealed interface Instr permits Push, Add, Mul, Dup, Swap, Jz {}
record Push(int value) implements Instr {}
record Add() implements Instr {}
record Mul() implements Instr {}
record Dup() implements Instr {}
record Swap() implements Instr {}
record Jz(int target) implements Instr {}

class Vm {
    static int run(List<Instr> program) {
        Deque<Integer> stack = new ArrayDeque<>();
        int pc = 0, steps = 0;
        while (pc < program.size()) {
            if (++steps > 10_000) {
                throw new IllegalStateException("step limit exceeded");
            }
            Instr ins = program.get(pc);
            pc++;
            switch (ins) {
                case Push(int v) -> stack.push(v);
                case Add a -> stack.push(stack.pop() + stack.pop());
                case Mul m -> stack.push(stack.pop() * stack.pop());
                case Dup d -> stack.push(stack.peek());
                case Swap s -> {
                    int top = stack.pop(), below = stack.pop();
                    stack.push(top);
                    stack.push(below);
                }
                case Jz(int target) -> {
                    if (stack.pop() == 0) {
                        pc = target;
                    }
                }
            }
        }
        return stack.peek();
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("2 + 3", () -> Vm.run(List.of(new Push(2), new Push(3), new Add())), 5);
        Check.eq("(2 + 3) * 4", () -> Vm.run(List.of(new Push(2), new Push(3), new Add(), new Push(4), new Mul())), 20);
        Check.eq("dup squares", () -> Vm.run(List.of(new Push(7), new Dup(), new Mul())), 49);
        Check.eq("swap", () -> Vm.run(List.of(new Push(1), new Push(2), new Swap())), 1);
        Check.eq("jz taken", () -> Vm.run(List.of(new Push(0), new Jz(3), new Push(99), new Push(5))), 5);
        Check.eq("jz not taken", () -> Vm.run(List.of(new Push(1), new Jz(4), new Push(99), new Push(5))), 5);
        Check.throwsEx("infinite loop stopped", IllegalStateException.class, () -> Vm.run(List.of(new Push(0), new Jz(0))));
        Check.done();
    }
}
```

**Line by line.** `ArrayDeque` used through `push`, `pop` and `peek` is Java's recommended stack (Module 10). The program counter `pc` is advanced *before* the switch so that `Jz` can overwrite it. Each `case` pattern matches one instruction kind; record patterns such as `Push(int v)` extract the operand directly. Because `Instr` is sealed and every permitted record has a case, the switch statement is exhaustive, and adding a new instruction would be a compile error here until it is handled. The step counter turns an infinite loop into an exception.
:::

## 7.8 Data-oriented programming

Classic object-oriented design puts behaviour *inside* each class (`shape.area()`). **Data-oriented** design keeps data in plain records and puts operations in functions that **switch over sealed types**. Each style makes one kind of change easy:

| | Add a new **kind** of data | Add a new **operation** |
|---|---|---|
| Virtual methods (OOP) | easy: one new class | hard: edit every class |
| Sealed records + pattern switch | hard: every switch must handle it (the compiler finds them all) | easy: one new function |

This trade-off is known as the **expression problem**. Use classes with virtual methods when the set of kinds is open (plugins, UI widgets); use sealed records when the set of kinds is fixed and the operations keep growing (syntax trees, protocol messages, results with several outcomes).

```java
import java.util.List;

sealed interface Result<T> permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(String message) implements Result<T> {}

class Main {
    static Result<Integer> parsePort(String s) {
        try {
            int p = Integer.parseInt(s.strip());
            return p >= 1 && p <= 65535 ? new Ok<>(p) : new Err<>("out of range: " + p);
        } catch (NumberFormatException e) {
            return new Err<>("not a number: '" + s + "'");
        }
    }

    public static void main(String[] args) {
        for (String s : List.of("8080", " 443 ", "70000", "http")) {
            String msg = switch (parsePort(s)) {
                case Ok<Integer>(Integer port) -> "port " + port;
                case Err<Integer>(String why) -> "error: " + why;
            };
            System.out.println(msg);
        }
    }
}
```

A `Result` type makes the possibility of failure part of the method's signature, and the exhaustive switch forces every caller to handle both outcomes (Module 8 compares this with exceptions).

:::exercise A sealed shopping-cart line
Model cart lines as a sealed interface `Line` with records `Item(String sku, int qty, long unitCents)`, `Discount(String code, int percent)` (applies to the items total) and `Shipping(long cents)`. Write `static long total(List<Line> lines)` in class `Cart`: the sum of item subtotals, minus every discount's percentage of the items total (rounded down to whole cents, applied independently), plus shipping. Use a pattern-matching switch.

```java starter
import java.util.List;

sealed interface Line permits Item, Discount, Shipping {}
record Item(String sku, int qty, long unitCents) implements Line {}
record Discount(String code, int percent) implements Line {}
record Shipping(long cents) implements Line {}

class Cart {
    static long total(List<Line> lines) {
        return 0;
    }
}
```

```java solution
import java.util.List;

sealed interface Line permits Item, Discount, Shipping {}
record Item(String sku, int qty, long unitCents) implements Line {}
record Discount(String code, int percent) implements Line {}
record Shipping(long cents) implements Line {}

class Cart {
    static long total(List<Line> lines) {
        long items = 0;
        for (Line l : lines) {
            if (l instanceof Item(String sku, int qty, long unit)) {
                items += qty * unit;
            }
        }
        long total = items;
        for (Line l : lines) {
            total += switch (l) {
                case Item i -> 0;
                case Discount(String code, int pct) -> -(items * pct / 100);
                case Shipping(long cents) -> cents;
            };
        }
        return total;
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("items only", () -> Cart.total(List.of(new Item("A", 2, 500), new Item("B", 1, 250))), 1250L);
        Check.eq("with shipping", () -> Cart.total(List.of(new Item("A", 1, 1000), new Shipping(499))), 1499L);
        Check.eq("10% discount", () -> Cart.total(List.of(new Item("A", 3, 333), new Discount("TEN", 10))), 999L - 99);
        Check.eq("discount before item in list", () -> Cart.total(List.of(new Discount("X", 50), new Item("A", 1, 2000), new Shipping(100))), 1100L);
        Check.eq("two discounts", () -> Cart.total(List.of(new Item("A", 1, 1000), new Discount("A", 10), new Discount("B", 5))), 850L);
        Check.eq("empty cart", () -> Cart.total(List.of()), 0L);
        Check.done();
    }
}
```

**Line by line.** Two passes are needed because a discount depends on the items total, and a discount line may come before the items. The first pass uses a record pattern in `instanceof` to pick out items. The second pass is a switch *expression* whose value is added to the total: items contribute nothing more, discounts subtract their share (integer division rounds down to whole cents), shipping adds its cost. If a fourth kind of line is added to the sealed interface, this switch stops compiling until it is handled.
:::

## Challenge questions

**1.** When would you choose an abstract class over an interface, and vice versa?

:::answer Answer
Choose an **interface** to define a capability or contract that unrelated classes can share (`Comparable`, `Runnable`, `List`), especially when a class may need several of them; default methods can supply shared behaviour. Choose an **abstract class** when subclasses share **state** (fields) and constructor logic, or when you want `protected` hooks and `final` template methods. A common combination is an interface for the API plus an abstract "skeletal implementation" class (`List` and `AbstractList`).
:::

**2.** Why do records forbid extra instance fields, and why are they `final`?

:::answer Answer
A record's meaning is "a transparent carrier of exactly these components": `equals`, `hashCode`, `toString`, the canonical constructor and deconstruction patterns are all derived from the component list. An extra instance field would be state outside that description, silently ignored by `equals` and by patterns. Being `final` (and not extending other classes) ensures no subclass can add state or override accessors, so the record really is equal to the tuple of its components.
:::

**3.** Explain why adding a constant to an enum can break code that switches over it, and why that's good.

:::answer Answer
A switch *expression* (or a pattern switch) over an enum or sealed type must be exhaustive. Without a `default` branch, the compiler proves exhaustiveness from the list of constants, so adding a constant makes every such switch fail to compile. That turns a forgotten case, which would otherwise be a silent run-time bug, into a compile error at every place that needs updating. (If you add a `default`, you give up this check, which is why `default` is best avoided in such switches.)
:::

## Module project: an expression evaluator and simplifier

**Goal.** Represent arithmetic expressions with variables as an algebraic data type:

```text
Expr = Num(double) | Var(String) | Neg(Expr) | Add(Expr, Expr) | Mul(Expr, Expr) | Pow(Expr, int)
```

Write, each as a single function with an exhaustive pattern-matching switch:

- `eval(e, env)`: evaluate with variable values from a `Map<String, Double>`;
- `show(e)`: print with the minimum parentheses;
- `simplify(e)`: apply algebraic rules (`x + 0 → x`, `x * 1 → x`, `x * 0 → 0`, `x ^ 1 → x`, `--x → x`, constant folding), repeatedly until nothing changes;
- `derive(e, x)`: the symbolic derivative with respect to a variable.

Then differentiate `3x² + 2xy + 5` with respect to `x`, simplify, and evaluate.

:::answer Full solution with line-by-line explanation
```java
import java.util.Map;

sealed interface Expr permits Num, Var, Neg, Add, Mul, Pow {}
record Num(double value) implements Expr {}
record Var(String name) implements Expr {}
record Neg(Expr e) implements Expr {}
record Add(Expr l, Expr r) implements Expr {}
record Mul(Expr l, Expr r) implements Expr {}
record Pow(Expr base, int exp) implements Expr {}

class Main {
    static double eval(Expr e, Map<String, Double> env) {
        return switch (e) {
            case Num(double v) -> v;
            case Var(String n) -> {
                Double v = env.get(n);
                if (v == null) {
                    throw new IllegalArgumentException("unbound variable " + n);
                }
                yield v;
            }
            case Neg(Expr x) -> -eval(x, env);
            case Add(Expr l, Expr r) -> eval(l, env) + eval(r, env);
            case Mul(Expr l, Expr r) -> eval(l, env) * eval(r, env);
            case Pow(Expr b, int k) -> Math.pow(eval(b, env), k);
        };
    }

    static int prec(Expr e) {
        return switch (e) {
            case Add a -> 1;
            case Mul m -> 2;
            case Neg n -> 3;
            case Pow p -> 4;
            case Num n -> n.value() < 0 ? 3 : 5;
            case Var v -> 5;
        };
    }

    static String wrap(Expr e, int minPrec) {
        return prec(e) < minPrec ? "(" + show(e) + ")" : show(e);
    }

    static String show(Expr e) {
        return switch (e) {
            case Num(double v) when v == Math.rint(v) -> String.valueOf((long) v);
            case Num(double v) -> String.valueOf(v);
            case Var(String n) -> n;
            case Neg(Expr x) -> "-" + wrap(x, 3);
            case Add(Expr l, Neg(Expr r)) -> wrap(l, 1) + " - " + wrap(r, 2);
            case Add(Expr l, Expr r) -> wrap(l, 1) + " + " + wrap(r, 2);
            case Mul(Num(double c), Var(String n)) when c == Math.rint(c) -> (long) c + n;
            case Mul(Expr l, Expr r) -> wrap(l, 2) + "·" + wrap(r, 3);
            case Pow(Expr b, int k) -> wrap(b, 5) + "^" + k;
        };
    }

    static Expr simplifyOnce(Expr e) {
        return switch (e) {
            case Num n -> n;
            case Var v -> v;
            case Neg(Num(double v)) -> new Num(-v);
            case Neg(Neg(Expr x)) -> simplifyOnce(x);
            case Neg(Expr x) -> new Neg(simplifyOnce(x));
            case Add(Num(double a), Num(double b)) -> new Num(a + b);
            case Add(Num(double z), Expr r) when z == 0 -> simplifyOnce(r);
            case Add(Expr l, Num(double z)) when z == 0 -> simplifyOnce(l);
            case Add(Expr l, Expr r) when l.equals(r) -> new Mul(new Num(2), simplifyOnce(l));
            case Add(Expr l, Expr r) -> new Add(simplifyOnce(l), simplifyOnce(r));
            case Mul(Num(double a), Num(double b)) -> new Num(a * b);
            case Mul(Num(double z), Expr r) when z == 0 -> new Num(0);
            case Mul(Expr l, Num(double z)) when z == 0 -> new Num(0);
            case Mul(Num(double one), Expr r) when one == 1 -> simplifyOnce(r);
            case Mul(Expr l, Num(double one)) when one == 1 -> simplifyOnce(l);
            case Mul(Expr l, Num n) -> new Mul(n, simplifyOnce(l));           // constants to the left
            case Mul(Num(double a), Mul(Num(double b), Expr r)) -> new Mul(new Num(a * b), simplifyOnce(r));
            case Mul(Expr l, Expr r) when l.equals(r) -> new Pow(simplifyOnce(l), 2);
            case Mul(Expr l, Expr r) -> new Mul(simplifyOnce(l), simplifyOnce(r));
            case Pow(Expr b, int k) when k == 0 -> new Num(1);
            case Pow(Expr b, int k) when k == 1 -> simplifyOnce(b);
            case Pow(Num(double v), int k) -> new Num(Math.pow(v, k));
            case Pow(Expr b, int k) -> new Pow(simplifyOnce(b), k);
        };
    }

    static Expr simplify(Expr e) {
        Expr prev;
        do {
            prev = e;
            e = simplifyOnce(e);
        } while (!e.equals(prev));             // records compare structurally
        return e;
    }

    static Expr derive(Expr e, String x) {
        return switch (e) {
            case Num n -> new Num(0);
            case Var(String n) -> new Num(n.equals(x) ? 1 : 0);
            case Neg(Expr a) -> new Neg(derive(a, x));
            case Add(Expr l, Expr r) -> new Add(derive(l, x), derive(r, x));
            case Mul(Expr l, Expr r) -> new Add(new Mul(derive(l, x), r), new Mul(l, derive(r, x)));   // product rule
            case Pow(Expr b, int k) -> new Mul(new Mul(new Num(k), new Pow(b, k - 1)), derive(b, x));  // power + chain rule
        };
    }

    public static void main(String[] args) {
        Var x = new Var("x"), y = new Var("y");
        Expr f = new Add(new Add(new Mul(new Num(3), new Pow(x, 2)), new Mul(new Mul(new Num(2), x), y)), new Num(5));
        Map<String, Double> env = Map.of("x", 2.0, "y", -1.0);

        System.out.println("f(x, y)      = " + show(f));
        System.out.println("f(2, -1)     = " + eval(f, env));
        Expr raw = derive(f, "x");
        System.out.println("df/dx (raw)  = " + show(raw));
        Expr d = simplify(raw);
        System.out.println("df/dx        = " + show(d));
        System.out.println("df/dx(2, -1) = " + eval(d, env));

        double h = 1e-6;
        double numeric = (eval(f, Map.of("x", 2 + h, "y", -1.0)) - eval(f, Map.of("x", 2 - h, "y", -1.0))) / (2 * h);
        System.out.printf("finite-difference check: %.6f%n", numeric);
        System.out.println("simplify(-(-(x·1) + 0)) = " + show(simplify(new Neg(new Add(new Neg(new Mul(x, new Num(1))), new Num(0))))));
    }
}
```

**The data type.** Six records implement a sealed interface; each is one case of the expression type. Because records have structural `equals`, two separately built `Add(Var("x"), Num(1))` values are equal, which `simplify` relies on.

**`eval`** is a direct translation of the meaning of each case; nested evaluation follows the tree recursively. A missing variable gives a clear exception rather than a `NullPointerException` from unboxing.

**`show` and precedence.** `prec` gives each kind a binding strength, and `wrap` adds parentheses only when a child binds more loosely than its position requires. Using a stricter minimum on the right of `+` and `·` (2 and 3 rather than 1 and 2) keeps left-associative output correct. The case order matters: the specific patterns `Add(l, Neg(r))` (print as subtraction) and `Mul(Num c, Var n)` (print `3x`) come before the general ones, or the compiler reports them as dominated.

**`simplifyOnce`** is a list of rewrite rules, tried top to bottom, with nested record patterns and guards matching shapes such as "a multiplication whose left side is the number 0". Each rule either rewrites the node or recurses into the children. `simplify` repeats the pass until it reaches a **fixed point** (no change), because one rewrite can enable another, as when `x·1 + 0` becomes `x·1` and then `x`.

**`derive`** encodes calculus: the derivative of a sum is the sum of derivatives, the product rule for `Mul`, and the power rule with the chain rule for `Pow`. The raw derivative is full of `0·y` and `1·…` terms, which `simplify` removes. Comparing with a central finite difference confirms the symbolic result.

**Why this design?** Adding a new operation (say, `substitute` or `toLatex`) means writing one more function with one switch; the compiler checks it handles all six cases. Adding a new case (say, `Sin`) makes the compiler point at every function that must learn about it.

**Extensions.** Add `Sin`, `Cos`, `Exp` and `Log` with their derivatives; write a parser from text to `Expr` (Module 27 builds a full interpreter); collect like terms (`2x + 3x → 5x`) by normalising sums into a map from monomial to coefficient.
:::
