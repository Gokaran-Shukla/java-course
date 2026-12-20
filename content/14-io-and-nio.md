---
title: Files and I/O
part: Part III · The Standard Library
focus: ★★☆ Important
time: 8 h
summary: Byte streams and character streams; InputStream, OutputStream, Reader and Writer and the decorator pattern; buffering and why it matters; character encodings, UTF-8 and the default charset; the NIO.2 Files and Path API (reading, writing, lines, copying, moving, attributes, walking directory trees, glob matching); fast input for large data; binary formats with DataInputStream/DataOutputStream, endianness and ByteBuffer; checksums with CRC32 and message digests; memory-mapped files; atomic writes and durability; why to avoid Java serialization. Project: a crash-safe key-value store with an append-only binary log, checksums, recovery and compaction.
---

Programs read configuration, process data files, write reports and save state. Java's I/O library has two layers: the original **`java.io`** streams (1996), built from small composable pieces, and **NIO.2** (`java.nio.file`, Java 7), whose `Files` and `Path` classes make everyday file work short and correct. This module covers both, plus the details that cause real bugs: character encodings, buffering, partial writes and crashes.

## 14.1 Paths and the Files class

A **`Path`** names a file or directory; it is just a name and may not exist. The **`Files`** class holds static methods that act on paths.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;

class Main {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("io-demo");
        Path notes = dir.resolve("notes").resolve("todo.txt");        // dir/notes/todo.txt
        System.out.println(notes.getFileName() + " in " + notes.getParent().getFileName() + ", absolute? " + notes.isAbsolute());
        System.out.println(Path.of("a/b/../c/./d.txt").normalize() + " " + Path.of("/x/y").relativize(Path.of("/x/z/w")));

        Files.createDirectories(notes.getParent());
        Files.writeString(notes, "buy milk\nwrite module 14\n", StandardCharsets.UTF_8);
        Files.writeString(notes, "review PR\n", StandardOpenOption.APPEND);
        List<String> lines = Files.readAllLines(notes);
        System.out.println(lines + " size " + Files.size(notes) + " bytes");

        Path copy = Files.copy(notes, dir.resolve("todo-backup.txt"), StandardCopyOption.REPLACE_EXISTING);
        Path moved = Files.move(copy, dir.resolve("archive.txt"), StandardCopyOption.ATOMIC_MOVE);
        System.out.println(Files.exists(copy) + " " + Files.exists(moved) + " " + Files.isRegularFile(moved)
                + " " + Files.isDirectory(dir) + " readable " + Files.isReadable(moved));
        System.out.println("modified " + Files.getLastModifiedTime(moved).toInstant().isAfter(java.time.Instant.EPOCH));

        try (var entries = Files.list(dir)) {                          // a Stream<Path>: must be closed
            entries.sorted().forEach(p -> System.out.println("  " + dir.relativize(p) + (Files.isDirectory(p) ? "/" : "")));
        }
        Files.delete(moved);
        Files.delete(notes);
        Files.delete(notes.getParent());
        Files.delete(dir);
        System.out.println("cleaned up: " + Files.notExists(dir));
    }
}
```

| Task | Method |
|---|---|
| read a small text file | `Files.readString(p)`, `Files.readAllLines(p)` |
| read a large text file lazily | `Files.lines(p)` (a stream: close it), `Files.newBufferedReader(p)` |
| write text | `Files.writeString(p, s[, options])`, `Files.write(p, lines)`, `Files.newBufferedWriter(p)` |
| bytes | `Files.readAllBytes`, `Files.write(p, bytes)`, `Files.newInputStream`, `Files.newOutputStream` |
| inspect | `exists`, `isDirectory`, `size`, `getLastModifiedTime`, `readAttributes` |
| manage | `createDirectories`, `createTempFile`, `copy`, `move`, `delete`, `deleteIfExists` |
| directories | `list` (one level), `walk` (recursive), `find`, `newDirectoryStream(dir, glob)` |

- `Files` methods **throw `IOException`** (checked, Module 8) with specific subclasses: `NoSuchFileException`, `FileAlreadyExistsException`, `DirectoryNotEmptyException`, `AccessDeniedException`.
- Since Java 18, the **default charset is UTF-8** on every platform, and `Files` methods have always defaulted to UTF-8. Still, pass `StandardCharsets.UTF_8` explicitly when the encoding matters.
- `Files.lines`, `list`, `walk` and `find` return streams that hold open file handles: use them in try-with-resources.

:::quiz single
Why must `Files.lines(path)` be used inside try-with-resources?
- [ ] Because it reads the whole file into memory
- [x] Because the stream holds an open file handle that is only released when the stream is closed
- [ ] Because streams can only be used once
- [ ] It doesn't need to be closed
> A leaked handle per call eventually exhausts the process's file descriptors ("Too many open files").
:::

## 14.2 Byte streams, character streams and decorators

The `java.io` library is built from small classes that **wrap** one another (the **decorator pattern**): a source or sink at the bottom, then layers that add buffering, character decoding, data formats or compression.

```text
Bytes:       InputStream  ← FileInputStream, ByteArrayInputStream, socket streams…
                          ← BufferedInputStream, DataInputStream, GZIPInputStream (decorators)
             OutputStream ← FileOutputStream, ByteArrayOutputStream…
                          ← BufferedOutputStream, DataOutputStream, GZIPOutputStream, PrintStream

