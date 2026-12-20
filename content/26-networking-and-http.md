---
title: Networking and HTTP
part: Part VI · Professional Java
focus: ★★★ Essential
time: 9 h
summary: How the internet moves bytes (IP, TCP, UDP, ports, DNS); URIs and URL encoding; TCP sockets with ServerSocket and Socket, one virtual thread per connection; UDP datagrams; the HTTP/1.1 message format (request line, headers, bodies, Content-Length, chunked encoding, keep-alive) and HTTP/2; parsing and writing HTTP by hand; java.net.http.HttpClient (synchronous, asynchronous, HTTP/2, timeouts, redirects); the built-in com.sun.net.httpserver.HttpServer; REST design and JSON; timeouts, retries with exponential backoff and jitter, idempotency, rate limiting with a token bucket; TLS in outline. Project: an HTTP/1.1 server from raw sockets with routing, path parameters and keep-alive, tested entirely in memory.
---

Almost every Java program in production talks to the network: it serves HTTP, calls other services, reads from a database over TCP. This module goes from bytes on a socket to a working HTTP server, so that frameworks such as Spring, Micronaut or Javalin stop being magic. You'll write a server and a client with the JDK alone, and learn the failure-handling habits (timeouts, retries, rate limits) that separate a demo from a service.

:::warn
**The in-browser runner has no network.** Compiler Explorer's sandbox refuses to open sockets (`java.net.BindException: Permission denied`), even on `localhost`. Examples that open real connections are marked as read-only listings: copy them into a local project (JDK 21+) and run them there. Everything else in this module (parsers, routers, rate limiters, retry policies, the whole project) works on **in-memory streams**, which is also how you should test network code.
:::

## 26.1 How the internet moves bytes

The network is built in layers; each layer uses the one below and hides it from the one above.

| Layer | Protocols | Addresses | What it gives you |
|---|---|---|---|
| Application | HTTP, DNS, SMTP, TLS | URLs, host names | meaning: requests, responses, records |
| Transport | **TCP**, **UDP**, QUIC | **ports** (0–65535) | a conversation between two programs |
| Internet | IPv4, IPv6 | IP addresses | delivery of packets between machines, best effort |
| Link | Ethernet, Wi-Fi | MAC addresses | one hop on one physical network |

- **IP** delivers **packets** (up to roughly 1500 bytes each on Ethernet) from one machine to another. Packets can be lost, duplicated, reordered or corrupted.
- **TCP** builds a reliable, ordered, two-way **byte stream** on top of IP: it numbers bytes, acknowledges and retransmits them, and slows down when the network is congested. A connection starts with a three-way handshake (SYN, SYN-ACK, ACK), so opening one costs a round trip.
- **UDP** just sends individual **datagrams**: no connection, no retransmission, no ordering. It's used where late data is useless (games, voice, video) or where the application does its own reliability (DNS, QUIC, which HTTP/3 runs on).
- A **port** identifies a program on a machine. A TCP connection is identified by four numbers: client IP and port, server IP and port. Servers listen on well-known ports (80 HTTP, 443 HTTPS, 5432 PostgreSQL); clients get a temporary **ephemeral** port from the operating system.
- **DNS** turns names such as `example.org` into IP addresses (`InetAddress.getByName`). It's a network call too: it can be slow and it can fail.

:::note
**A stream has no message boundaries.** If the client writes 100 bytes and then 200 bytes, the server may read 300 bytes at once, or 1 byte, then 299. Every protocol on TCP must therefore say where a message ends: HTTP uses a blank line after the headers and then `Content-Length` (or chunked encoding) for the body. Forgetting this is the most common bug in hand-written network code.
:::

:::quiz single
A client writes the two strings `"HEL"` and `"LO\n"` on a TCP socket with two separate `write` calls. What can the server's first `read` return?
- [ ] Always exactly `"HEL"`, because TCP preserves the writes
- [ ] Always `"HELLO\n"`, because TCP joins them
- [x] Any non-empty prefix of `"HELLO\n"`, such as `"H"`, `"HEL"` or `"HELLO\n"`
- [ ] Possibly `"LO\nHEL"`, because packets can be reordered
> TCP delivers a byte stream in order, but it doesn't keep the boundaries between writes. A reader must loop until it has a complete message by the protocol's own rules.
:::

## 26.2 URIs and URL encoding

A **URI** names a resource: `scheme://user@host:port/path?query#fragment`. Use `java.net.URI` (the older `java.net.URL` does network lookups in `equals` and `hashCode`; avoid it except to open connections).

```java
import java.net.URI;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

class Main {
    public static void main(String[] args) {
        URI u = URI.create("https://api.example.org:8443/v1/users/42?fields=name,email&sort=-created#top");
        System.out.println("scheme   " + u.getScheme());
        System.out.println("host     " + u.getHost() + "  port " + u.getPort());
        System.out.println("path     " + u.getPath());
        System.out.println("query    " + u.getQuery());
        System.out.println("fragment " + u.getFragment());

        URI base = URI.create("https://example.org/docs/guide/intro.html");
        System.out.println("resolve  " + base.resolve("../api/index.html"));
        System.out.println("relative " + URI.create("https://example.org/a/").relativize(URI.create("https://example.org/a/b/c")));

        String q = "café & crème = 100%";
        String enc = URLEncoder.encode(q, StandardCharsets.UTF_8);
        System.out.println("encoded  " + enc);
        System.out.println("decoded  " + URLDecoder.decode(enc, StandardCharsets.UTF_8));
        System.out.println("built    " + URI.create("https://example.org/search?q=" + enc));
    }
}
```

**Percent-encoding.** Only letters, digits and a few symbols may appear literally in a URL; everything else is written as `%XX` bytes of its UTF-8 encoding, so `é` becomes `%C3%A9`. `URLEncoder` implements the HTML **form** encoding, which also turns spaces into `+`: right for query parameters, **wrong for path segments** (where `+` is a literal plus and a space must be `%20`). Never build a URL by pasting unencoded user input: `?q=` + `"a&admin=true"` adds a parameter.

## 26.3 TCP sockets

The JDK's blocking socket API is small: a `ServerSocket` accepts connections, each giving a `Socket` with an input and an output stream.

```java norun
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

class EchoServer {
    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(5000, 100, InetAddress.getLoopbackAddress());
             var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            System.out.println("listening on " + server.getLocalSocketAddress());
            while (true) {
                Socket socket = server.accept();                 // blocks until a client connects
                pool.submit(() -> handle(socket));                 // one cheap virtual thread per connection
            }
        }
    }

    static void handle(Socket socket) {
        try (socket;
             var in = new BufferedReader(new InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8));
             var out = new PrintWriter(socket.getOutputStream(), true, StandardCharsets.UTF_8)) {
            socket.setSoTimeout(30_000);                           // a silent client can't hold a thread forever
            String line;
            while ((line = in.readLine()) != null) {               // our protocol: one message per line
                if (line.equals("bye")) break;
                out.println("echo: " + line);
            }
        } catch (IOException e) {
            System.out.println("connection ended: " + e.getMessage());
        }
    }
}

class EchoClient {
    public static void main(String[] args) throws IOException {
        try (Socket s = new Socket()) {
            s.connect(new java.net.InetSocketAddress("localhost", 5000), 2_000);   // connect timeout
            s.setSoTimeout(5_000);                                                // read timeout
            var out = new PrintWriter(s.getOutputStream(), true, StandardCharsets.UTF_8);
            var in = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8));
            for (String msg : new String[] {"hello", "virtual threads", "bye"}) {
                out.println(msg);
                if (!msg.equals("bye")) System.out.println(in.readLine());
            }
        }
    }
}
```

