package tr.buzluk.seslidurak;

import java.util.List;

/**
 * Yolculuk takibi. Android'e bağımlı değildir, bilgisayarda sınanabilir.
 * stops: biniş durağından iniş durağına kadar, sıralı.
 */
public final class TripEngine {
    public enum Kind { STOP, REMAIN, NEXT_IS_EXIT, NEAR_EXIT, ARRIVED, MISSED, OFF_ROUTE, INFO }

    public interface Listener { void onEvent(Kind kind, String text); }

    static final double REACH = 45;        // durağa gelindi sayılan uzaklık (metre)
    static final double NEAR_EXIT = 400;   // iniş için son uyarı uzaklığı
    static final int WINDOW = 6;           // ileride kaç durağa bakılır
    static final double MAX_ACC = 60;      // bundan kötü konum kullanılmaz

    private final List<Stop> stops;
    private final Listener out;
    private final int exit;
    private int next = -1;                 // sıradaki durağın dizini, -1: henüz bilinmiyor
    private boolean saidNextExit, saidNear, saidOff, done;
    private long lastFix = -1;
    private double exitMin = Double.MAX_VALUE;
    private double lat = Double.NaN, lng = Double.NaN;
    private int lastHit = -1;              // en son ulaşılan durak
    private long hitTime;
    private double travelled;              // son duraktan beri gidilen yol (metre)
    private boolean gapSince;              // son duraktan beri konum kesildi mi
    private boolean saidMissed;
    /** Araba denemesi: otobüse ve şoföre dair sözler söylenmez. */
    public boolean car;
    private double speed;                  // metre/saniye, yumuşatılmış
    public final double[] minDist, saidDist, saidSpeed; public final long[] saidAt, minAt;   // deneme kaydı
    private double ancLat, ancLng;

    private final double boardRadius;      // biniş durağına bu kadar yakınsa yolculuk oradan başlar
    private final double[] mins = {1e9, 1e9, 1e9};   // sıradaki üç durağa en çok yaklaşılan uzaklık
    private boolean saidAway, saidEta;
    private int offCount; private long offSince;
    private int firstEta = -1;

    public TripEngine(List<Stop> stops, Listener out) { this(stops, out, 200); }

    public TripEngine(List<Stop> stops, Listener out, double boardRadius) {
        this.boardRadius = boardRadius;
        this.stops = stops; this.out = out; this.exit = stops.size() - 1;
        int n = stops.size(); minDist = new double[n]; saidDist = new double[n]; saidSpeed = new double[n]; saidAt = new long[n]; minAt = new long[n];
        java.util.Arrays.fill(minDist, 1e9);
    }

    public boolean isDone() { return done; }
    public int nextIndex() { return next; }

    public static double dist(double a, double b, double c, double d) {
        double r = 6371000, x = Math.toRadians(c - a), y = Math.toRadians(d - b);
        double h = Math.sin(x / 2) * Math.sin(x / 2)
                + Math.cos(Math.toRadians(a)) * Math.cos(Math.toRadians(c)) * Math.sin(y / 2) * Math.sin(y / 2);
        return 2 * r * Math.asin(Math.min(1, Math.sqrt(h)));
    }

    /** Hızlı giderken cümle bitene kadar durak geçilmesin diye daha erken söylenir: 90 km hızda yaklaşık 100 metre. */
    double reach() { return Math.max(REACH, Math.min(110, speed * 4)); }

    private double to(int i) {
        Stop s = stops.get(i);
        return s.hasPos() ? dist(lat, lng, s.lat, s.lng) : Double.MAX_VALUE;
    }

