---
title: "Native Code: the Foreign Function & Memory API and JNI"
part: Part VI · Professional Java
focus: ★★☆ Important
time: 7 h
summary: Why Java programs call native code (C libraries, system calls, GPUs, scientific codes); memory outside the Java heap and why it's dangerous; the Foreign Function & Memory API (Java 22+) — arenas and lifetimes, memory segments, value layouts and struct layouts, padding and alignment, byte order, downcalls into C with Linker and FunctionDescriptor, upcalls from C back into Java, strings and pointers; restricted methods and --enable-native-access; jextract; direct ByteBuffers; the classic Java Native Interface, its costs and pitfalls; choosing between them. Project: a native toolkit that calls the C library for strings, time structs, environment variables and qsort with a Java comparator, and works with arrays of structs off the heap.
---

Java runs in a managed world: the JVM checks every array index, the garbage collector moves and frees objects, and you never see an address. But a great deal of valuable code lives **outside** that world: the operating system's C library, BLAS and LAPACK, CUDA, image codecs, database drivers, physics and chemistry codes written in C and Fortran. This module shows how Java calls such code and shares memory with it, first with the modern **Foreign Function & Memory (FFM) API** (final in Java 22), then with the older **Java Native Interface (JNI)** that you'll still meet in existing libraries.

:::warn
**Native code removes Java's safety net.** A wrong size, a pointer used after its memory was freed, or a wrong function signature can corrupt memory or crash the whole JVM with a segmentation fault and no exception to catch. That's why the risky operations are **restricted methods**: they work, but the compiler warns about them and the JVM prints a warning unless you start it with `--enable-native-access=ALL-UNNAMED` (or name your module). In a future release, they'll be blocked without that flag.
:::

:::note
**Running these examples.** The FFM API is final in **Java 22+**, so the examples marked "needs Java 22+" run in the browser (JDK 25) but not on Java 21. Each prints a JVM warning about restricted methods on stderr; that's expected, since the online runner can't pass `--enable-native-access`. Locally: `java --enable-native-access=ALL-UNNAMED Main.java`.
:::

## 28.1 Memory outside the heap

Why would a Java program want memory the garbage collector doesn't manage?

- **Sharing with native code.** C functions take raw addresses. Java objects move during GC, so their addresses aren't stable; data passed to C must live somewhere that doesn't move.
- **Large data sets.** Hundreds of gigabytes of off-heap memory don't make GC pauses longer, because the collector never scans them (caches such as Apache Ignite and databases such as Cassandra rely on this).
- **Memory-mapped files** (Module 14) and **I/O buffers**: the operating system reads and writes directly into off-heap memory, avoiding a copy.
- **Exact layouts**: binary file formats, network protocols and hardware registers have fixed byte layouts that Java objects can't express.

Before Java 22 the options were `ByteBuffer.allocateDirect` (safe but limited to 2 GB and freed only when the GC gets round to it) and `sun.misc.Unsafe` (fast, unchecked, unsupported, and being removed: its memory methods are deprecated for removal since Java 23). FFM replaces both.

The concepts are the same in every case: a block of memory has a **size**, an **address**, a **lifetime**, and a **layout** that says what the bytes mean. A direct `ByteBuffer` shows them with Java 21 alone:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

class Main {
    public static void main(String[] args) {
        ByteBuffer buf = ByteBuffer.allocateDirect(16).order(ByteOrder.nativeOrder());   // off-heap, 16 bytes
        System.out.println("direct: " + buf.isDirect() + ", native byte order: " + ByteOrder.nativeOrder());

        buf.putInt(0, 0x01020304);                 // absolute puts: an int at offset 0
        buf.putDouble(8, Math.PI);                 // a double at offset 8, 8-byte aligned
        StringBuilder bytes = new StringBuilder();
        for (int i = 0; i < 4; i++) bytes.append(String.format("%02x ", buf.get(i)));
        System.out.println("bytes of the int in memory: " + bytes + "(least significant first on little-endian x86 and ARM)");

        ByteBuffer big = ByteBuffer.allocate(4).order(ByteOrder.BIG_ENDIAN);
        big.putInt(0, 0x01020304);
        System.out.printf("same int in network (big-endian) order: %02x %02x %02x %02x%n", big.get(0), big.get(1), big.get(2), big.get(3));
        System.out.println("read back: " + Integer.toHexString(buf.getInt(0)) + ", " + buf.getDouble(8));
        try {
            buf.getLong(12);                       // 8 bytes starting at 12 would run past the end
        } catch (IndexOutOfBoundsException e) {
            System.out.println("bounds checked: " + e.getClass().getSimpleName());
        }
    }
}
```

**Byte order.** A multi-byte number can be stored most-significant byte first (**big-endian**, used by network protocols and Java's own class files and `DataOutputStream`) or least-significant first (**little-endian**, used by x86 and ARM CPUs, and therefore by C structs in memory). When Java exchanges binary data with C, use `ByteOrder.nativeOrder()`; when it reads a file format or protocol, use the order the format specifies.

:::widget endian
:::

## 28.2 Layouts: structs, padding and alignment

C lays out a `struct` by placing fields in declaration order, each at an offset that is a multiple of its **alignment** (usually its size), inserting **padding** where needed. The whole struct's size is rounded up to a multiple of its largest alignment, so that arrays of structs keep every element aligned.

```text
struct Particle {     offset  size
    int    id;          0      4
    /* padding */        4      4    ← double must start at a multiple of 8
    double x;           8      8
    double y;          16      8
    short  flags;      24      2
    /* padding */       26      6    ← round the size up to a multiple of 8
};                     size 32
```

Reordering the fields from largest to smallest (`double x, y; int id; short flags;`) shrinks it to 24 bytes. Getting these offsets wrong is the classic bug in native interop: Java reads `x` from offset 4 and gets garbage. FFM makes the layout explicit and checked.

:::exercise Compute a C struct layout
Write `static long[] layout(String... types)` in class `CLayout` that returns the **offset** of each field followed by the **total size** of a C struct with fields of the given types in order, using the rules above. Sizes and alignments: `char` 1, `short` 2, `int` 4, `float` 4, `long` 8, `double` 8, `pointer` 8. An empty struct has size 0. Throw `IllegalArgumentException` for an unknown type.

```java starter
class CLayout {
    static long[] layout(String... types) {
        return new long[0];
    }
}
```

```java solution
class CLayout {
    static long[] layout(String... types) {
        long[] result = new long[types.length + 1];
        long offset = 0, maxAlign = 1;
        for (int i = 0; i < types.length; i++) {
            long size = sizeOf(types[i]);              // alignment = size for these scalar types
            offset = alignUp(offset, size);
            result[i] = offset;
            offset += size;
            maxAlign = Math.max(maxAlign, size);
        }
        result[types.length] = types.length == 0 ? 0 : alignUp(offset, maxAlign);
        return result;
    }

