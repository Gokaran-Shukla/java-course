---
title: Algorithms
part: Part IV · Building Real Programs
focus: ★★★ Core
time: 11 h
summary: Analysing running time with big-O, best, worst and amortised cases; sorting algorithms (insertion, merge, quick, counting) with stability, recursion depth and the algorithms the JDK actually uses; binary search and its variants (lower bound, answer search); divide and conquer; dynamic programming from memoisation to tabulation (Fibonacci, coin change, longest common subsequence, edit distance, 0/1 knapsack); greedy algorithms and when they work; graph algorithms (DFS, BFS on grids, Dijkstra, Kruskal's minimum spanning tree); backtracking (permutations, N-queens); two pointers and sliding windows; string search with KMP. Project: a line-based diff tool built on the longest common subsequence, with unified-diff output.
---

An **algorithm** is a precise method for solving a problem, and its efficiency often matters more than any amount of code tuning: an O(n log n) sort of a million items finishes in milliseconds, an O(n²) one takes minutes. This module covers the families of algorithms every programmer should recognise and be able to write: sorting, searching, divide and conquer, dynamic programming, greedy methods, graph search and backtracking. All examples are idiomatic Java, and the exercises are the classic problems of technical interviews.

## 18.1 Measuring cost: big-O

We describe how running time (or memory) **grows** with input size n, ignoring constant factors and lower-order terms: `3n² + 10n + 7` is **O(n²)**.

| Class | Name | Example | n = 1 000 000 at 10⁹ simple steps/s |
|---|---|---|---|
| O(1) | constant | array access, `HashMap.get` | instant |
| O(log n) | logarithmic | binary search, balanced tree lookup | instant (20 steps) |
| O(n) | linear | scanning an array | 1 ms |
| O(n log n) | linearithmic | merge sort, `Arrays.sort` | 20 ms |
| O(n²) | quadratic | insertion sort, comparing all pairs | 17 minutes |
| O(2ⁿ) | exponential | all subsets, naive Fibonacci | longer than the universe |

:::widget bigo
:::

Distinguish **worst case** (the guarantee), **average case** (over typical or random inputs), and **amortised** cost (averaged over a sequence of operations, like `ArrayList.add` in Module 17). Big-O hides constants, so for small n a "slower" algorithm can win; that is why `Arrays.sort` switches to insertion sort for tiny subarrays.

:::quiz single
A method loops `for (int i = 1; i < n; i *= 2)` and inside does a loop of n iterations. What is its complexity?
- [ ] O(n²)
- [x] O(n log n)
- [ ] O(log n)
- [ ] O(n)
> The outer loop runs about log₂ n times (i doubles), each time doing n work.
:::

## 18.2 Sorting

:::widget sortviz alg=merge n=32
:::

```java
import java.util.Arrays;
import java.util.Random;

class Main {
    static void insertionSort(int[] a) {                  // O(n²), but fast for small or nearly sorted input
        for (int i = 1; i < a.length; i++) {
            int x = a[i], j = i - 1;
            while (j >= 0 && a[j] > x) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = x;
        }
    }

    static void mergeSort(int[] a, int[] tmp, int lo, int hi) {   // sorts a[lo, hi); O(n log n), stable
        if (hi - lo <= 16) {                                       // small subarrays: insertion sort
            for (int i = lo + 1; i < hi; i++) {
                int x = a[i], j = i - 1;
                while (j >= lo && a[j] > x) a[j + 1] = a[j--];
                a[j + 1] = x;
            }
            return;
        }
        int mid = (lo + hi) >>> 1;
        mergeSort(a, tmp, lo, mid);
        mergeSort(a, tmp, mid, hi);
        if (a[mid - 1] <= a[mid]) return;                          // already in order: skip the merge
        System.arraycopy(a, lo, tmp, lo, hi - lo);
        for (int i = lo, j = mid, k = lo; k < hi; k++) {
            a[k] = (j >= hi || (i < mid && tmp[i] <= tmp[j])) ? tmp[i++] : tmp[j++];
        }
    }

    static void quickSort(int[] a, int lo, int hi, Random rnd) {  // sorts a[lo, hi]; O(n log n) expected
        while (lo < hi) {
            int p = a[lo + rnd.nextInt(hi - lo + 1)];               // random pivot defeats adversarial input
            int i = lo, j = hi;
            while (i <= j) {                                       // Hoare-style partition
                while (a[i] < p) i++;
                while (a[j] > p) j--;
                if (i <= j) {
                    int t = a[i]; a[i] = a[j]; a[j] = t;
                    i++;
                    j--;
                }
            }
            if (j - lo < hi - i) {                                 // recurse into the smaller side, loop on the larger:
                quickSort(a, lo, j, rnd);                          // stack depth stays O(log n)
                lo = i;
            } else {
                quickSort(a, i, hi, rnd);
                hi = j;
            }
        }
    }

    static int[] countingSort(int[] a, int maxValue) {             // O(n + k) for values in [0, k]
        int[] count = new int[maxValue + 1];
        for (int x : a) count[x]++;
        int[] out = new int[a.length];
        for (int v = 0, k = 0; v <= maxValue; v++) {
            while (count[v]-- > 0) out[k++] = v;
        }
        return out;
    }

    static long time(Runnable r) {
        long t = System.nanoTime();
        r.run();
        return (System.nanoTime() - t) / 1_000_000;
    }

    public static void main(String[] args) {
        Random rnd = new Random(7);
        int[] data = rnd.ints(200_000, 0, 1000).toArray();
        int[] expected = data.clone();
        Arrays.sort(expected);

        int[] small = Arrays.copyOf(data, 20_000);
        int[] a1 = small.clone(), a2 = data.clone(), a3 = data.clone(), a4 = data.clone();
        long tIns = time(() -> insertionSort(a1));
        long tMerge = time(() -> mergeSort(a2, new int[a2.length], 0, a2.length));
        long tQuick = time(() -> quickSort(a3, 0, a3.length - 1, new Random(1)));
        long tJdk = time(() -> Arrays.sort(a4));
        int[][] cs = new int[1][];
        long tCount = time(() -> cs[0] = countingSort(data, 999));
        System.out.printf("insertion sort, 20 000 items:  %4d ms%n", tIns);
        System.out.printf("merge sort,    200 000 items:  %4d ms  correct %b%n", tMerge, Arrays.equals(a2, expected));
        System.out.printf("quicksort,     200 000 items:  %4d ms  correct %b%n", tQuick, Arrays.equals(a3, expected));
        System.out.printf("Arrays.sort,   200 000 items:  %4d ms%n", tJdk);
        System.out.printf("counting sort, 200 000 items:  %4d ms  correct %b%n", tCount, Arrays.equals(cs[0], expected));
    }
}
```

| Algorithm | Best | Average | Worst | Extra memory | Stable | Notes |
|---|---|---|---|---|---|---|
| insertion | O(n) | O(n²) | O(n²) | O(1) | yes | best for tiny or nearly sorted arrays |
| merge | O(n log n) | O(n log n) | O(n log n) | O(n) | yes | predictable; basis of TimSort |
| quick | O(n log n) | O(n log n) | O(n²) | O(log n) stack | no | fastest in practice; random or median pivots |
| heap (Module 17) | O(n log n) | O(n log n) | O(n log n) | O(1) | no | worst-case guarantee, in place |
| counting / radix | O(n + k) | O(n + k) | O(n + k) | O(n + k) | yes | integer keys in a small range; not comparison-based |

No comparison-based sort can beat O(n log n) in the worst case: there are n! possible orderings, and each comparison at best halves the possibilities, so log₂(n!) ≈ n log₂ n comparisons are needed. Counting sort avoids comparisons entirely.

**What Java uses:** `Arrays.sort(int[])` and other primitives use **dual-pivot quicksort** (stability is meaningless for primitives); `Arrays.sort(Object[])`, `Collections.sort` and `List.sort` use **TimSort**, a stable merge sort that detects already sorted runs and is O(n) on sorted input. Stability matters for objects: sorting people by city after sorting them by name keeps each city's people in name order.

:::quiz multi
Which statements are true?
- [x] Merge sort is stable and always O(n log n)
- [ ] Quicksort is O(n log n) in the worst case
- [x] Choosing the pivot at random makes quicksort's O(n²) case extremely unlikely for any input
- [x] `Collections.sort` is stable
- [ ] Counting sort works for any `Comparable` objects
> Quicksort's worst case remains O(n²), but with random pivots no particular input triggers it reliably.
:::

## 18.3 Binary search and its variants

Binary search needs a sorted (or *monotonic*) sequence and halves the search space at each step: O(log n). The safest form searches for the **first position where a condition becomes true** (lower bound), keeping a half-open interval `[lo, hi)`.

:::widget bsearch
:::

```java
import java.util.function.IntPredicate;

class Main {
    /** Smallest i in [lo, hi) with ok(i) true, assuming ok is false…false true…true; returns hi if none. */
    static int firstTrue(int lo, int hi, IntPredicate ok) {
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;          // no overflow, unlike (lo + hi) / 2
            if (ok.test(mid)) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        return lo;
    }

    static int lowerBound(int[] a, int x) {        // first index with a[i] >= x
        return firstTrue(0, a.length, i -> a[i] >= x);
    }

    static int upperBound(int[] a, int x) {        // first index with a[i] > x
        return firstTrue(0, a.length, i -> a[i] > x);
    }

    public static void main(String[] args) {
        int[] a = {1, 3, 3, 3, 7, 9, 12};
        System.out.println("lowerBound(3) = " + lowerBound(a, 3) + ", upperBound(3) = " + upperBound(a, 3)
                + ", count of 3s = " + (upperBound(a, 3) - lowerBound(a, 3)) + ", lowerBound(8) = " + lowerBound(a, 8));

        // "binary search on the answer": the integer square root of a large number
        long n = 2_000_000_000_000_000_000L;
        int root = firstTrue(0, Integer.MAX_VALUE, r -> (long) r * r > n) - 1;
        System.out.println("isqrt(2e18) = " + root + "  (√2 ≈ 1.414213562…)");

        // minimum capacity to ship packages in order within 5 days
        int[] weights = {3, 2, 2, 4, 1, 4, 7, 3, 5, 6};
        int days = 5;
        int capacity = firstTrue(1, 1000, cap -> {
            int used = 1, load = 0;
            for (int w : weights) {
                if (w > cap) return false;
                if (load + w > cap) { used++; load = 0; }
                load += w;
            }
            return used <= days;
        });
        System.out.println("smallest ship capacity for " + days + " days: " + capacity);
    }
}
```

The second and third examples search an **answer space** instead of an array: whenever "is answer x good enough?" is monotonic (false for small x, true from some point on), binary search finds the threshold in O(log range) checks.

:::exercise Search in a rotated sorted array
A sorted array of distinct `int`s has been rotated at an unknown point, e.g. `{15, 18, 22, 3, 7, 9}`. Write in class `Rot`:

- `static int minIndex(int[] a)`: the index of the smallest element, in O(log n);
- `static int indexOf(int[] a, int x)`: the index of `x` or −1, in O(log n), using `minIndex` and two ordinary binary searches (`Arrays.binarySearch` is fine).

```java starter
class Rot {
    static int minIndex(int[] a) {
        return 0;
    }

    static int indexOf(int[] a, int x) {
        return -1;
    }
}
```

```java solution
import java.util.Arrays;

class Rot {
    static int minIndex(int[] a) {
        int lo = 0, hi = a.length - 1;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] > a[hi]) {
                lo = mid + 1;          // the drop is to the right of mid
            } else {
                hi = mid;              // a[mid..hi] is sorted: the minimum is at mid or to its left
            }
        }
        return lo;
    }

    static int indexOf(int[] a, int x) {
        if (a.length == 0) {
            return -1;
        }
        int m = minIndex(a);
        int i = Arrays.binarySearch(a, m, a.length, x);
        if (i >= 0) {
            return i;
        }
        int j = Arrays.binarySearch(a, 0, m, x);
        return j >= 0 ? j : -1;
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        int[] a = {15, 18, 22, 3, 7, 9};
        Check.eq("minIndex", () -> Rot.minIndex(a), 3);
        Check.eq("minIndex not rotated", () -> Rot.minIndex(new int[] {1, 2, 3}), 0);
        Check.eq("minIndex single", () -> Rot.minIndex(new int[] {5}), 0);
        Check.eq("indexOf 18", () -> Rot.indexOf(a, 18), 1);
        Check.eq("indexOf 7", () -> Rot.indexOf(a, 7), 4);
        Check.eq("indexOf missing", () -> Rot.indexOf(a, 10), -1);
        Check.eq("indexOf empty", () -> Rot.indexOf(new int[0], 1), -1);
        Check.ok("all positions of a large rotation", () -> {
            int n = 1000; int[] b = new int[n];
            for (int i = 0; i < n; i++) b[i] = ((i + 337) % n) * 2;
            for (int i = 0; i < n; i++) if (Rot.indexOf(b, b[i]) != i) return false;
            return Rot.indexOf(b, 3) == -1;
        });
        Check.done();
    }
}
```

**Line by line.** Comparing the middle with the **last** element tells which half contains the "drop": if `a[mid] > a[hi]`, the sequence wraps somewhere after `mid`; otherwise the part from `mid` to `hi` is sorted, so the minimum can't be to its right. The loop keeps the minimum inside `[lo, hi]` and shrinks it to a single index. The two sorted pieces are then `[m, n)` and `[0, m)`, and `Arrays.binarySearch(array, from, to, key)` searches each in O(log n).
:::

## 18.4 Dynamic programming

**Dynamic programming** (DP) solves problems whose solutions combine solutions of **overlapping subproblems**: compute each subproblem once and store it. Two styles: **memoisation** (top-down recursion with a cache) and **tabulation** (bottom-up, filling a table in dependency order).

```java
import java.math.BigInteger;
import java.util.Arrays;

class Main {
    static long calls;

    static long fibNaive(int n) {
        calls++;
        return n < 2 ? n : fibNaive(n - 1) + fibNaive(n - 2);
    }

    static long[] memo = new long[100];

    static long fibMemo(int n) {
        calls++;
        if (n < 2) return n;
        if (memo[n] != 0) return memo[n];
        return memo[n] = fibMemo(n - 1) + fibMemo(n - 2);
    }

    static int minCoins(int[] coins, int amount) {      // tabulation: best[a] = fewest coins summing to a
        int[] best = new int[amount + 1];
        Arrays.fill(best, Integer.MAX_VALUE);
        best[0] = 0;
        for (int a = 1; a <= amount; a++) {
            for (int c : coins) {
                if (c <= a && best[a - c] != Integer.MAX_VALUE) {
                    best[a] = Math.min(best[a], best[a - c] + 1);
                }
            }
        }
        return best[amount] == Integer.MAX_VALUE ? -1 : best[amount];
    }

    static BigInteger countWays(int[] coins, int amount) {   // number of combinations (order doesn't matter)
        BigInteger[] ways = new BigInteger[amount + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;
        for (int c : coins) {                                // coins in the outer loop: combinations, not permutations
            for (int a = c; a <= amount; a++) {
                ways[a] = ways[a].add(ways[a - c]);
            }
        }
        return ways[amount];
    }

    public static void main(String[] args) {
        calls = 0;
        long f1 = fibNaive(32);
        long naiveCalls = calls;
        calls = 0;
        long f2 = fibMemo(32);
        System.out.println("fib(32) = " + f1 + ": naive " + naiveCalls + " calls, memoised " + calls + " calls (same result: " + (f1 == f2) + ")");
        System.out.println("fib(90) = " + fibMemo(90));

        int[] coins = {1, 5, 10, 25};
        System.out.println("fewest coins for 63 cents: " + minCoins(coins, 63));
        System.out.println("fewest coins for 6 with {1, 3, 4}: " + minCoins(new int[] {1, 3, 4}, 6) + " (greedy would use 3: 4+1+1)");
        System.out.println("ways to make 100 with US coins: " + countWays(coins, 100));
        System.out.println("ways to make 10 000 with US coins: " + countWays(coins, 10_000));
    }
}
```

**Recipe for DP problems:**

1. Define the **state**: what does `best[a]` (or `dp[i][j]`) mean, in words?
2. Write the **recurrence**: how is a state computed from smaller states?
3. Identify **base cases** and an **order** in which every state's dependencies are computed first.
4. Read off the answer; if needed, reconstruct the choices by tracing back through the table.

Edit distance (the minimum number of insertions, deletions and substitutions to turn one string into another) is a classic two-dimensional DP. Step through its table:

:::widget editdist a=kitten b=sitting
:::

:::exercise Longest common subsequence
Write in class `Lcs`:

- `static int length(String a, String b)`: the length of the longest common subsequence (characters in the same order, not necessarily adjacent), with a `(m+1) × (n+1)` table;
- `static String one(String a, String b)`: one LCS, reconstructed by tracing back through the table (when both directions are equally good, prefer moving up, i.e. dropping a character of `a`);
- `static int lengthLowMemory(String a, String b)`: the length using only two rows, O(min(m, n)) memory.

```java starter
class Lcs {
    static int length(String a, String b) {
        return 0;
    }

    static String one(String a, String b) {
        return "";
    }

    static int lengthLowMemory(String a, String b) {
        return 0;
    }
}
```

```java solution
class Lcs {
    static int[][] table(String a, String b) {
        int m = a.length(), n = b.length();
        int[][] dp = new int[m + 1][n + 1];
        for (int i = 1; i <= m; i++) {
            for (int j = 1; j <= n; j++) {
                dp[i][j] = a.charAt(i - 1) == b.charAt(j - 1)
                        ? dp[i - 1][j - 1] + 1
                        : Math.max(dp[i - 1][j], dp[i][j - 1]);
            }
        }
        return dp;
    }

    static int length(String a, String b) {
        return table(a, b)[a.length()][b.length()];
    }

    static String one(String a, String b) {
        int[][] dp = table(a, b);
        StringBuilder sb = new StringBuilder();
        int i = a.length(), j = b.length();
        while (i > 0 && j > 0) {
            if (a.charAt(i - 1) == b.charAt(j - 1)) {
                sb.append(a.charAt(i - 1));
                i--;
                j--;
            } else if (dp[i - 1][j] >= dp[i][j - 1]) {
                i--;
            } else {
                j--;
            }
        }
        return sb.reverse().toString();
    }

    static int lengthLowMemory(String a, String b) {
        if (a.length() < b.length()) {
            String t = a;
            a = b;
            b = t;
        }
        int[] prev = new int[b.length() + 1], cur = new int[b.length() + 1];
        for (int i = 1; i <= a.length(); i++) {
            for (int j = 1; j <= b.length(); j++) {
                cur[j] = a.charAt(i - 1) == b.charAt(j - 1) ? prev[j - 1] + 1 : Math.max(prev[j], cur[j - 1]);
            }
            int[] t = prev;
            prev = cur;
            cur = t;
        }
        return prev[b.length()];
    }
}
```

```java tests
class Main {
    public static void main(String[] args) {
        Check.eq("length ABCBDAB/BDCABA", () -> Lcs.length("ABCBDAB", "BDCABA"), 4);
        Check.eq("one ABCBDAB/BDCABA", () -> Lcs.one("ABCBDAB", "BDCABA"), "BCBA");
        Check.eq("length with empty", () -> Lcs.length("", "abc"), 0);
        Check.eq("identical", () -> Lcs.one("java", "java"), "java");
        Check.eq("low memory agrees", () -> Lcs.lengthLowMemory("ABCBDAB", "BDCABA"), 4);
        Check.ok("low memory on long strings", () -> {
            String x = "ACGT".repeat(500), y = "TGCA".repeat(500);
            return Lcs.lengthLowMemory(x, y) == Lcs.length(x, y);
        });
        Check.done();
    }
}
```

**Line by line.** `dp[i][j]` is the LCS length of the first `i` characters of `a` and the first `j` of `b`. If the last characters match, they extend the LCS of both prefixes without them; otherwise the best is obtained by dropping the last character of one string or the other. Row 0 and column 0 are zero (an empty prefix has no common subsequence). Reconstruction walks back from the bottom-right corner, collecting matched characters in reverse. Each row depends only on the previous row, so the low-memory version keeps two rows and swaps them, using the shorter string for the row length.
:::

:::exercise 0/1 knapsack
Write `static int best(int[] weights, int[] values, int capacity)` in class `Knapsack`: the maximum total value of a subset of items whose total weight is at most `capacity` (each item used at most once). Use a one-dimensional table indexed by capacity, iterating capacities **downwards** for each item. Also write `static List<Integer> chosen(...)` with the same parameters, returning the indices of one optimal subset in increasing order, using a two-dimensional table.

```java starter
import java.util.List;

class Knapsack {
    static int best(int[] weights, int[] values, int capacity) {
        return 0;
    }

    static List<Integer> chosen(int[] weights, int[] values, int capacity) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class Knapsack {
    static int best(int[] weights, int[] values, int capacity) {
        int[] dp = new int[capacity + 1];
        for (int k = 0; k < weights.length; k++) {
            for (int c = capacity; c >= weights[k]; c--) {
                dp[c] = Math.max(dp[c], dp[c - weights[k]] + values[k]);
            }
        }
        return dp[capacity];
    }

    static List<Integer> chosen(int[] weights, int[] values, int capacity) {
        int n = weights.length;
        int[][] dp = new int[n + 1][capacity + 1];
        for (int k = 1; k <= n; k++) {
            for (int c = 0; c <= capacity; c++) {
                dp[k][c] = dp[k - 1][c];
                if (weights[k - 1] <= c) {
                    dp[k][c] = Math.max(dp[k][c], dp[k - 1][c - weights[k - 1]] + values[k - 1]);
                }
            }
        }
        List<Integer> picks = new ArrayList<>();
        for (int k = n, c = capacity; k > 0; k--) {
            if (dp[k][c] != dp[k - 1][c]) {
                picks.add(k - 1);
                c -= weights[k - 1];
            }
        }
        Collections.reverse(picks);
        return picks;
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        int[] w = {1, 3, 4, 5}, v = {1, 4, 5, 7};
        Check.eq("best capacity 7", () -> Knapsack.best(w, v, 7), 9);
        Check.eq("chosen capacity 7", () -> Knapsack.chosen(w, v, 7), List.of(1, 2));
        Check.eq("nothing fits", () -> Knapsack.best(new int[] {5}, new int[] {10}, 4), 0);
        Check.eq("each item once", () -> Knapsack.best(new int[] {2}, new int[] {3}, 10), 3);
        Check.ok("chosen achieves best", () -> {
            int[] ww = {12, 7, 11, 8, 9}, vv = {24, 13, 23, 15, 16};
            List<Integer> c = Knapsack.chosen(ww, vv, 26);
            int tw = 0, tv = 0;
            for (int i : c) { tw += ww[i]; tv += vv[i]; }
            return tw <= 26 && tv == Knapsack.best(ww, vv, 26) && tv == 51;
        });
        Check.done();
    }
}
```

**Line by line.** In the 1-D version, `dp[c]` is the best value with capacity `c` using the items seen so far. Going through capacities **downwards** ensures that `dp[c - w]` still refers to the previous item set, so each item is used at most once; going upwards would allow reusing an item (that is the *unbounded* knapsack). Reconstruction needs the full 2-D table: item `k − 1` was taken exactly when the best value changed between rows `k − 1` and `k` at the current capacity. The problem is NP-hard in general; this DP is O(n × capacity), which is fast only because the capacity is small (a *pseudo-polynomial* algorithm).
:::

## 18.5 Greedy algorithms

A **greedy** algorithm makes the locally best choice at each step and never reconsiders. It's correct only for problems with the right structure (provable by an exchange argument), but when it works it's simple and fast.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class Main {
    record Meeting(String name, int start, int end) {}

    public static void main(String[] args) {
        List<Meeting> requests = new ArrayList<>(List.of(
                new Meeting("standup", 9, 10), new Meeting("design review", 9, 12),
                new Meeting("1:1", 10, 11), new Meeting("lunch talk", 12, 13),
                new Meeting("planning", 11, 14), new Meeting("retro", 13, 14), new Meeting("demo", 14, 15)));

        requests.sort(Comparator.comparingInt(Meeting::end));          // earliest finishing first
        List<Meeting> chosen = new ArrayList<>();
        int freeAt = Integer.MIN_VALUE;
        for (Meeting m : requests) {
            if (m.start() >= freeAt) {
                chosen.add(m);
                freeAt = m.end();
            }
        }
        System.out.println("max meetings in one room: " + chosen.size() + " " + chosen.stream().map(Meeting::name).toList());
    }
}
```

**Interval scheduling:** choosing the meeting that **ends earliest** is optimal. Exchange argument: in any optimal schedule, replace its first meeting with the earliest-ending one; it ends no later, so the rest still fits. Other famous greedy algorithms: Dijkstra's shortest paths, Kruskal's and Prim's minimum spanning trees, Huffman coding. A counterexample warns against overconfidence: making change for 6 with coins {1, 3, 4} greedily (take the largest coin first) uses 4 + 1 + 1, while 3 + 3 is better; only DP is right for arbitrary coin systems.

## 18.6 Graph algorithms

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;

class Main {
    static int shortestPathInMaze(String[] maze) {           // BFS on a grid: fewest steps from S to E
        int rows = maze.length, cols = maze[0].length();
        int[][] dist = new int[rows][cols];
        for (int[] r : dist) Arrays.fill(r, -1);
        Deque<int[]> q = new ArrayDeque<>();
        for (int r = 0; r < rows; r++)
            for (int c = 0; c < cols; c++)
                if (maze[r].charAt(c) == 'S') { dist[r][c] = 0; q.add(new int[] {r, c}); }
        int[][] dirs = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
        while (!q.isEmpty()) {
            int[] cell = q.poll();
            if (maze[cell[0]].charAt(cell[1]) == 'E') return dist[cell[0]][cell[1]];
            for (int[] d : dirs) {
                int r = cell[0] + d[0], c = cell[1] + d[1];
                if (r >= 0 && r < rows && c >= 0 && c < cols && maze[r].charAt(c) != '#' && dist[r][c] < 0) {
                    dist[r][c] = dist[cell[0]][cell[1]] + 1;
                    q.add(new int[] {r, c});
                }
            }
        }
        return -1;
    }

    record Edge(int u, int v, int w) {}

    static int[] parent;

    static int find(int x) { return parent[x] == x ? x : (parent[x] = find(parent[x])); }

    static List<Edge> kruskal(int n, List<Edge> edges) {        // minimum spanning tree
        parent = new int[n];
        for (int i = 0; i < n; i++) parent[i] = i;
        List<Edge> sorted = new ArrayList<>(edges);
        sorted.sort(Comparator.comparingInt(Edge::w));
        List<Edge> tree = new ArrayList<>();
        for (Edge e : sorted) {
            int a = find(e.u()), b = find(e.v());
            if (a != b) {                                        // joins two components: no cycle
                parent[a] = b;
                tree.add(e);
            }
        }
        return tree;
    }

    public static void main(String[] args) {
        String[] maze = {
                "S.#.......",
                ".##.####.#",
                "....#....#",
                "##.##.##.#",
                "...#...#..",
                ".#...#.##E"};
        System.out.println("shortest path through the maze: " + shortestPathInMaze(maze) + " steps");

        String[] city = {"Jeddah", "Thuwal", "Rabigh", "Makkah", "Taif", "Madinah"};
        List<Edge> roads = List.of(new Edge(0, 1, 95), new Edge(1, 2, 60), new Edge(0, 3, 80), new Edge(3, 4, 90),
                new Edge(0, 5, 420), new Edge(2, 5, 310), new Edge(0, 2, 150), new Edge(3, 5, 450), new Edge(0, 4, 160));
        List<Edge> mst = kruskal(city.length, roads);
        int total = mst.stream().mapToInt(Edge::w).sum();
        mst.forEach(e -> System.out.println("  build " + city[e.u()] + " – " + city[e.v()] + " (" + e.w() + " km)"));
        System.out.println("cheapest network connecting all six cities: " + total + " km");
    }
}
```

- **BFS** finds shortest paths in unweighted graphs (every step costs 1), such as grids and puzzles; **Dijkstra** (Module 9) handles non-negative weights; **Bellman-Ford** handles negative weights.
- **DFS** explores as deep as possible first: cycle detection, topological order (Module 15), connected components, maze generation.
- A **minimum spanning tree** connects all vertices with the least total edge weight. **Kruskal's** greedy algorithm adds edges in increasing weight unless they would close a cycle, which union-find (Module 17) detects in nearly O(1).

## 18.7 Backtracking

**Backtracking** explores a tree of partial solutions, extending one choice at a time and **undoing** it when it leads to a dead end. Pruning invalid partial solutions early is what makes it feasible.

```java
import java.util.ArrayList;
import java.util.List;

class Main {
    static int solutions;
    static List<int[]> firstSolution = new ArrayList<>();

    static void queens(int n, int row, int[] cols, boolean[] usedCol, boolean[] diag1, boolean[] diag2) {
        if (row == n) {
            if (solutions++ == 0) firstSolution.add(cols.clone());
            return;
        }
        for (int c = 0; c < n; c++) {
            if (usedCol[c] || diag1[row + c] || diag2[row - c + n - 1]) continue;   // prune attacked squares
            cols[row] = c;
            usedCol[c] = diag1[row + c] = diag2[row - c + n - 1] = true;           // choose
            queens(n, row + 1, cols, usedCol, diag1, diag2);                        // explore
            usedCol[c] = diag1[row + c] = diag2[row - c + n - 1] = false;          // un-choose
        }
    }

    static void permutations(String prefix, String rest, List<String> out) {
        if (rest.isEmpty()) {
            out.add(prefix);
            return;
        }
        for (int i = 0; i < rest.length(); i++) {
            if (rest.indexOf(rest.charAt(i)) != i) continue;                         // skip duplicate letters
            permutations(prefix + rest.charAt(i), rest.substring(0, i) + rest.substring(i + 1), out);
        }
    }

    public static void main(String[] args) {
        for (int n = 4; n <= 10; n++) {
            solutions = 0;
            firstSolution.clear();
            queens(n, 0, new int[n], new boolean[n], new boolean[2 * n - 1], new boolean[2 * n - 1]);
            System.out.printf("%2d queens: %5d solutions%n", n, solutions);
            if (n == 8) {
                for (int c : firstSolution.get(0)) {
                    System.out.println("     " + ".".repeat(c) + "Q" + ".".repeat(n - c - 1));
                }
            }
        }
        List<String> perms = new ArrayList<>();
        permutations("", "aabc", perms);
        System.out.println(perms.size() + " distinct permutations of aabc: " + perms);
    }
}
```

The three boolean arrays mark columns and the two diagonal directions (`row + col` is constant on one, `row − col` on the other), so each safety check is O(1). The pattern **choose → explore → un-choose** appears in every backtracking algorithm: Sudoku, subsets, combinations, regular-expression matching.

:::exercise Subsets that sum to a target
Write `static List<List<Integer>> subsetsWithSum(int[] nums, int target)` in class `SubsetSum` returning every subset (as lists of values in the order they appear in `nums`) whose sum is `target`. `nums` contains positive integers, possibly with duplicates; don't return the same subset twice. Sort a copy first, skip duplicate values at the same depth, and prune when the running sum exceeds the target. Return subsets in lexicographic order of their sorted values.

```java starter
import java.util.List;

class SubsetSum {
    static List<List<Integer>> subsetsWithSum(int[] nums, int target) {
        return List.of();
    }
}
```

```java solution
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

class SubsetSum {
    static List<List<Integer>> subsetsWithSum(int[] nums, int target) {
        int[] a = nums.clone();
        Arrays.sort(a);
        List<List<Integer>> out = new ArrayList<>();
        search(a, 0, target, new ArrayList<>(), out);
        return out;
    }

    private static void search(int[] a, int start, int remaining, List<Integer> chosen, List<List<Integer>> out) {
        if (remaining == 0) {
            out.add(List.copyOf(chosen));
            return;
        }
        for (int i = start; i < a.length; i++) {
            if (i > start && a[i] == a[i - 1]) {
                continue;                       // same value at the same depth: would repeat a subset
            }
            if (a[i] > remaining) {
                break;                          // sorted: every later value is too big as well
            }
            chosen.add(a[i]);
            search(a, i + 1, remaining - a[i], chosen, out);
            chosen.remove(chosen.size() - 1);
        }
    }
}
```

```java tests
import java.util.List;

class Main {
    public static void main(String[] args) {
        Check.eq("10 from {10,1,2,7,6,1,5}", () -> SubsetSum.subsetsWithSum(new int[] {10, 1, 2, 7, 6, 1, 5}, 8),
                List.of(List.of(1, 1, 6), List.of(1, 2, 5), List.of(1, 7), List.of(2, 6)));
        Check.eq("no solution", () -> SubsetSum.subsetsWithSum(new int[] {5, 7}, 3), List.of());
        Check.eq("target 0 gives the empty subset", () -> SubsetSum.subsetsWithSum(new int[] {1, 2}, 0), List.of(List.of()));
        Check.eq("duplicates only", () -> SubsetSum.subsetsWithSum(new int[] {2, 2, 2, 2}, 4), List.of(List.of(2, 2)));
        Check.ok("input not modified", () -> { int[] in = {3, 1, 2}; SubsetSum.subsetsWithSum(in, 3); return in[0] == 3; });
        Check.done();
    }
}
```

**Line by line.** Sorting puts equal values next to each other and lets the loop `break` as soon as a value exceeds the remaining sum. At each depth, the loop chooses which element comes next; skipping a value equal to the previous one *at the same depth* prevents two branches from producing the same subset (the first `1` and the second `1` would otherwise each start an identical `[1, 2, 5]`), while still allowing both `1`s in one subset at different depths. `List.copyOf` saves a snapshot, because `chosen` keeps changing as the search backtracks.
:::

## 18.8 Two pointers, sliding windows and string search

Many array and string problems that look quadratic have O(n) solutions where two indices move in one direction only.

```java
import java.util.HashMap;
import java.util.Map;

class Main {
    static int longestUniqueSubstring(String s) {            // sliding window with a "last seen" map
        Map<Character, Integer> last = new HashMap<>();
        int best = 0, left = 0;
        for (int right = 0; right < s.length(); right++) {
            Integer prev = last.put(s.charAt(right), right);
            if (prev != null && prev >= left) left = prev + 1;   // shrink past the duplicate
            best = Math.max(best, right - left + 1);
        }
        return best;
    }

    static int[] kmpTable(String p) {                         // longest proper prefix that is also a suffix
        int[] fail = new int[p.length()];
        for (int i = 1, k = 0; i < p.length(); i++) {
            while (k > 0 && p.charAt(i) != p.charAt(k)) k = fail[k - 1];
            if (p.charAt(i) == p.charAt(k)) k++;
            fail[i] = k;
        }
        return fail;
    }

    static int countOccurrences(String text, String p) {      // Knuth–Morris–Pratt: O(n + m)
        int[] fail = kmpTable(p);
        int count = 0;
        for (int i = 0, k = 0; i < text.length(); i++) {
            while (k > 0 && text.charAt(i) != p.charAt(k)) k = fail[k - 1];
            if (text.charAt(i) == p.charAt(k)) k++;
            if (k == p.length()) {
                count++;
                k = fail[k - 1];                              // allow overlapping matches
            }
        }
        return count;
    }

    public static void main(String[] args) {
        System.out.println(longestUniqueSubstring("abcabcbb") + " " + longestUniqueSubstring("pwwkew") + " " + longestUniqueSubstring("dvdf"));
        System.out.println(java.util.Arrays.toString(kmpTable("ABABCABAB")));
        String dna = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB".repeat(2000);
        long t = System.nanoTime();
        int n = countOccurrences(dna, "AAAAAAAAAAAAAAAAAAAAAB");
        System.out.printf("%d occurrences in %d characters, found in %.1f ms%n", n, dna.length(), (System.nanoTime() - t) / 1e6);
    }
}
```

KMP never moves backwards in the text: when a mismatch happens after a partial match, the failure table says how much of the pattern still matches, so the total work is O(n + m) even on inputs like the repetitive "DNA" above, where a naive search does O(n × m) comparisons.

:::exercise Two pointers on a sorted array
Write in class `TwoPtr`:

- `static int[] pairWithSum(int[] sorted, int target)`: indices `{i, j}` with `i < j` and `sorted[i] + sorted[j] == target`, or `null`, in O(n);
- `static int removeDuplicates(int[] sorted)`: compact the sorted array in place so its first k elements are the distinct values, and return k;
- `static int maxWater(int[] heights)`: the "container with most water", max over `i < j` of `(j − i) × min(h[i], h[j])`, in O(n).

```java starter
class TwoPtr {
    static int[] pairWithSum(int[] sorted, int target) {
        return null;
    }

    static int removeDuplicates(int[] sorted) {
        return 0;
    }

    static int maxWater(int[] heights) {
        return 0;
    }
}
```

```java solution
class TwoPtr {
    static int[] pairWithSum(int[] sorted, int target) {
        int i = 0, j = sorted.length - 1;
        while (i < j) {
            long s = (long) sorted[i] + sorted[j];
            if (s == target) {
                return new int[] {i, j};
            }
            if (s < target) {
                i++;
            } else {
                j--;
            }
        }
        return null;
    }

    static int removeDuplicates(int[] sorted) {
        int k = 0;
        for (int x : sorted) {
            if (k == 0 || sorted[k - 1] != x) {
                sorted[k++] = x;
            }
        }
        return k;
    }

    static int maxWater(int[] h) {
        int i = 0, j = h.length - 1, best = 0;
        while (i < j) {
            best = Math.max(best, (j - i) * Math.min(h[i], h[j]));
            if (h[i] < h[j]) {
                i++;
            } else {
                j--;
            }
        }
        return best;
    }
}
```

```java tests
import java.util.Arrays;

class Main {
    public static void main(String[] args) {
        Check.eq("pairWithSum", () -> TwoPtr.pairWithSum(new int[] {1, 3, 4, 6, 8, 11}, 10), new int[] {2, 3});
        Check.ok("pairWithSum none", () -> TwoPtr.pairWithSum(new int[] {1, 2, 3}, 100) == null);
        Check.ok("pairWithSum no overflow", () -> TwoPtr.pairWithSum(new int[] {Integer.MAX_VALUE - 1, Integer.MAX_VALUE}, -3) == null);
        Check.eq("removeDuplicates", () -> { int[] a = {1, 1, 2, 3, 3, 3, 7}; int k = TwoPtr.removeDuplicates(a); return Arrays.toString(Arrays.copyOf(a, k)); }, "[1, 2, 3, 7]");
        Check.eq("removeDuplicates empty", () -> TwoPtr.removeDuplicates(new int[0]), 0);
        Check.eq("maxWater", () -> TwoPtr.maxWater(new int[] {1, 8, 6, 2, 5, 4, 8, 3, 7}), 49);
        Check.done();
    }
}
```

**Line by line.** For a pair with a given sum, starting from both ends works because the array is sorted: if the sum is too small, the only way to increase it is to move the left pointer right; if too large, move the right pointer left. Each step discards one candidate, so it's O(n). The sum is computed as `long` to avoid overflow. `removeDuplicates` keeps a write index `k` behind the read position. For the water container, the shorter wall limits the area, and moving the taller wall inward can never help (the width shrinks and the height can't exceed the shorter wall), so the pointer at the shorter wall moves.
:::

