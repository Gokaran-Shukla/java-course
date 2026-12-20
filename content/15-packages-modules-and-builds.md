---
title: Packages, Modules and Builds
part: Part III · The Standard Library
focus: ★★☆ Important
time: 7 h
summary: Organising code into packages and the matching directory layout; imports, static imports and name clashes; package-private access as a design tool; the classpath, class loading and JAR files with manifests; the Java Platform Module System (module-info.java, requires, exports, opens, transitive, services with uses/provides); strong encapsulation; the standard project layout; Maven and Gradle builds, dependencies, scopes and the lifecycle; semantic versioning and dependency conflicts; Javadoc; jlink and jpackage for distribution; the source-code launcher. Project: a mini build tool that resolves module dependencies, computes a build order, detects cycles and enforces exports.
---

Small programs fit in one file. Real programs have hundreds of classes, depend on libraries written by others, and must be compiled, tested, packaged and shipped. This module covers the structures Java provides for that: **packages** (namespaces and access boundaries), **JAR files** and the **classpath**, the **module system** (explicit dependencies and strong encapsulation), and the **build tools** (Maven, Gradle) that every professional Java project uses.

Because the course's runner compiles a single file, most code in this module is shown as files you would create in a real project; the exercises and the project model the same ideas in plain Java.

## 15.1 Packages

A **package** groups related types and gives them a namespace. The `package` declaration must be the first statement of a file, and the source directory structure mirrors the package name:

```text
my-app/
└── src/main/java/
    └── org/example/shop/
        ├── App.java                    package org.example.shop;
        ├── model/
        │   ├── Product.java            package org.example.shop.model;
        │   └── Order.java              package org.example.shop.model;
        └── pricing/
            ├── PriceCalculator.java    package org.example.shop.pricing;
            └── TaxRules.java           package org.example.shop.pricing;   (package-private helper)
```

```java norun
package org.example.shop.pricing;

import java.math.BigDecimal;                    // single-type import
import java.util.*;                             // on-demand import (all public types of java.util)
import static java.math.RoundingMode.HALF_EVEN; // static import of a constant
import org.example.shop.model.Order;

public final class PriceCalculator {            // public: usable from other packages
    public BigDecimal total(Order order) {
        BigDecimal sum = TaxRules.applyTax(order.subtotal());   // same package: no import needed
        return sum.setScale(2, HALF_EVEN);
    }
}

final class TaxRules {                          // no modifier: package-private, invisible outside pricing
    static BigDecimal applyTax(BigDecimal amount) {
        return amount.multiply(new BigDecimal("1.15"));
    }
}
```

- **Naming:** reverse domain names (`org.example.shop`, `com.google.common`), all lowercase. A type's **fully qualified name** is `org.example.shop.pricing.PriceCalculator`.
- **Imports** are only a shorthand for names; they don't load or include anything. `java.lang` is imported automatically. If two imported packages contain the same simple name (`java.util.List` and `java.awt.List`), import one explicitly or use fully qualified names.
- **Package-private** (no modifier) is the default access: visible within the package only. It's a powerful design tool: a package can expose one small `public` class and hide all its helpers.
- Subpackages have **no special access** to their parent: `org.example.shop` and `org.example.shop.model` are unrelated packages as far as access is concerned.
- A file may contain at most one `public` top-level type, whose name must match the file name.

:::quiz multi
Which statements are true?
- [x] A class with no access modifier can be used only from its own package
- [ ] `import java.util.*;` makes the compiled program larger
- [x] `java.lang.String` can be used without an import
- [ ] Classes in `org.example.shop.model` can access package-private members of `org.example.shop`
- [x] The fully qualified name of a type includes its package
> Imports affect name lookup at compile time only. Packages form no hierarchy for access purposes.
:::

## 15.2 The classpath, class loading and JAR files

When the JVM needs a class, a **class loader** finds its `.class` file. On the **classpath**, the application class loader looks in each listed directory or JAR file for the path that matches the package: `org/example/shop/App.class`.