    static long alignUp(long n, long align) {
        return (n + align - 1) / align * align;
    }

    private static long sizeOf(String type) {
        return switch (type) {
            case "char" -> 1;
            case "short" -> 2;
            case "int", "float" -> 4;
            case "long", "double", "pointer" -> 8;
            default -> throw new IllegalArgumentException("unknown type " + type);
        };
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("Particle", () -> java.util.Arrays.toString(CLayout.layout("int", "double", "double", "short")), "[0, 8, 16, 24, 32]");
        Check.eq("largest first", () -> java.util.Arrays.toString(CLayout.layout("double", "double", "int", "short")), "[0, 8, 16, 20, 24]");
        Check.eq("char int char", () -> java.util.Arrays.toString(CLayout.layout("char", "int", "char")), "[0, 4, 8, 12]");
        Check.eq("char char int", () -> java.util.Arrays.toString(CLayout.layout("char", "char", "int")), "[0, 1, 4, 8]");
        Check.eq("only chars: no padding", () -> java.util.Arrays.toString(CLayout.layout("char", "char", "char")), "[0, 1, 2, 3]");
        Check.eq("short then pointer", () -> java.util.Arrays.toString(CLayout.layout("short", "pointer")), "[0, 8, 16]");
        Check.eq("empty", () -> java.util.Arrays.toString(CLayout.layout()), "[0]");
        Check.throwsEx("unknown type", IllegalArgumentException.class, () -> CLayout.layout("int", "complex"));
        Check.done();
    }
}
```

**Line by line.** Each field's offset is the current offset rounded up to its alignment; `alignUp` uses integer division to round up to a multiple. The struct's size is the end of the last field rounded up to the largest alignment seen, which is the trailing padding that keeps arrays of the struct aligned (`char char int` needs none; `char int char` needs three bytes at the end). This is exactly what `MemoryLayout.structLayout` checks for you: in FFM you write the padding explicitly with `MemoryLayout.paddingLayout(4)`, and a misaligned layout is rejected when it's created.
:::

## 28.3 The FFM API: arenas and memory segments

Three types do most of the work:

- **`Arena`** controls **lifetime**. Memory allocated from an arena is freed, all at once, when the arena is closed. `Arena.ofConfined()` (one thread, closed with try-with-resources) is the usual choice; `Arena.ofShared()` can be used by many threads; `Arena.ofAuto()` is freed by the GC; `Arena.global()` is never freed.
- **`MemorySegment`** is a bounded view of memory, on or off the heap, with a size and a lifetime. Every access is **bounds-checked** and **liveness-checked**: reading after the arena is closed throws `IllegalStateException` instead of reading freed memory.
- **`ValueLayout` / `MemoryLayout`** describe what bytes mean: `JAVA_INT`, `JAVA_DOUBLE`, `ADDRESS`, and composite `structLayout` and `sequenceLayout`.

```java jdk25
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import static java.lang.foreign.ValueLayout.*;

class Main {
    // struct Particle { int id; /* 4 bytes padding */ double x; double y; short flags; /* 6 bytes padding */ };
    static final StructLayout PARTICLE = MemoryLayout.structLayout(
            JAVA_INT.withName("id"),
            MemoryLayout.paddingLayout(4),
            JAVA_DOUBLE.withName("x"),
            JAVA_DOUBLE.withName("y"),
            JAVA_SHORT.withName("flags"),
            MemoryLayout.paddingLayout(6));

    static final long ID = PARTICLE.byteOffset(PathElement.groupElement("id"));
    static final long X = PARTICLE.byteOffset(PathElement.groupElement("x"));
    static final long Y = PARTICLE.byteOffset(PathElement.groupElement("y"));

