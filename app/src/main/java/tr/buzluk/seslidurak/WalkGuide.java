package tr.buzluk.seslidurak;

import java.util.*;

/** Sokak sokak yaya yönlendirmesi. Android'e bağımlı değildir. Yaya geçidi, ışık ve trafik bilgisi içermez. */
public final class WalkGuide {
    public interface Listener { void say(String text, boolean urgent); void arrived(); void lostPath(); }

    static final class Turn { double at; double angle; String street; boolean stairs, cross, pre, now; String text; }
    /** Google Haritalar anlatırken yalnızca varış denetlenir. */
    public boolean quiet;
    /** Sokak yolu bilinmiyor: yalnızca kuş uçuşu yön ve uzaklık söylenir. */
    public boolean crude;
    private double ankLat = Double.NaN, ankLng, course, far; private long courseAt = -100000;
    /** "Köprübaşı durağı sol tarafınızda" gibi; belirsizse boş. */
    public String sideText = ""; private boolean saidSide;

    private final double[] la, ln, cum;           // yol noktaları ve baştan uzaklıkları
    private final List<Turn> turns = new ArrayList<>();
    private final TreeMap<Double, String> streets = new TreeMap<>();
    private final Listener out;
    private double s = 0, off, saidLeft; private long lastSay = -100000, offSince = -1, wrongSince = -1, lastWrong = -100000;
    private boolean started, done, saidOff, saidLost;
    private double curLat = Double.NaN, curLng, curHead = Double.NaN;