```bash
# compile all sources into out/, keeping the package directories
javac -d out $(find src/main/java -name '*.java')

# run: the classpath lists where to look for classes
java -cp out:lib/gson-2.11.0.jar org.example.shop.App

# package into a JAR (a ZIP file of classes plus a manifest)
jar --create --file shop.jar --main-class org.example.shop.App -C out .
java -jar shop.jar
jar --list --file shop.jar | head
```

A **JAR** (Java ARchive) is a ZIP file containing class files, resources (images, configuration) and `META-INF/MANIFEST.MF`, which can name the `Main-Class` and a `Class-Path` of other JARs.

**Class loaders form a hierarchy** and delegate to their parent first: the *bootstrap* loader (core modules such as `java.base`), the *platform* loader (other JDK modules), and the *application* loader (your classpath). A class is identified by its name **and** its loader, which lets application servers load two versions of a library side by side. Classes are loaded **lazily**, the first time they're used, and initialised then (Module 5).

**The classpath's weaknesses** ("JAR hell"): if two JARs contain the same class, the first one on the path silently wins; a missing dependency is only discovered when some code path first needs it (`NoClassDefFoundError` at run time); and any public class in any JAR can be used by anyone, including internal implementation classes. The module system addresses all three.

:::quiz single
A program compiles, but at run time fails with `NoClassDefFoundError: com/google/gson/Gson`. What is the most likely cause?
- [ ] A syntax error in `Gson.java`
- [x] The Gson JAR was on the classpath at compile time but not at run time
- [ ] The class was garbage-collected
- [ ] `Gson` isn't public
> The compiler and the JVM each need the dependency on their own path. Build tools manage both for you.
:::

## 15.3 The Java Platform Module System

Since Java 9, code can be organised into **modules**. A module is a set of packages with a **descriptor**, `module-info.java`, at the root of its source tree, declaring what it needs and what it offers.

```java norun
// src/org.example.shop/module-info.java
module org.example.shop {
    requires java.net.http;                     // a dependency on another module
    requires transitive org.example.money;      // our users also get org.example.money
    requires static lombok;                     // needed at compile time only

    exports org.example.shop.api;               // only this package is accessible to other modules
    exports org.example.shop.spi to org.example.plugins;   // qualified export
    opens org.example.shop.model to com.fasterxml.jackson.databind;   // allow deep reflection (Module 25)

    uses org.example.shop.spi.PaymentProvider;  // a service this module consumes
    provides org.example.shop.spi.PaymentProvider
        with org.example.shop.internal.CardPayments;   // a service implementation it offers
}
```

| Directive | Meaning |
|---|---|
| `requires M` | this module reads module M; compiling or starting without M fails immediately |
| `requires transitive M` | modules that require us also read M (for types in our API) |
| `exports p` | public types in package `p` are accessible to other modules; **everything else is hidden**, even `public` classes |
| `exports p to M` | only module M may access `p` |
| `opens p` | allow reflective access to all members of `p` at run time (frameworks, serialisers) |
| `uses S` / `provides S with Impl` | service loading through `java.util.ServiceLoader` |

**What modules give you:**

1. **Reliable configuration:** missing or duplicate modules are detected when the program starts, not hours later.
2. **Strong encapsulation:** `public` no longer means "visible to the world"; only exported packages are. The JDK uses this to hide its internals (`sun.misc`, `jdk.internal`), which is why old code that used them needs `--add-opens`.
3. **Smaller runtimes:** `jlink` builds a custom JRE with only the modules you need.

```bash
javac -d out --module-source-path src $(find src -name '*.java')
java --module-path out --module org.example.shop/org.example.shop.App
java --list-modules | head -5               # the JDK itself is ~70 modules
jdeps --module-path out -s out/org.example.shop   # who depends on whom
```

Code on the classpath runs in the **unnamed module**, which reads every module but can only access exported packages. Libraries can be used as **automatic modules** (a plain JAR on the module path becomes a module named after its file or manifest). Many applications still use the classpath; libraries increasingly ship `module-info`.

