---
title: Testing
part: Part IV · Building Real Programs
focus: ★★★ Core
time: 9 h
summary: Why automated tests pay for themselves; the anatomy of a unit test (arrange, act, assert); JUnit 5 (@Test, assertions, assertThrows, @BeforeEach, @ParameterizedTest, @Nested, @DisplayName) and AssertJ; what to test (boundaries, equivalence classes, error paths); test doubles (dummies, stubs, fakes, spies, mocks) and Mockito; designing for testability with dependency injection and Clock; test-driven development step by step; property-based testing with random inputs and shrinking; coverage and mutation testing; integration tests and Testcontainers. Project: a miniature test framework with assertions, fixtures, parameterised and property-based tests and a report.
---

Every program is tested; the only question is whether by the programmer, automatically and repeatedly, or by users in production. **Automated tests** are small programs that check your code does what you intend. They catch regressions the moment they're introduced, document how code is meant to be used, and make it safe to refactor. This module covers the tools (JUnit 5, assertion and mocking libraries), the techniques (choosing test cases, test doubles, test-driven development, property-based testing) and the design habits that make code testable.

Every exercise in this course has already been checked by tests: the `Check` harness you've been using is a small assertion library. In this module you'll write tests yourself, and finish by building your own test framework.

## 16.1 The anatomy of a test

A good unit test checks **one behaviour** of a small unit (a method or a class) and follows the **Arrange–Act–Assert** pattern:

```java
import java.util.ArrayList;
import java.util.List;

final class ShoppingCart {
    private final List<Long> pricesCents = new ArrayList<>();

    void add(long priceCents) {
        if (priceCents < 0) {
            throw new IllegalArgumentException("negative price");
        }
        pricesCents.add(priceCents);
    }

    long totalCents() {
        long sum = pricesCents.stream().mapToLong(Long::longValue).sum();
        return pricesCents.size() >= 3 ? sum * 90 / 100 : sum;      // 10% off for 3+ items
    }
}

class Main {
    static int passed, failed;

    static void check(String name, boolean ok) {
        System.out.println((ok ? "  ✓ " : "  ✗ ") + name);
        if (ok) passed++; else failed++;
    }

    public static void main(String[] args) {
        // Arrange
        ShoppingCart cart = new ShoppingCart();
        cart.add(1000);
        cart.add(500);
        // Act
        long total = cart.totalCents();
        // Assert
        check("two items cost their sum", total == 1500);

        ShoppingCart three = new ShoppingCart();
        three.add(1000);
        three.add(1000);
        three.add(1000);
        check("three items get 10% off", three.totalCents() == 2700);

        check("empty cart costs nothing", new ShoppingCart().totalCents() == 0);

        boolean threw = false;
        try {
            new ShoppingCart().add(-1);
        } catch (IllegalArgumentException e) {
            threw = true;
        }
        check("negative prices are rejected", threw);
        System.out.println(passed + " passed, " + failed + " failed");
    }
}
```

**Properties of good tests ("FIRST"):** **F**ast (milliseconds, so you run them constantly), **I**ndependent (no shared state; any order), **R**epeatable (same result every time, on every machine: no real clocks, random seeds or network), **S**elf-validating (pass or fail, no reading output), **T**imely (written with the code, not months later).

## 16.2 JUnit 5

**JUnit 5** (JUnit Jupiter) is the standard test framework. Tests live in `src/test/java`, mirroring the package of the code under test, and the build tool runs them (`mvn test`, `./gradlew test`).

```java norun
package org.example.shop;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

@DisplayName("ShoppingCart")
class ShoppingCartTest {
    private ShoppingCart cart;

    @BeforeEach                                  // runs before every test: a fresh fixture
    void setUp() {
        cart = new ShoppingCart();
    }

    @Test
    void emptyCartCostsNothing() {
        assertEquals(0, cart.totalCents());
    }

    @Test
    @DisplayName("three or more items get 10% off")
    void bulkDiscount() {
        cart.add(1000);
        cart.add(1000);
        cart.add(1000);
        assertEquals(2700, cart.totalCents(), "3 × 10.00 with 10% off");
    }

    @Test
    void rejectsNegativePrices() {
        IllegalArgumentException e = assertThrows(IllegalArgumentException.class, () -> cart.add(-1));
        assertTrue(e.getMessage().contains("negative"));
    }

    @ParameterizedTest(name = "{0} items at 10.00 cost {1}")
    @CsvSource({"1, 1000", "2, 2000", "3, 2700", "10, 9000"})
    void discountBoundary(int items, long expected) {
        for (int i = 0; i < items; i++) cart.add(1000);
        assertEquals(expected, cart.totalCents());
    }

    @ParameterizedTest
    @ValueSource(longs = {-1, -100, Long.MIN_VALUE})
    void allNegativePricesRejected(long price) {
        assertThrows(IllegalArgumentException.class, () -> cart.add(price));
    }

    @Nested
    class WhenItemsAreAdded {
        @BeforeEach
        void addTwo() { cart.add(300); cart.add(700); }

        @Test
        void totalIsTheSum() { assertEquals(1000, cart.totalCents()); }
    }

    @Test
    void allPropertiesAtOnce() {
        cart.add(250);
        assertAll(                               // reports every failure, not just the first
                () -> assertEquals(250, cart.totalCents()),
                () -> assertTimeout(java.time.Duration.ofMillis(50), () -> cart.totalCents()));
    }
}
```