Characters:  Reader ← InputStreamReader (bytes → chars, with a Charset), StringReader
                    ← BufferedReader (adds readLine)
             Writer ← OutputStreamWriter (chars → bytes), StringWriter
                    ← BufferedWriter, PrintWriter
```

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

class Main {
    public static void main(String[] args) throws IOException {
        ByteArrayOutputStream raw = new ByteArrayOutputStream();
        try (PrintWriter out = new PrintWriter(new BufferedWriter(new OutputStreamWriter(
                new GZIPOutputStream(raw), StandardCharsets.UTF_8)))) {           // text → buffer → UTF-8 → gzip → bytes
            for (int i = 1; i <= 1000; i++) {
                out.printf("line %d: the same words again and again%n", i);
            }
        }
        byte[] compressed = raw.toByteArray();
        System.out.println("compressed to " + compressed.length + " bytes");

        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                new GZIPInputStream(new ByteArrayInputStream(compressed)), StandardCharsets.UTF_8))) {
            String first = in.readLine();
            long rest = in.lines().count();
            System.out.println("first: " + first + "; then " + rest + " more lines");
        }
    }
}
```

Reading the constructor nesting from the inside out gives the data path. Closing the outermost object closes everything it wraps, which is why one try-with-resources is enough.

**Bytes versus characters:** files and sockets carry **bytes**; text is **characters**. The conversion between them is a **charset** (encoding). UTF-8 encodes ASCII in one byte and other characters in two to four. Decoding with the wrong charset produces *mojibake*:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        String word = "naïve café Ω 😀";
        byte[] utf8 = word.getBytes(StandardCharsets.UTF_8);
        byte[] utf16 = word.getBytes(StandardCharsets.UTF_16BE);
        System.out.println(word.length() + " chars, " + utf8.length + " UTF-8 bytes, " + utf16.length + " UTF-16 bytes");
        System.out.println(Arrays.toString(Arrays.copyOf(utf8, 6)));
        System.out.println("decoded as Latin-1: " + new String(utf8, StandardCharsets.ISO_8859_1));
        System.out.println("decoded as UTF-8:   " + new String(utf8, StandardCharsets.UTF_8));
        System.out.println("default charset: " + Charset.defaultCharset());
    }
}
```

:::quiz multi
Which statements are true?
- [x] `InputStreamReader` converts bytes to characters using a charset
- [ ] `BufferedReader` decodes UTF-8
- [x] Closing a `BufferedReader` closes the stream it wraps
- [x] In UTF-8, `é` takes two bytes
- [ ] `String.length()` returns the number of bytes in UTF-8
> `BufferedReader` only buffers characters and adds `readLine`; the decoding happens in the `InputStreamReader` (or `Files.newBufferedReader`, which sets one up).
:::

## 14.3 Buffering and fast input

Each `read()` on an unbuffered `FileInputStream` is a system call into the operating system, costing on the order of a microsecond. Reading a 100 MB file one byte at a time would take minutes; with an 8 KB buffer the same file takes a fraction of a second. **Always buffer** (`BufferedInputStream`, `BufferedReader`, or `Files.newBufferedReader`, which buffers for you).

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;
import java.util.StringTokenizer;

class Main {
    public static void main(String[] args) throws IOException {
        Path f = Files.createTempFile("numbers", ".txt");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 200_000; i++) {
            sb.append(i % 9973).append(i % 10 == 9 ? '\n' : ' ');
        }
        Files.writeString(f, sb);

        long t0 = System.nanoTime(), s1 = 0;
        try (Scanner sc = new Scanner(f)) {
            while (sc.hasNextInt()) {
                s1 += sc.nextInt();
            }
        }
        long t1 = System.nanoTime(), s2 = 0;
        try (BufferedReader br = Files.newBufferedReader(f)) {
            String line;
            while ((line = br.readLine()) != null) {
                StringTokenizer st = new StringTokenizer(line);
                while (st.hasMoreTokens()) {
                    s2 += Integer.parseInt(st.nextToken());
                }
            }
        }
        long t2 = System.nanoTime(), s3 = 0;
        try (InputStream in = new java.io.BufferedInputStream(Files.newInputStream(f), 1 << 16)) {
            int c, n = 0;
            boolean inNum = false;
            while ((c = in.read()) != -1) {                   // hand-rolled parser over bytes
                if (c >= '0' && c <= '9') {
                    n = n * 10 + (c - '0');
                    inNum = true;
                } else if (inNum) {
                    s3 += n;
                    n = 0;
                    inNum = false;
                }
            }
            if (inNum) {
                s3 += n;
            }
        }
        long t3 = System.nanoTime();
        System.out.printf("Scanner %d ms, BufferedReader+StringTokenizer %d ms, byte parser %d ms; sums equal: %b%n",
                (t1 - t0) / 1_000_000, (t2 - t1) / 1_000_000, (t3 - t2) / 1_000_000, s1 == s2 && s2 == s3);
        Files.delete(f);
    }
}
```

