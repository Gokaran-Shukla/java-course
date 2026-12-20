---
title: Inheritance and Polymorphism
part: Part II · Object-Oriented and Typed Design
focus: ★★★ Core
time: 9 h
summary: Subclasses with extends; super calls and constructor chaining; overriding versus overloading versus hiding; dynamic dispatch and the virtual-method table; static and dynamic types; upcasting, downcasting, instanceof and ClassCastException; abstract classes and template methods; final classes and methods; protected access; covariant return types; the Liskov substitution principle; the fragile-base-class problem and calling overridable methods from constructors; composition and delegation over inheritance. Project: a vector-drawing engine that renders a scene of shapes to SVG and ASCII art.
---

**Inheritance** lets a class reuse and specialise another: a `Circle` *is a* `Shape`, so it gets everything a `Shape` has and can add or change behaviour. **Polymorphism** is the payoff: code written for `Shape` works with every kind of shape, and each object runs its *own* version of a method, chosen at run time. Inheritance is powerful and easy to misuse, so this module also covers its rules and pitfalls, and when **composition** is the better design.

## 6.1 extends, super and constructor chaining

```java
class Employee {
    private final String name;
    protected double baseSalary;            // visible to subclasses

    Employee(String name, double baseSalary) {
        this.name = name;
        this.baseSalary = baseSalary;
    }

    String name() {
        return name;
    }

    double monthlyPay() {
        return baseSalary / 12;
    }

    String describe() {
        return name + " earns " + String.format("%.2f", monthlyPay()) + " a month";
    }
}

class Manager extends Employee {
    private final double bonus;

    Manager(String name, double baseSalary, double bonus) {
        super(name, baseSalary);            // must come first: initialises the Employee part
        this.bonus = bonus;
    }

    @Override
    double monthlyPay() {
        return super.monthlyPay() + bonus / 12;   // reuse the parent's version
    }

    @Override
    String describe() {
        return super.describe() + " (manager)";
    }
}

class Main {
    public static void main(String[] args) {
        Employee e = new Employee("Ada", 60_000);
        Manager m = new Manager("Grace", 90_000, 12_000);
        System.out.println(e.describe());
        System.out.println(m.describe());
        System.out.println(m.name());                 // inherited unchanged
    }
}
```

- `class Manager extends Employee` makes `Manager` a **subclass** (child) of the **superclass** (parent) `Employee`. Java allows **single inheritance** of classes: one direct superclass. A class without `extends` extends `java.lang.Object`.
- A subclass inherits the superclass's fields and methods, but can't access its `private` members directly: `Manager` reads the name through `name()`.
- Every constructor starts by calling a superclass constructor: `super(...)` explicitly, or an implicit `super()` if you omit it (a compile error if the superclass has no no-argument constructor). Construction therefore runs from `Object` down to the most derived class.
- `super.method()` calls the superclass's version of an overridden method.

:::quiz single
`class B extends A { B() { System.out.println("B"); } }` where `A` has only the constructor `A(int x)`. What happens?
- [ ] It prints `B`
- [x] Compile error: the implicit `super()` call has no matching constructor in `A`
- [ ] `A(int)` is called with `0`
- [ ] A runtime exception
> The compiler inserts `super()` and finds no `A()`. Write `super(someValue);` as the first statement.
:::

## 6.2 Overriding and dynamic dispatch

A subclass **overrides** an instance method by declaring one with the same name and parameter types. When the method is called, the JVM looks at the **actual class of the object** (its *dynamic type*), not at the type of the variable (its *static type*), and runs the most specific override. This is **dynamic dispatch**, and it's what makes polymorphism work.

