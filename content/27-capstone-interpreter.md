---
title: "Capstone: Building an Interpreter"
part: Part VI · Professional Java
focus: ★★★ Essential
time: 10 h
summary: How languages are implemented; scanning source text into tokens; grammars and recursive-descent parsing; operator precedence and associativity; abstract syntax trees as sealed records; evaluating with a pattern-matching tree walker; environments, scopes, closures and recursion; good error messages with line numbers; compiling to stack bytecode and running it on a virtual machine; constant folding; how real JVM languages (Kotlin, Groovy, Clojure, GraalVM Truffle) are built. Project: Jot, a complete small programming language with variables, control flow, first-class functions and closures, in about 500 lines of Java.
---

This module pulls the whole course together into one program: an interpreter for a small but real programming language. It uses sealed interfaces and records (Module 7), pattern matching, collections, exceptions, recursion and careful design, and it shows what the JVM itself does with your code (Module 20). Writing a language demystifies every language you'll ever use: after this, "how does a closure capture a variable?" or "why is `a - b - c` left-associative?" are questions you can answer by pointing at code you wrote.

## 27.1 The pipeline

Every language implementation is a pipeline of small, testable stages:

:::flow The stages of a language implementation
"let x = 2 * (3 + 4);" -> [lexer] -> tokens: LET IDENT(x) EQUAL NUMBER(2) STAR LPAREN … -> [parser] -> AST: Let(x, Binary(*, 2, Binary(+, 3, 4)))
AST -> [tree-walking interpreter] -> x = 14
AST -> [compiler] -> bytecode -> [virtual machine] -> x = 14
:::

- The **lexer** knows about characters: where numbers, names and strings start and end, and what to skip (spaces, comments).
- The **parser** knows about **grammar**: which token sequences are valid and how they nest. Its output, the **abstract syntax tree** (AST), keeps the structure and drops the punctuation: parentheses have done their job once the tree has the right shape.
- The **back end** gives the tree meaning: a **tree-walking interpreter** evaluates nodes directly; a **compiler** translates them into another language (bytecode, machine code, JavaScript).

`javac` is exactly this pipeline with a bytecode back end; the JVM is a VM with an interpreter and JIT compilers behind it.

## 27.2 Scanning

A lexer is a loop over characters with a position, looking at the current character to decide what kind of token starts there.

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    enum Type { NUMBER, IDENT, STRING, OP, EOF }
    record Token(Type type, String text, int line) {
        @Override public String toString() { return type == Type.EOF ? "EOF" : type + "(" + text + ")@" + line; }
    }

    static List<Token> scan(String src) {
        List<Token> out = new ArrayList<>();
        int i = 0, line = 1;
        while (i < src.length()) {
            char c = src.charAt(i);
            if (c == '\n') { line++; i++; }
            else if (Character.isWhitespace(c)) i++;
            else if (c == '/' && i + 1 < src.length() && src.charAt(i + 1) == '/') {      // comment to end of line
                while (i < src.length() && src.charAt(i) != '\n') i++;
            } else if (Character.isDigit(c)) {
                int start = i;
                while (i < src.length() && (Character.isDigit(src.charAt(i)) || src.charAt(i) == '.')) i++;
                out.add(new Token(Type.NUMBER, src.substring(start, i), line));
            } else if (Character.isLetter(c) || c == '_') {
                int start = i;
                while (i < src.length() && (Character.isLetterOrDigit(src.charAt(i)) || src.charAt(i) == '_')) i++;
                out.add(new Token(Type.IDENT, src.substring(start, i), line));
            } else if (c == '"') {
                int start = ++i;
                while (i < src.length() && src.charAt(i) != '"') i++;
                if (i >= src.length()) throw new IllegalArgumentException("line " + line + ": unterminated string");
                out.add(new Token(Type.STRING, src.substring(start, i++), line));
            } else {
                String two = i + 1 < src.length() ? src.substring(i, i + 2) : "";
                if (List.of("==", "!=", "<=", ">=").contains(two)) { out.add(new Token(Type.OP, two, line)); i += 2; }
                else if ("+-*/%=<>!(){},;".indexOf(c) >= 0) { out.add(new Token(Type.OP, String.valueOf(c), line)); i++; }
                else throw new IllegalArgumentException("line " + line + ": unexpected character '" + c + "'");
            }
        }
        out.add(new Token(Type.EOF, "", line));
        return out;
    }

    public static void main(String[] args) {
        String src = """
                let total = 0;   // running sum
                while (total <= 100) { total = total + 12.5; }
                print "done: " + total;
                """;
        scan(src).forEach(t -> System.out.print(t + " "));
        System.out.println();
        try {
            scan("let a = 3 # 4;");
        } catch (IllegalArgumentException e) {
            System.out.println("error: " + e.getMessage());
        }
    }
}
```

**Maximal munch.** When two tokens could start at the same place, the lexer takes the **longest**: `<=` is one token, not `<` then `=`, and `whileLoop` is one identifier, not the keyword `while` followed by `Loop`. That's why the two-character operators are checked first. Keywords are just identifiers that the parser treats specially (or the lexer can look them up in a set). Each token records its **line**, so later stages can report errors where they happened.

:::exercise Tokenise a calculator language
Write `static List<String> tokens(String src)` in class `Lexer` that returns tokens as strings: numbers as `"NUM:<text>"` (digits with at most one `.`; a second `.` ends the number, and since `.` can't start a token it is then an error), names as `"ID:<text>"` (a letter or `_`, then letters, digits or `_`), and the operators `+ - * / ^ ( ) , =` and `**` as `"OP:<text>"` (`**` is one token). Skip whitespace. Throw `IllegalArgumentException` with a message containing the 0-based **column** of any other character.

```java starter
import java.util.List;