| Annotation / method | Purpose |
|---|---|
| `@Test` | a test method (package-private is fine) |
| `@BeforeEach`, `@AfterEach`, `@BeforeAll`, `@AfterAll` | fixtures: set up and tear down |
| `@ParameterizedTest` + `@ValueSource`, `@CsvSource`, `@MethodSource` | one test, many inputs |
| `@Nested`, `@DisplayName`, `@Tag`, `@Disabled` | organisation and reporting |
| `assertEquals(expected, actual)` | **expected first**: the failure message depends on it |
| `assertThrows(Type.class, executable)` | the code must throw that type; returns the exception |
| `assertAll`, `assertTimeout`, `assertIterableEquals`, `assertArrayEquals` | grouped, timing and collection assertions |

**AssertJ** offers fluent assertions with excellent failure messages: `assertThat(list).hasSize(3).contains("a").doesNotContain("z");`.

:::quiz single
Why does JUnit create a new instance of the test class for each test method by default?
- [ ] To use more memory
- [x] So that tests can't share mutable state through fields and can run in any order
- [ ] Because `@Test` methods must be static
- [ ] To make tests run in parallel
> Independence is the "I" of FIRST. `@BeforeEach` rebuilds the fixture for every test as well.
:::

## 16.3 Choosing test cases

You can't test every input, so choose inputs that are most likely to reveal bugs:

