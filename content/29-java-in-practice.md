---
title: "Java in Practice: Data, Logging, Configuration and Operations"
part: Part VI · Professional Java
focus: ★★★ Essential
time: 8 h
summary: What production Java looks like beyond the language. Databases with JDBC — connections, PreparedStatement and SQL injection, mapping rows to records, transactions and isolation, batching, connection pools — and where JPA/Hibernate and jOOQ fit; logging with java.util.logging, System.Logger and SLF4J/Logback, log levels and structured (JSON) logs; JSON with Jackson; layered, typed, validated configuration; metrics, percentiles, health checks and tracing (Micrometer, OpenTelemetry, JFR); graceful shutdown; packaging and deployment with jlink, containers, CDS/AOT caches and GraalVM native images; the framework landscape (Spring Boot, Quarkus, Micronaut, Helidon). Project: a production-style service core with configuration, structured logs, metrics, health checks, a repository layer with transactions and graceful shutdown.
---

You can now write correct, fast, concurrent Java. This last module is about the parts that make a program **operable**: it stores data safely, says what it's doing in logs others can search, can be configured without recompiling, reports its own health and latency, shuts down cleanly, and ships as a small, fast-starting artefact. These are the skills that separate code that works on your laptop from a service a team can run.

## 29.1 Databases with JDBC

**JDBC** (`java.sql`) is the standard API between Java and relational databases. Every driver (PostgreSQL, MySQL, Oracle, SQL Server, H2, SQLite) implements the same interfaces: `Connection`, `PreparedStatement`, `ResultSet`. Higher-level tools (JPA/Hibernate, jOOQ, Spring Data, MyBatis) are all built on it.

:::note
The in-browser runner has no database driver or network, so JDBC listings are read-only here. To try them, add the H2 in-memory database to a project (`com.h2database:h2`), and use the URL `jdbc:h2:mem:test`; no server is needed.
:::

```java norun
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

record Account(long id, String owner, BigDecimal balance) {}

class AccountDao {
    private final Connection conn;

    AccountDao(Connection conn) { this.conn = conn; }

    void createSchema() throws SQLException {
        try (Statement st = conn.createStatement()) {
            st.execute("""
                CREATE TABLE account (
                  id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                  owner   VARCHAR(100) NOT NULL,
                  balance DECIMAL(15, 2) NOT NULL CHECK (balance >= 0))""");
        }
    }

    long insert(String owner, BigDecimal balance) throws SQLException {
        String sql = "INSERT INTO account (owner, balance) VALUES (?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, owner);                     // parameters are sent separately from the SQL text
            ps.setBigDecimal(2, balance);
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                keys.next();
                return keys.getLong(1);
            }
        }
    }

    Optional<Account> find(long id) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement("SELECT id, owner, balance FROM account WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? Optional.of(map(rs)) : Optional.empty();
            }
        }
    }

    List<Account> byOwnerPrefix(String prefix) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement("SELECT id, owner, balance FROM account WHERE owner LIKE ? ORDER BY id")) {
            ps.setString(1, prefix + "%");
            try (ResultSet rs = ps.executeQuery()) {
                List<Account> out = new ArrayList<>();
                while (rs.next()) out.add(map(rs));
                return out;
            }
        }
    }

    /** Moves money atomically: both updates happen, or neither does. */
    void transfer(long from, long to, BigDecimal amount) throws SQLException {
        boolean oldAutoCommit = conn.getAutoCommit();
        conn.setAutoCommit(false);                          // start a transaction
        try (PreparedStatement debit = conn.prepareStatement("UPDATE account SET balance = balance - ? WHERE id = ?");
             PreparedStatement credit = conn.prepareStatement("UPDATE account SET balance = balance + ? WHERE id = ?")) {
            debit.setBigDecimal(1, amount);  debit.setLong(2, from);
            credit.setBigDecimal(1, amount); credit.setLong(2, to);
            if (debit.executeUpdate() != 1 || credit.executeUpdate() != 1) throw new SQLException("no such account");
            conn.commit();
        } catch (SQLException e) {
            conn.rollback();                                // the CHECK constraint fails on overdraft → undo the debit
            throw e;
        } finally {
            conn.setAutoCommit(oldAutoCommit);
        }
    }

    private static Account map(ResultSet rs) throws SQLException {
        return new Account(rs.getLong("id"), rs.getString("owner"), rs.getBigDecimal("balance"));
    }

    public static void main(String[] args) throws SQLException {
        try (Connection c = DriverManager.getConnection("jdbc:h2:mem:bank")) {
            AccountDao dao = new AccountDao(c);
            dao.createSchema();
            long ada = dao.insert("Ada", new BigDecimal("100.00"));
            long bob = dao.insert("Bob", new BigDecimal("20.00"));
            dao.transfer(ada, bob, new BigDecimal("30.00"));
            try {
                dao.transfer(bob, ada, new BigDecimal("999.00"));
            } catch (SQLException e) {
                System.out.println("rejected: " + e.getMessage());
            }
            System.out.println(dao.find(ada).orElseThrow() + " " + dao.find(bob).orElseThrow());   // 70.00 and 50.00
        }
    }
}
```

**The rules that matter.**

- **Always use `PreparedStatement` with `?` parameters.** Building SQL by concatenation (`"... WHERE owner = '" + name + "'"`) allows **SQL injection**: the input `x' OR '1'='1` returns every row, and worse inputs drop tables. With parameters, the database receives the SQL and the values separately, so data can never become code. Parameters also let the database cache the query plan.
- **Close everything** (`Connection`, `Statement`, `ResultSet`) with try-with-resources. Leaked connections exhaust the pool and the service hangs.
- **Money is `BigDecimal`** (`DECIMAL` in SQL), never `double` (Module 2).
- **Transactions** group statements so that they all happen or none do (**atomicity**), and so that concurrent transactions don't see each other's partial work (**isolation**). JDBC starts in auto-commit mode (each statement is its own transaction); turn it off, `commit` on success, `rollback` on failure. The isolation level (`READ_COMMITTED` is the usual default; `REPEATABLE_READ`, `SERIALIZABLE` are stronger) decides which anomalies (dirty reads, non-repeatable reads, phantoms, lost updates) can happen.
- **Batching**: `ps.addBatch()` in a loop and one `ps.executeBatch()` sends thousands of inserts in a few round trips instead of thousands.
- **Connection pools.** Opening a database connection takes milliseconds (TCP, TLS, authentication), so applications borrow connections from a pool (**HikariCP** is the standard) sized to what the database can handle, often only 10 to 20 connections even for busy services. With virtual threads, the pool, not the thread count, limits concurrency against the database.

