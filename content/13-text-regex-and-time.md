---
title: Text, Regular Expressions and Dates
part: Part III · The Standard Library
focus: ★★☆ Important
time: 8 h
summary: Formatting numbers and text with Formatter, String.format and NumberFormat; locales; parsing; regular expressions with Pattern and Matcher (character classes, quantifiers, greedy versus lazy, anchors, groups, named groups, alternation, lookahead, flags, backreferences); find, matches, replaceAll with functions, split; performance and catastrophic backtracking; the java.time API (Instant, LocalDate, LocalTime, LocalDateTime, ZonedDateTime, OffsetDateTime, Duration, Period, ZoneId, DateTimeFormatter, TemporalAdjusters); time zones and daylight-saving gaps; Clock for testable time. Project: a log-file analyser that parses timestamps, extracts fields with regular expressions and reports traffic per hour across time zones.
---

Most programs read and write text: log lines, configuration, user input, reports. This module covers three tools for that: **formatting** numbers and dates for people, **regular expressions** for finding and extracting patterns in text, and the **`java.time`** API for working correctly with dates, times, durations and time zones. Dates in particular are notoriously error-prone, and `java.time` (Java 8) is one of the best-designed date libraries in any language.

## 13.1 Formatting and locales

```java
import java.text.NumberFormat;
import java.util.Locale;

class Main {
    public static void main(String[] args) {
        double x = 1234567.891;
        System.out.println(String.format("[%d] [%,d] [%08.2f] [%,.2f] [%.3e] [%10.1f] [%-10.1f]", 42, 1234567, 3.14159, x, x, x, x));
        System.out.println(String.format("[%s] [%10s] [%-10s] [%.3s] [%x] [%X] [%o] [%b] [%%]", "java", "right", "left", "truncate", 255, 255, 8, null));
        System.out.println(String.format("%2$s before %1$s", "first", "second"));        // argument indices

        for (Locale loc : new Locale[] {Locale.US, Locale.GERMANY, Locale.FRANCE, Locale.forLanguageTag("hi-IN"), Locale.forLanguageTag("ar-SA")}) {
            NumberFormat num = NumberFormat.getNumberInstance(loc);
            NumberFormat cur = NumberFormat.getCurrencyInstance(loc);
            NumberFormat pct = NumberFormat.getPercentInstance(loc);
            System.out.printf("%-6s %s | %s | %s%n", loc.toLanguageTag(), num.format(x), cur.format(x), pct.format(0.256));
        }
        System.out.println(String.format(Locale.GERMANY, "%,.2f", x) + " vs " + String.format(Locale.ROOT, "%,.2f", x));
        NumberFormat compact = NumberFormat.getCompactNumberInstance(Locale.US, NumberFormat.Style.SHORT);
        System.out.println(compact.format(1_500) + " " + compact.format(2_300_000) + " " + compact.format(7_000_000_000L));
    }
}
```

- `%[index$][flags][width][.precision]conversion`. Common flags: `-` left-justify, `0` zero-pad, `,` grouping separators, `+` always show sign.
- **Locales** change decimal and grouping separators, currency symbols and digits. `String.format` without a locale uses the JVM's default, which differs between machines: use `Locale.ROOT` (or an explicit locale) for output that machines will read, such as CSV and JSON.
- `NumberFormat` and `DecimalFormat` handle locale-aware formatting and parsing; `getCompactNumberInstance` produces "1.5K", "2.3M".

:::quiz single
A program writes `String.format("%.2f", 3.5)` to a CSV file. On a machine with a German default locale, what is written?
- [ ] `3.50`
- [x] `3,50`
- [ ] `3.5`
- [ ] It throws an exception
> Germany uses a comma as decimal separator, which then breaks the CSV. Pass `Locale.ROOT` for machine-readable output.
:::

## 13.2 Regular expressions: the language

A **regular expression** (regex) describes a set of strings. `java.util.regex.Pattern` compiles one; `Matcher` applies it to text.

| Syntax | Meaning | Example matches |
|---|---|---|
| `abc` | literal text | `abc` |
| `.` | any character except newline | `a`, `7`, `%` |
| `[abc]`, `[a-z]`, `[^0-9]` | one character from a set / range / not in a set | |
| `\d` `\w` `\s` | digit, word char `[A-Za-z0-9_]`, whitespace | |
| `\D` `\W` `\S` | the complements | |
| `\p{L}` `\p{Lu}` `\p{N}` | Unicode letter, uppercase letter, number | `é`, `Ж`, `٣` |
| `*` `+` `?` | 0+, 1+, 0 or 1 (greedy) | |
| `{n}` `{n,}` `{n,m}` | exactly n, at least n, between n and m | |
| `*?` `+?` `??` | lazy (as few as possible) | |
| `^` `$` `\b` | start, end of input (or line with `MULTILINE`), word boundary | |
| `(…)` | capturing group | |
| `(?<name>…)` | named group | |
| `(?:…)` | non-capturing group | |
| `a\|b` | alternation | |
| `(?=…)` `(?!…)` `(?<=…)` `(?<!…)` | lookahead / negative lookahead / lookbehind / negative lookbehind | |
| `\1`, `\k<name>` | backreference to a group | |

