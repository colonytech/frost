import java.io.*;
import java.lang.reflect.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import jdk.internal.misc.Unsafe;

/* Ask: the java machine is handed the same numbers as a braid and says what it makes of them.
 *
 * it is given the game's own files, a list of methods and a place to write. for each method the list says which things to lay
 * (C), which numbers go where (I), and what to read afterwards (O). for each handing (V) the things are laid new, each of the
 * kind named, their places filled, the method run, and one line written: the numbers the method read from its classes, then
 * what it handed back and what it left in the things it was handed, or that it stopped with an error. a fraction is written as
 * its bits, with one pattern for what is no number. nothing of the game is kept. */
public class Ask {
    static final Unsafe U = Unsafe.getUnsafe();
    static ClassLoader cl;
    static final Map<String, Field> fields = new HashMap<>();
    static volatile long beat = System.nanoTime();
    static String d(Class<?> c) {
        if (c.isArray()) return "[" + d(c.getComponentType());
        if (c == int.class) return "I"; if (c == long.class) return "J"; if (c == float.class) return "F"; if (c == double.class) return "D";
        if (c == boolean.class) return "Z"; if (c == byte.class) return "B"; if (c == char.class) return "C"; if (c == short.class) return "S";
        return c == void.class ? "V" : "L" + c.getName().replace('.', '/') + ";";
    }
    static Object box(char t, long v) {
        switch (t) {
            case 'I': return (int) v; case 'J': return v; case 'F': return Float.intBitsToFloat((int) v); case 'D': return Double.longBitsToDouble(v);
            case 'Z': return v != 0; case 'B': return (byte) v; case 'C': return (char) v; default: return (short) v;
        }
    }
    static long held(Object o) {
        if (o instanceof Integer) return (Integer) o; if (o instanceof Long) return (Long) o; if (o instanceof Float) return Float.floatToIntBits((Float) o);
        if (o instanceof Double) return Double.doubleToLongBits((Double) o); if (o instanceof Boolean) return ((Boolean) o) ? 1 : 0;
        if (o instanceof Byte) return (Byte) o; if (o instanceof Character) return (Character) o; return (Short) o;
    }
    static Field field(String owner, String name, String desc) throws Exception {
        String k = owner + " " + name + " " + desc; Field f = fields.get(k);
        if (f == null) {
            for (Field y : Class.forName(owner, true, cl).getDeclaredFields()) if (y.getName().equals(name) && d(y.getType()).equals(desc)) f = y;
            if (f == null) throw new NoSuchFieldException(k);
            fields.put(k, f);
        }
        return f;
    }
    static void put(Object o, long at, char t, long v) {
        switch (t) {
            case 'I': U.putInt(o, at, (int) v); break; case 'J': U.putLong(o, at, v); break; case 'F': U.putFloat(o, at, Float.intBitsToFloat((int) v)); break;
            case 'D': U.putDouble(o, at, Double.longBitsToDouble(v)); break; case 'Z': U.putBoolean(o, at, v != 0); break; case 'B': U.putByte(o, at, (byte) v); break;
            case 'C': U.putChar(o, at, (char) v); break; default: U.putShort(o, at, (short) v);
        }
    }
    static long get(Object o, long at, char t) {
        switch (t) {
            case 'I': return U.getInt(o, at); case 'J': return U.getLong(o, at); case 'F': return Float.floatToIntBits(U.getFloat(o, at));
            case 'D': return Double.doubleToLongBits(U.getDouble(o, at)); case 'Z': return U.getBoolean(o, at) ? 1 : 0; case 'B': return U.getByte(o, at);
            case 'C': return U.getChar(o, at); default: return U.getShort(o, at);
        }
    }
    static long stat(String[] s) throws Exception { Field f = field(s[2], s[3], s[4]); return get(U.staticFieldBase(f), U.staticFieldOffset(f), s[4].charAt(0)); }
    static long at(String[] q, int j) throws Exception { return U.objectFieldOffset(field(q[j], q[j + 1], q[j + 2])); }

