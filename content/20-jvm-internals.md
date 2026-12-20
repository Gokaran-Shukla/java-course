---
title: Inside the JVM
part: Part V · The JVM, Performance and Concurrency
focus: ★★★ Core
time: 10 h
summary: The JVM as an abstract stack machine; the class-file format (magic number, versions, constant pool, fields, methods, attributes) read byte by byte; bytecode instructions for loads, stores, arithmetic, branches, objects, arrays and calls; the five invoke instructions and invokedynamic; how javac compiles loops, string concatenation, switch, lambdas and try/finally; class loading, linking, verification and initialisation; the runtime data areas (heap, metaspace, stacks, code cache); interpretation and tiered JIT compilation (C1, C2), profiling, inlining, escape analysis, intrinsics, on-stack replacement and deoptimisation; observing the JVM with javap, jcmd, JFR and -XX flags. Project: a class-file parser that disassembles its own methods, like a small javap.
---

Module 1 drew the path from `Main.java` to a running program in one picture. This module opens each box. The JVM is defined by a precise specification: a **stack machine** that executes **bytecode** stored in **class files**, with strict rules about loading, verifying and initialising classes. A real JVM (HotSpot, the one in OpenJDK) then works hard to run that bytecode as fast as native code, profiling the running program and compiling hot methods with aggressive, speculative optimisations. Knowing what happens underneath explains performance behaviour you'd otherwise find mysterious, and lets you read the tools that show it.

## 20.1 The JVM is a stack machine

Each method invocation gets a **frame** containing an array of **local variables** (parameters first; slot 0 is `this` for instance methods) and an **operand stack**. Instructions push values onto the operand stack, pop their operands from it and push results. There are no registers.

```java norun
static int sumTo(int n) {
    int s = 0;
    for (int i = 1; i <= n; i++) {
        s += i;
    }
    return s;
}
```

`javap -c` shows the bytecode `javac` produced:

```jbc
static int sumTo(int);        // locals: 0 = n, 1 = s, 2 = i
   0: iconst_0                // push 0
   1: istore_1                // s = pop()
   2: iconst_1                // push 1
   3: istore_2                // i = pop()
   4: iload_2                 // push i
   5: iload_0                 // push n
   6: if_icmpgt     19        // pop two; if i > n jump to 19
   9: iload_1                 // push s
  10: iload_2                 // push i
  11: iadd                    // pop two, push s + i
  12: istore_1                // s = pop()
  13: iinc          2, 1      // i += 1 (in place, no stack)
  16: goto          4
  19: iload_1                 // push s
  20: ireturn                 // return pop()
```

:::mem The operand stack while executing s += i (with s = 3, i = 3)
```java
static int sumTo(int n) {
    int s = 0;
    for (int i = 1; i <= n; i++) {
        s += i;
    }
    return s;
}
```
@ 4 | before offset 9: locals hold n = 5, s = 3, i = 3; the operand stack is empty
stack sumTo
  n : local 0 = 5
  s : local 1 = 3
  i : local 2 = 3
  stack : operands = (empty)
@ 4 | 9: iload_1 pushes a copy of s
stack sumTo
  n : local 0 = 5
  s : local 1 = 3
  i : local 2 = 3
  stack : operands = 3 *
@ 4 | 10: iload_2 pushes a copy of i
stack sumTo
  n : local 0 = 5
  s : local 1 = 3
  i : local 2 = 3
  stack : operands = 3 | 3 *
@ 4 | 11: iadd pops both and pushes the sum
stack sumTo
  n : local 0 = 5
  s : local 1 = 3
  i : local 2 = 3
  stack : operands = 6 *
@ 4 | 12: istore_1 pops the result into s; the stack is empty again
stack sumTo
  n : local 0 = 5
  s : local 1 = 6 *
  i : local 2 = 3
  stack : operands = (empty)
:::

Instruction names encode types: the prefix `i` is `int`, `l` long, `f` float, `d` double, `a` reference (address), `b`/`c`/`s` byte/char/short for arrays. `long` and `double` take **two** local-variable slots and two stack slots. A class file records for each method the maximum stack depth and number of locals, so the JVM can allocate frames of exactly the right size.

:::quiz single
After `iconst_2`, `iconst_3`, `iconst_4`, `imul`, `iadd`, what is on top of the operand stack?
- [ ] 20
- [x] 14
- [ ] 24
- [ ] 9
> The stack holds 2, 3, 4; `imul` replaces 3 and 4 with 12; `iadd` replaces 2 and 12 with 14. This is `2 + 3 * 4` in postfix order.
:::

## 20.2 The class-file format

Every `.class` file has the same layout (JVM Specification, chapter 4), all numbers big-endian:

| Item | Size | Meaning |
|---|---|---|
| magic | 4 bytes | `CA FE BA BE` |
| minor, major version | 2 + 2 | major 65 = Java 21, 69 = Java 25; a JVM refuses classes newer than itself (`UnsupportedClassVersionError`) |
| constant pool | count + entries | every literal and symbolic name: strings, numbers, class names, method names and type descriptors |
| access flags, this class, super class | 2 + 2 + 2 | `public`, `final`, `interface`… and indices into the constant pool |
| interfaces | count + indices | implemented interfaces |
| fields | count + entries | name, descriptor, flags, attributes |
| methods | count + entries | name, descriptor, flags, and a `Code` attribute holding the bytecode |
| attributes | count + entries | source file name, inner classes, record components, permitted subclasses… |