:::quiz multi
Module `a` has `exports a.api;` and also contains a `public class a.internal.Engine`. Module `b` has `requires a;`. Which statements are true?
- [x] Code in `b` can use public types in `a.api`
- [ ] Code in `b` can use `a.internal.Engine` because it is `public`
- [x] Starting the application without module `a` fails at launch
- [ ] Code in `b` can use everything `a` requires, automatically
- [x] `a` can expose `a.internal` to `b` alone with `exports a.internal to b;`
> Readability is not transitive unless `a` declares `requires transitive`.
:::

## 15.4 Services with ServiceLoader

Services let a module discover implementations of an interface **without knowing their classes**: plugins, codecs, payment providers. In the module system they are declared with `uses` and `provides`; on the classpath, with a file `META-INF/services/<interface name>` listing implementation classes. The single-file version below registers implementations by hand to show the pattern.

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;

interface Codec {                                    // the service interface (an SPI)
    String name();

    String encode(String s);
}

final class Rot13 implements Codec {
    public String name() { return "rot13"; }

    public String encode(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) {
            b.append(Character.isLetter(c) ? (char) ((Character.isUpperCase(c) ? 'A' : 'a') + (Character.toLowerCase(c) - 'a' + 13) % 26) : c);
        }
        return b.toString();
    }
}

final class Reverse implements Codec {
    public String name() { return "reverse"; }

    public String encode(String s) { return new StringBuilder(s).reverse().toString(); }
}

final class Registry {                               // what ServiceLoader does for you, in miniature
    private final Map<String, Codec> byName = new TreeMap<>();

    Registry(List<Codec> discovered) {
        discovered.forEach(c -> byName.put(c.name(), c));
    }

    Optional<Codec> find(String name) {
        return Optional.ofNullable(byName.get(name));
    }

    java.util.Set<String> names() {
        return byName.keySet();
    }
}

class Main {
    public static void main(String[] args) {
        // In a modular application:  ServiceLoader.load(Codec.class).stream().map(ServiceLoader.Provider::get).toList()
        Registry r = new Registry(List.of(new Rot13(), new Reverse()));
        System.out.println("available codecs: " + r.names());
        for (String n : List.of("rot13", "reverse", "base64")) {
            System.out.println(n + ": " + r.find(n).map(c -> c.encode("Hello, Modules")).orElse("(no provider)"));
        }
    }
}
```

The JDK itself uses services everywhere: JDBC drivers, charsets, file-system providers, `java.net.http` handlers.

## 15.5 Build tools: Maven and Gradle

A **build tool** downloads dependencies (and *their* dependencies) from a repository such as **Maven Central**, compiles, runs tests, packages and publishes, the same way on every machine. Both major tools use the same **standard layout**:

```text
my-app/
├── pom.xml  (Maven)  or  build.gradle.kts + settings.gradle.kts  (Gradle)
└── src/
    ├── main/java/…          production code
    ├── main/resources/…     configuration, templates (copied into the JAR)
    ├── test/java/…          tests (Module 16)
    └── test/resources/…
```

```xml
<!-- pom.xml (Maven): declarative XML -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId>
  <artifactId>shop</artifactId>
  <version>1.4.2</version>
  <properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.google.code.gson</groupId>
      <artifactId>gson</artifactId>
      <version>2.11.0</version>
    </dependency>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.3</version>
      <scope>test</scope>                <!-- only on the test classpath -->
    </dependency>
  </dependencies>
</project>
```

```kotlin
// build.gradle.kts (Gradle): a Kotlin script
plugins {
    application
}

java {
    toolchain { languageVersion = JavaLanguageVersion.of(25) }
}

repositories { mavenCentral() }

dependencies {
    implementation("com.google.code.gson:gson:2.11.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.3")
}