`Scanner` is convenient but slow (it uses regular expressions for every token). For large inputs, use `BufferedReader` with `split`/`StringTokenizer`, or a hand-written byte parser, which competitive programmers use for maximum speed.

:::exercise Word statistics over a reader
Write `static Map<String, Integer> topWords(Reader source, int k)` in class `Wc` that reads all text from `source` (any `Reader`) through a `BufferedReader`, splits it into lowercase words of letters only, and returns the `k` most frequent words with their counts, ordered by count descending and then alphabetically (use a `LinkedHashMap` for the result). Words shorter than 3 letters are ignored.

```java starter
import java.io.IOException;
import java.io.Reader;
import java.util.Map;

class Wc {
    static Map<String, Integer> topWords(Reader source, int k) throws IOException {
        return Map.of();
    }
}
```

```java solution
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

class Wc {
    static Map<String, Integer> topWords(Reader source, int k) throws IOException {
        Map<String, Integer> counts = new HashMap<>();
        try (BufferedReader in = new BufferedReader(source)) {
            String line;
            while ((line = in.readLine()) != null) {
                for (String w : line.toLowerCase().split("[^\\p{L}]+")) {
                    if (w.length() >= 3) {
                        counts.merge(w, 1, Integer::sum);
                    }
                }
            }
        }
        Map<String, Integer> top = new LinkedHashMap<>();
        counts.entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed().thenComparing(Map.Entry.comparingByKey()))
                .limit(k)
                .forEach(e -> top.put(e.getKey(), e.getValue()));
        return top;
    }
}
```

```java tests
import java.io.StringReader;

class Main {
    public static void main(String[] args) {
        String text = "The cat sat on the mat.\nThe dog sat on the log!\nA cat, a dog, the end.";
        Check.eq("top 3", () -> Wc.topWords(new StringReader(text), 3).toString(), "{the=5, cat=2, dog=2}");
        Check.eq("top 10 has all words of 3+ letters", () -> Wc.topWords(new StringReader(text), 10).size(), 7);
        Check.eq("empty input", () -> Wc.topWords(new StringReader(""), 5).toString(), "{}");
        Check.eq("unicode letters", () -> Wc.topWords(new StringReader("Café café CAFÉ naïve"), 2).toString(), "{café=3, naïve=1}");
        Check.done();
    }
}
```

