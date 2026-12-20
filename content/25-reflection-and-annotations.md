---
title: Reflection, Annotations and Method Handles
part: Part VI · Professional Java
focus: ★★☆ Important
time: 8 h
summary: Class objects and the ways to obtain them; inspecting fields, methods, constructors, modifiers, records, enums and sealed hierarchies at run time; creating objects and invoking methods reflectively; generic type information that survives erasure; accessibility, setAccessible and the module system; defining annotations with retention and targets, and reading them at run time; building small frameworks (test discovery, validation, dependency injection) with annotations; dynamic proxies; method handles and var handles as fast, type-safe alternatives; the cost of reflection; compile-time annotation processing. Project: a JSON serialiser and deserialiser for records and collections driven by reflection and annotations.
---

Most code knows its types at compile time. **Reflection** lets a program examine and use types it only discovers at run time: list a class's fields, call a method by name, create an object from a class name in a configuration file. It's how frameworks work: JUnit finds your `@Test` methods, Spring injects dependencies, Jackson turns objects into JSON, Hibernate maps them to tables. **Annotations** are the metadata those frameworks read. This module shows how to use both, how to build small frameworks yourself, and the faster, safer **method handles** that modern libraries use instead.

## 25.1 Class objects

Every type has a `java.lang.Class` object describing it.

```java
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

class Main {
    sealed interface Shape permits Circle, Square {}
    record Circle(double r) implements Shape {}
    record Square(double side) implements Shape {}
    enum Color { RED, GREEN }

    public static void main(String[] args) throws ClassNotFoundException {
        Class<String> a = String.class;                         // class literal
        Class<?> b = "hello".getClass();                        // from an object (its run-time class)
        Class<?> c = Class.forName("java.util.ArrayList");      // from a name, e.g. read from a config file
        Class<?> d = int[].class, e = int.class;                // arrays and primitives have Class objects too

        System.out.println(a == b);
        System.out.println(c.getName() + " extends " + c.getSuperclass().getSimpleName() + " implements "
                + Arrays.stream(c.getInterfaces()).map(Class::getSimpleName).toList());
        System.out.println(d.getName() + " component " + d.getComponentType() + ", primitive " + e.isPrimitive());
        System.out.println("List is an interface: " + List.class.isInterface()
                + "; ArrayList is a List: " + List.class.isAssignableFrom(ArrayList.class));
        System.out.println("String is final: " + Modifier.isFinal(String.class.getModifiers()));
        System.out.println("Circle is a record: " + Circle.class.isRecord() + ", components "
                + Arrays.stream(Circle.class.getRecordComponents()).map(rc -> rc.getType() + " " + rc.getName()).toList());
        System.out.println("Shape is sealed, permits " + Arrays.stream(Shape.class.getPermittedSubclasses()).map(Class::getSimpleName).toList());
        System.out.println("Color constants " + Arrays.toString(Color.class.getEnumConstants()));
        System.out.println("module of String: " + String.class.getModule().getName()
                + ", package " + String.class.getPackageName());
    }
}
```

`getClass()` gives the **run-time** class, so `List<String> l = new ArrayList<>(); l.getClass()` is `ArrayList.class`. `Class<T>` is generic: `String.class` has type `Class<String>`, which is what makes type tokens work (Module 9).

## 25.2 Inspecting and using members

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;

class Account {
    private final String owner;
    private long balance;
    public static int created;

    public Account(String owner, long balance) {
        this.owner = owner;
        this.balance = balance;
        created++;
    }

    public void deposit(long amount) {
        if (amount <= 0) throw new IllegalArgumentException("amount must be positive");
        balance += amount;
    }

    private String secret() {
        return "owner=" + owner + " balance=" + balance;
    }

    @Override
    public String toString() {
        return owner + ": " + balance;
    }
}