In Java source, every backslash must be doubled: the regex `\d+` is written `"\\d+"`.

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

class Main {
    static void show(String regex, String text) {
        Matcher m = Pattern.compile(regex).matcher(text);
        StringBuilder sb = new StringBuilder();
        while (m.find()) {
            sb.append("[").append(m.group()).append("]");
        }
        System.out.printf("%-22s on %-32s -> %s%n", regex, "\"" + text + "\"", sb.length() == 0 ? "(no match)" : sb);
    }

    public static void main(String[] args) {
        show("\\d+", "order 66 shipped to 221B");
        show("\\b\\w{4}\\b", "Java code runs fast here");
        show("<.+>", "<b>bold</b> and <i>it</i>");          // greedy: as much as possible
        show("<.+?>", "<b>bold</b> and <i>it</i>");         // lazy: as little as possible
        show("colou?r", "color colour colouur");
        show("(?i)java", "Java JAVA jaVa javascript");       // case-insensitive flag inline
        show("\\$\\d+(?:\\.\\d{2})?", "costs $5, $12.50 or $7.5");
        show("\\b(\\w+) \\1\\b", "this is is a test test case");  // backreference: repeated words
        show("\\d+(?= km)", "ran 12 km, then 300 m, then 5 km");  // lookahead: digits followed by " km"
        show("(?<!\\$)\\b\\d+\\b", "$40 for 3 items");      // negative lookbehind
        show("^\\s*$", "   ");
        show("[\\p{L}]+", "naïve café Ελλάδα");
    }
}
```

**Greedy versus lazy.** `<.+>` on `<b>bold</b>` matches the whole string: `.+` first takes everything, then **backtracks** just enough to find a final `>`. `<.+?>` takes as little as possible and matches each tag separately. Often clearer still: `<[^>]+>` ("not a closing bracket").

:::quiz single
Which regex matches a whole line consisting of exactly 5 digits, such as a US ZIP code?
- [ ] `\d{5}`
- [x] `^\d{5}$` (with `matches()`, the anchors are implied)
- [ ] `[0-9]+{5}`
- [ ] `\d*5`
> Without anchors, `find()` would also match the first five digits of `123456789`. `Matcher.matches()` requires the entire input to match.
:::

:::quiz multi
Which strings does `^[A-Z][a-z]+(?: [A-Z][a-z]+)*$` match?
- [x] `Ada`
- [x] `Ada Lovelace`
- [ ] `ada lovelace`
- [ ] `Ada  Lovelace` (two spaces)
- [x] `Grace Brewster Hopper`
- [ ] `A`
> `[a-z]+` needs at least one lowercase letter after the capital, and the group allows exactly one space between words.
:::

## 13.3 Pattern and Matcher in practice

```java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.MatchResult;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

class Main {
    private static final Pattern DATE = Pattern.compile("(?<year>\\d{4})-(?<month>\\d{2})-(?<day>\\d{2})");
    private static final Pattern KEY_VALUE = Pattern.compile("(\\w+)\\s*=\\s*(\"[^\"]*\"|\\S+)");

    public static void main(String[] args) {
        Matcher m = DATE.matcher("Released 2026-03-17, patched 2026-04-02.");
        while (m.find()) {
            System.out.println(m.group() + " at " + m.start() + "-" + m.end()
                    + ": day " + m.group("day") + " of month " + m.group("month") + " in " + m.group("year"));
        }

        System.out.println(DATE.matcher("2026-12-20").matches() + " " + DATE.matcher("on 2026-12-20").matches());

        String us = DATE.matcher("from 2026-03-17 to 2026-04-02").replaceAll("${month}/${day}/${year}");
        System.out.println(us);

        String shouted = Pattern.compile("\\b[a-z]").matcher("make every word start upper")
                .replaceAll(r -> r.group().toUpperCase());         // replacement computed by a function
        System.out.println(shouted);

        List<String> pairs = new ArrayList<>();
        KEY_VALUE.matcher("host = example.org  port=8080 name=\"Java Mastery\" debug=false")
                .results()                                          // Stream<MatchResult>
                .map(r -> r.group(1) + " → " + r.group(2))
                .forEach(pairs::add);
        System.out.println(pairs);
        System.out.println(DATE.matcher("2026-01-01 and 1999-12-31").results().map(MatchResult::group).toList());

        System.out.println(String.join("|", "a, b;c  d".split("[,;\\s]+")));
        System.out.println(Pattern.compile("\\s*,\\s*").splitAsStream("x , y,z").toList());
        System.out.println("price: $5".replaceAll(Pattern.quote("$5"), "five dollars")
                + " / " + "a.b.c".replace(".", "/"));
    }
}
```

- **Compile once, reuse:** `Pattern.compile` is relatively expensive, so store patterns in `static final` fields. `String.matches`, `split` and `replaceAll` compile their regex on every call (except trivial one-character splits).
- `find()` looks for the next match anywhere; `matches()` requires the **whole** input to match; `lookingAt()` requires a match at the start.
- In `replaceAll`, `$1` and `${name}` refer to groups; use `Matcher.quoteReplacement` for literal replacement text containing `$` or `\`, or the function form. `Pattern.quote` escapes a literal to use inside a regex; `String.replace` (no "All") is a plain literal replacement.
- `Matcher.results()` streams all matches.

:::exercise Extracting data with groups
Write in class `Extract`:

- `static List<String> emails(String text)`: all email addresses in the text, in order (local part: letters, digits, `.`, `_`, `%`, `+`, `-`; then `@`; then a domain of labels separated by dots ending in a 2+-letter top-level domain);
- `static Map<String, Integer> durations(String text)`: parse fragments like `"2h"`, `"45m"`, `"30s"` (number followed immediately by `h`, `m` or `s`) and return the total for each unit, keys `"h"`, `"m"`, `"s"`, only units that occur, sorted;
- `static String maskDigits(String card)`: replace every digit except the last four with `*`, keeping spaces and dashes (use a lookahead).

```java starter
import java.util.List;
import java.util.Map;