application { mainClass = "org.example.shop.App" }
tasks.test { useJUnitPlatform() }
```

```bash
mvn package            # validate → compile → test → package (target/shop-1.4.2.jar)
mvn dependency:tree    # who brought in which library
./gradlew build        # compile, test and assemble
./gradlew run
./gradlew dependencies --configuration runtimeClasspath
```

- **Coordinates** `groupId:artifactId:version` identify every library.
- **Scopes/configurations**: `compile`/`implementation` (needed to compile and run), `runtime`/`runtimeOnly` (e.g. a JDBC driver), `test`/`testImplementation`, `provided`/`compileOnly`.
- **Transitive dependencies** are resolved automatically. When two libraries need different versions of the same third library, the tool picks one: Maven chooses the *nearest* declaration in the tree, Gradle the *highest* version. Inspect the tree when you see `NoSuchMethodError` at run time: it usually means a different version was picked than the one a library was compiled against.
- Use the **Maven Wrapper** (`mvnw`) or **Gradle Wrapper** (`gradlew`) so everyone builds with the same tool version.

:::exercise Resolving version conflicts
A dependency tree is flattened into a list of coordinates `"group:artifact:version"` with numeric versions such as `"1.10.2"`, in the order a breadth-first walk of the tree meets them (nearest first). Write in class `Resolve`:

- `static Map<String, String> highestWins(List<String> coords)`: Gradle's strategy, the highest version of each `group:artifact`;
- `static Map<String, String> nearestWins(List<String> coords)`: Maven's strategy, the first version met for each.

Both return a `TreeMap` from `group:artifact` to the chosen version. Compare versions numerically, part by part (`1.10` > `1.9`); a missing part counts as 0.

```java starter
import java.util.List;
import java.util.Map;

class Resolve {
    static Map<String, String> highestWins(List<String> coords) {
        return Map.of();
    }

    static Map<String, String> nearestWins(List<String> coords) {
        return Map.of();
    }
}
```

```java solution
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

class Resolve {
    static int compareVersions(String a, String b) {
        String[] x = a.split("\\."), y = b.split("\\.");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int p = i < x.length ? Integer.parseInt(x[i]) : 0;
            int q = i < y.length ? Integer.parseInt(y[i]) : 0;
            if (p != q) {
                return Integer.compare(p, q);
            }
        }
        return 0;
    }

    static Map<String, String> highestWins(List<String> coords) {
        Map<String, String> out = new TreeMap<>();
        for (String c : coords) {
            int cut = c.lastIndexOf(':');
            out.merge(c.substring(0, cut), c.substring(cut + 1), (old, neu) -> compareVersions(neu, old) > 0 ? neu : old);
        }
        return out;
    }

    static Map<String, String> nearestWins(List<String> coords) {
        Map<String, String> out = new TreeMap<>();
        for (String c : coords) {
            int cut = c.lastIndexOf(':');
            out.putIfAbsent(c.substring(0, cut), c.substring(cut + 1));
        }
        return out;
    }
}
```

```java tests
import java.util.List;

class Main {
    static final List<String> TREE = List.of(
            "org.example:shop:1.4.2", "com.google.code.gson:gson:2.9.0",
            "org.slf4j:slf4j-api:1.7.36", "com.google.code.gson:gson:2.11.0", "org.slf4j:slf4j-api:2.0.16");

