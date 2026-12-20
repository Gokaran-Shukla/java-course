---
title: Design Principles and Patterns
part: Part IV · Building Real Programs
focus: ★★☆ Important
time: 9 h
summary: What makes code easy to change; cohesion and coupling; the SOLID principles with examples and counterexamples; creational patterns (static factory, builder, singleton and why to avoid it, dependency injection); structural patterns (adapter, decorator, proxy, facade, composite); behavioural patterns (strategy, observer, command with undo and redo, state, template method, visitor versus pattern matching, iterator); modern Java versions of the classic patterns with lambdas, records and sealed types; code smells and refactoring step by step. Project: a text editor core with commands, undo/redo, observers, pluggable formatters and a macro recorder.
---

Most of the cost of software is in **changing** it: fixing bugs, adding features, adapting to new requirements. Design principles and patterns are accumulated experience about structuring code so that changes stay local and safe. This module presents the principles first, then the most useful "Gang of Four" patterns (from the 1994 book *Design Patterns*), each in its modern Java form: many patterns that needed several classes in 1994 are now a lambda, a record or a sealed interface.

## 19.1 Cohesion, coupling and SOLID

Two ideas underlie almost all design advice:

- **High cohesion:** each class or module does one well-defined job, and everything in it relates to that job.
- **Low coupling:** classes depend on each other as little as possible, and through small, stable interfaces.

The **SOLID** principles make these concrete for object-oriented code:

| Principle | Meaning | Violation smell |
|---|---|---|
| **S**ingle responsibility | a class has one reason to change | `ReportService` that queries the database, computes totals, formats HTML and sends email |
| **O**pen/closed | open for extension, closed for modification: add behaviour without editing existing code | a growing `switch` on a type code in many places |
| **L**iskov substitution | subtypes must honour their supertype's contract (Module 6) | a subclass that throws `UnsupportedOperationException` for an inherited method |
| **I**nterface segregation | clients shouldn't depend on methods they don't use | a 30-method `Repository` interface every test double must implement |
| **D**ependency inversion | high-level code depends on abstractions, not on low-level details | business logic that calls `new MySqlConnection(...)` directly |

```java
import java.util.List;

// Before: one class with three responsibilities and a hard-wired dependency.
// class InvoiceService {
//     void run() { rows = new MySqlDb().query(...); total = ...; html = "<table>…"; new SmtpMailer().send(html); }
// }

// After: each responsibility behind a small interface; InvoiceService only coordinates.
record Line(String item, int qty, long unitCents) {}

interface InvoiceSource { List<Line> linesFor(String customer); }

interface Formatter { String format(String customer, List<Line> lines, long totalCents); }

interface Sender { void send(String to, String body); }

final class InvoiceService {
    private final InvoiceSource source;
    private final Formatter formatter;
    private final Sender sender;

    InvoiceService(InvoiceSource source, Formatter formatter, Sender sender) {   // dependencies injected
        this.source = source;
        this.formatter = formatter;
        this.sender = sender;
    }

    long invoice(String customer, String email) {
        List<Line> lines = source.linesFor(customer);
        long total = lines.stream().mapToLong(l -> l.qty() * l.unitCents()).sum();
        sender.send(email, formatter.format(customer, lines, total));
        return total;
    }
}

class Main {
    public static void main(String[] args) {
        InvoiceSource fake = c -> List.of(new Line("pen", 3, 150), new Line("pad", 1, 425));
        Formatter plain = (c, lines, total) -> "Invoice for " + c + ": " + lines.size() + " lines, total " + total / 100 + "." + String.format("%02d", total % 100);
        Formatter csv = (c, lines, total) -> String.join("\n", lines.stream().map(l -> l.item() + "," + l.qty() + "," + l.unitCents()).toList());
        Sender console = (to, body) -> System.out.println("to " + to + ":\n" + body.indent(2));

        new InvoiceService(fake, plain, console).invoice("ACME", "billing@acme.example");
        new InvoiceService(fake, csv, console).invoice("ACME", "billing@acme.example");   // new format: no existing code changed
    }
}
```

Adding a CSV format required **no change** to `InvoiceService` (open/closed); each piece can be tested with a fake (Module 16); and the service doesn't know whether invoices come from a database or a file (dependency inversion).

:::quiz multi
Which are signs of poor design?
- [x] A change to the tax rules requires editing the class that renders PDFs
- [x] The same `switch (shape.type)` appears in six methods across the code base
- [ ] A class has a single public method
- [x] A unit test needs a running database to test a pricing calculation
- [ ] Two classes communicate through a small interface
> Each of the three signs points to low cohesion or high coupling: changes spread, and parts can't be used or tested alone.
:::

## 19.2 Creational patterns

**Static factory methods** (`List.of`, `Optional.empty`, `Integer.valueOf`) have names, can return cached instances or subtypes, and can hide the concrete class (Module 5).