class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Class<Account> cls = Account.class;
        for (Field f : cls.getDeclaredFields()) {
            System.out.println("field  " + Modifier.toString(f.getModifiers()) + " " + f.getType().getSimpleName() + " " + f.getName());
        }
        for (Method m : cls.getDeclaredMethods()) {
            System.out.println("method " + Modifier.toString(m.getModifiers()) + " " + m.getReturnType().getSimpleName() + " " + m.getName()
                    + Arrays.stream(m.getParameterTypes()).map(Class::getSimpleName).toList());
        }

        Constructor<Account> ctor = cls.getConstructor(String.class, long.class);
        Account acct = ctor.newInstance("Ada", 100L);                  // like new Account("Ada", 100)
        Method deposit = cls.getMethod("deposit", long.class);
        deposit.invoke(acct, 50L);                                      // like acct.deposit(50)
        System.out.println("after reflective deposit: " + acct);

        try {
            deposit.invoke(acct, -5L);
        } catch (InvocationTargetException e) {                         // the method's own exception is wrapped
            System.out.println("deposit threw " + e.getCause());
        }

        Field balance = cls.getDeclaredField("balance");
        balance.setAccessible(true);                                    // bypass private (allowed: same module)
        balance.setLong(acct, 1_000_000);
        Method secret = cls.getDeclaredMethod("secret");
        secret.setAccessible(true);
        System.out.println("private method says: " + secret.invoke(acct));
        System.out.println("static field created = " + cls.getField("created").getInt(null));
    }
}
```

| Method | Returns |
|---|---|
| `getFields()`, `getMethods()`, `getConstructors()` | **public** members, including inherited ones (not for constructors) |
| `getDeclaredFields()`, `getDeclaredMethods()`, `getDeclaredConstructors()` | **all** members declared in this class, any access, not inherited |
| `getMethod(name, paramTypes…)`, `getDeclaredField(name)`… | one member, or `NoSuchMethodException` / `NoSuchFieldException` |
| `invoke(target, args…)`, `get(target)`, `set(target, value)` | use it (`null` target for static members) |

Reflection trades compile-time checks for run-time ones: a misspelled method name is a `NoSuchMethodException` in production instead of a compile error, and exceptions thrown by invoked methods arrive wrapped in `InvocationTargetException`.

**Accessibility and modules.** `setAccessible(true)` suppresses Java's access checks for `private` members, but since Java 9 the **module system** limits it: you may only break into packages that are **open** to your module (`opens` in `module-info.java`, Module 15). Reflecting into the JDK's internals (for example `String`'s private `value` array) throws `InaccessibleObjectException` unless the JVM is started with `--add-opens`.

:::quiz multi
Which statements are true?
- [x] `getDeclaredMethods()` returns private methods declared in the class
- [ ] `getMethods()` returns private methods
- [x] An exception thrown inside a reflectively invoked method arrives wrapped in `InvocationTargetException`
- [x] Reflection can create an instance from a class name known only at run time
- [ ] `setAccessible(true)` works on any class in any module
> Strong encapsulation (Module 15) means deep reflection needs the target package to be opened to the caller.
:::

:::exercise A reflective toString
Write `static String describe(Object o)` in class `Inspect` returning `"ClassName{field1=value1, field2=value2}"` with **all non-static fields** declared in the object's class **and its superclasses** (superclass fields first, in declaration order), using `getDeclaredFields`, `setAccessible` and `Field.get`. `null` prints as `"null"`.

```java starter
class Inspect {
    static String describe(Object o) {
        return o.toString();
    }
}
```

```java solution
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

class Inspect {
    static String describe(Object o) {
        if (o == null) {
            return "null";
        }
        Deque<Class<?>> chain = new ArrayDeque<>();
        for (Class<?> c = o.getClass(); c != null && c != Object.class; c = c.getSuperclass()) {
            chain.push(c);                              // superclasses end up first
        }
        List<String> parts = new ArrayList<>();
        for (Class<?> c : chain) {
            for (Field f : c.getDeclaredFields()) {
                if (Modifier.isStatic(f.getModifiers()) || f.isSynthetic()) {
                    continue;
                }
                f.setAccessible(true);
                try {
                    parts.add(f.getName() + "=" + f.get(o));
                } catch (IllegalAccessException e) {
                    parts.add(f.getName() + "=?");
                }
            }
        }
        return o.getClass().getSimpleName() + "{" + String.join(", ", parts) + "}";
    }
}
```

```java tests
class Animal {
    private final String name;
    protected int legs;
    static int count = 0;

    Animal(String name, int legs) { this.name = name; this.legs = legs; }
}

class Dog extends Animal {
    private final boolean goodBoy;
    private String toy;

    Dog(String name, boolean goodBoy, String toy) { super(name, 4); this.goodBoy = goodBoy; this.toy = toy; }
}

class Main {
    record Pt(int x, int y) {}