```java
class Animal {
    String sound() {
        return "...";
    }

    String speak() {
        return getClass().getSimpleName() + " says " + sound();   // calls the overriding version!
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "Woof";
    }

    void fetch() {
        System.out.println("fetching");
    }
}

class Cat extends Animal {
    @Override
    String sound() {
        return "Meow";
    }
}

class Main {
    public static void main(String[] args) {
        Animal[] zoo = {new Dog(), new Cat(), new Animal()};
        for (Animal a : zoo) {
            System.out.println(a.speak());          // one call site, three behaviours
        }
        Animal a = new Dog();                       // static type Animal, dynamic type Dog
        // a.fetch();                               // compile error: Animal has no fetch()
        if (a instanceof Dog d) {
            d.fetch();                              // pattern variable d has static type Dog
        }
        Animal c = new Cat();
        try {
            Dog wrong = (Dog) c;                    // compiles, but fails at run time
            wrong.fetch();
        } catch (ClassCastException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

- The **compiler** uses the static type to decide which methods *exist* (`a.fetch()` doesn't compile). The **JVM** uses the dynamic type to decide which *implementation* runs.
- **Upcasting** (`Animal a = new Dog()`) is automatic and always safe. **Downcasting** (`(Dog) a`) needs an explicit cast and is checked at run time: if the object isn't a `Dog`, the JVM throws `ClassCastException`.
- `a instanceof Dog d` tests the type and, if it matches, binds `d` as a `Dog`. Prefer it to a separate cast.
- Under the hood, each class has a **virtual-method table** (vtable) mapping each method to its implementation; a call loads the object's class pointer and jumps through the table. The JIT often removes this indirection when it sees only one or two receiver classes at a call site (Module 20).

:::flow Dynamic dispatch: a.sound() where a's object is a Dog
a.sound() -> [read the object's header: class = Dog] -> [Dog's vtable: sound -> Dog.sound] -> "Woof"
:::

:::mem The static type is the variable's; the dynamic type is the object's
```java
Animal a = new Dog();
Animal b = a;
Object o = b;
Dog d = (Dog) o;
```
@ 1 | a's static type is Animal, but the object on the heap is a Dog
stack main
  a : Animal -> #o1 *
heap
  #o1 : Dog = (object of class Dog)
@ 2 | copying the reference never changes the object: b also points at the Dog
stack main
  a : Animal -> #o1
  b : Animal -> #o1 *
heap
  #o1 : Dog = (object of class Dog)
@ 3 | even as an Object reference, it's still the same Dog; o.toString() would dispatch to Dog's version (if any)
stack main
  a : Animal -> #o1
  b : Animal -> #o1
  o : Object -> #o1 *
heap
  #o1 : Dog = (object of class Dog)
@ 4 | the downcast is checked at run time and succeeds, because the object really is a Dog
stack main
  a : Animal -> #o1
  b : Animal -> #o1
  o : Object -> #o1
  d : Dog -> #o1 *
heap
  #o1 : Dog = (object of class Dog)
:::

:::quiz single
`Animal a = new Cat(); System.out.println(a.sound());` Which `sound()` runs?
- [ ] `Animal.sound()`, because the variable is declared as `Animal`
- [x] `Cat.sound()`, because the object is a `Cat`
- [ ] Both, in order
- [ ] It doesn't compile
> Instance methods are dispatched on the object's run-time class.
:::

:::quiz multi
With `class Dog extends Animal`, which lines compile?
- [x] `Animal a = new Dog();`
- [ ] `Dog d = new Animal();`
- [x] `Dog d = (Dog) someAnimal;`
- [x] `Object o = new Dog();`
- [ ] `Dog d = someAnimal;`
> A downcast needs an explicit cast. `new Animal()` is not a `Dog`, so it can't be assigned to a `Dog` variable at all.
:::

## 6.3 Overriding rules, overloading and hiding

An override must:

- have the **same name and parameter types** (otherwise it's an *overload*: a different method);
- have the **same or a covariant return type** (a subtype of the original's return type);
- not reduce visibility (a `public` method can't be overridden as `protected`);
- not throw **broader checked exceptions** (Module 8).

```java
class Shape {
    Shape copy() {
        return new Shape();
    }

    static String kind() {
        return "shape";
    }

    boolean sameAs(Shape other) {
        return other != null && other.getClass() == getClass();
    }
}

class Square extends Shape {
    double side = 1;

    @Override
    Square copy() {                       // covariant return: callers get a Square back
        Square s = new Square();
        s.side = side;
        return s;
    }

    static String kind() {                // HIDES Shape.kind(): static methods aren't overridden
        return "square";
    }

    boolean sameAs(Square other) {        // OVERLOAD, not override: different parameter type!
        return other != null && other.side == side;
    }
}

class Main {
    public static void main(String[] args) {
        Square sq = new Square();
        Square copy = sq.copy();          // no cast needed
        System.out.println(copy.side);

        Shape s = sq;
        System.out.println(Shape.kind() + " " + Square.kind());
        // calling kind() through s would use the STATIC type Shape: static methods don't dispatch

        Shape other = new Square();
        System.out.println(sq.sameAs(other));        // calls sameAs(Shape): argument's static type is Shape
        System.out.println(sq.sameAs((Square) other)); // calls sameAs(Square)
        System.out.println(s.sameAs(new Square()));  // through a Shape reference only sameAs(Shape) exists
    }
}
```

- **Overloading** is resolved by the compiler from the *static* types of the arguments; **overriding** is resolved by the JVM from the *dynamic* type of the receiver. Mixing them up is a classic source of bugs, which is exactly what `@Override` catches: put it on every overriding method.
- **Static methods are hidden, not overridden.** Which one runs depends only on the static type, so always call static methods through the class name.
- **Fields are never polymorphic** either: a subclass field with the same name *hides* the parent's. Keep fields private to avoid confusion.

:::quiz single
A subclass declares `public boolean equals(Point p)` without `@Override`. What has happened?
- [ ] `Object.equals` is overridden for `Point` arguments
- [x] A new overload was added; collections still call the inherited `equals(Object)`
- [ ] Compile error: `equals` must take `Object`
- [ ] It overrides `equals` and makes the class immutable
> With `@Override`, the compiler would have reported the mistake: "method does not override or implement a method from a supertype".
:::

## 6.4 Abstract classes and the template method

An **abstract class** can't be instantiated; it exists to be extended. It may declare **abstract methods** (no body), which every concrete subclass must implement, alongside normal fields and methods.

```java
abstract class Report {
    private final String title;