**Builder** helps construct objects with many optional parameters, without "telescoping" constructors or a half-initialised mutable object.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class HttpRequest {
    private final String method, url;
    private final List<String> headers;
    private final Duration timeout;
    private final String body;

    private HttpRequest(Builder b) {
        this.method = b.method;
        this.url = b.url;
        this.headers = List.copyOf(b.headers);
        this.timeout = b.timeout;
        this.body = b.body;
    }

    static Builder newBuilder(String url) {
        return new Builder(url);
    }

    @Override
    public String toString() {
        return method + " " + url + " " + headers + " timeout=" + timeout.toSeconds() + "s" + (body == null ? "" : " body=" + body);
    }

    static final class Builder {
        private final String url;
        private String method = "GET";
        private final List<String> headers = new ArrayList<>();
        private Duration timeout = Duration.ofSeconds(30);
        private String body;

        private Builder(String url) {
            this.url = Objects.requireNonNull(url);
        }

        Builder header(String name, String value) {
            headers.add(name + ": " + value);
            return this;                                  // fluent: calls can be chained
        }

        Builder timeout(Duration d) {
            this.timeout = d;
            return this;
        }

        Builder post(String body) {
            this.method = "POST";
            this.body = body;
            return this;
        }

        HttpRequest build() {
            if (method.equals("POST") && body == null) {
                throw new IllegalStateException("POST needs a body");   // validate the whole object once
            }
            return new HttpRequest(this);
        }
    }
}

class Main {
    public static void main(String[] args) {
        HttpRequest get = HttpRequest.newBuilder("https://example.org/api/items").header("Accept", "application/json").build();
        HttpRequest post = HttpRequest.newBuilder("https://example.org/api/items")
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(5))
                .post("{\"name\": \"pen\"}")
                .build();
        System.out.println(get);
        System.out.println(post);
    }
}
```

The JDK's own `java.net.http.HttpRequest` (Module 26) uses exactly this design. For records with few optional fields, "wither" methods (`withTimeout(...)` returning a copy) are a lighter alternative.

**Singleton** (exactly one instance, globally accessible) is easy to write in Java (`enum Registry { INSTANCE; … }`), but it is **global mutable state**: it hides dependencies and makes tests interfere with each other. Prefer creating one instance at start-up and **injecting** it where needed.

**Dependency injection** (DI) means objects receive their collaborators instead of creating or looking them up. Frameworks such as Spring, Guice and Dagger wire large object graphs automatically; in small programs, a `main` method that constructs everything (a "composition root") is enough.

:::exercise A builder with validation
Write `record Pizza(String size, List<String> toppings, boolean extraCheese)` and a nested `static final class Builder` with `Pizza.builder(String size)`, `topping(String t)` (adds, ignoring duplicates, preserving order), `extraCheese()` and `build()`. `build()` throws `IllegalStateException` if the size isn't one of `S`, `M`, `L` or if there are more than 5 toppings; the record's list must be unmodifiable.

```java starter
import java.util.List;

record Pizza(String size, List<String> toppings, boolean extraCheese) {
    static Builder builder(String size) {
        return new Builder();
    }

    static final class Builder {
        Builder topping(String t) {
            return this;
        }

        Builder extraCheese() {
            return this;
        }

        Pizza build() {
            return null;
        }
    }
}
```

```java solution
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

record Pizza(String size, List<String> toppings, boolean extraCheese) {
    Pizza {
        toppings = List.copyOf(toppings);
    }

    static Builder builder(String size) {
        return new Builder(size);
    }

    static final class Builder {
        private final String size;
        private final Set<String> toppings = new LinkedHashSet<>();
        private boolean extraCheese;

        private Builder(String size) {
            this.size = size;
        }

        Builder topping(String t) {
            toppings.add(t);
            return this;
        }

        Builder extraCheese() {
            extraCheese = true;
            return this;
        }

        Pizza build() {
            if (!Set.of("S", "M", "L").contains(size)) {
                throw new IllegalStateException("unknown size " + size);
            }
            if (toppings.size() > 5) {
                throw new IllegalStateException("too many toppings: " + toppings.size());
            }
            return new Pizza(size, List.copyOf(toppings), extraCheese);
        }
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("build", () -> Pizza.builder("M").topping("olive").topping("basil").extraCheese().build(), new Pizza("M", List.of("olive", "basil"), true));
        Check.eq("duplicates ignored, order kept", () -> Pizza.builder("S").topping("ham").topping("pineapple").topping("ham").build().toppings(), List.of("ham", "pineapple"));
        Check.throwsEx("bad size", IllegalStateException.class, () -> Pizza.builder("XL").build());
        Check.throwsEx("too many toppings", IllegalStateException.class, () -> { Pizza.Builder b = Pizza.builder("L"); for (String t : List.of("a", "b", "c", "d", "e", "f")) b.topping(t); b.build(); });
        Check.throwsEx("toppings unmodifiable", UnsupportedOperationException.class, () -> Pizza.builder("S").topping("x").build().toppings().add("y"));
        Check.done();
    }
}
```

**Line by line.** The builder accumulates state in a mutable `LinkedHashSet`, which ignores duplicates and preserves insertion order; each setter returns `this` for chaining. All validation happens once in `build()`, when the whole configuration is known, so an invalid `Pizza` can never be created. `List.copyOf` hands the record an unmodifiable snapshot; the record's compact constructor copies again, so even a `Pizza` created directly can't share a mutable list.
:::

## 19.3 Structural patterns: adapter, decorator, proxy, facade

- **Adapter:** make an existing class fit an interface it wasn't written for (`Arrays.asList` adapts an array to `List`; `InputStreamReader` adapts a byte stream to a `Reader`).
- **Decorator:** wrap an object in another with the **same interface** that adds behaviour: buffering, logging, caching, retrying, compression (the `java.io` streams of Module 14).
- **Proxy:** a stand-in with the same interface that controls access: lazy loading, remote calls, security checks. Java's `java.lang.reflect.Proxy` creates them at run time (Module 25).
- **Facade:** a simple interface over a complicated subsystem (`Files.readString` over channels, buffers and decoders).

```java
import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;