class Lexer {
    static List<String> tokens(String src) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.List;

class Lexer {
    static List<String> tokens(String src) {
        List<String> out = new ArrayList<>();
        int i = 0;
        while (i < src.length()) {
            char c = src.charAt(i);
            if (Character.isWhitespace(c)) {
                i++;
            } else if (Character.isDigit(c)) {
                int start = i;
                boolean dot = false;
                while (i < src.length() && (Character.isDigit(src.charAt(i)) || src.charAt(i) == '.' && !dot)) {
                    if (src.charAt(i) == '.') dot = true;
                    i++;
                }
                out.add("NUM:" + src.substring(start, i));
            } else if (Character.isLetter(c) || c == '_') {
                int start = i;
                while (i < src.length() && (Character.isLetterOrDigit(src.charAt(i)) || src.charAt(i) == '_')) i++;
                out.add("ID:" + src.substring(start, i));
            } else if (src.startsWith("**", i)) {
                out.add("OP:**");
                i += 2;
            } else if ("+-*/^(),=".indexOf(c) >= 0) {
                out.add("OP:" + c);
                i++;
            } else {
                throw new IllegalArgumentException("unexpected '" + c + "' at column " + i);
            }
        }
        return out;
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("simple", () -> Lexer.tokens("x = 3.5*(y+1)"),
                List.of("ID:x", "OP:=", "NUM:3.5", "OP:*", "OP:(", "ID:y", "OP:+", "NUM:1", "OP:)"));
        Check.eq("maximal munch for **", () -> Lexer.tokens("2**3*4"), List.of("NUM:2", "OP:**", "NUM:3", "OP:*", "NUM:4"));
        Check.eq("identifiers with digits and _", () -> Lexer.tokens("max_2(a1, _b)"),
                List.of("ID:max_2", "OP:(", "ID:a1", "OP:,", "ID:_b", "OP:)"));
        Check.eq("decimal number", () -> Lexer.tokens("3.14"), List.of("NUM:3.14"));
        Check.ok("second dot is an error at column 3", () -> {
            try { Lexer.tokens("1.2.3"); return false; }
            catch (IllegalArgumentException e) { return e.getMessage().contains("3"); }
        });
        Check.eq("no spaces needed", () -> Lexer.tokens("a^-b"), List.of("ID:a", "OP:^", "OP:-", "ID:b"));
        Check.eq("empty", () -> Lexer.tokens("   "), List.of());
        Check.ok("column in error", () -> {
            try { Lexer.tokens("1 + $"); return false; }
            catch (IllegalArgumentException e) { return e.getMessage().contains("4"); }
        });
        Check.done();
    }
}
```

**Line by line.** The loop looks at one character and dispatches on its class. For numbers, a flag allows one `.`; a second dot stops the number, so `1.2.3` reads `NUM:1.2` and then fails on the stray `.` at column 3. Checking `startsWith("**", i)` before the single-character operators implements maximal munch. Reporting the position in the error is what lets a user find the mistake.
:::

## 27.3 Parsing: grammars and recursive descent

A **grammar** says which token sequences are valid. For arithmetic, written so that the structure encodes precedence:

```text
expression → term ( ("+" | "-") term )*
term       → unary ( ("*" | "/") unary )*
unary      → "-" unary | power
power      → primary ( "^" unary )?
primary    → NUMBER | "(" expression ")"
```

Each rule becomes one method; each method calls the methods for the rules it mentions. That's **recursive descent**. Lower rules bind tighter: `term` is inside `expression`, so `*` groups before `+`. Loops (`( … )*`) build **left-associative** chains, so `8 - 3 - 2` is `(8 - 3) - 2`; the recursion in `power` (its right side is `unary`, which can contain another power) makes `^` **right-associative**, so `2 ^ 3 ^ 2` is `2 ^ 9`.

The parser builds an AST from sealed records, and an evaluator walks it with a pattern-matching `switch`:

```java
import java.util.List;

class Main {
    sealed interface Expr permits Num, Neg, Bin {}
    record Num(double value) implements Expr {}
    record Neg(Expr operand) implements Expr {}
    record Bin(char op, Expr left, Expr right) implements Expr {}

    static final class Parser {
        private final String s;
        private int pos;
        Parser(String s) { this.s = s.replace(" ", ""); }

        Expr parse() {
            Expr e = expression();
            if (pos != s.length()) throw error("unexpected '" + s.charAt(pos) + "'");
            return e;
        }
        private Expr expression() {
            Expr left = term();
            while (peek() == '+' || peek() == '-') { char op = s.charAt(pos++); left = new Bin(op, left, term()); }
            return left;
        }
        private Expr term() {
            Expr left = unary();
            while (peek() == '*' || peek() == '/') { char op = s.charAt(pos++); left = new Bin(op, left, unary()); }
            return left;
        }
        private Expr unary() {
            if (peek() == '-') { pos++; return new Neg(unary()); }
            return power();
        }
        private Expr power() {
            Expr base = primary();
            if (peek() == '^') { pos++; return new Bin('^', base, unary()); }   // recursion → right-associative
            return base;
        }
        private Expr primary() {
            if (peek() == '(') {
                pos++;
                Expr e = expression();
                if (peek() != ')') throw error("expected ')'");
                pos++;
                return e;
            }
            int start = pos;
            while (Character.isDigit(peek()) || peek() == '.') pos++;
            if (start == pos) throw error(pos < s.length() ? "unexpected '" + s.charAt(pos) + "'" : "unexpected end");
            return new Num(Double.parseDouble(s.substring(start, pos)));
        }
        private char peek() { return pos < s.length() ? s.charAt(pos) : '\0'; }
        private IllegalArgumentException error(String msg) { return new IllegalArgumentException(msg + " at " + pos); }
    }

    static double eval(Expr e) {
        return switch (e) {
            case Num(double v) -> v;
            case Neg(Expr x) -> -eval(x);
            case Bin(char op, Expr l, Expr r) -> switch (op) {
                case '+' -> eval(l) + eval(r);
                case '-' -> eval(l) - eval(r);
                case '*' -> eval(l) * eval(r);
                case '/' -> eval(l) / eval(r);
                case '^' -> Math.pow(eval(l), eval(r));
                default -> throw new IllegalStateException("op " + op);
            };
        };
    }

    static String show(Expr e) {                      // fully parenthesised, to see the tree's shape
        return switch (e) {
            case Num(double v) -> v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
            case Neg(Expr x) -> "(-" + show(x) + ")";
            case Bin(char op, Expr l, Expr r) -> "(" + show(l) + " " + op + " " + show(r) + ")";
        };
    }

    public static void main(String[] args) {
        for (String src : List.of("1 + 2 * 3", "8 - 3 - 2", "2 ^ 3 ^ 2", "-2 ^ 2", "(1 + 2) * -(3 - 5) / 4", "2 * (3 + ", "4 4")) {
            try {
                Expr e = new Parser(src).parse();
                System.out.printf("%-26s %-32s = %s%n", src, show(e), eval(e));
            } catch (IllegalArgumentException ex) {
                System.out.printf("%-26s error: %s%n", src, ex.getMessage());
            }
        }
    }
}
```

**The AST as sealed records** is the ideal representation: records give immutable nodes with `equals` and `toString` for free (handy in tests), and the sealed interface lets the compiler check that `eval` and `show` handle every kind of node. Adding a new node type makes every unfinished `switch` a compile error, so nothing is forgotten (Module 7's "data-oriented programming").

:::note
**Precedence climbing.** With many operator levels, one method per level gets repetitive. **Precedence climbing** (also called a Pratt parser) uses one loop and a table of binding powers: parse a primary, then while the next operator binds more tightly than the current minimum, consume it and parse its right side with a higher minimum (the same minimum for right-associative operators). It's how most hand-written production parsers handle expressions, including `javac`'s.
:::

:::exercise An expression evaluator by precedence climbing
Write `static double eval(String expr)` in class `Calc` for `+ - * /` (left-associative), `^` (right-associative, binds tighter than unary minus on its left: `-2^2 = -4`, and its right operand may be negative: `2^-1 = 0.5`), unary minus, parentheses, decimal numbers and spaces, using precedence climbing: a method `parse(int minPrec)` that loops over binary operators. Throw `IllegalArgumentException` for any syntax error (unbalanced parentheses, missing operands, trailing junk).

```java starter
class Calc {
    static double eval(String expr) {
        return 0;
    }
}
```

```java solution
import java.util.Map;

class Calc {
    private static final Map<Character, Integer> PREC = Map.of('+', 1, '-', 1, '*', 2, '/', 2, '^', 3);

    private final String s;
    private int pos;

    private Calc(String s) { this.s = s.replace(" ", ""); }

    static double eval(String expr) {
        Calc c = new Calc(expr);
        double v = c.parse(1);
        if (c.pos != c.s.length()) throw new IllegalArgumentException("unexpected '" + c.s.charAt(c.pos) + "' at " + c.pos);
        return v;
    }

    private double parse(int minPrec) {
        double left = unary();
        while (pos < s.length() && PREC.containsKey(s.charAt(pos)) && PREC.get(s.charAt(pos)) >= minPrec) {
            char op = s.charAt(pos++);
            int p = PREC.get(op);
            double right = op == '^' ? parse(p) : parse(p + 1);        // right-assoc: same level; left-assoc: higher
            left = switch (op) {
                case '+' -> left + right;
                case '-' -> left - right;
                case '*' -> left * right;
                case '/' -> left / right;
                default -> Math.pow(left, right);
            };
        }
        return left;
    }