**Line by line.** The method accepts the abstract `Reader`, so it works equally on a file (`Files.newBufferedReader`), a network stream or a `StringReader` in tests: another example of programming to an interface. Wrapping in `BufferedReader` provides `readLine` and buffering; try-with-resources closes the source when done. Splitting on `[^\p{L}]+` keeps letters from any alphabet. The final stream sorts entries by count descending, then word, and copies the top `k` into a `LinkedHashMap`, which preserves that order.
:::

## 14.4 Walking directory trees

```java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.PathMatcher;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Comparator;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class Main {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree");
        for (String name : new String[] {"src/Main.java", "src/util/Text.java", "src/util/Num.java", "docs/readme.md",
                "docs/img/logo.png", "build/Main.class", "build/util/Text.class", "notes.txt"}) {
            Path p = root.resolve(name);
            Files.createDirectories(p.getParent());
            Files.writeString(p, "x".repeat(name.length() * 10));
        }

        try (Stream<Path> all = Files.walk(root)) {
            Map<String, Long> bytesByExt = all.filter(Files::isRegularFile).collect(Collectors.groupingBy(
                    p -> { String n = p.getFileName().toString(); return n.substring(n.lastIndexOf('.') + 1); },
                    TreeMap::new, Collectors.summingLong(p -> p.toFile().length())));
            System.out.println("bytes by extension: " + bytesByExt);
        }

        PathMatcher javaFiles = FileSystems.getDefault().getPathMatcher("glob:**/*.java");
        try (Stream<Path> found = Files.find(root, 10, (p, attrs) -> javaFiles.matches(p) && attrs.isRegularFile())) {
            found.map(root::relativize).sorted().forEach(p -> System.out.println("  java: " + p));
        }

        Files.walkFileTree(root, new SimpleFileVisitor<>() {          // depth-first with hooks
            @Override
            public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                if (dir.getFileName().toString().equals("build")) {
                    System.out.println("  skipping " + root.relativize(dir));
                    return FileVisitResult.SKIP_SUBTREE;
                }
                return FileVisitResult.CONTINUE;
            }
        });

        try (Stream<Path> doomed = Files.walk(root)) {                  // delete children before parents
            doomed.sorted(Comparator.reverseOrder()).forEach(p -> {
                try {
                    Files.delete(p);
                } catch (IOException e) {
                    throw new java.io.UncheckedIOException(e);
                }
            });
        }
        System.out.println("deleted: " + Files.notExists(root));
    }
}
```

- `Files.walk(root)` streams every path below `root`, depth first; `Files.find` adds a filter that receives the file attributes already read, avoiding a second system call per file.
- **Glob patterns**: `*.java` (one level), `**/*.java` (any depth), `{*.png,*.jpg}`, `[0-9]*`.
- `walkFileTree` with a `FileVisitor` gives control: skip subtrees, handle errors per file, act after a directory's contents (`postVisitDirectory`).
- Deleting a tree: sort paths in reverse order so files and subdirectories come before their parents.

## 14.5 Binary data: Data streams, endianness and ByteBuffer

Text formats are easy to read but bulky and slow to parse. **Binary formats** store numbers in their raw bit patterns. `DataOutputStream` writes Java primitives in **big-endian** order (most significant byte first), the network and Java convention; x86 and ARM processors are **little-endian** in memory. `ByteBuffer` lets you choose.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HexFormat;

class Main {
    public static void main(String[] args) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(0xCAFEBABE);
            out.writeShort(25);
            out.writeDouble(Math.PI);
            out.writeUTF("Java");                     // 2-byte length + modified UTF-8
            out.writeBoolean(true);
        }
        byte[] data = bytes.toByteArray();
        HexFormat hex = HexFormat.ofDelimiter(" ");
        System.out.println(data.length + " bytes: " + hex.formatHex(data));

        try (DataInputStream in = new DataInputStream(new ByteArrayInputStream(data))) {
            System.out.printf("%X %d %.6f %s %b%n", in.readInt(), in.readShort(), in.readDouble(), in.readUTF(), in.readBoolean());
        }

        ByteBuffer le = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(0xCAFEBABE);
        ByteBuffer be = ByteBuffer.allocate(4).putInt(0xCAFEBABE);              // big-endian by default
        System.out.println("little-endian: " + hex.formatHex(le.array()) + " | big-endian: " + hex.formatHex(be.array())
                + " | this CPU: " + ByteOrder.nativeOrder());

        ByteBuffer buf = ByteBuffer.wrap(data);
        int magic = buf.getInt();
        short version = buf.getShort();
        System.out.printf("read back with ByteBuffer: %X v%d, position now %d of %d%n", magic, version, buf.position(), buf.limit());
    }
}
```

The class file format begins with exactly those four bytes, `CA FE BA BE`, followed by version numbers (Module 20).

:::widget endian value=0xCAFEBABE
:::

:::exercise A binary record format
Write `static byte[] encode(List<Reading> rs)` and `static List<Reading> decode(byte[] data)` in class `Codec` for `record Reading(String sensor, long timeMillis, double value)`. Format: a 4-byte magic number `0x52454144` ("READ"), a 4-byte count, then for each reading the sensor name with `writeUTF`, the time as `long` and the value as `double`. `decode` throws `IOException` (with any message) if the magic number is wrong or the data is truncated.

```java starter
import java.io.IOException;
import java.util.List;