    Report(String title) {
        this.title = title;
    }

    // the template method: fixed overall algorithm, final so subclasses can't change it
    final String render() {
        StringBuilder sb = new StringBuilder();
        sb.append(header(title)).append('\n');
        for (String row : rows()) {
            sb.append(formatRow(row)).append('\n');
        }
        sb.append(footer());
        return sb.toString();
    }

    protected abstract Iterable<String> rows();      // steps subclasses MUST provide

    protected String header(String t) {              // steps subclasses MAY change
        return "== " + t + " ==";
    }

    protected String formatRow(String row) {
        return " - " + row;
    }

    protected String footer() {
        return "(end)";
    }
}

class SalesReport extends Report {
    private final String[] regions;

    SalesReport(String... regions) {
        super("Sales");
        this.regions = regions;
    }

    @Override
    protected Iterable<String> rows() {
        return java.util.List.of(regions);
    }

    @Override
    protected String formatRow(String row) {
        return String.format(" * %-8s %5d units", row, row.length() * 117);
    }
}

class Main {
    public static void main(String[] args) {
        Report r = new SalesReport("North", "South", "East");
        System.out.println(r.render());
        // new Report("x");                          // compile error: Report is abstract
    }
}
```

The **template method pattern** puts the invariant structure in a `final` method of the abstract class and lets subclasses fill in the variable steps. Abstract classes are the right tool when subclasses share **state and code**; for pure contracts, prefer **interfaces** (Module 7), which a class can implement many of.

:::exercise Shapes with an abstract base
Write `abstract class Shape` with an abstract `double area()`, an abstract `double perimeter()`, and a concrete `String describe()` returning `"<ClassName> area=<a> perimeter=<p>"` with both values to 2 decimals (`String.format("%.2f", …)`). Then write `Circle(double r)`, `Rectangle(double w, double h)` and `Square(double side)` where `Square extends Rectangle`. All constructors reject non-positive sizes with `IllegalArgumentException`.

```java starter
abstract class Shape {
}

class Circle extends Shape {
    Circle(double r) {
    }
}

class Rectangle extends Shape {
    Rectangle(double w, double h) {
    }
}

class Square extends Rectangle {
    Square(double side) {
        super(side, side);
    }
}
```

```java solution
abstract class Shape {
    abstract double area();

    abstract double perimeter();

    String describe() {
        return String.format("%s area=%.2f perimeter=%.2f", getClass().getSimpleName(), area(), perimeter());
    }

    static double positive(double x, String what) {
        if (!(x > 0)) {
            throw new IllegalArgumentException(what + " must be positive: " + x);
        }
        return x;
    }
}

class Circle extends Shape {
    private final double r;

    Circle(double r) {
        this.r = positive(r, "radius");
    }

    @Override
    double area() {
        return Math.PI * r * r;
    }

    @Override
    double perimeter() {
        return 2 * Math.PI * r;
    }
}

class Rectangle extends Shape {
    private final double w, h;

    Rectangle(double w, double h) {
        this.w = positive(w, "width");
        this.h = positive(h, "height");
    }

    @Override
    double area() {
        return w * h;
    }

    @Override
    double perimeter() {
        return 2 * (w + h);
    }
}

class Square extends Rectangle {
    Square(double side) {
        super(side, side);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("circle describe", () -> new Circle(1).describe(), "Circle area=3.14 perimeter=6.28");
        Check.eq("rectangle describe", () -> new Rectangle(2, 3).describe(), "Rectangle area=6.00 perimeter=10.00");
        Check.eq("square describe", () -> new Square(4).describe(), "Square area=16.00 perimeter=16.00");
        Check.ok("a Square is a Rectangle and a Shape", () -> { Shape s = new Square(1); return s instanceof Rectangle; });
        Check.close("total area via polymorphism", () -> { double t = 0; for (Shape s : new Shape[] {new Circle(2), new Square(3)}) t += s.area(); return t; }, 4 * Math.PI + 9, 1e-9);
        Check.throwsEx("negative radius", IllegalArgumentException.class, () -> new Circle(-1));
        Check.throwsEx("NaN width", IllegalArgumentException.class, () -> new Rectangle(Double.NaN, 1));
        Check.throwsEx("zero side", IllegalArgumentException.class, () -> new Square(0));
        Check.done();
    }
}
```

**Line by line.** `Shape` declares what every shape can do and implements `describe` once, in terms of the abstract methods; `getClass().getSimpleName()` gives the *run-time* class name, so a `Square` reports `Square` even though `describe` is defined in `Shape`. The shared validation helper uses `!(x > 0)`, which is also true for `NaN` (every comparison with `NaN` is false, so `x <= 0` would let it through). `Square` reuses `Rectangle` completely by passing `side` twice to `super`. It works here because the shapes are immutable; 6.6 shows why `Square extends Rectangle` breaks with setters.
:::

## 6.5 final, protected and designing for inheritance

- A **`final` class** can't be extended (`String`, `Integer`, `Math`). A **`final` method** can't be overridden. Use them to stop subclasses from breaking invariants, and because a class designed without inheritance in mind usually *can't* be safely extended.
- **`protected`** members are visible to subclasses (and the same package). They are part of the class's API for subclassers, so treat them with the same care as `public` ones.
- **Never call an overridable method from a constructor.** The subclass's override runs before the subclass's own fields are initialised:

```java
class Base {
    Base() {
        System.out.println("Base constructor calls describe(): " + describe());
    }