    public static void main(String[] args) {
        System.out.println(PARTICLE + "  size " + PARTICLE.byteSize() + ", x at " + X + ", y at " + Y);

        MemorySegment saved;
        try (Arena arena = Arena.ofConfined()) {
            int n = 1_000;
            MemorySegment particles = arena.allocate(PARTICLE, n);            // an array of 1000 structs, zeroed
            for (int i = 0; i < n; i++) {
                long base = i * PARTICLE.byteSize();
                particles.set(JAVA_INT, base + ID, i);
                particles.set(JAVA_DOUBLE, base + X, Math.cos(i));
                particles.set(JAVA_DOUBLE, base + Y, Math.sin(i));
            }
            double r2 = 0;
            for (MemorySegment p : particles.elements(PARTICLE).toList()) {   // a slice per struct
                double x = p.get(JAVA_DOUBLE, X), y = p.get(JAVA_DOUBLE, Y);
                r2 += x * x + y * y;
            }
            System.out.printf("%d particles in %d off-heap bytes, mean r^2 = %.6f%n", n, particles.byteSize(), r2 / n);

            try {
                particles.get(JAVA_DOUBLE, particles.byteSize());               // one past the end
            } catch (IndexOutOfBoundsException e) {
                System.out.println("bounds checked: " + e.getClass().getSimpleName());
            }
            saved = particles;
        }                                                                       // all 32,000 bytes freed here
        try {
            saved.get(JAVA_INT, 0);
        } catch (IllegalStateException e) {
            System.out.println("use after free prevented: " + e.getMessage());
        }
    }
}
```

**What makes this safe.** In C, reading `particles` after `free` is undefined behaviour that may silently return stale data. Here the segment knows its arena is closed and throws. Bounds are checked on every access, but the JIT removes most checks in loops, as it does for arrays, so off-heap access is about as fast as array access. The layout records names, sizes and padding, and `byteOffset` computes offsets from names, so nobody hard-codes "16" for `y`.

:::quiz multi
Which statements about FFM memory are true?
- [x] Memory from a confined arena is freed when the arena is closed
- [x] Accessing a segment after its arena is closed throws an exception
- [ ] Off-heap segments are scanned by the garbage collector on every collection
- [x] A struct layout must include explicit padding to match a C struct with gaps
- [ ] `Arena.ofConfined()` memory can be accessed from any thread
> The GC never scans off-heap memory, which is one reason to use it for very large data. A confined arena belongs to the thread that created it; use `Arena.ofShared()` for multi-threaded access.
:::

## 28.4 Calling C: downcalls

To call a native function you need three things: its **address** (found by a `SymbolLookup`), its **signature** in layout terms (a `FunctionDescriptor`), and a **`Linker`** that generates a `MethodHandle` (Module 25) translating Java arguments into the platform's C calling convention.

```java jdk25
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import static java.lang.foreign.ValueLayout.*;

@SuppressWarnings("restricted")
class Main {
    static final Linker LINKER = Linker.nativeLinker();
    static final SymbolLookup LIBC = LINKER.defaultLookup();       // the C standard library

    static MethodHandle fn(String name, FunctionDescriptor desc) {
        return LINKER.downcallHandle(LIBC.find(name).orElseThrow(() -> new IllegalStateException("no " + name)), desc);
    }

    // size_t strlen(const char *s);
    static final MethodHandle STRLEN = fn("strlen", FunctionDescriptor.of(JAVA_LONG, ADDRESS));
    // char *strerror(int errnum);
    static final MethodHandle STRERROR = fn("strerror", FunctionDescriptor.of(ADDRESS, JAVA_INT));
    // double cos(double); from libm, which the default lookup also covers on Linux
    static final MethodHandle COS = fn("cos", FunctionDescriptor.of(JAVA_DOUBLE, JAVA_DOUBLE));
    // int toupper(int c);
    static final MethodHandle TOUPPER = fn("toupper", FunctionDescriptor.of(JAVA_INT, JAVA_INT));

    public static void main(String[] args) throws Throwable {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cString = arena.allocateFrom("Grüße, native world");        // UTF-8, NUL-terminated
            long len = (long) STRLEN.invokeExact(cString);
            System.out.println("strlen = " + len + " bytes for 19 Java chars (two of them take 2 bytes in UTF-8)");
        }

        System.out.println("cos(pi/3) via C = " + (double) COS.invokeExact(Math.PI / 3));
        System.out.println("toupper('q') = " + (char) (int) TOUPPER.invokeExact((int) 'q'));

        MemorySegment msg = (MemorySegment) STRERROR.invokeExact(2);    // ENOENT
        // The returned pointer has size 0: we must say how far we may read before using it.
        System.out.println("strerror(2) = " + msg.reinterpret(256).getString(0));
    }
}
```

**The pieces.**

- **`invokeExact`** requires the call site's types to match the handle exactly: `(long) STRLEN.invokeExact(cString)` declares a `long` result. A mismatch throws `WrongMethodTypeException`, which is why the casts are there. Store handles in `static final` fields so the JIT can inline the call.
- **Strings.** C strings are NUL-terminated byte arrays. `arena.allocateFrom(String)` copies a Java string into one (UTF-8); `segment.getString(offset)` reads one back. Note that `strlen` counts **bytes**: `ü` and `ß` take two each.
- **Pointers returned from C** come back as zero-length segments, because Java can't know how much memory is behind them. `reinterpret(size)` (restricted) asserts the size; if you lie, you can read past the end. Who **owns** that memory matters too: `strerror`'s string belongs to the C library and must not be freed; memory from `malloc` must be freed with `free`.
- **Mapping types**: C `int` → `JAVA_INT`, `long` on 64-bit Linux/macOS → `JAVA_LONG` (but 32-bit on Windows!), `size_t` → `JAVA_LONG`, `double` → `JAVA_DOUBLE`, any pointer → `ADDRESS`. `Linker.nativeLinker().canonicalLayouts()` gives the right layout for `"long"`, `"size_t"` and the like on the current platform.

**Your own libraries.** `SymbolLookup.libraryLookup(Path.of("libphysics.so"), arena)` loads a shared library (`.so`, `.dylib`, `.dll`), and `find` locates its functions in the same way. Compile the C side with `gcc -shared -fPIC -O2 physics.c -o libphysics.so`.

:::quiz single
A C function is declared `int count(const double *values, size_t n);` on 64-bit Linux. Which `FunctionDescriptor` matches it?
- [ ] `FunctionDescriptor.of(JAVA_INT, JAVA_DOUBLE, JAVA_LONG)`
- [x] `FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_LONG)`
- [ ] `FunctionDescriptor.of(JAVA_LONG, ADDRESS, JAVA_INT)`
- [ ] `FunctionDescriptor.ofVoid(ADDRESS, JAVA_LONG, JAVA_INT)`
> The result type comes first. Any pointer, whatever it points to, is an `ADDRESS`; `size_t` is 64 bits on 64-bit Linux, so `JAVA_LONG`.
:::

## 28.5 Calling back into Java: upcalls

Some C functions take **function pointers**: `qsort` needs a comparator, GUI and event libraries take callbacks. `Linker.upcallStub` wraps a Java `MethodHandle` in a small piece of native code with a real C address:

```java jdk25
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;
import static java.lang.foreign.ValueLayout.*;