record Reading(String sensor, long timeMillis, double value) {}

class Codec {
    static byte[] encode(List<Reading> rs) throws IOException {
        return new byte[0];
    }

    static List<Reading> decode(byte[] data) throws IOException {
        return List.of();
    }
}
```

```java solution
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

record Reading(String sensor, long timeMillis, double value) {}

class Codec {
    static final int MAGIC = 0x52454144;

    static byte[] encode(List<Reading> rs) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(MAGIC);
            out.writeInt(rs.size());
            for (Reading r : rs) {
                out.writeUTF(r.sensor());
                out.writeLong(r.timeMillis());
                out.writeDouble(r.value());
            }
        }
        return bytes.toByteArray();
    }

    static List<Reading> decode(byte[] data) throws IOException {
        try (DataInputStream in = new DataInputStream(new ByteArrayInputStream(data))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("not a READ file");
            }
            int n = in.readInt();
            List<Reading> out = new ArrayList<>(n);
            for (int i = 0; i < n; i++) {
                out.add(new Reading(in.readUTF(), in.readLong(), in.readDouble()));
            }
            return out;
        }
    }
}
```

```java tests
import java.io.IOException;
import java.util.Arrays;
import java.util.List;

class Main {
    public static void main(String[] args) {
        List<Reading> rs = List.of(new Reading("temp-1", 1_800_000_000_000L, 21.5), new Reading("humidité", 42L, -0.25));
        Check.eq("round trip", () -> Codec.decode(Codec.encode(rs)), rs);
        Check.eq("encoded size", () -> Codec.encode(rs).length, 4 + 4 + (2 + 6 + 8 + 8) + (2 + 9 + 8 + 8));
        Check.eq("starts with READ", () -> new String(Arrays.copyOf(Codec.encode(rs), 4)), "READ");
        Check.ok("empty list round trip", () -> { try { return Codec.decode(Codec.encode(List.of())).isEmpty(); } catch (IOException e) { return false; } });
        Check.ok("wrong magic rejected", () -> { try { Codec.decode(new byte[] {1, 2, 3, 4, 0, 0, 0, 0}); return false; } catch (IOException e) { return true; } });
        Check.ok("truncated data rejected", () -> { try { byte[] b = Codec.encode(rs); Codec.decode(Arrays.copyOf(b, b.length - 3)); return false; } catch (IOException e) { return true; } });
        Check.done();
    }
}
```

**Line by line.** Writing and reading must mirror each other exactly: the same types in the same order. `writeUTF` stores a 2-byte length followed by the string in (modified) UTF-8, so `"humidité"` takes 9 bytes because `é` needs two. A magic number at the start lets `decode` reject files of the wrong kind immediately. Truncated data is detected for free: `DataInputStream` throws `EOFException` (a subclass of `IOException`) when it runs out of bytes in the middle of a value. Pre-sizing the `ArrayList` with the count avoids regrowth.
:::

## 14.6 Integrity, durability and atomic writes

Files can be corrupted by bugs, disk errors or a crash in the middle of a write. Three techniques protect data:

1. **Checksums** detect corruption: `CRC32` (fast, catches accidental damage) or a cryptographic digest such as SHA-256 (`MessageDigest`), which also detects deliberate tampering.
2. **Write to a temporary file, then rename atomically.** A rename within one file system is atomic: readers see either the old file or the new one, never half of each.
3. **Force data to disk** with `FileChannel.force(true)` (or `StandardOpenOption.SYNC`) before reporting success. Without it, data may sit in the operating system's cache for seconds and be lost in a power failure.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.zip.CRC32;

class Main {
    static void writeAtomically(Path target, String content) throws IOException {
        Path tmp = Files.createTempFile(target.getParent(), target.getFileName().toString(), ".tmp");
        try (FileChannel ch = FileChannel.open(tmp, StandardOpenOption.WRITE)) {
            ch.write(ByteBuffer.wrap(content.getBytes(StandardCharsets.UTF_8)));
            ch.force(true);                                         // data and metadata on disk
        }
        Files.move(tmp, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    public static void main(String[] args) throws IOException, NoSuchAlgorithmException {
        Path dir = Files.createTempDirectory("atomic");
        Path config = dir.resolve("settings.json");
        writeAtomically(config, "{\"theme\": \"dark\"}");
        writeAtomically(config, "{\"theme\": \"light\", \"fontSize\": 14}");
        byte[] bytes = Files.readAllBytes(config);
        System.out.println(new String(bytes, StandardCharsets.UTF_8));

        CRC32 crc = new CRC32();
        crc.update(bytes);
        byte[] sha = MessageDigest.getInstance("SHA-256").digest(bytes);
        System.out.printf("CRC32 %08x, SHA-256 %s%n", crc.getValue(), HexFormat.of().formatHex(sha).substring(0, 16) + "…");
        bytes[3] ^= 1;                                              // flip one bit
        CRC32 crc2 = new CRC32();
        crc2.update(bytes);
        System.out.println("after a 1-bit change the CRC is " + (crc2.getValue() == crc.getValue() ? "unchanged?!" : "different"));
        Files.delete(config);
        Files.delete(dir);
    }
}
```