    String describe() {
        return "base";
    }
}

class Derived extends Base {
    private final String name = "derived";
    private final java.util.List<String> items = new java.util.ArrayList<>();

    Derived() {
        super();
        System.out.println("Derived constructor: name = " + name);
    }

    @Override
    String describe() {
        return "name=" + name + ", items=" + items;   // runs BEFORE name and items are set!
    }
}

class Main {
    public static void main(String[] args) {
        new Derived();
    }
}
```

The output shows `name=null, items=null`: `Base`'s constructor ran `Derived.describe()` while `Derived`'s fields still had their default values. Had `describe` called `items.size()`, it would have thrown `NullPointerException` from inside a constructor.

:::quiz multi
Which statements are true?
- [x] A `final` class can't have subclasses
- [x] A `private` method is implicitly not overridable
- [ ] `protected` members are visible only inside the class itself
- [x] Calling an overridable method from a constructor can observe the subclass in a half-initialised state
- [ ] An abstract class can't have a constructor
> Abstract classes do have constructors: subclasses call them with `super(...)` to initialise the inherited part.
:::

## 6.6 The Liskov substitution principle

**Liskov substitution:** anywhere a `T` is expected, an object of a subtype `S` must work *without surprising the caller*. Subtypes may do more, but they must keep the supertype's promises: accept everything the parent accepts (no stronger preconditions), deliver everything it promises (no weaker postconditions), and preserve its invariants.

The classic violation is a mutable `Square` that extends a mutable `Rectangle`:

```java
class Rect {
    protected double w, h;

    void setWidth(double w) {
        this.w = w;
    }

    void setHeight(double h) {
        this.h = h;
    }

    double area() {
        return w * h;
    }
}

class Sq extends Rect {
    @Override
    void setWidth(double w) {          // keep it square...
        this.w = this.h = w;
    }

    @Override
    void setHeight(double h) {
        this.w = this.h = h;
    }
}

class Main {
    static void stretch(Rect r) {      // written for rectangles: a reasonable expectation
        r.setWidth(5);
        r.setHeight(2);
        System.out.println(r.getClass().getSimpleName() + " area " + r.area() + " (expected 10.0)");
    }

    public static void main(String[] args) {
        stretch(new Rect());
        stretch(new Sq());             // breaks the caller's expectation
    }
}
```

A square *is* a rectangle mathematically, but a mutable `Sq` doesn't behave like a mutable `Rect`: setting the height changes the width. Fixes: make shapes immutable (as in the exercise above, where `Square extends Rectangle` is fine), or don't relate them by inheritance at all.

:::quiz single
A subclass overrides `void add(Item x)` to throw `UnsupportedOperationException` for some items that the superclass accepts. Which principle does this violate?
- [ ] Encapsulation
- [x] Liskov substitution: the subclass strengthens the method's precondition
- [ ] Single responsibility
- [ ] None; overriding allows any behaviour
> Code written against the superclass will fail when handed the subclass. (`Collections.unmodifiableList` does exactly this, which is why its documentation calls the operations "optional".)
:::

## 6.7 Composition over inheritance

Inheritance couples a subclass tightly to its parent's **implementation**, not just its interface. When the parent's internals change, subclasses can break: the **fragile base class** problem. The classic example, from *Effective Java*, is a counting set:

```java
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@SuppressWarnings("serial")                               // HashSet is Serializable; not relevant here
class CountingHashSet<E> extends HashSet<E> {            // inheritance: fragile
    int added = 0;

    @Override
    public boolean add(E e) {
        added++;
        return super.add(e);
    }

    @Override
    public boolean addAll(Collection<? extends E> c) {
        added += c.size();
        return super.addAll(c);                           // HashSet.addAll calls add() for each element!
    }
}

class CountingSet<E> {                                    // composition: robust
    private final Set<E> inner = new HashSet<>();
    private int added = 0;