interface PriceService {
    double price(String sku);
}

final class SlowRemotePrices implements PriceService {         // the real thing
    int calls;

    @Override
    public double price(String sku) {
        calls++;
        try {
            Thread.sleep(20);                                   // pretend this is a network call
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return sku.length() * 1.25;
    }
}

final class CachingPrices implements PriceService {            // decorator: same interface, adds caching
    private final PriceService inner;
    private final Map<String, Double> cache = new HashMap<>();

    CachingPrices(PriceService inner) { this.inner = inner; }

    @Override
    public double price(String sku) {
        return cache.computeIfAbsent(sku, inner::price);
    }
}

final class LoggingPrices implements PriceService {            // another decorator: logs every call
    private final PriceService inner;

    LoggingPrices(PriceService inner) { this.inner = inner; }

    @Override
    public double price(String sku) {
        double p = inner.price(sku);
        System.out.println("  price(" + sku + ") = " + p);
        return p;
    }
}

final class LegacyCatalog {                                    // an old class with an incompatible API
    int priceInCents(String productCode) { return productCode.hashCode() & 0xFFF; }
}

class Main {
    public static void main(String[] args) {
        SlowRemotePrices remote = new SlowRemotePrices();
        PriceService svc = new LoggingPrices(new CachingPrices(remote));   // decorators stack
        for (String sku : new String[] {"pen", "pad", "pen", "pen", "ink"}) {
            svc.price(sku);
        }
        System.out.println("remote calls: " + remote.calls + " for 5 lookups");

        LegacyCatalog legacy = new LegacyCatalog();
        PriceService adapted = sku -> legacy.priceInCents(sku) / 100.0;   // adapter as a lambda
        System.out.println("legacy price of pen: " + adapted.price("pen"));

        Function<String, Double> asFunction = svc::price;                 // adapting to a java.util.function type
        System.out.println(asFunction.apply("pad"));
    }
}
```

Decorators compose: logging wraps caching wraps the remote service, and swapping the order changes behaviour (logging *inside* the cache would log only cache misses). Because each decorator implements the same interface, callers can't tell how many layers there are.

:::exercise A retrying decorator
`interface Fetcher { String fetch(String url) throws java.io.IOException; }` — write `final class RetryingFetcher implements Fetcher` that wraps another `Fetcher` and retries up to `maxAttempts` times when it throws `IOException`, rethrowing the last exception (with the earlier ones suppressed) if every attempt fails. Also write `final class CountingFetcher implements Fetcher` that counts calls and delegates. Constructor: `RetryingFetcher(Fetcher inner, int maxAttempts)`.

```java starter
import java.io.IOException;

interface Fetcher {
    String fetch(String url) throws IOException;
}

final class RetryingFetcher implements Fetcher {
    RetryingFetcher(Fetcher inner, int maxAttempts) {
    }

    @Override
    public String fetch(String url) throws IOException {
        return "";
    }
}

final class CountingFetcher implements Fetcher {
    int calls;

    CountingFetcher(Fetcher inner) {
    }

    @Override
    public String fetch(String url) throws IOException {
        return "";
    }
}
```

```java solution
import java.io.IOException;

interface Fetcher {
    String fetch(String url) throws IOException;
}

final class RetryingFetcher implements Fetcher {
    private final Fetcher inner;
    private final int maxAttempts;

    RetryingFetcher(Fetcher inner, int maxAttempts) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts < 1");
        }
        this.inner = inner;
        this.maxAttempts = maxAttempts;
    }

    @Override
    public String fetch(String url) throws IOException {
        IOException first = null;
        for (int attempt = 1; ; attempt++) {
            try {
                return inner.fetch(url);
            } catch (IOException e) {
                if (first == null) {
                    first = e;
                } else {
                    first.addSuppressed(e);
                }
                if (attempt == maxAttempts) {
                    IOException last = e;
                    if (last != first) {
                        last.addSuppressed(first);
                    }
                    throw last;
                }
            }
        }
    }
}

final class CountingFetcher implements Fetcher {
    private final Fetcher inner;
    int calls;

    CountingFetcher(Fetcher inner) {
        this.inner = inner;
    }

    @Override
    public String fetch(String url) throws IOException {
        calls++;
        return inner.fetch(url);
    }
}
```

```java tests
import java.io.IOException;