    public static void main(String[] args) {
        Check.eq("highestWins", () -> Resolve.highestWins(TREE).toString(),
                "{com.google.code.gson:gson=2.11.0, org.example:shop=1.4.2, org.slf4j:slf4j-api=2.0.16}");
        Check.eq("nearestWins", () -> Resolve.nearestWins(TREE).toString(),
                "{com.google.code.gson:gson=2.9.0, org.example:shop=1.4.2, org.slf4j:slf4j-api=1.7.36}");
        Check.eq("1.10 beats 1.9", () -> Resolve.highestWins(List.of("a:b:1.9", "a:b:1.10")).get("a:b"), "1.10");
        Check.eq("missing parts count as 0", () -> Resolve.highestWins(List.of("a:b:2", "a:b:2.0.1")).get("a:b"), "2.0.1");
        Check.done();
    }
}
```

**Line by line.** `lastIndexOf(':')` separates the version from `group:artifact`, which itself contains a colon. `highestWins` uses `Map.merge` with a function that keeps the larger of the old and new versions; `nearestWins` uses `putIfAbsent`, so the first version met stays. Versions are compared numerically part by part, since as strings `"1.10" < "1.9"`. The test data shows why the strategies matter: with Maven's rule this project would run on `slf4j-api` 1.7 while some library expects 2.0, a classic source of `NoSuchMethodError`.
:::

## 15.6 Semantic versioning

Most libraries follow **semantic versioning**, `MAJOR.MINOR.PATCH`: increment PATCH for compatible bug fixes, MINOR for compatible new features, MAJOR for incompatible changes. Pre-release versions such as `2.0.0-rc.1` sort *before* `2.0.0`.

:::exercise Comparing semantic versions
Write `record Version(int major, int minor, int patch, String pre) implements Comparable<Version>` with a static `parse(String s)` accepting `"1.4.2"` or `"2.0.0-rc.1"` (throw `IllegalArgumentException` for anything else; `pre` is `""` if absent), a `compareTo` that orders by major, minor, patch, and puts a pre-release before the release (compare two pre-release strings lexicographically), `toString` that reproduces the input format, and `boolean isCompatibleWith(Version required)`: same major version and not older than `required`.

```java starter
record Version(int major, int minor, int patch, String pre) implements Comparable<Version> {
    static Version parse(String s) {
        return new Version(0, 0, 0, "");
    }

    @Override
    public int compareTo(Version o) {
        return 0;
    }

    boolean isCompatibleWith(Version required) {
        return false;
    }
}
```

```java solution
import java.util.regex.Matcher;
import java.util.regex.Pattern;

record Version(int major, int minor, int patch, String pre) implements Comparable<Version> {
    private static final Pattern P = Pattern.compile("(\\d+)\\.(\\d+)\\.(\\d+)(?:-([0-9A-Za-z.]+))?");

    static Version parse(String s) {
        Matcher m = P.matcher(s.strip());
        if (!m.matches()) {
            throw new IllegalArgumentException("not a semantic version: " + s);
        }
        return new Version(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3)),
                m.group(4) == null ? "" : m.group(4));
    }

    @Override
    public int compareTo(Version o) {
        int c = Integer.compare(major, o.major);
        if (c == 0) {
            c = Integer.compare(minor, o.minor);
        }
        if (c == 0) {
            c = Integer.compare(patch, o.patch);
        }
        if (c == 0 && !pre.equals(o.pre)) {
            if (pre.isEmpty()) {
                c = 1;                          // release > pre-release
            } else if (o.pre.isEmpty()) {
                c = -1;
            } else {
                c = pre.compareTo(o.pre);
            }
        }
        return c;
    }

    boolean isCompatibleWith(Version required) {
        return major == required.major && compareTo(required) >= 0;
    }

    @Override
    public String toString() {
        return major + "." + minor + "." + patch + (pre.isEmpty() ? "" : "-" + pre);
    }
}
```

```java tests
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("parse and print", () -> Version.parse("2.0.0-rc.1").toString(), "2.0.0-rc.1");
        Check.eq("parse release", () -> Version.parse(" 1.10.3 "), new Version(1, 10, 3, ""));
        Check.throwsEx("reject 1.2", IllegalArgumentException.class, () -> Version.parse("1.2"));
        Check.eq("sorting", () -> {
            List<Version> vs = new ArrayList<>();
            for (String s : List.of("1.10.0", "1.2.0", "2.0.0", "2.0.0-rc.1", "1.2.10", "2.0.0-beta")) vs.add(Version.parse(s));
            Collections.sort(vs);
            return vs.toString();
        }, "[1.2.0, 1.2.10, 1.10.0, 2.0.0-beta, 2.0.0-rc.1, 2.0.0]");
        Check.ok("1.5.0 satisfies 1.4.2", () -> Version.parse("1.5.0").isCompatibleWith(Version.parse("1.4.2")));
        Check.ok("2.0.0 does not satisfy 1.4.2", () -> !Version.parse("2.0.0").isCompatibleWith(Version.parse("1.4.2")));
        Check.ok("1.4.1 does not satisfy 1.4.2", () -> !Version.parse("1.4.1").isCompatibleWith(Version.parse("1.4.2")));
        Check.done();
    }
}
```

**Line by line.** The regular expression captures the three numbers and an optional pre-release tag after a hyphen; `matches()` rejects anything that isn't the whole pattern. `compareTo` compares numerically field by field (so `1.10.0 > 1.2.0`, which plain string comparison gets wrong), and only when all three numbers tie does the pre-release tag matter: no tag beats any tag. The record's generated `equals` agrees with `compareTo`, since both use all four components. Compatibility follows semver: a newer version within the same major version may be substituted.
:::

## 15.7 Documentation and distribution

**Javadoc** comments (`/** … */`) before public types and members become HTML documentation with `javadoc` (or `mvn javadoc:javadoc`). Describe what the method does, each parameter, the return value and the exceptions; since Java 18, `{@snippet}` embeds checked code examples.

```java norun
/**
 * Returns the price of an order including tax, rounded to cents.
 *
 * @param order the order to price; must not be {@code null}
 * @return the total, never negative
 * @throws IllegalArgumentException if the order contains an unknown product
 * @see TaxRules
 * @since 1.4
 */