## Challenge questions

**1.** Why does `java.util.Arrays.sort` use different algorithms for `int[]` and for `Object[]`?

:::answer Answer
For objects, **stability** matters (equal elements keep their order, so multi-key sorts can be done in passes), and comparisons through `compareTo` are relatively expensive while moving references is cheap: TimSort is stable and minimises comparisons, especially on partially ordered real-world data. For primitives, stability is meaningless (equal ints are indistinguishable), and dual-pivot quicksort is faster in practice thanks to fewer memory writes and good cache behaviour; its rare worst case is guarded by switching strategies when recursion gets too deep.
:::

**2.** How do you recognise that a problem can be solved by dynamic programming?

:::answer Answer
Two properties: **optimal substructure** (an optimal solution is built from optimal solutions of subproblems, as the shortest path to Z through Y uses a shortest path to Y) and **overlapping subproblems** (a naive recursion solves the same subproblems again and again, as in Fibonacci or LCS). Typical signs: "count the number of ways", "minimum/maximum cost", decisions made in sequence over a string, array or grid, and a brute-force recursion whose arguments take only polynomially many distinct values.
:::

**3.** Quicksort with the first element as pivot is given an already sorted array of 100 000 elements in Java. What happens?

:::answer Answer
Every partition splits off just one element, so the running time is O(n²) (about 5 × 10⁹ comparisons) and, with a plain recursive implementation, the recursion depth reaches n, causing a `StackOverflowError` long before it finishes. Random (or median-of-three) pivots and recursing into the smaller side while looping on the larger, as in 18.2, fix both problems.
:::