    boolean add(E e) {
        added++;
        return inner.add(e);
    }

    boolean addAll(Collection<? extends E> c) {
        added += c.size();
        return inner.addAll(c);                           // inner's internals can't call back into us
    }

    int added() {
        return added;
    }

    int size() {
        return inner.size();
    }
}

class Main {
    public static void main(String[] args) {
        CountingHashSet<String> bad = new CountingHashSet<>();
        bad.addAll(List.of("a", "b", "c"));
        System.out.println("inheritance counts " + bad.added + " (expected 3)");

        CountingSet<String> good = new CountingSet<>();
        good.addAll(List.of("a", "b", "c"));
        System.out.println("composition counts " + good.added() + ", size " + good.size());
    }
}
```

`HashSet.addAll` happens to be implemented by calling `add` for each element, which is now overridden, so every element is counted twice. The subclass depends on an implementation detail the superclass never promised. The **composed** version holds a `Set` in a private field and **delegates** to it; nothing inside `HashSet` can call back into it.

**Use inheritance only for a genuine "is-a" relationship where the parent was designed for extension** (abstract classes, template methods, documented hooks). Otherwise, use composition: a class *has a* collaborator and forwards to it. Interfaces with default methods (Module 7) cover many remaining cases.

:::exercise A stack by composition
Write `class BoundedStack` holding at most `capacity` `int`s, implemented by **composition** around a private `java.util.ArrayDeque<Integer>`, with `push` (throwing `IllegalStateException` when full), `pop` and `peek` (throwing `java.util.NoSuchElementException` when empty), `size()` and `isEmpty()`. It must not expose the deque or any of its other methods.

```java starter
class BoundedStack {
    BoundedStack(int capacity) {
    }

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

    boolean isEmpty() {
        return true;
    }
}
```

```java solution
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.NoSuchElementException;

class BoundedStack {
    private final Deque<Integer> items = new ArrayDeque<>();
    private final int capacity;

    BoundedStack(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be at least 1");
        }
        this.capacity = capacity;
    }

    void push(int x) {
        if (items.size() == capacity) {
            throw new IllegalStateException("stack full (capacity " + capacity + ")");
        }
        items.push(x);
    }

    int pop() {
        if (items.isEmpty()) {
            throw new NoSuchElementException("stack empty");
        }
        return items.pop();
    }

    int peek() {
        if (items.isEmpty()) {
            throw new NoSuchElementException("stack empty");
        }
        return items.peek();
    }

    int size() {
        return items.size();
    }

    boolean isEmpty() {
        return items.isEmpty();
    }
}
```

```java tests
import java.util.NoSuchElementException;

class Main {
    public static void main(String[] args) {
        Check.eq("LIFO order", () -> { BoundedStack s = new BoundedStack(3); s.push(1); s.push(2); s.push(3); return "" + s.pop() + s.pop() + s.pop(); }, "321");
        Check.eq("peek doesn't remove", () -> { BoundedStack s = new BoundedStack(2); s.push(7); s.peek(); return s.size(); }, 1);
        Check.throwsEx("push when full", IllegalStateException.class, () -> { BoundedStack s = new BoundedStack(1); s.push(1); s.push(2); });
        Check.throwsEx("pop when empty", NoSuchElementException.class, () -> new BoundedStack(1).pop());
        Check.throwsEx("peek when empty", NoSuchElementException.class, () -> new BoundedStack(1).peek());
        Check.ok("isEmpty after pop", () -> { BoundedStack s = new BoundedStack(1); s.push(5); s.pop(); return s.isEmpty(); });
        Check.ok("no inherited collection methods", () -> BoundedStack.class.getSuperclass() == Object.class);
        Check.done();
    }
}
```

**Line by line.** The deque is a private field, so callers see exactly the five operations the class chooses to offer; had `BoundedStack` *extended* `ArrayDeque`, callers could bypass the capacity check with `addLast`, `addAll` or `offer`. Each method checks the stack's own rules first and then delegates. `ArrayDeque.pop` on an empty deque already throws `NoSuchElementException`, but checking explicitly gives a clearer message and doesn't depend on that detail. Unboxing from `Integer` to `int` happens on return.
:::

## 6.8 The Object class

Every class inherits these methods from `java.lang.Object`:

| Method | Default behaviour | Override when |
|---|---|---|
| `equals(Object)` | identity (`==`) | the class is a value (Module 5) |
| `hashCode()` | identity-based | whenever you override `equals` |
| `toString()` | `ClassName@hexHash` | almost always, for debugging and logs |
| `getClass()` | the run-time `Class` object | never (it's `final`) |
| `clone()` | `protected`, shallow copy, needs `Cloneable` | rarely; prefer copy constructors or factories |
| `wait`/`notify`/`notifyAll` | monitor methods | never; use `java.util.concurrent` (Module 24) |
| `finalize()` | deprecated for removal | never |

:::exercise Equality across a hierarchy
`equals` and inheritance mix badly. Write a class `Point2` with `final int x, y` and correct `equals`/`hashCode` using `getClass() != o.getClass()`, and a subclass `ColorPoint extends Point2` adding a `final String color` that also overrides both, so that a `ColorPoint` is never equal to a plain `Point2` (keeping `equals` symmetric) and two `ColorPoint`s are equal only if coordinates and colour match.

```java starter
class Point2 {
    final int x, y;