- **Equivalence classes:** inputs the code should treat the same way. For "10% off for 3+ items", the classes are 0 items, 1–2 items, 3+ items. Test one from each.
- **Boundaries:** bugs cluster at the edges of classes: 2 and 3 items, empty and one element, `Integer.MAX_VALUE`, the last day of a month, an empty string.
- **Error paths:** invalid inputs, `null`, failures of collaborators (a file that doesn't exist, a network timeout).
- **Special values:** zero, negative numbers, `NaN`, duplicates, unsorted input, Unicode, very large inputs.

:::exercise Find the bug with boundary tests
The method `Grader.grade(int score)` should return `"A"` for 90–100, `"B"` for 80–89, `"C"` for 70–79, `"F"` for 0–69, and throw `IllegalArgumentException` outside 0–100. The starter implementation has **two** bugs. Fix them; the tests exercise every boundary.

```java starter
class Grader {
    static String grade(int score) {
        if (score < 0 || score > 101) {
            throw new IllegalArgumentException("score out of range: " + score);
        }
        if (score > 90) {
            return "A";
        } else if (score >= 80) {
            return "B";
        } else if (score >= 70) {
            return "C";
        }
        return "F";
    }
}
```

```java solution
class Grader {
    static String grade(int score) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score out of range: " + score);
        }
        if (score >= 90) {
            return "A";
        } else if (score >= 80) {
            return "B";
        } else if (score >= 70) {
            return "C";
        }
        return "F";
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("100 → A", () -> Grader.grade(100), "A");
        Check.eq("90 → A", () -> Grader.grade(90), "A");
        Check.eq("89 → B", () -> Grader.grade(89), "B");
        Check.eq("80 → B", () -> Grader.grade(80), "B");
        Check.eq("79 → C", () -> Grader.grade(79), "C");
        Check.eq("70 → C", () -> Grader.grade(70), "C");
        Check.eq("69 → F", () -> Grader.grade(69), "F");
        Check.eq("0 → F", () -> Grader.grade(0), "F");
        Check.throwsEx("-1 rejected", IllegalArgumentException.class, () -> Grader.grade(-1));
        Check.throwsEx("101 rejected", IllegalArgumentException.class, () -> Grader.grade(101));
        Check.done();
    }
}
```

**Line by line.** Both bugs are off-by-one errors at boundaries, exactly where boundary tests look: `score > 90` gives 90 a `B`, and `score > 101` accepts 101. A test with a typical value from each class (95, 85, 75, 50) would have passed; only tests at the edges (89/90, 100/101) catch them. Notice that each check has a descriptive name: when one fails, its name says what broke without reading code.
:::

## 16.4 Test doubles and dependency injection

A unit often depends on things you don't want in a unit test: a database, the network, the clock, a random number generator. Replace them with **test doubles**:

| Double | What it is | Example |
|---|---|---|
| dummy | passed but never used | a `null`-safe placeholder argument |
| stub | returns canned answers | an exchange-rate service that always says 1.1 |
| fake | a working, simplified implementation | an in-memory repository instead of a database |
| spy | records how it was called | counts emails "sent" |
| mock | pre-programmed with expectations, verifies them | "`charge` must be called once with 2700" |

Doubles only work if the code lets you swap dependencies. That is **dependency injection**: pass collaborators in (usually through the constructor) instead of creating them inside.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

interface MemberRepository {                         // the dependency, as an interface
    Optional<String> emailOf(String memberId);
}

interface Mailer {
    void send(String to, String subject);
}

final class ReminderService {
    private final MemberRepository members;
    private final Mailer mailer;
    private final Clock clock;                       // injected: tests decide what "today" is

    ReminderService(MemberRepository members, Mailer mailer, Clock clock) {
        this.members = members;
        this.mailer = mailer;
        this.clock = clock;
    }

    int remindOverdue(Map<String, LocalDate> dueDates) {
        LocalDate today = LocalDate.now(clock);
        int sent = 0;
        for (var e : dueDates.entrySet()) {
            if (e.getValue().isBefore(today)) {
                Optional<String> email = members.emailOf(e.getKey());
                if (email.isPresent()) {
                    mailer.send(email.get(), "Your book was due on " + e.getValue());
                    sent++;
                }
            }
        }
        return sent;
    }
}

class Main {
    public static void main(String[] args) {
        Map<String, String> data = new HashMap<>(Map.of("m1", "ada@example.org", "m2", "bob@example.org"));
        MemberRepository fakeRepo = id -> Optional.ofNullable(data.get(id));          // a fake
        List<String> outbox = new ArrayList<>();
        Mailer spyMailer = (to, subject) -> outbox.add(to + " | " + subject);         // a spy
        Clock fixed = Clock.fixed(Instant.parse("2026-12-20T09:00:00Z"), ZoneOffset.UTC);

        ReminderService svc = new ReminderService(fakeRepo, spyMailer, fixed);
        int n = svc.remindOverdue(Map.of(
                "m1", LocalDate.of(2026, 12, 10),       // overdue
                "m2", LocalDate.of(2026, 12, 25),       // not yet due
                "m3", LocalDate.of(2026, 11, 1)));      // overdue, but no email on file
        System.out.println("sent " + n + ": " + outbox);
        System.out.println(n == 1 && outbox.get(0).startsWith("ada@") ? "✓ only m1 was reminded" : "✗ unexpected");
    }
}
```

Because the interfaces have a single method, lambdas make excellent hand-written doubles. For larger interfaces, **Mockito** generates them:

```java norun
MemberRepository repo = mock(MemberRepository.class);
when(repo.emailOf("m1")).thenReturn(Optional.of("ada@example.org"));
Mailer mailer = mock(Mailer.class);

new ReminderService(repo, mailer, fixedClock).remindOverdue(Map.of("m1", LocalDate.of(2026, 12, 10)));

verify(mailer).send(eq("ada@example.org"), contains("2026-12-10"));
verifyNoMoreInteractions(mailer);
```

**Don't over-mock.** Tests that verify every internal call break whenever the implementation changes, even when behaviour is unchanged. Prefer fakes and checking *outcomes* (what was sent, what was stored) over verifying *interactions*; mock only at boundaries you don't own (network, external services).

:::quiz multi
Which changes make `class Invoice { String number() { return "INV-" + LocalDate.now() + "-" + new Random().nextInt(1000); } }` testable?
- [x] Pass a `Clock` into the constructor and use `LocalDate.now(clock)`
- [x] Pass a `Random` (or an `IntSupplier`) into the constructor
- [ ] Make `number()` static
- [ ] Add a `Thread.sleep` so the date is stable
- [x] Pass a `Supplier<String>` that generates the suffix
> Anything that varies between runs (time, randomness, environment) must be injectable for tests to be repeatable.
:::

:::exercise A fake repository
Write `final class InMemoryUserRepo implements UserRepo` for

```java norun
interface UserRepo {
    void save(User u);                       // insert or replace by id
    Optional<User> findById(int id);
    List<User> findByCity(String city);      // sorted by name
    boolean delete(int id);                  // true if something was deleted
}
record User(int id, String name, String city) {}
```

It must be a faithful, working implementation (a **fake**) so that services using `UserRepo` can be tested without a database.

```java starter
import java.util.List;
import java.util.Optional;

record User(int id, String name, String city) {}

interface UserRepo {
    void save(User u);
    Optional<User> findById(int id);
    List<User> findByCity(String city);
    boolean delete(int id);
}

final class InMemoryUserRepo implements UserRepo {
    public void save(User u) {
    }

    public Optional<User> findById(int id) {
        return Optional.empty();
    }

    public List<User> findByCity(String city) {
        return List.of();
    }

    public boolean delete(int id) {
        return false;
    }
}
```

```java solution
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record User(int id, String name, String city) {}

interface UserRepo {
    void save(User u);
    Optional<User> findById(int id);
    List<User> findByCity(String city);
    boolean delete(int id);
}

final class InMemoryUserRepo implements UserRepo {
    private final Map<Integer, User> byId = new HashMap<>();

    public void save(User u) {
        byId.put(u.id(), Objects.requireNonNull(u));
    }

    public Optional<User> findById(int id) {
        return Optional.ofNullable(byId.get(id));
    }

    public List<User> findByCity(String city) {
        return byId.values().stream()
                .filter(u -> u.city().equals(city))
                .sorted(Comparator.comparing(User::name))
                .toList();
    }

    public boolean delete(int id) {
        return byId.remove(id) != null;
    }
}
```

```java tests
import java.util.List;
import java.util.Optional;

class Main {
    static UserRepo sample() {
        UserRepo r = new InMemoryUserRepo();
        r.save(new User(1, "Ada", "London"));
        r.save(new User(2, "Grace", "Arlington"));
        r.save(new User(3, "Alan", "London"));
        return r;
    }

    public static void main(String[] args) {
        Check.eq("findById", () -> sample().findById(2), Optional.of(new User(2, "Grace", "Arlington")));
        Check.eq("findById missing", () -> sample().findById(9), Optional.empty());
        Check.eq("findByCity sorted", () -> sample().findByCity("London"), List.of(new User(1, "Ada", "London"), new User(3, "Alan", "London")));
        Check.eq("save replaces", () -> { UserRepo r = sample(); r.save(new User(1, "Ada Lovelace", "London")); return r.findById(1).map(User::name).orElse("?"); }, "Ada Lovelace");
        Check.ok("delete", () -> { UserRepo r = sample(); return r.delete(1) && !r.delete(1) && r.findById(1).isEmpty(); });
        Check.throwsEx("save(null) fails fast", NullPointerException.class, () -> sample().save(null));
        Check.done();
    }
}
```

**Line by line.** A `HashMap` keyed by ID gives the replace-on-save behaviour a database upsert would have. `findByCity` filters and sorts, returning an unmodifiable list from `toList()`, so a test can't accidentally rely on mutating query results. `Map.remove` returns the removed value or `null`, which gives the boolean `delete` needs. A fake like this must itself be correct; it is often worth running the same test suite against the fake and the real implementation ("contract tests").
:::

## 16.5 Test-driven development

**TDD** reverses the usual order: write a failing test first, then just enough code to pass it, then improve the code. The cycle is short (minutes) and has three steps:

1. **Red:** write a small test for the next bit of behaviour; run it and see it fail (this proves the test can fail).
2. **Green:** write the simplest code that makes it pass.
3. **Refactor:** clean up the code and the tests while everything stays green.

A worked example, building a function that formats a list of names in English ("Ada", "Ada and Bob", "Ada, Bob and Cy"):

```java
import java.util.List;

class Main {
    // After five red-green-refactor cycles. The tests below were written one at a time,
    // each before the code that made it pass:
    //   1. no names        -> ""                (return "")
    //   2. one name        -> "Ada"             (return names.get(0))
    //   3. two names       -> "Ada and Bob"     (special case for size 2)
    //   4. three names     -> "Ada, Bob and Cy" (generalise: join all but last with ", ")
    //   5. Oxford option   -> "Ada, Bob, and Cy" (new parameter; refactor to one code path)
    static String join(List<String> names, boolean oxford) {
        int n = names.size();
        if (n <= 1) {
            return n == 0 ? "" : names.get(0);
        }
        String head = String.join(", ", names.subList(0, n - 1));
        return head + (oxford && n > 2 ? ", and " : " and ") + names.get(n - 1);
    }

    static void expect(String actual, String expected) {
        System.out.println((actual.equals(expected) ? "✓ " : "✗ ") + "\"" + actual + "\"" + (actual.equals(expected) ? "" : " expected \"" + expected + "\""));
    }

    public static void main(String[] args) {
        expect(join(List.of(), false), "");
        expect(join(List.of("Ada"), false), "Ada");
        expect(join(List.of("Ada", "Bob"), false), "Ada and Bob");
        expect(join(List.of("Ada", "Bob", "Cy"), false), "Ada, Bob and Cy");
        expect(join(List.of("Ada", "Bob", "Cy"), true), "Ada, Bob, and Cy");
        expect(join(List.of("Ada", "Bob"), true), "Ada and Bob");
    }
}
```

TDD's benefits: every line of code is covered by a test that was seen to fail; the design is shaped by how it's used (tests are the first client); and progress comes in small, safe steps. It works best for logic with clear inputs and outputs, and less well for exploratory work or user interfaces.

## 16.6 Property-based testing

Example-based tests check specific cases that you thought of. **Property-based tests** state a rule that must hold for *all* inputs, then check it against hundreds of random inputs, finding cases you didn't think of. When a property fails, a good tool **shrinks** the input to a minimal counterexample. (Libraries: jqwik for JUnit 5, QuickCheck in Haskell, Hypothesis in Python.)

Typical properties: **round trips** (`decode(encode(x)) == x`), **invariants** (sorting keeps the same elements; the output is ordered), **idempotence** (`normalize(normalize(x)) == normalize(x)`), **comparison with a reference** (a fast implementation agrees with a slow, obviously correct one), **algebraic laws** (`a + b == b + a`).

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.function.Predicate;

class Main {
    // the code under test: a hand-written insertion sort with a subtle bug
    static int[] sort(int[] in) {
        int[] a = in.clone();
        for (int i = 1; i < a.length; i++) {
            int x = a[i], j = i - 1;
            while (j > 0 && a[j] > x) {           // BUG: should be j >= 0
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = x;
        }
        return a;
    }

    static boolean isSortedPermutation(int[] in) {
        int[] out = sort(in), ref = in.clone();
        Arrays.sort(ref);                         // reference implementation
        return Arrays.equals(out, ref);
    }

    static int[] shrink(int[] failing, Predicate<int[]> property) {
        int[] best = failing;
        boolean improved = true;
        while (improved) {
            improved = false;
            List<int[]> candidates = new ArrayList<>();
            for (int i = 0; i < best.length; i++) {             // try removing one element
                int[] c = new int[best.length - 1];
                System.arraycopy(best, 0, c, 0, i);
                System.arraycopy(best, i + 1, c, i, best.length - i - 1);
                candidates.add(c);
            }
            for (int i = 0; i < best.length; i++) {             // try making one element smaller
                if (best[i] != 0) {
                    int[] c = best.clone();
                    c[i] = best[i] / 2;
                    candidates.add(c);
                }
            }
            for (int[] c : candidates) {
                if (!property.test(c)) {
                    best = c;
                    improved = true;
                    break;
                }
            }
        }
        return best;
    }

    public static void main(String[] args) {
        Random rnd = new Random(42);
        for (int trial = 1; trial <= 1000; trial++) {
            int[] input = rnd.ints(rnd.nextInt(12), -50, 50).toArray();
            if (!isSortedPermutation(input)) {
                System.out.println("property failed on trial " + trial + ": " + Arrays.toString(input));
                System.out.println("  sort gave " + Arrays.toString(sort(input)));
                int[] minimal = shrink(input, Main::isSortedPermutation);
                System.out.println("shrunk to minimal counterexample: " + Arrays.toString(minimal) + " -> " + Arrays.toString(sort(minimal)));
                return;
            }
        }
        System.out.println("1000 random cases passed");
    }
}
```

The random input that first fails is long and confusing; after shrinking, the counterexample is `[0, -1]`: just two elements, with the smaller one second, which points straight at the loop bound. Fix `j > 0` to `j >= 0` and run it again.

:::exercise Write the properties
`RunLength.encode` and `decode` (a correct implementation is provided in the starter) convert strings to and from run-length form. Write `static boolean roundTrip(String s)`, `static boolean neverLongerThanTwiceInput(String s)` and `static boolean noAdjacentRepeatsInDecodedRuns(String s)` (in the encoding, two consecutive runs never use the same character) in class `Props`, then `static String firstCounterexample(long seed, int trials)` that generates random strings of length 0–20 over the alphabet `"ab"` with `new Random(seed)`, checks all three properties, and returns the first failing string or `null`.

```java starter
import java.util.Random;

class RunLength {
    static String encode(String s) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < s.length(); ) {
            int j = i;
            while (j < s.length() && s.charAt(j) == s.charAt(i)) j++;
            out.append(j - i).append(s.charAt(i));
            i = j;
        }
        return out.toString();
    }

    static String decode(String s) {
        StringBuilder out = new StringBuilder();
        int n = 0;
        for (char c : s.toCharArray()) {
            if (Character.isDigit(c)) n = n * 10 + (c - '0');
            else { out.repeat(c, n); n = 0; }
        }
        return out.toString();
    }
}

class Props {
    static boolean roundTrip(String s) {
        return false;
    }

    static boolean neverLongerThanTwiceInput(String s) {
        return false;
    }

    static boolean noAdjacentRepeatsInDecodedRuns(String s) {
        return false;
    }

    static String firstCounterexample(long seed, int trials) {
        return "";
    }
}
```

```java solution
import java.util.Random;

class RunLength {
    static String encode(String s) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < s.length(); ) {
            int j = i;
            while (j < s.length() && s.charAt(j) == s.charAt(i)) j++;
            out.append(j - i).append(s.charAt(i));
            i = j;
        }
        return out.toString();
    }

    static String decode(String s) {
        StringBuilder out = new StringBuilder();
        int n = 0;
        for (char c : s.toCharArray()) {
            if (Character.isDigit(c)) n = n * 10 + (c - '0');
            else { out.repeat(c, n); n = 0; }
        }
        return out.toString();
    }
}

class Props {
    static boolean roundTrip(String s) {
        return RunLength.decode(RunLength.encode(s)).equals(s);
    }

    static boolean neverLongerThanTwiceInput(String s) {
        return RunLength.encode(s).length() <= 2 * s.length();
    }

    static boolean noAdjacentRepeatsInDecodedRuns(String s) {
        String e = RunLength.encode(s);
        char prev = 0;
        for (char c : e.toCharArray()) {
            if (!Character.isDigit(c)) {
                if (c == prev) {
                    return false;
                }
                prev = c;
            }
        }
        return true;
    }

    static String firstCounterexample(long seed, int trials) {
        Random rnd = new Random(seed);
        for (int t = 0; t < trials; t++) {
            StringBuilder sb = new StringBuilder();
            int len = rnd.nextInt(21);
            for (int i = 0; i < len; i++) {
                sb.append(rnd.nextBoolean() ? 'a' : 'b');
            }
            String s = sb.toString();
            if (!roundTrip(s) || !neverLongerThanTwiceInput(s) || !noAdjacentRepeatsInDecodedRuns(s)) {
                return s;
            }
        }
        return null;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.ok("roundTrip holds on examples", () -> Props.roundTrip("") && Props.roundTrip("aaabba") && Props.roundTrip("abababab"));
        Check.ok("roundTrip detects a broken codec", () -> !"x".equals(RunLength.decode("1y")) && Props.roundTrip("bbbbbbbbbbbb"));
        Check.ok("length bound", () -> Props.neverLongerThanTwiceInput("ab") && Props.neverLongerThanTwiceInput("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));
        Check.ok("no adjacent repeats", () -> Props.noAdjacentRepeatsInDecodedRuns("aabbbaab"));
        Check.ok("the correct codec has no counterexample", () -> Props.firstCounterexample(7, 2000) == null);
        Check.done();
    }
}
```

**Line by line.** Each property is a plain boolean method describing a rule rather than a specific answer: decoding an encoding gives back the input; each run costs at most one count digit-group plus one character, and a run of one character costs exactly two, so the encoding is never more than twice as long; runs are maximal, so two neighbouring runs never share a character. The generator uses a seeded `Random`, keeping the test repeatable; with an alphabet of two letters, long runs and alternations are both common, which is where run-length bugs live.
:::

## 16.7 Coverage, mutation testing and the test pyramid

- **Code coverage** (JaCoCo) measures which lines and branches the tests execute. Low coverage shows untested code; high coverage doesn't prove the tests check anything (a test with no assertions covers code too).
- **Mutation testing** (PIT) deliberately introduces small bugs, *mutants*, into the code (`>` becomes `>=`, a `+` becomes `-`, a return value is replaced) and checks that some test fails for each. Surviving mutants reveal weak assertions. The boundary-test exercise above is exactly what kills `>`/`>=` mutants.
- **The test pyramid:** many fast **unit tests**; fewer **integration tests** that use real components together (a real database in a container via **Testcontainers**, a real HTTP server); a handful of slow **end-to-end tests** through the user interface.

:::quiz multi
Which statements are true?
- [x] 100% line coverage doesn't guarantee that the tests would catch a bug
- [x] A surviving mutant means no test failed when the code was changed
- [ ] Integration tests should replace unit tests
- [x] Tests that depend on the current time should use an injected `Clock`
- [ ] A test that passes the first time it's run is guaranteed to be correct
> TDD's "see it fail first" step guards against tests that can never fail.
:::

## Challenge questions

**1.** A test suite passes on the developer's laptop and fails on the build server about one run in ten. List four likely causes.

:::answer Answer
(1) **Order dependence**: tests share mutable static state, and the server runs them in a different order or in parallel. (2) **Time**: the code uses the real clock or the default time zone, so tests fail near midnight, at month ends or in another zone. (3) **Randomness** without a fixed seed. (4) **Concurrency and timing**: `Thread.sleep`-based waits that are too short on a slower machine. Also possible: dependence on the default locale or charset, file paths and line separators, network access, or iteration order of a `HashMap`/`HashSet`. All violate the "repeatable" property; fix them by injecting clocks and seeds, isolating state, and waiting on conditions instead of fixed sleeps.
:::

**2.** What is the difference between a stub and a mock, and why can heavy use of mocks make refactoring harder?

:::answer Answer
A **stub** provides canned answers so the code under test can run; the test then checks the code's *output*. A **mock** also carries expectations about *how* it is called (which methods, arguments, order, number of times) and the test verifies those interactions. Interaction checks tie the test to the implementation's internal conversation with its collaborators: if you refactor (combine two calls into one, cache a result, call in a different order), the behaviour is the same but the mock-based tests fail. Prefer asserting on outcomes and state, and mock only at boundaries that you can't observe otherwise.
:::

**3.** Give three properties you could test for a `sort` method without knowing any expected outputs.

:::answer Answer
(1) The output is ordered: every element is ≤ the next. (2) The output is a permutation of the input: same length and the same elements with the same counts (e.g. compare frequency maps, or compare with `Arrays.sort` as a reference). (3) Sorting is idempotent: `sort(sort(x))` equals `sort(x)`. For a stable sort on records, a fourth: elements with equal keys keep their original relative order.
:::

## Module project: a miniature test framework

**Goal.** Build `MiniTest`, a small framework in the spirit of JUnit, **without reflection** (that comes in Module 25), using lambdas:

- `suite("name", s -> { s.beforeEach(...); s.test("name", () -> …); })` registers tests with fixtures;
- assertions `assertEquals`, `assertTrue`, `assertThrows`, `assertAll` producing clear failure messages with expected and actual values;
- `s.parameterized("name", List<T> cases, T -> …)` runs one test per case and names each run;
- `s.property("name", generator, predicate, trials)` runs a property-based test with a fixed seed and reports a shrunk counterexample for integers;
- run each test in isolation (a fresh fixture), time it, catch failures and unexpected exceptions separately, and print a report like JUnit's.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntPredicate;
import java.util.concurrent.atomic.AtomicReference;

final class AssertionFailed extends RuntimeException {
    AssertionFailed(String message) {
        super(message, null, false, false);        // no stack trace needed for assertion failures
    }
}

final class Assert {
    static void assertEquals(Object expected, Object actual) {
        if (!Objects.deepEquals(expected, actual)) {
            throw new AssertionFailed("expected <" + expected + "> but was <" + actual + ">");
        }
    }

    static void assertTrue(boolean condition, String what) {
        if (!condition) {
            throw new AssertionFailed("expected true: " + what);
        }
    }

    static <T extends Throwable> T assertThrows(Class<T> type, Runnable code) {
        try {
            code.run();
        } catch (Throwable t) {
            if (type.isInstance(t)) {
                return type.cast(t);
            }
            throw new AssertionFailed("expected " + type.getSimpleName() + " but got " + t);
        }
        throw new AssertionFailed("expected " + type.getSimpleName() + " but nothing was thrown");
    }

    static void assertAll(Runnable... checks) {
        List<String> failures = new ArrayList<>();
        for (Runnable r : checks) {
            try {
                r.run();
            } catch (AssertionFailed e) {
                failures.add(e.getMessage());
            }
        }
        if (!failures.isEmpty()) {
            throw new AssertionFailed(failures.size() + " failures: " + String.join("; ", failures));
        }
    }
}

final class Suite {
    record Test(String name, Runnable body) {}

    final String name;
    final List<Test> tests = new ArrayList<>();
    private Runnable before = () -> {};

    Suite(String name) {
        this.name = name;
    }

    void beforeEach(Runnable r) {
        before = r;
    }

    void test(String name, Runnable body) {
        Runnable fixture = before;                      // capture the fixture in force when declared
        tests.add(new Test(name, () -> {
            fixture.run();
            body.run();
        }));
    }

    <T> void parameterized(String name, List<T> cases, Consumer<T> body) {
        for (T c : cases) {
            test(name + " [" + c + "]", () -> body.accept(c));
        }
    }

    void property(String name, Function<Random, Integer> gen, IntPredicate prop, int trials) {
        test(name + " (" + trials + " random cases)", () -> {
            Random rnd = new Random(12345);
            for (int i = 0; i < trials; i++) {
                int x = gen.apply(rnd);
                if (!prop.test(x)) {
                    int small = x;
                    boolean progress = true;
                    while (progress) {                  // shrink toward zero
                        progress = false;
                        for (int cand : new int[] {0, small / 2, small - Integer.signum(small)}) {
                            if (cand != small && Math.abs(cand) < Math.abs(small) && !prop.test(cand)) {
                                small = cand;
                                progress = true;
                                break;
                            }
                        }
                    }
                    throw new AssertionFailed("falsified by " + x + ", shrunk to " + small);
                }
            }
        });
    }
}

final class MiniTest {
    private final List<Suite> suites = new ArrayList<>();

    void suite(String name, Consumer<Suite> body) {
        Suite s = new Suite(name);
        body.accept(s);
        suites.add(s);
    }

    boolean run() {
        int pass = 0, fail = 0, error = 0;
        long start = System.nanoTime();
        for (Suite s : suites) {
            System.out.println(s.name);
            for (Suite.Test t : s.tests) {
                long t0 = System.nanoTime();
                String status, detail = "";
                try {
                    t.body().run();
                    status = "✓";
                    pass++;
                } catch (AssertionFailed e) {
                    status = "✗";
                    detail = "  → " + e.getMessage();
                    fail++;
                } catch (Throwable e) {
                    status = "!";
                    detail = "  → unexpected " + e;
                    error++;
                }
                System.out.printf("  %s %-46s %5.1f ms%s%n", status, t.name(), (System.nanoTime() - t0) / 1e6, detail);
            }
        }
        System.out.printf("%n%d tests: %d passed, %d failed, %d errors (%.0f ms)%n",
                pass + fail + error, pass, fail, error, (System.nanoTime() - start) / 1e6);
        return fail + error == 0;
    }
}

final class Stack<T> {
    private final ArrayList<T> items = new ArrayList<>();

    void push(T t) { items.add(t); }

    T pop() {
        if (items.isEmpty()) throw new IllegalStateException("empty stack");
        return items.remove(items.size() - 1);
    }

    int size() { return items.size(); }
}

class Main {
    static int isqrt(int n) {                           // deliberately buggy for large n
        return (int) Math.sqrt(n) - (n > 1_000_000 ? 1 : 0);
    }

    public static void main(String[] args) {
        MiniTest mt = new MiniTest();
        AtomicReference<Stack<String>> fixture = new AtomicReference<>();   // holder updated by beforeEach

        mt.suite("Stack", s -> {
            s.beforeEach(() -> fixture.set(new Stack<>()));
            s.test("new stack is empty", () -> Assert.assertEquals(0, fixture.get().size()));
            s.test("push then pop returns the same element", () -> {
                fixture.get().push("a");
                Assert.assertEquals("a", fixture.get().pop());
            });
            s.test("pop on empty throws", () -> {
                IllegalStateException e = Assert.assertThrows(IllegalStateException.class, () -> fixture.get().pop());
                Assert.assertTrue(e.getMessage().contains("empty"), "message mentions empty");
            });
            s.test("tests are isolated (fixture is fresh)", () -> Assert.assertEquals(0, fixture.get().size()));
            s.test("a deliberately failing test", () -> Assert.assertAll(
                    () -> Assert.assertEquals(2, fixture.get().size()),
                    () -> Assert.assertEquals("x", "y")));
        });

        mt.suite("Math", s -> {
            s.parameterized("abs is non-negative", List.of(-5, 0, 7, Integer.MIN_VALUE + 1), x -> Assert.assertTrue(Math.abs(x) >= 0, "abs(" + x + ") >= 0"));
            s.property("isqrt(n)² ≤ n < (isqrt(n)+1)²", r -> r.nextInt(5_000_000), n -> {
                long q = isqrt(n);
                return q * q <= n && n < (q + 1) * (q + 1);
            }, 500);
            s.test("an unexpected exception", () -> Assert.assertEquals(1, Integer.parseInt("one")));
        });

        boolean ok = mt.run();
        System.out.println(ok ? "BUILD SUCCESSFUL" : "BUILD FAILED (as intended in this demo)");
    }
}
```

**Assertions as exceptions.** Each assertion throws `AssertionFailed` with an "expected … but was …" message; the runner distinguishes these *failures* (the code gave a wrong answer) from *errors* (an unexpected exception, such as the `NumberFormatException`), exactly like JUnit. The four-argument `RuntimeException` constructor turns off stack-trace capture, which assertion failures don't need. `assertThrows` returns the caught exception so the test can inspect its message; `assertAll` collects every failure before reporting.

**Registering tests with lambdas.** A suite is configured by a `Consumer<Suite>`, so declaring tests reads like a small language. `test` wraps each body together with the fixture that was in force when it was declared, and the runner calls the fixture before each test, giving every test a fresh stack (the "isolated" test proves it). Because a lambda can't reassign a local variable, the current fixture lives in an `AtomicReference`, a simple mutable holder (Module 23 explains its thread-safety too).

**Parameterised tests** are just a loop that registers one named test per case. **Property tests** draw inputs from a seeded `Random`, so failures are reproducible; on failure, the input is shrunk toward zero by trying `0`, half the value and one step closer, keeping any candidate that still fails. Here the property catches the injected bug in `isqrt` and reports a shrunk counterexample just above 1 000 000, the exact boundary where the bug begins.

**The report** prints each test with a symbol (✓ passed, ✗ failed, ! error), its timing and the failure message, then totals, as build tools do.

**Extensions.** Discover tests automatically by scanning for methods annotated with your own `@Test` annotation (Module 25 shows how); run suites in parallel on an executor (Module 24); add timeouts per test; shrink lists and strings as well as integers; write the results as JUnit XML so CI servers can display them.
:::
