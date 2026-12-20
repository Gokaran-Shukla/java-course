# Java Mastery: from first class to the JVM and production

An exhaustive, interactive, open Java course in **29 modules (~260 hours)**. It starts with your first class and covers:

- objects, the type system, generics, collections, lambdas and streams;
- hand-built data structures and algorithms, testing and design;
- the JVM itself: bytecode, class loading, the JIT, memory, the garbage collectors, performance and benchmarking;
- concurrency, from the memory model to virtual threads;
- reflection, networking and HTTP, a complete interpreter for a small language, and native code with the Foreign Function & Memory API;
- the practice of running Java in production.

**▶ Open the course website: https://gokaran-shukla.github.io/java-course/**

## What makes it different

- **Run and edit every example in your browser.** Code is compiled with `javac -Xlint:all` and run on **OpenJDK 25** by a remote compiler service. The page shows compiler errors and warnings, output, exit codes and full stack traces.
- **Heavy use of graphics:**
  - **🧠 Step-through memory diagrams.** References on the stack and objects on the heap, followed line by line: aliasing, immutability, garbage becoming unreachable, and interpreter environments.
  - **Diagrams of the key ideas.** The compilation pipeline, dynamic dispatch, stream pipelines and the stages of a language implementation.
  - **Interactive widgets:**
    - two's-complement bits, IEEE-754 floats, bitwise operators, endianness and ASCII;
    - a `HashMap` explorer with hashing, buckets, collisions and resizing;
    - a generational garbage-collector simulator, and a thread-interleaving race demo;
    - a sorting visualiser, binary search, growth rates, an edit-distance table, a cache simulator and Amdahl's law.
- **A quiz after every concept.** There are 121 questions, single-answer and multiple-answer, each with an explanation.
- **105 auto-graded coding exercises.** Write Java in the browser, press ▶ Run tests, and see exactly which checks pass. A **full line-by-line explanation** of the solution follows every exercise.
- **An ambitious project after every module**, with a complete solution explained line by line. Projects include:
  - an exact money calculator, a word-search solver, and a bank-account system with an audit log;
  - a vector-drawing engine, an expression simplifier built on sealed types, and a robust CSV importer;
  - a generic graph library, a book-search engine, and an earthquake analytics report built on streams;
  - a crash-safe key-value store, a mini build tool, and a miniature test framework;
  - an AVL-tree sorted map, a diff tool, and a text-editor core;
  - a class-file parser, a garbage-collector simulator, and a k-means optimisation study;
  - a concurrent bank, a concurrent web crawler, a reflective JSON mapper, and an HTTP/1.1 server built from raw bytes;
  - **Jot**, a complete programming language with closures;
  - a native toolkit that calls the C library through FFM;
  - a production-style service with configuration, structured logs, metrics and graceful shutdown.
- **Practice Arena.** Random exams drawn from the whole course, plus a personal review deck of the questions you got wrong.
- **Usability:**
  - progress tracking, stored in your browser;
  - full-text search, dark mode, and print-friendly pages;
  - keyboard shortcuts: `/` to search, `n`/`p` for the next or previous module;
  - a one-page **cheat sheet**.
- **Everything is verified.** `tools/check.py` compiles and runs all 194 runnable examples with warnings enabled; the 4 examples that need Java 22+ (FFM) are run on JDK 25. It also checks that every exercise's solution passes its tests and that every starter fails them.

## Syllabus

| # | Module | Part |
|---|---|---|
| 01 | How Java Works | I · Foundations |
| 02 | Types, Values and Operators | I |
| 03 | Control Flow and Methods | I |
| 04 | Arrays and Strings | I |
| 05 | Classes and Objects | I |
| 06 | ★ Inheritance and Polymorphism | II · Object-Oriented and Typed Design |
| 07 | ★ Interfaces, Records, Enums and Sealed Types | II |
| 08 | ★ Exceptions and Error Handling | II |
| 09 | ★ Generics | II |
| 10 | ★ The Collections Framework | III · The Standard Library |
| 11 | ★ Lambdas and Functional Interfaces | III |
| 12 | ★ Streams | III |
| 13 | Text, Regular Expressions and Dates | III |
| 14 | Files and I/O | III |
| 15 | Packages, Modules and Builds | III |
| 16 | Testing | IV · Building Real Programs |
| 17 | Data Structures from Scratch | IV |
| 18 | Algorithms | IV |
| 19 | Design Principles and Patterns | IV |
| 20 | ★ Inside the JVM | V · The JVM, Performance and Concurrency |
| 21 | ★ Memory and Garbage Collection | V |
| 22 | ★ Performance and Benchmarking | V |
| 23 | ★ Concurrency I: Threads, Locks and the Memory Model | V |
| 24 | ★ Concurrency II: Executors, Futures and Virtual Threads | V |
| 25 | Reflection, Annotations and Method Handles | VI · Professional Java |
| 26 | Networking and HTTP | VI |
| 27 | Capstone: Building an Interpreter | VI |
| 28 | Native Code: the Foreign Function & Memory API and JNI | VI |
| 29 | Java in Practice: Data, Logging, Configuration and Operations | VI |

★ = the most heavily weighted parts of the course (see the study plan on the home page).

## Repository layout

```text
content/        course source: one Markdown file per module (+ study plan, cheat sheet)
assets/         front-end: app.js (runner, quizzes, exercises), memviz.js, widgets.js, Harness.java, style.css
tools/build.py  static-site generator  ->  docs/  (served by GitHub Pages)
tools/check.py  compiles and runs every example, validates every exercise
docs/           the generated website (do not edit by hand)
```

### Authoring syntax

````text
```java         compiled + run (must be warning-free under -Xlint:all and exit 0)
```java error   must fail to compile or throw an uncaught exception
```java warn    must produce a javac warning
```java exit    must exit with a non-zero status
```java jdk25   runnable in the browser (JDK 25), skipped by a local JDK 21 checker (Java 22+ APIs such as FFM)
```java norun   display only (fragments, programs needing a network, a database or other libraries)
```stdin        directly after a java block: the program's standard input

:::quiz single | multi            :::answer Optional title         :::note / warn / deep / tip
Question                          markdown (hidden until clicked)  callout box
- [ ] wrong                       :::                              :::
- [x] right
> explanation
:::

:::exercise Title
prompt
```java starter    ```java solution    ```java tests
...                ...                 class Main { public static void main(String[] a) { Check.eq("label", () -> f(2), 4); Check.done(); } }
```                ```                 ```
walkthrough of the solution
:::

:::mem Title          step-through memory diagram (optional ```java block, then steps)
@ LINE | caption
stack main
  p : Point -> #p1 *
heap
  #p1 : Point = x=3.0 | y=4.0
:::

:::flow Caption       a -> [stage] -> b (one chain per line)
:::widget intbits | floatbits | bitops | endian | ascii | hashmap | gcgen | interleave | sortviz | bsearch | bigo | editdist | cachesim | amdahl
````

All classes of an example share one file, so top-level types are written without `public` (the runner strips it if present).

### Build locally

```bash
python3 -m pip install markdown pygments
python3 tools/check.py          # compile and run every example (needs JDK 21+)
python3 tools/check.py "12-*"   # just one module
python3 tools/build.py          # generate docs/
python3 -m http.server -d docs 8000   # open http://localhost:8000
```

## Author

**Gokaran Shukla** · https://gokaran-shukla.github.io · [GitHub](https://github.com/Gokaran-Shukla)

## License

Course text: CC BY 4.0. Code: MIT. See `LICENSE`.
