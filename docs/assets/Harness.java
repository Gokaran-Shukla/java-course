/* ---------------- Java Mastery test harness ---------------- */
final class Check {
    private static int pass, fail;
    private Check() {}
    private static void report(boolean ok, String label, String msg) {
        if (ok) { pass++; System.out.println("\n@@CM:PASS@@" + label); }
        else { fail++; System.out.println("\n@@CM:FAIL@@" + label + "@@" + msg.replace('\n', ' ')); }
        System.out.flush();
    }
    private static String show(Object o) {
        if (o == null) return "null";
        if (o instanceof String s) return "\"" + s + "\"";
        if (o instanceof Character c) return "'" + c + "'";
        if (o.getClass().isArray()) return java.util.Arrays.deepToString(new Object[] {o}).replaceAll("^\\[|\\]$", "");
        return String.valueOf(o);
    }
    private static boolean same(Object a, Object b) {
        if (a instanceof Number x && b instanceof Number y && !(a instanceof Double || a instanceof Float || b instanceof Double || b instanceof Float))
            return x.longValue() == y.longValue();
        return java.util.Objects.deepEquals(a, b);
    }
    /** The expression must be true. */
    static void ok(String label, java.util.function.BooleanSupplier cond) {
        try { report(cond.getAsBoolean(), label, "condition is false"); }
        catch (Throwable t) { report(false, label, "threw " + t); }
    }
    /** The value must equal the expected one (arrays compared element by element; integer types compared by value). */
    static void eq(String label, java.util.concurrent.Callable<?> got, Object expected) {
        try { Object g = got.call(); report(same(g, expected), label, "got " + show(g) + ", expected " + show(expected)); }
        catch (Throwable t) { report(false, label, "threw " + t); }
    }
    /** Floating-point comparison within an absolute tolerance. */
    static void close(String label, java.util.concurrent.Callable<? extends Number> got, double expected, double tol) {
        try { double g = got.call().doubleValue(); report(Math.abs(g - expected) <= tol, label, "got " + g + ", expected " + expected + " ± " + tol); }
        catch (Throwable t) { report(false, label, "threw " + t); }
    }
    /** The code must throw an exception of the given type (or a subtype). */
    static void throwsEx(String label, Class<? extends Throwable> type, Runnable code) {
        try { code.run(); report(false, label, "no exception was thrown (expected " + type.getSimpleName() + ")"); }
        catch (Throwable t) { report(type.isInstance(t), label, "threw " + t + " instead of " + type.getSimpleName()); }
    }
    /** Print the summary; call once at the end of main. */
    static void done() {
        System.out.println("\n@@CM:END@@" + pass + "/" + (pass + fail));
        System.out.flush();
        System.exit(fail == 0 ? 0 : 1);
    }
}
/* ---------------- end of harness ---------------- */