public BigDecimal total(Order order) { … }
```

**Shipping an application:**

| Tool | Produces |
|---|---|
| `jar` | a JAR; users need a JDK/JRE installed |
| "fat"/"uber" JAR (Maven Shade, Gradle Shadow) | one JAR with all dependencies inside |
| `jlink` | a trimmed runtime image containing only the modules used (tens of MB instead of hundreds) |
| `jpackage` | a native installer (`.msi`, `.dmg`, `.deb`) with a bundled runtime |
| GraalVM Native Image | a native executable compiled ahead of time; millisecond start-up, smaller memory, some limits on reflection |
| container image (Docker, Jib) | the application plus a runtime, for servers |

**Running source directly:** `java Hello.java` compiles and runs a single file in memory (Java 11); since Java 22, the launcher also compiles other source files it needs from the same directory tree, so small multi-file programs need no build step at all.

## Challenge questions

**1.** Why can't you use `public class sun.misc.Unsafe` from a modern JDK without extra flags, even though the class is `public`?

:::answer Answer
It lives in the `jdk.unsupported` module (and other internals in `java.base` packages such as `jdk.internal.misc`) whose packages aren't exported to application code, or only exported with warnings. Under the module system, `public` means accessible to other modules **only if the package is exported**. Since Java 16, strong encapsulation of internals is enforced by default; access requires command-line flags such as `--add-exports` or `--add-opens`, which make the dependency on internals explicit. (`sun.misc.Unsafe`'s memory-access methods are also being removed in favour of the supported `VarHandle` and FFM APIs.)
:::

**2.** Library A requires `commons-x:2.1`, library B requires `commons-x:3.0`, and your application needs both A and B. What can go wrong, and what are your options?

:::answer Answer
Only one version of `commons-x` can be on the classpath. If version 3.0 removed or changed methods that A calls, A fails at run time with `NoSuchMethodError` or `NoClassDefFoundError` when it reaches that code, even though everything compiled. Options: find versions of A and B that agree; check whether 3.0 is actually backward compatible for A's usage and force it (Maven `dependencyManagement`, Gradle constraints); **shade** (relocate) one copy into a different package inside A's JAR; or isolate the libraries with separate class loaders (as application servers and plugin systems do).
:::

**3.** What problem does `requires transitive` solve? Give an example.

:::answer Answer
If module `shop` has a public method `Money total()` where `Money` comes from module `money`, then any module that requires `shop` and calls `total()` must also read `money`, or it can't use the return type. With `requires transitive money;` in `shop`'s descriptor, every module that requires `shop` automatically reads `money`, so clients don't need to know about and repeat `shop`'s API dependencies.
:::

## Module project: a mini build tool

**Goal.** Model what a build tool and the module system check before compiling anything. Input: a list of module descriptors in a simplified text format:

```text
module app   requires shop, util   exports -
module shop  requires money        exports shop.api
module money requires -            exports money
module util  requires -            exports util
uses app -> shop.internal
```

Write a program that:

- parses the descriptors (a `record Module(String name, Set<String> requires, Set<String> exports)`);
- reports **missing** modules (required but not declared);
- detects **cycles** in the `requires` graph and prints one cycle;
- computes a **build order** (dependencies first) when there is no cycle;
- checks `uses X -> package` lines: module X may use a package only if it belongs to X itself or is exported by a module that X **reads** (directly, or through `requires transitive`, written `requires transitive:money`).

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;

record Module(String name, Set<String> requires, Set<String> transitive, Set<String> exports) {}

record Use(String module, String pkg) {}

final class ModuleGraph {
    final Map<String, Module> modules = new LinkedHashMap<>();
    final List<Use> uses = new ArrayList<>();

    static Set<String> list(String s) {
        Set<String> out = new LinkedHashSet<>();
        if (!s.equals("-")) {
            for (String part : s.split("\\s*,\\s*")) {
                out.add(part.strip());
            }
        }
        return out;
    }

    void parse(String text) {
        for (String raw : text.strip().split("\n")) {
            String line = raw.strip();
            if (line.startsWith("module ")) {
                String[] p = line.split("\\s+(?=requires|exports)");
                String name = p[0].substring(7).strip();
                Set<String> req = new LinkedHashSet<>(), trans = new LinkedHashSet<>();
                for (String r : list(p[1].substring(8).strip())) {
                    if (r.startsWith("transitive:")) {
                        String m = r.substring(11);
                        req.add(m);
                        trans.add(m);
                    } else {
                        req.add(r);
                    }
                }
                modules.put(name, new Module(name, req, trans, list(p[2].substring(7).strip())));
            } else if (line.startsWith("uses ")) {
                String[] p = line.substring(5).split("->");
                uses.add(new Use(p[0].strip(), p[1].strip()));
            }
        }
    }

    Set<String> missing() {
        Set<String> out = new TreeSet<>();
        modules.values().forEach(m -> m.requires().stream().filter(r -> !modules.containsKey(r)).forEach(out::add));
        return out;
    }

    Optional<List<String>> findCycle() {
        Map<String, Integer> state = new HashMap<>();        // 0 = unvisited, 1 = on the current path, 2 = done
        Deque<String> path = new ArrayDeque<>();
        for (String start : modules.keySet()) {
            Optional<List<String>> c = dfs(start, state, path);
            if (c.isPresent()) {
                return c;
            }
        }
        return Optional.empty();
    }

    private Optional<List<String>> dfs(String m, Map<String, Integer> state, Deque<String> path) {
        int s = state.getOrDefault(m, 0);
        if (s == 2 || !modules.containsKey(m)) {
            return Optional.empty();
        }
        if (s == 1) {                                         // back edge: m is already on the path
            List<String> cycle = new ArrayList<>();
            boolean in = false;
            for (String p : path.reversed()) {
                in |= p.equals(m);
                if (in) {
                    cycle.add(p);
                }
            }
            cycle.add(m);
            return Optional.of(cycle);
        }
        state.put(m, 1);
        path.push(m);
        for (String r : modules.get(m).requires()) {
            Optional<List<String>> c = dfs(r, state, path);
            if (c.isPresent()) {
                return c;
            }
        }
        path.pop();
        state.put(m, 2);
        return Optional.empty();
    }

    List<String> buildOrder() {
        List<String> order = new ArrayList<>();
        Set<String> done = new LinkedHashSet<>();
        for (String m : modules.keySet()) {
            visit(m, done, order);
        }
        return order;
    }

    private void visit(String m, Set<String> done, List<String> order) {
        if (!modules.containsKey(m) || !done.add(m)) {
            return;
        }
        for (String r : modules.get(m).requires()) {
            visit(r, done, order);
        }
        order.add(m);                                          // after all its dependencies
    }

    Set<String> reads(String m) {
        Set<String> out = new TreeSet<>();
        Deque<String> todo = new ArrayDeque<>(modules.get(m).requires());
        while (!todo.isEmpty()) {
            String r = todo.pop();
            if (out.add(r) && modules.containsKey(r)) {
                todo.addAll(modules.get(r).transitive());       // readability flows through requires transitive
            }
        }
        return out;
    }

    String checkUse(Use u) {
        Module m = modules.get(u.module());
        if (m == null) {
            return "unknown module " + u.module();
        }
        if (u.pkg().startsWith(m.name() + ".") || u.pkg().equals(m.name())) {
            return "OK (own package)";
        }
        for (String r : reads(m.name())) {
            Module dep = modules.get(r);
            if (dep != null && dep.exports().contains(u.pkg())) {
                return "OK (exported by " + r + ")";
            }
        }
        Optional<Module> owner = modules.values().stream()
                .filter(x -> x.exports().contains(u.pkg()) || u.pkg().equals(x.name()) || u.pkg().startsWith(x.name() + "."))
                .findFirst();
        return owner.map(o -> o.exports().contains(u.pkg())
                        ? "ERROR: " + m.name() + " doesn't read " + o.name() + ", which exports " + u.pkg()
                        : "ERROR: package " + u.pkg() + " is not exported by " + o.name())
                .orElse("ERROR: package " + u.pkg() + " not found in any module");
    }
}

class Main {
    static void report(String title, String text) {
        System.out.println("== " + title);
        ModuleGraph g = new ModuleGraph();
        g.parse(text);
        System.out.println("modules: " + g.modules.keySet());
        Set<String> missing = g.missing();
        if (!missing.isEmpty()) {
            System.out.println("missing modules: " + missing);
        }
        g.findCycle().ifPresentOrElse(
                c -> System.out.println("cycle: " + String.join(" -> ", c) + " (no build order exists)"),
                () -> System.out.println("build order: " + g.buildOrder()));
        for (Use u : g.uses) {
            System.out.printf("%-6s uses %-14s %s%n", u.module(), u.pkg(), g.checkUse(u));
        }
        System.out.println();
    }

    public static void main(String[] args) {
        report("a healthy project", """
                module app   requires shop, util   exports -
                module shop  requires transitive:money, http   exports shop.api
                module money requires -            exports money
                module util  requires -            exports util
                module http  requires -            exports http.client
                uses app -> shop.api
                uses app -> money
                uses app -> shop.internal
                uses app -> http.client
                uses shop -> shop.internal
                """);
        report("a broken project", """
                module a requires b       exports a
                module b requires c       exports b
                module c requires a, zzz  exports c
                uses a -> c
                """);
    }
}
```