@SuppressWarnings("restricted")
class Main {
    // void qsort(void *base, size_t n, size_t size, int (*compar)(const void *, const void *));
    static final Linker LINKER = Linker.nativeLinker();
    static final MethodHandle QSORT = LINKER.downcallHandle(LINKER.defaultLookup().find("qsort").orElseThrow(),
            FunctionDescriptor.ofVoid(ADDRESS, JAVA_LONG, JAVA_LONG, ADDRESS));

    static int calls;

    // The Java comparator: receives pointers to two ints (sized by withTargetLayout below).
    static int byLastDigitThenValue(MemorySegment a, MemorySegment b) {
        calls++;
        int x = a.get(JAVA_INT, 0), y = b.get(JAVA_INT, 0);
        int c = Integer.compare(x % 10, y % 10);
        return c != 0 ? c : Integer.compare(x, y);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(Main.class, "byLastDigitThenValue",
                MethodType.methodType(int.class, MemorySegment.class, MemorySegment.class));
        FunctionDescriptor comparatorDesc = FunctionDescriptor.of(JAVA_INT,
                ADDRESS.withTargetLayout(JAVA_INT), ADDRESS.withTargetLayout(JAVA_INT));

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment comparator = LINKER.upcallStub(target, comparatorDesc, arena);   // a C function pointer
            int[] data = {42, 17, 93, 5, 61, 30, 8, 77, 12, 99};
            MemorySegment array = arena.allocateFrom(JAVA_INT, data);                      // copy to native memory
            QSORT.invokeExact(array, (long) data.length, JAVA_INT.byteSize(), comparator);
            System.out.println("sorted by C qsort with a Java comparator: " + Arrays.toString(array.toArray(JAVA_INT)));
            System.out.println("comparator called " + calls + " times from C");
            System.out.println("Java's own array is untouched: " + Arrays.toString(data));
        }
    }
}
```

**Rules for upcalls.** The stub lives as long as its arena: C must not call it after the arena closes. An exception thrown out of an upcall can't propagate through C frames, so the JVM **terminates** instead; catch everything inside the callback. Each upcall costs a transition from native to Java (tens of nanoseconds), so for sorting large Java data, `Arrays.sort` on the heap is faster; upcalls are for when the C library is in control, as with event loops and numerical solvers that call your function.

:::exercise Marshal records into C structs
C code expects an array of `struct Particle` (the 32-byte layout of 28.2, little-endian). Write class `Marshal` with `static byte[] encode(List<Particle> ps)` and `static List<Particle> decode(byte[] bytes)`, where `record Particle(int id, double x, double y, short flags)` (given). Use `ByteBuffer` with `ByteOrder.LITTLE_ENDIAN` and absolute offsets; padding bytes must be zero. `decode` throws `IllegalArgumentException` if the length isn't a multiple of 32.

```java starter
import java.util.List;

record Particle(int id, double x, double y, short flags) {}

class Marshal {
    static final int SIZE = 32;

    static byte[] encode(List<Particle> ps) {
        return new byte[0];
    }

    static List<Particle> decode(byte[] bytes) {
        return List.of();
    }
}
```

```java solution
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;

record Particle(int id, double x, double y, short flags) {}

class Marshal {
    static final int SIZE = 32, ID = 0, X = 8, Y = 16, FLAGS = 24;

    static byte[] encode(List<Particle> ps) {
        ByteBuffer buf = ByteBuffer.allocate(ps.size() * SIZE).order(ByteOrder.LITTLE_ENDIAN);   // zero-filled
        for (int i = 0; i < ps.size(); i++) {
            Particle p = ps.get(i);
            int base = i * SIZE;
            buf.putInt(base + ID, p.id());
            buf.putDouble(base + X, p.x());
            buf.putDouble(base + Y, p.y());
            buf.putShort(base + FLAGS, p.flags());
        }
        return buf.array();
    }

