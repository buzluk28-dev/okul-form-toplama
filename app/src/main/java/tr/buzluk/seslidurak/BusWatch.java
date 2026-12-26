package tr.buzluk.seslidurak;

import android.os.*;
import java.util.*;

/**
 * Bir duraktan geçecek otobüsü izler, yaklaştıkça haber verir.
 * arac verilirse yalnızca o aracı izler. haric: izlenmeyecek araçlar (bir sonraki sefer beklenirken önündekiler).
 */
final class BusWatch {
    interface Out { void say(String text, boolean urgent); }
    private final Handler h = new Handler(Looper.getMainLooper());
    private final android.content.Context ctx; private final String hat, kod; private final Out out; private final Set<String> skip = new HashSet<>();
    private String target;                 // kullanıcının seçtiği araç
    private boolean on = true, saidErr, here;
    private int fails, level = -1, missing;
    private String arac = "", lastNote = "";
    private EgoApi.Bus now; private String note = "Otobüs bilgisi henüz alınamadı.";

    BusWatch(android.content.Context ctx, String hat, String kod, String arac, Collection<String> haric, Out out) {
        this.ctx = ctx.getApplicationContext(); this.hat = hat; this.kod = kod; this.out = out; target = arac;
        if (haric != null) skip.addAll(haric);
        poll();
    }
    Runnable onChange;
    private String down() { return (EgoApi.why(ctx) + " " + EgoApi.schedule(ctx, hat, kod)).trim(); }
    void stop() { on = false; h.removeCallbacksAndMessages(null); }

    /** "487,487-3" gibi birden çok hat verilebilir. */
    static List<EgoApi.Bus> ask(String hat, String kod) throws Exception {
        if (!hat.contains(",")) return EgoApi.buses(hat, kod);
        List<EgoApi.Bus> r = EgoApi.buses(null, kod); Set<String> h = new HashSet<>(Arrays.asList(hat.split(","))); r.removeIf(b -> !h.contains(b.hat)); return r;
    }

    /** Son sorgudan beri geçen süre düşülerek söylenir. */
    String status() {
        if (now == null) return fails > 0 ? down() : note;
        // Bağlantı kesildiyse eski süre güncelmiş gibi söylenmez.
        long old = (SystemClock.elapsedRealtime() - now.asked) / 60000;
        if (old >= 1) return hat.replace(",", " ya da ") + " için " + old + " dakikadır güncel bilgi alınamıyor. Otobüs gelmiş olabilir.";
        return now.text() + ".";
    }

    /** Hemen yeniden sorar, yanıt gelince söyler. */
    void ask() {
        new Thread(() -> {
            List<EgoApi.Bus> r = null;
            try { r = ask(hat, kod); } catch (Exception ignored) { }
            List<EgoApi.Bus> q = r;
            h.post(() -> { if (!on) return; if (q != null) take(q, false); out.say(q == null ? down() : status(), true); });
        }).start();
    }

    private void poll() {
        if (!on) return;
        new Thread(() -> {
            List<EgoApi.Bus> r = null;
            try { r = ask(hat, kod); } catch (Exception ignored) { }
            List<EgoApi.Bus> q = r;
            h.post(() -> {
                if (!on) return;
                if (q == null) {
                    if (++fails >= 2 && !saidErr) { saidErr = true; out.say(down() + " Canlı bilgi gelince söyleyeceğim.", false); }
                } else { if (saidErr) out.say("Canlı otobüs bilgisi yeniden geliyor.", false); fails = 0; saidErr = false; take(q, true); }
                // Otobüs yaklaştıkça daha sık sorulur.
                int s = now == null ? 9999 : now.left();
                if (on) h.postDelayed(this::poll, s < 420 ? 10000 : 25000);
            });
        }).start();
    }

    private void take(List<EgoApi.Bus> r, boolean speak) {
        EgoApi.Bus b = null, plan = null, gone = null;
        for (EgoApi.Bus x : r) {
            if (!x.live()) { if (plan == null) plan = x; continue; }
            if (target != null) { if (x.arac.equals(target)) { if (x.coming()) b = x; else gone = x; } }
            else if (x.coming() && !skip.contains(x.arac) && b == null) b = x;
        }
        if (target != null && b == null) {
            if (gone != null && (now != null || here)) {
                note = hat + " durağı geçti."; now = null;
                if (speak) { out.say("Takip ettiğiniz " + hat + " durağı geçti. Bundan sonra gelen " + hat + " takip ediliyor.", true); target = null; arac = ""; level = -1; here = false; take(r, true); }
                return;
            }
            // Araç bir iki sorguda görünmeyebilir; hemen vazgeçilmez.
            if (speak && ++missing == 6) { note = "Takip ettiğiniz " + hat + " EGO bilgisinde görünmüyor."; now = null; out.say(note + " Bundan sonra gelen " + hat + " takip ediliyor.", false); target = null; missing = 0; take(r, true); }
            return;
        }
        missing = 0; now = b;
        if (b == null) {
            here = false;
            note = plan != null ? plan.hat + ": " + plan.note + "." : "Şu anda bu durağa gelen " + hat.replace(",", " ya da ") + " görünmüyor.";
            String key = note.replaceAll("\\d+ (saat|dakika|saniye)", "");
            if (speak && !key.equals(lastNote)) { out.say(note, false); lastNote = key; }
            arac = ""; if (onChange != null) onChange.run();
            return;
        }
        if (onChange != null) onChange.run();
        lastNote = "";
        if (!speak) return;
        int m = b.minutes(), lv = b.arrived() ? 7 : b.left() <= 60 ? 6 : m <= 5 ? 7 - m : m <= 10 ? 1 : 0;   // son beş dakikada her dakika
        if (!b.arac.equals(arac)) { arac = b.arac; level = -1; here = false; }
        if (lv > level) {
            if (lv == 7) { here = true; out.say(b.hat + " durakta.", true); }
            else if (lv == 6) { here = true; out.say(b.hat + " bir dakika içinde geliyor, hazırlanın.", true); }
            else out.say(status(), false);
            level = lv;
        }
    }
}
