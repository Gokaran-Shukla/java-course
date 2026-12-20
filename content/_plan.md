## Study plan and how the course is weighted

The course runs to about **260 hours** and is deliberately **unequal**. Java is a language of objects, types and a managed runtime, so the heaviest weight goes to what makes Java programmers effective: **object-oriented and data-oriented design, the type system and generics, the collections and streams libraries, the JVM's memory model and garbage collector, and concurrency**. Parts II, III and V together make up more than half of the course.

| Part | Modules | Level | Hours | Share |
|---|---|---|---|---|
| I · Foundations | 01–05 | Beginner | 40 h | 15% |
| II · Object-Oriented and Typed Design ★ | 06–09 | Intermediate | 38 h | 15% |
| III · The Standard Library ★ | 10–15 | Intermediate | 52 h | 20% |
| IV · Building Real Programs | 16–19 | Advanced | 40 h | 15% |
| V · The JVM, Performance and Concurrency ★ | 20–24 | Expert | 52 h | 20% |
| VI · Professional Java | 25–29 | Expert | 38 h | 15% |

**Choose a pace**

| Pace | Daily time | Finishes in | Suggested rhythm |
|---|---|---|---|
| Steady | 1 h/day | about 9 months | one section a day, the module project at the weekend |
| Focused | 2 h/day | about 18 weeks | one module per 4–5 days |
| Intensive | 5 h/day | about 7 weeks | one module per 2 days, project included |

**The method that works**

1. **Predict, then run.** Before pressing ▶ Run, write down what you expect the program to print. Wrong predictions are where learning happens.
2. **Break things on purpose.** Remove a `null` check, share a mutable object, race two threads on a counter, and read the exception and its stack trace. Reading stack traces fluently is a core skill.
3. **Step through every 🧠 memory diagram** until references, objects on the heap, and unreachable garbage are second nature. Draw your own for the exercises.
4. **Solve every auto-graded exercise** (one per concept): press ▶ Run tests until all pass, then read the line-by-line walkthrough even if you passed.
5. **Quizzes are not optional.** Retry until you are correct *and* can explain why each wrong option is wrong.
6. **Build each module project yourself first.** Open the solution only to compare, then type it in and run it.
7. **Install a JDK too.** Download JDK 25 (Temurin, Oracle or your system's OpenJDK) and run `java Main.java` for single files; use an IDE (IntelliJ IDEA, VS Code with the Java extension, or Eclipse) for multi-file projects from Module 15 on.
8. **Spaced repetition:** once a week, do 20 questions in the [Practice Arena](arena.html), drawn from your review deck.

**Prerequisites:** none for Part I. Some comfort with another programming language helps but isn't required. Parts IV–VI assume Parts I–III.

**About the code in this course.** Every runnable example is one file. Because all classes share that file, top-level classes are written without `public` (the online runner removes the keyword if you add it). Examples target **Java 21 and later**; features that need Java 22–25 are marked, and everything runs on the JDK 25 used by the in-browser compiler.