class Extract {
    static List<String> emails(String text) {
        return List.of();
    }

    static Map<String, Integer> durations(String text) {
        return Map.of();
    }

    static String maskDigits(String card) {
        return card;
    }
}
```

```java solution
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

class Extract {
    private static final Pattern EMAIL = Pattern.compile("[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\\.)+[A-Za-z]{2,}");
    private static final Pattern DURATION = Pattern.compile("(\\d+)([hms])\\b");
    private static final Pattern DIGIT_NOT_LAST4 = Pattern.compile("\\d(?=(?:\\D*\\d){4})");

    static List<String> emails(String text) {
        return EMAIL.matcher(text).results().map(r -> r.group()).toList();
    }

    static Map<String, Integer> durations(String text) {
        Map<String, Integer> out = new TreeMap<>();
        Matcher m = DURATION.matcher(text);
        while (m.find()) {
            out.merge(m.group(2), Integer.parseInt(m.group(1)), Integer::sum);
        }
        return out;
    }

    static String maskDigits(String card) {
        return DIGIT_NOT_LAST4.matcher(card).replaceAll("*");
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("emails", () -> Extract.emails("Write to ada.lovelace+java@math.example.org or ops@uni.edu.sa, not to me@localhost."), List.of("ada.lovelace+java@math.example.org", "ops@uni.edu.sa"));
        Check.eq("durations", () -> Extract.durations("run 2h then 45m, rest 30s, then 1h 15m").toString(), "{h=3, m=60, s=30}");
        Check.eq("durations ignores 5ms", () -> Extract.durations("ping 5ms").toString(), "{}");
        Check.eq("mask card", () -> Extract.maskDigits("4111 1111 1111 1234"), "**** **** **** 1234");
        Check.eq("mask with dashes", () -> Extract.maskDigits("12-34-56"), "**-34-56");
        Check.eq("mask short", () -> Extract.maskDigits("123"), "123");
        Check.done();
    }
}
```

**Line by line.** The email pattern's domain part `(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}` requires at least one dot, so `me@localhost` is skipped. (Real email syntax is far more permissive; validate addresses by sending mail, not with a regex.) In the duration pattern, `\b` after the unit letter ensures `5ms` doesn't count as 5 minutes; group 1 is the number and group 2 the unit, and `merge` adds them up per unit. The masking regex replaces a digit only if a **lookahead** sees at least four more digits after it (with any non-digits in between); the lookahead consumes nothing, so the last four digits stay.
:::

## 13.4 Regex performance and catastrophic backtracking

Java's regex engine is a **backtracking** engine: when part of a pattern fails, it goes back and tries other ways of matching earlier parts. Patterns with **nested or overlapping quantifiers** can then try exponentially many combinations on inputs that *almost* match.

Since Java 9 the engine **memoises** greedy group loops, so the textbook example `(a+)+b` no longer explodes. But the optimisation is switched off when the pattern contains a **backreference**, and other engines (JavaScript, Python, PCRE, older JDKs) don't have it at all:

```java
import java.util.regex.Pattern;

