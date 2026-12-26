package tr.buzluk.seslidurak;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.*;
import java.util.ArrayList;

/** Evdeyken ya da duraktayken: otobüs yaklaşınca haber verir. */
public class WaitService extends Service {
    static volatile boolean running;
    private Speaker sp; private BusWatch w; private PowerManager.WakeLock wl;
    private final Handler h = new Handler(Looper.getMainLooper());
    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i == null || TripService.STOP.equals(i.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (TripService.WHERE.equals(i.getAction())) { if (w != null) w.ask(); else stopSelf(); return START_NOT_STICKY; }
        final String hat = i.getStringExtra("hat"), kod = i.getStringExtra("kod"), ad = i.getStringExtra("ad");
        android.app.Notification n = note(hat + " bekleniyor");
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(3, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC); else startForeground(3, n);
        } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        if (w != null) w.stop();
        if (sp == null) sp = Speaker.acquire(this);
        if (wl == null) { wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:bekleme"); wl.setReferenceCounted(false); }
        wl.acquire(2 * 60 * 60 * 1000L + 60000);
        running = true;
        String arac = i.getStringExtra("arac");
        ArrayList<String> haric = i.getStringArrayListExtra("haric");
        sp.say(ad + " durağında " + (arac != null ? "seçtiğiniz " + hat : haric != null && !haric.isEmpty() ? "sonraki " + hat : hat) + " takip ediliyor. Yaklaşınca haber vereceğim.", false);
        w = new BusWatch(this, hat, kod, arac, haric, sp::say);
        BusWatch mine = w;
        w.onChange = () -> { if (running && w == mine) getSystemService(android.app.NotificationManager.class).notify(3, note(mine.status())); };
        h.removeCallbacksAndMessages(null);
        h.postDelayed(() -> { sp.say("İki saat doldu, otobüs bekleme durduruldu.", false); h.postDelayed(() -> stopSelf(), 5000); }, 2 * 60 * 60 * 1000L - 10000);
        return START_NOT_STICKY;
    }
    private android.app.Notification note(String t) {
        return Notes.build(this, t, new String[]{"Ne kadar kaldı", "Beklemeyi durdur"},
                new Intent[]{new Intent(this, WaitService.class).setAction(TripService.WHERE), new Intent(this, WaitService.class).setAction(TripService.STOP)});
    }
    @Override public void onDestroy() {
        running = false; h.removeCallbacksAndMessages(null);
        if (w != null) w.stop();
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) Speaker.release();
        super.onDestroy();
    }
}