    public static void main(String[] args) {
        Check.eq("with superclass fields", () -> Inspect.describe(new Dog("Rex", true, null)), "Dog{name=Rex, legs=4, goodBoy=true, toy=null}");
        Check.eq("record", () -> Inspect.describe(new Pt(3, 4)), "Pt{x=3, y=4}");
        Check.eq("null", () -> Inspect.describe(null), "null");
        Check.done();
    }
}
```

**Line by line.** Walking `getSuperclass()` up to `Object` and pushing each class onto a deque reverses the order, so the most general class comes first, matching how the object was constructed. `getDeclaredFields` returns fields in declaration order in practice (the specification doesn't promise any order, which is why serialisation frameworks sort or use annotations). Static fields belong to the class, not the object, and synthetic fields (such as an inner class's hidden reference to its outer instance) are generated by the compiler, so both are skipped. `setAccessible(true)` works here because the classes are in the program's own (unnamed) module.
:::

## 25.3 Generic type information

Erasure removes type arguments from *objects* (Module 9), but **declarations** keep them: a field declared `List<String> names` records `List<String>` in the class file, and reflection can read it.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

class Main {
    static class Inventory {
        List<String> names;
        Map<String, List<Integer>> stockByWarehouse;
        int count;
    }

    static abstract class TypeRef<T> {                     // "super type token": capture T in a subclass
        final Type type = ((ParameterizedType) getClass().getGenericSuperclass()).getActualTypeArguments()[0];
    }

    static String show(Type t) {
        if (t instanceof ParameterizedType p) {
            StringBuilder sb = new StringBuilder(((Class<?>) p.getRawType()).getSimpleName()).append('<');
            Type[] args = p.getActualTypeArguments();
            for (int i = 0; i < args.length; i++) sb.append(i > 0 ? ", " : "").append(show(args[i]));
            return sb.append('>').toString();
        }
        return t instanceof Class<?> c ? c.getSimpleName() : t.getTypeName();
    }

    public static void main(String[] args) {
        for (Field f : Inventory.class.getDeclaredFields()) {
            System.out.println(f.getName() + ": raw " + f.getType().getSimpleName() + ", generic " + show(f.getGenericType()));
        }
        TypeRef<Map<String, List<Double>>> ref = new TypeRef<>() {};   // an anonymous subclass records the argument
        System.out.println("captured by a type token: " + show(ref.type));
    }
}
```

The **super type token** trick (an anonymous subclass of a generic class) is how libraries such as Jackson (`TypeReference`) and Guice (`TypeLiteral`) let you say "deserialise as a `Map<String, List<Double>>`" despite erasure.

## 25.4 Annotations

An **annotation** attaches metadata to a declaration. You've used `@Override`, `@FunctionalInterface`, `@SuppressWarnings`, `@SafeVarargs` and `@Deprecated`. You can define your own:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)                       // keep it in the class file AND visible to reflection
@Target(ElementType.METHOD)                               // only allowed on methods
@interface Route {
    String value();                                       // the element named "value" can be set without its name
    String method() default "GET";
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Controller {
    String prefix() default "";
}

@Controller(prefix = "/api")
class UserController {
    @Route("/users")
    public String list() { return "[ada, grace]"; }

    @Route(value = "/users", method = "POST")
    public String create() { return "created"; }

    public String helper() { return "not a route"; }
}

class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Class<UserController> cls = UserController.class;
        String prefix = cls.getAnnotation(Controller.class).prefix();
        Object controller = cls.getDeclaredConstructor().newInstance();
        for (Method m : cls.getDeclaredMethods()) {
            Route r = m.getAnnotation(Route.class);
            if (r != null) {
                System.out.printf("%-4s %-12s -> %s() = %s%n", r.method(), prefix + r.value(), m.getName(), m.invoke(controller));
            }
        }
    }
}
```

| Meta-annotation | Meaning |
|---|---|
| `@Retention(SOURCE)` | discarded by the compiler (`@Override`, `@SuppressWarnings`): for tools and compile-time checks |
| `@Retention(CLASS)` | in the class file but not visible to reflection (the default) |
| `@Retention(RUNTIME)` | readable with `getAnnotation` at run time: what frameworks need |
| `@Target(…)` | where it may appear: `TYPE`, `METHOD`, `FIELD`, `PARAMETER`, `RECORD_COMPONENT`, `TYPE_USE`… |
| `@Inherited`, `@Repeatable`, `@Documented` | inherited by subclasses, may appear several times, shown in Javadoc |

Annotation elements may be primitives, `String`, `Class`, enums, other annotations, or arrays of these, and their defaults must be compile-time constants.

:::exercise Discover and run tests by annotation
Write a `@Test` annotation (runtime retention, on methods) and a runner `static String run(Class<?> testClass)` in class `MiniJUnit` that creates a **new instance per test** with the no-argument constructor, invokes every method annotated with `@Test` in **alphabetical order of method name**, and returns a report like `"alpha ok; beta FAILED: boom; 1 passed, 1 failed"`. A test fails if it throws; report the cause's message (unwrap `InvocationTargetException`).

```java starter
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Test {}

class MiniJUnit {
    static String run(Class<?> testClass) {
        return "";
    }
}
```

```java solution
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Test {}

class MiniJUnit {
    static String run(Class<?> testClass) {
        List<Method> tests = Arrays.stream(testClass.getDeclaredMethods())
                .filter(m -> m.isAnnotationPresent(Test.class))
                .sorted(Comparator.comparing(Method::getName))
                .toList();
        List<String> lines = new ArrayList<>();
        int passed = 0, failed = 0;
        for (Method m : tests) {
            try {
                Object instance = testClass.getDeclaredConstructor().newInstance();
                m.setAccessible(true);
                m.invoke(instance);
                lines.add(m.getName() + " ok");
                passed++;
            } catch (InvocationTargetException e) {
                lines.add(m.getName() + " FAILED: " + e.getCause().getMessage());
                failed++;
            } catch (ReflectiveOperationException e) {
                lines.add(m.getName() + " ERROR: " + e);
                failed++;
            }
        }
        lines.add(passed + " passed, " + failed + " failed");
        return String.join("; ", lines);
    }
}
```

```java tests
class CounterTests {
    int counter = 0;