class Main {
    public static void main(String[] args) {
        Pattern memoised = Pattern.compile("(a+)+b");       // nested quantifiers, but memoised since Java 9
        Pattern evil = Pattern.compile("(a+)+\\1b");         // a backreference disables the memoisation
        for (int n = 12; n <= 22; n += 2) {
            String input = "a".repeat(n) + "c";             // almost matches, then fails
            long t0 = System.nanoTime();
            boolean r1 = memoised.matcher(input).matches();
            long t1 = System.nanoTime();
            boolean r2 = evil.matcher(input).matches();
            long t2 = System.nanoTime();
            System.out.printf("n=%d  (a+)+b: %6.2f ms   (a+)+\\1b: %7.2f ms   (%b %b)%n", n, (t1 - t0) / 1e6, (t2 - t1) / 1e6, r1, r2);
        }
    }
}
```

The time for the backreference pattern grows about threefold every time `n` grows by 2: the engine tries every way of splitting the `a`s between the inner and outer `+`, and for each split checks the backreference. A regex like this applied to user input is a denial-of-service vulnerability (**ReDoS**). Avoid nested quantifiers over the same characters, prefer specific character classes (`[^"]*` rather than `.*`), use possessive quantifiers (`a++`) or atomic groups (`(?>…)`) that never backtrack, and bound input length. Don't rely on one engine's optimisations: the same pattern may run in a browser or a database too.

## 13.5 The java.time API

The old `java.util.Date` and `Calendar` classes are mutable, confusing (months start at 0) and not thread-safe. **`java.time`** (JSR 310, designed by the author of Joda-Time) replaces them with **immutable** value types:

| Type | Represents | Example |
|---|---|---|
| `Instant` | a point on the UTC timeline (nanosecond precision) | `2026-12-20T11:23:00Z` |
| `LocalDate` | a date without time or zone | `2026-12-20` (a birthday) |
| `LocalTime` | a time of day without date or zone | `09:30` (an opening time) |
| `LocalDateTime` | date + time, no zone | `2026-12-20T09:30` |
| `ZonedDateTime` | date + time + zone rules | `2026-12-20T14:23+03:00[Asia/Riyadh]` |
| `OffsetDateTime` | date + time + fixed UTC offset | `2026-12-20T14:23+03:00` |
| `Duration` | an amount of time in seconds/nanos | `PT1H30M` |
| `Period` | an amount in years/months/days | `P1Y2M` |
| `ZoneId` | a time-zone region with its rules | `Europe/Dublin` |

```java
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.Month;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.util.Locale;

class Main {
    public static void main(String[] args) {
        LocalDate d = LocalDate.of(2026, Month.DECEMBER, 20);
        System.out.println(d + " is a " + d.getDayOfWeek() + ", day " + d.getDayOfYear() + ", leap year? " + d.isLeapYear());
        System.out.println("plus 1 month: " + d.plusMonths(1) + ", minus 3 weeks: " + d.minusWeeks(3));
        System.out.println("31 Jan + 1 month = " + LocalDate.of(2027, 1, 31).plusMonths(1));          // clamped to Feb 28
        System.out.println("next Friday: " + d.with(TemporalAdjusters.next(DayOfWeek.FRIDAY))
                + ", last day of month: " + d.with(TemporalAdjusters.lastDayOfMonth()));

        LocalDate born = LocalDate.of(1815, 12, 10);
        Period age = Period.between(born, d);
        System.out.println("Ada Lovelace would be " + age.getYears() + " years, " + age.getMonths() + " months, " + age.getDays() + " days");
        System.out.println("days between: " + ChronoUnit.DAYS.between(born, d));

        LocalTime open = LocalTime.of(9, 0), close = LocalTime.of(17, 30);
        Duration shift = Duration.between(open, close);
        System.out.println("shift " + shift + " = " + shift.toMinutes() + " min; is 18:00 open? " + LocalTime.of(18, 0).isBefore(close));

        DateTimeFormatter iso = DateTimeFormatter.ISO_LOCAL_DATE_TIME;
        DateTimeFormatter human = DateTimeFormatter.ofPattern("EEEE d MMMM uuuu, HH:mm", Locale.UK);
        LocalDateTime meeting = LocalDateTime.parse("2026-12-21T10:15:00", iso);
        System.out.println(meeting.format(human) + " | " + meeting.format(DateTimeFormatter.ofPattern("dd/MM/yy h:mm a", Locale.US)));

        Instant epoch = Instant.ofEpochSecond(1_800_000_000L);
        System.out.println(epoch + " (Unix time 1.8 billion) = " + epoch.atZone(ZoneId.of("Asia/Riyadh")));
        System.out.println("Instant.now() works too: " + (Instant.now().isAfter(Instant.EPOCH)));
    }
}
```

- Everything is **immutable**: `plusMonths` returns a new date. Months are 1–12 (and `Month.DECEMBER` exists).
- Month arithmetic **clamps** to valid dates: 31 January + 1 month is 28 February (29 in a leap year).
- `Period` counts calendar units (years, months, days); `Duration` counts exact time (seconds). `ChronoUnit.DAYS.between` counts whole units.
- `DateTimeFormatter` is immutable and thread-safe (unlike the old `SimpleDateFormat`). In patterns, `uuuu` is the year, `MM` the month, `dd` the day, `HH` the 24-hour, `hh` the 12-hour, `mm` minutes, `ss` seconds, `a` AM/PM, `EEEE` the weekday name. Beware `YYYY` (week-based year) and `DD` (day of year).

:::quiz single
What is `LocalDate.of(2024, 1, 31).plusMonths(1)`?
- [ ] `2024-03-02`
- [x] `2024-02-29`
- [ ] It throws `DateTimeException`
- [ ] `2024-02-31`
> 2024 is a leap year, so the result is clamped to the last valid day of February.
:::

:::exercise Working with dates
Write in class `Dates`:

- `static int workingDaysBetween(LocalDate start, LocalDate endExclusive)`: the number of Monday–Friday dates in `[start, endExclusive)`;
- `static LocalDate nthWeekdayOfMonth(int year, int month, DayOfWeek dow, int n)`: e.g. the 4th Thursday of November 2026; throw `IllegalArgumentException` if the month has no such day (a 5th Monday that doesn't exist);
- `static String ageOn(LocalDate birth, LocalDate on)`: `"Y years, M months"`.

```java starter
import java.time.DayOfWeek;
import java.time.LocalDate;

class Dates {
    static int workingDaysBetween(LocalDate start, LocalDate endExclusive) {
        return 0;
    }

    static LocalDate nthWeekdayOfMonth(int year, int month, DayOfWeek dow, int n) {
        return null;
    }

    static String ageOn(LocalDate birth, LocalDate on) {
        return "";
    }
}
```

```java solution
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.Period;
import java.time.temporal.TemporalAdjusters;

class Dates {
    static int workingDaysBetween(LocalDate start, LocalDate endExclusive) {
        return (int) start.datesUntil(endExclusive)
                .filter(d -> d.getDayOfWeek() != DayOfWeek.SATURDAY && d.getDayOfWeek() != DayOfWeek.SUNDAY)
                .count();
    }

    static LocalDate nthWeekdayOfMonth(int year, int month, DayOfWeek dow, int n) {
        LocalDate first = LocalDate.of(year, month, 1).with(TemporalAdjusters.firstInMonth(dow));
        LocalDate result = first.plusWeeks(n - 1);
        if (n < 1 || result.getMonthValue() != month) {
            throw new IllegalArgumentException("no " + n + "th " + dow + " in " + year + "-" + month);
        }
        return result;
    }

    static String ageOn(LocalDate birth, LocalDate on) {
        Period p = Period.between(birth, on);
        return p.getYears() + " years, " + p.getMonths() + " months";
    }
}
```

```java tests
import java.time.DayOfWeek;
import java.time.LocalDate;

class Main {
    public static void main(String[] args) {
        Check.eq("working days in one week", () -> Dates.workingDaysBetween(LocalDate.of(2026, 12, 14), LocalDate.of(2026, 12, 21)), 5);
        Check.eq("working days in December 2026", () -> Dates.workingDaysBetween(LocalDate.of(2026, 12, 1), LocalDate.of(2027, 1, 1)), 23);
        Check.eq("empty range", () -> Dates.workingDaysBetween(LocalDate.of(2026, 1, 5), LocalDate.of(2026, 1, 5)), 0);
        Check.eq("4th Thursday of Nov 2026", () -> Dates.nthWeekdayOfMonth(2026, 11, DayOfWeek.THURSDAY, 4), LocalDate.of(2026, 11, 26));
        Check.eq("1st Monday of Feb 2027", () -> Dates.nthWeekdayOfMonth(2027, 2, DayOfWeek.MONDAY, 1), LocalDate.of(2027, 2, 1));
        Check.throwsEx("5th Monday of Feb 2027", IllegalArgumentException.class, () -> Dates.nthWeekdayOfMonth(2027, 2, DayOfWeek.MONDAY, 5));
        Check.eq("age", () -> Dates.ageOn(LocalDate.of(1984, 1, 1), LocalDate.of(2026, 12, 20)), "42 years, 11 months");
        Check.done();
    }
}
```

**Line by line.** `datesUntil` (Java 9) streams every date from `start` up to, not including, the end, so counting weekdays is a filter and a count. For the n-th weekday, `TemporalAdjusters.firstInMonth(dow)` finds the first such day; adding `n − 1` weeks gives the n-th; if that lands in the next month, the month has no n-th such day. `Period.between` computes the calendar difference in years, months and days, correctly handling different month lengths.
:::

## 13.6 Time zones, daylight saving and Clock

A `LocalDateTime` doesn't identify an instant: "2026-03-29 02:30" happened at different moments in Dublin and Riyadh, and in Dublin it **didn't happen at all**, because clocks jumped from 01:00 to 02:00 that night (a *gap*). In the autumn, an hour repeats (an *overlap*). `ZonedDateTime` applies the zone's rules from the IANA time-zone database built into the JDK.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

class Main {
    public static void main(String[] args) {
        ZoneId dublin = ZoneId.of("Europe/Dublin"), riyadh = ZoneId.of("Asia/Riyadh"), tokyo = ZoneId.of("Asia/Tokyo");
        ZonedDateTime call = ZonedDateTime.of(LocalDateTime.of(2026, 12, 21, 16, 0), riyadh);
        DateTimeFormatter f = DateTimeFormatter.ofPattern("EEE HH:mm z");
        for (ZoneId z : new ZoneId[] {riyadh, dublin, tokyo, ZoneId.of("America/Los_Angeles")}) {
            System.out.println(call.withZoneSameInstant(z).format(f));
        }

        LocalDateTime inGap = LocalDateTime.of(2026, 3, 29, 1, 30);           // Dublin clocks go 01:00 → 02:00
        ZonedDateTime adjusted = inGap.atZone(dublin);
        System.out.println("01:30 on 29 March in Dublin becomes " + adjusted);

        ZonedDateTime beforeChange = ZonedDateTime.of(2026, 3, 28, 12, 0, 0, 0, dublin);
        System.out.println("+1 day (calendar):  " + beforeChange.plusDays(1));
        System.out.println("+24 h (exact time): " + beforeChange.plusHours(24));
        System.out.println("hours between noon and noon: " + Duration.between(beforeChange, beforeChange.plusDays(1)).toHours());

        Instant fixed = Instant.parse("2026-12-20T11:23:00Z");
        Clock testClock = Clock.fixed(fixed, ZoneOffset.UTC);                  // deterministic "now" for tests
        System.out.println("now according to the test clock: " + LocalDateTime.now(testClock));
        System.out.println(ZoneId.getAvailableZoneIds().size() + " zones known; offset of Riyadh now "
                + riyadh.getRules().getOffset(fixed));
    }
}
```

**Rules for correct time handling:**

1. **Store and compute in `Instant` (UTC)**; convert to a `ZonedDateTime` only for display or for calendar rules in a particular place.
2. Use **zone IDs** (`Europe/Dublin`), not fixed offsets (`+01:00`), for future events: offsets change with daylight saving and with laws.
3. Remember that a calendar day isn't always 24 hours: `plusDays(1)` and `plusHours(24)` differ across a DST change.
4. Don't call `Instant.now()` or `LocalDate.now()` deep inside logic; **inject a `Clock`**, so tests can fix the time.

:::quiz multi
Which statements are true?
- [x] An `Instant` identifies a single moment, the same everywhere
- [ ] A `LocalDateTime` identifies a single moment
- [x] Across a spring DST change, `zdt.plusDays(1)` can be 23 hours later
- [x] Passing a `Clock` into code makes "now" controllable in tests
- [ ] `+03:00` and `Asia/Riyadh` are interchangeable for all future dates
> Riyadh is at +03:00 today, but governments change their time-zone rules; a zone ID follows such changes when the JDK's time-zone data is updated, a fixed offset never does.
:::

:::exercise Meeting planner across zones
Write `static List<String> localTimes(Instant meeting, List<String> zoneIds)` in class `Planner` returning, for each zone, `"<zone>: <EEE HH:mm>"` (English weekday abbreviation, 24-hour time), and `static boolean withinWorkingHours(Instant t, String zoneId)`: true if the local time in that zone is Monday–Friday between 09:00 (inclusive) and 17:00 (exclusive).

```java starter
import java.time.Instant;
import java.util.List;

class Planner {
    static List<String> localTimes(Instant meeting, List<String> zoneIds) {
        return List.of();
    }

    static boolean withinWorkingHours(Instant t, String zoneId) {
        return false;
    }
}
```

```java solution
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

class Planner {
    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("EEE HH:mm", Locale.ENGLISH);

    static List<String> localTimes(Instant meeting, List<String> zoneIds) {
        return zoneIds.stream()
                .map(z -> z + ": " + meeting.atZone(ZoneId.of(z)).format(FMT))
                .toList();
    }

    static boolean withinWorkingHours(Instant t, String zoneId) {
        ZonedDateTime local = t.atZone(ZoneId.of(zoneId));
        DayOfWeek d = local.getDayOfWeek();
        LocalTime time = local.toLocalTime();
        return d != DayOfWeek.SATURDAY && d != DayOfWeek.SUNDAY
                && !time.isBefore(LocalTime.of(9, 0)) && time.isBefore(LocalTime.of(17, 0));
    }
}
```

```java tests
import java.time.Instant;
import java.util.List;

class Main {
    public static void main(String[] args) {
        Instant t = Instant.parse("2026-12-21T07:00:00Z");   // a Monday
        Check.eq("localTimes", () -> Planner.localTimes(t, List.of("Asia/Riyadh", "Europe/Dublin", "Asia/Tokyo", "America/New_York")),
                List.of("Asia/Riyadh: Mon 10:00", "Europe/Dublin: Mon 07:00", "Asia/Tokyo: Mon 16:00", "America/New_York: Mon 02:00"));
        Check.ok("Riyadh is working", () -> Planner.withinWorkingHours(t, "Asia/Riyadh"));
        Check.ok("Dublin is not yet working", () -> !Planner.withinWorkingHours(t, "Europe/Dublin"));
        Check.ok("17:00 is outside", () -> !Planner.withinWorkingHours(Instant.parse("2026-12-21T14:00:00Z"), "Asia/Riyadh"));
        Check.ok("Saturday is outside", () -> !Planner.withinWorkingHours(Instant.parse("2026-12-19T09:00:00Z"), "Asia/Riyadh"));
        Check.done();
    }
}
```

**Line by line.** The meeting is stored as an `Instant`, the only representation that means the same moment everywhere; `atZone` converts it to each place's local date and time using that zone's rules (Tokyo is UTC+9, New York UTC−5 in December). The formatter fixes `Locale.ENGLISH` so weekday names don't depend on the machine's default locale. Working hours compare `LocalTime`s: `!isBefore(09:00)` means "at or after 9:00", and `isBefore(17:00)` excludes 17:00 itself.
:::

## Challenge questions

**1.** Why is `"\\d"` written with two backslashes in Java, and how many backslashes does it take to match a single literal backslash in text?

:::answer Answer
The Java compiler processes escapes in string literals first: `"\\d"` becomes the two characters `\d`, which the regex engine reads as "a digit". To match one literal backslash, the *regex* must be `\\` (an escaped backslash), and writing that regex as a Java literal doubles each again: `"\\\\"`. Text blocks don't change this. `Pattern.quote` avoids the problem for literals.
:::

**2.** A server stores appointment times as `LocalDateTime` in the server's default zone. What goes wrong when the server moves to another region, or when users are in several countries?

:::answer Answer
A `LocalDateTime` has no zone, so its meaning depends on an assumption that isn't stored with the data. Moving the server (or changing its default zone) silently shifts every appointment; users in other zones see wrong times; and times inside DST gaps or overlaps are ambiguous. Store instants (`Instant`, or `OffsetDateTime` in UTC) for things that happen at a moment, plus the user's `ZoneId` when local rules matter (for recurring events such as "every Monday at 9:00 local time", store the local time and the zone ID and compute each instant when needed).
:::

**3.** Explain why `(x+x+)+y` is dangerous on the input `"xxxxxxxxxxxxxxxxxxxxxxxx"` and give an equivalent safe regex.

:::answer Answer
The inner `x+x+` and the outer `+` can split a run of n `x` characters in exponentially many ways. Since the input has no `y`, every split must be tried before the match fails. `xx+y` matches the same strings (at least two `x`s followed by `y`) with no nested quantifiers, so it fails in linear time. Possessive `x++` would also stop backtracking.
:::

## Module project: a log-file analyser

**Goal.** Analyse web-server access logs in this format:

```text
203.0.113.9 - - [20/Dec/2026:14:23:05 +0300] "GET /courses/java/index.html HTTP/1.1" 200 5123 "https://gokaran-shukla.github.io/" "Mozilla/5.0 (X11; Linux x86_64)"
```

- parse each line with one regular expression with **named groups** (address, timestamp, method, path, status, bytes, referrer, user agent), and report lines that don't match;
- parse timestamps with a `DateTimeFormatter`, keep them as `Instant`s, and print requests **per hour** in a chosen time zone;
- report status-code classes (2xx, 3xx…), the 5 most requested paths, total bytes in human units, and the busiest client;
- detect **bursts**: any address making more than 3 requests within 10 seconds.

:::answer Full solution with line-by-line explanation
```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

record Hit(String ip, Instant time, String method, String path, int status, long bytes, String agent) {}

class Main {
    static final Pattern LINE = Pattern.compile(
            "^(?<ip>\\S+) \\S+ \\S+ \\[(?<ts>[^\\]]+)] \"(?<method>[A-Z]+) (?<path>\\S+) [^\"]*\" "
            + "(?<status>\\d{3}) (?<bytes>\\d+|-) \"(?<ref>[^\"]*)\" \"(?<agent>[^\"]*)\"$");
    static final DateTimeFormatter TS = DateTimeFormatter.ofPattern("dd/MMM/uuuu:HH:mm:ss Z", Locale.ENGLISH);

    static String human(long bytes) {
        String[] units = {"B", "KiB", "MiB", "GiB"};
        double v = bytes;
        int u = 0;
        while (v >= 1024 && u < units.length - 1) {
            v /= 1024;
            u++;
        }
        return String.format(Locale.ROOT, "%.1f %s", v, units[u]);
    }

    public static void main(String[] args) {
        String log = """
                203.0.113.9 - - [20/Dec/2026:14:23:05 +0300] "GET /courses/java/index.html HTTP/1.1" 200 5123 "https://gokaran-shukla.github.io/" "Mozilla/5.0 (X11; Linux x86_64)"
                198.51.100.4 - - [20/Dec/2026:14:23:41 +0300] "GET /courses/java/modules/01-how-java-works.html HTTP/1.1" 200 48211 "-" "Mozilla/5.0 (Macintosh)"
                203.0.113.9 - - [20/Dec/2026:14:24:02 +0300] "GET /assets/app.js HTTP/1.1" 304 - "-" "Mozilla/5.0 (X11; Linux x86_64)"
                192.0.2.77 - - [20/Dec/2026:15:01:10 +0300] "POST /api/run HTTP/1.1" 500 312 "-" "curl/8.5"
                192.0.2.77 - - [20/Dec/2026:15:01:12 +0300] "POST /api/run HTTP/1.1" 200 1290 "-" "curl/8.5"
                192.0.2.77 - - [20/Dec/2026:15:01:13 +0300] "POST /api/run HTTP/1.1" 200 1188 "-" "curl/8.5"
                192.0.2.77 - - [20/Dec/2026:15:01:15 +0300] "POST /api/run HTTP/1.1" 429 88 "-" "curl/8.5"
                garbage line that is not in the log format
                198.51.100.4 - - [20/Dec/2026:16:45:00 +0300] "GET /courses/java/modules/02-types-and-operators.html HTTP/1.1" 200 51877 "-" "Mozilla/5.0 (Macintosh)"
                203.0.113.50 - - [20/Dec/2026:16:46:30 +0300] "GET /missing.html HTTP/1.1" 404 153 "-" "Mozilla/5.0 (Windows NT 10.0)"
                198.51.100.4 - - [20/Dec/2026:23:59:59 +0300] "GET /courses/java/index.html HTTP/1.1" 200 5123 "-" "Mozilla/5.0 (Macintosh)"
                """;

        List<Hit> hits = new ArrayList<>();
        int lineNo = 0;
        for (String line : log.lines().toList()) {
            lineNo++;
            Matcher m = LINE.matcher(line);
            if (!m.matches()) {
                System.out.println("line " + lineNo + " doesn't match the log format: " + line.substring(0, Math.min(40, line.length())) + "…");
                continue;
            }
            Instant t = ZonedDateTime.parse(m.group("ts"), TS).toInstant();
            long bytes = m.group("bytes").equals("-") ? 0 : Long.parseLong(m.group("bytes"));
            hits.add(new Hit(m.group("ip"), t, m.group("method"), m.group("path"), Integer.parseInt(m.group("status")), bytes, m.group("agent")));
        }
        System.out.println(hits.size() + " requests parsed\n");

        ZoneId view = ZoneId.of("Europe/Dublin");
        DateTimeFormatter hour = DateTimeFormatter.ofPattern("EEE dd MMM HH:00 z", Locale.ENGLISH);
        System.out.println("Requests per hour (" + view + "):");
        hits.stream().collect(Collectors.groupingBy(h -> h.time().atZone(view).withMinute(0).withSecond(0), TreeMap::new, Collectors.counting()))
                .forEach((h, n) -> System.out.printf("  %s  %s%n", h.format(hour), "█".repeat(n.intValue())));

        System.out.println("\nStatus classes: " + hits.stream().collect(
                Collectors.groupingBy(h -> h.status() / 100 + "xx", TreeMap::new, Collectors.counting())));
        System.out.println("Top paths:");
        hits.stream().collect(Collectors.groupingBy(Hit::path, Collectors.counting())).entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed().thenComparing(Map.Entry.comparingByKey()))
                .limit(5)
                .forEach(e -> System.out.printf("  %2d  %s%n", e.getValue(), e.getKey()));
        System.out.println("Bytes served: " + human(hits.stream().mapToLong(Hit::bytes).sum()));
        hits.stream().collect(Collectors.groupingBy(Hit::ip, Collectors.counting())).entrySet().stream()
                .max(Map.Entry.comparingByValue())
                .ifPresent(e -> System.out.println("Busiest client: " + e.getKey() + " (" + e.getValue() + " requests)"));

        System.out.println("\nBursts (more than 3 requests within 10 s):");
        hits.stream().collect(Collectors.groupingBy(Hit::ip)).forEach((ip, list) -> {
            List<Instant> ts = list.stream().map(Hit::time).sorted().toList();
            for (int i = 0, j = 0; j < ts.size(); j++) {
                while (Duration.between(ts.get(i), ts.get(j)).getSeconds() > 10) {
                    i++;
                }
                if (j - i + 1 > 3) {
                    System.out.println("  " + ip + ": " + (j - i + 1) + " requests between "
                            + ts.get(i).atZone(view).toLocalTime() + " and " + ts.get(j).atZone(view).toLocalTime() + " (Dublin time)");
                    break;
                }
            }
        });
        System.out.println("Agents seen: " + hits.stream().map(h -> h.agent().split("[ /]")[0]).distinct().sorted().toList());
    }
}
```

**One regex, named groups.** The pattern mirrors the Combined Log Format field by field. Specific classes keep it fast and unambiguous: `\S+` for tokens without spaces, `[^\]]+` for the bracketed timestamp, `[^"]*` for quoted strings. Named groups (`m.group("status")`) make the extraction code readable and robust to reordering. `matches()` requires the whole line to fit, so the garbage line is reported, not half-parsed.

**Timestamps.** The log's format `20/Dec/2026:14:23:05 +0300` is described by the pattern `dd/MMM/uuuu:HH:mm:ss Z`; `Locale.ENGLISH` ensures `Dec` parses on any machine. Each time is immediately converted to an `Instant`, so the records hold unambiguous moments, and the "per hour" report can be shown in any zone; here Dublin, three hours behind Riyadh in December.

**Hourly grouping.** Each instant is converted to Dublin time and truncated to the hour; a `TreeMap` sorts the hours, and `"█".repeat(n)` draws the histogram.

**Bursts with a sliding window.** For each address, timestamps are sorted; index `j` advances through them while `i` is moved forward until the window `[i, j]` spans at most 10 seconds. If the window ever holds more than 3 requests, it's a burst: here the `curl` client posting to `/api/run`. This is O(n) per address because `i` and `j` only move forward.

**Extensions.** Read a real log file with `Files.lines` (Module 14) and process it in a streaming fashion; compute the 95th-percentile response size; flag suspicious paths (`/wp-admin`, `../`) with a second regex; output the hourly counts as CSV with `Locale.ROOT`.
:::