    static List<Particle> decode(byte[] bytes) {
        if (bytes.length % SIZE != 0) throw new IllegalArgumentException("length " + bytes.length + " is not a multiple of " + SIZE);
        ByteBuffer buf = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        List<Particle> out = new ArrayList<>(bytes.length / SIZE);
        for (int base = 0; base < bytes.length; base += SIZE) {
            out.add(new Particle(buf.getInt(base + ID), buf.getDouble(base + X), buf.getDouble(base + Y), buf.getShort(base + FLAGS)));
        }
        return out;
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<Particle> ps = List.of(new Particle(1, 0.5, -2.25, (short) 3), new Particle(258, Math.PI, 1e300, (short) -1));
        byte[] b = Marshal.encode(ps);
        Check.eq("size", () -> b.length, 64);
        Check.eq("id little-endian", () -> b[32] + "," + b[33] + "," + b[34] + "," + b[35], "2,1,0,0");
        Check.eq("padding is zero", () -> b[4] == 0 && b[5] == 0 && b[6] == 0 && b[7] == 0 && b[26] == 0 && b[31] == 0, true);
        Check.eq("x at offset 8", () -> java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN).getDouble(8), 0.5);
        Check.eq("flags at offset 24", () -> b[24] + "," + b[25], "3,0");
        Check.eq("round trip", () -> Marshal.decode(b), ps);
        Check.eq("empty", () -> Marshal.decode(Marshal.encode(List.of())), List.of());
        Check.throwsEx("bad length", IllegalArgumentException.class, () -> Marshal.decode(new byte[33]));
        Check.done();
    }
}
```

**Line by line.** Every field is written with an **absolute** offset (`putInt(base + ID, …)`), mirroring `base + byteOffset` in FFM, so padding is simply never written and stays zero from allocation. Little-endian order makes 258 (`0x0102`) appear as bytes `02 01 00 00`. `decode` validates the length first: a truncated file should fail loudly, not produce half a particle. Records compare by value, so the round-trip test is one `equals`. With FFM you would write these same offsets into a `MemorySegment` and pass its address to C directly, with no copy.
:::

## 28.6 jextract, safety and performance

**jextract.** Writing descriptors by hand for a large C library is tedious and error-prone. The `jextract` tool (a separate download from the OpenJDK project) reads a C header file and generates Java classes with the layouts, constants and method handles for everything in it:

```bash
jextract --output src -t org.libpng --include-function png_create_read_struct /usr/include/png.h
```

It's how real projects bind to libraries such as libcurl, SQLite, OpenGL or CUDA.

**Restricted methods** are the operations that can break memory safety: `Linker.downcallHandle`, `upcallStub`, `MemorySegment.reinterpret`, `SymbolLookup.libraryLookup`, `AddressLayout.withTargetLayout` and `System.loadLibrary` for JNI. They're allowed by default with warnings today; production applications should declare `--enable-native-access=ALL-UNNAMED` (or `Enable-Native-Access: ALL-UNNAMED` in the JAR manifest) so the permission is explicit, and libraries should document that they need it.

**Performance.** A downcall to a trivial C function costs a few nanoseconds, comparable to a JNI call or less. For a short call that doesn't block, `Linker.Option.critical(true)` removes the thread-state transition and even lets C read a heap array without copying. Native code is not automatically faster than Java: the JIT produces excellent code, so call native code for what Java doesn't have (libraries, hardware access, legacy algorithms), not to speed up a loop.

:::exercise A bump-pointer arena
Arenas are fast because allocation is just moving a pointer and freeing is resetting it. Write class `Bump` with a constructor `Bump(int capacity)` backed by a direct `ByteBuffer`, `int allocate(int size, int align)` returning the offset of a new block aligned to `align` (a power of two; otherwise `IllegalArgumentException`), throwing `IllegalStateException("arena full")` if it doesn't fit, `int used()` (bytes up to the end of the last block), `void reset()` (frees everything), and `ByteBuffer buffer()` (the backing buffer, little-endian).

```java starter
import java.nio.ByteBuffer;

class Bump {
    Bump(int capacity) {
    }

    int allocate(int size, int align) {
        return 0;
    }

    int used() {
        return 0;
    }

    void reset() {
    }

    ByteBuffer buffer() {
        return null;
    }
}
```

```java solution
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

class Bump {
    private final ByteBuffer buf;
    private int top;

    Bump(int capacity) {
        buf = ByteBuffer.allocateDirect(capacity).order(ByteOrder.LITTLE_ENDIAN);
    }

    int allocate(int size, int align) {
        if (align <= 0 || Integer.bitCount(align) != 1) throw new IllegalArgumentException("alignment must be a power of two");
        if (size < 0) throw new IllegalArgumentException("negative size");
        int start = (top + align - 1) & -align;                 // round up: works because align is a power of two
        if (start > buf.capacity() - size) throw new IllegalStateException("arena full");
        top = start + size;
        return start;
    }

    int used() {
        return top;
    }

    void reset() {
        top = 0;
    }

    ByteBuffer buffer() {
        return buf;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Bump a = new Bump(64);
        Check.eq("first block at 0", () -> a.allocate(3, 1), 0);
        Check.eq("int aligned to 4", () -> a.allocate(4, 4), 4);
        Check.eq("double aligned to 8", () -> a.allocate(8, 8), 8);
        Check.eq("used", () -> a.used(), 16);
        Check.eq("write and read", () -> { a.buffer().putDouble(8, 2.5); return a.buffer().getDouble(8); }, 2.5);
        Check.eq("direct", () -> a.buffer().isDirect(), true);
        Check.eq("exact fit", () -> a.allocate(48, 16), 16);
        Check.throwsEx("full", IllegalStateException.class, () -> a.allocate(1, 1));
        Check.eq("reset frees everything", () -> { a.reset(); return a.allocate(64, 64); }, 0);
        Check.throwsEx("bad alignment", IllegalArgumentException.class, () -> new Bump(8).allocate(1, 3));
        Check.ok("no overflow on huge sizes", () -> {
            try { new Bump(8).allocate(Integer.MAX_VALUE, 8); return false; }
            catch (IllegalStateException e) { return true; }
        });
        Check.done();
    }
}
```

**Line by line.** For a power of two `align`, `-align` in two's complement is a mask of ones above the alignment bits, so `(top + align - 1) & -align` rounds up to the next multiple (Module 2's bit tricks). Comparing `start > capacity - size` instead of `start + size > capacity` avoids integer overflow for huge sizes (the last test). `reset` frees every block in O(1), which is exactly what closing an FFM `Arena` does, and why arenas suit "allocate many things for one task, then drop them all" patterns such as one request, one frame or one solver step.
:::

## 28.7 JNI, the classic interface

Before FFM, the only supported way to call C was the **Java Native Interface** (1997). You declare `native` methods in Java, generate a C header, implement the functions in C against the JNI API, compile a shared library and load it:

```java norun
// Physics.java
class Physics {
    static { System.loadLibrary("physics"); }          // loads libphysics.so / physics.dll