**Descriptors** encode types compactly: `I` int, `J` long, `D` double, `Z` boolean, `V` void, `Ljava/lang/String;` a class, `[I` an `int[]`. The method `String greet(String, int[])` has descriptor `(Ljava/lang/String;[I)Ljava/lang/String;`.

A running program can read its own class file, because the class loader finds it as a resource:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;

class Main {
    public static void main(String[] args) throws IOException {
        try (InputStream raw = Main.class.getResourceAsStream("Main.class");
             DataInputStream in = new DataInputStream(raw)) {
            System.out.printf("magic:   %08X%n", in.readInt());
            int minor = in.readUnsignedShort(), major = in.readUnsignedShort();
            System.out.printf("version: %d.%d (Java %d)%n", major, minor, major - 44);
            System.out.println("constant pool entries: " + (in.readUnsignedShort() - 1));
        }
        System.out.println("running on Java " + Runtime.version().feature() + ", class file version supported up to "
                + (Runtime.version().feature() + 44));
    }
}
```

The module project parses the whole file.

:::quiz multi
Which statements about class files are true?
- [x] They start with the bytes `CA FE BA BE`
- [x] The constant pool holds the names of classes and methods that the bytecode refers to
- [ ] They contain machine code for the processor they were compiled on
- [x] A JVM rejects class files with a major version higher than it supports
- [ ] Each method's bytecode is stored in a separate file
> Bytecode refers to other classes and methods *symbolically*, by name, through constant-pool indices; the names are resolved to real addresses when the class is linked.
:::

## 20.3 Objects, calls and the five invoke instructions

```jbc
// Point p = new Point(1, 2);
   0: new           #7          // class Point          (allocate, uninitialised)
   3: dup                       // keep one reference for the constructor call, one for the store
   4: iconst_1
   5: iconst_2
   6: invokespecial #9          // Method Point."<init>":(II)V
   9: astore_1

// int len = p.name().length();
  10: aload_1
  11: invokevirtual #13         // Method Point.name:()Ljava/lang/String;
  14: invokevirtual #17         // Method java/lang/String.length:()I
  17: istore_2
```

| Instruction | Used for | Dispatch |
|---|---|---|
| `invokestatic` | static methods | none: target known at link time |
| `invokespecial` | constructors (`<init>`), `private` methods, `super.m()` | none |
| `invokevirtual` | ordinary instance methods of classes | by the receiver's class (vtable, Module 6) |
| `invokeinterface` | methods called through an interface type | by the receiver's class (itable search) |
| `invokedynamic` | lambdas, string concatenation, records' `toString`/`equals`/`hashCode`, pattern `switch` | a **bootstrap method** decides, once, what to link the call site to |

`invokedynamic` (Java 7) lets the *library* decide how a call site behaves the first time it runs. `javac` uses it so that strategies can improve without recompiling: string concatenation (`"Hello, " + name`) compiles to one `invokedynamic` to `StringConcatFactory`, which generates an optimal concatenation for those argument types; lambdas bootstrap through `LambdaMetafactory` (Module 11).

```jbc
// String greet(String name) { return "Hello, " + name; }
   0: aload_1
   1: invokedynamic #7,  0     // InvokeDynamic #0:makeConcatWithConstants:(Ljava/lang/String;)Ljava/lang/String;
   6: areturn
```

**How `javac` compiles some constructs:**

- **`switch` on `int`**: `tableswitch` (a jump table, O(1)) for dense case values, `lookupswitch` (a sorted table searched by binary search) for sparse ones. On `String`: a switch on `hashCode()`, then `equals` checks.
- **`try`/`finally`**: the `finally` code is **duplicated** on every exit path; an *exception table* maps bytecode ranges to handlers.
- **Enhanced `for`** over an array: an index loop; over an `Iterable`: `iterator()`, `hasNext()`, `next()` calls.
- **Generics**: erased; `checkcast` instructions are inserted where values come out (Module 9).
- **Nested classes and records**: separate class files (`Outer$Inner.class`), with "nestmate" attributes for private access.

:::quiz single
Which instruction does `javac` emit for `list.size()` where `list` is declared as `List<String>`?
- [ ] `invokevirtual`
- [x] `invokeinterface`
- [ ] `invokestatic`
- [ ] `invokedynamic`
> The static type of the receiver is the interface `List`, so the call is an interface call even if the object is an `ArrayList`.
:::

:::exercise A tiny bytecode interpreter
Write a static method `run(int[] code, int[] args)` in class `MiniVm` that interprets a small subset of JVM-like bytecode operating on an `int` operand stack and an `int[] locals` of size 8 (pre-filled with `args`). Opcodes (each followed by its operands in the array):

| opcode | name | operands | effect |
|---|---|---|---|
| 1 | `ICONST` | value | push value |
| 2 | `ILOAD` | index | push locals[index] |
| 3 | `ISTORE` | index | locals[index] = pop |
| 4 | `IADD` | | push pop + pop |
| 5 | `IMUL` | | push pop × pop |
| 6 | `ISUB` | | b = pop, a = pop, push a − b |
| 7 | `IF_ICMPGT` | target | b = pop, a = pop, jump to target if a > b |
| 8 | `GOTO` | target | jump |
| 9 | `IINC` | index, delta | locals[index] += delta |
| 10 | `IRETURN` | | return pop |

Throw `IllegalStateException` on an unknown opcode or if more than 1 000 000 instructions execute.

```java starter
class MiniVm {
    static int run(int[] code, int[] args) {
        return 0;
    }
}
```

```java solution
class MiniVm {
    static int run(int[] code, int[] args) {
        int[] locals = new int[8];
        System.arraycopy(args, 0, locals, 0, args.length);
        int[] stack = new int[64];
        int sp = 0, pc = 0;
        for (long steps = 0; ; steps++) {
            if (steps > 1_000_000) {
                throw new IllegalStateException("too many steps");
            }
            int op = code[pc++];
            switch (op) {
                case 1 -> stack[sp++] = code[pc++];
                case 2 -> stack[sp++] = locals[code[pc++]];
                case 3 -> locals[code[pc++]] = stack[--sp];
                case 4 -> { int b = stack[--sp], a = stack[--sp]; stack[sp++] = a + b; }
                case 5 -> { int b = stack[--sp], a = stack[--sp]; stack[sp++] = a * b; }
                case 6 -> { int b = stack[--sp], a = stack[--sp]; stack[sp++] = a - b; }
                case 7 -> {
                    int target = code[pc++];
                    int b = stack[--sp], a = stack[--sp];
                    if (a > b) {
                        pc = target;
                    }
                }
                case 8 -> pc = code[pc];
                case 9 -> {
                    int idx = code[pc++];
                    locals[idx] += code[pc++];
                }
                case 10 -> {
                    return stack[--sp];
                }
                default -> throw new IllegalStateException("bad opcode " + op + " at " + (pc - 1));
            }
        }
    }
}
```

```java tests
class Main {
    // sumTo(n): the bytecode of section 20.1, with offsets recomputed for this encoding
    static final int[] SUM_TO = {
        1, 0,        // 0: ICONST 0
        3, 1,        // 2: ISTORE 1      s = 0
        1, 1,        // 4: ICONST 1
        3, 2,        // 6: ISTORE 2      i = 1
        2, 2,        // 8: ILOAD 2
        2, 0,        // 10: ILOAD 0
        7, 26,       // 12: IF_ICMPGT 26 if i > n exit
        2, 1,        // 14: ILOAD 1
        2, 2,        // 16: ILOAD 2
        4,           // 18: IADD
        3, 1,        // 19: ISTORE 1     s += i
        9, 2, 1,     // 21: IINC 2 1     i++
        8, 8,        // 24: GOTO 8
        2, 1,        // 26: ILOAD 1
        10           // 28: IRETURN
    };