    /**
     * Valhalla manevraları: {nokta dizini, tür, sokak adı}. Haritadaki kaldırım ve geçit kıvrımları birkaç metrelik
     * onlarca dönüş üretir; bu yüzden dönüşler manevradan değil, yolun sadeleştirilmiş biçiminden bulunur.
     * Manevralardan yalnızca sokak adı, geçilen kavşak (8) ve merdiven (40) alınır.
     */
    public static WalkGuide of(List<double[]> pts, List<Object[]> man, Listener out) {
        WalkGuide g = new WalkGuide(pts, new ArrayList<>(), out); g.turns.clear(); if (pts.size() < 2) return g;
        List<Turn> other = new ArrayList<>();
        for (Object[] x : man) {
            int type = (Integer) x[1]; double at = g.cum[Math.min(g.cum.length - 1, (Integer) x[0])]; String name = (String) x[2];
            if (type != 8 && !name.isEmpty()) g.streets.put(at, name);
            if (type == 40 || type == 8 && !name.isEmpty()) { Turn t = new Turn(); t.at = at; t.street = name; t.stairs = type == 40; t.cross = type == 8; other.add(t); }
        }
        List<double[]> line = Track.straighten(Track.simplify(pts, 10)); IdentityHashMap<double[], Double> where = new IdentityHashMap<>(); for (int i = 0; i < pts.size(); i++) where.put(pts.get(i), g.cum[i]);
        for (int i = 1; i + 1 < line.size(); i++) {
            double[] a = line.get(i - 1), b = line.get(i), c = line.get(i + 1); double ang = diff(TripEngine.bearing(a[0], a[1], b[0], b[1]), TripEngine.bearing(b[0], b[1], c[0], c[1])); if (Math.abs(ang) < 30) continue;
            Turn t = new Turn(); t.at = where.get(b); t.angle = ang; Turn p = g.turns.isEmpty() ? null : g.turns.get(g.turns.size() - 1);
            // Köşeyi iki parçada dönmek tek dönüştür.
            if (p != null && t.at - p.at < 22 && p.angle * ang > 0) { p.angle = Math.max(-170, Math.min(170, p.angle + ang)); continue; }
            g.turns.add(t);
        }
        for (int i = g.turns.size() - 1; i >= 0; i--) {
            Turn t = g.turns.get(i); double end = i + 1 < g.turns.size() ? g.turns.get(i + 1).at : g.length(), start = i > 0 ? g.turns.get(i - 1).at : 0;
            String before = g.longest(start, t.at); t.street = g.longest(t.at, end);
            // Yolun kendi kıvrımı dönüş değildir.
            if (Math.abs(t.angle) < 60 && (t.street.equals(before) || Math.abs(t.angle) < 40)) g.turns.remove(i);
        }
        // Varışa birkaç metre kala yapılan dönüş yerine hedefin hangi yanda kaldığı söylenir.
        while (!g.turns.isEmpty() && g.length() - g.turns.get(g.turns.size() - 1).at < 20) g.turns.remove(g.turns.size() - 1);
        for (Turn t : other) { boolean near = false; for (Turn x : g.turns) if (Math.abs(x.at - t.at) < 10) near = true; if (t.stairs || !near) g.turns.add(t); }
        g.turns.sort(Comparator.comparingDouble(t -> t.at)); return g;
    }
    // --- Geçitler ve ışıklar ---
    static final class Spot { String type, note; boolean sig, walk, psig, big, rec, no; double la, ln, at, off; int side; boolean soon, now; }   // side: 1 sağ, -1 sol, 0 yolun üzerinde
    private final List<Spot> spots = new ArrayList<>();
    private static boolean flat(String t) { return t.equals("yaya") || t.equals("yayaisik") || t.equals("isik") || t.equals("kavsak") || t.equals("buyuk") || t.equals("kayit") || t.equals("isiksiz"); }
    /** list: {tür, enlem, boylam, ek bilgi}. Aynı kavşağın geçitleri tek duyuruda toplanır. */
    public void setSpots(List<Object[]> list) {
        spots.clear(); if (cum.length < 2) return; List<Spot> all = new ArrayList<>();
        for (Object[] o : list) {
            Spot x = new Spot(); x.type = (String) o[0]; x.la = (Double) o[1]; x.ln = (Double) o[2]; x.note = (String) o[3]; double[] p = project(x.la, x.ln, 0, length()); x.at = p[0]; x.off = p[1];
            if (x.off > (x.type.equals("yaya") || x.type.equals("yayaisik") ? 20 : flat(x.type) ? 30 : 35)) continue;
            String y = x.type; x.sig = y.equals("isik") || y.equals("kavsak"); x.walk = y.equals("yaya") || y.equals("yayaisik") || y.equals("kavsak"); x.psig = y.equals("yayaisik"); x.big = y.equals("buyuk"); x.rec = y.equals("kayit"); x.no = y.equals("isiksiz");
            if (x.off > 8) { double[] q = at(x.at - 5), z = at(x.at + 5), c = at(x.at); double k = Math.cos(Math.toRadians(x.la)); x.side = (z[1] - q[1]) * k * (x.la - c[0]) - (z[0] - q[0]) * (x.ln - c[1]) * k > 0 ? -1 : 1; }
            all.add(x);
        }
        all.sort(Comparator.comparingDouble(x -> x.at));
        for (Spot x : all) {
            Spot m = null; for (Spot y : spots) if (Math.abs(y.at - x.at) <= (flat(x.type) ? 32 : 28) && (flat(x.type) ? flat(y.type) : y.type.equals(x.type) && !x.type.equals("dikkat"))) m = y;
            if (m == null) { spots.add(x); continue; }
            if (flat(x.type)) {
                m.sig |= x.sig; m.walk |= x.walk; m.psig |= x.psig; m.big |= x.big; m.rec |= x.rec; m.no |= x.no; if (x.off < m.off) { m.off = x.off; m.side = x.side; }
                for (String n : x.note.split("\\. ")) if (!n.isEmpty() && !m.note.contains(n)) m.note += (m.note.isEmpty() ? "" : ". ") + n;
            } else if (x.off < m.off) { x.at = Math.min(x.at, m.at); spots.set(spots.indexOf(m), x); }
        }
        spots.sort(Comparator.comparingDouble(x -> x.at));
    }
    private static String name(Spot x) {
        if (flat(x.type)) {
            // Kullanıcının "ışık yok" işareti kayıttan ve tahminden üstündür.
            String y = x.walk ? " ve yaya geçidi" : ""; if (x.sig || x.psig && x.big) return "ışıklı kavşak" + y; if (x.psig) return "ışıklı yaya geçidi"; if (x.no) return "ışıksız kavşak" + y; if (x.rec) return "kayda göre ışıklı kavşak" + y;
            return x.big ? "büyük kavşak" + y + ", ışıklı olabilir" : "yaya geçidi";
        }
        switch (x.type) { case "ust": return "üst geçit girişi"; case "alt": return "alt geçit girişi"; case "metro": return "metro girişi"; case "merdiven": return "merdiven"; default: return x.note.isEmpty() ? "dikkat edilecek yer" : x.note; }
    }
    private static String where(Spot x) { return x.side == 0 || flat(x.type) ? "" : (x.side > 0 ? "sağınızda" : "solunuzda") + (x.off >= 12 ? ", yolunuza " + m(x.off) + " uzakta" : "") + ", "; }
    private static String more(Spot x) { return x.note.isEmpty() || x.type.equals("dikkat") ? "" : " " + x.note + "."; }
    /** Yolun başında ve ayrıntısında okunan özet. */
    public String spotText() {
        if (spots.isEmpty()) return "Haritada bu yol için yaya geçidi, ışık, alt ya da üst geçit bilgisi yok; bu, geçit olmadığı anlamına gelmez.";
        Map<String, Integer> n = new LinkedHashMap<>(); for (Spot x : spots) n.merge(name(x), 1, Integer::sum); StringBuilder b = new StringBuilder(); for (Map.Entry<String, Integer> e : n.entrySet()) b.append(b.length() > 0 ? ", " : "").append(e.getValue()).append(" ").append(e.getKey());
        return "Yol üzerinde ya da yakınında: " + b + ". Haritada eksikler olabilir.";
    }
    /** Yaklaşırken ve yanına gelince birer kez söyler. */
    private boolean spot(long now) {
        for (Spot x : spots) {
            double d = x.at - s; if (x.now || d < -8) { x.now = true; continue; }
            if (d <= 9) {
                x.now = x.soon = true; String w = where(x); int c = 0; if (!w.isEmpty() && !Double.isNaN(curHead)) c = TripEngine.clock(TripEngine.bearing(curLat, curLng, x.la, x.ln), curHead);
                String t = name(x); say(w.isEmpty() ? (flat(x.type) && !t.equals("yaya geçidi") ? "Dikkat, " + t.replace(", ışıklı olabilir", " burada, ışıklı olabilir") : cap(t)) + (t.endsWith("olabilir") ? "." : " burada.") : cap(t) + " " + (x.side > 0 ? "sağınızda" : "solunuzda") + (c > 0 ? ", saat " + c + " yönünde" : "") + ", " + m(TripEngine.dist(curLat, curLng, x.la, x.ln)) + "." + more(x), false, now); return true;
            }
            if (!x.soon && d <= 50) { x.soon = true; if (d > 16) { say(m(d) + " sonra " + where(x) + name(x) + "." + more(x), false, now); return true; } }
        }
        return false;
    }
    private static String cap(String t) { return t.substring(0, 1).toUpperCase(new Locale("tr", "TR")) + t.substring(1); }