class Main {
    public static void main(String[] args) {
        Check.eq("succeeds after two failures", () -> {
            int[] n = {0};
            CountingFetcher counter = new CountingFetcher(url -> { if (++n[0] < 3) throw new IOException("flaky " + n[0]); return "page " + url; });
            String r = new RetryingFetcher(counter, 5).fetch("x");
            return r + " after " + counter.calls + " calls";
        }, "page x after 3 calls");
        Check.ok("gives up after maxAttempts and keeps the history", () -> {
            int[] n = {0};
            CountingFetcher counter = new CountingFetcher(url -> { throw new IOException("down " + (++n[0])); });
            try { new RetryingFetcher(counter, 3).fetch("x"); return false; }
            catch (IOException e) { return counter.calls == 3 && e.getMessage().equals("down 3") && e.getSuppressed().length >= 1; }
        });
        Check.eq("no retry on success", () -> { CountingFetcher c = new CountingFetcher(url -> "ok"); new RetryingFetcher(c, 4).fetch("u"); return c.calls; }, 1);
        Check.throwsEx("bad maxAttempts", IllegalArgumentException.class, () -> new RetryingFetcher(url -> "", 0));
        Check.done();
    }
}
```

**Line by line.** Both classes implement `Fetcher` and hold another `Fetcher`, so they can wrap the real implementation or each other in any order; the tests stack a retrying decorator around a counting one around a lambda that fails on demand. Only `IOException` is retried: an unexpected `RuntimeException` (a bug) propagates immediately. Earlier failures are attached as suppressed exceptions so the diagnostic history isn't lost. Real retry decorators also wait between attempts (Module 11's backoff exercise) and only retry operations that are safe to repeat.
:::

## 19.4 Strategy, observer and command

**Strategy:** a family of interchangeable algorithms behind one interface, chosen at run time. In modern Java a strategy is usually a lambda: `Comparator`, `Predicate`, the `Formatter` above.

**Observer:** objects (listeners) register with a subject and are notified when something happens. GUI toolkits, event buses and reactive streams are observers.

**Command:** an action packaged as an object, which can be queued, logged, sent over a network, or **undone**.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.function.Consumer;

final class Account {
    private long balance;
    private final List<Consumer<String>> listeners = new ArrayList<>();      // observers

    void onChange(Consumer<String> listener) {
        listeners.add(listener);
    }

    void adjust(long delta, String why) {
        balance += delta;
        listeners.forEach(l -> l.accept(why + ": " + (delta >= 0 ? "+" : "") + delta + " → " + balance));
    }

    long balance() { return balance; }
}

interface Command {                                    // command with undo
    void execute();

    void undo();

    String name();
}

record Deposit(Account acct, long amount) implements Command {
    public void execute() { acct.adjust(amount, "deposit"); }

    public void undo() { acct.adjust(-amount, "undo deposit"); }

    public String name() { return "deposit " + amount; }
}

record Withdraw(Account acct, long amount) implements Command {
    public void execute() {
        if (acct.balance() < amount) throw new IllegalStateException("insufficient funds");
        acct.adjust(-amount, "withdraw");
    }

    public void undo() { acct.adjust(amount, "undo withdraw"); }

    public String name() { return "withdraw " + amount; }
}

final class History {
    private final Deque<Command> done = new ArrayDeque<>(), undone = new ArrayDeque<>();

    void run(Command c) {
        c.execute();                                    // if this throws, nothing is recorded
        done.push(c);
        undone.clear();                                 // a new action invalidates the redo stack
    }

    void undo() {
        Command c = done.pop();
        c.undo();
        undone.push(c);
    }

    void redo() {
        Command c = undone.pop();
        c.execute();
        done.push(c);
    }

    List<String> log() { return done.stream().map(Command::name).toList().reversed(); }
}

class Main {
    public static void main(String[] args) {
        Account acct = new Account();
        acct.onChange(msg -> System.out.println("  [audit] " + msg));
        acct.onChange(msg -> { if (msg.contains("withdraw")) System.out.println("  [sms] money left your account"); });

        History h = new History();
        h.run(new Deposit(acct, 100));
        h.run(new Withdraw(acct, 30));
        h.run(new Deposit(acct, 50));
        try {
            h.run(new Withdraw(acct, 1000));
        } catch (IllegalStateException e) {
            System.out.println("rejected: " + e.getMessage());
        }
        System.out.println("history " + h.log() + ", balance " + acct.balance());
        h.undo();
        h.undo();
        System.out.println("after two undos: balance " + acct.balance());
        h.redo();
        System.out.println("after redo: balance " + acct.balance() + ", history " + h.log());
    }
}
```

Records make concise commands: each one carries its parameters and knows how to apply and reverse itself. The history needs two stacks, one for undo and one for redo; executing a new command clears the redo stack, as every editor does.

:::exercise An event bus
Write `final class EventBus` where listeners subscribe to an event **type**: `<E> Runnable subscribe(Class<E> type, Consumer<? super E> listener)` returns a `Runnable` that unsubscribes when run; `void publish(Object event)` delivers the event to every listener subscribed to its class **or any supertype or interface** of it, in subscription order; a listener that throws must not stop delivery to the others (collect such exceptions and return their count from `publish`).