    public static void main(String[] args) {
        Check.eq("2 + 3 * 4", () -> MiniVm.run(new int[] {1, 2, 1, 3, 1, 4, 5, 4, 10}, new int[0]), 14);
        Check.eq("a - b with args", () -> MiniVm.run(new int[] {2, 0, 2, 1, 6, 10}, new int[] {10, 3}), 7);
        Check.eq("sumTo(10)", () -> MiniVm.run(SUM_TO, new int[] {10}), 55);
        Check.eq("sumTo(1000)", () -> MiniVm.run(SUM_TO, new int[] {1000}), 500500);
        Check.eq("sumTo(0)", () -> MiniVm.run(SUM_TO, new int[] {0}), 0);
        Check.throwsEx("bad opcode", IllegalStateException.class, () -> MiniVm.run(new int[] {99}, new int[0]));
        Check.throwsEx("infinite loop", IllegalStateException.class, () -> MiniVm.run(new int[] {8, 0}, new int[0]));
        Check.done();
    }
}
```

**Line by line.** The interpreter is a **fetch-decode-execute loop**: read the opcode at `pc`, advance `pc`, and switch on it, reading operands from the code array as needed. The operand stack is an `int[]` with a stack pointer `sp` (`stack[sp++] = x` pushes, `stack[--sp]` pops). For non-commutative operations, the order matters: the right operand is on top, so it is popped first. Branches simply assign `pc`. HotSpot's real interpreter is a "template interpreter": for each opcode it has a small block of generated machine code, but the structure is the same. Module 27 builds a bytecode compiler and VM for a whole language on this idea.
:::

## 20.4 Class loading, linking and initialisation

Before its code can run, a class goes through these phases:

1. **Loading**: a class loader finds the bytes (from a JAR, a module image, the network, or generated in memory) and defines a `Class` object.
2. **Linking**:
   - **verification** checks the bytecode is type-safe and well formed (stack depths match, no jumps into the middle of instructions, every value used with the right type), using the *StackMapTable* attribute that `javac` emits;
   - **preparation** allocates static fields with default values;
   - **resolution** replaces symbolic references (names in the constant pool) with direct ones, lazily, the first time each is used.
3. **Initialisation**: runs static initialisers (`<clinit>`) exactly once, on first **active use**: creating an instance, calling a static method, or reading a non-constant static field. It's thread-safe: other threads wait until it finishes.

```java
class Config {
    static final String NAME = "app";                // compile-time constant: inlined, doesn't trigger init
    static final long STARTED = System.nanoTime();   // not a constant: reading it triggers init
    static {
        System.out.println("  Config initialised");
    }
}

class Lazy {
    static {
        System.out.println("  Lazy initialised");
    }

    static void hello() {
        System.out.println("  Lazy.hello()");
    }
}

class Holder {
    private Holder() {}

    static final class Instance {                     // initialisation-on-demand holder idiom
        static final Holder INSTANCE = new Holder();
        static {
            System.out.println("  Holder.Instance initialised");
        }
    }
}