**Parsing.** Each `module` line is split just before the words `requires` and `exports` with a **lookahead** (`\s+(?=requires|exports)`), so the keywords stay attached to their lists. A requirement written `transitive:money` is recorded both as a normal requirement and in the `transitive` set.

**Missing modules** are requirements with no matching descriptor: `zzz` in the second project. A real launcher refuses to start in that case (reliable configuration).

**Cycle detection** is a depth-first search with three states: unvisited, on the current path, finished. Reaching a module that is *on the current path* means a back edge, i.e. a cycle; the path stack is then read from the bottom to extract exactly the modules in the cycle. The module system forbids cycles in `requires`, because modules must be resolvable and initialisable in some order.

**Build order** is a post-order DFS: a module is added only after all its requirements, which is a topological order of the dependency graph (Module 9 used Kahn's algorithm for the same problem).

**Readability and exports.** `reads(m)` is the set of modules whose exported packages `m` can see: its direct requirements plus everything reachable through `requires transitive` edges. So `app` reads `money` through `shop`'s transitive requirement but not `http`, which `shop` requires without `transitive`. `checkUse` then mirrors the compiler's check: a package is accessible if it's the module's own, or exported by a module it reads; otherwise the error says which condition failed: the package isn't exported at all (`shop.internal`), or it is exported but by a module that the user doesn't read (`http.client`).

**Extensions.** Support qualified exports (`exports shop.spi to plugins`); detect **split packages** (the same package in two modules, which the module system forbids); assign each module to a build "wave" so independent modules can compile in parallel; read real `module-info.java` files with regular expressions.
:::