## Module project: a diff tool

**Goal.** Write a line-based **diff**, like the Unix `diff -u` and `git diff` commands:

- compute the **longest common subsequence of lines** between an old and a new version of a text;
- produce an **edit script**: lines kept (` `), removed (`-`) and added (`+`);
- group changes into **hunks** with up to 2 lines of unchanged context around them, with headers `@@ -a,b +c,d @@` (old start and length, new start and length, 1-based);
- **apply** a diff to the old text to reconstruct the new one, and check that the round trip works;
- report statistics: lines added, removed and unchanged.

:::answer Full solution with line-by-line explanation
```java
import java.util.ArrayList;
import java.util.List;

record Edit(char op, String line, int oldNo, int newNo) {}   // op: ' ' keep, '-' remove, '+' add; numbers are 1-based, 0 if absent

class Main {
    static List<Edit> diff(List<String> a, List<String> b) {
        int m = a.size(), n = b.size();
        int[][] lcs = new int[m + 1][n + 1];
        for (int i = m - 1; i >= 0; i--) {                      // suffix table: lcs[i][j] = LCS of a[i..], b[j..]
            for (int j = n - 1; j >= 0; j--) {
                lcs[i][j] = a.get(i).equals(b.get(j)) ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
            }
        }
        List<Edit> script = new ArrayList<>();
        int i = 0, j = 0;
        while (i < m || j < n) {
            if (i < m && j < n && a.get(i).equals(b.get(j))) {
                script.add(new Edit(' ', a.get(i), ++i, ++j));
            } else if (i < m && (j == n || lcs[i + 1][j] >= lcs[i][j + 1])) {
                script.add(new Edit('-', a.get(i), ++i, 0));
            } else {
                script.add(new Edit('+', b.get(j), 0, ++j));
            }
        }
        return script;
    }

    static List<String> unified(List<Edit> script, int context) {
        List<String> out = new ArrayList<>();
        int k = 0;
        while (k < script.size()) {
            while (k < script.size() && script.get(k).op() == ' ') k++;       // find the next change
            if (k == script.size()) break;
            int start = Math.max(0, k - context), end = k;
            while (end < script.size()) {                                     // extend while changes are close together
                if (script.get(end).op() != ' ') { end++; continue; }
                int run = end;
                while (run < script.size() && script.get(run).op() == ' ') run++;
                if (run == script.size() || run - end > 2 * context) { end = Math.min(script.size(), end + context); break; }
                end = run;
            }
            List<Edit> hunk = script.subList(start, end);
            int oldStart = 0, oldLen = 0, newStart = 0, newLen = 0;
            for (Edit e : hunk) {
                if (e.op() != '+') { if (oldStart == 0) oldStart = e.oldNo(); oldLen++; }
                if (e.op() != '-') { if (newStart == 0) newStart = e.newNo(); newLen++; }
            }
            out.add(String.format("@@ -%d,%d +%d,%d @@", oldStart, oldLen, newStart, newLen));
            for (Edit e : hunk) out.add(e.op() + e.line());
            k = end;
        }
        return out;
    }

    static List<String> apply(List<String> old, List<Edit> script) {
        List<String> out = new ArrayList<>();
        int i = 0;
        for (Edit e : script) {
            switch (e.op()) {
                case ' ' -> {
                    if (!old.get(i).equals(e.line())) throw new IllegalStateException("context mismatch at line " + (i + 1));
                    out.add(old.get(i++));
                }
                case '-' -> {
                    if (!old.get(i).equals(e.line())) throw new IllegalStateException("removal mismatch at line " + (i + 1));
                    i++;
                }
                case '+' -> out.add(e.line());
                default -> throw new IllegalArgumentException("bad op " + e.op());
            }
        }
        return out;
    }

    public static void main(String[] args) {
        List<String> before = """
                import java.util.List;

                class Greeter {
                    private final String name;

                    Greeter(String name) {
                        this.name = name;
                    }

                    String greet() {
                        return "Hello, " + name;
                    }

                    static void main(String[] args) {
                        System.out.println(new Greeter("world").greet());
                    }
                }""".lines().toList();
        List<String> after = """
                import java.util.List;
                import java.util.Objects;

                class Greeter {
                    private final String name;

                    Greeter(String name) {
                        this.name = Objects.requireNonNull(name);
                    }

                    String greet() {
                        return "Hello, " + name;
                    }

                    String greetLoudly() {
                        return greet().toUpperCase() + "!";
                    }

                    static void main(String[] args) {
                        System.out.println(new Greeter("world").greetLoudly());
                    }
                }""".lines().toList();

        List<Edit> script = diff(before, after);
        System.out.println("--- Greeter.java (old)");
        System.out.println("+++ Greeter.java (new)");
        unified(script, 2).forEach(System.out::println);

        long added = script.stream().filter(e -> e.op() == '+').count();
        long removed = script.stream().filter(e -> e.op() == '-').count();
        long kept = script.size() - added - removed;
        System.out.printf("%n%d insertions(+), %d deletions(-), %d unchanged lines%n", added, removed, kept);
        System.out.println("applying the diff reproduces the new file: " + apply(before, script).equals(after));
    }
}
```