    Point2(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

class ColorPoint extends Point2 {
    final String color;

    ColorPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }
}
```

```java solution
import java.util.Objects;

class Point2 {
    final int x, y;

    Point2(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) {
            return true;
        }
        if (o == null || getClass() != o.getClass()) {
            return false;
        }
        Point2 p = (Point2) o;
        return x == p.x && y == p.y;
    }

    @Override
    public int hashCode() {
        return 31 * x + y;
    }
}

class ColorPoint extends Point2 {
    final String color;

    ColorPoint(int x, int y, String color) {
        super(x, y);
        this.color = Objects.requireNonNull(color);
    }

    @Override
    public boolean equals(Object o) {
        return super.equals(o) && color.equals(((ColorPoint) o).color);
    }

    @Override
    public int hashCode() {
        return 31 * super.hashCode() + color.hashCode();
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Point2 p = new Point2(1, 2);
        ColorPoint red = new ColorPoint(1, 2, "red");
        Check.ok("points with equal coordinates are equal", () -> p.equals(new Point2(1, 2)));
        Check.ok("point does not equal colour point", () -> !p.equals(red));
        Check.ok("symmetry: colour point does not equal point", () -> !red.equals(p));
        Check.ok("same colour points are equal", () -> red.equals(new ColorPoint(1, 2, "red")));
        Check.ok("different colours are unequal", () -> !red.equals(new ColorPoint(1, 2, "blue")));
        Check.ok("hash codes agree", () -> red.hashCode() == new ColorPoint(1, 2, "red").hashCode());
        Check.ok("null is never equal", () -> !red.equals(null) && !p.equals(null));
        Check.done();
    }
}
```

**Line by line.** Comparing `getClass()` values means objects are only ever equal to objects of exactly the same class, which keeps `equals` symmetric: with `instanceof` in `Point2`, `p.equals(red)` would be true but `red.equals(p)` false. `ColorPoint.equals` first lets `super.equals` check the class and the coordinates; if that passes, `o` is known to be a `ColorPoint`, so the cast is safe. The cost of the `getClass()` approach is that harmless subclasses (one that only adds a method) are never equal to their parent. There is no perfect solution with inheritance, which is another argument for **composition**, or for `final` value classes and records.
:::

## Challenge questions

**1.** Explain why `Shape s = new Circle(1); s.area();` runs `Circle.area()`, while `Shape.kind()` called through a `Square` reference with static type `Shape` runs `Shape.kind()`.

:::answer Answer
`area()` is an instance method: the call compiles to `invokevirtual`, which the JVM resolves at run time using the object's class (`Circle`) and its vtable. `kind()` is static: the call compiles to `invokestatic` naming the class chosen by the compiler from the *static* type, so the object's actual class is never consulted. That is why static methods are said to be *hidden*, not overridden.
:::

**2.** Why does Java allow only single inheritance of classes, but multiple inheritance of interfaces?

:::answer Answer
Classes carry state (fields) and constructors. With several superclasses, an object would need to combine several sets of fields and constructor chains, and a class inheriting the same ancestor along two paths would face the "diamond" question of whether it gets one or two copies of the ancestor's fields. Interfaces carry no instance state, so combining them only raises the question of conflicting default *methods*, which Java resolves with explicit rules: a class's own method wins, then the most specific interface, and otherwise the class must override and choose (Module 7).
:::

**3.** A library class `Widget` has a public method `refresh()` that calls `draw()`. You subclass it and override `draw()` to call `refresh()`. What can happen, and what does it teach?

:::answer Answer
Infinite mutual recursion, ending in `StackOverflowError`: `refresh` calls your `draw`, which calls `refresh` again. You relied on not knowing `Widget`'s internals ("self-use" of overridable methods). Classes designed for inheritance must document which overridable methods they call and when, as the JDK's `AbstractList` does; otherwise prefer composition, or make the methods `final`.
:::

## Module project: a vector-drawing engine

**Goal.** Build a small drawing engine:

- an abstract `Shape` with a position, a fill character and colour, `area()`, `contains(x, y)` (is the point inside?), `boundingBox()`, `toSvg()` and `translate(dx, dy)` returning a new, moved shape;
- concrete `Circle`, `Rect`, `Triangle` and a composite `Group` that holds other shapes (a group is itself a shape: the **composite pattern**);
- a `Canvas` that renders any shape to ASCII art by testing `contains` at each character cell, and a `Scene` that writes a complete SVG document.

Draw a small scene (a house with a sun), print it as ASCII art, print the SVG, and report the total area of each kind of shape.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

abstract class Shape {
    protected final String color;
    protected final char fill;

    Shape(String color, char fill) {
        this.color = color;
        this.fill = fill;
    }

    abstract double area();

    abstract boolean contains(double x, double y);

    abstract double[] boundingBox();        // {minX, minY, maxX, maxY}

    abstract String toSvg();

    abstract Shape translate(double dx, double dy);

    /** The character drawn at (x, y), or 0 if this shape doesn't cover it. */
    char charAt(double x, double y) {
        return contains(x, y) ? fill : 0;
    }
}

final class Circle extends Shape {
    private final double cx, cy, r;

    Circle(double cx, double cy, double r, String color, char fill) {
        super(color, fill);
        this.cx = cx;
        this.cy = cy;
        this.r = r;
    }

    @Override
    double area() {
        return Math.PI * r * r;
    }

    @Override
    boolean contains(double x, double y) {
        double dx = x - cx, dy = y - cy;
        return dx * dx + dy * dy <= r * r;
    }

    @Override
    double[] boundingBox() {
        return new double[] {cx - r, cy - r, cx + r, cy + r};
    }

    @Override
    String toSvg() {
        return String.format("<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" fill=\"%s\"/>", cx, cy, r, color);
    }

    @Override
    Circle translate(double dx, double dy) {
        return new Circle(cx + dx, cy + dy, r, color, fill);
    }
}

final class Rect extends Shape {
    private final double x, y, w, h;

    Rect(double x, double y, double w, double h, String color, char fill) {
        super(color, fill);
        this.x = x;
        this.y = y;
        this.w = w;
        this.h = h;
    }

    @Override
    double area() {
        return w * h;
    }

    @Override
    boolean contains(double px, double py) {
        return px >= x && px <= x + w && py >= y && py <= y + h;
    }

    @Override
    double[] boundingBox() {
        return new double[] {x, y, x + w, y + h};
    }

    @Override
    String toSvg() {
        return String.format("<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" fill=\"%s\"/>", x, y, w, h, color);
    }

    @Override
    Rect translate(double dx, double dy) {
        return new Rect(x + dx, y + dy, w, h, color, fill);
    }
}

final class Triangle extends Shape {
    private final double[] xs, ys;

    Triangle(double x1, double y1, double x2, double y2, double x3, double y3, String color, char fill) {
        super(color, fill);
        xs = new double[] {x1, x2, x3};
        ys = new double[] {y1, y2, y3};
    }

    private static double cross(double ax, double ay, double bx, double by, double px, double py) {
        return (bx - ax) * (py - ay) - (by - ay) * (px - ax);
    }

    @Override
    double area() {
        return Math.abs(cross(xs[0], ys[0], xs[1], ys[1], xs[2], ys[2])) / 2;
    }

    @Override
    boolean contains(double px, double py) {
        double d1 = cross(xs[0], ys[0], xs[1], ys[1], px, py);
        double d2 = cross(xs[1], ys[1], xs[2], ys[2], px, py);
        double d3 = cross(xs[2], ys[2], xs[0], ys[0], px, py);
        boolean hasNeg = d1 < 0 || d2 < 0 || d3 < 0;
        boolean hasPos = d1 > 0 || d2 > 0 || d3 > 0;
        return !(hasNeg && hasPos);
    }

    @Override
    double[] boundingBox() {
        return new double[] {Math.min(xs[0], Math.min(xs[1], xs[2])), Math.min(ys[0], Math.min(ys[1], ys[2])),
                Math.max(xs[0], Math.max(xs[1], xs[2])), Math.max(ys[0], Math.max(ys[1], ys[2]))};
    }

    @Override
    String toSvg() {
        return String.format("<polygon points=\"%.1f,%.1f %.1f,%.1f %.1f,%.1f\" fill=\"%s\"/>",
                xs[0], ys[0], xs[1], ys[1], xs[2], ys[2], color);
    }

    @Override
    Triangle translate(double dx, double dy) {
        return new Triangle(xs[0] + dx, ys[0] + dy, xs[1] + dx, ys[1] + dy, xs[2] + dx, ys[2] + dy, color, fill);
    }
}

final class Group extends Shape {
    private final List<Shape> parts;

    Group(List<Shape> parts) {
        super("none", '?');
        this.parts = List.copyOf(parts);
    }

    List<Shape> parts() {
        return parts;
    }

    @Override
    double area() {                         // sum of parts (overlaps counted twice)
        double a = 0;
        for (Shape s : parts) {
            a += s.area();
        }
        return a;
    }

    @Override
    boolean contains(double x, double y) {
        return charAt(x, y) != 0;
    }

    @Override
    char charAt(double x, double y) {       // later parts are drawn on top
        for (int i = parts.size() - 1; i >= 0; i--) {
            char c = parts.get(i).charAt(x, y);
            if (c != 0) {
                return c;
            }
        }
        return 0;
    }

    @Override
    double[] boundingBox() {
        double[] b = {Double.MAX_VALUE, Double.MAX_VALUE, -Double.MAX_VALUE, -Double.MAX_VALUE};
        for (Shape s : parts) {
            double[] p = s.boundingBox();
            b[0] = Math.min(b[0], p[0]);
            b[1] = Math.min(b[1], p[1]);
            b[2] = Math.max(b[2], p[2]);
            b[3] = Math.max(b[3], p[3]);
        }
        return b;
    }

    @Override
    String toSvg() {
        StringBuilder sb = new StringBuilder("<g>");
        for (Shape s : parts) {
            sb.append("\n  ").append(s.toSvg().replace("\n", "\n  "));
        }
        return sb.append("\n</g>").toString();
    }

    @Override
    Group translate(double dx, double dy) {
        List<Shape> moved = new ArrayList<>();
        for (Shape s : parts) {
            moved.add(s.translate(dx, dy));
        }
        return new Group(moved);
    }
}

class Main {
    static void ascii(Shape scene, int width, int height) {
        for (int row = 0; row < height; row++) {
            StringBuilder line = new StringBuilder();
            for (int col = 0; col < width; col++) {
                char c = scene.charAt(col + 0.5, row * 2 + 1.0);   // character cells are ~twice as tall as wide
                line.append(c == 0 ? ' ' : c);
            }
            System.out.println(line.toString().stripTrailing());
        }
    }

    static void tally(Shape s, Map<String, Double> totals) {
        if (s instanceof Group g) {
            for (Shape p : g.parts()) {
                tally(p, totals);
            }
        } else {
            totals.merge(s.getClass().getSimpleName(), s.area(), Double::sum);
        }
    }

    public static void main(String[] args) {
        Shape house = new Group(List.of(
                new Rect(10, 22, 24, 18, "#c96", '#'),
                new Triangle(6, 22, 22, 8, 38, 22, "#a33", '^'),
                new Rect(19, 30, 6, 10, "#642", '|'),
                new Rect(13, 25, 4, 4, "#9cf", 'o')));
        Shape sun = new Circle(38, 6, 5, "#fc3", '*');
        Shape twin = house.translate(34, 0);
        Group scene = new Group(List.of(house, twin, sun));

        ascii(scene, 72, 21);

        double[] bb = scene.boundingBox();
        System.out.printf("%nbounding box: (%.0f, %.0f) to (%.0f, %.0f)%n%n", bb[0], bb[1], bb[2], bb[3]);
        System.out.println("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 72 42\">");
        System.out.println(scene.toSvg());
        System.out.println("</svg>");

        Map<String, Double> totals = new LinkedHashMap<>();
        tally(scene, totals);
        totals.forEach((k, v) -> System.out.printf("%-9s total area %7.1f%n", k, v));
    }
}
```