```java starter
import java.util.function.Consumer;

final class EventBus {
    <E> Runnable subscribe(Class<E> type, Consumer<? super E> listener) {
        return () -> {};
    }

    int publish(Object event) {
        return 0;
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class EventBus {
    private record Sub(Class<?> type, Consumer<Object> listener) {}

    private final List<Sub> subs = new ArrayList<>();

    <E> Runnable subscribe(Class<E> type, Consumer<? super E> listener) {
        Sub s = new Sub(type, o -> listener.accept(type.cast(o)));
        subs.add(s);
        return () -> subs.remove(s);
    }

    int publish(Object event) {
        int failures = 0;
        for (Sub s : List.copyOf(subs)) {            // copy: listeners may unsubscribe during delivery
            if (s.type().isInstance(event)) {
                try {
                    s.listener().accept(event);
                } catch (RuntimeException e) {
                    failures++;
                }
            }
        }
        return failures;
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.List;

class Main {
    record UserCreated(String name) {}
    record OrderPlaced(int id) {}

    public static void main(String[] args) {
        Check.eq("delivers by type", () -> {
            EventBus bus = new EventBus(); List<String> got = new ArrayList<>();
            bus.subscribe(UserCreated.class, e -> got.add("user " + e.name()));
            bus.subscribe(OrderPlaced.class, e -> got.add("order " + e.id()));
            bus.publish(new UserCreated("ada")); bus.publish(new OrderPlaced(7));
            return got;
        }, List.of("user ada", "order 7"));
        Check.eq("supertype listeners receive everything", () -> {
            EventBus bus = new EventBus(); List<String> got = new ArrayList<>();
            bus.subscribe(Record.class, e -> got.add("record"));
            bus.subscribe(Object.class, e -> got.add("object"));
            bus.publish(new OrderPlaced(1));
            return got;
        }, List.of("record", "object"));
        Check.eq("unsubscribe", () -> {
            EventBus bus = new EventBus(); List<String> got = new ArrayList<>();
            Runnable off = bus.subscribe(String.class, got::add);
            bus.publish("one"); off.run(); bus.publish("two");
            return got;
        }, List.of("one"));
        Check.eq("a failing listener doesn't stop others", () -> {
            EventBus bus = new EventBus(); List<String> got = new ArrayList<>();
            bus.subscribe(String.class, s -> { throw new IllegalStateException("boom"); });
            bus.subscribe(String.class, got::add);
            int failures = bus.publish("hello");
            return failures + " " + got;
        }, "1 [hello]");
        Check.done();
    }
}
```

**Line by line.** Each subscription stores the event class and a wrapped listener that casts the event to the subscribed type with `type.cast`, so the list can hold listeners of different types safely (the type-token technique of Module 9). `isInstance` matches the event's class *and* all its supertypes and interfaces, which is why a `Record` listener receives every record event. The returned `Runnable` closes over its own subscription object, a neat way to return "a handle that undoes this". Delivery iterates over a copy, so a listener that unsubscribes (or subscribes) during delivery doesn't cause a `ConcurrentModificationException`, and each listener's exceptions are caught individually so one faulty observer can't break the rest.
:::

## 19.5 State, visitor and pattern matching

The **state** pattern gives an object different behaviour in each state, with explicit transitions. In modern Java, a sealed interface of records plus a switch is often clearer than a class per state:

```java
import java.time.Duration;
import java.util.List;

sealed interface Order permits Draft, Paid, Shipped, Delivered, Cancelled {}
record Draft(List<String> items) implements Order {}
record Paid(List<String> items, long cents) implements Order {}
record Shipped(List<String> items, String tracking) implements Order {}
record Delivered(List<String> items, Duration took) implements Order {}
record Cancelled(String reason) implements Order {}

sealed interface Event permits Pay, Ship, Deliver, Cancel {}
record Pay(long cents) implements Event {}
record Ship(String tracking) implements Event {}
record Deliver(Duration took) implements Event {}
record Cancel(String reason) implements Event {}

class Main {
    static Order next(Order o, Event e) {                         // the whole state machine in one place
        return switch (o) {
            case Draft d when e instanceof Pay(long c) -> new Paid(d.items(), c);
            case Draft d when e instanceof Cancel(String r) -> new Cancelled(r);
            case Paid p when e instanceof Ship(String t) -> new Shipped(p.items(), t);
            case Paid p when e instanceof Cancel(String r) -> new Cancelled("refunded: " + r);
            case Shipped s when e instanceof Deliver(Duration took) -> new Delivered(s.items(), took);
            default -> throw new IllegalStateException("can't apply " + e + " to " + o.getClass().getSimpleName());
        };
    }

    public static void main(String[] args) {
        Order o = new Draft(List.of("book", "lamp"));
        for (Event e : List.<Event>of(new Pay(4599), new Ship("TRK-77"), new Deliver(Duration.ofDays(2)))) {
            o = next(o, e);
            System.out.println(o);
        }
        try {
            next(o, new Cancel("changed my mind"));
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

The classic **visitor** pattern lets you add operations over a fixed hierarchy without editing its classes, at the cost of `accept`/`visit` boilerplate in every class. With sealed types and pattern-matching `switch` (Module 7), an operation is just a function with an exhaustive switch, and the compiler finds every switch that must handle a new case. That is the visitor pattern without the ceremony.

:::quiz single
Which modern Java feature most directly replaces the classic visitor pattern?
- [ ] Generics
- [ ] Default methods
- [x] Sealed interfaces with exhaustive pattern-matching `switch`
- [ ] The module system
> Both give type-safe dispatch over a closed set of cases with compiler-checked completeness, but the switch needs no `accept` methods in the data classes.
:::

## 19.6 Code smells and refactoring

**Refactoring** means improving the structure of code without changing its behaviour, in small steps, each verified by tests (Module 16). Common **smells** and their cures:

| Smell | Refactoring |
|---|---|
| long method | extract method; replace temp with query |
| long parameter list | introduce parameter object (a record); builder |
| duplicated code | extract method or class; template method; higher-order function |
| primitive obsession (`String email`, `long cents` everywhere) | value types (`Email`, `Money` records) |
| switch on type codes | polymorphism, or a sealed type with exhaustive switches in one place |
| feature envy (a method uses another class's data more than its own) | move the method |
| shotgun surgery (one change touches many classes) | gather responsibilities into one class |
| comments explaining confusing code | rename, extract, simplify until the comment is unnecessary |
| mutable shared state | immutability; confine state to one owner |

:::exercise Refactor a long method
The starter's `Report.summary` works but mixes parsing, validation, computation and formatting, and uses a "magic" array of results. Refactor it into small methods with a `record Stats(int count, double min, double max, double mean)` and a `static Stats stats(List<Double> values)`, keeping **exactly the same output** for every input (the tests check the old behaviour).

```java starter
import java.util.ArrayList;
import java.util.List;