**The LCS table.** Lines are compared as whole strings (`equals`), so the alphabet is "all possible lines". The table is filled from the **end** (`lcs[i][j]` = LCS of the suffixes `a[i..]` and `b[j..]`), which lets the edit script be produced by walking **forwards** from `(0, 0)`. At each step: equal lines are kept; otherwise the walk follows the direction that preserves the longest LCS, preferring a removal when both are equally good, so that in each changed block the removed lines come before the added ones, as in `git diff`.

**The edit script** records each line with its old and new line numbers (1-based, 0 when the line doesn't exist on that side). An LCS-based diff produces a **minimal** script: no shorter sequence of line insertions and deletions turns the old file into the new one.

**Hunks.** `unified` finds each change, starts `context` lines earlier, and extends the hunk over further changes as long as the unchanged gap between them is at most `2 × context` lines (otherwise their contexts wouldn't overlap and a new hunk starts). The header gives each side's first line number and length, counting context lines on both sides, removals only on the old side and additions only on the new side.

**Applying** the script walks the old file, checking that every kept and removed line really matches, as `patch` does; a mismatch means the diff was made against a different version.

**Performance.** The table is O(m × n) in time and memory: fine for files of a few thousand lines. Real tools use **Myers' algorithm** (O((m + n) × d), where d is the number of differences, very fast when files are similar) and hash each line once so comparisons are integer comparisons.

**Extensions.** Read two files given on the command line (Module 14); hash lines into `int`s before diffing; implement Myers' O(nd) algorithm and compare speeds; add word-level diffs inside changed lines; parse a unified diff back into an edit script and apply it.
:::