class Main {
    public static void main(String[] args) {
        System.out.println("1. reading Config.NAME: " + Config.NAME);
        System.out.println("2. declaring a Lazy[] array:");
        Lazy[] arr = new Lazy[3];
        System.out.println("   (no init: " + arr.length + " null slots)");
        System.out.println("3. calling Lazy.hello():");
        Lazy.hello();
        System.out.println("4. reading Config.STARTED:");
        long t = Config.STARTED;
        System.out.println("   " + (t != 0));
        System.out.println("5. first use of the holder:");
        Holder h = Holder.Instance.INSTANCE;
        System.out.println("   " + (h == Holder.Instance.INSTANCE));
    }
}
```

The **holder idiom** gives lazy, thread-safe singletons without locks: the nested class is initialised only when first used, and the JVM guarantees initialisation happens once.

:::quiz multi
Which of these trigger initialisation of class `C` (its static initialiser runs)?
- [x] `new C()`
- [x] Calling `C.staticMethod()`
- [ ] Reading `C.MAX`, declared `static final int MAX = 10;`
- [ ] Creating an array `new C[5]`
- [x] Reading `C.start`, declared `static final long start = System.nanoTime();`
> Compile-time constants are copied into the using class at compile time, so the field access never happens at run time.
:::

## 20.5 Runtime data areas

| Area | Holds | Per | Sized by | Error when exhausted |
|---|---|---|---|---|
| **heap** | all objects and arrays | JVM | `-Xmx`, `-Xms` | `OutOfMemoryError: Java heap space` |
| **metaspace** | class metadata, method bytecode, constant pools | JVM | `-XX:MaxMetaspaceSize` (unbounded by default) | `OutOfMemoryError: Metaspace` |
| **code cache** | JIT-compiled machine code | JVM | `-XX:ReservedCodeCacheSize` | JIT stops compiling (warning) |
| **thread stacks** | frames: locals, operand stacks, return addresses | thread | `-Xss` | `StackOverflowError` |
| direct memory | `ByteBuffer.allocateDirect`, off-heap data (Module 28) | JVM | `-XX:MaxDirectMemorySize` | `OutOfMemoryError: Direct buffer memory` |

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

class Main {
    public static void main(String[] args) {
        Runtime rt = Runtime.getRuntime();
        System.out.printf("processors %d, max heap %d MB, current heap %d MB, free %d MB%n",
                rt.availableProcessors(), rt.maxMemory() >> 20, rt.totalMemory() >> 20, rt.freeMemory() >> 20);
        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            System.out.printf("  %-36s %-15s used %6d KB%n", pool.getName(), pool.getType(), pool.getUsage().getUsed() >> 10);
        }
        System.out.println("JVM: " + System.getProperty("java.vm.name") + " " + System.getProperty("java.vm.version"));
        System.out.println("GC:  " + ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName()).toList());
    }
}
```

The output lists the heap's generations (Module 21), metaspace, compressed class space, and the code cache segments for profiled and non-profiled code.

## 20.6 The JIT compiler

HotSpot starts every method in the **interpreter** and counts invocations and loop iterations. **Tiered compilation** then moves hot code through levels:

1. **Interpreter** (tier 0): starts immediately, gathers profiles: which branches are taken, which classes appear at each call site.
2. **C1** (tier 3, then 1): a fast compiler producing decent code quickly, with profiling instrumentation.
3. **C2** (tier 4): a slow, optimising compiler that uses the profiles to generate highly optimised machine code.

C2's main optimisations:

