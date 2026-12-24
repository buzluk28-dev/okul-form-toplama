package tr.buzluk.seslidurak;

import java.util.*;

/** Sokak sokak yaya yönlendirmesi. Android'e bağımlı değildir. Yaya geçidi, ışık ve trafik bilgisi içermez. */
public final class WalkGuide {
    public interface Listener { void say(String text, boolean urgent); void arrived(); void lostPath(); }

    static final class Turn { double at; double angle; String street; boolean stairs, cross, pre, now; String text; }
    /** Google Haritalar anlatırken yalnızca varış denetlenir. */
    public boolean quiet;
    /** "Köprübaşı durağı sol tarafınızda" gibi; belirsizse boş. */
    private double ankLat = Double.NaN, ankLng, course, far; private long courseAt = -100000;
    public String sideText = ""; private boolean saidSide;

    private final double[] la, ln, cum;           // yol noktaları ve baştan uzaklıkları
    private final List<Turn> turns = new ArrayList<>();
    private final TreeMap<Double, String> streets = new TreeMap<>();
    private final Listener out;
    private double s = 0, off, saidLeft; private long lastSay = -100000, offSince = -1, wrongSince = -1, lastWrong = -100000;
    private boolean started, done, saidOff, saidLost;
    private double curLat = Double.NaN, curLng, curHead = Double.NaN;

    /** Valhalla manevraları: {nokta dizini, tür, sokak adı}. Türler: 8 kavşaktan düz geçiş, 9-11 sağ, 14-16 sol, 12-13 geri, 40 merdiven. */
    public static WalkGuide of(List<double[]> pts, List<Object[]> man, Listener out) {
        WalkGuide g = new WalkGuide(pts, new ArrayList<>(), out); g.turns.clear();
        for (Object[] x : man) {
            int type = (Integer) x[1]; double at = g.cum[Math.min(g.cum.length - 1, (Integer) x[0])]; String name = (String) x[2];
            if (type != 8 && !name.isEmpty()) g.streets.put(at, name);
            Turn t = new Turn(); t.at = at; t.street = name;
            switch (type) {
                case 8: if (name.isEmpty()) continue; t.cross = true; break;
                case 9: t.angle = 50; break; case 10: t.angle = 90; break; case 11: t.angle = 130; break;
                case 14: t.angle = -130; break; case 15: t.angle = -90; break; case 16: t.angle = -50; break;
                case 12: t.angle = 170; break; case 13: t.angle = -170; break; case 40: t.stairs = true; break;
                default: continue;
            }
            Turn p = g.turns.isEmpty() ? null : g.turns.get(g.turns.size() - 1);
            boolean slight = Math.abs(t.angle) == 50;
            // Aynı sokakta kalırken yapılan hafif kıvrılmalar ve art arda gelen minik dönüşler söylenmez.
            if (slight && p != null && name.equals(g.street(at - 1)) ) continue;
            if (p != null && at - p.at < 10) {
                if (t.cross || slight && !p.cross) continue;
                if (p.cross) g.turns.remove(p);
                else if (!p.stairs && !t.stairs) { double sum = p.angle + t.angle; if (Math.abs(sum) < 40) { g.turns.remove(p); continue; } p.angle = Math.max(-170, Math.min(170, sum)); p.street = t.street; continue; }
            }
            g.turns.add(t);
        }
        return g;
    }

    /** steps: {başlangıç noktası dizini, sokak adı, merdiven mi} */
    public WalkGuide(List<double[]> pts, List<Object[]> steps, Listener out) {
        this.out = out; int n = pts.size();
        la = new double[n]; ln = new double[n]; cum = new double[n];
        for (int i = 0; i < n; i++) { la[i] = pts.get(i)[0]; ln[i] = pts.get(i)[1]; if (i > 0) cum[i] = cum[i - 1] + TripEngine.dist(la[i - 1], ln[i - 1], la[i], ln[i]); }
        for (Object[] st : steps) {
            double at = cum[Math.min(n - 1, (Integer) st[0])]; String name = (String) st[1];
            if (name != null && !name.isEmpty()) streets.put(at, name); else if (!streets.containsKey(at)) streets.put(at, "");
            if ((Boolean) st[2]) { Turn t = new Turn(); t.at = at; t.stairs = true; turns.add(t); }
        }
        // Dönüşler yolun biçiminden bulunur: 12 metre öncesi ve sonrasının yönü karşılaştırılır.
        Turn best = null;
        for (int i = 1; i < n - 1; i++) {
            if (cum[i] < 8 || length() - cum[i] < 8) continue;
            double a = diff(dir(cum[i] - 12, cum[i]), dir(cum[i], cum[i] + 12));
            if (Math.abs(a) < 40) continue;
            if (best != null && cum[i] - best.at < 15) { if (Math.abs(a) > Math.abs(best.angle)) { best.at = cum[i]; best.angle = a; } continue; }
            best = new Turn(); best.at = cum[i]; best.angle = a; turns.add(best);
        }
        for (Turn t : turns) t.street = street(t.at + 6);
        turns.sort(Comparator.comparingDouble(t -> t.at));
        saidLeft = length();
    }