    /** İki nokta arasında en uzun süre yürünen sokak. */
    private String longest(double a, double b) {
        Map<String, Double> l = new HashMap<>(); double at = a; String st = street(a + 1);
        for (Map.Entry<Double, String> e : streets.subMap(a + 1, false, Math.max(a + 1, b - 1), true).entrySet()) { l.merge(st, e.getKey() - at, Double::sum); at = e.getKey(); st = e.getValue(); }
        l.merge(st, b - at, Double::sum); String r = ""; double m = 0; for (Map.Entry<String, Double> e : l.entrySet()) if (e.getValue() > m) { m = e.getValue(); r = e.getKey(); } return r;
    }
    /** Yolun yürünüş zorluğu: her dönüş 45, birbirine yakın dönüşler 40 metre daha uzunmuş gibi sayılır. */
    public double effort() { double e = length(), last = -1000; for (Turn t : turns) if (!t.cross) { e += 45 + (t.at - last < 30 ? 40 : 0); last = t.at; } return e; }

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

    /** Aynı caddede sağa sola kısa kayma: çoğunlukla karşı kaldırıma geçiştir. Sonraki dönüşü döndürür. */
    private Turn shift(Turn t) {
        if (t == null || t.stairs || t.cross) return null; Turn n = after(t); if (n == null || n.stairs || n.at - t.at > 40 || n.angle * t.angle >= 0 || Math.abs(t.angle) > 130) return null;
        double from = 0, to = length(); for (Turn x : turns) if (!x.cross) { if (x.at < t.at - 1) from = x.at; else if (x.at > n.at + 1) { to = x.at; break; } }
        return Math.abs(n.angle + t.angle) < 50 && !longest(from, t.at).isEmpty() && longest(from, t.at).equals(longest(n.at, to)) ? n : null;
    }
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
        curAt = now; curLat = a; curLng = b; curHead = now - courseAt < 14000 ? course : heading;
        double[] p = project(a, b, s - 40, s + 120);
        if (p[1] > 40) { double[] q = project(a, b, 0, length()); if (q[1] < p[1] - 25) p = q; }
        s = p[0]; off = p[1];