class Report {
    static String summary(String csv) {
        List<Double> v = new ArrayList<>();
        int bad = 0;
        for (String p : csv.split(",")) {
            p = p.strip();
            if (p.isEmpty()) continue;
            try { v.add(Double.parseDouble(p)); } catch (NumberFormatException e) { bad++; }
        }
        double[] r = {Double.MAX_VALUE, -Double.MAX_VALUE, 0};
        for (double d : v) { if (d < r[0]) r[0] = d; if (d > r[1]) r[1] = d; r[2] += d; }
        if (v.isEmpty()) return "no data" + (bad > 0 ? " (" + bad + " bad)" : "");
        return String.format("n=%d min=%.2f max=%.2f mean=%.2f", v.size(), r[0], r[1], r[2] / v.size()) + (bad > 0 ? " (" + bad + " bad)" : "");
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;

record Stats(int count, double min, double max, double mean) {}

record Parsed(List<Double> values, int bad) {}

class Report {
    static String summary(String csv) {
        Parsed p = parse(csv);
        String body = p.values().isEmpty() ? "no data" : format(stats(p.values()));
        return body + badSuffix(p.bad());
    }

    static Parsed parse(String csv) {
        List<Double> values = new ArrayList<>();
        int bad = 0;
        for (String part : csv.split(",")) {
            String s = part.strip();
            if (s.isEmpty()) {
                continue;
            }
            try {
                values.add(Double.parseDouble(s));
            } catch (NumberFormatException e) {
                bad++;
            }
        }
        return new Parsed(values, bad);
    }

    static Stats stats(List<Double> values) {
        double min = Double.MAX_VALUE, max = -Double.MAX_VALUE, sum = 0;
        for (double d : values) {
            min = Math.min(min, d);
            max = Math.max(max, d);
            sum += d;
        }
        return new Stats(values.size(), min, max, sum / values.size());
    }

    static String format(Stats s) {
        return String.format("n=%d min=%.2f max=%.2f mean=%.2f", s.count(), s.min(), s.max(), s.mean());
    }

    static String badSuffix(int bad) {
        return bad > 0 ? " (" + bad + " bad)" : "";
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("normal", () -> Report.summary("3, 1.5, 4, 1"), "n=4 min=1.00 max=4.00 mean=2.38");
        Check.eq("with bad values", () -> Report.summary("2, x, 4,, y"), "n=2 min=2.00 max=4.00 mean=3.00 (2 bad)");
        Check.eq("no data", () -> Report.summary(" , "), "no data");
        Check.eq("only bad", () -> Report.summary("a,b"), "no data (2 bad)");
        Check.eq("negative", () -> Report.summary("-5,-1"), "n=2 min=-5.00 max=-1.00 mean=-3.00");
        Check.eq("stats record", () -> Report.stats(List.of(1.0, 2.0, 6.0)), new Stats(3, 1.0, 6.0, 3.0));
        Check.done();
    }
}
```

**Line by line.** Each method now does one thing and has a name that says what: `parse` turns text into values plus a count of failures (a small record replaces two "out" variables), `stats` computes numbers, `format` produces text, and `badSuffix` removes the duplicated suffix expression. The magic `double[] r` with positional meanings becomes a named record. `summary` reads like a description of the algorithm. Because the tests pin down the original behaviour (including edge cases like "only bad values"), the refactoring could be done in small steps, running the tests after each one; that safety net is what makes refactoring routine rather than risky.
:::

## Challenge questions

**1.** Why is "favour composition over inheritance" compatible with the template method pattern, which uses inheritance?

:::answer Answer
The advice targets *implementation* inheritance across unrelated or undocumented boundaries, where subclasses depend on internal details (the fragile base class problem of Module 6). Template method is inheritance used deliberately: the base class is **designed** for extension, makes the algorithm `final`, and documents exactly which hook methods subclasses may override and when they're called. Even so, a strategy object (or lambda) passed into a final class often achieves the same flexibility with less coupling.
:::

**2.** A team proposes a `Utils` class with 80 static methods used everywhere. Which principles does this strain?

:::answer Answer
Single responsibility and cohesion (the class has many unrelated reasons to change), and dependency inversion (every caller is coupled to one concrete class; static methods can't be swapped for test doubles). It also becomes a merge-conflict hotspot. Better: put each function next to the type it operates on (an instance method of a value type, a static factory on that type), or in small focused classes (`Strings`, `Money`), and inject behaviour that needs to vary.
:::

**3.** When is the observer pattern dangerous?

:::answer Answer
When listeners are registered and never removed, the subject keeps them (and everything they reference) alive: a classic Java memory leak. When notification order matters but isn't specified, or a listener modifies the subject during notification (re-entrancy). When one slow or failing listener blocks or breaks the others. And when chains of observers form hidden control flow that's hard to follow or debug. Mitigations: unsubscribe handles (as in the event bus exercise), weak references for long-lived subjects, isolating listener failures, and asynchronous delivery for slow listeners.
:::

## Module project: a text editor core

**Goal.** Build the core of a text editor, independent of any user interface:

- a `Document` holding lines of text, changed only through **commands** (`InsertText`, `DeleteRange`, `ReplaceAll`) that can be **undone and redone**, with consecutive single-character insertions merged into one undo step;
- **observers** notified after every change (a status line showing line/word counts, and a "dirty" flag);
- pluggable **formatter strategies** (`trim trailing spaces`, `title case headings`, `wrap at N columns`) applied as one undoable command;
- a **macro recorder** that records commands and replays them (the command pattern makes this trivial).

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.UnaryOperator;

final class Document {
    private final StringBuilder text = new StringBuilder();
    private final List<Consumer<Document>> observers = new ArrayList<>();

    void addObserver(Consumer<Document> o) { observers.add(o); }

    String text() { return text.toString(); }

    int length() { return text.length(); }

    void insert(int pos, String s) { text.insert(pos, s); changed(); }

    String delete(int from, int to) {
        String removed = text.substring(from, to);
        text.delete(from, to);
        changed();
        return removed;
    }

    void setText(String s) { text.setLength(0); text.append(s); changed(); }

    private void changed() { observers.forEach(o -> o.accept(this)); }
}

interface Command {
    void apply(Document d);

    void revert(Document d);

    default Command mergeWith(Command next) { return null; }      // null: can't merge

    String describe();
}

record InsertText(int pos, String s) implements Command {
    public void apply(Document d) { d.insert(pos, s); }

    public void revert(Document d) { d.delete(pos, pos + s.length()); }

    public Command mergeWith(Command next) {                         // typing "abc" is one undo step
        if (next instanceof InsertText(int p, String t) && p == pos + s.length() && !t.contains("\n") && !s.endsWith(" ")) {
            return new InsertText(pos, s + t);
        }
        return null;
    }

    public String describe() { return "insert \"" + s.replace("\n", "⏎") + "\" at " + pos; }
}

final class DeleteRange implements Command {
    private final int from, to;
    private String removed = "";

    DeleteRange(int from, int to) { this.from = from; this.to = to; }

    public void apply(Document d) { removed = d.delete(from, to); }

    public void revert(Document d) { d.insert(from, removed); }

    public String describe() { return "delete " + from + ".." + to; }
}

final class ReplaceAll implements Command {                         // used by formatters: whole-text replacement
    private final String name;
    private final UnaryOperator<String> transform;
    private String before;

    ReplaceAll(String name, UnaryOperator<String> transform) { this.name = name; this.transform = transform; }

    public void apply(Document d) { before = d.text(); d.setText(transform.apply(before)); }

    public void revert(Document d) { d.setText(before); }

    public String describe() { return "format: " + name; }
}

final class Editor {
    final Document doc = new Document();
    private final Deque<Command> undo = new ArrayDeque<>(), redo = new ArrayDeque<>();
    private List<Command> recording;

    void run(Command c) {
        c.apply(doc);
        Command merged = undo.isEmpty() ? null : undo.peek().mergeWith(c);
        if (merged != null) {
            undo.pop();
            undo.push(merged);
        } else {
            undo.push(c);
        }
        redo.clear();
        if (recording != null) recording.add(c);
    }

    void type(String s) {                                             // simulate typing character by character
        for (char ch : s.toCharArray()) run(new InsertText(doc.length(), String.valueOf(ch)));
    }

    boolean undo() {
        if (undo.isEmpty()) return false;
        Command c = undo.pop();
        c.revert(doc);
        redo.push(c);
        return true;
    }

    boolean redo() {
        if (redo.isEmpty()) return false;
        Command c = redo.pop();
        c.apply(doc);
        undo.push(c);
        return true;
    }

    void startRecording() { recording = new ArrayList<>(); }

    List<Command> stopRecording() {
        List<Command> macro = List.copyOf(recording);
        recording = null;
        return macro;
    }

    void play(List<Command> macro, UnaryOperator<Command> adapt) {
        for (Command c : macro) run(adapt.apply(c));
    }

    List<String> undoStack() { return undo.stream().map(Command::describe).toList(); }
}

final class Formatters {
    static UnaryOperator<String> trimTrailing() {
        return s -> s.lines().map(String::stripTrailing).reduce((a, b) -> a + "\n" + b).orElse("");
    }

    static UnaryOperator<String> titleCaseHeadings() {
        return s -> s.lines().map(l -> !l.startsWith("# ") ? l
                : "# " + java.util.Arrays.stream(l.substring(2).split(" "))
                        .map(w -> w.isEmpty() ? w : Character.toUpperCase(w.charAt(0)) + w.substring(1))
                        .reduce((a, b) -> a + " " + b).orElse(""))
                .reduce((a, b) -> a + "\n" + b).orElse("");
    }

    static UnaryOperator<String> wrap(int width) {
        return s -> s.lines().map(line -> {
            StringBuilder out = new StringBuilder(), cur = new StringBuilder();
            for (String w : line.split(" ")) {
                if (cur.length() > 0 && cur.length() + 1 + w.length() > width) {
                    out.append(cur).append('\n');
                    cur.setLength(0);
                }
                cur.append(cur.length() > 0 ? " " : "").append(w);
            }
            return out.append(cur).toString();
        }).reduce((a, b) -> a + "\n" + b).orElse("");
    }
}

class Main {
    public static void main(String[] args) {
        Editor ed = new Editor();
        boolean[] dirty = {false};
        ed.doc.addObserver(d -> dirty[0] = true);
        String[] status = {""};
        ed.doc.addObserver(d -> status[0] = d.text().lines().count() + " lines, "
                + (d.text().isBlank() ? 0 : d.text().trim().split("\\s+").length) + " words");

        ed.type("# design patterns in java   \n");
        ed.type("Patterns are reusable solutions to recurring design problems in software. ");
        ed.type("Modern Java expresses many of them with lambdas, records and sealed types.   ");
        System.out.println("status: " + status[0] + ", dirty " + dirty[0] + ", undo steps " + ed.undoStack().size());

        ed.run(new ReplaceAll("trim trailing spaces", Formatters.trimTrailing()));
        ed.run(new ReplaceAll("title case headings", Formatters.titleCaseHeadings()));
        ed.run(new ReplaceAll("wrap at 40", Formatters.wrap(40)));
        System.out.println("---\n" + ed.doc.text() + "\n---");
        System.out.println("undo stack (newest first): " + ed.undoStack().subList(0, 4) + " …");

        ed.undo();
        System.out.println("after undoing the wrap, line count: " + ed.doc.text().lines().count());
        ed.redo();

        ed.startRecording();
        ed.run(new InsertText(0, "DRAFT — "));
        ed.run(new InsertText(ed.doc.length(), "\n(end)"));
        List<Command> macro = ed.stopRecording();
        ed.undo();
        ed.undo();
        ed.play(macro, c -> c instanceof InsertText(int p, String s) && s.startsWith("\n") ? new InsertText(ed.doc.length(), s) : c);
        System.out.println("after replaying the macro:\n" + ed.doc.text().lines().findFirst().orElse("") + " … " + ed.doc.text().lines().reduce((a, b) -> b).orElse(""));

        int undos = 0;
        while (ed.undo()) undos++;
        System.out.println("undid " + undos + " steps; document is now empty: " + ed.doc.text().isEmpty() + "; status: " + status[0]);
    }
}
```

**Commands and the document.** The document has only three low-level operations, and nothing outside `Editor.run`, `undo` and `redo` calls them, so every change is reversible. Each command stores what it needs to revert itself: `InsertText` knows its position and text, `DeleteRange` saves the removed text when applied, `ReplaceAll` saves the whole previous text.

**Merging keystrokes.** Typing character by character would create one undo step per letter. `mergeWith` lets a command absorb the next one: consecutive insertions at the end of the previous one merge, but a newline or a space ends the group, so undo removes a word at a time, like real editors. `Editor.run` asks the top of the undo stack whether it can merge before pushing.

**Observers.** Two listeners react to every change without the document knowing what they do: one sets a dirty flag, the other recomputes the status line. Adding an autosave or a syntax highlighter would be one more `addObserver`.

**Formatters are strategies:** each is a `UnaryOperator<String>`, and `ReplaceAll` turns any of them into an undoable command, so all formatting composes with undo for free.

**Macros.** Because actions are objects, recording a macro is just keeping a list of commands, and replaying it is running them again. The `adapt` function shows the subtlety of real macros: the second recorded insertion was "at the end of the document", which is a different position when replayed, so it's re-targeted.

**Extensions.** Add a cursor and selection, with commands relative to the cursor; save and load documents with the dirty flag reset by an observer; implement a "find and replace" command; persist the command log so a crashed session can be restored (event sourcing).
:::