    public static void main(String[] a) throws Exception {
        List<URL> u = new ArrayList<>();
        for (String p : Files.readAllLines(Paths.get(a[0]))) u.add(new File(p).toURI().toURL());
        cl = new URLClassLoader(u.toArray(new URL[0]), Ask.class.getClassLoader());
        BufferedReader in = new BufferedReader(new FileReader(a[1]));
        PrintWriter out = new PrintWriter(new BufferedWriter(new FileWriter(a[2])));
        int from = a.length > 3 ? Integer.parseInt(a[3]) : 0;
        Thread watch = new Thread(() -> {                                                 // a method that never comes back stops the machine, and the next is asked afresh
            for (;;) { try { Thread.sleep(1000); } catch (InterruptedException e) { return; } if (System.nanoTime() - beat > 30_000_000_000L) Runtime.getRuntime().halt(3); }
        });
        watch.setDaemon(true); watch.start();
        String line = in.readLine();
        while (line != null && line.startsWith("W ")) {                                   // the game is woken the way it wakes itself
            String[] w = line.split(" ");
            try { Method m = Class.forName(w[1], true, cl).getDeclaredMethod(w[2]); m.setAccessible(true); m.invoke(null); out.println("W woke " + w[3]); }
            catch (Throwable e) { out.println("W slept " + w[3] + " " + (e.getCause() != null ? e.getCause() : e).getClass().getSimpleName()); }
            line = in.readLine();
        }
        while (line != null) {
            String[] h = line.split(" "); String idx = h[1];
            int nt = Integer.parseInt(h[6]), ni = Integer.parseInt(h[7]), no = Integer.parseInt(h[8]);
            String[][] C = new String[nt][], I = new String[ni][], O = new String[no][];
            for (int i = 0; i < nt; i++) C[i] = in.readLine().split(" ");
            for (int i = 0; i < ni; i++) I[i] = in.readLine().split(" ");
            for (int i = 0; i < no; i++) O[i] = in.readLine().split(" ");
            List<String> vs = new ArrayList<>();
            while ((line = in.readLine()) != null && line.startsWith("V")) vs.add(line);
            if (Integer.parseInt(idx) < from) continue;
            beat = System.nanoTime();
            try {
                Class<?> c = Class.forName(h[2], true, cl); Method m = null;
                for (Method x : c.getDeclaredMethods()) {
                    if (!x.getName().equals(h[3])) continue;
                    StringBuilder sb = new StringBuilder("(");
                    for (Class<?> p : x.getParameterTypes()) sb.append(d(p));
                    if (sb.append(")").append(d(x.getReturnType())).toString().equals(h[4])) m = x;
                }
                m.setAccessible(true); int np = m.getParameterCount();
                Class<?>[] tc = new Class<?>[nt];
                for (int i = 0; i < nt; i++) tc[i] = Class.forName(C[i][1], true, cl);
                StringBuilder all = new StringBuilder();
                for (String v : vs) {
                    beat = System.nanoTime();
                    String[] p = v.split(" "); Object[] T = new Object[nt]; Object[] args = new Object[np]; Object recv = null; int n = 1; StringBuilder st = new StringBuilder();
                    for (int i = 0; i < nt; i++) T[i] = U.allocateInstance(tc[i]);
                    for (int i = 0; i < nt; i++) {
                        String[] q = C[i];
                        if (q[2].equals("this")) recv = T[i]; else if (q[2].equals("arg")) args[Integer.parseInt(q[3])] = T[i]; else U.putReference(T[Integer.parseInt(q[3])], at(q, 4), T[i]);
                    }
                    for (String[] q : I) {
                        if (q[1].equals("a")) args[Integer.parseInt(q[2])] = box(q[3].charAt(0), Long.parseLong(p[n++]));
                        else if (q[1].equals("f")) put(T[Integer.parseInt(q[2])], at(q, 3), q[5].charAt(0), Long.parseLong(p[n++]));
                        else st.append(' ').append(stat(q));
                    }
                    Object r;
                    try { r = m.invoke(recv, args); }
                    catch (InvocationTargetException e) { if (e.getCause() instanceof LinkageError) throw e.getCause(); all.append("X ").append(idx).append(st).append('\n'); continue; }
                    StringBuilder o = new StringBuilder("R ").append(idx).append(st);
                    for (String[] q : O) {
                        String k = q[1];
                        if (k.equals("r")) o.append(' ').append(held(r));
                        else if (k.equals("rn")) o.append(r == null ? " 1" : " 0");
                        else if (k.equals("ri")) o.append(r == T[Integer.parseInt(q[2])] ? " 1" : " 0");
                        else if (k.equals("rc")) o.append(r != null && r.getClass().getName().equals(q[2]) ? " 1" : " 0");
                        else if (k.equals("rf")) {
                            Object x = r; int nh = Integer.parseInt(q[2]), j = 3;
                            for (int e = 0; e < nh && x != null; e++, j += 3) x = U.getReference(x, at(q, j));
                            j = 3 + 3 * nh;
                            if (x == null) o.append(" N"); else o.append(' ').append(get(x, at(q, j), q[j + 2].charAt(0)));
                        }
                        else if (k.equals("f")) o.append(' ').append(get(T[Integer.parseInt(q[2])], at(q, 3), q[5].charAt(0)));
                        else o.append(' ').append(stat(q));
                    }
                    all.append(o).append('\n');
                }
                out.print(all);
            } catch (Throwable e) { out.println("E " + idx + " " + e.getClass().getSimpleName()); }
            out.flush();
        }
        out.close(); System.exit(0);
    }
}