    private double unary() {
        if (pos < s.length() && s.charAt(pos) == '-') {
            pos++;
            return -parse(3);                                           // -2^2 = -(2^2)
        }
        return primary();
    }

    private double primary() {
        if (pos < s.length() && s.charAt(pos) == '(') {
            pos++;
            double v = parse(1);
            if (pos >= s.length() || s.charAt(pos) != ')') throw new IllegalArgumentException("expected ')' at " + pos);
            pos++;
            return v;
        }
        int start = pos;
        while (pos < s.length() && (Character.isDigit(s.charAt(pos)) || s.charAt(pos) == '.')) pos++;
        if (start == pos) throw new IllegalArgumentException("expected a number at " + pos);
        try {
            return Double.parseDouble(s.substring(start, pos));
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("bad number at " + start);
        }
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.close("precedence", () -> Calc.eval("1 + 2 * 3"), 7, 1e-12);
        Check.close("left associative -", () -> Calc.eval("8 - 3 - 2"), 3, 1e-12);
        Check.close("left associative /", () -> Calc.eval("64 / 4 / 2"), 8, 1e-12);
        Check.close("right associative ^", () -> Calc.eval("2 ^ 3 ^ 2"), 512, 1e-9);
        Check.close("unary minus and ^", () -> Calc.eval("-2 ^ 2"), -4, 1e-12);
        Check.close("negative exponent", () -> Calc.eval("2 ^ -1"), 0.5, 1e-12);
        Check.close("parentheses", () -> Calc.eval("(1 + 2) * (3 - 5) / -4"), 1.5, 1e-12);
        Check.close("double negation", () -> Calc.eval("--3"), 3, 1e-12);
        Check.close("decimals", () -> Calc.eval("0.5 * 4.25"), 2.125, 1e-12);
        Check.throwsEx("unbalanced", IllegalArgumentException.class, () -> Calc.eval("(1 + 2"));
        Check.throwsEx("missing operand", IllegalArgumentException.class, () -> Calc.eval("1 + * 2"));
        Check.throwsEx("trailing junk", IllegalArgumentException.class, () -> Calc.eval("1 + 2)"));
        Check.throwsEx("empty", IllegalArgumentException.class, () -> Calc.eval(""));
        Check.done();
    }
}
```

**Line by line.** `parse(minPrec)` reads one operand, then keeps absorbing operators whose precedence is at least `minPrec`. For a left-associative operator the right side is parsed with `p + 1`, so an equal-precedence operator **stops** it and is picked up by the outer loop: `8 - 3 - 2` becomes `(8 - 3) - 2`. For `^`, the right side is parsed with the same level `p`, so another `^` is absorbed inside it: right-associative. Unary minus parses its operand at level 3, so `^` binds first (`-2^2 = -4`), while `^`'s right side starts with `unary`, allowing `2^-1`. One table now replaces a method per level.
:::

:::quiz single
With the grammar above, how is `1 - 2 * 3 - 4` grouped?
- [ ] `1 - ((2 * 3) - 4)`
- [x] `(1 - (2 * 3)) - 4`
- [ ] `((1 - 2) * 3) - 4`
- [ ] `1 - (2 * (3 - 4))`
> `term` binds `2 * 3` first because it sits lower in the grammar; then `expression`'s loop combines from the left, making `-` left-associative.
:::

## 27.4 Statements, variables and environments

A language with variables needs **environments**: maps from names to values. Each block creates a new environment whose **parent** is the enclosing one; looking up a name walks outwards through the chain. This gives **lexical scoping**: the variables visible at a point are determined by where the code is written.

:::mem Environments: each block gets a child environment linked to its parent
```java
let x = 1;
{
  let x = 2;
  let y = 10;
  print x + y;
}
print x;
```
@ 1 | the interpreter starts with one global environment holding x = 1
stack interpreter
  env : Env -> #g *
heap
  #g : Env = x=1 | parent=null *
@ 3 | entering the block creates a child environment whose parent is #g; let x = 2 shadows the outer x
stack interpreter
  env : Env -> #b *
heap
  #g : Env = x=1 | parent=null
  #b : Env = x=2 * | parent=#g
@ 4 | y is new, so it goes into the block's environment too
stack interpreter
  env : Env -> #b
heap
  #g : Env = x=1 | parent=null
  #b : Env = x=2 | y=10 * | parent=#g
@ 5 | x + y looks in #b first and finds both there: prints 12. An unknown name would continue to #g, then fail
stack interpreter
  env : Env -> #b
heap
  #g : Env = x=1 | parent=null
  #b : Env = x=2 | y=10 | parent=#g
@ 7 | leaving the block restores env to #g; #b is unreachable garbage, so x is 1 again and y is undefined
stack interpreter
  env : Env -> #g *
heap
  #g : Env = x=1 | parent=null
  #b (garbage) : Env = x=2 | y=10 | parent=#g
:::

**Declaring versus assigning.** `let x = 2` always creates a variable in the **current** environment; `x = 3` finds the **nearest existing** `x` and changes it there (and is an error if there is none, which catches typos instead of silently creating globals).

**Closures.** A function value stores the environment where it was **defined**. When called, its body runs in a new environment whose parent is that stored one, not the caller's. So a function can keep using the local variables of the function that created it, long after that function returned:

```text
fun makeCounter() {
  let count = 0;
  fun next() { count = count + 1; return count; }
  return next;           // next's environment keeps count alive
}
let c = makeCounter();
print c();  // 1
print c();  // 2
```

This is the same idea as Java lambdas capturing variables, except Java only allows capturing **effectively final** variables (Module 11), copying their values; Jot (like JavaScript and Python) captures the variable itself, so it can change.

:::exercise Scoped environments
Write class `Env` with a constructor `Env(Env parent)` (`null` for the global environment) and methods `void define(String name, Object value)` (creates or replaces the variable **in this environment**), `Object get(String name)` (looks outwards; throws `IllegalStateException("undefined variable 'x'")` if not found), `void assign(String name, Object value)` (changes the **nearest** existing variable; same exception if none) and `int depth(String name)` (0 if defined here, 1 in the parent, …; −1 if undefined). Values may be `null`, and a variable holding `null` still exists.

```java starter
class Env {
    Env(Env parent) {
    }

    void define(String name, Object value) {
    }

    Object get(String name) {
        return null;
    }

    void assign(String name, Object value) {
    }

    int depth(String name) {
        return -1;
    }
}
```

```java solution
import java.util.HashMap;
import java.util.Map;

class Env {
    private final Env parent;
    private final Map<String, Object> values = new HashMap<>();

    Env(Env parent) {
        this.parent = parent;
    }

    void define(String name, Object value) {
        values.put(name, value);
    }

    Object get(String name) {
        return owner(name).values.get(name);
    }

    void assign(String name, Object value) {
        owner(name).values.put(name, value);
    }

    int depth(String name) {
        int d = 0;
        for (Env e = this; e != null; e = e.parent, d++) {
            if (e.values.containsKey(name)) return d;
        }
        return -1;
    }