**Memory-mapped files** (`FileChannel.map`) map a file into the process's address space, so reading it is just reading memory; the OS loads pages on demand. They are the fastest way to process very large files randomly, and are used by databases and search engines.

**Avoid Java serialization** (`ObjectOutputStream`/`ObjectInputStream`, `Serializable`). Deserialising untrusted data can execute attacker-chosen code paths and has caused many security vulnerabilities; the format is also brittle across class changes. Use explicit formats: your own binary format as above, JSON, Protocol Buffers, or records with a hand-written codec.

:::quiz multi
Which practices prevent a crash from leaving a half-written configuration file?
- [x] Writing to a temporary file in the same directory, then `Files.move(..., ATOMIC_MOVE)`
- [ ] Writing directly over the file with `Files.writeString`
- [x] Calling `FileChannel.force(true)` before the rename
- [ ] Using a bigger buffer
- [x] Storing a checksum so a damaged file can be detected
> Writing in place truncates the file first; a crash then leaves it empty or partial.
:::

## Challenge questions

**1.** A program reads a UTF-8 file with `new FileReader(path)` on Java 11 on Windows and shows garbage for accented characters. Explain, and give two fixes.

:::answer Answer
Before Java 18, `FileReader` (and `InputStreamReader` without a charset) used the platform's default charset, which on Windows was typically windows-1252, so UTF-8 multi-byte sequences were decoded as separate wrong characters. Fixes: pass the charset explicitly, `new FileReader(path, StandardCharsets.UTF_8)` or `new InputStreamReader(in, UTF_8)`; or use `Files.newBufferedReader(path)`, which always defaults to UTF-8. On Java 18+, the default is UTF-8 everywhere (JEP 400), but being explicit costs nothing.
:::

**2.** Why is reading a large file with `FileInputStream.read()` (no buffer) so slow, and why doesn't `BufferedInputStream.read()` have the same problem even though it's also called once per byte?

:::answer Answer
Each `FileInputStream.read()` is a native call into the operating system's `read` system call, with a user/kernel transition costing hundreds of nanoseconds to microseconds. `BufferedInputStream.read()` returns the next byte from an internal array, a plain Java method that the JIT inlines; only when the array is empty does it make one system call to refill thousands of bytes at once. The number of system calls drops by the buffer size (8192 by default).
:::

**3.** `writeAtomically` creates the temporary file in the *same directory* as the target. Why does that matter?