Run the server in one terminal (`java EchoServer.java`) and the client in another, or talk to it with `nc localhost 5000`.

**Why this design is now the right default.** A blocking `read` simply parks the thread until data arrives. With platform threads, 10,000 idle connections meant 10,000 OS threads (gigabytes of stack), which is why Netty and NIO selectors were invented. **Virtual threads** (Module 24) make blocking cheap: when a virtual thread blocks on a socket, the JDK unmounts it and registers the socket with an internal poller, so one machine can hold hundreds of thousands of connections with plain, sequential code.

**The rules for every server:**

- **Bind to loopback** (`InetAddress.getLoopbackAddress()`) for local services; binding to all interfaces exposes the port to the network.
- **Close every socket** (try-with-resources), even on errors. Leaked sockets exhaust file descriptors.
- **Set timeouts**: a connect timeout on `connect`, a read timeout with `setSoTimeout`. Without them a dead peer blocks a thread forever.
- **Bound everything** a client controls: line lengths, header counts, body sizes. An attacker can send a 10 GB "line".

:::deep
**Non-blocking I/O.** `java.nio.channels` offers `SocketChannel`, `ServerSocketChannel` and a `Selector` that waits on many channels at once from one thread, calling you back when one is readable. It's how Netty, Undertow and the JDK's own `HttpClient` are built, and it beats thread-per-connection when you have very many connections that each do very little. It also makes code much harder to write: every read may be partial and every state must be stored explicitly between callbacks. With virtual threads, you rarely need it in application code.
:::

### UDP

```java norun
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

class UdpDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramSocket server = new DatagramSocket(0, InetAddress.getLoopbackAddress());
             DatagramSocket client = new DatagramSocket()) {
            byte[] msg = "ping".getBytes(StandardCharsets.UTF_8);
            client.send(new DatagramPacket(msg, msg.length, server.getLocalSocketAddress()));

            byte[] buf = new byte[1500];
            DatagramPacket p = new DatagramPacket(buf, buf.length);
            server.setSoTimeout(1_000);
            server.receive(p);                                     // one whole datagram, or a timeout
            System.out.println(new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8)
                    + " from " + p.getSocketAddress());
        }
    }
}
```

Each `receive` returns exactly one datagram (UDP does keep boundaries), or nothing: a lost datagram is simply never received, so UDP code always needs a timeout and its own retry logic.

## 26.4 The HTTP/1.1 message format

HTTP is a text protocol on top of TCP. A request:

```text
POST /api/notes?draft=true HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Content-Length: 27
Connection: keep-alive

{"title":"Buy milk","n":2}
```

A response:

```text
HTTP/1.1 201 Created
Content-Type: application/json
Content-Length: 9
Location: /api/notes/7

{"id":7}
```

- The **start line** is `METHOD target VERSION` for a request, `VERSION status reason` for a response.
- **Headers** are `Name: value` lines; names are **case-insensitive**. The header block ends with an **empty line**. Lines end with `\r\n` (CRLF).
- The **body**, if any, follows. Its length is given by `Content-Length`, or the body is sent in **chunks** (`Transfer-Encoding: chunked`): each chunk is its size in hex, CRLF, the bytes, CRLF, ending with a zero-size chunk. Chunking lets a server stream a response whose size it doesn't know yet.
- **Keep-alive**: HTTP/1.1 keeps the connection open for more requests by default (`Connection: close` ends it). Because messages are delimited by their lengths, several requests can follow each other on one connection.

**Methods and their promises.**

| Method | Meaning | Safe (no side effects) | Idempotent (repeat = same effect) |
|---|---|---|---|
| GET | read a resource | yes | yes |
| HEAD | GET without the body | yes | yes |
| PUT | replace a resource with the body | no | **yes** |
| DELETE | delete a resource | no | **yes** |
| POST | create, or any other action | no | **no** |
| PATCH | modify part of a resource | no | not necessarily |

**Status codes**: `2xx` success (200 OK, 201 Created, 204 No Content), `3xx` redirection (301, 302, 304 Not Modified), `4xx` the client's fault (400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found, 405 Method Not Allowed, 409 Conflict, 429 Too Many Requests), `5xx` the server's fault (500, 502 Bad Gateway, 503 Service Unavailable, 504 Gateway Timeout).

Because HTTP is just bytes, you can parse it from any `InputStream`. Here is a careful reader of one request, run on an in-memory stream holding **two** pipelined requests:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.TreeMap;

class Main {
    record Request(String method, String target, Map<String, String> headers, byte[] body) {}

    // Reads one line ending in CRLF, as ISO-8859-1 (HTTP headers are bytes, not UTF-8). Null at end of stream.
    static String readLine(InputStream in) throws IOException {
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\n') {
                byte[] bytes = buf.toByteArray();
                int n = bytes.length > 0 && bytes[bytes.length - 1] == '\r' ? bytes.length - 1 : bytes.length;
                return new String(bytes, 0, n, StandardCharsets.ISO_8859_1);
            }
            if (buf.size() >= 8192) throw new IOException("line too long");
            buf.write(b);
        }
        return buf.size() == 0 ? null : buf.toString(StandardCharsets.ISO_8859_1);
    }

    static Request read(InputStream in) throws IOException {
        String start = readLine(in);
        if (start == null) return null;                                    // client closed the connection
        String[] parts = start.split(" ");
        if (parts.length != 3 || !parts[2].startsWith("HTTP/")) throw new IOException("bad request line: " + start);
        Map<String, String> headers = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        String line;
        while ((line = readLine(in)) != null && !line.isEmpty()) {
            int colon = line.indexOf(':');
            if (colon <= 0) throw new IOException("bad header: " + line);
            headers.put(line.substring(0, colon).trim(), line.substring(colon + 1).trim());
        }
        int length = Integer.parseInt(headers.getOrDefault("Content-Length", "0"));
        byte[] body = in.readNBytes(length);                               // loops until it has them all
        if (body.length != length) throw new IOException("body truncated");
        return new Request(parts[0], parts[1], headers, body);
    }

    public static void main(String[] args) throws IOException {
        String wire = "POST /api/notes HTTP/1.1\r\nHost: localhost\r\ncontent-type: application/json\r\n"
                + "Content-Length: 17\r\n\r\n{\"title\":\"caf\u00e9\"}"
                + "GET /api/notes/1 HTTP/1.1\r\nHost: localhost\r\n\r\n";
        InputStream in = new ByteArrayInputStream(wire.getBytes(StandardCharsets.UTF_8));
        Request r;
        while ((r = read(in)) != null) {
            System.out.println(r.method() + " " + r.target() + "  Content-Type=" + r.headers().get("Content-Type")
                    + "  body=" + new String(r.body(), StandardCharsets.UTF_8));
        }
    }
}
```

**The details that matter.** `Content-Length` counts **bytes**, not characters: the body `{"title":"café"}` is 16 characters but 17 bytes in UTF-8, because `é` takes two, so the header says 17. A wrong length makes the reader stop inside the body or swallow the start of the next request. `readNBytes` loops until it has the requested count, because one `read` may return fewer. The `TreeMap` with `CASE_INSENSITIVE_ORDER` makes `content-type` and `Content-Type` the same header. And both the line length and (in the project) the body size are bounded.

:::exercise Parse a query string
Write `static Map<String, List<String>> parse(String query)` in class `Query` that splits a URL query string such as `"a=1&b=x%20y&a=2&flag&c="` into a map from each (decoded) name to its (decoded) values **in order of appearance**, with names in order of first appearance. A parameter without `=` has the value `""`; empty pieces (from `&&`) are ignored; `+` decodes to a space; `null` or `""` gives an empty map.

```java starter
import java.util.List;
import java.util.Map;