    @Test void beta() { if (++counter != 1) throw new IllegalStateException("shared state: " + counter); }
    @Test void alpha() { counter++; if (counter != 1) throw new IllegalStateException("shared state"); }
    @Test void gamma() { throw new AssertionError("boom"); }
    void notATest() { throw new IllegalStateException("should never run"); }
}

class Main {
    public static void main(String[] args) {
        Check.eq("runs annotated methods in order with fresh instances", () -> MiniJUnit.run(CounterTests.class),
                "alpha ok; beta ok; gamma FAILED: boom; 2 passed, 1 failed");
        Check.done();
    }
}
```

**Line by line.** The annotation has `RUNTIME` retention, otherwise `isAnnotationPresent` would never see it. Methods are discovered with `getDeclaredMethods`, filtered by annotation and sorted by name, since reflection gives no ordering guarantee. A new instance per test (as JUnit does) means `alpha` and `beta` each see `counter == 0`, which the tests verify. `setAccessible(true)` allows package-private test methods. `InvocationTargetException` wraps whatever the test threw, so the report unwraps it to show the real failure. This is the core of JUnit's engine; Module 16's project can now discover its tests this way.
:::

## 25.5 Building a framework: validation by annotation

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.RecordComponent;
import java.util.ArrayList;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.RECORD_COMPONENT) @interface NotBlank {}
@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.RECORD_COMPONENT) @interface Range { int min(); int max(); }
@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.RECORD_COMPONENT) @interface Pattern { String regex(); String message(); }

record SignUp(@NotBlank String name,
              @Pattern(regex = "[^@\\s]+@[^@\\s]+\\.[a-z]{2,}", message = "is not an email address") String email,
              @Range(min = 13, max = 130) int age) {}

final class Validator {
    static List<String> validate(Record r) {
        List<String> errors = new ArrayList<>();
        for (RecordComponent rc : r.getClass().getRecordComponents()) {
            Object value;
            try {
                value = rc.getAccessor().invoke(r);              // call the accessor, e.g. email()
            } catch (ReflectiveOperationException e) {
                throw new IllegalStateException(e);
            }
            if (rc.isAnnotationPresent(NotBlank.class) && (value == null || value.toString().isBlank())) {
                errors.add(rc.getName() + " must not be blank");
            }
            Range range = rc.getAnnotation(Range.class);
            if (range != null && value instanceof Integer i && (i < range.min() || i > range.max())) {
                errors.add(rc.getName() + " must be between " + range.min() + " and " + range.max());
            }
            Pattern p = rc.getAnnotation(Pattern.class);
            if (p != null && (value == null || !value.toString().matches(p.regex()))) {
                errors.add(rc.getName() + " " + p.message());
            }
        }
        return errors;
    }
}

class Main {
    public static void main(String[] args) {
        System.out.println(Validator.validate(new SignUp("Ada", "ada@example.org", 36)));
        System.out.println(Validator.validate(new SignUp(" ", "not-an-email", 7)));
    }
}
```

The validator knows nothing about `SignUp`: it works on any record annotated with these constraints. That is exactly how Jakarta Bean Validation (`@NotNull`, `@Size`, `@Email`) works, with many more constraint types and better messages. Compare it with the lambda-based rules of Module 11: annotations put the constraints next to the data, while lambdas are checked by the compiler and easier to compose.

## 25.6 Dynamic proxies

`java.lang.reflect.Proxy` creates, at run time, an object that implements any interfaces you name, routing every call to an **`InvocationHandler`**. Proxies implement cross-cutting behaviour (logging, timing, caching, transactions, remote calls) once, for any interface.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

interface Repository {
    String find(int id);

    List<String> all();
}

