package tr.buzluk.seslidurak;

import android.location.Location;
import android.os.*;

/** GPS bağlandığında, koptuğunda ve yeniden geldiğinde haber verir. Bütün takipler bunu kullanır. */
final class GpsState {
    interface Out { void change(boolean on, String text); }
    private static final long LOST = 20000, REMIND = 120000;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Out out; private final double max;
    private final long begin = SystemClock.elapsedRealtime();
    private long last, said; private boolean on, ever, late; private int acc;

    /** max: bundan kötü sapma bağlı sayılmaz, metre. */
    GpsState(double max, Out out) { this.max = max; this.out = out; h.postDelayed(tick, 5000); }
    void stop() { h.removeCallbacksAndMessages(null); }
    boolean on() { return on; }
    boolean lost() { return ever && !on; }
    String line() { return on ? "GPS: bağlı, sapma " + acc + " metre" : ever ? "GPS: bağlantı koptu, bilgiler eski olabilir" : "GPS: bağlanıyor"; }

    void at(Location l) {
        if (!l.hasAccuracy() || l.getAccuracy() > max) return;
        last = SystemClock.elapsedRealtime(); acc = Math.max(1, Math.round(l.getAccuracy()));
        if (on) return;
        String t = (ever ? "GPS yeniden bağlandı" : "GPS bağlandı") + ", sapma " + acc + " metre."; on = ever = true; out.change(true, t);
    }
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            long now = SystemClock.elapsedRealtime();
            if (on && now - last > LOST) { on = false; said = now; out.change(false, "GPS bağlantısı koptu."); }
            else if (ever && !on && now - said > REMIND) { said = now; out.change(false, "GPS hâlâ bağlı değil."); }
            else if (!ever && !late && now - begin > 30000) { late = true; out.change(false, "GPS henüz bağlanmadı. Açık havaya çıkın ya da telefonu cama yaklaştırın."); }
            h.postDelayed(this, 5000);
        }
    };
}