    public void onLocation(double la, double ln, double acc, long timeMs) {
        if (acc > MAX_ACC) return;
        if (done) {     // yalnızca iniş durağına en yakın geçiş kaydedilir
            Stop s = stops.get(exit); double d = s.hasPos() ? dist(la, ln, s.lat, s.lng) : 1e9;
            if (d < minDist[exit]) { minDist[exit] = d; minAt[exit] = timeMs; }
            return;
        }
        long lastFix0 = lastFix;
        boolean gap = lastFix >= 0 && timeMs - lastFix > 20000;
        if (lastFix >= 0) {
            // Konum titremesi yol sayılmasın diye en az 25 metrelik ilerlemeler toplanır.
            double dt = (timeMs - lastFix0) / 1000.0;
            if (dt > 0.2) speed = dt > 10 ? 0 : speed * 0.6 + 0.4 * Math.min(45, dist(lat, lng, la, ln) / dt);
            double step = dist(ancLat, ancLng, la, ln);
            if (step > 25) { travelled += step; ancLat = la; ancLng = ln; }
        }
        if (gap) gapSince = true;
        if (lastFix < 0) { ancLat = la; ancLng = ln; }
        lat = la; lng = ln;
        lastFix = timeMs;

        for (int i = 0; i <= exit; i++) { double d = to(i); if (d < minDist[i]) { minDist[i] = d; minAt[i] = timeMs; } }
        if (next < 0) { begin(); if (next < 0) return; hitTime = timeMs; travelled = 0; }

        // İlerideki duraklardan birine ulaşıldı mı? Konum kesilmişse daha ileriye bakılır.
        int last = Math.min(exit, next + (gapSince ? WINDOW * 3 : WINDOW) - 1);
        // Karşı yöndeki durak yakın olabilir: durak atlanacaksa oraya kadar yol gerçekten gidilmiş olmalı.
        int hit = -1;
        for (int i = next; i <= last && hit < 0; i++)
        {
            // Atlayarak ileri geçmek için o durağa sıradakinden belirgin biçimde yakın olunmalı; karşı yöndeki durak öne geçmesin.
            double d = to(i), lim = i == next || to(next) > d + 60 ? reach() : REACH;
            if (d <= lim && plausible(i, timeMs)) hit = i;
        }
        if (hit >= 0) { lastHit = hit; hitTime = timeMs; travelled = 0; gapSince = false; saidAt[hit] = timeMs; saidDist[hit] = to(hit); saidSpeed[hit] = speed; mins[0] = mins[1] = mins[2] = 1e9; saidAway = false; reached(hit); if (done) return; }

        checkRoute(timeMs);
        if (exit - next >= 2 && !saidEta) {
            int m = etaMinutes();
            if (firstEta < 0) firstEta = m;
            if (m <= 10 && firstEta >= 14) { saidEta = true; out.onEvent(Kind.INFO, "İnişe yaklaşık 10 dakika var."); }
        }

        double de = to(exit);
        if (exit - next <= 4) {
            exitMin = Math.min(exitMin, de);
            double ne = Math.max(NEAR_EXIT, speed * 25);
            if (de <= ne && !saidNear && enough(exit, ne, timeMs)) {
                saidNear = true; exitMin = de;   // gidişte karşı kaldırımdan geçerken ölçülen uzaklık sayılmaz
                out.onEvent(Kind.NEAR_EXIT, "İnmeye hazırlanın. " + stops.get(exit).ad + " durağına "
                        + meters(de) + " kaldı.");
            }
            if (saidNear && !saidMissed && de > exitMin + 200 && plausible(exit, timeMs)) {
                saidMissed = true;
                out.onEvent(Kind.MISSED, "Dikkat, " + stops.get(exit).ad
                        + " durağını geçmiş olabilirsiniz." + (car ? "" : " Şoföre sorun."));
            }
        }
    }

    private boolean plausible(int i, long now) {
        if (i == next && i != exit) return true;
        return enough(i, 0, now);
    }

    /** i durağına (ahead metre kala) varacak kadar yol gidildi mi? Konum kesildiyse geçen süreye bakılır. */
    private boolean enough(int i, double ahead, long now) {
        if (lastHit < 0 && i == next) return true;
        double p = Math.max(0, path(lastHit < 0 ? next : lastHit, i) - ahead);
        return travelled >= 0.85 * p - 75 || (gapSince && (now - hitTime) / 1000.0 * 25 >= p);
    }

    /** Duraklar üzerinden yol uzunluğu. */
    private double path(int a, int b) {
        double sum = 0; Stop prev = null;
        for (int i = a; i <= b; i++) {
            Stop s = stops.get(i);
            if (!s.hasPos()) continue;
            if (prev != null) sum += dist(prev.lat, prev.lng, s.lat, s.lng);
            prev = s;
        }
        return sum;
    }