final class SlowRepository implements Repository {
    public String find(int id) {
        try { Thread.sleep(30); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        return "record-" + id;
    }

    public List<String> all() { return List.of("record-1", "record-2"); }
}

class Main {
    @SuppressWarnings("unchecked")
    static <T> T traced(T target, Class<T> iface) {
        InvocationHandler h = (proxy, method, args) -> {
            long t0 = System.nanoTime();
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException e) {
                throw e.getCause();                              // rethrow the real exception
            } finally {
                System.out.printf("  %s(%s) took %.1f ms%n", method.getName(),
                        args == null ? "" : Arrays.toString(args), (System.nanoTime() - t0) / 1e6);
            }
        };
        return (T) Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[] {iface}, h);
    }

    @SuppressWarnings("unchecked")
    static <T> T cached(T target, Class<T> iface) {
        Map<List<Object>, Object> cache = new HashMap<>();
        return (T) Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[] {iface}, (proxy, method, args) -> {
            List<Object> key = List.of(method.getName(), Arrays.asList(args == null ? new Object[0] : args));
            if (!cache.containsKey(key)) {
                cache.put(key, method.invoke(target, args));
            }
            return cache.get(key);
        });
    }

    public static void main(String[] args) {
        Repository repo = traced(cached(new SlowRepository(), Repository.class), Repository.class);
        System.out.println(repo.find(7));
        System.out.println(repo.find(7));                        // served from the cache
        System.out.println(repo.all());
        System.out.println("proxy class: " + repo.getClass().getSimpleName() + ", is a Repository: " + (repo instanceof Repository));
    }
}
```

Dynamic proxies only implement **interfaces**; frameworks that proxy classes (Spring, Hibernate, Mockito) generate subclasses with bytecode libraries such as ByteBuddy.

:::exercise A read-only proxy
Write `static <T> T readOnly(T target, Class<T> iface)` in class `Guard` that returns a proxy forwarding every call to `target`, except that any method whose name starts with `set`, `add`, `remove`, `put` or `clear` throws `UnsupportedOperationException("read-only: <methodName>")`. Exceptions thrown by the target must reach the caller unwrapped.

```java starter
class Guard {
    static <T> T readOnly(T target, Class<T> iface) {
        return target;
    }
}
```

```java solution
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.List;

class Guard {
    private static final List<String> MUTATORS = List.of("set", "add", "remove", "put", "clear");