**Above JDBC.**

| Tool | Style | Good for |
|---|---|---|
| plain JDBC (+ a small helper) | SQL by hand | small services, full control, performance-critical queries |
| **jOOQ** | type-safe SQL built in Java, generated from the schema | SQL-heavy applications that want compile-time checking |
| **JPA / Hibernate** | map classes to tables; the library writes SQL | CRUD-heavy domains; beware N+1 queries and lazy-loading surprises |
| Spring Data JDBC/JPA | repositories from interface method names | Spring applications |

Schema changes are managed as versioned migration scripts with **Flyway** or **Liquibase**, applied automatically at deployment, never by hand.

:::exercise A bounded resource pool
Connection pools are object pools with a size limit and a wait timeout. Write `class Pool<T>` with a constructor `Pool(List<T> items)`, `T acquire(Duration timeout) throws InterruptedException` (returns a free item, waiting at most `timeout`; throws `IllegalStateException("pool exhausted")` if none becomes free in time), `void release(T item)` (returns it; throws `IllegalArgumentException` if the item isn't from this pool or is already free), `int available()`. It must be safe to use from many threads.

```java starter
import java.time.Duration;
import java.util.List;

class Pool<T> {
    Pool(List<T> items) {
    }

    T acquire(Duration timeout) throws InterruptedException {
        return null;
    }

    void release(T item) {
    }

    int available() {
        return 0;
    }
}
```

```java solution
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class Pool<T> {
    private final Semaphore permits;
    private final Deque<T> free = new ArrayDeque<>();
    private final Set<T> all = Collections.newSetFromMap(new IdentityHashMap<>());

    Pool(List<T> items) {
        free.addAll(items);
        all.addAll(items);
        permits = new Semaphore(items.size(), true);          // fair: waiting threads are served in order
    }

    T acquire(Duration timeout) throws InterruptedException {
        if (!permits.tryAcquire(timeout.toNanos(), TimeUnit.NANOSECONDS)) {
            throw new IllegalStateException("pool exhausted");
        }
        synchronized (free) {
            return free.pop();                                 // a permit guarantees an item is there
        }
    }

    void release(T item) {
        synchronized (free) {
            if (!all.contains(item)) throw new IllegalArgumentException("not from this pool");
            for (T f : free) {
                if (f == item) throw new IllegalArgumentException("released twice");
            }
            free.push(item);
        }
        permits.release();
    }

    int available() {
        return permits.availablePermits();
    }
}
```

```java tests
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

class Main {
    static String a = new String("conn-A"), b = new String("conn-B");

    static Object attempt(Pool<String> p, long ms) {
        try { return p.acquire(Duration.ofMillis(ms)); }
        catch (IllegalStateException e) { return e.getMessage(); }
        catch (InterruptedException e) { return "interrupted"; }
    }

    public static void main(String[] args) {
        Pool<String> p = new Pool<>(List.of(a, b));
        Check.eq("starts full", () -> p.available(), 2);
        Object x = attempt(p, 10), y = attempt(p, 10);
        Check.eq("two distinct items", () -> x != y && List.of(a, b).contains(x) && List.of(a, b).contains(y), true);
        Check.eq("times out when empty", () -> attempt(p, 50), "pool exhausted");
        Check.eq("release makes one available", () -> { p.release((String) x); return p.available(); }, 1);
        Check.throwsEx("double release", IllegalArgumentException.class, () -> p.release((String) x));
        Check.throwsEx("foreign item", IllegalArgumentException.class, () -> p.release(new String("conn-A")));
        Check.eq("waiter gets a released item", () -> {
            if (attempt(p, 10) != x) return false;                  // take the free one: pool is empty again
            new Thread(() -> { sleep(100); p.release((String) y); }).start();
            return attempt(p, 2000) == y;
        }, true);
        Check.eq("never more than 2 in use", () -> {
            Pool<String> q = new Pool<>(List.of("1", "2"));
            AtomicInteger inUse = new AtomicInteger(), max = new AtomicInteger();
            try (ExecutorService ex = Executors.newFixedThreadPool(8)) {
                for (int i = 0; i < 40; i++) {
                    ex.submit(() -> {
                        Object it = attempt(q, 5000);
                        max.accumulateAndGet(inUse.incrementAndGet(), Math::max);
                        sleep(2);
                        inUse.decrementAndGet();
                        q.release((String) it);
                    });
                }
            }
            return max.get() + " " + q.available();
        }, "2 2");
        Check.done();
    }

    static void sleep(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }
}
```

**Line by line.** A fair `Semaphore` with one permit per item does the counting and the waiting: `tryAcquire` with a timeout either gets a permit or gives up, which is exactly a pool's borrow timeout. Holding a permit guarantees that an item is in the deque, so `pop` inside a small `synchronized` block can't fail. `release` validates first (identity, so two equal strings are still different connections), then returns the item **before** releasing the permit, so a woken waiter always finds it. HikariCP adds health checks on borrow, maximum lifetimes, leak detection and metrics, but the core is the same.
:::

## 29.2 Logging

Logs are a program's diary for the people who operate it. Good logs say **what happened, to what, with which outcome**, at the right **level**:

| Level | Use for | Example |
|---|---|---|
| ERROR / SEVERE | something failed and needs attention | payment provider unreachable after retries |
| WARN / WARNING | unexpected but handled | config value missing, using default |
| INFO | significant business or lifecycle events | service started on port 8080; order 1234 created |
| DEBUG / FINE | detail for diagnosing problems | SQL issued, cache miss |
| TRACE / FINEST | very fine detail | every message on a protocol |

The JDK has two built-in APIs: **`java.util.logging`** (JUL), a complete logging framework, and **`System.Logger`** (Java 9+), a thin facade that libraries can use without choosing a framework. Most applications use **SLF4J** as the API and **Logback** or **Log4j 2** as the implementation; the concepts are the same everywhere: named **loggers** (usually per class) send **records** to **handlers/appenders**, which **format** them and write them somewhere.

```java
import java.time.Instant;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.StreamHandler;

class Main {
    private static final Logger LOG = Logger.getLogger("shop.orders");

    public static void main(String[] args) {
        Formatter oneLine = new Formatter() {
            @Override public String format(LogRecord r) {
                String line = String.format("%s %-7s [%s] %s%n", Instant.ofEpochMilli(0).plusMillis(r.getSequenceNumber()),
                        r.getLevel(), r.getLoggerName(), formatMessage(r));
                return r.getThrown() == null ? line : line + "    caused by " + r.getThrown() + System.lineSeparator();
            }
        };
        Handler out = new StreamHandler(System.out, oneLine) {
            @Override public synchronized void publish(LogRecord r) { super.publish(r); flush(); }
            @Override public synchronized void close() { flush(); }      // never close System.out itself
        };
        out.setLevel(Level.ALL);
        LOG.setUseParentHandlers(false);          // don't also print through the default stderr handler
        LOG.addHandler(out);

        LOG.setLevel(Level.INFO);
        LOG.info("service started");
        LOG.fine("this DEBUG-level detail is filtered out at INFO");
        LOG.log(Level.INFO, "order {0,number,#} created for customer {1}", new Object[] {1234, "ada"});   // {0} alone would print 1,234
        LOG.log(Level.WARNING, "payment retry {0} of {1}", new Object[] {2, 3});
        LOG.log(Level.SEVERE, "payment failed for order 1234", new IllegalStateException("provider timeout"));

        LOG.setLevel(Level.FINE);
        LOG.fine(() -> "expensive detail computed only when FINE is enabled: " + expensive());
    }

    static String expensive() { return "cache stats {hits=812, misses=17}"; }
}
```

(The timestamps are faked from sequence numbers so the output is reproducible.)

**Practices.**

- **Watch the formatting of parameters**: JUL formats messages with `MessageFormat`, which writes numbers with grouping separators for the default locale (`1,234`), so IDs need `{0,number,#}` or a string; SLF4J's `{}` just calls `toString()`.

- **Parameterise, don't concatenate**: `log.info("order {} created", id)` (SLF4J) or a `Supplier` (as with `fine(() -> ...)` above) means the message is only built if the level is enabled.
- **Don't let a handler close `System.out`.** JUL's `LogManager` closes every handler in its own shutdown hook, and closing a `StreamHandler` closes its stream; if that stream is `System.out`, anything printed later (for example by your own shutdown hook) silently disappears. Override `close()` to only flush, as above.
- **Log once, where you handle the error**, with the exception as the last argument so the stack trace is kept. Logging and rethrowing at every layer fills logs with the same failure five times.
- **Never log secrets** (passwords, tokens, card numbers, full personal data). Mask them at the source.
- **Structured logs**: in production, write one **JSON object per line** with fields (`timestamp`, `level`, `logger`, `message`, `traceId`, `orderId`), so tools such as Elasticsearch, Loki or Datadog can search and aggregate them. A **correlation (trace) ID** put in every log line of a request (via SLF4J's MDC, or a `ScopedValue`) lets you follow one request across threads and services.

:::exercise A JSON log formatter
Write `class JsonFormatter extends java.util.logging.Formatter` whose `format(LogRecord r)` returns one line of JSON followed by `"\n"`, with the keys in this order: `"seq"` (sequence number, as a number), `"level"` (level name), `"logger"`, `"msg"` (the message after `formatMessage(r)` substitution) and, only if the record has a thrown exception, `"error"` (its class's simple name and message as `"Name: message"`). Strings must be JSON-escaped: `"` → `\"`, `\` → `\\`, newline → `\n`, tab → `\t`, and other control characters below U+0020 → `\u00XX` (lower-case hex, four digits).

```java starter
import java.util.logging.Formatter;
import java.util.logging.LogRecord;

class JsonFormatter extends Formatter {
    @Override
    public String format(LogRecord r) {
        return "";
    }
}
```

```java solution
import java.util.logging.Formatter;
import java.util.logging.LogRecord;

class JsonFormatter extends Formatter {
    @Override
    public String format(LogRecord r) {
        StringBuilder sb = new StringBuilder(128);
        sb.append("{\"seq\":").append(r.getSequenceNumber());
        field(sb, "level", r.getLevel().getName());
        field(sb, "logger", r.getLoggerName());
        field(sb, "msg", formatMessage(r));
        Throwable t = r.getThrown();
        if (t != null) field(sb, "error", t.getClass().getSimpleName() + ": " + t.getMessage());
        return sb.append("}\n").toString();
    }

    private static void field(StringBuilder sb, String key, String value) {
        sb.append(",\"").append(key).append("\":");
        if (value == null) { sb.append("null"); return; }
        sb.append('"');
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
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
}
```

```java tests
import java.util.logging.Level;
import java.util.logging.LogRecord;

class Main {
    static LogRecord rec(Level level, String msg, Object... params) {
        LogRecord r = new LogRecord(level, msg);
        r.setLoggerName("shop.orders");
        r.setSequenceNumber(7);
        if (params.length > 0) r.setParameters(params);
        return r;
    }

    public static void main(String[] args) {
        JsonFormatter f = new JsonFormatter();
        Check.eq("simple", () -> f.format(rec(Level.INFO, "started")),
                "{\"seq\":7,\"level\":\"INFO\",\"logger\":\"shop.orders\",\"msg\":\"started\"}\n");
        Check.eq("parameters substituted", () -> f.format(rec(Level.WARNING, "retry {0} of {1}", 2, 3)),
                "{\"seq\":7,\"level\":\"WARNING\",\"logger\":\"shop.orders\",\"msg\":\"retry 2 of 3\"}\n");
        Check.eq("escaping", () -> f.format(rec(Level.INFO, "say \"hi\"\\path\n\tend")).contains("\"msg\":\"say \\\"hi\\\"\\\\path\\n\\tend\""), true);
        Check.eq("control character", () -> f.format(rec(Level.INFO, "bell\u0007")).contains("bell\\u0007"), true);
        Check.eq("exception", () -> {
            LogRecord r = rec(Level.SEVERE, "payment failed");
            r.setThrown(new IllegalStateException("provider \"X\" timeout"));
            return f.format(r);
        }, "{\"seq\":7,\"level\":\"SEVERE\",\"logger\":\"shop.orders\",\"msg\":\"payment failed\",\"error\":\"IllegalStateException: provider \\\"X\\\" timeout\"}\n");
        Check.eq("unicode kept", () -> f.format(rec(Level.INFO, "caf\u00e9")).contains("caf\u00e9"), true);
        Check.done();
    }
}
```

**Line by line.** The formatter builds the object by hand in a fixed key order, so tests (and humans) can compare lines. `formatMessage` is inherited from `Formatter` and performs the `{0}` substitution. `field` does the JSON escaping that makes the output safe to parse even when a message contains quotes, backslashes or newlines; without it, one multi-line message would break every log-processing tool downstream. Non-ASCII characters are valid in JSON strings, so they're kept. Install it with `handler.setFormatter(new JsonFormatter())`; production libraries (logstash-logback-encoder, Log4j's `JsonTemplateLayout`) do the same with more fields.
:::

## 29.3 JSON with Jackson

Module 25 built a JSON mapper with reflection. In real projects, use **Jackson** (or Gson, or JSON-B), which handles records, dates, polymorphic types, streaming and configuration:

```java norun
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.List;

record Line(String sku, int qty) {}
record Order(long id, Instant created, List<Line> lines) {}

class JsonDemo {
    static final ObjectMapper JSON = new ObjectMapper()               // thread-safe: create once and share
            .registerModule(new JavaTimeModule())                     // java.time support
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES); // tolerate new fields from newer clients

    public static void main(String[] args) throws Exception {
        String text = JSON.writeValueAsString(new Order(7, Instant.parse("2026-01-01T10:00:00Z"), List.of(new Line("A-1", 2))));
        Order back = JSON.readValue(text, Order.class);
        System.out.println(text + "\n" + back);
    }
}
```

Validate input after parsing (Bean Validation annotations such as `@NotNull` and `@Size`, or checks in the record's compact constructor), and never deserialise untrusted data into arbitrary types (Jackson's "default typing" and Java's own `ObjectInputStream` serialisation have caused many remote-code-execution vulnerabilities).

## 29.4 Configuration

A program should run unchanged in development, testing and production, with only its **configuration** differing (the "twelve-factor app" principle). Configuration comes in **layers**, each overriding the one before:

1. defaults in the code or a bundled `application.properties`;
2. an environment-specific file (`application-prod.properties`);
3. **environment variables** (`DB_URL`, the standard in containers and Kubernetes);
4. command-line arguments or system properties (`-Dserver.port=9090`).

Read it **once at start-up** into a typed, immutable object, **validate** it, and **fail fast** with a clear message if something is wrong. Secrets (database passwords, API keys) come from the environment or a secret manager (Vault, AWS Secrets Manager), never from files in the repository.

:::exercise Layered, typed configuration
Write `record Config(Map<String, String> values)` with a static factory `static Config load(String defaults, Map<String, String> env, String... args)` and typed getters. Layers, lowest to highest priority: `defaults` in `.properties` text (use `java.util.Properties`), then `env` where the variable `SERVER_PORT` maps to key `server.port` (lower-case, `_` → `.`), then `args` of the form `--key=value`. Getters: `String get(String key)` (throws `IllegalStateException("missing config: key")`), `int getInt(String key, int min, int max)` (throws `IllegalStateException` naming the key if not an integer or out of range), and `Duration getDuration(String key)` accepting `500ms`, `30s`, `5m`, `2h`.

```java starter
import java.time.Duration;
import java.util.Map;

record Config(Map<String, String> values) {
    static Config load(String defaults, Map<String, String> env, String... args) {
        return new Config(Map.of());
    }

    String get(String key) {
        return null;
    }

    int getInt(String key, int min, int max) {
        return 0;
    }

    Duration getDuration(String key) {
        return Duration.ZERO;
    }
}
```

```java solution
import java.io.IOException;
import java.io.StringReader;
import java.time.Duration;
import java.util.Map;
import java.util.Properties;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

record Config(Map<String, String> values) {
    private static final Pattern DURATION = Pattern.compile("(\\d+)(ms|s|m|h)");

    Config {
        values = Map.copyOf(values);                     // immutable
    }

    static Config load(String defaults, Map<String, String> env, String... args) {
        Map<String, String> v = new TreeMap<>();
        Properties p = new Properties();
        try {
            p.load(new StringReader(defaults));
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        for (String name : p.stringPropertyNames()) v.put(name, p.getProperty(name));
        env.forEach((k, val) -> v.put(k.toLowerCase().replace('_', '.'), val));
        for (String a : args) {
            if (!a.startsWith("--") || a.indexOf('=') < 3) throw new IllegalArgumentException("bad argument: " + a);
            v.put(a.substring(2, a.indexOf('=')), a.substring(a.indexOf('=') + 1));
        }
        return new Config(v);
    }

    String get(String key) {
        String s = values.get(key);
        if (s == null) throw new IllegalStateException("missing config: " + key);
        return s.trim();
    }

    int getInt(String key, int min, int max) {
        String s = get(key);
        int n;
        try {
            n = Integer.parseInt(s);
        } catch (NumberFormatException e) {
            throw new IllegalStateException(key + " must be an integer, got '" + s + "'");
        }
        if (n < min || n > max) throw new IllegalStateException(key + " must be in [" + min + ", " + max + "], got " + n);
        return n;
    }

    Duration getDuration(String key) {
        String s = get(key);
        Matcher m = DURATION.matcher(s);
        if (!m.matches()) throw new IllegalStateException(key + " must look like 500ms, 30s, 5m or 2h, got '" + s + "'");
        long n = Long.parseLong(m.group(1));
        return switch (m.group(2)) {
            case "ms" -> Duration.ofMillis(n);
            case "s" -> Duration.ofSeconds(n);
            case "m" -> Duration.ofMinutes(n);
            default -> Duration.ofHours(n);
        };
    }
}
```

```java tests
import java.time.Duration;
import java.util.Map;

class Main {
    static final String DEFAULTS = """
            # bundled defaults
            server.port = 8080
            db.pool.size = 10
            http.timeout = 30s
            greeting = hello
            """;

    public static void main(String[] args) {
        Config c = Config.load(DEFAULTS, Map.of("SERVER_PORT", "9090", "DB_POOL_SIZE", "abc"), "--greeting=hi there", "--http.timeout=500ms");
        Check.eq("default", () -> Config.load(DEFAULTS, Map.of()).getInt("server.port", 1, 65535), 8080);
        Check.eq("env overrides default", () -> c.getInt("server.port", 1, 65535), 9090);
        Check.eq("args override everything", () -> c.get("greeting"), "hi there");
        Check.eq("duration ms", () -> c.getDuration("http.timeout"), Duration.ofMillis(500));
        Check.eq("duration s", () -> Config.load(DEFAULTS, Map.of()).getDuration("http.timeout"), Duration.ofSeconds(30));
        Check.eq("duration m", () -> Config.load("t=5m", Map.of()).getDuration("t"), Duration.ofMinutes(5));
        Check.ok("not an integer names the key", () -> {
            try { c.getInt("db.pool.size", 1, 100); return false; }
            catch (IllegalStateException e) { return e.getMessage().contains("db.pool.size"); }
        });
        Check.throwsEx("out of range", IllegalStateException.class, () -> Config.load("p=70000", Map.of()).getInt("p", 1, 65535));
        Check.throwsEx("missing", IllegalStateException.class, () -> c.get("no.such.key"));
        Check.throwsEx("bad duration", IllegalStateException.class, () -> Config.load("t=5 minutes", Map.of()).getDuration("t"));
        Check.throwsEx("immutable", UnsupportedOperationException.class, () -> c.values().put("x", "y"));
        Check.done();
    }
}
```

**Line by line.** Each layer simply writes into one map in priority order, so later layers win. `Properties.load` parses the standard format (comments, `key = value`, escapes). Environment names are normalised the way Spring Boot and MicroProfile Config do it (`DB_POOL_SIZE` → `db.pool.size`). The compact constructor copies the map with `Map.copyOf`, making the configuration immutable after start-up. Typed getters turn a vague failure deep in the program ("NumberFormatException: For input string: abc") into an immediate, specific one at start-up ("db.pool.size must be an integer, got 'abc'").
:::

## 29.5 Observability: metrics, health and tracing

You can't fix what you can't see. Operable services expose three kinds of signals:

- **Metrics**: numbers aggregated over time. **Counters** (requests, errors), **gauges** (queue length, pool connections in use, heap used), and **timers/histograms** (request latency). Report latency as **percentiles** (p50, p95, p99, max), never only the average: an average of 20 ms can hide 1% of requests taking 2 s, and a page that makes 50 calls hits the p99 on most loads. **Micrometer** is the standard Java metrics facade, exporting to Prometheus, Datadog and others.
- **Traces**: the path of one request through many services, as a tree of timed **spans** with a shared trace ID. **OpenTelemetry** provides the API, a Java agent that instruments common libraries automatically, and exporters.
- **Logs**: structured, with the trace ID in every line, so a slow trace leads to its log lines.

Also expose **health checks**: a *liveness* endpoint (is the process working at all? if not, restart it) and a *readiness* endpoint (can it serve traffic now? are the database and dependencies reachable?), which orchestrators such as Kubernetes poll.

**JDK Flight Recorder (JFR)** is built into the JVM: an always-on, low-overhead (about 1%) recorder of GC pauses, allocation, lock contention, I/O, CPU samples and your own custom events. Start it with `java -XX:StartFlightRecording=duration=60s,filename=app.jfr ...` or `jcmd <pid> JFR.start`, and analyse the file with **JDK Mission Control** or `jfr print`. It's the first tool to reach for when a production JVM misbehaves.

A **histogram with logarithmic buckets** is how metric libraries record latencies in constant memory and time, whatever the number of samples:

```java
import java.util.Random;

class Main {
    /** Records values in buckets that grow by ~4.4% (2^(1/16)), so any percentile is accurate to about ±2%. */
    static final class LatencyHistogram {
        private static final int SUB = 16;                       // sub-buckets per power of two
        private final long[] counts = new long[64 * SUB];
        private long total, max;

        void record(long micros) {
            long v = Math.max(1, micros);
            int bucket = (int) Math.floor(Math.log(v) / Math.log(2) * SUB);
            counts[bucket]++;
            total++;
            max = Math.max(max, micros);
        }

        long percentile(double p) {
            long rank = (long) Math.ceil(p / 100.0 * total);
            long seen = 0;
            for (int b = 0; b < counts.length; b++) {
                seen += counts[b];
                if (seen >= rank) return Math.round(Math.pow(2, (b + 0.5) / SUB));   // bucket midpoint (geometric)
            }
            return max;
        }

        long count() { return total; }
        long max() { return max; }
    }

    public static void main(String[] args) {
        Random rnd = new Random(7);
        LatencyHistogram h = new LatencyHistogram();
        long sum = 0;
        for (int i = 0; i < 1_000_000; i++) {
            // most requests ~ 2 ms, 2% hit a slow path ~ 150 ms
            long us = rnd.nextDouble() < 0.02 ? 150_000 + (long) (rnd.nextGaussian() * 20_000)
                                              : 2_000 + (long) (Math.abs(rnd.nextGaussian()) * 800);
            h.record(us);
            sum += us;
        }
        System.out.printf("count %d, mean %.1f ms%n", h.count(), sum / 1e3 / h.count());
        for (double p : new double[] {50, 90, 95, 98, 99, 99.9}) {
            System.out.printf("  p%-5s %8.1f ms%n", p, h.percentile(p) / 1e3);
        }
        System.out.printf("  max    %8.1f ms   (the mean hides the slow path; p99 reveals it)%n", h.max() / 1e3);
    }
}
```

## 29.6 Shutting down gracefully

When a deployment replaces an instance, the orchestrator sends **SIGTERM**, waits a grace period (30 s by default in Kubernetes), then kills the process. A well-behaved service, on SIGTERM: stops accepting new work (fails readiness, closes the listening socket), lets in-flight requests finish within a deadline, flushes buffers and logs, closes pools and connections, then exits. In Java, SIGTERM runs **shutdown hooks**:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

class Main {
    static final AtomicBoolean accepting = new AtomicBoolean(true);
    static final AtomicInteger done = new AtomicInteger();

    public static void main(String[] args) throws InterruptedException {
        ExecutorService workers = Executors.newFixedThreadPool(4);
        Thread hook = new Thread(() -> {
            System.out.println("shutdown: no longer accepting work");
            accepting.set(false);
            workers.shutdown();                                   // let queued and running tasks finish
            try {
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.out.println("shutdown: deadline passed, interrupting " + workers.shutdownNow().size() + " queued tasks");
                }
            } catch (InterruptedException e) {
                workers.shutdownNow();
            }
            System.out.println("shutdown: completed " + done.get() + " tasks, closing resources, bye");
        }, "shutdown-hook");
        Runtime.getRuntime().addShutdownHook(hook);

        for (int i = 0; i < 20 && accepting.get(); i++) {
            workers.submit(() -> {
                try { Thread.sleep(30); } catch (InterruptedException e) { Thread.currentThread().interrupt(); return; }
                done.incrementAndGet();
            });
        }
        System.out.println("main: submitted work, now exiting (as if SIGTERM arrived)");
        System.exit(0);                                             // runs the hook, exactly as SIGTERM would
    }
}
```

Hooks run on `System.exit`, normal termination and SIGTERM/SIGINT, but **not** on `kill -9` (SIGKILL) or a JVM crash, so durable state must never depend on them. Keep them short and make them idempotent. All registered hooks run **concurrently and in no particular order**, including the JDK's own (the logging system's hook resets its loggers), so a hook shouldn't rely on another subsystem still working.

## 29.7 Packaging and deployment

| Technique | What it gives | Command |
|---|---|---|
| executable JAR ("fat"/"uber" JAR) | one file with all dependencies | Maven Shade or Spring Boot plugin; `java -jar app.jar` |
| **jlink** custom runtime | a JRE with only the modules you use (often 40–60 MB instead of 300 MB) | `jlink --add-modules java.base,java.sql,java.net.http --strip-debug --no-header-files --output rt` |
| **jpackage** | native installers (.msi, .dmg, .deb) bundling a runtime | `jpackage --input target --main-jar app.jar` |
| container image | reproducible deployment | a JRE base image (e.g. `eclipse-temurin:25-jre`), or Jib/buildpacks; the JVM respects container CPU and memory limits automatically |
| **CDS / AOT cache** | faster start-up by reusing loaded and linked classes (Java 24–25 AOT cache, JEP 483/514/515) | `java -XX:AOTCacheOutput=app.aot -jar app.jar` once, then `java -XX:AOTCache=app.aot -jar app.jar` |
| **GraalVM native image** | a native executable: starts in milliseconds, small memory, no JIT warm-up, but slower builds, peak throughput usually below HotSpot's, and reflection must be configured | `native-image -jar app.jar` |

**Container memory.** Set the heap relative to the container limit (`-XX:MaxRAMPercentage=75`), leaving room for metaspace, thread stacks, direct buffers and the code cache (Module 21). Choose the collector for the goal: G1 (default, balanced), ZGC (`-XX:+UseZGC`, sub-millisecond pauses for large heaps), Parallel (batch throughput), Serial (tiny containers).

**Frameworks.** Most services use a framework that wires these pieces together: **Spring Boot** (the most widely used: dependency injection, web, data, security, actuator health and metrics), **Quarkus** and **Micronaut** (compile-time dependency injection and first-class native images), **Helidon** (built on virtual threads). Everything in this course (dependency injection from Module 25, HTTP from Module 26, JDBC, logging, configuration and metrics from this module) is what they automate, so you can now read their documentation, and their stack traces, with understanding.

:::quiz multi
Which practices make a Java service easier to operate in production?
- [x] Reading configuration once at start-up into a validated, immutable object
- [x] Reporting p99 latency as well as the average
- [ ] Logging every exception at every layer it passes through
- [x] Putting a trace ID in every log line of a request
- [ ] Building SQL with string concatenation so queries are easy to read in logs
- [x] Draining in-flight work in a shutdown hook on SIGTERM
> Log an exception once, where it's handled; concatenated SQL invites injection. The rest are standard operational practice.
:::

## Challenge questions

**1.** Two concurrent requests each read an account balance of 100, each subtract 30, and each write back 70. The final balance is 70 instead of 40. Name the anomaly and give two ways to prevent it with JDBC.

:::answer Answer
A **lost update**: both transactions read the same value and the second write overwrites the first. Fixes: (1) do the arithmetic in the database in one statement, `UPDATE account SET balance = balance - ? WHERE id = ?`, which the database applies atomically; (2) **pessimistic locking**, `SELECT ... FOR UPDATE` inside a transaction so the second reader waits; (3) **optimistic locking**, a `version` column checked in the update (`... WHERE id = ? AND version = ?`), retrying if zero rows were updated; or (4) running at `SERIALIZABLE` isolation and retrying on serialisation failures. Java-side `synchronized` does **not** help once there is more than one instance of the service.
:::

**2.** A service's average latency is 25 ms, but users complain that pages are slow. Each page calls the service 40 times in parallel and waits for all calls. Why might both facts be true?

:::answer Answer
A page is as slow as its **slowest** call. If 1% of calls take 1 s (p99 = 1 s) while the average stays low, the chance that at least one of 40 calls is slow is 1 − 0.99⁴⁰ ≈ 33%, so a third of page loads take a second or more. Tail latency, not the mean, determines user experience in fan-out systems. Measure p99 and p99.9, find the cause of the tail (GC pauses, a lock, a cold cache, a slow dependency, retries), and consider hedged requests or timeouts for the slow tail.
:::

**3.** When would you choose a GraalVM native image over a normal JVM deployment, and when not?

:::answer Answer
Native images win when **start-up time and memory** dominate: command-line tools, serverless functions billed per invocation, scale-to-zero services, many small instances in tight containers. They start in milliseconds and use a fraction of the memory. A regular JVM wins for **long-running, high-throughput** services: the JIT optimises using run-time profiles and usually reaches higher peak performance; builds are fast; and reflection, dynamic class loading, agents and JFR features all work without extra configuration. The AOT cache in recent JDKs narrows the start-up gap while keeping the JIT, which is often the best compromise.
:::

## Module project: a production-style service core

**Goal.** Build the core of a small "notes" service that is ready to operate, with everything in memory so it runs anywhere:

- typed configuration from defaults, environment and arguments, validated at start-up;
- structured JSON logs with a per-request trace ID;
- a `NoteRepository` interface with an in-memory implementation that supports **transactions** (all-or-nothing batches) and optimistic locking with versions;
- a service layer with input validation and error mapping;
- metrics: request and error counters by operation, and a latency histogram with percentiles;
- readiness and liveness checks;
- a simulated workload from many virtual threads, then a graceful shutdown that prints a final report.

:::answer Full solution with line-by-line explanation
```java
import java.io.IOException;
import java.io.StringReader;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Properties;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.Supplier;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.StreamHandler;

// ---------------- configuration ----------------
record AppConfig(int maxNoteLength, int workers, Duration requestTimeout, Level logLevel) {
    static AppConfig load(String defaults, Map<String, String> env, String... args) {
        Map<String, String> v = new TreeMap<>();
        Properties p = new Properties();
        try { p.load(new StringReader(defaults)); } catch (IOException e) { throw new IllegalStateException(e); }
        p.stringPropertyNames().forEach(k -> v.put(k, p.getProperty(k).trim()));
        env.forEach((k, val) -> v.put(k.toLowerCase().replace('_', '.'), val));
        for (String a : args) v.put(a.substring(2, a.indexOf('=')), a.substring(a.indexOf('=') + 1));
        return new AppConfig(intIn(v, "notes.max.length", 1, 10_000), intIn(v, "workers", 1, 1_000),
                Duration.ofMillis(intIn(v, "request.timeout.ms", 1, 60_000)), Level.parse(v.getOrDefault("log.level", "INFO")));
    }

    private static int intIn(Map<String, String> v, String key, int min, int max) {
        String s = v.get(key);
        if (s == null) throw new IllegalStateException("missing config: " + key);
        try {
            int n = Integer.parseInt(s);
            if (n < min || n > max) throw new IllegalStateException(key + " must be in [" + min + ", " + max + "], got " + n);
            return n;
        } catch (NumberFormatException e) {
            throw new IllegalStateException(key + " must be an integer, got '" + s + "'");
        }
    }
}

// ---------------- structured logging with a trace id ----------------
final class Log {
    static final ThreadLocal<String> TRACE = new ThreadLocal<>();
    private static final Logger ROOT = Logger.getLogger("notes");

    static void init(Level level) {
        Formatter json = new Formatter() {
            @Override public String format(LogRecord r) {
                Object[] ps = r.getParameters();
                String trace = ps != null && ps.length > 0 && ps[0] != null ? ps[0].toString() : null;
                return "{\"level\":\"" + r.getLevel() + "\",\"logger\":\"" + r.getLoggerName() + "\""
                        + (trace != null ? ",\"trace\":\"" + trace + "\"" : "")
                        + ",\"msg\":\"" + r.getMessage().replace("\\", "\\\\").replace("\"", "\\\"") + "\""
                        + (r.getThrown() != null ? ",\"error\":\"" + r.getThrown().getClass().getSimpleName() + "\"" : "") + "}\n";
            }
        };
        Handler h = new StreamHandler(System.out, json) {
            @Override public synchronized void publish(LogRecord r) { super.publish(r); flush(); }
            @Override public synchronized void close() { flush(); }      // never close System.out itself
        };
        h.setLevel(Level.ALL);
        ROOT.setUseParentHandlers(false);
        ROOT.addHandler(h);
        ROOT.setLevel(level);
    }

    static void info(String logger, String msg) { log(Level.INFO, logger, msg, null); }
    static void warn(String logger, String msg) { log(Level.WARNING, logger, msg, null); }
    static void error(String logger, String msg, Throwable t) { log(Level.SEVERE, logger, msg, t); }
    static void debug(String logger, Supplier<String> msg) {
        if (ROOT.isLoggable(Level.FINE)) log(Level.FINE, logger, msg.get(), null);
    }

    private static void log(Level level, String logger, String msg, Throwable t) {
        LogRecord r = new LogRecord(level, msg);
        r.setLoggerName("notes." + logger);
        r.setParameters(new Object[] {TRACE.get()});
        r.setThrown(t);
        ROOT.log(r);
    }
}

// ---------------- metrics ----------------
final class Metrics {
    private final Map<String, LongAdder> counters = new ConcurrentHashMap<>();
    private final long[] buckets = new long[64 * 8];
    private long samples, maxMicros;

    void inc(String name) { counters.computeIfAbsent(name, k -> new LongAdder()).increment(); }

    synchronized void time(long micros) {
        buckets[(int) Math.floor(Math.log(Math.max(1, micros)) / Math.log(2) * 8)]++;
        samples++;
        maxMicros = Math.max(maxMicros, micros);
    }

    synchronized double percentileMs(double p) {
        long rank = (long) Math.ceil(p / 100 * samples), seen = 0;
        for (int b = 0; b < buckets.length; b++) {
            seen += buckets[b];
            if (seen >= rank && rank > 0) return Math.pow(2, (b + 0.5) / 8) / 1000;
        }
        return maxMicros / 1000.0;
    }

    String report() {
        StringBuilder sb = new StringBuilder("metrics:\n");
        new TreeMap<>(counters).forEach((k, v) -> sb.append(String.format("  %-24s %6d%n", k, v.sum())));
        synchronized (this) {
            sb.append(String.format("  latency  n=%d  p50=%.3f ms  p99=%.3f ms  max=%.3f ms%n",
                    samples, percentileMs(50), percentileMs(99), maxMicros / 1000.0));
        }
        return sb.toString();
    }
}

// ---------------- repository with transactions and optimistic locking ----------------
record Note(long id, String text, long version) {}

final class ConflictException extends RuntimeException {
    ConflictException(String m) { super(m); }
}

interface NoteRepository {
    Note create(String text);
    Optional<Note> find(long id);
    Note update(long id, String text, long expectedVersion);       // throws ConflictException on a stale version
    void inTransaction(java.util.function.Consumer<NoteRepository> work);
    int count();
    boolean healthy();
}

final class InMemoryNoteRepository implements NoteRepository {
    private final Map<Long, Note> rows = new HashMap<>();
    private final AtomicLong ids = new AtomicLong();
    private final ReentrantReadWriteLock lock = new ReentrantReadWriteLock();
    volatile boolean up = true;

    public Note create(String text) {
        lock.writeLock().lock();
        try {
            Note n = new Note(ids.incrementAndGet(), text, 1);
            rows.put(n.id(), n);
            return n;
        } finally { lock.writeLock().unlock(); }
    }

    public Optional<Note> find(long id) {
        lock.readLock().lock();
        try { return Optional.ofNullable(rows.get(id)); } finally { lock.readLock().unlock(); }
    }

    public Note update(long id, String text, long expectedVersion) {
        lock.writeLock().lock();
        try {
            Note cur = rows.get(id);
            if (cur == null) throw new java.util.NoSuchElementException("note " + id);
            if (cur.version() != expectedVersion) throw new ConflictException("note " + id + " is at version " + cur.version());
            Note n = new Note(id, text, cur.version() + 1);
            rows.put(id, n);
            return n;
        } finally { lock.writeLock().unlock(); }
    }

    /** All-or-nothing: work runs against a copy, which replaces the real rows only if work completes. */
    public void inTransaction(java.util.function.Consumer<NoteRepository> work) {
        lock.writeLock().lock();
        try {
            InMemoryNoteRepository tx = new InMemoryNoteRepository();
            tx.rows.putAll(rows);
            tx.ids.set(ids.get());
            work.accept(tx);                                         // an exception here discards tx: rollback
            rows.clear();
            rows.putAll(tx.rows);                                    // commit
            ids.set(tx.ids.get());
        } finally { lock.writeLock().unlock(); }
    }

    public int count() {
        lock.readLock().lock();
        try { return rows.size(); } finally { lock.readLock().unlock(); }
    }

    public boolean healthy() { return up; }
}

// ---------------- service layer ----------------
final class NoteService {
    sealed interface Result permits Ok, Err {}
    record Ok(Object value) implements Result {}
    record Err(int status, String message) implements Result {}

    private final NoteRepository repo;
    private final Metrics metrics;
    private final AppConfig config;

    NoteService(NoteRepository repo, Metrics metrics, AppConfig config) {
        this.repo = repo; this.metrics = metrics; this.config = config;
    }

    Result handle(String op, Supplier<Object> action) {
        long t0 = System.nanoTime();
        metrics.inc("requests." + op);
        try {
            Object v = action.get();
            return new Ok(v);
        } catch (IllegalArgumentException e) {
            metrics.inc("errors." + op + ".400");
            Log.warn("service", op + " rejected: " + e.getMessage());
            return new Err(400, e.getMessage());
        } catch (java.util.NoSuchElementException e) {
            metrics.inc("errors." + op + ".404");
            return new Err(404, e.getMessage());
        } catch (ConflictException e) {
            metrics.inc("errors." + op + ".409");
            Log.debug("service", () -> op + " conflict: " + e.getMessage());
            return new Err(409, e.getMessage());
        } catch (RuntimeException e) {
            metrics.inc("errors." + op + ".500");
            Log.error("service", op + " failed", e);
            return new Err(500, "internal error");
        } finally {
            metrics.time((System.nanoTime() - t0) / 1_000);
        }
    }

    Result create(String text) { return handle("create", () -> repo.create(validate(text))); }

    Result get(long id) {
        return handle("get", () -> repo.find(id).orElseThrow(() -> new java.util.NoSuchElementException("note " + id)));
    }

    Result edit(long id, String text, long version) { return handle("edit", () -> repo.update(id, validate(text), version)); }

    Result importAll(List<String> texts) {
        return handle("import", () -> {
            repo.inTransaction(tx -> texts.forEach(t -> tx.create(validate(t))));
            return texts.size();
        });
    }

    private String validate(String text) {
        if (text == null || text.isBlank()) throw new IllegalArgumentException("text is required");
        if (text.length() > config.maxNoteLength()) throw new IllegalArgumentException("text longer than " + config.maxNoteLength());
        return text.strip();
    }
}

// ---------------- application ----------------
class Main {
    static final String DEFAULTS = """
            notes.max.length = 200
            workers = 16
            request.timeout.ms = 2000
            log.level = INFO
            """;

    public static void main(String[] args) throws Exception {
        AppConfig config;
        try {
            config = AppConfig.load(DEFAULTS, Map.of("WORKERS", "32"), "--notes.max.length=80");
        } catch (IllegalStateException e) {
            System.out.println("startup failed: " + e.getMessage());
            return;
        }
        Log.init(config.logLevel());
        Log.info("app", "starting with " + config);

        try {
            AppConfig.load(DEFAULTS, Map.of("WORKERS", "lots"));
        } catch (IllegalStateException e) {
            Log.info("app", "(demo) a bad config would fail fast: " + e.getMessage());
        }

        InMemoryNoteRepository repo = new InMemoryNoteRepository();
        Metrics metrics = new Metrics();
        NoteService service = new NoteService(repo, metrics, config);
        AtomicBoolean ready = new AtomicBoolean(true);
        Supplier<String> health = () -> "live=true ready=" + (ready.get() && repo.healthy());
        Log.info("health", health.get());

        // A transactional import: the third text is invalid, so nothing is imported.
        Log.info("app", "import with a bad row -> " + service.importAll(List.of("alpha", "beta", " ", "delta")) + ", notes now " + repo.count());
        Log.info("app", "valid import -> " + service.importAll(List.of("alpha", "beta", "gamma")) + ", notes now " + repo.count());

        // Simulated traffic from many virtual threads, each request with its own trace id.
        Random seeds = new Random(1);
        try (ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 2_000; i++) {
                long seed = seeds.nextLong();
                int n = i;
                pool.submit(() -> {
                    Log.TRACE.set("req-" + n);
                    try {
                        Random r = new Random(seed);
                        switch (r.nextInt(10)) {
                            case 0, 1, 2 -> service.create(r.nextInt(25) == 0 ? "" : "note " + n);
                            case 3, 4 -> {
                                long id = 1 + r.nextInt(Math.max(1, repo.count()));
                                if (service.get(id) instanceof NoteService.Ok(Note note)) {
                                    service.edit(id, note.text() + "!", r.nextInt(8) == 0 ? note.version() - 1 : note.version());
                                }
                            }
                            default -> service.get(1 + r.nextInt(repo.count() + 50));
                        }
                    } finally {
                        Log.TRACE.remove();
                    }
                });
            }
        }

        // Shutdown hook: stop being ready, then report.
        // (It prints directly: JUL's own shutdown hook may already have reset the loggers.)
        Thread hook = new Thread(() -> {
            ready.set(false);
            System.out.println("shutdown: draining; " + health.get());
            System.out.print(metrics.report());
            System.out.println("shutdown: stopped cleanly with " + repo.count() + " notes");
        });
        Runtime.getRuntime().addShutdownHook(hook);
        System.exit(0);
    }
}
```

**Configuration** loads the three layers into a typed record and validates every value with its key in the message; a misconfigured service stops before serving anything (shown with `WORKERS=lots`).

**Logging** emits one JSON object per line with level, logger, message and the request's **trace ID**. The trace ID lives in a `ThreadLocal` set at the start of each request and removed in `finally`, which is the MDC pattern of SLF4J (with virtual threads, one per request, it's cheap; Java 25's `ScopedValue` is the modern alternative). Debug messages take a `Supplier`, so they cost nothing at INFO.

**The repository interface** hides storage: the in-memory version could be swapped for a JDBC one implementing the same methods with SQL. It shows two database ideas. **Optimistic locking**: each note has a version; `update` succeeds only if the caller saw the latest version, otherwise `ConflictException` (HTTP 409) tells the client to reload and retry. This prevents lost updates without holding locks while users think. **Transactions**: `inTransaction` runs the work against a private copy and swaps it in only if the work completes, so the import with a blank row changes nothing. A read-write lock lets many readers proceed concurrently.

**The service layer** validates input and maps exceptions to results with HTTP-like statuses in **one** place, counting requests and errors by operation and timing every call. Expected problems (400, 404, 409) are counted but not logged as errors; only unexpected failures (500) log with the exception, which keeps the logs meaningful.

**Workload and shutdown.** Two thousand requests run on virtual threads: creates (some invalid), reads, edits (some with stale versions, producing conflicts) and reads of missing notes. `System.exit` triggers the shutdown hook, exactly as SIGTERM would in a container: the service turns unready, then prints its metrics: request and error counts by type, and p50/p99 latency from the log-bucketed histogram.

**Extensions.** Implement `NoteRepository` with JDBC and H2 (keep the in-memory one for tests); expose `/health/live`, `/health/ready` and `/metrics` (in Prometheus text format) with Module 26's HTTP server; add a token-bucket rate limiter per client; record a JFR file during the workload and inspect allocation and lock contention in JDK Mission Control; package it with `jlink` into a minimal runtime and measure start-up with and without an AOT cache.
:::