class Query {
    static Map<String, List<String>> parse(String query) {
        return Map.of();
    }
}
```

```java solution
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

class Query {
    static Map<String, List<String>> parse(String query) {
        Map<String, List<String>> result = new LinkedHashMap<>();
        if (query == null || query.isEmpty()) return result;
        for (String piece : query.split("&")) {
            if (piece.isEmpty()) continue;
            int eq = piece.indexOf('=');
            String name = eq < 0 ? piece : piece.substring(0, eq);
            String value = eq < 0 ? "" : piece.substring(eq + 1);
            result.computeIfAbsent(decode(name), k -> new ArrayList<>()).add(decode(value));
        }
        return result;
    }

    private static String decode(String s) {
        return URLDecoder.decode(s, StandardCharsets.UTF_8);
    }
}
```

```java tests
import java.util.List;
import java.util.Map;

class Main {
    public static void main(String[] args) {
        Map<String, List<String>> m = Query.parse("a=1&b=x%20y&a=2&flag&c=");
        Check.eq("repeated names keep order", () -> m.get("a"), List.of("1", "2"));
        Check.eq("percent decoding", () -> m.get("b"), List.of("x y"));
        Check.eq("flag without value", () -> m.get("flag"), List.of(""));
        Check.eq("empty value", () -> m.get("c"), List.of(""));
        Check.eq("names in first-appearance order", () -> List.copyOf(m.keySet()), List.of("a", "b", "flag", "c"));
        Check.eq("plus is a space, UTF-8", () -> Query.parse("q=caf%C3%A9+au+lait").get("q"), List.of("café au lait"));
        Check.eq("encoded separators stay data", () -> Query.parse("k%3D=v%26w").get("k="), List.of("v&w"));
        Check.eq("empty pieces ignored", () -> Query.parse("&&x=1&&").size(), 1);
        Check.eq("null", () -> Query.parse(null).isEmpty(), true);
        Check.done();
    }
}
```

**Line by line.** Splitting on `&` and `=` happens **before** decoding; that's what makes `%26` (an encoded `&`) stay inside a value rather than splitting it. `indexOf('=')` takes the first `=` only, so `a=b=c` gives `a` → `b=c`. `LinkedHashMap` keeps names in first-appearance order and `computeIfAbsent` collects repeated names (`?tag=a&tag=b` is how HTML forms send multiple selections). `URLDecoder` decodes UTF-8 byte sequences and turns `+` into a space.
:::

:::exercise Read a chunked body
Write `static byte[] readChunked(InputStream in) throws IOException` in class `Chunked` that reads an HTTP **chunked** body: repeated `<hex size>[;extensions]\r\n<size bytes>\r\n`, ending with a chunk of size `0`, then optional trailer lines and an empty line. Return the concatenated data. Throw `IOException` if the stream ends early or a chunk isn't followed by CRLF. Chunk extensions after `;` must be ignored.

```java starter
import java.io.IOException;
import java.io.InputStream;

class Chunked {
    static byte[] readChunked(InputStream in) throws IOException {
        return new byte[0];
    }
}
```

```java solution
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

class Chunked {
    static byte[] readChunked(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        while (true) {
            String sizeLine = line(in);
            int semi = sizeLine.indexOf(';');
            String hex = (semi >= 0 ? sizeLine.substring(0, semi) : sizeLine).trim();
            int size;
            try {
                size = Integer.parseInt(hex, 16);
            } catch (NumberFormatException e) {
                throw new IOException("bad chunk size: " + sizeLine);
            }
            if (size < 0) throw new IOException("negative chunk size");
            if (size == 0) break;
            byte[] data = in.readNBytes(size);
            if (data.length != size) throw new EOFException("chunk truncated");
            out.write(data);
            if (!line(in).isEmpty()) throw new IOException("missing CRLF after chunk");
        }
        while (!line(in).isEmpty()) {
            // skip trailer headers
        }
        return out.toByteArray();
    }

    private static String line(InputStream in) throws IOException {
        StringBuilder sb = new StringBuilder();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\n') {
                int n = sb.length();
                if (n > 0 && sb.charAt(n - 1) == '\r') sb.setLength(n - 1);
                return sb.toString();
            }
            if (sb.length() > 4096) throw new IOException("line too long");
            sb.append((char) b);
        }
        throw new EOFException("unexpected end of stream");
    }
}
```

```java tests
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

class Main {
    static String run(String wire) throws IOException {
        return new String(Chunked.readChunked(new ByteArrayInputStream(wire.getBytes(StandardCharsets.ISO_8859_1))), StandardCharsets.ISO_8859_1);
    }

    public static void main(String[] args) {
        Check.eq("two chunks", () -> run("4\r\nWiki\r\n6\r\npedia \r\n0\r\n\r\n"), "Wikipedia ");
        Check.eq("hex sizes", () -> run("a\r\n0123456789\r\n0\r\n\r\n"), "0123456789");
        Check.eq("extensions ignored", () -> run("3;name=x\r\nabc\r\n0\r\n\r\n"), "abc");
        Check.eq("trailers skipped", () -> run("2\r\nhi\r\n0\r\nX-Checksum: 1\r\n\r\n"), "hi");
        Check.eq("empty body", () -> run("0\r\n\r\n"), "");
        Check.eq("bytes may contain CRLF", () -> run("4\r\na\r\nb\r\n0\r\n\r\n"), "a\r\nb");
        Check.throwsEx("truncated", RuntimeException.class, () -> { try { run("5\r\nab"); } catch (IOException e) { throw new RuntimeException(e); } });
        Check.throwsEx("missing CRLF", RuntimeException.class, () -> { try { run("2\r\nhiX\r\n0\r\n\r\n"); } catch (IOException e) { throw new RuntimeException(e); } });
        Check.done();
    }
}
```

**Line by line.** Each round reads a size line, strips any `;extension`, and parses hexadecimal. Size `0` ends the data. The chunk's bytes are read with `readNBytes`, never line by line, because chunk data is arbitrary bytes that may contain `\r\n` (the sixth test). After the data there must be an empty line (the CRLF); otherwise the size was wrong and we stop rather than mis-parse the rest of the connection. Trailer headers, rarely used, are skipped until the blank line.
:::

## 26.5 The HTTP client

`java.net.http.HttpClient` (Java 11+) speaks HTTP/1.1 and HTTP/2, synchronously or asynchronously.

```java norun
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

class ClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)               // falls back to 1.1 if the server can't
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NORMAL)      // not from https to http
                .build();                                         // reuse ONE client: it pools connections

        // Synchronous GET
        HttpRequest get = HttpRequest.newBuilder(URI.create("https://httpbin.org/get?x=1"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))                   // per-request timeout, until headers arrive
                .build();
        HttpResponse<String> resp = client.send(get, HttpResponse.BodyHandlers.ofString());
        System.out.println(resp.statusCode() + " " + resp.version() + " " + resp.headers().firstValue("content-type").orElse("?"));
        System.out.println(resp.body());

        // POST a JSON body
        HttpRequest post = HttpRequest.newBuilder(URI.create("https://httpbin.org/post"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString("{\"title\":\"Buy milk\"}"))
                .build();
        System.out.println(client.send(post, HttpResponse.BodyHandlers.ofString()).statusCode());

        // Asynchronous fan-out: three requests in parallel over one HTTP/2 connection
        List<CompletableFuture<Integer>> calls = List.of("/delay/1", "/delay/1", "/status/418").stream()
                .map(p -> HttpRequest.newBuilder(URI.create("https://httpbin.org" + p)).build())
                .map(r -> client.sendAsync(r, HttpResponse.BodyHandlers.discarding()).thenApply(HttpResponse::statusCode))
                .toList();
        System.out.println(calls.stream().map(CompletableFuture::join).toList());   // about 1 s, not 2
    }
}
```

**Facts to remember.**

- A response with status 404 or 500 is **not an exception**: `send` returns it, and you must check `statusCode()`. Exceptions mean the exchange itself failed (`HttpConnectTimeoutException`, `HttpTimeoutException`, `ConnectException`, `IOException`).
- `BodyHandlers` choose what the body becomes: `ofString`, `ofByteArray`, `ofFile(path)` (stream to disk), `ofInputStream` (stream it yourself), `ofLines`, `discarding`.
- From a virtual thread, the blocking `send` is just as scalable as `sendAsync`, and much easier to read.
- **HTTP/2** multiplexes many requests over one TCP connection as interleaved binary frames, compresses headers (HPACK), and removes HTTP/1.1's head-of-line blocking at the HTTP level. **HTTP/3** runs on QUIC over UDP (not supported by the JDK client as of Java 25).

## 26.6 The built-in HTTP server

The JDK includes a small HTTP server in the `jdk.httpserver` module. It's fine for tools, tests, prototypes and internal endpoints; `jwebserver` (Java 18+) is a command-line static file server built on it.

```java norun
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

class NotesServer {
    static final Map<Integer, String> notes = new ConcurrentHashMap<>();
    static final AtomicInteger ids = new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 8080), 0);
        server.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        server.createContext("/notes", NotesServer::notes);
        server.start();
        System.out.println("try: curl -i -d 'Buy milk' localhost:8080/notes ; curl -i localhost:8080/notes/1");
    }

    static void notes(HttpExchange ex) throws IOException {
        try (ex) {
            String path = ex.getRequestURI().getPath();                    // "/notes" or "/notes/7"
            String method = ex.getRequestMethod();
            if (method.equals("POST") && path.equals("/notes")) {
                String body = new String(ex.getRequestBody().readNBytes(10_000), StandardCharsets.UTF_8);
                int id = ids.incrementAndGet();
                notes.put(id, body);
                ex.getResponseHeaders().set("Location", "/notes/" + id);
                send(ex, 201, "{\"id\":" + id + "}");
            } else if (method.equals("GET") && path.matches("/notes/\\d+")) {
                String note = notes.get(Integer.parseInt(path.substring(7)));
                if (note == null) send(ex, 404, "{\"error\":\"not found\"}");
                else send(ex, 200, "{\"text\":\"" + note.replace("\"", "\\\"") + "\"}");
            } else {
                send(ex, 405, "{\"error\":\"method not allowed\"}");
            }
        }
    }

    static void send(HttpExchange ex, int status, String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(status, bytes.length);                      // length -1 = no body, 0 = chunked
        ex.getResponseBody().write(bytes);
    }
}
```

(The JSON here is built by hand for brevity; in real code use a library such as Jackson, or the mapper from Module 25, so that escaping is always right.)

**REST in brief.** Model the API as **resources** named by nouns (`/notes`, `/notes/7`, `/users/3/notes`), act on them with the HTTP methods, answer with meaningful status codes (201 with `Location` after creating, 404, 409 for conflicts, 422 for invalid data), version the API (`/v1/...` or a header), and paginate collections (`?limit=50&cursor=...`). Return a consistent error body, such as RFC 9457 problem details (`{"type":..., "title":..., "status":..., "detail":...}`).

:::exercise A router with path parameters
Write class `Router` with `void add(String method, String pattern, Handler h)` and `String dispatch(String method, String path)`. Patterns are paths whose segments may be `{name}` parameters, e.g. `/users/{id}/notes/{nid}`. `Handler` is `interface Handler { String handle(Map<String, String> params); }`. `dispatch` calls the first registered route whose method and pattern match (same number of segments, literals equal, parameters match any non-empty segment) and returns its result. If some pattern matches the path but not with this method, return `"405"`; if none matches, `"404"`. Ignore a trailing slash (`/users/` = `/users`).

```java starter
import java.util.Map;

interface Handler { String handle(Map<String, String> params); }

class Router {
    void add(String method, String pattern, Handler h) {
    }