    public double length() { return cum.length == 0 ? 0 : cum[cum.length - 1]; }
    public double left() { return Math.max(0, length() - s); }
    public boolean isDone() { return done; }
    public int turnCount() { return turns.size(); }

    private String street(double at) { Map.Entry<Double, String> e = streets.floorEntry(at); return e == null ? "" : e.getValue(); }
    private double[] at(double d) {
        d = Math.max(0, Math.min(length(), d));
        for (int i = 1; i < cum.length; i++) if (d <= cum[i]) {
            double f = cum[i] == cum[i - 1] ? 0 : (d - cum[i - 1]) / (cum[i] - cum[i - 1]);
            return new double[]{la[i - 1] + (la[i] - la[i - 1]) * f, ln[i - 1] + (ln[i] - ln[i - 1]) * f};
        }
        return new double[]{la[la.length - 1], ln[ln.length - 1]};
    }
    private double dir(double a, double b) { double[] p = at(a), q = at(b); return TripEngine.bearing(p[0], p[1], q[0], q[1]); }
    private static double diff(double a, double b) { return ((b - a) % 360 + 540) % 360 - 180; }

    static String turnText(double a) {
        double m = Math.abs(a); String side = a > 0 ? "sağa" : "sola";
        return m > 150 ? "geri dönün" : m > 115 ? "keskin " + side + " dönün" : m < 60 ? "hafif " + side + " dönün" : side + " dönün";
    }
    static String m(double d) { return d >= 1000 ? TripEngine.meters(d) : (d >= 100 ? Math.round(d / 10) * 10 : Math.max(5, Math.round(d / 5) * 5)) + " metre"; }

    /** Yol üzerindeki en yakın nokta: {baştan uzaklık, yola uzaklık}. */
    private double[] project(double a, double b, double from, double to) {
        double bs = 0, bd = Double.MAX_VALUE, k = Math.cos(Math.toRadians(a)) * 111195;
        for (int i = 1; i < cum.length; i++) {
            if (cum[i] < from || cum[i - 1] > to) continue;
            double x = (ln[i] - ln[i - 1]) * k, y = (la[i] - la[i - 1]) * 111195, px = (b - ln[i - 1]) * k, py = (a - la[i - 1]) * 111195;
            double l2 = x * x + y * y, t = l2 == 0 ? 0 : Math.max(0, Math.min(1, (px * x + py * y) / l2)), d = Math.hypot(px - t * x, py - t * y);
            if (d < bd) { bd = d; bs = cum[i - 1] + t * (cum[i] - cum[i - 1]); }
        }
        return new double[]{bs, bd};
    }

    private void say(String t, boolean urgent, long now) { out.say(t, urgent); lastSay = now; saidLeft = left(); }

    /** heading: telefonun ya da yürüyüşün yönü, bilinmiyorsa NaN. */
    public void onLocation(double a, double b, double acc, double heading, long now) {
        if (done || acc > 50 || cum.length < 2) return;
        // Cepteki telefonun pusulası yanıltır: yürürken yön, gidilen yoldan hesaplanır.
        if (Double.isNaN(ankLat)) { ankLat = a; ankLng = b; }
        else if (TripEngine.dist(ankLat, ankLng, a, b) >= 8) { course = TripEngine.bearing(ankLat, ankLng, a, b); courseAt = now; ankLat = a; ankLng = b; }
        curLat = a; curLng = b; curHead = now - courseAt < 14000 ? course : heading;
        double[] p = project(a, b, s - 40, s + 120);
        if (p[1] > 40) { double[] q = project(a, b, 0, length()); if (q[1] < p[1] - 25) p = q; }
        s = p[0]; off = p[1];

        double end = TripEngine.dist(a, b, la[la.length - 1], ln[ln.length - 1]);
        if (end <= (quiet ? 25 : Math.max(12, Math.min(18, acc))) || left() < 4 && off < 20) { done = true; out.arrived(); return; }

        if (!sideText.isEmpty() && !saidSide && left() <= 35 && length() > 60) { saidSide = true; say(m(left()) + " sonra " + sideText + ".", false, now); return; }
        if (quiet) return;
        if (!started) {
            started = true; int c = clock();
            String st = street(s + 15);
            say((c > 0 ? "Yol saat " + c + " yönünde. " : "") + (st.isEmpty() ? "" : st + ". ") + nextText(), false, now);
            return;
        }
        double tol = 28 + Math.min(25, acc);
        if (off > tol) {
            if (offSince < 0) offSince = now;
            if (now - offSince > 7000 && !saidOff) { saidOff = true; say("Yoldan ayrıldınız. " + back(), true, now); }
            else if (now - offSince > 25000 && !saidLost) { saidLost = true; out.lostPath(); }
            else if (saidOff && now - lastSay > 15000) say(back(), false, now);
            return;
        }
        if (saidOff) { say("Yola döndünüz. " + nextText(), false, now); }
        offSince = -1; saidOff = false; saidLost = false;

        for (Turn t : turns) {
            double d = t.at - s;
            if (d < -6 || t.now) { t.pre = t.now = true; continue; }
            if (t.cross) {
                if (!t.now && d <= 22) { t.pre = t.now = true; say(m(Math.max(5, d)) + " sonra " + t.street + " kavşağı, düz devam. Dikkatli geçin.", false, now); return; }
                continue;
            }
            if (!t.now && d <= 9) {
                t.pre = t.now = true;
                if (t.stairs) say("Dikkat, merdiven.", true, now);
                else { Turn n = after(t); double run = (n == null ? length() : n.at) - t.at;
                    say("Şimdi " + turnText(t.angle) + (t.street.isEmpty() ? "" : ", " + t.street) + ". " + (n != null && !n.stairs && run <= 40 ? near(n, run) : "Sonra " + m(run) + " düz."), true, now); }
                return;
            }
            if (!t.pre && d <= 35) { t.pre = true; if (d > 14) { say(m(d) + " sonra " + (t.stairs ? "merdiven var." : turnText(t.angle) + "."), false, now); return; } }
            break;      // önceki dönüş yapılmadan sonraki söylenmez
        }
        // Ters yöne bakıyor ya da yürüyorsa
        int c = clock();
        far = Math.max(far, s); boolean wrong = far - s >= 12 && c >= 4 && c <= 8;   // gerçekten geri gidiyorsa
        if (!wrong) wrongSince = -1; else if (wrongSince < 0) wrongSince = now;
        if (wrong && now - wrongSince > 6000 && now - lastWrong > 15000) { lastWrong = now; far = s; say("Geri gidiyorsunuz. Yol saat " + c + " yönünde.", true, now); return; }
        if (saidLeft - left() >= 100 || now - lastSay > 45000) say(nextText(), false, now);
    }