    /** Güzergahtan ayrılma ve ters yöne gitme denetimi. Yol kıvrılabildiği için eşikler geniş tutulur. */
    private void checkRoute(long now) {
        if (lastHit < 0 && travelled < 1500) return;       // henüz binilmemiş olabilir
        int a = Math.max(0, lastHit < 0 ? next : lastHit);
        double slack = Double.MAX_VALUE; Stop p = null;    // en yakın iki durak arası koridora uzaklık payı
        for (int i = a; i <= Math.min(exit, next + WINDOW); i++) {
            Stop s = stops.get(i);
            if (!s.hasPos()) continue;
            if (p != null) slack = Math.min(slack, toLine(p, s) - Math.max(700, 0.4 * dist(p.lat, p.lng, s.lat, s.lng)));
            else slack = Math.min(slack, to(i) - 700);
            p = s;
        }
        if (slack > 0) {
            if (offCount++ == 0) offSince = now;
            if (offCount >= 5 && now - offSince >= 20000 && !saidOff) {
                saidOff = true;
                out.onEvent(Kind.OFF_ROUTE, "Dikkat, güzergahtan ayrılmış görünüyorsunuz." + (car ? "" : " Doğru otobüste olduğunuzu şoföre sorun."));
            }
        } else { offCount = 0; if (slack < -300) saidOff = false; }

        boolean away = true; int seen = 0;
        for (int j = 0; j < 3 && next + j <= exit; j++) {
            double d = to(next + j);
            if (d > 1e8) continue;
            seen++;
            mins[j] = Math.min(mins[j], d);
            if (d < mins[j] + 700) away = false;
        }
        if (seen > 0 && away && !saidAway && !saidOff && !saidMissed) {
            saidAway = true;
            out.onEvent(Kind.OFF_ROUTE, "Dikkat, sıradaki duraklardan uzaklaşıyorsunuz." + (car ? "" : " Ters yönde ya da başka bir otobüste olabilirsiniz. Şoföre sorun."));
        }
    }

    private double toLine(Stop a, Stop b) {
        double k = Math.cos(Math.toRadians(a.lat)), m = 111195;
        double bx = (b.lng - a.lng) * k * m, by = (b.lat - a.lat) * m, x = (lng - a.lng) * k * m, y = (lat - a.lat) * m;
        double l2 = bx * bx + by * by, t = l2 == 0 ? 0 : Math.max(0, Math.min(1, (x * bx + y * by) / l2));
        return Math.hypot(x - t * bx, y - t * by);
    }

    /** İki komşu durak arası süre: tarife varsa oradan, yoksa uzaklıktan. Dakika. */
    private double leg(int i) {
        Stop a = stops.get(i), b = stops.get(i + 1);
        if (a.dk >= 0 && b.dk >= 0) {
            int d = b.dk - a.dk; if (d < -1000) d += 1440;
            if (d >= 0 && d <= 20) return d;
        }
        return a.hasPos() && b.hasPos() ? dist(a.lat, a.lng, b.lat, b.lng) * 1.3 / 420 : 1.5;
    }

    /** İnişe kalan tahmini süre, dakika. Bilinmiyorsa -1. */
    public int etaMinutes() {
        if (next < 0 || done || Double.isNaN(lat)) return -1;
        double m = 0;
        if (next > 0) {
            Stop a = stops.get(next - 1), b = stops.get(next);
            double f = a.hasPos() && b.hasPos() ? Math.min(1, to(next) / Math.max(1, dist(a.lat, a.lng, b.lat, b.lng))) : 0.5;
            m += f * leg(next - 1);
        }
        for (int i = next; i < exit; i++) m += leg(i);
        return (int) Math.max(1, Math.round(m));
    }

    public double toBoard() { return Double.isNaN(lat) ? Double.MAX_VALUE : to(0); }