    static native double dot(double[] a, double[] b);

    public static void main(String[] args) {
        System.out.println(dot(new double[] {1, 2, 3}, new double[] {4, 5, 6}));   // 32.0
    }
}
```

```c
// physics.c — names and signatures are fixed by JNI's conventions
#include <jni.h>
#include "Physics.h"     // generated by: javac -h . Physics.java

JNIEXPORT jdouble JNICALL Java_Physics_dot(JNIEnv *env, jclass cls, jdoubleArray a, jdoubleArray b) {
    jsize n = (*env)->GetArrayLength(env, a);
    jdouble *pa = (*env)->GetDoubleArrayElements(env, a, NULL);      // may copy or pin the array
    jdouble *pb = (*env)->GetDoubleArrayElements(env, b, NULL);
    jdouble sum = 0;
    for (jsize i = 0; i < n; i++) sum += pa[i] * pb[i];
    (*env)->ReleaseDoubleArrayElements(env, a, pa, JNI_ABORT);       // forgetting this leaks or pins memory
    (*env)->ReleaseDoubleArrayElements(env, b, pb, JNI_ABORT);
    return sum;
}
```

```bash
javac -h . Physics.java
gcc -shared -fPIC -O2 -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" physics.c -o libphysics.so
java -Djava.library.path=. --enable-native-access=ALL-UNNAMED Physics
```

**Why FFM replaced it.** JNI needs C glue code for every function, compiled separately for every platform; mistakes in the glue (forgotten `Release…`, local references leaked in loops, exceptions left pending, holding a JNI pointer across threads) crash the JVM; and the C side can't be written without knowing Java's object model. FFM needs no C code at all for existing libraries, describes everything in Java, and checks memory access. You'll still meet JNI inside older libraries (JDBC drivers, LWJGL 2, Netty's native transports), and it remains the way for C code to **drive** a JVM (the Invocation API, `JNI_CreateJavaVM`).

**Choosing.**

| Need | Use |
|---|---|
| Call an existing C library | FFM (with `jextract` for big headers) |
| Large off-heap data, memory-mapped files | FFM `MemorySegment` (`FileChannel.map(..., arena)`) |
| Simple I/O buffers | `ByteBuffer.allocateDirect` |
| Code must run on Java 21 or earlier | JNI, or a library such as JNA (slower, no C glue) |
| SIMD arithmetic in pure Java | the Vector API (`jdk.incubator.vector`, still incubating) rather than native code |

## Challenge questions

**1.** Why can't Java simply pass the address of a `double[]` to a C function, and how do FFM and JNI deal with that?

:::answer Answer
Java arrays live on the GC heap, and a moving collector (G1, ZGC, Parallel) may relocate them at any safepoint, so an address taken now could point at garbage a moment later, while C is still using it. JNI's `Get…ArrayElements` either **copies** the array into native memory or **pins** it (stops the GC moving it) until `Release…` is called; `GetPrimitiveArrayCritical` pins with stronger restrictions. FFM normally has you copy data into a native segment (`arena.allocateFrom(JAVA_DOUBLE, array)`) or keep it off-heap from the start, and for short, non-blocking calls `Linker.Option.critical(true)` lets C read heap arrays directly by preventing GC for the call's duration.
:::

**2.** A program uses `Arena.ofAuto()` for all its native allocations and runs out of native memory, though the Java heap is nearly empty. Why?

:::answer Answer
Auto arenas are freed only when the garbage collector finds the arena unreachable and runs its cleaner. A small Java heap with little allocation means GC rarely runs, so many large off-heap blocks can be waiting to be freed while their tiny Java handles sit unnoticed. The GC measures heap pressure, not native-memory pressure. The cure is deterministic lifetimes: confined or shared arenas closed with try-with-resources, so memory is released exactly when the work ends. (Direct `ByteBuffer`s have the same problem, partly mitigated by `-XX:MaxDirectMemorySize` triggering a GC.)
:::

**3.** Your FFM binding to a C function declared `long count_items(void)` works on Linux but returns wrong values on Windows. What's the likely cause?

:::answer Answer
The descriptor used `JAVA_LONG` for C's `long`. On 64-bit Linux and macOS (the LP64 data model) a C `long` is 64 bits, but on 64-bit Windows (LLP64) it is 32 bits, so the Java side reads 64 bits of which half are garbage. Use `Linker.nativeLinker().canonicalLayouts().get("long")` for platform-dependent C types (or prefer fixed-size types such as `int64_t` in the C API), or let `jextract` generate the bindings per platform.
:::

## Module project: a native toolkit

**Goal.** With the FFM API and the C standard library only:

- call `strlen`, `getpid` and `getenv` (handling a `NULL` result);
- call `clock_gettime(CLOCK_MONOTONIC, struct timespec *)` with a struct layout and use it to time Java code;
- sort 100,000 integers in native memory with `qsort` and a Java comparator upcall, check the result, and compare with `Arrays.sort`;
- store a 2D grid of structs off-heap, run a few steps of a heat-diffusion stencil on it, and check that the total energy is conserved;
- free everything deterministically with one arena.

:::answer Full solution with line-by-line explanation
```java jdk25
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;
import java.util.Random;
import static java.lang.foreign.ValueLayout.*;

