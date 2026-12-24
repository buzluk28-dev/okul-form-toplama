package tr.buzluk.seslidurak;

import java.util.*;

/** Yürürken kaydedilen konumları temiz bir yola çevirir. Android'e bağımlı değildir. */
public final class Track {
    private Track() {}

    /** raw: {enlem, boylam, sapma}. Sonuç: birkaç köşeli sade çizgi. */
    public static List<double[]> clean(List<double[]> raw) {
        List<double[]> a = new ArrayList<>();
        for (double[] p : raw) {
            if (p[2] > 25) continue;
            // Tek saniyede 12 metreden uzağa sıçrayan konum yürüyüş değildir; art arda gelirse gerçek kabul edilir.
            if (!a.isEmpty()) { double[] q = a.get(a.size() - 1); if (TripEngine.dist(q[0], q[1], p[0], p[1]) > 12 && q[2] >= 0) { a.set(a.size() - 1, new double[]{q[0], q[1], -1}); continue; } }
            a.add(new double[]{p[0], p[1], 0});
        }
        if (a.size() < 5) return new ArrayList<>();
        List<double[]> s = new ArrayList<>();
        for (int i = 0; i < a.size(); i++) {
            int w = Math.min(4, Math.min(i, a.size() - 1 - i)); if (i == 0 || i == a.size() - 1) w = 0;
            double x = 0, y = 0; int n = 0; for (int j = i - w; j <= i + w; j++) { x += a.get(j)[0]; y += a.get(j)[1]; n++; }
            double[] c = {x / n, y / n};
            if (s.isEmpty() || TripEngine.dist(s.get(s.size() - 1)[0], s.get(s.size() - 1)[1], c[0], c[1]) >= 5) s.add(c);
        }
        double[] end = {0, 0}; int k = Math.min(4, a.size()); for (int i = a.size() - k; i < a.size(); i++) { end[0] += a.get(i)[0] / k; end[1] += a.get(i)[1] / k; }
        if (TripEngine.dist(s.get(s.size() - 1)[0], s.get(s.size() - 1)[1], end[0], end[1]) > 3) s.add(end);
        if (s.size() < 2) return new ArrayList<>();
        double[] st = {0, 0}; for (int i = 0; i < k; i++) { st[0] += a.get(i)[0] / k; st[1] += a.get(i)[1] / k; } s.set(0, st);
        return straighten(simplify(s, 8));
    }

    /** Konum oynamasından doğan küçük kırılmaları atar; gerçek köşeler kalır. */
    static List<double[]> straighten(List<double[]> in) {
        List<double[]> p = new ArrayList<>(in);
        while (p.size() > 2) {
            int at = -1; double min = 1;
            for (int i = 1; i + 1 < p.size(); i++) {
                double[] u = xy(p.get(i - 1), p.get(i)), v = xy(p.get(i), p.get(i + 1)); double ang = Math.abs(Math.toDegrees(Math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])));
                double o = off(p.get(i - 1), p.get(i + 1), p.get(i));
                double score = Math.min(o / 12, ang / 30); if (o < 20 && score < min) { min = score; at = i; }
            }
            if (at < 0) break; p.remove(at);
        }
        return p;
    }

    static List<double[]> simplify(List<double[]> p, double tol) {
        boolean[] keep = new boolean[p.size()]; keep[0] = keep[p.size() - 1] = true; Deque<int[]> st = new ArrayDeque<>(); st.push(new int[]{0, p.size() - 1});
        while (!st.isEmpty()) {
            int[] r = st.pop(); double best = tol; int at = -1;
            for (int i = r[0] + 1; i < r[1]; i++) { double d = off(p.get(r[0]), p.get(r[1]), p.get(i)); if (d > best) { best = d; at = i; } }
            if (at > 0) { keep[at] = true; st.push(new int[]{r[0], at}); st.push(new int[]{at, r[1]}); }
        }
        List<double[]> o = new ArrayList<>(); for (int i = 0; i < keep.length; i++) if (keep[i]) o.add(p.get(i)); return o;
    }
    private static double[] xy(double[] o, double[] p) { return new double[]{(p[1] - o[1]) * Math.cos(Math.toRadians(o[0])) * 111195, (p[0] - o[0]) * 111195}; }
    /** p noktasının a-b parçasına uzaklığı. */
    static double off(double[] a, double[] b, double[] p) {
        double[] v = xy(a, b), w = xy(a, p); double l = v[0] * v[0] + v[1] * v[1], t = l == 0 ? 0 : Math.max(0, Math.min(1, (v[0] * w[0] + v[1] * w[1]) / l));
        return Math.hypot(w[0] - t * v[0], w[1] - t * v[1]);
    }
    public static double length(List<double[]> p) { double d = 0; for (int i = 1; i < p.size(); i++) d += TripEngine.dist(p.get(i - 1)[0], p.get(i - 1)[1], p.get(i)[0], p.get(i)[1]); return d; }

    /** Yola en yakın yerden başlayan kalan yol; yola uzaksa null. */
    public static List<double[]> from(List<double[]> p, double lat, double lng, double max) {
        double best = max; int at = -1; double[] me = {lat, lng};
        for (int i = 0; i + 1 < p.size(); i++) { double d = off(p.get(i), p.get(i + 1), me); if (d < best) { best = d; at = i; } }
        if (at < 0) return null;
        double[] a = p.get(at), v = xy(a, p.get(at + 1)), w = xy(a, me); double l = v[0] * v[0] + v[1] * v[1], t = l == 0 ? 0 : Math.max(0, Math.min(1, (v[0] * w[0] + v[1] * w[1]) / l));
        List<double[]> r = new ArrayList<>(); double[] b = p.get(at + 1);
        if (t < 0.98) r.add(new double[]{a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t});
        r.addAll(p.subList(at + 1, p.size())); return r;
    }

    /** Yolun sonuna gelirken hedef hangi elde kalır: "sol", "sağ" ya da belirsizse boş. */
    public static String side(List<double[]> p, double lat, double lng) {
        if (p.size() < 2) return "";
        double[] e = p.get(p.size() - 1), s = e; double d = 0;
        for (int i = p.size() - 2; i >= 0 && d < 20; i--) { d += TripEngine.dist(p.get(i)[0], p.get(i)[1], s[0], s[1]); s = p.get(i); }
        if (d < 5) return "";
        double[] v = xy(s, e), w = xy(e, new double[]{lat, lng}); double lateral = (v[0] * w[1] - v[1] * w[0]) / Math.hypot(v[0], v[1]);
        return lateral > 4 ? "sol" : lateral < -4 ? "sağ" : "";
    }
}
