package tr.buzluk.seslidurak;

import java.util.*;

/** Yapılan yolculuğun aynı hatlarla dönüşünü bulur. Hat listesinde gidiş ve dönüş durakları art arda sıralıdır. */
public final class Reverse {
    private Reverse() {}
    private static final double FAR = 1200, PER_STOP = 60;

    /** lines ve trip gidiş sırasındadır; trip {biniş, iniş} sırası tutar. Sonuç dönüş sırasındadır, bulunamazsa null. */
    public static List<int[]> find(List<List<Stop>> lines, List<int[]> trip) {
        List<List<int[]>> opt = new ArrayList<>(); List<double[]> sum = new ArrayList<>(); List<int[]> prev = new ArrayList<>(); int n = lines.size();
        for (int r = 0; r < n; r++) {
            List<Stop> l = lines.get(n - 1 - r); int[] t = trip.get(n - 1 - r); Stop a = l.get(t[0]), d = l.get(t[1]); List<int[]> o = new ArrayList<>();
            if (!a.hasPos() || !d.hasPos()) return null;
            for (int i = 0; i < l.size(); i++) if (gap(l.get(i), d) <= FAR) for (int j = i + 1; j < l.size(); j++) if (gap(l.get(j), a) <= FAR && gap(l.get(i), l.get(j)) >= gap(a, d) / 2) o.add(new int[]{i, j});
            if (o.isEmpty()) return null;
            double[] s = new double[o.size()]; int[] p = new int[o.size()];
            for (int k = 0; k < s.length; k++) {
                int[] x = o.get(k); double own = gap(l.get(x[0]), d) + gap(l.get(x[1]), a) + PER_STOP * (x[1] - x[0]); s[k] = own;
                if (r == 0) continue;
                // Aktarmada iki durak birbirine de yakın olmalı.
                List<Stop> b = lines.get(n - r); double best = Double.MAX_VALUE;
                for (int q = 0; q < opt.get(r - 1).size(); q++) { double c = sum.get(r - 1)[q] + 2 * gap(b.get(opt.get(r - 1).get(q)[1]), l.get(x[0])); if (c < best) { best = c; p[k] = q; } }
                s[k] = own + best;
            }
            opt.add(o); sum.add(s); prev.add(p);
        }
        int k = 0; double[] e = sum.get(n - 1); for (int i = 1; i < e.length; i++) if (e[i] < e[k]) k = i;
        LinkedList<int[]> out = new LinkedList<>(); for (int r = n - 1; r >= 0; r--) { out.addFirst(opt.get(r).get(k)); k = prev.get(r)[k]; }
        return out;
    }
    static double gap(Stop a, Stop b) { return a.hasPos() && b.hasPos() ? TripEngine.dist(a.lat, a.lng, b.lat, b.lng) : 1e9; }
}