    String dispatch(String method, String path) {
        return "404";
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

interface Handler { String handle(Map<String, String> params); }

class Router {
    private record Route(String method, String[] segments, Handler handler) {}

    private final List<Route> routes = new ArrayList<>();

    void add(String method, String pattern, Handler h) {
        routes.add(new Route(method, split(pattern), h));
    }

    String dispatch(String method, String path) {
        String[] parts = split(path);
        boolean pathMatched = false;
        for (Route r : routes) {
            Map<String, String> params = match(r.segments(), parts);
            if (params == null) continue;
            if (!r.method().equals(method)) {
                pathMatched = true;
                continue;
            }
            return r.handler().handle(params);
        }
        return pathMatched ? "405" : "404";
    }

    private static Map<String, String> match(String[] pattern, String[] parts) {
        if (pattern.length != parts.length) return null;
        Map<String, String> params = new HashMap<>();
        for (int i = 0; i < pattern.length; i++) {
            String p = pattern[i];
            if (p.startsWith("{") && p.endsWith("}")) {
                if (parts[i].isEmpty()) return null;
                params.put(p.substring(1, p.length() - 1), parts[i]);
            } else if (!p.equals(parts[i])) {
                return null;
            }
        }
        return params;
    }

    private static String[] split(String path) {
        String trimmed = path.replaceAll("^/+|/+$", "");
        return trimmed.isEmpty() ? new String[0] : trimmed.split("/", -1);
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Router r = new Router();
        r.add("GET", "/", p -> "home");
        r.add("GET", "/users", p -> "list");
        r.add("POST", "/users", p -> "create");
        r.add("GET", "/users/me", p -> "self");
        r.add("GET", "/users/{id}", p -> "user " + p.get("id"));
        r.add("GET", "/users/{id}/notes/{nid}", p -> "note " + p.get("nid") + " of " + p.get("id"));

        Check.eq("root", () -> r.dispatch("GET", "/"), "home");
        Check.eq("literal", () -> r.dispatch("GET", "/users"), "list");
        Check.eq("method selects route", () -> r.dispatch("POST", "/users"), "create");
        Check.eq("first match wins", () -> r.dispatch("GET", "/users/me"), "self");
        Check.eq("parameter", () -> r.dispatch("GET", "/users/42"), "user 42");
        Check.eq("two parameters", () -> r.dispatch("GET", "/users/7/notes/3"), "note 3 of 7");
        Check.eq("trailing slash", () -> r.dispatch("GET", "/users/"), "list");
        Check.eq("405", () -> r.dispatch("DELETE", "/users/42"), "405");
        Check.eq("404 wrong length", () -> r.dispatch("GET", "/users/7/notes"), "404");
        Check.eq("404 empty parameter", () -> r.dispatch("GET", "/users//notes/3"), "404");
        Check.eq("404 unknown", () -> r.dispatch("GET", "/admin"), "404");
        Check.done();
    }
}
```

**Line by line.** Patterns are split into segments once, when registered. Matching compares segment by segment: a `{name}` segment captures the corresponding piece of the path, anything else must be equal. Routes are tried in registration order, so specific routes (`/users/me`) must be added before general ones (`/users/{id}`); real routers sort literals before parameters automatically. Remembering that **some** route matched the path lets us return 405 instead of 404, which tells the client the resource exists but not that operation. `split("/", -1)` keeps empty segments, so `/users//notes/3` doesn't silently match.
:::

## 26.7 Failing well: timeouts, retries and rate limits

Networks fail in partial, ambiguous ways. A call that times out may have failed, or may have succeeded with the response lost. Production code needs three habits.

**1. Timeouts everywhere.** Connect timeout, read or request timeout, and an overall **deadline** for the whole operation including retries. A service without timeouts turns a slow dependency into a full outage, as every thread waits.

**2. Retries, but carefully.**

- Retry only **transient** failures: connection errors, timeouts, 429, 502, 503, 504. Never retry 400 or 404: they'll fail again.
- Retry only **idempotent** operations, or make them idempotent: a client-generated **idempotency key** header lets the server recognise a repeated POST and return the first result instead of charging a card twice.
- **Back off exponentially** (100 ms, 200 ms, 400 ms, …) up to a cap, and add **jitter** (randomness), so thousands of clients that failed together don't retry together and knock the server over again ("thundering herd"). Honour a `Retry-After` header.
- Cap the attempts and respect the overall deadline.

**3. Limit load.** A server protects itself with **rate limits** (429 when exceeded), bounded queues and **circuit breakers** (stop calling a dependency that keeps failing, try again after a pause).

The token bucket is the standard rate limiter: a bucket holds up to `capacity` tokens and refills at `rate` tokens per second; each request takes one token or is rejected. It allows short bursts up to `capacity` while enforcing the long-run average rate.

```java
import java.util.function.LongSupplier;

class Main {
    static final class TokenBucket {
        private final double capacity, perNano;
        private final LongSupplier clock;
        private double tokens;
        private long last;

        TokenBucket(double capacity, double perSecond, LongSupplier nanoClock) {
            this.capacity = capacity;
            this.perNano = perSecond / 1e9;
            this.clock = nanoClock;
            this.tokens = capacity;
            this.last = nanoClock.getAsLong();
        }

        synchronized boolean tryAcquire() {
            long now = clock.getAsLong();
            tokens = Math.min(capacity, tokens + (now - last) * perNano);   // refill for the time elapsed
            last = now;
            if (tokens >= 1) {
                tokens -= 1;
                return true;
            }
            return false;
        }
    }

    public static void main(String[] args) {
        long[] fakeNow = {0};                                  // a controllable clock makes the test deterministic
        TokenBucket b = new TokenBucket(5, 2, () -> fakeNow[0]);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 8; i++) sb.append(b.tryAcquire() ? 'Y' : 'n');
        System.out.println("burst of 8 at t=0:     " + sb);
        fakeNow[0] = 1_000_000_000L;                           // one second later: 2 tokens refilled
        sb.setLength(0);
        for (int i = 0; i < 4; i++) sb.append(b.tryAcquire() ? 'Y' : 'n');
        System.out.println("4 more at t=1 s:       " + sb);
        fakeNow[0] = 60_000_000_000L;                          // a long idle period: capped at capacity
        sb.setLength(0);
        for (int i = 0; i < 8; i++) sb.append(b.tryAcquire() ? 'Y' : 'n');
        System.out.println("burst of 8 at t=60 s:  " + sb);
    }
}
```

Injecting the clock (a `LongSupplier` instead of calling `System.nanoTime()` directly) is what makes time-dependent code testable: the test moves time forward instantly.

:::exercise Retry with exponential backoff
Write class `Retry` with `static <T> T call(Callable<T> op, int maxAttempts, long baseDelayMs, long maxDelayMs, Predicate<Exception> retryable, LongConsumer sleeper) throws Exception`. It calls `op`; on an exception that `retryable` accepts, and if attempts remain, it sleeps (by calling `sleeper.accept(ms)`) for `min(maxDelayMs, baseDelayMs * 2^(attempt-1))` milliseconds, where `attempt` is the number of the attempt that just failed (1, 2, …), and tries again. It rethrows the last exception when attempts run out, and rethrows a non-retryable exception immediately. (No jitter here, so the tests are deterministic; the walkthrough shows how to add it.)

```java starter
import java.util.concurrent.Callable;
import java.util.function.LongConsumer;
import java.util.function.Predicate;

class Retry {
    static <T> T call(Callable<T> op, int maxAttempts, long baseDelayMs, long maxDelayMs,
                      Predicate<Exception> retryable, LongConsumer sleeper) throws Exception {
        return op.call();
    }
}
```

```java solution
import java.util.concurrent.Callable;
import java.util.function.LongConsumer;
import java.util.function.Predicate;

class Retry {
    static <T> T call(Callable<T> op, int maxAttempts, long baseDelayMs, long maxDelayMs,
                      Predicate<Exception> retryable, LongConsumer sleeper) throws Exception {
        if (maxAttempts < 1) throw new IllegalArgumentException("maxAttempts must be at least 1");
        for (int attempt = 1; ; attempt++) {
            try {
                return op.call();
            } catch (Exception e) {
                if (!retryable.test(e) || attempt >= maxAttempts) throw e;
                int shift = Math.min(attempt - 1, 30);                    // avoid overflowing the shift
                long delay = Math.min(maxDelayMs, baseDelayMs << shift);
                sleeper.accept(delay);
            }
        }
    }
}
```

```java tests
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;

class Main {
    static List<Long> sleeps = new ArrayList<>();
    static int calls;

    static Callable<String> failing(int failures, Exception ex) {
        calls = 0;
        return () -> {
            calls++;
            if (calls <= failures) throw ex;
            return "ok after " + calls;
        };
    }

    static Object run(int failures, Exception ex, int max) {
        sleeps.clear();
        try {
            return Retry.call(failing(failures, ex), max, 100, 1000, e -> e instanceof IOException, sleeps::add);
        } catch (Exception e) {
            return e.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) {
        Check.eq("succeeds first time", () -> run(0, new IOException(), 5), "ok after 1");
        Check.eq("no sleep when successful", () -> sleeps.size(), 0);
        Check.eq("recovers after failures", () -> run(3, new IOException(), 5), "ok after 4");
        Check.eq("exponential delays", () -> sleeps, List.of(100L, 200L, 400L));
        Check.eq("gives up", () -> run(10, new IOException(), 6), "IOException");
        Check.eq("delays capped", () -> sleeps, List.of(100L, 200L, 400L, 800L, 1000L));
        Check.eq("attempts counted", () -> calls, 6);
        Check.eq("non-retryable thrown at once", () -> run(10, new IllegalStateException(), 5), "IllegalStateException");
        Check.eq("only one call", () -> calls, 1);
        Check.done();
    }
}
```

**Line by line.** The loop counts attempts from 1. A success returns at once. A failure is rethrown if it isn't retryable or if this was the last allowed attempt; otherwise the delay doubles each time (`base << (attempt - 1)`) and is capped at `maxDelayMs`. The shift is limited to 30 so a large attempt count can't overflow into a negative delay. Passing the sleeper in (rather than calling `Thread.sleep`) makes the test instantaneous and lets it check the exact schedule.

**Adding jitter.** In production use "full jitter": sleep a random time between 0 and the computed delay, `ThreadLocalRandom.current().nextLong(delay + 1)`. It spreads retries out completely while keeping the same average growth. Also stop when an overall deadline would be exceeded, and honour a server's `Retry-After`.
:::

:::quiz multi
Which operations is it safe to retry automatically after a timeout, without any extra mechanism?
- [x] `GET /orders/17`
- [x] `PUT /users/3/email` with the new address in the body
- [ ] `POST /payments` charging a card
- [x] `DELETE /sessions/abc`
- [ ] `POST /orders` without an idempotency key
> GET, PUT and DELETE are idempotent: repeating them leaves the server in the same state. A timed-out POST may have succeeded, so retrying could create a second payment or order; an idempotency key lets the server detect the repeat.
:::

## 26.8 TLS in outline

**TLS** (the S in HTTPS) encrypts and authenticates a TCP connection. In the handshake, the server presents a **certificate**: its public key and name, signed by a certificate authority (CA) that the client trusts. The client checks the signature chain up to a root in its **trust store**, checks that the name matches the host it meant to reach, and then both sides agree on symmetric keys. TLS 1.3 needs a single round trip for this.

In Java, `HttpClient` and `HttpsURLConnection` do all of this automatically using the JDK's trust store (`$JAVA_HOME/lib/security/cacerts`). The rules:

- **Never disable certificate or host-name verification** ("trust all" `TrustManager`s copied from the internet). It makes the encryption worthless against anyone in the middle.
- For a private CA (a company network, a test environment), add its certificate to a custom trust store (`keytool -importcert`) and pass it with `-Djavax.net.ssl.trustStore=...` or an `SSLContext`.
- A server needs a **key store** with its private key and certificate chain. In practice, TLS is usually terminated by a reverse proxy or load balancer (nginx, Envoy, a cloud load balancer), and the Java service speaks plain HTTP behind it.

## Challenge questions

**1.** A colleague's server reads a request with `in.read(buffer)` once and parses the result. It works on their laptop but fails randomly in production. Why?

:::answer Answer
TCP is a byte stream with no message boundaries, and one `read` returns whatever bytes have arrived so far, which may be part of a request (a large body split over several packets, a slow client, a proxy that forwards in pieces) or more than one request (pipelining, keep-alive). On localhost everything usually arrives at once, hiding the bug. The fix is to read according to the protocol: lines until the empty line for headers, then exactly `Content-Length` bytes with a loop such as `readNBytes`, keeping any extra bytes for the next request.
:::

**2.** Why should an HTTP client library reuse one `HttpClient` (or connection pool) for the whole application instead of creating one per request?

:::answer Answer
Opening a connection costs a TCP handshake (one round trip) and, for HTTPS, a TLS handshake (one more round trip and expensive public-key cryptography), plus slow start while TCP learns the bandwidth. A shared client keeps connections alive and reuses them (keep-alive in HTTP/1.1, multiplexing in HTTP/2), so later requests skip all of that. Each `HttpClient` also owns threads and selectors; creating many leaks resources and can exhaust ephemeral ports with connections in `TIME_WAIT`.
:::

**3.** Your service calls a dependency with a 10-second timeout and 3 retries. The dependency becomes slow. What happens to your service, and what would you change?

:::answer Answer
Each incoming request now waits up to about 40 seconds (four attempts), and the retries **triple** the load on the already struggling dependency. Requests pile up, holding threads, connections and memory, until your service also fails, and the outage cascades to its callers. Better: a short timeout based on the dependency's normal latency (e.g. its 99th percentile times a margin); an overall deadline that caps retries; few retries with exponential backoff and jitter; a **circuit breaker** that fails fast while the dependency is unhealthy; a bounded number of concurrent calls (a bulkhead, e.g. a `Semaphore`); and a fallback (cached or degraded response) where possible.
:::

## Module project: an HTTP/1.1 server from raw bytes

**Goal.** Write `MiniHttp`, a small but correct HTTP/1.1 server core, without the JDK's `HttpServer`:

- a parser for requests from an `InputStream`: request line, case-insensitive headers, `Content-Length` bodies, with limits (line length, header count, body size) and proper `400`/`413`/`431` errors;
- a `Response` type and a writer that produces a valid response with `Content-Length`, `Content-Type` and `Connection` headers;
- a router with path parameters and query parameters (reuse your exercises), returning `404` and `405` (with an `Allow` header);
- **keep-alive**: serve several requests on one connection until the client sends `Connection: close` or the stream ends;
- error handling: a handler that throws produces a `500` without killing the connection loop;
- `serve(InputStream, OutputStream)` that handles one connection, so the **whole server is tested in memory**; and a `main` that would bind a real `ServerSocket` and run `serve` on a virtual thread per connection.

:::answer Full solution with line-by-line explanation
```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class MiniHttp {
    static final int MAX_LINE = 8192, MAX_HEADERS = 100, MAX_BODY = 1 << 20;

    record Request(String method, String path, Map<String, String> query, Map<String, String> headers,
                   Map<String, String> params, byte[] body) {
        String text() { return new String(body, StandardCharsets.UTF_8); }
        Request withParams(Map<String, String> p) { return new Request(method, path, query, headers, p, body); }
    }

    record Response(int status, String contentType, byte[] body, Map<String, String> headers) {
        static Response text(int status, String s) {
            return new Response(status, "text/plain; charset=utf-8", s.getBytes(StandardCharsets.UTF_8), Map.of());
        }
        static Response json(int status, String s) {
            return new Response(status, "application/json; charset=utf-8", s.getBytes(StandardCharsets.UTF_8), Map.of());
        }
        Response header(String name, String value) {
            Map<String, String> h = new LinkedHashMap<>(headers);
            h.put(name, value);
            return new Response(status, contentType, body, h);
        }
    }

    interface Handler { Response handle(Request r) throws Exception; }

    /** An error that maps directly to an HTTP status. */
    static final class HttpError extends Exception {
        final int status;
        HttpError(int status, String message) { super(message); this.status = status; }
    }

    // ---------- routing ----------
    private record Route(String method, String[] segments, Handler handler) {}
    private final List<Route> routes = new ArrayList<>();

    MiniHttp route(String method, String pattern, Handler h) {
        routes.add(new Route(method, segments(pattern), h));
        return this;
    }

    private static String[] segments(String path) {
        String t = path.replaceAll("^/+|/+$", "");
        return t.isEmpty() ? new String[0] : t.split("/", -1);
    }

    Response dispatch(Request req) {
        String[] parts = segments(req.path());
        Set<String> allowed = new LinkedHashSet<>();
        for (Route r : routes) {
            Map<String, String> params = match(r.segments(), parts);
            if (params == null) continue;
            if (!r.method().equals(req.method())) {
                allowed.add(r.method());
                continue;
            }
            try {
                return r.handler().handle(req.withParams(params));
            } catch (HttpError e) {
                return Response.json(e.status, "{\"error\":\"" + e.getMessage() + "\"}");
            } catch (Exception e) {
                return Response.json(500, "{\"error\":\"internal server error\"}");
            }
        }
        if (!allowed.isEmpty()) return Response.json(405, "{\"error\":\"method not allowed\"}").header("Allow", String.join(", ", allowed));
        return Response.json(404, "{\"error\":\"not found\"}");
    }

    private static Map<String, String> match(String[] pattern, String[] parts) {
        if (pattern.length != parts.length) return null;
        Map<String, String> params = new LinkedHashMap<>();
        for (int i = 0; i < pattern.length; i++) {
            String p = pattern[i];
            if (p.startsWith("{") && p.endsWith("}")) {
                if (parts[i].isEmpty()) return null;
                params.put(p.substring(1, p.length() - 1), decode(parts[i]));
            } else if (!p.equals(parts[i])) {
                return null;
            }
        }
        return params;
    }

    // ---------- parsing ----------
    static String readLine(InputStream in) throws IOException, HttpError {
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\n') {
                byte[] bytes = buf.toByteArray();
                int n = bytes.length > 0 && bytes[bytes.length - 1] == '\r' ? bytes.length - 1 : bytes.length;
                return new String(bytes, 0, n, StandardCharsets.ISO_8859_1);
            }
            if (buf.size() >= MAX_LINE) throw new HttpError(431, "header line too long");
            buf.write(b);
        }
        if (buf.size() == 0) return null;
        throw new HttpError(400, "unexpected end of request");
    }

    /** readLine for client code: errors become IOException. */
    static String readLine0(InputStream in) throws IOException {
        try {
            return readLine(in);
        } catch (HttpError e) {
            throw new IOException(e.getMessage());
        }
    }

    static Request parse(InputStream in) throws IOException, HttpError {
        String start = readLine(in);
        while (start != null && start.isEmpty()) start = readLine(in);      // tolerate stray CRLFs between requests
        if (start == null) return null;
        String[] parts = start.split(" ");
        if (parts.length != 3 || !parts[2].equals("HTTP/1.1") && !parts[2].equals("HTTP/1.0")) {
            throw new HttpError(400, "bad request line");
        }
        Map<String, String> headers = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        headers.put("X-Http-Version", parts[2]);
        String line;
        int count = 0;
        while (!(line = requireLine(in)).isEmpty()) {
            if (++count > MAX_HEADERS) throw new HttpError(431, "too many headers");
            int colon = line.indexOf(':');
            if (colon <= 0) throw new HttpError(400, "bad header");
            String name = line.substring(0, colon).trim(), value = line.substring(colon + 1).trim();
            headers.merge(name, value, (a, b) -> a + ", " + b);              // repeated headers combine
        }
        if (headers.containsKey("Transfer-Encoding")) throw new HttpError(501, "chunked requests not supported");
        long length;
        try {
            length = Long.parseLong(headers.getOrDefault("Content-Length", "0"));
        } catch (NumberFormatException e) {
            throw new HttpError(400, "bad content length");
        }
        if (length < 0) throw new HttpError(400, "bad content length");
        if (length > MAX_BODY) throw new HttpError(413, "body too large");
        byte[] body = in.readNBytes((int) length);
        if (body.length != length) throw new HttpError(400, "body truncated");

        String target = parts[1];
        int q = target.indexOf('?');
        String path = q < 0 ? target : target.substring(0, q);
        Map<String, String> query = new LinkedHashMap<>();
        if (q >= 0) {
            for (String piece : target.substring(q + 1).split("&")) {
                if (piece.isEmpty()) continue;
                int eq = piece.indexOf('=');
                query.putIfAbsent(decode(eq < 0 ? piece : piece.substring(0, eq)), eq < 0 ? "" : decode(piece.substring(eq + 1)));
            }
        }
        return new Request(parts[0], path, query, headers, Map.of(), body);
    }

    private static String requireLine(InputStream in) throws IOException, HttpError {
        String l = readLine(in);
        if (l == null) throw new HttpError(400, "unexpected end of headers");
        return l;
    }

    private static String decode(String s) {
        return URLDecoder.decode(s, StandardCharsets.UTF_8);
    }

    // ---------- writing ----------
    static final Map<Integer, String> REASONS = Map.ofEntries(
            Map.entry(200, "OK"), Map.entry(201, "Created"), Map.entry(204, "No Content"),
            Map.entry(400, "Bad Request"), Map.entry(404, "Not Found"), Map.entry(405, "Method Not Allowed"),
            Map.entry(413, "Content Too Large"), Map.entry(431, "Request Header Fields Too Large"),
            Map.entry(500, "Internal Server Error"), Map.entry(501, "Not Implemented"));

    static void write(OutputStream out, Response r, boolean keepAlive) throws IOException {
        StringBuilder head = new StringBuilder();
        head.append("HTTP/1.1 ").append(r.status()).append(' ').append(REASONS.getOrDefault(r.status(), "Status")).append("\r\n");
        head.append("Content-Type: ").append(r.contentType()).append("\r\n");
        head.append("Content-Length: ").append(r.body().length).append("\r\n");
        head.append("Connection: ").append(keepAlive ? "keep-alive" : "close").append("\r\n");
        r.headers().forEach((k, v) -> head.append(k).append(": ").append(v).append("\r\n"));
        head.append("\r\n");
        out.write(head.toString().getBytes(StandardCharsets.ISO_8859_1));
        out.write(r.body());
        out.flush();
    }

    // ---------- one connection ----------
    void serve(InputStream in, OutputStream out) throws IOException {
        while (true) {
            Request req;
            try {
                req = parse(in);
            } catch (HttpError e) {
                write(out, Response.json(e.status, "{\"error\":\"" + e.getMessage() + "\"}"), false);
                return;                                                     // stream state unknown: close
            }
            if (req == null) return;                                        // client closed cleanly
            boolean keepAlive = req.headers().get("X-Http-Version").equals("HTTP/1.1")
                    ? !"close".equalsIgnoreCase(req.headers().get("Connection"))
                    : "keep-alive".equalsIgnoreCase(req.headers().get("Connection"));
            write(out, dispatch(req), keepAlive);
            if (!keepAlive) return;
        }
    }
}

class Main {
    static final Map<Integer, String> notes = new ConcurrentHashMap<>();
    static final AtomicInteger ids = new AtomicInteger();

    static MiniHttp app() {
        return new MiniHttp()
                .route("GET", "/hello", r -> MiniHttp.Response.text(200, "Hello, " + r.query().getOrDefault("name", "world") + "!"))
                .route("POST", "/notes", r -> {
                    if (r.body().length == 0) throw new MiniHttp.HttpError(400, "empty note");
                    int id = ids.incrementAndGet();
                    notes.put(id, r.text());
                    return MiniHttp.Response.json(201, "{\"id\":" + id + "}").header("Location", "/notes/" + id);
                })
                .route("GET", "/notes/{id}", r -> {
                    String note = notes.get(Integer.parseInt(r.params().get("id")));
                    if (note == null) throw new MiniHttp.HttpError(404, "no such note");
                    return MiniHttp.Response.text(200, note);
                })
                .route("DELETE", "/notes/{id}", r -> notes.remove(Integer.parseInt(r.params().get("id"))) == null
                        ? MiniHttp.Response.json(404, "{\"error\":\"no such note\"}")
                        : new MiniHttp.Response(204, "text/plain", new byte[0], Map.of()))
                .route("GET", "/boom", r -> { throw new IllegalStateException("bug"); });
    }

    static String exchange(MiniHttp server, String wire) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        server.serve(new ByteArrayInputStream(wire.getBytes(StandardCharsets.UTF_8)), out);
        return out.toString(StandardCharsets.UTF_8);
    }

    // A tiny client-side reader: splits the byte stream into responses using Content-Length.
    static void show(String title, String responses) throws IOException {
        System.out.println("=== " + title);
        InputStream in = new ByteArrayInputStream(responses.getBytes(StandardCharsets.UTF_8));
        String status;
        while ((status = MiniHttp.readLine0(in)) != null) {
            Map<String, String> h = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
            String line;
            while (!(line = MiniHttp.readLine0(in)).isEmpty()) {
                int c = line.indexOf(':');
                h.put(line.substring(0, c), line.substring(c + 1).trim());
            }
            String body = new String(in.readNBytes(Integer.parseInt(h.get("Content-Length"))), StandardCharsets.UTF_8);
            System.out.println("  " + status + " [" + h.get("Connection") + "]"
                    + (h.containsKey("Location") ? " Location=" + h.get("Location") : "")
                    + (h.containsKey("Allow") ? " Allow=" + h.get("Allow") : "")
                    + (body.isEmpty() ? "" : "  " + body));
        }
    }

    public static void main(String[] args) throws IOException {
        MiniHttp server = app();
        String note = "Buy milk \u2615";
        int len = note.getBytes(StandardCharsets.UTF_8).length;

        show("keep-alive: four requests on one connection", exchange(server,
                "GET /hello?name=Ada%20Lovelace HTTP/1.1\r\nHost: x\r\n\r\n"
                + "POST /notes HTTP/1.1\r\nHost: x\r\nContent-Length: " + len + "\r\n\r\n" + note
                + "GET /notes/1 HTTP/1.1\r\nHost: x\r\n\r\n"
                + "DELETE /notes/1 HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
                + "GET /never-read HTTP/1.1\r\n\r\n"));

        show("errors keep the connection usable", exchange(server,
                "GET /nope HTTP/1.1\r\n\r\n"
                + "PUT /notes/1 HTTP/1.1\r\nContent-Length: 0\r\n\r\n"
                + "GET /boom HTTP/1.1\r\n\r\n"
                + "GET /notes/99 HTTP/1.1\r\nConnection: close\r\n\r\n"));

        show("malformed request closes the connection", exchange(server, "HELLO\r\n\r\nGET /hello HTTP/1.1\r\n\r\n"));
        show("oversized body", exchange(server, "POST /notes HTTP/1.1\r\nContent-Length: 999999999\r\n\r\n"));
        show("HTTP/1.0 closes by default", exchange(server, "GET /hello HTTP/1.0\r\n\r\nGET /hello HTTP/1.0\r\n\r\n"));
    }
}
```

**Parsing.** `readLine` reads bytes up to `\n` and decodes them as ISO-8859-1, because header bytes aren't necessarily valid UTF-8; it enforces `MAX_LINE`, returning `431` for absurd lines. `parse` returns `null` only if the stream ends **between** requests (a clean close); ending inside a request is a `400`. Headers go into a case-insensitive map, with repeats merged by commas as the specification allows. The body is read with `readNBytes` exactly `Content-Length` bytes, after checking the size limit **before** allocating. Chunked request bodies are rejected with 501 to keep the project small (your `Chunked` exercise is how you would add them). The query string is split before decoding, as in the exercise.

**Errors as values.** `HttpError` carries a status, so deep code can say "this is a 404" by throwing, and the dispatcher turns it into a response. Any other exception becomes a generic `500` (never leak stack traces to clients), and the connection carries on, because the request was fully read. Parse errors are different: after a malformed request we don't know where the next one starts, so the server answers and **closes** the connection.

**Routing** reuses the router exercise, adding the `Allow` header listing the methods that do exist for that path (required by the specification for 405).

**Keep-alive.** `serve` loops over requests on one stream. HTTP/1.1 keeps the connection open unless the client says `Connection: close`; HTTP/1.0 closes unless it says `keep-alive`. Every response states `Content-Length`, which is what makes the client able to find the end of one response and the start of the next. In the first demo, the fifth request is never read, because the fourth asked to close.

**Testing in memory.** Because `serve` only needs an `InputStream` and an `OutputStream`, the demo drives the whole server with byte arrays: no ports, no threads, no flaky timing. The real server is a thin shell around it:

```java norun
import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.Executors;

class RealServer {
    public static void main(String[] args) throws IOException {
        MiniHttp app = Main.app();
        try (ServerSocket ss = new ServerSocket(8080, 512, InetAddress.getLoopbackAddress());
             var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            while (true) {
                Socket s = ss.accept();
                pool.submit(() -> {
                    try (s) {
                        s.setSoTimeout(15_000);               // idle keep-alive connections are closed
                        app.serve(s.getInputStream(), s.getOutputStream());
                    } catch (IOException e) {
                        // client vanished or timed out: nothing to do
                    }
                });
            }
        }
    }
}
```

Run it locally, then try `curl -v 'localhost:8080/hello?name=you'`, `curl -i -d 'tea' localhost:8080/notes`, and a load test with `HttpClient` from many virtual threads (or `wrk`/`hey`).

**Extensions.** Use your `Chunked` exercise to accept chunked request bodies and send chunked responses for streaming; add a `HEAD` handler that reuses `GET` without the body; add the token bucket per client IP, returning `429` with `Retry-After`; serve static files with `Content-Type` from the extension and `304 Not Modified` using `ETag`; plug in the JSON mapper from Module 25; measure requests per second with 1,000 concurrent keep-alive clients.
:::
