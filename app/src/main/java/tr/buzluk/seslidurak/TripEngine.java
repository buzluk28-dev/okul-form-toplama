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
    private double ancLat, ancLng;

    public TripEngine(List<Stop> stops, Listener out) {
        this.stops = stops; this.out = out; this.exit = stops.size() - 1;
    }

    public boolean isDone() { return done; }
    public int nextIndex() { return next; }

    public static double dist(double a, double b, double c, double d) {
        double r = 6371000, x = Math.toRadians(c - a), y = Math.toRadians(d - b);
        double h = Math.sin(x / 2) * Math.sin(x / 2)
                + Math.cos(Math.toRadians(a)) * Math.cos(Math.toRadians(c)) * Math.sin(y / 2) * Math.sin(y / 2);
        return 2 * r * Math.asin(Math.min(1, Math.sqrt(h)));
    }

    private double to(int i) {
        Stop s = stops.get(i);
        return s.hasPos() ? dist(lat, lng, s.lat, s.lng) : Double.MAX_VALUE;
    }

    public void onLocation(double la, double ln, double acc, long timeMs) {
        if (done || acc > MAX_ACC) return;
        boolean gap = lastFix >= 0 && timeMs - lastFix > 20000;
        if (lastFix >= 0) {
            // Konum titremesi yol sayılmasın diye en az 25 metrelik ilerlemeler toplanır.
            double step = dist(ancLat, ancLng, la, ln);
            if (step > 25) { travelled += step; ancLat = la; ancLng = ln; }
        }
        if (gap) gapSince = true;
        if (lastFix < 0) { ancLat = la; ancLng = ln; }
        lat = la; lng = ln;
        lastFix = timeMs;

        if (next < 0) { begin(); if (next < 0) return; hitTime = timeMs; travelled = 0; }

        // İlerideki duraklardan birine ulaşıldı mı? Konum kesilmişse daha ileriye bakılır.
        int last = Math.min(exit, next + (gapSince ? WINDOW * 3 : WINDOW) - 1);
        // Karşı yöndeki durak yakın olabilir: durak atlanacaksa oraya kadar yol gerçekten gidilmiş olmalı.
        int hit = -1;
        for (int i = next; i <= last && hit < 0; i++)
            if (to(i) <= REACH && plausible(i, timeMs)) hit = i;
        if (hit >= 0) { lastHit = hit; hitTime = timeMs; travelled = 0; gapSince = false; reached(hit); if (done) return; }

        double nearest = Double.MAX_VALUE;
        for (int i = Math.max(0, next - 1); i <= Math.min(exit, next + WINDOW); i++) nearest = Math.min(nearest, to(i));
        if (nearest > 4000 && !saidOff) {
            saidOff = true;
            out.onEvent(Kind.OFF_ROUTE, "Dikkat, güzergahtan uzak görünüyorsunuz. Doğru otobüste olduğunuzu şoföre sorun.");
        } else if (nearest < 1500) saidOff = false;

        double de = to(exit);
        if (exit - next <= 4) {
            exitMin = Math.min(exitMin, de);
            if (de <= NEAR_EXIT && !saidNear && enough(exit, NEAR_EXIT, timeMs)) {
                saidNear = true;
                out.onEvent(Kind.NEAR_EXIT, "İnmeye hazırlanın. " + stops.get(exit).ad + " durağına "
                        + meters(de) + " kaldı.");
            }
            if (saidNear && !saidMissed && de > exitMin + 200 && plausible(exit, timeMs)) {
                saidMissed = true;
                out.onEvent(Kind.MISSED, "Dikkat, " + stops.get(exit).ad
                        + " durağını geçmiş olabilirsiniz. Şoföre sorun.");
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

    private void begin() {
        double min = Double.MAX_VALUE;
        for (int i = 0; i <= exit; i++) min = Math.min(min, to(i));
        if (min > 20000) {
            if (!saidOff) { saidOff = true; out.onEvent(Kind.OFF_ROUTE, "Bu hattın duraklarından uzaktasınız. Otobüse bindiğinizde takip başlar."); }
            return;
        }
        // Gidiş ve dönüş durakları karşılıklı olabilir: yakın olanlardan biniş durağına en yakın sıradaki seçilir.
        for (int i = 0; i <= exit; i++) if (to(i) <= min + 80) { next = i; break; }
        saidOff = false;
        if (next == exit && exit > 0) return;
        if (to(next) > REACH)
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
                    + stops.get(exit).ad + ". İniş düğmesine basın.");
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

    /** "Neredeyim?" düğmesinin yanıtı. */
    public String status() {
        if (done) return "Yolculuk tamamlandı.";
        if (Double.isNaN(lat)) return "Konum henüz alınamadı. Telefonu cama yakın tutun.";
        if (next < 0) return "Henüz güzergah üzerinde değilsiniz.";
        String s = "Sıradaki durak " + stops.get(next).ad;
        double d = to(next);
        if (d < 1e6) s += ", kuş uçuşu " + meters(d);
        if (next == exit) return s + ". Bu, ineceğiniz durak.";
        return s + ". " + remain(exit - next + 1).replace(".", "") + ": " + stops.get(exit).ad + ".";
    }
}