@SuppressWarnings("restricted")
final class Libc {
    private static final Linker LINKER = Linker.nativeLinker();
    private static final SymbolLookup LOOKUP = LINKER.defaultLookup();

    static final MethodHandle STRLEN = downcall("strlen", FunctionDescriptor.of(JAVA_LONG, ADDRESS));
    static final MethodHandle GETPID = downcall("getpid", FunctionDescriptor.of(JAVA_INT));
    static final MethodHandle GETENV = downcall("getenv", FunctionDescriptor.of(ADDRESS, ADDRESS));
    static final MethodHandle CLOCK_GETTIME = downcall("clock_gettime", FunctionDescriptor.of(JAVA_INT, JAVA_INT, ADDRESS));
    static final MethodHandle QSORT = downcall("qsort", FunctionDescriptor.ofVoid(ADDRESS, JAVA_LONG, JAVA_LONG, ADDRESS));

    static final int CLOCK_MONOTONIC = 1;                                  // Linux value

    // struct timespec { time_t tv_sec; long tv_nsec; };  (both 64-bit on 64-bit Linux)
    static final StructLayout TIMESPEC = MemoryLayout.structLayout(JAVA_LONG.withName("tv_sec"), JAVA_LONG.withName("tv_nsec"));
    static final long TV_SEC = TIMESPEC.byteOffset(PathElement.groupElement("tv_sec"));
    static final long TV_NSEC = TIMESPEC.byteOffset(PathElement.groupElement("tv_nsec"));

    private static MethodHandle downcall(String name, FunctionDescriptor desc) {
        return LINKER.downcallHandle(LOOKUP.find(name).orElseThrow(() -> new UnsatisfiedLinkError(name)), desc);
    }

