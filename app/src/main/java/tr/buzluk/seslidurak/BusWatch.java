package tr.buzluk.seslidurak;

import android.os.*;
import java.util.List;

/** Bir duraktan geçecek otobüsü yarım dakikada bir sorar, yaklaştıkça haber verir. */
final class BusWatch {
    interface Out { void say(String text, boolean urgent); }
    private final Handler h = new Handler(Looper.getMainLooper());
    private final String hat, kod; private final Out out;
    private boolean on = true, first = true, saidErr;
    private int fails, level; private String arac = "", lastNote = "";
    String last = "Otobüs bilgisi henüz alınamadı.";

    BusWatch(String hat, String kod, Out out) { this.hat = hat; this.kod = kod; this.out = out; poll(); }
    void stop() { on = false; h.removeCallbacksAndMessages(null); }

    private void poll() {
        if (!on) return;
        new Thread(() -> {
            List<EgoApi.Bus> r = null;
            try { r = EgoApi.buses(hat, kod); } catch (Exception ignored) { }
            List<EgoApi.Bus> q = r;
            h.post(() -> { if (on) { got(q); h.postDelayed(this::poll, 30000); } });
        }).start();
    }

    private void got(List<EgoApi.Bus> r) {
        if (r == null) {
            if (++fails >= 4 && !saidErr) { saidErr = true; out.say("EGO'dan otobüs bilgisi alınamıyor. Otobüsü yanınızdakilere sorun.", false); }
            return;
        }
        fails = 0; saidErr = false;
        EgoApi.Bus b = r.isEmpty() ? null : r.get(0);
        if (b == null || !b.coming()) {
            String n = b != null && !b.live() ? hat + ": " + b.note + "." : "Şu anda bu durağa gelen " + hat + " görünmüyor.";
            last = n;
            if (!n.replaceAll("\\d+ (saat|dakika|saniye)", "").equals(lastNote)) out.say(n, false);
            lastNote = n.replaceAll("\\d+ (saat|dakika|saniye)", ""); arac = ""; first = false;
            return;
        }
        last = b.text() + ".";
        int m = b.minutes(), lv = b.sec <= 60 || b.stopsAway == 0 ? 4 : m <= 2 ? 3 : m <= 5 ? 2 : m <= 10 ? 1 : 0;
        boolean other = !b.arac.equals(arac);
        if (other) { arac = b.arac; level = -1; }
        if (lv > level) {
            if (lv == 4) out.say(hat + " durağa geliyor.", true);
            else if (lv > 0 || other || first) out.say(last, false);
            level = lv;
        }
        first = false; lastNote = "";
    }
}