        double end = TripEngine.dist(a, b, la[la.length - 1], ln[ln.length - 1]);
        if (end <= (quiet ? 25 : Math.max(12, Math.min(18, acc))) || left() < 4 && off < 20) { done = true; out.arrived(); return; }

        if (!sideText.isEmpty() && !saidSide && left() <= 35 && length() > 60) { saidSide = true; say(m(left()) + " sonra " + sideText + ".", false, now); return; }
        if (quiet) { if (off < 40) spot(now); return; }
        if (crude) {
            if (!started) { started = true; offSince = now; say("Sokak yolu bilinmiyor. " + air(), false, now); return; }
            if (!saidLost && now - offSince > 25000) { saidLost = true; out.lostPath(); }
            if (Math.abs(saidAir - end) >= (end > 200 ? 50 : 20) || now - lastSay > 45000) say(air(), false, now);
            return;
        }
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
                    say("Şimdi " + turnText(t.angle) + (t.street.isEmpty() ? "" : ", " + t.street) + ". " + (n != null && !n.stairs && run <= 40 ? near(n, run) : "Sonra " + m(run) + " düz.") + (shift(t) != null ? " Karşıya geçiyor olabilirsiniz, dikkat." : ""), true, now); }
                return;
            }
            if (!t.pre && d <= 35) { t.pre = true; if (d > 14) { say(m(d) + " sonra " + (t.stairs ? "merdiven var." : turnText(t.angle) + "."), false, now); return; } }
            break;      // önceki dönüş yapılmadan sonraki söylenmez
        }
        if (spot(now)) return;
        // Ters yöne bakıyor ya da yürüyorsa
        int c = clock();
        far = Math.max(far, s); boolean wrong = far - s >= 12 && c >= 4 && c <= 8;   // gerçekten geri gidiyorsa
        if (!wrong) wrongSince = -1; else if (wrongSince < 0) wrongSince = now;
        if (wrong && now - wrongSince > 6000 && now - lastWrong > 15000) { lastWrong = now; far = s; say("Geri gidiyorsunuz. Yol saat " + c + " yönünde.", true, now); return; }
        if (saidLeft - left() >= 100 || now - lastSay > 45000) say(nextText(), false, now);
    }

    private double saidAir;
    private double airLeft() { return Double.isNaN(curLat) ? length() : TripEngine.dist(curLat, curLng, la[la.length - 1], ln[ln.length - 1]); }
    private String air() { saidAir = airLeft(); int c = Double.isNaN(curHead) ? 0 : TripEngine.clock(TripEngine.bearing(curLat, curLng, la[la.length - 1], ln[ln.length - 1]), curHead); return "Hedef kuş uçuşu " + m(saidAir) + (c > 0 ? ", saat " + c + " yönünde." : "."); }
    /** Yeni yol alınamadıysa bir süre sonra yeniden istenir. */
    public void retry() { saidLost = false; offSince = curAt; }
    private long curAt;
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
        StringBuilder b = new StringBuilder(); List<Turn> t = new ArrayList<>(); for (Turn x : turns) if (!x.cross) t.add(x);
        String last = longest(0, t.isEmpty() ? length() : t.get(0).at); b.append(last.isEmpty() ? "" : last + ", ").append(m(t.isEmpty() ? length() : t.get(0).at)).append(" düz. ");
        for (int i = 0; i < t.size(); i++) {
            Turn x = t.get(i), n = shift(x); String w = x.stairs ? "merdiven var" : turnText(x.angle); b.append(Character.toUpperCase(w.charAt(0))).append(w.substring(1));
            if (n != null) { b.append(", ").append(m(n.at - x.at)).append(" sonra ").append(turnText(n.angle).replace("dönün", "dönüp")).append(" aynı yolda devam edin"); i++; x = n; }
            double end = i + 1 < t.size() ? t.get(i + 1).at : length(); String st = x.stairs ? "" : longest(x.at, end); if (!st.isEmpty() && !st.equals(last)) b.append(", ").append(st); if (!st.isEmpty()) last = st;
            b.append(", ").append(m(end - x.at)).append(" düz. ");
        }
        return b.toString().trim();
    }
    public int realTurns() { int n = 0; for (Turn t : turns) if (!t.cross && !t.stairs) { n++; if (shift(t) != null) n--; } return n; }

    /** Ekranda parmakla okunan satırlar. */
    public List<String> lines() {
        List<String> r = new ArrayList<>(); if (quiet) { r.add("Hedefe " + m(left()) + " kaldı"); r.add("Yolu Google Haritalar anlatıyor"); return r; }
        if (Double.isNaN(curLat)) { r.add("Neredesiniz: konum henüz alınamadı."); return r; }
        if (crude) { r.add("Sokak yolu bilinmiyor. " + air()); return r; }
        String st = street(s + 1); if (saidOff) r.add("Yoldan ayrıldınız. " + back()); else if (!st.isEmpty()) r.add("Neredesiniz: " + st);
        Turn n = null; for (Turn t : turns) if (!t.cross && t.at > s + 1) { n = t; break; }
        r.add("Sıradaki: " + (n == null ? m(left()) + " düz gidin" : m(n.at - s) + " sonra " + (n.stairs ? "merdiven var" : turnText(n.angle) + (n.street.isEmpty() ? "" : ", " + n.street))));
        Spot g = null; for (Spot x : spots) if (!x.now && x.at > s - 5) { g = x; break; }
        if (g != null) r.add("Yaklaşan geçit: " + m(Math.max(5, g.at - s)) + " sonra " + where(g) + name(g) + "." + more(g));
        r.add("Hedefe " + m(left()) + " kaldı"); if (!sideText.isEmpty()) r.add("Varınca " + sideText); return r;
    }
    public List<String> rows() {
        List<String> r = new ArrayList<>(); if (quiet || crude) return r; List<Turn> t = new ArrayList<>(); for (Turn x : turns) if (!x.cross) t.add(x);
        for (int i = 0; i <= t.size(); i++) {
            Turn x = i == 0 ? null : t.get(i - 1); double a = x == null ? 0 : x.at, b = i < t.size() ? t.get(i).at : length(); String st = x != null && x.stairs ? "" : longest(a, b), w = x == null ? "" : x.stairs ? "Merdiven var, " : turnText(x.angle) + ", ";
            String o = w + (st.isEmpty() ? "" : st + ", ") + m(b - a) + " düz"; r.add((i + 1) + ". " + Character.toUpperCase(o.charAt(0)) + o.substring(1) + (s >= b - 1 && i < t.size() ? ", geçildi" : s >= a - 1 ? ", şu anda buradasınız" : ""));
        }
        for (Spot x : spots) r.add("Geçit, baştan " + m(x.at) + " sonra: " + where(x) + name(x) + "." + more(x) + (x.at < s - 8 ? " Geçildi." : ""));
        return r;
    }

    public String status() {
        if (quiet) return "Hedefe " + m(left()) + " kaldı. Yolu Google Haritalar anlatıyor.";
        if (Double.isNaN(curLat)) return "Konum henüz alınamadı.";
        if (crude) return air();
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