    public static double bearing(double a, double b, double c, double d) {
        double y = Math.sin(Math.toRadians(d - b)) * Math.cos(Math.toRadians(c));
        double x = Math.cos(Math.toRadians(a)) * Math.sin(Math.toRadians(c))
                - Math.sin(Math.toRadians(a)) * Math.cos(Math.toRadians(c)) * Math.cos(Math.toRadians(d - b));
        return (Math.toDegrees(Math.atan2(y, x)) + 360) % 360;
    }
    /** Baktığı yöne göre saat yönü: 12 tam karşı, 3 sağ, 6 arka, 9 sol. */
    public static int clock(double bearing, double heading) {
        int h = (int) Math.round((((bearing - heading) % 360) + 360) % 360 / 30) % 12;
        return h == 0 ? 12 : h;
    }

    private void begin() {
        double min = Double.MAX_VALUE;
        for (int i = 0; i <= exit; i++) min = Math.min(min, to(i));
        if (min > 20000) {
            if (!saidOff) { saidOff = true; out.onEvent(Kind.OFF_ROUTE, "Bu hattın duraklarından uzaktasınız. Otobüse bindiğinizde takip başlar."); }
            return;
        }
        // Gidiş ve dönüş durakları karşılıklı olabilir: yakın olanlardan biniş durağına en yakın sıradaki seçilir.
        if (to(0) <= boardRadius) next = 0;
        else for (int i = 0; i <= exit; i++) if (to(i) <= min + 80) { next = i; break; }
        saidOff = false;
        if (next == exit && exit > 0) return;
        if (next > 0 && to(next) > REACH)
            out.onEvent(Kind.INFO, "Takip başladı. En yakın durak " + stops.get(next).ad + ". " + remain(exit - next + 1));
    }

    private void reached(int i) {
        Stop s = stops.get(i);
        if (i == exit) {
            done = true;
            out.onEvent(Kind.ARRIVED, s.ad + " durağına geldiniz. İneceğiniz durak burası.");
            return;
        }
        next = i + 1;
        int left = exit - i;
        if (left == 1) {
            saidNextExit = true;
            out.onEvent(Kind.NEXT_IS_EXIT, s.ad + " durağı. Dikkat, sıradaki durakta ineceksiniz: "
                    + stops.get(exit).ad + "." + (car ? "" : " İniş düğmesine basın."));
        } else {
            out.onEvent(left <= 3 ? Kind.REMAIN : Kind.STOP,
                    s.ad + " durağı. Sıradaki durak " + stops.get(next).ad + ". " + remain(left));
        }
    }

    private String remain(int n) { return "İneceğiniz durağa " + n + " durak kaldı."; }

    static String meters(double d) {
        if (d >= 1000) return String.format(new java.util.Locale("tr", "TR"), "%.1f kilometre", d / 1000);
        return Math.max(50, Math.round(d / 50) * 50) + " metre";
    }