:::answer Answer
An atomic rename is only possible within a single file system. If the temporary file were in `/tmp` on a different file system or partition, `Files.move` with `ATOMIC_MOVE` would fail (`AtomicMoveNotSupportedException`), and without that option the move would degrade to copy-then-delete, which is not atomic: a crash could leave a partial target. A sibling temporary file is guaranteed to be on the same file system.
:::

## Module project: a crash-safe key-value store

**Goal.** Build `LogStore`, a persistent `String → String` map that survives crashes, using an **append-only log**, the design behind Bitcask and the write-ahead logs of most databases:

- every `put` and `delete` appends a binary record `[CRC32 (4)] [type (1)] [key length (4)] [value length (4)] [key bytes] [value bytes]` to the log file and keeps an in-memory `HashMap` index;
- on open, replay the log to rebuild the index; stop at the first record that is **truncated** or has a **bad checksum** (a crash mid-write), and truncate the file there;
- `compact()` writes only the live entries to a new file and atomically replaces the old log;
- demonstrate: write keys, overwrite and delete some, simulate a crash by appending half a record and flipping a byte, reopen, and compact.

:::answer Full solution with line-by-line explanation
```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.zip.CRC32;

final class LogStore implements AutoCloseable {
    private static final byte PUT = 1, DEL = 2;
    private static final int HEADER = 4 + 1 + 4 + 4;
    private final Path file;
    private final Map<String, String> index = new TreeMap<>();
    private FileChannel log;
    private int records;

    LogStore(Path file) throws IOException {
        this.file = file;
        this.log = FileChannel.open(file, StandardOpenOption.CREATE, StandardOpenOption.READ, StandardOpenOption.WRITE);
        long goodEnd = replay();
        if (goodEnd < log.size()) {
            System.out.println("  recovery: discarding " + (log.size() - goodEnd) + " damaged bytes at the end of the log");
            log.truncate(goodEnd);
        }
        log.position(goodEnd);
    }

    private long replay() throws IOException {
        ByteBuffer all = ByteBuffer.allocate((int) log.size());
        log.read(all, 0);
        all.flip();
        long goodEnd = 0;
        while (all.remaining() >= HEADER) {
            int start = all.position();
            int crc = all.getInt();
            byte type = all.get();
            int kLen = all.getInt(), vLen = all.getInt();
            if (kLen < 0 || vLen < 0 || all.remaining() < kLen + vLen || (type != PUT && type != DEL)) {
                break;                                                   // truncated or garbage
            }
            byte[] k = new byte[kLen], v = new byte[vLen];
            all.get(k).get(v);
            CRC32 c = new CRC32();
            c.update(all.array(), start + 4, HEADER - 4 + kLen + vLen);
            if ((int) c.getValue() != crc) {
                break;                                                   // corrupted
            }
            String key = new String(k, StandardCharsets.UTF_8);
            if (type == PUT) {
                index.put(key, new String(v, StandardCharsets.UTF_8));
            } else {
                index.remove(key);
            }
            records++;
            goodEnd = all.position();
        }
        return goodEnd;
    }

    static byte[] encode(byte type, String key, String value) throws IOException {
        byte[] k = key.getBytes(StandardCharsets.UTF_8), v = value.getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(body)) {
            out.writeByte(type);
            out.writeInt(k.length);
            out.writeInt(v.length);
            out.write(k);
            out.write(v);
        }
        byte[] b = body.toByteArray();
        CRC32 c = new CRC32();
        c.update(b);
        return ByteBuffer.allocate(4 + b.length).putInt((int) c.getValue()).put(b).array();
    }

    private void append(byte[] rec) throws IOException {
        ByteBuffer buf = ByteBuffer.wrap(rec);
        while (buf.hasRemaining()) {
            log.write(buf);
        }
        log.force(false);                                                // durable before we return
        records++;
    }

    void put(String key, String value) throws IOException {
        append(encode(PUT, key, value));
        index.put(key, value);
    }

    void delete(String key) throws IOException {
        if (index.containsKey(key)) {
            append(encode(DEL, key, ""));
            index.remove(key);
        }
    }

    Optional<String> get(String key) {
        return Optional.ofNullable(index.get(key));
    }

    void compact() throws IOException {
        Path tmp = file.resolveSibling(file.getFileName() + ".compact");
        try (FileChannel out = FileChannel.open(tmp, StandardOpenOption.CREATE, StandardOpenOption.TRUNCATE_EXISTING, StandardOpenOption.WRITE)) {
            for (var e : index.entrySet()) {
                out.write(ByteBuffer.wrap(encode(PUT, e.getKey(), e.getValue())));
            }
            out.force(true);
        }
        log.close();
        Files.move(tmp, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        log = FileChannel.open(file, StandardOpenOption.READ, StandardOpenOption.WRITE);
        log.position(log.size());
        records = index.size();
    }

    String stats() throws IOException {
        return index.size() + " live keys, " + records + " log records, " + log.size() + " bytes";
    }

    Map<String, String> snapshot() {
        return Map.copyOf(index);
    }

    @Override
    public void close() throws IOException {
        log.close();
    }
}

class Main {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("kv");
        Path file = dir.resolve("store.log");

        try (LogStore s = new LogStore(file)) {
            s.put("user:1", "Ada");
            s.put("user:2", "Grace");
            s.put("user:3", "Linus");
            s.put("user:2", "Grace Hopper");             // overwrite: the old record stays in the log
            s.delete("user:3");
            s.put("course", "Java Mastery");
            System.out.println("session 1: " + s.stats() + " " + new TreeMap<>(s.snapshot()));
        }

        byte[] half = LogStore.encode((byte) 1, "user:4", "this write was interrupted by a crash");
        Files.write(file, java.util.Arrays.copyOf(half, half.length / 2), StandardOpenOption.APPEND);
        System.out.println("simulated crash: appended half a record (" + half.length / 2 + " bytes)");

        try (LogStore s = new LogStore(file)) {
            System.out.println("session 2: " + s.stats() + ", user:2 = " + s.get("user:2").orElse("?")
                    + ", user:3 = " + s.get("user:3").orElse("(deleted)"));
            s.compact();
            System.out.println("after compaction: " + s.stats());
            s.put("user:5", "Barbara");
        }

        try (LogStore s = new LogStore(file)) {
            System.out.println("session 3: " + s.stats() + " " + new TreeMap<>(s.snapshot()));
        }

        byte[] bytes = Files.readAllBytes(file);
        bytes[bytes.length - 3] ^= 0x20;                  // corrupt the last record's value
        Files.write(file, bytes);
        try (LogStore s = new LogStore(file)) {
            System.out.println("session 4 (after bit rot): " + s.stats() + ", user:5 = " + s.get("user:5").orElse("(lost: bad checksum)"));
        }
        try (var paths = Files.walk(dir)) {
            paths.sorted(java.util.Comparator.reverseOrder()).forEach(p -> p.toFile().delete());
        }
    }
}
```