    static MemorySegment upcall(Class<?> owner, String method, MethodType type, FunctionDescriptor desc, Arena arena) {
        try {
            return LINKER.upcallStub(MethodHandles.lookup().findStatic(owner, method, type), desc, arena);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    static long strlen(Arena arena, String s) throws Throwable {
        return (long) STRLEN.invokeExact(arena.allocateFrom(s));
    }

    static String getenv(Arena arena, String name) throws Throwable {
        MemorySegment p = (MemorySegment) GETENV.invokeExact(arena.allocateFrom(name));
        if (p.equals(MemorySegment.NULL)) return null;                     // C returns NULL for "not set"
        return p.reinterpret(Long.MAX_VALUE).getString(0);                  // owned by libc: read, never free
    }

    static long monotonicNanos(MemorySegment ts) throws Throwable {
        int rc = (int) CLOCK_GETTIME.invokeExact(CLOCK_MONOTONIC, ts);
        if (rc != 0) throw new IllegalStateException("clock_gettime failed");
        return ts.get(JAVA_LONG, TV_SEC) * 1_000_000_000L + ts.get(JAVA_LONG, TV_NSEC);
    }
}

@SuppressWarnings("restricted")
class Main {
    static int compareInts(MemorySegment a, MemorySegment b) {
        return Integer.compare(a.get(JAVA_INT, 0), b.get(JAVA_INT, 0));
    }

    // struct Cell { double temperature; int material; /* 4 bytes padding */ };
    static final StructLayout CELL = MemoryLayout.structLayout(
            JAVA_DOUBLE.withName("temperature"), JAVA_INT.withName("material"), MemoryLayout.paddingLayout(4));
    static final long TEMP = CELL.byteOffset(PathElement.groupElement("temperature"));
    static final long MATERIAL = CELL.byteOffset(PathElement.groupElement("material"));

    static long cell(int n, int i, int j) {
        return ((long) i * n + j) * CELL.byteSize();
    }

    public static void main(String[] args) throws Throwable {
        try (Arena arena = Arena.ofConfined()) {
            // 1. Simple calls
            System.out.println("strlen of a 10-letter word with two accents = " + Libc.strlen(arena, "na\u00efve caf\u00e9") + " bytes");
            System.out.println("getpid() = " + (int) Libc.GETPID.invokeExact() + ", Java says " + ProcessHandle.current().pid());
            String path = Libc.getenv(arena, "PATH");
            System.out.println("getenv(PATH) " + (path == null ? "is not set" : "starts with " + path.substring(0, Math.min(20, path.length()))));
            System.out.println("getenv(NO_SUCH_VARIABLE_42) = " + Libc.getenv(arena, "NO_SUCH_VARIABLE_42"));

            // 2. A struct passed by pointer
            MemorySegment ts = arena.allocate(Libc.TIMESPEC);
            long c0 = Libc.monotonicNanos(ts);
            long j0 = System.nanoTime();
            double s = 0;
            for (int i = 1; i <= 2_000_000; i++) s += 1.0 / i;
            long c1 = Libc.monotonicNanos(ts), j1 = System.nanoTime();
            System.out.printf("harmonic sum %.6f; clock_gettime says %.1f ms, System.nanoTime says %.1f ms%n",
                    s, (c1 - c0) / 1e6, (j1 - j0) / 1e6);

            // 3. qsort with a Java comparator
            int n = 100_000;
            int[] data = new Random(42).ints(n).toArray();
            MemorySegment nativeData = arena.allocateFrom(JAVA_INT, data);
            MemorySegment cmp = Libc.upcall(Main.class, "compareInts",
                    MethodType.methodType(int.class, MemorySegment.class, MemorySegment.class),
                    FunctionDescriptor.of(JAVA_INT, ADDRESS.withTargetLayout(JAVA_INT), ADDRESS.withTargetLayout(JAVA_INT)), arena);
            long q0 = System.nanoTime();
            Libc.QSORT.invokeExact(nativeData, (long) n, JAVA_INT.byteSize(), cmp);
            long q1 = System.nanoTime();
            int[] expected = data.clone();
            Arrays.sort(expected);
            long q2 = System.nanoTime();
            System.out.printf("qsort with upcalls: %.1f ms; Arrays.sort: %.1f ms; same result: %b%n",
                    (q1 - q0) / 1e6, (q2 - q1) / 1e6, Arrays.equals(nativeData.toArray(JAVA_INT), expected));

            // 4. A grid of structs off the heap: explicit heat diffusion with insulated borders
            int g = 64;
            MemorySegment grid = arena.allocate(CELL, (long) g * g), next = arena.allocate(CELL, (long) g * g);
            for (int i = 0; i < g; i++) {
                for (int j = 0; j < g; j++) {
                    boolean hot = Math.hypot(i - g / 2.0, j - g / 2.0) < 6;
                    grid.set(JAVA_DOUBLE, cell(g, i, j) + TEMP, hot ? 100.0 : 0.0);
                    grid.set(JAVA_INT, cell(g, i, j) + MATERIAL, hot ? 1 : 0);
                }
            }
            double before = total(grid, g);
            double alpha = 0.2;
            for (int step = 0; step < 200; step++) {
                for (int i = 0; i < g; i++) {
                    for (int j = 0; j < g; j++) {
                        double t = grid.get(JAVA_DOUBLE, cell(g, i, j) + TEMP);
                        double up = grid.get(JAVA_DOUBLE, cell(g, Math.max(i - 1, 0), j) + TEMP);
                        double down = grid.get(JAVA_DOUBLE, cell(g, Math.min(i + 1, g - 1), j) + TEMP);
                        double left = grid.get(JAVA_DOUBLE, cell(g, i, Math.max(j - 1, 0)) + TEMP);
                        double right = grid.get(JAVA_DOUBLE, cell(g, i, Math.min(j + 1, g - 1)) + TEMP);
                        next.set(JAVA_DOUBLE, cell(g, i, j) + TEMP, t + alpha * (up + down + left + right - 4 * t));
                        next.set(JAVA_INT, cell(g, i, j) + MATERIAL, grid.get(JAVA_INT, cell(g, i, j) + MATERIAL));
                    }
                }
                MemorySegment tmp = grid; grid = next; next = tmp;
            }
            System.out.printf("heat grid %dx%d of %d-byte structs: energy before %.6f, after %.6f, centre now %.3f, corner %.6f%n",
                    g, g, CELL.byteSize(), before, total(grid, g),
                    grid.get(JAVA_DOUBLE, cell(g, g / 2, g / 2) + TEMP), grid.get(JAVA_DOUBLE, cell(g, 0, 0) + TEMP));
            System.out.println("native memory in use: " + (nativeData.byteSize() + 2 * grid.byteSize() + ts.byteSize()) + " bytes");
        }
        System.out.println("arena closed: every native allocation and the upcall stub are gone");
    }

    static double total(MemorySegment grid, int g) {
        double sum = 0;
        for (int i = 0; i < g; i++) {
            for (int j = 0; j < g; j++) sum += grid.get(JAVA_DOUBLE, cell(g, i, j) + TEMP);
        }
        return sum;
    }
}
```

**`Libc`** gathers the bindings in one place, as `jextract` would generate them: each C function becomes a `static final MethodHandle` built once from its name and descriptor, and thin Java wrappers give them friendly signatures. `getenv` shows the two rules for pointers coming back from C: test for `NULL` (`MemorySegment.NULL`), and give the zero-length result a size with `reinterpret` before reading. The string belongs to the C library, so it is only read.

**Structs by pointer.** `clock_gettime` fills a `struct timespec` whose address we pass. The layout names its fields, so offsets are looked up, never hard-coded. Both clocks measure the same interval; the JDK's `System.nanoTime` uses the same system call on Linux.

**Upcalls.** `qsort` calls the Java comparator roughly n log₂ n ≈ 1.7 million times, each crossing from C into Java. The timing shows why that's slower than `Arrays.sort` running entirely in JIT-compiled Java: the boundary crossing, not the comparison, dominates. Use upcalls when C must call you, not to sort Java data.

**Structs off-heap.** The heat grid is an array of 16-byte `Cell` structs (8-byte double, 4-byte int, 4 bytes of padding). The stencil reads and writes through offsets computed from the layout, double-buffering between two segments. With insulated borders (each edge cell uses itself as its missing neighbour), the update only moves heat around, so total energy is conserved, as the output shows, while the hot disc spreads out.

**Lifetimes.** One confined arena owns everything: the strings passed to C, the struct, the integer array, both grids and the upcall stub. Closing it frees them all deterministically; any later access would throw rather than corrupt memory.

**Extensions.** Write a small C library (`libstats.so` with `double mean(const double *x, size_t n)`) and bind it with `SymbolLookup.libraryLookup`; generate the bindings with `jextract` from its header; map a large file with `FileChannel.map(READ_ONLY, 0, size, arena)` and count lines without loading it on the heap; benchmark heap arrays vs off-heap segments for the stencil with JMH.
:::