    /** Durak durak deneme kaydı. clockOffset: konum zamanını gerçek saate çevirir. */
    public String report(long clockOffset) {
        StringBuilder b = new StringBuilder(); int said = 0, skip = 0, far = 0; java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US);
        f.setTimeZone(java.util.TimeZone.getTimeZone("Europe/Istanbul"));
        int first = -1, last = -1; for (int i = 0; i <= exit; i++) if (saidAt[i] > 0) { if (first < 0) first = i; last = i; }
        if (first < 0) return "Hiçbir durak söylenmedi.";
        for (int i = 0; i < first; i++) b.append(stops.get(i).sira).append(". ").append(stops.get(i).ad).append(" (").append(stops.get(i).kod).append("): bu duraktan geçilmedi, takip sonra başladı")
                .append(minDist[i] < 5000 ? ", en yakın uzaklık " + Math.round(minDist[i]) + " metre" : "").append(".\n");
        for (int i = first; i <= last; i++) {
            Stop s = stops.get(i); b.append(s.sira).append(". ").append(s.ad).append(" (").append(s.kod).append("): ");
            if (saidAt[i] > 0) { said++; b.append("saat ").append(f.format(new java.util.Date(saidAt[i] + clockOffset))).append(", durağa ").append(Math.round(saidDist[i])).append(" metre kala söylendi, hız ").append(Math.round(saidSpeed[i] * 3.6)).append(" km"); }
            else { skip++; b.append("SÖYLENMEDİ"); }
            b.append(", en yakın geçiş ").append(minDist[i] > 1e8 ? "bilinmiyor" : Math.round(minDist[i]) + " metre").append(".\n");
            if (minDist[i] > 45) far++;
        }
        return said + " durak söylendi, " + skip + " durak atlandı. " + far + " durağın yanından 45 metreden uzak geçildi.\n\n" + b;
    }

    /** Ekranda parmakla okunan satırlar. */
    public List<String> lines() {
        List<String> r = new java.util.ArrayList<>(); int n = exit + 1; String end = stops.get(exit).ad;
        if (done) { r.add("Neredesiniz: " + end + " durağına geldiniz, ineceğiniz durak burası."); return r; }
        if (Double.isNaN(lat)) { r.add("Neredesiniz: konum henüz alınamadı."); r.add("Biniş durağı: " + stops.get(0).ad); r.add("İneceğiniz durak: " + end); return r; }
        if (next < 0) { r.add("Neredesiniz: henüz bu hattın üzerinde değilsiniz."); r.add("İneceğiniz durak: " + end); return r; }
        if (lastHit < 0) r.add(next == 0 ? "Neredesiniz: biniş durağına " + near(to(0)) + " var." : "Neredesiniz: " + stops.get(next).ad + " durağına yaklaşıyorsunuz.");
        else if (to(lastHit) <= 60) r.add("Neredesiniz: " + stops.get(lastHit).ad + " durağındasınız.");
        else r.add("Neredesiniz: " + stops.get(lastHit).ad + " durağını geçtiniz.");
        r.add(lastHit < 0 ? "Toplam " + n + " durak" : "Kaçıncı durak: " + (lastHit + 1) + ", toplam " + n);
        double d = to(next); r.add((next == exit ? "Sıradaki durakta ineceksiniz: " : "Sıradaki durak: ") + stops.get(next).ad + (d < 1e6 ? ", " + near(d) : ""));
        int left = exit - next + 1, m = etaMinutes(); if (next != exit) r.add("İneceğiniz durak: " + end + ", " + left + " durak kaldı" + (m > 0 ? ", yaklaşık " + m + " dakika" : ""));
        return r;
    }
    public List<String> rows() {
        List<String> r = new java.util.ArrayList<>();
        for (int i = 0; i <= exit; i++) {
            String k = done || i < lastHit ? "geçildi" : i == lastHit ? (to(i) <= 60 ? "şu anda buradasınız" : "az önce geçildi") : i == next ? "sıradaki" : next > i ? "geçildi" : "";
            if (i == exit) k = done ? "geldiniz" : (k.isEmpty() ? "" : k + ", ") + "ineceğiniz durak"; else if (i == 0 && lastHit < 0) k = (k.isEmpty() ? "" : k + ", ") + "biniş durağı";
            r.add((i + 1) + ". " + stops.get(i).ad + (k.isEmpty() ? "" : ", " + k));
        }
        return r;
    }
    private static String near(double d) { return d >= 1000 ? meters(d) : Math.max(10, Math.round(d / 10) * 10) + " metre"; }
    /** Sıradaki durak iniş durağıyken ve ona az kalmışken yinelenen söz; başka zaman boş. */
    public String approach() {
        if (done || saidMissed || saidOff || next != exit || lastHit < 0 && exit > 0 || Double.isNaN(lat)) return "";
        double d = to(exit); return d <= 1000 ? "İneceğiniz durak " + stops.get(exit).ad + ", " + near(d) + "." : "";
    }

    /** "Neredeyim?" düğmesinin yanıtı. */
    public String status() {
        if (done) return "Yolculuk tamamlandı.";
        if (Double.isNaN(lat)) return "Konum henüz alınamadı. Telefonu cama yakın tutun.";
        if (next < 0) return "Henüz güzergah üzerinde değilsiniz.";
        String s = "Sıradaki durak " + stops.get(next).ad;
        double d = to(next);
        if (d < 1e6) s += ", kuş uçuşu " + meters(d);
        if (next == exit) return s + ". Bu, ineceğiniz durak.";
        s += ". " + remain(exit - next + 1).replace(".", "") + ": " + stops.get(exit).ad + ".";
        int m = etaMinutes();
        return m > 0 ? s + " Yaklaşık " + m + " dakika." : s;
    }
}