    private Env owner(String name) {
        for (Env e = this; e != null; e = e.parent) {
            if (e.values.containsKey(name)) return e;
        }
        throw new IllegalStateException("undefined variable '" + name + "'");
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Env global = new Env(null);
        global.define("x", 1);
        global.define("nothing", null);
        Env block = new Env(global);
        block.define("y", 10);
        Env inner = new Env(block);
        inner.define("x", 2);

        Check.eq("shadowing", () -> inner.get("x"), 2);
        Check.eq("outer unaffected", () -> global.get("x"), 1);
        Check.eq("found in parent", () -> inner.get("y"), 10);
        Check.eq("null value exists", () -> inner.get("nothing"), null);
        Check.eq("depth here", () -> inner.depth("x"), 0);
        Check.eq("depth two up", () -> inner.depth("nothing"), 2);
        Check.eq("depth undefined", () -> inner.depth("zzz"), -1);
        Check.eq("assign changes nearest", () -> { inner.assign("y", 11); return block.get("y"); }, 11);
        Check.eq("assign to shadowed outer untouched", () -> { inner.assign("x", 5); return global.get("x"); }, 1);
        Check.throwsEx("get undefined", IllegalStateException.class, () -> inner.get("zzz"));
        Check.throwsEx("assign undefined", IllegalStateException.class, () -> inner.assign("zzz", 0));
        Check.ok("message names the variable", () -> {
            try { block.get("typo"); return false; }
            catch (IllegalStateException e) { return e.getMessage().equals("undefined variable 'typo'"); }
        });
        Check.done();
    }
}
```

**Line by line.** Each `Env` has its own map and a link to its parent. `owner` walks outwards to find the environment that holds a name and is shared by `get` and `assign`, so the two can't disagree. `containsKey` rather than `get(...) != null` is essential: a variable holding `nil` (`null`) is defined. `define` never looks outwards, which is what makes shadowing work. Real interpreters speed this up with a **resolver** pass that computes each variable's depth once, before running, so a lookup jumps straight to the right environment.
:::

:::quiz multi
In Jot, which statements are true about closures?
- [x] A function value remembers the environment in which it was defined
- [ ] A function's body runs in an environment whose parent is the caller's environment
- [x] Two counters made by separate calls to `makeCounter` have separate `count` variables
- [x] The captured environment stays alive as long as the closure is reachable
- [ ] Like Java lambdas, Jot closures capture copies of variable values
> Lexical scoping means the parent is the defining environment, not the caller's. Jot captures variables themselves (by reference to the environment), so assignments are visible; Java lambdas copy effectively final values.
:::

## 27.5 Compiling to bytecode

A tree walker is simple but slow: each step follows pointers through scattered objects and dispatches on node types. Most production interpreters (CPython, Ruby's YARV, Lua, the JVM) first **compile** the tree to a flat array of **bytecode** instructions for a **stack machine** (Module 20), and then run that in a tight loop.

Compiling an expression is a **post-order** traversal: emit code for the operands (which leaves their values on the stack), then the instruction that combines them.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

class Main {
    sealed interface Expr permits Num, Var, Bin {}
    record Num(double v) implements Expr {}
    record Var(String name) implements Expr {}
    record Bin(char op, Expr l, Expr r) implements Expr {}

    // Instruction encoding in a double[]: opcode, then an operand for PUSH/LOAD.
    static final int PUSH = 0, LOAD = 1, ADD = 2, SUB = 3, MUL = 4, DIV = 5;

    static final class Compiler {
        final List<Double> code = new ArrayList<>();
        final List<String> names = new ArrayList<>();          // variable slots, like a JVM local-variable table

        void compile(Expr e) {
            switch (e) {
                case Num(double v) -> { code.add((double) PUSH); code.add(v); }
                case Var(String n) -> {
                    if (!names.contains(n)) names.add(n);
                    code.add((double) LOAD); code.add((double) names.indexOf(n));
                }
                case Bin(char op, Expr l, Expr r) -> {
                    compile(l);
                    compile(r);
                    code.add((double) switch (op) { case '+' -> ADD; case '-' -> SUB; case '*' -> MUL; default -> DIV; });
                }
            }
        }
    }

    static double run(double[] code, double[] slots) {
        double[] stack = new double[64];
        int sp = 0, pc = 0;
        while (pc < code.length) {
            int op = (int) code[pc++];
            switch (op) {
                case PUSH -> stack[sp++] = code[pc++];
                case LOAD -> stack[sp++] = slots[(int) code[pc++]];
                case ADD -> { double b = stack[--sp]; stack[sp - 1] += b; }
                case SUB -> { double b = stack[--sp]; stack[sp - 1] -= b; }
                case MUL -> { double b = stack[--sp]; stack[sp - 1] *= b; }
                case DIV -> { double b = stack[--sp]; stack[sp - 1] /= b; }
                default -> throw new IllegalStateException("bad opcode " + op);
            }
        }
        return stack[sp - 1];
    }

    static double walk(Expr e, Map<String, Double> env) {
        return switch (e) {
            case Num(double v) -> v;
            case Var(String n) -> env.get(n);
            case Bin(char op, Expr l, Expr r) -> {
                double a = walk(l, env), b = walk(r, env);
                yield switch (op) { case '+' -> a + b; case '-' -> a - b; case '*' -> a * b; default -> a / b; };
            }
        };
    }

    public static void main(String[] args) {
        // (x * x + 3 * x - 7) / (x + 1)
        Expr e = new Bin('/', new Bin('-', new Bin('+', new Bin('*', new Var("x"), new Var("x")),
                new Bin('*', new Num(3), new Var("x"))), new Num(7)), new Bin('+', new Var("x"), new Num(1)));
        Compiler c = new Compiler();
        c.compile(e);
        double[] code = c.code.stream().mapToDouble(Double::doubleValue).toArray();

        String[] opNames = {"PUSH", "LOAD", "ADD", "SUB", "MUL", "DIV"};
        StringBuilder listing = new StringBuilder();
        for (int pc = 0; pc < code.length; ) {
            int op = (int) code[pc++];
            listing.append(opNames[op]);
            if (op == PUSH) listing.append(' ').append(code[pc++]);
            else if (op == LOAD) listing.append(' ').append(c.names.get((int) code[pc++]));
            listing.append("; ");
        }
        System.out.println(listing);

        boolean same = true;
        for (int i = -1000; i <= 1000; i++) {
            if (i == -1) continue;                                    // x + 1 = 0: division by zero (infinity) in both
            same &= run(code, new double[] {i}) == walk(e, Map.of("x", (double) i));
        }
        System.out.println("VM and tree walker agree on 2000 inputs: " + same);
        System.out.println("x = 4: " + run(code, new double[] {4}));
    }
}
```

**What the compiler bought.** Variables were **resolved at compile time** to slot numbers, so the VM indexes an array instead of hashing a name; the code is one compact array the CPU caches well; and the dispatch loop is small enough for the JIT to optimise heavily. (For an expression this tiny, a warmed-up JIT makes both versions fast; the gap shows on real programs with loops and function calls. Measure with JMH, as in Module 22, before believing any timing.) Further steps real VMs take: typed instructions (the JVM's `iadd` vs `dadd`), superinstructions for common pairs, register-based designs (Lua, Dalvik), and finally JIT compilation to machine code.

:::exercise Constant folding
Using the records `Num(double v)`, `Var(String name)` and `Bin(char op, Expr l, Expr r)` of a sealed `Expr` (given in the starter), write `static Expr fold(Expr e)` in class `Opt` that evaluates at compile time every sub-expression whose operands are all constants, and applies the identities `x + 0 = 0 + x = x`, `x - 0 = x`, `x * 1 = 1 * x = x`, `x / 1 = x`, and `x * 0 = 0 * x = 0`. Fold bottom-up so that rewrites enable further rewrites. Don't fold a division by the constant 0 (leave it for run time).

```java starter
sealed interface Expr permits Num, Var, Bin {}
record Num(double v) implements Expr {}
record Var(String name) implements Expr {}
record Bin(char op, Expr l, Expr r) implements Expr {}

class Opt {
    static Expr fold(Expr e) {
        return e;
    }
}
```

```java solution
sealed interface Expr permits Num, Var, Bin {}
record Num(double v) implements Expr {}
record Var(String name) implements Expr {}
record Bin(char op, Expr l, Expr r) implements Expr {}

class Opt {
    static Expr fold(Expr e) {
        if (!(e instanceof Bin(char op, Expr l0, Expr r0))) return e;
        Expr l = fold(l0), r = fold(r0);                       // children first: bottom-up
        if (l instanceof Num(double a) && r instanceof Num(double b) && !(op == '/' && b == 0)) {
            return new Num(switch (op) {
                case '+' -> a + b;
                case '-' -> a - b;
                case '*' -> a * b;
                default -> a / b;
            });
        }
        if (op == '+' && isConst(r, 0)) return l;
        if (op == '+' && isConst(l, 0)) return r;
        if (op == '-' && isConst(r, 0)) return l;
        if (op == '*' && (isConst(l, 0) || isConst(r, 0))) return new Num(0);
        if (op == '*' && isConst(r, 1)) return l;
        if (op == '*' && isConst(l, 1)) return r;
        if (op == '/' && isConst(r, 1)) return l;
        return new Bin(op, l, r);
    }

    private static boolean isConst(Expr e, double value) {
        return e instanceof Num(double v) && v == value;
    }
}
```

```java tests
class Main {
    static Expr n(double v) { return new Num(v); }
    static Expr x() { return new Var("x"); }
    static Expr b(char op, Expr l, Expr r) { return new Bin(op, l, r); }

    public static void main(String[] args) {
        Check.eq("all constants", () -> Opt.fold(b('*', b('+', n(1), n(2)), n(4))), n(12));
        Check.eq("variable kept", () -> Opt.fold(b('+', x(), b('*', n(2), n(3)))), b('+', x(), n(6)));
        Check.eq("x + 0", () -> Opt.fold(b('+', x(), b('-', n(5), n(5)))), x());
        Check.eq("1 * x", () -> Opt.fold(b('*', b('/', n(3), n(3)), x())), x());
        Check.eq("x * 0", () -> Opt.fold(b('*', b('+', x(), n(1)), n(0))), n(0));
        Check.eq("cascading", () -> Opt.fold(b('-', b('*', b('+', x(), n(0)), n(1)), b('*', x(), n(0)))), x());
        Check.eq("x / 1", () -> Opt.fold(b('/', x(), b('-', n(2), n(1)))), x());
        Check.eq("division by zero not folded", () -> Opt.fold(b('/', n(1), b('-', n(2), n(2)))), b('/', n(1), n(0)));
        Check.eq("leaf unchanged", () -> Opt.fold(x()), x());
        Check.done();
    }
}
```

**Line by line.** A type pattern with a record deconstruction (`e instanceof Bin(char op, Expr l0, Expr r0)`) both tests and unpacks the node; leaves are returned as they are. Folding the children first is what makes `(x + 0) * 1 - x * 0` collapse fully: each level sees already-simplified children. Two constants become one `Num`, except division by zero, which must still fail (or produce infinity) **at run time** with the semantics the user expects. Because records have value-based `equals`, the tests compare whole trees directly. `javac` folds constant expressions like `60 * 60 * 24` in exactly this way (JLS §15.29).

Note: `x * 0 → 0` is only valid if `x` can't be NaN or infinity (in IEEE arithmetic `NaN * 0` is NaN). Compilers for languages with floating point are careful about such rules; Java's JIT never applies them to `double`.
:::

## 27.6 How real JVM languages are built

- **Kotlin, Scala, Groovy, Clojure** compile to JVM bytecode (via libraries such as ASM or the new `java.lang.classfile` API, final in Java 24), so the JVM's JIT and GC work for them unchanged. Groovy and JRuby use **`invokedynamic`** (Module 20) to make dynamic method calls fast.
- **GraalVM Truffle** turns a tree-walking interpreter like Jot's into a fast implementation: you write AST node classes in Java, and Graal **partially evaluates** the interpreter against a specific program, producing machine code as if you had written a compiler. TruffleRuby, GraalPy and GraalJS are built this way.
- **Tooling** (IDEs, linters, formatters) reuses the front end: the same lexer and parser produce the tree an editor uses for highlighting and refactoring. Good error recovery (keep parsing after an error to report several) matters more there than speed.

## Challenge questions

**1.** Why does a parser need the grammar rule `primary → "(" expression ")"`, when the AST has no node for parentheses?

:::answer Answer
Parentheses only tell the **parser** how to group: they let you write a lower-precedence expression where a higher-precedence one is expected, as in `(1 + 2) * 3`. The rule makes `primary` restart at the lowest precedence level inside the brackets. Once the tree is built, the grouping is encoded in its shape (the `+` node is a child of the `*` node), so a separate parenthesis node would carry no information. A formatter that must reproduce the source exactly is the exception: it keeps a **concrete** syntax tree with the parentheses, comments and spacing.
:::

**2.** A user's recursive Jot function `fun loop(n) { return loop(n + 1); }` crashes the interpreter with a Java `StackOverflowError`. Why, and what are the options?

:::answer Answer
A tree-walking interpreter evaluates a Jot call by making Java calls (`execute` → `evaluate` → `call` → `execute` …), several Java frames per Jot frame, so infinite or very deep Jot recursion exhausts the Java thread's stack. Options: catch `StackOverflowError` at the top and report a Jot-level "stack overflow" error (the project does this); run the interpreter on a thread created with a larger stack size (`new Thread(group, task, name, stackSize)`); impose a maximum call depth with a clear message; implement **tail-call elimination** for calls in tail position; or switch to a bytecode VM with its own heap-allocated frame stack, which doesn't use the Java stack per call at all.
:::

**3.** In the closure example, why must `makeCounter`'s environment survive after it returns, and what keeps it alive?

:::answer Answer
`next` uses `count`, which lives in the environment created for that call to `makeCounter`. If the environment were destroyed on return (as a C stack frame is), calling `c()` would read freed memory. In the interpreter, the closure object stores a **reference** to its defining environment, and environments are ordinary heap objects, so it stays reachable as long as the closure is reachable (through the variable `c`), and the garbage collector frees it only afterwards. Each call to `makeCounter` creates a fresh environment, so two counters don't share `count`.
:::

## Module project: Jot, a small programming language

**Goal.** Implement **Jot**, a dynamically typed language with:

- values: numbers (double), strings, booleans, `nil`, functions;
- `let` declarations, assignment, blocks `{ }` with lexical scope;
- arithmetic (`+ - * / %`, with `+` also joining strings), comparisons, equality, `!`, unary minus, and short-circuit `and`/`or`;
- `if`/`else`, `while`, `print`;
- `fun` declarations, `return`, recursion, **first-class functions and closures**;
- built-in functions `clock()`, `len(s)` and `str(x)`;
- error messages with **line numbers** for scanning, parsing and run-time errors;
- a demo running several programs.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

// ===================== Tokens and scanner =====================
enum T {
    LPAREN, RPAREN, LBRACE, RBRACE, COMMA, SEMI, PLUS, MINUS, STAR, SLASH, PERCENT,
    BANG, BANG_EQ, EQ, EQ_EQ, LT, LE, GT, GE,
    IDENT, STRING, NUMBER,
    LET, FUN, RETURN, IF, ELSE, WHILE, PRINT, AND, OR, TRUE, FALSE, NIL, EOF
}

record Token(T type, String text, Object literal, int line) {}

final class JotError extends RuntimeException {
    JotError(int line, String message) { super("[line " + line + "] " + message, null, false, false); }
    JotError(String message) { super(message, null, false, false); }
}

final class Scanner {
    private static final Map<String, T> KEYWORDS = Map.ofEntries(
            Map.entry("let", T.LET), Map.entry("fun", T.FUN), Map.entry("return", T.RETURN), Map.entry("if", T.IF),
            Map.entry("else", T.ELSE), Map.entry("while", T.WHILE), Map.entry("print", T.PRINT), Map.entry("and", T.AND),
            Map.entry("or", T.OR), Map.entry("true", T.TRUE), Map.entry("false", T.FALSE), Map.entry("nil", T.NIL));

    private final String src;
    private final List<Token> tokens = new ArrayList<>();
    private int start, pos, line = 1;

    Scanner(String src) { this.src = src; }

    List<Token> scan() {
        while (pos < src.length()) {
            start = pos;
            char c = src.charAt(pos++);
            switch (c) {
                case '(' -> add(T.LPAREN);
                case ')' -> add(T.RPAREN);
                case '{' -> add(T.LBRACE);
                case '}' -> add(T.RBRACE);
                case ',' -> add(T.COMMA);
                case ';' -> add(T.SEMI);
                case '+' -> add(T.PLUS);
                case '-' -> add(T.MINUS);
                case '*' -> add(T.STAR);
                case '%' -> add(T.PERCENT);
                case '!' -> add(match('=') ? T.BANG_EQ : T.BANG);
                case '=' -> add(match('=') ? T.EQ_EQ : T.EQ);
                case '<' -> add(match('=') ? T.LE : T.LT);
                case '>' -> add(match('=') ? T.GE : T.GT);
                case '/' -> {
                    if (match('/')) while (pos < src.length() && src.charAt(pos) != '\n') pos++;
                    else add(T.SLASH);
                }
                case '\n' -> line++;
                case ' ', '\r', '\t' -> { }
                case '"' -> string();
                default -> {
                    if (Character.isDigit(c)) number();
                    else if (Character.isLetter(c) || c == '_') identifier();
                    else throw new JotError(line, "unexpected character '" + c + "'");
                }
            }
        }
        tokens.add(new Token(T.EOF, "", null, line));
        return tokens;
    }

    private boolean match(char expected) {
        if (pos < src.length() && src.charAt(pos) == expected) { pos++; return true; }
        return false;
    }

    private void string() {
        int startLine = line;
        while (pos < src.length() && src.charAt(pos) != '"') {
            if (src.charAt(pos) == '\n') line++;
            pos++;
        }
        if (pos >= src.length()) throw new JotError(startLine, "unterminated string");
        pos++;
        tokens.add(new Token(T.STRING, src.substring(start, pos), src.substring(start + 1, pos - 1), startLine));
    }

    private void number() {
        while (pos < src.length() && Character.isDigit(src.charAt(pos))) pos++;
        if (pos + 1 < src.length() && src.charAt(pos) == '.' && Character.isDigit(src.charAt(pos + 1))) {
            pos++;
            while (pos < src.length() && Character.isDigit(src.charAt(pos))) pos++;
        }
        tokens.add(new Token(T.NUMBER, src.substring(start, pos), Double.parseDouble(src.substring(start, pos)), line));
    }

    private void identifier() {
        while (pos < src.length() && (Character.isLetterOrDigit(src.charAt(pos)) || src.charAt(pos) == '_')) pos++;
        String text = src.substring(start, pos);
        tokens.add(new Token(KEYWORDS.getOrDefault(text, T.IDENT), text, null, line));
    }

    private void add(T type) { tokens.add(new Token(type, src.substring(start, pos), null, line)); }
}

// ===================== AST =====================
sealed interface Expr {
    record Literal(Object value) implements Expr {}
    record Variable(Token name) implements Expr {}
    record Assign(Token name, Expr value) implements Expr {}
    record Unary(Token op, Expr operand) implements Expr {}
    record Binary(Token op, Expr left, Expr right) implements Expr {}
    record Logical(Token op, Expr left, Expr right) implements Expr {}
    record Call(Expr callee, Token paren, List<Expr> args) implements Expr {}
}

sealed interface Stmt {
    record Let(Token name, Expr init) implements Stmt {}
    record ExprStmt(Expr expr) implements Stmt {}
    record Print(Expr expr) implements Stmt {}
    record Block(List<Stmt> body) implements Stmt {}
    record If(Expr cond, Stmt then, Stmt otherwise) implements Stmt {}
    record While(Expr cond, Stmt body) implements Stmt {}
    record Fun(Token name, List<Token> params, List<Stmt> body) implements Stmt {}
    record Return(Token keyword, Expr value) implements Stmt {}
}

// ===================== Parser =====================
final class Parser {
    private final List<Token> tokens;
    private int pos;

    Parser(List<Token> tokens) { this.tokens = tokens; }

    List<Stmt> program() {
        List<Stmt> stmts = new ArrayList<>();
        while (!check(T.EOF)) stmts.add(declaration());
        return stmts;
    }

    private Stmt declaration() {
        if (match(T.LET)) {
            Token name = expect(T.IDENT, "a variable name");
            Expr init = match(T.EQ) ? expression() : new Expr.Literal(null);
            expect(T.SEMI, "';' after variable declaration");
            return new Stmt.Let(name, init);
        }
        if (match(T.FUN)) return function();
        return statement();
    }

    private Stmt.Fun function() {
        Token name = expect(T.IDENT, "a function name");
        expect(T.LPAREN, "'(' after function name");
        List<Token> params = new ArrayList<>();
        if (!check(T.RPAREN)) {
            do {
                if (params.size() >= 255) throw error(peek(), "too many parameters");
                params.add(expect(T.IDENT, "a parameter name"));
            } while (match(T.COMMA));
        }
        expect(T.RPAREN, "')' after parameters");
        expect(T.LBRACE, "'{' before function body");
        return new Stmt.Fun(name, params, block());
    }

    private Stmt statement() {
        if (match(T.PRINT)) {
            Expr e = expression();
            expect(T.SEMI, "';' after value");
            return new Stmt.Print(e);
        }
        if (match(T.LBRACE)) return new Stmt.Block(block());
        if (match(T.IF)) {
            expect(T.LPAREN, "'(' after 'if'");
            Expr cond = expression();
            expect(T.RPAREN, "')' after condition");
            Stmt then = statement();
            return new Stmt.If(cond, then, match(T.ELSE) ? statement() : null);
        }
        if (match(T.WHILE)) {
            expect(T.LPAREN, "'(' after 'while'");
            Expr cond = expression();
            expect(T.RPAREN, "')' after condition");
            return new Stmt.While(cond, statement());
        }
        if (match(T.RETURN)) {
            Token keyword = previous();
            Expr value = check(T.SEMI) ? new Expr.Literal(null) : expression();
            expect(T.SEMI, "';' after return value");
            return new Stmt.Return(keyword, value);
        }
        Expr e = expression();
        expect(T.SEMI, "';' after expression");
        return new Stmt.ExprStmt(e);
    }

    private List<Stmt> block() {
        List<Stmt> body = new ArrayList<>();
        while (!check(T.RBRACE) && !check(T.EOF)) body.add(declaration());
        expect(T.RBRACE, "'}' after block");
        return body;
    }

    // expression → assignment; assignment → IDENT "=" assignment | or
    private Expr expression() { return assignment(); }

    private Expr assignment() {
        Expr target = or();
        if (match(T.EQ)) {
            Token eq = previous();
            Expr value = assignment();                              // right-associative: a = b = 3
            if (target instanceof Expr.Variable(Token name)) return new Expr.Assign(name, value);
            throw error(eq, "invalid assignment target");
        }
        return target;
    }

    private Expr or() {
        Expr e = and();
        while (match(T.OR)) e = new Expr.Logical(previous(), e, and());
        return e;
    }

    private Expr and() {
        Expr e = equality();
        while (match(T.AND)) e = new Expr.Logical(previous(), e, equality());
        return e;
    }

    private Expr equality() {
        Expr e = comparison();
        while (match(T.EQ_EQ, T.BANG_EQ)) e = new Expr.Binary(previous(), e, comparison());
        return e;
    }

    private Expr comparison() {
        Expr e = term();
        while (match(T.LT, T.LE, T.GT, T.GE)) e = new Expr.Binary(previous(), e, term());
        return e;
    }

    private Expr term() {
        Expr e = factor();
        while (match(T.PLUS, T.MINUS)) e = new Expr.Binary(previous(), e, factor());
        return e;
    }

    private Expr factor() {
        Expr e = unary();
        while (match(T.STAR, T.SLASH, T.PERCENT)) e = new Expr.Binary(previous(), e, unary());
        return e;
    }

    private Expr unary() {
        if (match(T.BANG, T.MINUS)) return new Expr.Unary(previous(), unary());
        return call();
    }

    private Expr call() {
        Expr e = primary();
        while (match(T.LPAREN)) {
            List<Expr> args = new ArrayList<>();
            if (!check(T.RPAREN)) {
                do args.add(expression()); while (match(T.COMMA));
            }
            e = new Expr.Call(e, expect(T.RPAREN, "')' after arguments"), args);
        }
        return e;
    }

    private Expr primary() {
        if (match(T.NUMBER, T.STRING)) return new Expr.Literal(previous().literal());
        if (match(T.TRUE)) return new Expr.Literal(true);
        if (match(T.FALSE)) return new Expr.Literal(false);
        if (match(T.NIL)) return new Expr.Literal(null);
        if (match(T.IDENT)) return new Expr.Variable(previous());
        if (match(T.LPAREN)) {
            Expr e = expression();
            expect(T.RPAREN, "')' after expression");
            return e;
        }
        throw error(peek(), "expected an expression");
    }

    private boolean match(T... types) {
        for (T t : types) {
            if (check(t)) { pos++; return true; }
        }
        return false;
    }

    private boolean check(T type) { return peek().type() == type; }
    private Token peek() { return tokens.get(pos); }
    private Token previous() { return tokens.get(pos - 1); }

    private Token expect(T type, String what) {
        if (check(type)) return tokens.get(pos++);
        throw error(peek(), "expected " + what);
    }

    private JotError error(Token at, String message) {
        String where = at.type() == T.EOF ? "at end" : "at '" + at.text() + "'";
        return new JotError(at.line(), message + " " + where);
    }
}

// ===================== Run time =====================
final class Env {
    final Env parent;
    private final Map<String, Object> values = new HashMap<>();

    Env(Env parent) { this.parent = parent; }

    void define(String name, Object value) { values.put(name, value); }

    Object get(Token name) { return owner(name).values.get(name.text()); }

    void assign(Token name, Object value) { owner(name).values.put(name.text(), value); }

    private Env owner(Token name) {
        for (Env e = this; e != null; e = e.parent) {
            if (e.values.containsKey(name.text())) return e;
        }
        throw new JotError(name.line(), "undefined variable '" + name.text() + "'");
    }
}

interface JotCallable {
    int arity();                                                        // -1 = any number
    Object call(Interpreter in, List<Object> args);
}

record Builtin(String name, int arity, java.util.function.Function<List<Object>, Object> body) implements JotCallable {
    public Object call(Interpreter in, List<Object> args) { return body.apply(args); }
    @Override public String toString() { return "<builtin " + name + ">"; }
}

record Closure(Stmt.Fun decl, Env env) implements JotCallable {
    public int arity() { return decl.params().size(); }

    public Object call(Interpreter in, List<Object> args) {
        Env local = new Env(env);                                       // parent = where the function was DEFINED
        for (int i = 0; i < args.size(); i++) local.define(decl.params().get(i).text(), args.get(i));
        try {
            in.executeBlock(decl.body(), local);
        } catch (ReturnSignal r) {
            return r.value;
        }
        return null;
    }

    @Override public String toString() { return "<fun " + decl.name().text() + ">"; }
}

final class ReturnSignal extends RuntimeException {
    final Object value;
    ReturnSignal(Object value) { super(null, null, false, false); this.value = value; }   // no stack trace: cheap
}

final class Interpreter {
    final Env globals = new Env(null);
    private Env env = globals;
    private final StringBuilder out;
    private int depth;

    Interpreter(StringBuilder out) {
        this.out = out;
        globals.define("clock", new Builtin("clock", 0, a -> System.nanoTime() / 1e9));
        globals.define("len", new Builtin("len", 1, a -> {
            if (a.get(0) instanceof String s) return (double) s.length();
            throw new IllegalArgumentException("len() needs a string");
        }));
        globals.define("str", new Builtin("str", 1, a -> stringify(a.get(0))));
    }

    void run(List<Stmt> program) {
        try {
            for (Stmt s : program) execute(s);
        } catch (StackOverflowError e) {
            throw new JotError("stack overflow (recursion too deep)");
        }
    }

    void execute(Stmt stmt) {
        switch (stmt) {
            case Stmt.Let(Token name, Expr init) -> env.define(name.text(), evaluate(init));
            case Stmt.ExprStmt(Expr e) -> evaluate(e);
            case Stmt.Print(Expr e) -> out.append(stringify(evaluate(e))).append('\n');
            case Stmt.Block(List<Stmt> body) -> executeBlock(body, new Env(env));
            case Stmt.If(Expr cond, Stmt then, Stmt otherwise) -> {
                if (truthy(evaluate(cond))) execute(then);
                else if (otherwise != null) execute(otherwise);
            }
            case Stmt.While(Expr cond, Stmt body) -> {
                while (truthy(evaluate(cond))) execute(body);
            }
            case Stmt.Fun f -> env.define(f.name().text(), new Closure(f, env));   // capture the current environment
            case Stmt.Return(Token kw, Expr value) -> throw new ReturnSignal(evaluate(value));
        }
    }

    void executeBlock(List<Stmt> body, Env blockEnv) {
        Env previous = env;
        env = blockEnv;
        try {
            for (Stmt s : body) execute(s);
        } finally {
            env = previous;                                             // restore even on return or error
        }
    }

    Object evaluate(Expr expr) {
        return switch (expr) {
            case Expr.Literal(Object v) -> v;
            case Expr.Variable(Token name) -> env.get(name);
            case Expr.Assign(Token name, Expr value) -> {
                Object v = evaluate(value);
                env.assign(name, v);
                yield v;
            }
            case Expr.Logical(Token op, Expr l, Expr r) -> {
                Object left = evaluate(l);
                if (op.type() == T.OR ? truthy(left) : !truthy(left)) yield left;   // short circuit
                yield evaluate(r);
            }
            case Expr.Unary(Token op, Expr operand) -> {
                Object v = evaluate(operand);
                yield op.type() == T.BANG ? !truthy(v) : -number(op, v);
            }
            case Expr.Binary(Token op, Expr l, Expr r) -> binary(op, evaluate(l), evaluate(r));
            case Expr.Call(Expr calleeExpr, Token paren, List<Expr> argExprs) -> {
                Object callee = evaluate(calleeExpr);
                List<Object> args = new ArrayList<>();
                for (Expr a : argExprs) args.add(evaluate(a));
                if (!(callee instanceof JotCallable fn)) throw new JotError(paren.line(), "can only call functions, not " + typeName(callee));
                if (fn.arity() >= 0 && fn.arity() != args.size()) {
                    throw new JotError(paren.line(), fn + " expects " + fn.arity() + " argument(s) but got " + args.size());
                }
                try {
                    yield fn.call(this, args);
                } catch (IllegalArgumentException e) {
                    throw new JotError(paren.line(), e.getMessage());
                }
            }
        };
    }

    private Object binary(Token op, Object a, Object b) {
        return switch (op.type()) {
            case PLUS -> {
                if (a instanceof Double x && b instanceof Double y) yield x + y;
                if (a instanceof String || b instanceof String) yield stringify(a) + stringify(b);
                throw new JotError(op.line(), "cannot add " + typeName(a) + " and " + typeName(b));
            }
            case MINUS -> number(op, a) - number(op, b);
            case STAR -> number(op, a) * number(op, b);
            case SLASH -> {
                double d = number(op, b);
                if (d == 0) throw new JotError(op.line(), "division by zero");
                yield number(op, a) / d;
            }
            case PERCENT -> number(op, a) % number(op, b);
            case LT -> number(op, a) < number(op, b);
            case LE -> number(op, a) <= number(op, b);
            case GT -> number(op, a) > number(op, b);
            case GE -> number(op, a) >= number(op, b);
            case EQ_EQ -> java.util.Objects.equals(a, b);
            case BANG_EQ -> !java.util.Objects.equals(a, b);
            default -> throw new JotError(op.line(), "unknown operator " + op.text());
        };
    }

    private static double number(Token op, Object v) {
        if (v instanceof Double d) return d;
        throw new JotError(op.line(), "operator '" + op.text() + "' needs numbers, got " + typeName(v));
    }

    static boolean truthy(Object v) { return v != null && !Boolean.FALSE.equals(v); }

    static String typeName(Object v) {
        return switch (v) {
            case null -> "nil";
            case Double d -> "number";
            case String s -> "string";
            case Boolean b -> "boolean";
            case JotCallable c -> "function";
            default -> v.getClass().getSimpleName();
        };
    }

    static String stringify(Object v) {
        if (v == null) return "nil";
        if (v instanceof Double d) return d == Math.rint(d) && !d.isInfinite() && Math.abs(d) < 1e15 ? String.valueOf(d.longValue()) : d.toString();
        return v.toString();
    }
}

class Main {
    static String run(String source) {
        StringBuilder out = new StringBuilder();
        try {
            List<Token> tokens = new Scanner(source).scan();
            List<Stmt> program = new Parser(tokens).program();
            new Interpreter(out).run(program);
        } catch (JotError e) {
            out.append("error: ").append(e.getMessage()).append('\n');
        }
        return out.toString();
    }

    public static void main(String[] args) {
        Map<String, String> programs = new java.util.LinkedHashMap<>();
        programs.put("recursion", """
                fun fib(n) { if (n < 2) return n; return fib(n - 1) + fib(n - 2); }
                let i = 0;
                let line = "";
                while (i <= 10) { line = line + fib(i) + " "; i = i + 1; }
                print line;
                print "fib(20) = " + fib(20);
                """);
        programs.put("closures", """
                fun makeCounter(step) {
                  let count = 0;
                  fun next() { count = count + step; return count; }
                  return next;
                }
                let a = makeCounter(1);
                let b = makeCounter(10);
                a(); a();
                print "a: " + a() + ", b: " + b() + ", a again: " + a();
                """);
        programs.put("higher-order functions", """
                fun twice(f, x) { return f(f(x)); }
                fun compose(f, g) { fun h(x) { return f(g(x)); } return h; }
                fun square(x) { return x * x; }
                fun inc(x) { return x + 1; }
                print twice(square, 3);
                print compose(inc, square)(5);
                print compose(square, inc)(5);
                """);
        programs.put("scope, logic and strings", """
                let x = "global";
                { let x = "block"; print "inside: " + x; }
                print "outside: " + x;
                print nil or "default";
                print false and undefinedVariable;      // short circuit: never evaluated
                print len("héllo") + " chars, " + str(7 % 3) + ", " + (1 / 3);
                """);
        programs.put("FizzBuzz", """
                let n = 1;
                let out = "";
                while (n <= 15) {
                  if (n % 15 == 0) out = out + "FizzBuzz ";
                  else if (n % 3 == 0) out = out + "Fizz ";
                  else if (n % 5 == 0) out = out + "Buzz ";
                  else out = out + n + " ";
                  n = n + 1;
                }
                print out;
                """);
        programs.put("syntax error", "let x = (1 + 2;\nprint x;");
        programs.put("runtime error", "let total = 0;\nfun add(n) { return total + n; }\nprint add(1);\nprint add(\"two\") - 1;");
        programs.put("wrong arity", "fun f(a, b) { return a; }\nprint f(1);");
        programs.put("deep recursion", "fun down(n) { return down(n + 1); }\ndown(0);");

        programs.forEach((name, src) -> System.out.print("── " + name + "\n" + run(src)));
    }
}
```

**The scanner** is the 27.2 lexer made complete: a `switch` per character, `match` for two-character operators, comments skipped, strings that may span lines (with the line counter kept right), numbers that need a digit after the dot (so `3.` and method-like syntax don't confuse it), and keywords recognised by looking identifiers up in a map. Each token keeps its line.

**The AST** is two sealed interfaces of nested records. Grouping the records inside their interface (`Expr.Binary`) keeps names short and the hierarchy obvious; the compiler checks every `switch` over them for exhaustiveness.

**The parser** is recursive descent with one method per precedence level, from `assignment` (lowest, right-associative) through `or`, `and`, equality, comparison, `term`, `factor`, `unary` and `call` to `primary`. Assignment is parsed as an ordinary expression, then checked to be a variable, which is how `a = b = 3` and good errors for `1 = 2` both work. Calls are a postfix loop, so `compose(inc, square)(5)` calls the result of a call. `expect` produces errors such as `[line 1] expected ')' after expression at ';'`.

**The interpreter** is two pattern-matching switches. Values are plain Java objects: `Double`, `String`, `Boolean`, `null` for `nil`, and `JotCallable`. Blocks create a child `Env`; `executeBlock` restores the previous environment in a `finally`, so a `return` or an error deep inside can't leave the interpreter in the wrong scope. `and`/`or` evaluate their right side only when needed, which the demo proves by referencing an undefined variable that is never looked up.

**Functions and closures.** A `fun` statement creates a `Closure` holding the declaration and **the environment current at that moment**. Calling it creates a new environment whose parent is that captured one, binds the parameters, and runs the body. Each call of `makeCounter` creates a fresh environment with its own `count`, which its `next` closure keeps alive, so `a` and `b` count independently. `return` is implemented by throwing a `ReturnSignal` that `call` catches: the simplest way to unwind through any number of nested blocks and loops. It is created without a stack trace (`writableStackTrace = false`), which makes it cheap enough to use for control flow.

**Errors.** `JotError` carries a line number and is thrown by every stage; `Main.run` reports it in one place. Type errors name the operator and the types (`operator '-' needs numbers, got string`), wrong argument counts are checked before calling, and a `StackOverflowError` from runaway recursion becomes a Jot error instead of crashing the JVM.

**Extensions.** Add `for` loops by desugaring them to `while` in the parser; add lists with `[1, 2, 3]`, indexing and a `push` built-in; add a **resolver** pass that computes each variable's scope depth before running (and reports "variable used in its own initialiser"); add classes with fields, methods and `this`; and, for speed, compile the AST to bytecode for a VM as in 27.5 and compare `fib(25)` timings.
:::