    private String near(Turn n, double run) { n.pre = true; return m(run) + " gidip " + turnText(n.angle) + "."; }
    private Turn after(Turn t) { for (Turn x : turns) if (!x.cross && x.at > t.at + 1) return x; return null; }
    /** Yolun 15 metre ilerisine göre saat yönü. */
    private int clock() { if (Double.isNaN(curHead)) return 0; double[] q = at(s + 15); return TripEngine.clock(TripEngine.bearing(curLat, curLng, q[0], q[1]), curHead); }
    private String back() { double[] q = at(s); int c = Double.isNaN(curHead) ? 0 : TripEngine.clock(TripEngine.bearing(curLat, curLng, q[0], q[1]), curHead);
        return "Yol " + m(off) + (c > 0 ? ", saat " + c + " yönünde." : " uzakta."); }
    private String nextText() {
        for (Turn t : turns) if (!t.cross && t.at > s + 1) return m(t.at - s) + " sonra " + (t.stairs ? "merdiven var" : turnText(t.angle)) + ". Toplam " + m(left()) + " kaldı.";
        return m(left()) + " düz gidin.";
    }
    /** Baştan sona kısa anlatım: "PTT Caddesi, 270 metre düz. Sağa dönün, Atatürk Caddesi, 400 metre düz." */
    public String outline() {
        StringBuilder b = new StringBuilder(); double from = 0; Turn prev = null; List<Turn> t = new ArrayList<>(); for (Turn x : turns) if (!x.cross) t.add(x);
        for (int i = 0; i <= t.size(); i++) {
            Turn x = i < t.size() ? t.get(i) : null; double run = (x == null ? length() : x.at) - from; String st = prev == null ? street(6) : prev.stairs ? "" : prev.street;
            if (prev != null) { String w = prev.stairs ? "Merdiven var" : turnText(prev.angle); b.append(Character.toUpperCase(w.charAt(0))).append(w.substring(1)).append(st.isEmpty() ? ", " : ", " + st + ", "); } else if (!st.isEmpty()) b.append(st).append(", ");
            b.append(m(run)).append(" düz. "); if (x != null) { from = x.at; prev = x; }
        }
        return b.toString().trim();
    }
    public int realTurns() { int n = 0; for (Turn t : turns) if (!t.cross && !t.stairs) n++; return n; }

    public String status() {
        if (quiet) return "Hedefe " + m(left()) + " kaldı. Yolu Google Haritalar anlatıyor.";
        if (Double.isNaN(curLat)) return "Konum henüz alınamadı.";
        if (saidOff) return "Yoldan ayrıldınız. " + back();
        int c = clock(); String st = street(s + 1);
        return (st.isEmpty() ? "" : st + ". ") + (c > 0 ? "Yol saat " + c + " yönünde. " : "") + nextText();
    }

    /** Google biçimli sıkıştırılmış çizgi. */
    public static List<double[]> decode(String e, int precision) {
        List<double[]> r = new ArrayList<>(); double f = Math.pow(10, precision); long a = 0, b = 0; int i = 0;
        while (i < e.length()) {
            long[] d = new long[2];
            for (int k = 0; k < 2; k++) { long v = 0; int sh = 0, c; do { c = e.charAt(i++) - 63; v |= (long) (c & 31) << sh; sh += 5; } while (c >= 32 && i < e.length()); d[k] = (v & 1) != 0 ? ~(v >> 1) : v >> 1; }
            a += d[0]; b += d[1]; r.add(new double[]{a / f, b / f});
        }
        return r;
    }
}