**Record format.** Each record starts with a CRC32 of everything after it, then a type byte, the two lengths and the raw UTF-8 bytes. Lengths come before the data so the reader knows exactly how many bytes to take, and the checksum covers the lengths too, so a corrupted length can't send the reader astray undetected. `encode` builds the body with a `DataOutputStream` (big-endian), then prepends the checksum with a `ByteBuffer`.

**Writing durably.** `append` loops until the buffer is fully written (a channel may write fewer bytes than asked) and calls `force` before returning, so a `put` that returned successfully survives a power failure. Writes go only to the **end** of the file; existing data is never modified, which makes crashes easy to reason about.

**Recovery.** `replay` reads the whole log into a buffer and applies records in order, updating the index. It stops at the first record that is incomplete (not enough bytes left), malformed (bad type or negative length) or fails its checksum. Everything before that point is known to be good; the constructor truncates the rest, so the next `put` doesn't append after garbage. Session 2 shows the half-written record being discarded, and session 4 shows a flipped bit being detected.

**Compaction.** The log grows with every overwrite and delete (session 1 writes 6 records for 3 live keys). `compact` writes one `PUT` per live key to a sibling file, forces it to disk and atomically renames it over the log, the same technique as `writeAtomically`. A crash at any moment leaves either the old log or the new one, both valid.

**Limitations.** The whole log is read into memory on open, and the index holds every value; real stores keep only file offsets in the index and memory-map or seek into the log. There is no concurrency control (Module 23).

**Extensions.** Store file offsets instead of values in the index and read values on demand with `FileChannel.read(buf, position)`; compact automatically when dead records exceed half the log; add a `scan(prefix)` using the sorted index; benchmark `force` on every write versus every 100 writes (group commit).
:::