**The abstract base** fixes the contract every shape must honour and holds the shared state (colour and fill character). `charAt` is concrete and written in terms of the abstract `contains`, so most shapes get it for free; only `Group` overrides it.

**Covariant `translate`.** Each subclass declares its own return type (`Circle translate(...)`), so callers that know they hold a `Circle` get a `Circle` back without casting. All shapes are immutable: `translate` builds new objects, which is why `twin` can reuse `house` safely.

**Geometry.** `Circle.contains` compares squared distances (no square root needed). `Triangle` uses the sign of 2-D cross products: a point is inside if it is on the same side of all three edges, and the same cross product gives twice the area.

**The composite.** `Group` *is a* `Shape` and *has* shapes, so groups can nest (the scene is a group containing groups). Its `charAt` checks parts from last to first, so later parts are painted on top (the door over the wall). Its `area`, `boundingBox`, `toSvg` and `translate` all delegate to the parts.

**Polymorphism in action.** `ascii` and `toSvg` never ask what kind of shape they hold; each object does the right thing. `tally` is the one place that needs to look inside groups, and it uses `instanceof` with a pattern. Module 7's **sealed interfaces** and **pattern matching for switch** make this kind of type-based logic exhaustive and checked by the compiler. `Map.merge` adds each area to its kind's running total (Module 10).

**Rendering.** Each character cell samples the shapes at its centre; rows step by 2 units because terminal characters are about twice as tall as they are wide, which keeps the circle round.

**Extensions.** Add rotation (a `transform` with a 2×3 matrix); add an `Ellipse` and a `Polygon` with any number of vertices (use the even-odd rule for `contains`); write the SVG to a file and open it in a browser (Module 14); estimate the true area of the scene (overlaps counted once) by sampling `contains` on a fine grid.
:::