    @SuppressWarnings("unchecked")
    static <T> T readOnly(T target, Class<T> iface) {
        return (T) Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[] {iface}, (proxy, method, args) -> {
            String name = method.getName();
            if (MUTATORS.stream().anyMatch(name::startsWith)) {
                throw new UnsupportedOperationException("read-only: " + name);
            }
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
        });
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

class Main {
    @SuppressWarnings("unchecked")
    public static void main(String[] args) {
        List<String> backing = new ArrayList<>(List.of("a", "b"));
        Check.eq("reads pass through", () -> { List<String> ro = Guard.readOnly(backing, List.class); return ro.size() + ro.get(1); }, "2b");
        Check.throwsEx("add blocked", UnsupportedOperationException.class, () -> Guard.readOnly(backing, List.class).add("c"));
        Check.throwsEx("clear blocked", UnsupportedOperationException.class, () -> Guard.readOnly(backing, List.class).clear());
        Check.throwsEx("target exceptions unwrapped", IndexOutOfBoundsException.class, () -> Guard.readOnly(backing, List.class).get(10));
        Check.eq("works for maps too", () -> { Map<String, Integer> ro = Guard.readOnly(new TreeMap<>(Map.of("x", 1)), Map.class); return ro.get("x"); }, 1);
        Check.done();
    }
}
```

**Line by line.** One `InvocationHandler` lambda handles every method of the interface: it checks the method name against the list of mutator prefixes and either throws or forwards with `method.invoke`. Unwrapping `InvocationTargetException` with `throw e.getCause()` makes the proxy transparent: callers see the target's own exceptions (the handler may throw any `Throwable`, which the proxy machinery rethrows if it's unchecked or declared). The same proxy code works for `List`, `Map` or any interface. (Name-based rules are fragile; `Collections.unmodifiableList` is the real-world solution for collections.)
:::

## 25.7 Method handles, var handles and the cost of reflection

`java.lang.invoke.MethodHandle` is a typed, directly executable reference to a method, constructor or field, created through a `Lookup` that checks access **once**. The JIT can inline method-handle calls like ordinary calls when the handle is a constant (`static final`), so they are the modern foundation for frameworks, lambdas and `invokedynamic`. `VarHandle` gives atomic and ordered access to fields and array elements (what `AtomicInteger` and `ConcurrentHashMap` use internally).

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.lang.reflect.Method;

class Main {
    static final class Counter {
        volatile int value;
    }

    static final MethodHandle LENGTH;
    static final MethodHandle CONCAT;
    static final VarHandle VALUE;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            LENGTH = lookup.findVirtual(String.class, "length", MethodType.methodType(int.class));
            CONCAT = lookup.findVirtual(String.class, "concat", MethodType.methodType(String.class, String.class));
            VALUE = lookup.findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) throws Throwable {
        System.out.println((int) LENGTH.invokeExact("method handles") + " " + (String) CONCAT.invokeExact("var", "handles"));
        MethodHandle shout = MethodHandles.filterReturnValue(CONCAT,
                MethodHandles.lookup().findVirtual(String.class, "toUpperCase", MethodType.methodType(String.class)));
        System.out.println((String) shout.invokeExact("hello, ", "world"));

        Counter c = new Counter();
        System.out.println(VALUE.compareAndSet(c, 0, 5) + " " + (int) VALUE.getAndAdd(c, 2) + " " + c.value);

        Method reflective = String.class.getMethod("length");
        String s = "benchmark me";
        int n = 20_000_000;
        for (int round = 0; round < 3; round++) {
            long t0 = System.nanoTime(), a = 0;
            for (int i = 0; i < n; i++) a += s.length();
            long t1 = System.nanoTime(), b = 0;
            for (int i = 0; i < n; i++) b += (int) LENGTH.invokeExact(s);
            long t2 = System.nanoTime(), r = 0;
            for (int i = 0; i < n; i++) r += (Integer) reflective.invoke(s);
            long t3 = System.nanoTime();
            System.out.printf("direct %4d ms | method handle %4d ms | reflection %4d ms  (%b)%n",
                    (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, (t3 - t2) / 1_000_000, a == b && b == r);
        }
    }
}
```

- `invokeExact` requires the call site's types to match the handle's type exactly (hence the casts); `invoke` adapts types at some cost.
- Since Java 18, core reflection (`Method.invoke`) is itself implemented with method handles (JEP 416), so it's much faster than it used to be, but it still boxes arguments and results and checks access on every call.
- Cache `Method`, `Field` and `MethodHandle` objects: looking them up is far more expensive than using them.

**Compile-time annotation processing.** Annotations can also be processed by the **compiler**: an annotation processor (`javax.annotation.processing.Processor`) runs inside `javac`, reads annotations and **generates new source files**. Dagger (dependency injection), MapStruct (mappers), Immutables and AutoValue work this way: no reflection at run time, errors at compile time, and fast start-up (important for GraalVM native images, where reflection needs configuration).

:::quiz multi
Which statements are true?
- [x] A `static final` `MethodHandle` can be inlined by the JIT like a normal call
- [x] Annotation processors run inside the compiler and can generate source code
- [ ] Reflection can read the type argument of a `List<String>` object at run time
- [x] Reflection can read the declared generic type `List<String>` of a field
- [ ] `RetentionPolicy.SOURCE` annotations are visible through `getAnnotation`
> Objects don't carry type arguments (erasure), but declarations in class files do.
:::

## Challenge questions

**1.** Why do frameworks increasingly move from run-time reflection to compile-time annotation processing or code generation?

:::answer Answer
Reflection defers errors to run time (a misspelled property is found when the code path runs), slows start-up (scanning classes, reading annotations, generating proxies), defeats some JIT optimisations, needs deep access that the module system restricts, and must be configured explicitly for ahead-of-time compilation (GraalVM Native Image). Generated code is ordinary, readable Java: the compiler checks it, it starts instantly and it works with strong encapsulation. The cost is a more complicated build.
:::

**2.** A JSON library sets private `final` fields of your classes. How can that work, and what prevents it from working on JDK classes?

:::answer Answer
Through deep reflection: `Field.setAccessible(true)` followed by `Field.set`, which, for non-static `final` fields of ordinary classes, is permitted reflectively (it is not permitted for `static final` fields, record fields or hidden classes). It works on your classes because they're in the unnamed module or in a package your `module-info` **opens** to the library. JDK packages aren't opened to application code, so `setAccessible` on their private members throws `InaccessibleObjectException` unless the JVM is started with `--add-opens`. For records, well-behaved libraries use the canonical constructor instead.
:::

**3.** Why does `Method.invoke` wrap exceptions in `InvocationTargetException` instead of throwing them directly?

:::answer Answer
To distinguish failures of the reflective machinery (wrong argument types, inaccessible method, null target: `IllegalArgumentException`, `IllegalAccessException`) from exceptions thrown by the invoked method itself. Without wrapping, an `IllegalArgumentException` could mean either "you called it wrongly" or "the method rejected its argument". The original exception is available as `getCause()`.
:::

## Module project: a reflective JSON mapper

**Goal.** Write `Json`, a small JSON library for records:

- `toJson(Object)`: serialise strings (with escapes), numbers, booleans, `null`, enums, `List`s, `Map`s with string keys, and **any record**, by reflecting over its components;
- annotations on record components: `@JsonName("…")` to rename a property and `@JsonIgnore` to skip it;
- a small **parser** from JSON text to `Object` (`Map`, `List`, `String`, `Double`, `Boolean`, `null`);
- `fromJson(String, Class<R>)`: build a record by converting each parsed property to its component's declared type (including `List<…>` of records, using the generic type information) and calling the **canonical constructor**;
- round-trip a nested structure and show the output.

:::answer Full solution with line-by-line explanation
```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Constructor;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.RECORD_COMPONENT) @interface JsonName { String value(); }
@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.RECORD_COMPONENT) @interface JsonIgnore {}

final class Json {
    // ---------------------------------------------------------------- writing
    static String toJson(Object o) {
        StringBuilder sb = new StringBuilder();
        write(o, sb);
        return sb.toString();
    }

    private static void write(Object o, StringBuilder sb) {
        switch (o) {
            case null -> sb.append("null");
            case String s -> quote(s, sb);
            case Number n -> sb.append(n);
            case Boolean b -> sb.append(b);
            case Enum<?> e -> quote(e.name(), sb);
            case List<?> l -> {
                sb.append('[');
                for (int i = 0; i < l.size(); i++) {
                    if (i > 0) sb.append(',');
                    write(l.get(i), sb);
                }
                sb.append(']');
            }
            case Map<?, ?> m -> {
                sb.append('{');
                boolean first = true;
                for (Map.Entry<?, ?> e : m.entrySet()) {
                    if (!first) sb.append(',');
                    first = false;
                    quote(String.valueOf(e.getKey()), sb);
                    sb.append(':');
                    write(e.getValue(), sb);
                }
                sb.append('}');
            }
            case Record r -> {
                sb.append('{');
                boolean first = true;
                for (RecordComponent rc : r.getClass().getRecordComponents()) {
                    if (rc.isAnnotationPresent(JsonIgnore.class)) continue;
                    if (!first) sb.append(',');
                    first = false;
                    quote(nameOf(rc), sb);
                    sb.append(':');
                    try {
                        write(rc.getAccessor().invoke(r), sb);
                    } catch (ReflectiveOperationException ex) {
                        throw new IllegalStateException(ex);
                    }
                }
                sb.append('}');
            }
            default -> throw new IllegalArgumentException("can't serialise " + o.getClass());
        }
    }

    private static String nameOf(RecordComponent rc) {
        JsonName n = rc.getAnnotation(JsonName.class);
        return n != null ? n.value() : rc.getName();
    }

    private static void quote(String s, StringBuilder sb) {
        sb.append('"');
        for (char c : s.toCharArray()) {
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                }
            }
        }
        sb.append('"');
    }

    // ---------------------------------------------------------------- parsing
    static Object parse(String text) {
        int[] pos = {0};
        Object v = value(text, pos);
        skipWs(text, pos);
        if (pos[0] != text.length()) throw new IllegalArgumentException("trailing characters at " + pos[0]);
        return v;
    }

    private static Object value(String s, int[] p) {
        skipWs(s, p);
        if (p[0] >= s.length()) throw new IllegalArgumentException("unexpected end of input");
        char c = s.charAt(p[0]);
        if (c == '{') {
            p[0]++;
            Map<String, Object> m = new LinkedHashMap<>();
            skipWs(s, p);
            if (s.charAt(p[0]) == '}') { p[0]++; return m; }
            while (true) {
                skipWs(s, p);
                String key = (String) value(s, p);
                skipWs(s, p);
                expect(s, p, ':');
                m.put(key, value(s, p));
                skipWs(s, p);
                if (s.charAt(p[0]) == ',') { p[0]++; continue; }
                expect(s, p, '}');
                return m;
            }
        }
        if (c == '[') {
            p[0]++;
            List<Object> l = new ArrayList<>();
            skipWs(s, p);
            if (s.charAt(p[0]) == ']') { p[0]++; return l; }
            while (true) {
                l.add(value(s, p));
                skipWs(s, p);
                if (s.charAt(p[0]) == ',') { p[0]++; continue; }
                expect(s, p, ']');
                return l;
            }
        }
        if (c == '"') {
            StringBuilder sb = new StringBuilder();
            p[0]++;
            while (s.charAt(p[0]) != '"') {
                char ch = s.charAt(p[0]++);
                if (ch == '\\') {
                    char esc = s.charAt(p[0]++);
                    switch (esc) {
                        case 'n' -> sb.append('\n');
                        case 't' -> sb.append('\t');
                        case 'u' -> { sb.append((char) Integer.parseInt(s.substring(p[0], p[0] + 4), 16)); p[0] += 4; }
                        default -> sb.append(esc);
                    }
                } else {
                    sb.append(ch);
                }
            }
            p[0]++;
            return sb.toString();
        }
        if (s.startsWith("true", p[0])) { p[0] += 4; return true; }
        if (s.startsWith("false", p[0])) { p[0] += 5; return false; }
        if (s.startsWith("null", p[0])) { p[0] += 4; return null; }
        int start = p[0];
        while (p[0] < s.length() && "+-0123456789.eE".indexOf(s.charAt(p[0])) >= 0) p[0]++;
        if (start == p[0]) throw new IllegalArgumentException("unexpected '" + c + "' at " + start);
        return Double.parseDouble(s.substring(start, p[0]));
    }

    private static void skipWs(String s, int[] p) { while (p[0] < s.length() && Character.isWhitespace(s.charAt(p[0]))) p[0]++; }

    private static void expect(String s, int[] p, char c) {
        if (s.charAt(p[0]) != c) throw new IllegalArgumentException("expected '" + c + "' at " + p[0]);
        p[0]++;
    }

    // ---------------------------------------------------------------- binding to records
    static <R extends Record> R fromJson(String text, Class<R> type) {
        return type.cast(convert(parse(text), type));
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static Object convert(Object v, Type target) {
        if (v == null) return null;
        if (target instanceof ParameterizedType pt && pt.getRawType() == List.class) {
            Type elem = pt.getActualTypeArguments()[0];
            List<Object> out = new ArrayList<>();
            for (Object x : (List<?>) v) out.add(convert(x, elem));
            return List.copyOf(out);
        }
        Class<?> cls = (Class<?>) (target instanceof ParameterizedType pt ? pt.getRawType() : target);
        if (cls == String.class) return v;
        if (cls == int.class || cls == Integer.class) return ((Double) v).intValue();
        if (cls == long.class || cls == Long.class) return ((Double) v).longValue();
        if (cls == double.class || cls == Double.class) return v;
        if (cls == boolean.class || cls == Boolean.class) return v;
        if (cls.isEnum()) return Enum.valueOf((Class<? extends Enum>) cls, (String) v);
        if (cls.isRecord()) {
            Map<String, Object> m = (Map<String, Object>) v;
            RecordComponent[] comps = cls.getRecordComponents();
            Object[] args = new Object[comps.length];
            Class<?>[] types = new Class<?>[comps.length];
            for (int i = 0; i < comps.length; i++) {
                types[i] = comps[i].getType();
                args[i] = comps[i].isAnnotationPresent(JsonIgnore.class) ? defaultValue(types[i])
                        : convert(m.get(nameOf(comps[i])), comps[i].getGenericType());
                if (args[i] == null && types[i].isPrimitive()) args[i] = defaultValue(types[i]);
            }
            try {
                Constructor<?> canonical = cls.getDeclaredConstructor(types);
                canonical.setAccessible(true);
                return canonical.newInstance(args);
            } catch (ReflectiveOperationException e) {
                throw new IllegalArgumentException("can't build " + cls.getSimpleName() + ": " + e.getCause(), e);
            }
        }
        throw new IllegalArgumentException("unsupported type " + target);
    }

    private static Object defaultValue(Class<?> t) {
        if (t == int.class) return 0;
        if (t == long.class) return 0L;
        if (t == double.class) return 0.0;
        if (t == boolean.class) return false;
        return null;
    }
}

enum Level { BEGINNER, INTERMEDIATE, EXPERT }

record Lesson(String title, int minutes) {}

record Course(@JsonName("course_title") String title,
              Level level,
              List<Lesson> lessons,
              boolean published,
              @JsonIgnore String internalNotes) {}

class Main {
    public static void main(String[] args) {
        Course c = new Course("Java Mastery \"2026\"", Level.EXPERT,
                List.of(new Lesson("How Java works", 420), new Lesson("Generics", 540)), true, "draft pricing");
        String json = Json.toJson(c);
        System.out.println(json);

        Course back = Json.fromJson(json, Course.class);
        System.out.println(back);
        System.out.println("round trip equal (ignoring the ignored field): "
                + back.equals(new Course(c.title(), c.level(), c.lessons(), c.published(), null)));

        Object generic = Json.parse("{\"a\": [1, 2.5, true, null], \"b\": {\"nested\": \"\\u00e9t\\u00e9\"}}");
        System.out.println(generic + "  ->  " + Json.toJson(generic));
        try {
            Json.parse("{\"unterminated\": [1, 2}");
        } catch (IllegalArgumentException e) {
            System.out.println("parse error: " + e.getMessage());
        }
    }
}
```

**Serialising by reflection.** `write` is one pattern-matching `switch` over the kinds of value JSON can represent. The `Record` case asks the record's class for its components, in declaration order, reads each value by invoking its accessor method, and uses the `@JsonName` annotation (if present) as the property name. `@JsonIgnore` components are skipped. Nothing in `Json` mentions `Course` or `Lesson`: any record works.

**Parsing** is a recursive-descent parser (Module 27 builds a bigger one) with one method per JSON construct, sharing a position through a one-element array. Objects become `LinkedHashMap`s (preserving key order), arrays `ArrayList`s, and all numbers `Double`, as in JavaScript.

**Binding.** `convert` turns the generic parsed value into the declared Java type. The crucial step is `getGenericType()` on each record component: it returns `List<Lesson>` rather than just `List`, so the converter knows to build `Lesson` records for each element, defeating erasure with the declaration's metadata. Records are built through their **canonical constructor** (found by the component types), so any validation in a compact constructor runs; ignored or missing primitive components get default values.

**What's missing** compared with Jackson or Gson: ordinary classes with getters and setters, `Optional`, dates, polymorphic types (a sealed interface could add a `"type"` property), streaming for large documents, and good error messages with paths. But the architecture is the same.

**Extensions.** Support sealed interfaces of records with a discriminator property; add pretty printing with indentation; cache the reflection results (components, accessors, constructors) per class with `ClassValue`; replace `Method.invoke` with method handles and benchmark the difference.
:::