- **Inlining**: copying a called method's body into the caller, removing call overhead and enabling every other optimisation. Small methods (getters, `Math.max`) are almost free. Virtual calls are inlined when the profile shows one or two receiver classes (**monomorphic** or **bimorphic** call sites), guarded by a cheap class check.
- **Escape analysis**: if an object never escapes a method (isn't stored or returned), its allocation can be eliminated and its fields kept in registers (*scalar replacement*).
- **Loop optimisations**: hoisting invariant code, removing bounds checks that can't fail, unrolling, and **auto-vectorisation** (SIMD instructions).
- **Intrinsics**: hand-written machine code for important methods (`System.arraycopy`, `Math.sqrt`, `String.equals`, `Integer.bitCount`, CRC32, AES).
- **Speculation and deoptimisation**: C2 assumes what the profile showed (this branch is never taken, this call site only sees `ArrayList`). If the assumption breaks, the compiled code is thrown away and execution falls back to the interpreter (**deoptimisation**), to be recompiled later with better information.
- **On-stack replacement (OSR)**: a long-running loop in a method called only once can switch from interpreted to compiled code in the middle of the loop.

```java
class Main {
    interface Shape { double area(); }
    record Sq(double s) implements Shape { public double area() { return s * s; } }
    record Circ(double r) implements Shape { public double area() { return Math.PI * r * r; } }
    record Tri(double b, double h) implements Shape { public double area() { return 0.5 * b * h; } }

    static double total(Shape[] shapes) {
        double sum = 0;
        for (Shape s : shapes) sum += s.area();       // a virtual call site
        return sum;
    }

    static long timeIt(Shape[] shapes, int reps) {
        long t0 = System.nanoTime();
        double x = 0;
        for (int i = 0; i < reps; i++) x += total(shapes);
        if (x == 42) System.out.println();           // keep x alive
        return (System.nanoTime() - t0) / reps;
    }

    public static void main(String[] args) {
        int n = 10_000;
        Shape[] mono = new Shape[n], poly = new Shape[n];
        for (int i = 0; i < n; i++) {
            mono[i] = new Sq(i);
            poly[i] = switch (i % 3) { case 0 -> new Sq(i); case 1 -> new Circ(i); default -> new Tri(i, i); };
        }
        for (int round = 1; round <= 5; round++) {
            System.out.printf("round %d: %,9d ns per pass over 10 000 shapes%n", round, timeIt(mono, 200));
        }
        timeIt(poly, 200);                                // let the JIT recompile for the new receiver mix
        System.out.printf("three receiver classes (megamorphic), after warm-up: %,d ns per pass%n", timeIt(poly, 200));
    }
}
```

The first round is slower because it includes interpretation and compilation (**warm-up**); later rounds run compiled code. A call site that has seen three or more receiver classes is **megamorphic**: C2 can no longer inline it and falls back to a real virtual call, so it can be noticeably slower than the single-class case. (Results vary between machines and runs; Module 22 explains how to measure properly with JMH.)

**Observing the JIT:**

```bash
java -XX:+PrintCompilation Main            # one line per compiled method: tier, size, OSR (%), deopt ("made not entrant")
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining Main
java -Xlog:class+load=info Main            # every class as it loads
java -XX:StartFlightRecording=duration=30s,filename=run.jfr Main   # JDK Flight Recorder; open in JDK Mission Control
jcmd <pid> Compiler.codecache              # inspect a running JVM
jcmd <pid> Thread.print                    # thread dump
```

:::quiz multi
Which statements about HotSpot's JIT are true?
- [x] Methods start in the interpreter and are compiled when they become hot
- [x] C2 uses profiles gathered while the program ran to optimise speculatively
- [x] If a speculation turns out wrong, compiled code is discarded and execution continues in the interpreter
- [ ] Every method is compiled with C2 before `main` starts
- [x] Escape analysis can remove allocations of objects that never leave a method
> Ahead-of-time compilation of everything is what GraalVM Native Image does, trading peak performance and dynamic features for fast start-up.
:::

:::exercise Reading descriptors
Write in class `Desc`:

- `static String fieldType(String descriptor)`: convert a field descriptor to Java syntax: `I` → `int`, `J` → `long`, `Z` → `boolean`, `B`, `C`, `S`, `F`, `D` likewise, `V` → `void`, `Ljava/lang/String;` → `java.lang.String`, and arrays such as `[[I` → `int[][]`;
- `static String methodSignature(String name, String descriptor)`: e.g. `("greet", "(Ljava/lang/String;[I)Ljava/lang/String;")` → `"java.lang.String greet(java.lang.String, int[])"`.

```java starter
class Desc {
    static String fieldType(String descriptor) {
        return descriptor;
    }

    static String methodSignature(String name, String descriptor) {
        return name;
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;

class Desc {
    static String fieldType(String d) {
        return parse(d, new int[] {0});
    }

    private static String parse(String d, int[] pos) {
        int dims = 0;
        while (d.charAt(pos[0]) == '[') {
            dims++;
            pos[0]++;
        }
        char c = d.charAt(pos[0]++);
        String base = switch (c) {
            case 'B' -> "byte";
            case 'C' -> "char";
            case 'D' -> "double";
            case 'F' -> "float";
            case 'I' -> "int";
            case 'J' -> "long";
            case 'S' -> "short";
            case 'Z' -> "boolean";
            case 'V' -> "void";
            case 'L' -> {
                int end = d.indexOf(';', pos[0]);
                String cls = d.substring(pos[0], end).replace('/', '.');
                pos[0] = end + 1;
                yield cls;
            }
            default -> throw new IllegalArgumentException("bad descriptor " + d);
        };
        return base + "[]".repeat(dims);
    }

    static String methodSignature(String name, String descriptor) {
        int[] pos = {1};
        List<String> params = new ArrayList<>();
        while (descriptor.charAt(pos[0]) != ')') {
            params.add(parse(descriptor, pos));
        }
        pos[0]++;
        String ret = parse(descriptor, pos);
        return ret + " " + name + "(" + String.join(", ", params) + ")";
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("I", () -> Desc.fieldType("I"), "int");
        Check.eq("String", () -> Desc.fieldType("Ljava/lang/String;"), "java.lang.String");
        Check.eq("int[][]", () -> Desc.fieldType("[[I"), "int[][]");
        Check.eq("Object[]", () -> Desc.fieldType("[Ljava/lang/Object;"), "java.lang.Object[]");
        Check.eq("greet", () -> Desc.methodSignature("greet", "(Ljava/lang/String;[I)Ljava/lang/String;"), "java.lang.String greet(java.lang.String, int[])");
        Check.eq("main", () -> Desc.methodSignature("main", "([Ljava/lang/String;)V"), "void main(java.lang.String[])");
        Check.eq("no params", () -> Desc.methodSignature("size", "()I"), "int size()");
        Check.eq("long and double", () -> Desc.methodSignature("f", "(JDZ)J"), "long f(long, double, boolean)");
        Check.done();
    }
}
```

**Line by line.** A descriptor is a tiny language with a recursive structure, so the solution is a small recursive-descent parser (as in Module 27) that shares a position with its caller through a one-element array. Leading `[` characters count array dimensions; a single letter names a primitive; `L…;` names a class with `/` as package separator. A method descriptor is a parenthesised list of parameter descriptors followed by the return descriptor, so `methodSignature` parses parameters until `)`, then one more type for the result. These are exactly the strings stored in the constant pool and printed by `javap`.
:::

## Challenge questions

**1.** Why does Java compile to bytecode for a stack machine rather than to a register machine like real CPUs?

:::answer Answer
Stack bytecode is compact (most instructions are one byte, with no register operands), independent of how many registers a CPU has, easy for a compiler to generate (expressions map directly to postfix order) and easy to verify (the verifier tracks the types of stack slots and locals). The stack is only a description: the JIT maps stack slots and locals to real registers with proper register allocation, so the stack never exists at run time in compiled code. (Android's Dalvik/ART chose a register-based bytecode instead, trading size for fewer instructions in an interpreter.)
:::

**2.** A benchmark shows the first million calls of a method taking 10× longer per call than the next million. Explain.

:::answer Answer
Warm-up. Early calls run in the interpreter and then in C1-compiled code with profiling overhead; the JVM is also busy compiling. Once the method is hot and C2 has compiled it with profile-guided optimisations (inlining, bounds-check elimination, escape analysis), each call is much faster. Class loading and initialisation also happen on first use. That's why micro-benchmarks must warm up before measuring, and why harnesses like JMH run warm-up iterations (Module 22).
:::

**3.** What does "deoptimisation" mean, and give two situations that cause it.

:::answer Answer
Compiled code that was built on an assumption that no longer holds is discarded ("made not entrant"), and the affected frames continue in the interpreter; the method may be recompiled later. Causes: (1) a branch that the profile said was never taken is taken (an uncommon trap), such as the first exception or the first `null` at a site; (2) a call site that only ever saw one class receives an object of another class, invalidating an inlined virtual call; (3) class loading invalidates a "class hierarchy analysis" assumption that a method had no overrides.
:::

## Module project: a class-file parser

**Goal.** Write `ClassParser`, a small version of `javap`: read the bytes of a compiled class (here, the classes of the program itself), and print:

- the version, access flags, this class, superclass and interfaces;
- the **constant pool**, with each entry decoded (UTF-8 strings, integers, class and method references);
- each **field** and **method** with its access flags, name and readable signature;
- for each method, the **disassembled bytecode** of a subset of common opcodes, with operands resolved through the constant pool, and the max stack and locals.

:::answer Full solution with line-by-line explanation
```java
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

final class ClassParser {
    private final DataInputStream in;
    private Object[] pool;                    // decoded constants, 1-based
    private int[] tags;
    private final StringBuilder out = new StringBuilder();

    ClassParser(byte[] bytes) {
        in = new DataInputStream(new ByteArrayInputStream(bytes));
    }

    private static final Map<Integer, String> OPS = Map.ofEntries(
            Map.entry(0x00, "nop"), Map.entry(0x01, "aconst_null"), Map.entry(0x02, "iconst_m1"), Map.entry(0x03, "iconst_0"),
            Map.entry(0x04, "iconst_1"), Map.entry(0x05, "iconst_2"), Map.entry(0x06, "iconst_3"), Map.entry(0x07, "iconst_4"),
            Map.entry(0x08, "iconst_5"), Map.entry(0x10, "bipush"), Map.entry(0x11, "sipush"), Map.entry(0x12, "ldc"),
            Map.entry(0x1a, "iload_0"), Map.entry(0x1b, "iload_1"), Map.entry(0x1c, "iload_2"), Map.entry(0x1d, "iload_3"),
            Map.entry(0x2a, "aload_0"), Map.entry(0x2b, "aload_1"), Map.entry(0x2c, "aload_2"), Map.entry(0x2d, "aload_3"),
            Map.entry(0x15, "iload"), Map.entry(0x19, "aload"), Map.entry(0x36, "istore"), Map.entry(0x3a, "astore"),
            Map.entry(0x3b, "istore_0"), Map.entry(0x3c, "istore_1"), Map.entry(0x3d, "istore_2"), Map.entry(0x3e, "istore_3"),
            Map.entry(0x4b, "astore_0"), Map.entry(0x4c, "astore_1"), Map.entry(0x4d, "astore_2"), Map.entry(0x4e, "astore_3"),
            Map.entry(0x59, "dup"), Map.entry(0x57, "pop"), Map.entry(0x60, "iadd"), Map.entry(0x64, "isub"), Map.entry(0x68, "imul"),
            Map.entry(0x6c, "idiv"), Map.entry(0x70, "irem"), Map.entry(0x84, "iinc"), Map.entry(0x99, "ifeq"), Map.entry(0x9a, "ifne"),
            Map.entry(0x9f, "if_icmpeq"), Map.entry(0xa0, "if_icmpne"), Map.entry(0xa1, "if_icmplt"), Map.entry(0xa2, "if_icmpge"),
            Map.entry(0xa3, "if_icmpgt"), Map.entry(0xa4, "if_icmple"), Map.entry(0xa7, "goto"), Map.entry(0xac, "ireturn"),
            Map.entry(0xb0, "areturn"), Map.entry(0xb1, "return"), Map.entry(0xb2, "getstatic"), Map.entry(0xb3, "putstatic"),
            Map.entry(0xb4, "getfield"), Map.entry(0xb5, "putfield"), Map.entry(0xb6, "invokevirtual"), Map.entry(0xb7, "invokespecial"),
            Map.entry(0xb8, "invokestatic"), Map.entry(0xb9, "invokeinterface"), Map.entry(0xba, "invokedynamic"), Map.entry(0xbb, "new"),
            Map.entry(0xbc, "newarray"), Map.entry(0xbd, "anewarray"), Map.entry(0xbe, "arraylength"), Map.entry(0xc0, "checkcast"),
            Map.entry(0x2e, "iaload"), Map.entry(0x4f, "iastore"), Map.entry(0xc6, "ifnull"), Map.entry(0xc7, "ifnonnull"),
            Map.entry(0x9b, "iflt"), Map.entry(0x9c, "ifge"), Map.entry(0x9d, "ifgt"), Map.entry(0x9e, "ifle"), Map.entry(0xbf, "athrow"));

    String parse() throws IOException {
        int magic = in.readInt();
        int minor = in.readUnsignedShort(), major = in.readUnsignedShort();
        readPool();
        int flags = in.readUnsignedShort();
        String self = className(in.readUnsignedShort()), sup = className(in.readUnsignedShort());
        List<String> ifaces = new ArrayList<>();
        for (int i = in.readUnsignedShort(); i > 0; i--) ifaces.add(className(in.readUnsignedShort()));
        line("magic %08X, version %d.%d (Java %d)", magic, major, minor, major - 44);
        line("%sclass %s extends %s%s", flags(flags), self, sup, ifaces.isEmpty() ? "" : " implements " + String.join(", ", ifaces));
        line("constant pool: %d entries (first 12 shown)", pool.length - 1);
        for (int i = 1, shown = 0; i < pool.length && shown < 12; i++) {
            if (pool[i] != null) {
                line("  #%-3d %-10s %s", i, tagName(tags[i]), describe(i));
                shown++;
            }
        }
        for (int f = in.readUnsignedShort(); f > 0; f--) {
            int acc = in.readUnsignedShort();
            String name = utf(in.readUnsignedShort()), desc = utf(in.readUnsignedShort());
            line("field  %s%s %s", flags(acc), Desc.type(desc), name);
            skipAttributes();
        }
        for (int m = in.readUnsignedShort(); m > 0; m--) {
            int acc = in.readUnsignedShort();
            String name = utf(in.readUnsignedShort()), desc = utf(in.readUnsignedShort());
            line("method %s%s", flags(acc), Desc.method(name, desc));
            for (int a = in.readUnsignedShort(); a > 0; a--) {
                String attr = utf(in.readUnsignedShort());
                int len = in.readInt();
                if (attr.equals("Code")) {
                    int maxStack = in.readUnsignedShort(), maxLocals = in.readUnsignedShort();
                    byte[] code = new byte[in.readInt()];
                    in.readFully(code);
                    line("       max stack %d, locals %d, %d bytes of bytecode", maxStack, maxLocals, code.length);
                    disassemble(code);
                    in.skipBytes(len - 8 - code.length);
                } else {
                    in.skipBytes(len);
                }
            }
        }
        return out.toString();
    }

    private void readPool() throws IOException {
        int n = in.readUnsignedShort();
        pool = new Object[n];
        tags = new int[n];
        for (int i = 1; i < n; i++) {
            int tag = in.readUnsignedByte();
            tags[i] = tag;
            pool[i] = switch (tag) {
                case 1 -> in.readUTF();                                         // Utf8
                case 3 -> in.readInt();                                         // Integer
                case 4 -> in.readFloat();
                case 5, 6 -> { Object v = tag == 5 ? (Object) in.readLong() : (Object) in.readDouble(); i++; yield v; }  // take two slots
                case 7, 8, 16, 19, 20 -> new int[] {in.readUnsignedShort()};   // Class, String, MethodType, Module, Package
                case 9, 10, 11, 12, 17, 18 -> new int[] {in.readUnsignedShort(), in.readUnsignedShort()};  // refs, NameAndType, (Invoke)Dynamic
                case 15 -> new int[] {in.readUnsignedByte(), in.readUnsignedShort()};   // MethodHandle
                default -> throw new IOException("unknown constant tag " + tag + " at #" + i);
            };
        }
    }

    private String utf(int i) { return (String) pool[i]; }

    private String className(int i) { return i == 0 ? "-" : utf(((int[]) pool[i])[0]).replace('/', '.'); }

    private String describe(int i) {
        Object v = pool[i];
        int[] r = v instanceof int[] a ? a : null;
        return switch (tags[i]) {
            case 1 -> "\"" + v + "\"";
            case 3, 4, 5, 6 -> String.valueOf(v);
            case 7 -> className(i);
            case 8 -> "\"" + utf(r[0]) + "\"";
            case 9, 10, 11 -> className(r[0]) + "." + describe(r[1]);
            case 12 -> utf(r[0]) + ":" + utf(r[1]);
            case 18 -> "bootstrap #" + r[0] + " " + describe(r[1]);
            default -> "…";
        };
    }

    private static String tagName(int t) {
        return switch (t) {
            case 1 -> "Utf8"; case 3 -> "Integer"; case 4 -> "Float"; case 5 -> "Long"; case 6 -> "Double";
            case 7 -> "Class"; case 8 -> "String"; case 9 -> "Fieldref"; case 10 -> "Methodref"; case 11 -> "IfaceRef";
            case 12 -> "NameType"; case 15 -> "MHandle"; case 16 -> "MType"; case 18 -> "InvokeDyn"; default -> "tag" + t;
        };
    }

    private void disassemble(byte[] code) {
        int pc = 0;
        while (pc < code.length) {
            int op = code[pc] & 0xFF;
            String name = OPS.getOrDefault(op, String.format("op_%02x", op));
            String operand = "";
            int len = 1;
            switch (op) {
                case 0x10 -> { operand = String.valueOf(code[pc + 1]); len = 2; }
                case 0x11 -> { operand = String.valueOf((short) u2(code, pc + 1)); len = 3; }
                case 0x12 -> { operand = "#" + (code[pc + 1] & 0xFF) + "  // " + describe(code[pc + 1] & 0xFF); len = 2; }
                case 0x15, 0x19, 0x36, 0x3a, 0xbc -> { operand = String.valueOf(code[pc + 1] & 0xFF); len = 2; }
                case 0x84 -> { operand = (code[pc + 1] & 0xFF) + ", " + code[pc + 2]; len = 3; }
                case 0x99, 0x9a, 0x9b, 0x9c, 0x9d, 0x9e, 0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xa7, 0xc6, 0xc7 -> { operand = String.valueOf(pc + (short) u2(code, pc + 1)); len = 3; }
                case 0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xbb, 0xbd, 0xc0 -> { int i = u2(code, pc + 1); operand = "#" + i + "  // " + describe(i); len = 3; }
                case 0xb9 -> { int i = u2(code, pc + 1); operand = "#" + i + "  // " + describe(i); len = 5; }
                case 0xba -> { int i = u2(code, pc + 1); operand = "#" + i + "  // " + describe(i); len = 5; }
                default -> {
                    if (!OPS.containsKey(op)) {
                        line("         %3d: %s (not decoded; stopping)", pc, name);
                        return;
                    }
                }
            }
            line("         %3d: %-15s %s", pc, name, operand);
            pc += len;
        }
    }

    private static int u2(byte[] b, int i) { return ((b[i] & 0xFF) << 8) | (b[i + 1] & 0xFF); }

    private void skipAttributes() throws IOException {
        for (int a = in.readUnsignedShort(); a > 0; a--) {
            in.readUnsignedShort();
            in.skipBytes(in.readInt());
        }
    }

    private static String flags(int f) {
        StringBuilder sb = new StringBuilder();
        if ((f & 0x0001) != 0) sb.append("public ");
        if ((f & 0x0002) != 0) sb.append("private ");
        if ((f & 0x0008) != 0) sb.append("static ");
        if ((f & 0x0010) != 0) sb.append("final ");
        if ((f & 0x0400) != 0) sb.append("abstract ");
        return sb.toString();
    }

    private void line(String fmt, Object... args) { out.append(String.format(fmt, args)).append('\n'); }
}

final class Desc {
    static String type(String d) { return parse(d, new int[] {0}); }

    static String method(String name, String d) {
        int[] p = {1};
        List<String> ps = new ArrayList<>();
        while (d.charAt(p[0]) != ')') ps.add(parse(d, p));
        p[0]++;
        return parse(d, p) + " " + name + "(" + String.join(", ", ps) + ")";
    }

    private static String parse(String d, int[] p) {
        int dims = 0;
        while (d.charAt(p[0]) == '[') { dims++; p[0]++; }
        char c = d.charAt(p[0]++);
        String base = switch (c) {
            case 'B' -> "byte"; case 'C' -> "char"; case 'D' -> "double"; case 'F' -> "float"; case 'I' -> "int";
            case 'J' -> "long"; case 'S' -> "short"; case 'Z' -> "boolean"; case 'V' -> "void";
            default -> { int e = d.indexOf(';', p[0]); String s = d.substring(p[0], e).replace('/', '.'); p[0] = e + 1; yield s; }
        };
        return base + "[]".repeat(dims);
    }
}

final class Counter {
    private int count;
    static final String LABEL = "clicks";

    int increment(int by) {
        if (by <= 0) {
            throw new IllegalArgumentException("by must be positive");
        }
        count += by;
        return count;
    }

    static int sumTo(int n) {
        int s = 0;
        for (int i = 1; i <= n; i++) {
            s += i;
        }
        return s;
    }

    String describe() {
        return LABEL + ": " + count;
    }
}

class Main {
    public static void main(String[] args) throws IOException {
        try (InputStream in = Main.class.getResourceAsStream("Counter.class")) {
            System.out.print(new ClassParser(in.readAllBytes()).parse());
        }
    }
}
```

**Reading the file.** A `DataInputStream` over the bytes reads big-endian numbers exactly as the specification lays them out. `readUTF` matches the class file's *modified UTF-8* encoding (a 2-byte length followed by the bytes), because Java's own serialisation uses the same format; this is not a coincidence.

**The constant pool** is read into an array of decoded entries, 1-based as in the specification. Each tag has a fixed layout; references (to classes, strings, members) are stored as arrays of indices and decoded on demand by `describe`, which follows the indices recursively until it reaches UTF-8 strings. `Long` and `Double` entries famously occupy **two** slots, so the loop skips one index after them, a quirk the specification itself calls "in retrospect… a poor choice".

**Members.** Fields and methods share a layout: access flags, name index, descriptor index, attributes. The descriptors are turned into Java syntax with the parser from the exercise. Attributes are skipped by length, except a method's `Code` attribute, which holds max stack, max locals, the bytecode and an exception table.

**Disassembly.** The loop decodes one instruction at a time. The table maps opcodes to names; operands are read according to each instruction's format: one-byte indices, two-byte constant-pool indices (resolved and shown as comments, like `javap`), signed branch offsets (converted to absolute targets) and `iinc`'s index-and-constant pair. Unknown opcodes (`tableswitch` has variable length, for instance) stop the method's listing rather than misreading the rest.

**What the output shows.** `sumTo` disassembles to exactly the bytecode in section 20.1; `increment` shows `ifgt` (the compiler inverted `by <= 0` into "skip the throw if `by > 0`"), the `new`/`dup`/`ldc`/`invokespecial`/`athrow` pattern for throwing an exception, and `getfield`/`putfield` for `count += by`; `describe` shows `invokedynamic` string concatenation with the compile-time constant `LABEL` already folded into the recipe.

**Extensions.** Decode `tableswitch` and `lookupswitch`; print the exception table and the line-number table; resolve `invokedynamic` bootstrap methods from the `BootstrapMethods` attribute; compare your output with `javap -c -v`; use the Class-File API (`java.lang.classfile`, final in Java 24) to do the same in a few lines.
:::
