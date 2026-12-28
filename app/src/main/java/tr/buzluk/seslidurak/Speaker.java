package tr.buzluk.seslidurak;

import android.content.Context;
import android.media.*;
import android.os.*;
import android.speech.tts.*;
import java.util.*;

/** Seçilen ses motoruyla konuşur; konuşurken müziği kısar. Motor açılmazsa sessiz kalmaz, telefonun kendi motoruna geçer. */
final class Speaker {
    private final Context app; private final AudioManager am;
    private final AudioFocusRequest focus;
    private final AudioAttributes attr = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    private final Handler h = new Handler(Looper.getMainLooper());
    private final List<String> waiting = new ArrayList<>();
    private TextToSpeech tts;
    private boolean ready, closed, dead, fallback;
    private int n, gen;

    // Aynı anda çalışan takipler sırayla konuşsun diye tek konuşmacı paylaşılır.
    private static Speaker shared; private static int users;
    static synchronized Speaker acquire(Context c) { if (shared == null) shared = new Speaker(c); users++; return shared; }
    static synchronized void release() { if (users > 0 && --users == 0) { shared.close(); shared = null; } }

    private Speaker(Context c) {
        app = c.getApplicationContext(); am = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE);
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK).setAudioAttributes(attr).build();
        open(c.getSharedPreferences("ayar", 0).getString("motor", null));
    }

    private synchronized void open(String engine) {
        ready = false; int g = ++gen; if (tts != null) tts.shutdown(); if (engine == null) fallback = true;
        // Yanıt kurucudan önce gelebilir; sıraya konursa tts alanı dolmuş olur.
        tts = new TextToSpeech(app, st -> h.post(() -> init(st, g)), engine);
        h.postDelayed(() -> { synchronized (this) { if (!ready && !closed && g == gen) failed(); } }, 12000);
    }

    private synchronized void init(int st, int g) {
        if (closed || g != gen || ready) return;
        if (st != TextToSpeech.SUCCESS) { failed(); return; }
        int l = tts.setLanguage(new Locale("tr", "TR"));
        if (l < TextToSpeech.LANG_AVAILABLE && !fallback) { failed(); return; }   // seçilen motorda Türkçe yok
        tts.setAudioAttributes(attr);
        tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) {}
            @Override public void onDone(String id) { end(); }
            @Override public void onError(String id) { end(); }
            private void end() { h.post(() -> { synchronized (Speaker.this) { if (!closed && ready && !tts.isSpeaking()) am.abandonAudioFocusRequest(focus); } }); }
        });
        ready = true; dead = false;
        List<String> w = new ArrayList<>(waiting); waiting.clear();
        for (String s : w) say(s, false);
    }

    /** Önce telefonun varsayılan motoru denenir; o da açılmazsa yazılar ekran okuyucunun okuyacağı kısa iletiyle gösterilir. */
    private void failed() {
        if (!fallback) { fallback = true; open(null); return; }
        dead = true; List<String> w = new ArrayList<>(waiting); waiting.clear(); toast("Ses motoru açılamadı. Ayarlardan ses motorunu seçin."); for (String s : w) toast(s);
    }
    private void toast(String t) {
        h.post(() -> android.widget.Toast.makeText(app, t, android.widget.Toast.LENGTH_LONG).show());
        Vibrator v = (Vibrator) app.getSystemService(Context.VIBRATOR_SERVICE); if (v != null) v.vibrate(VibrationEffect.createOneShot(300, VibrationEffect.DEFAULT_AMPLITUDE));
    }

    synchronized boolean busy() { return !dead && (!ready || tts.isSpeaking()); }

    synchronized void say(String text, boolean urgent) {
        if (closed || text == null || text.isEmpty()) return;
        if (dead) { toast(text); return; }
        if (!ready) { waiting.add(text); return; }
        android.util.Log.i("SesliDurak", text); am.requestAudioFocus(focus); quiet = app.getSharedPreferences("ayar", 0).getBoolean("sustur", true); h.removeCallbacks(again); hush.run();
        // Motor arka planda kapanmış olabilir: yeniden açılır, söz kaybolmaz.
        if (tts.speak(text, urgent ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD, new Bundle(), "d" + (n++)) != TextToSpeech.SUCCESS) {
            waiting.add(text); long now = SystemClock.elapsedRealtime(); boolean again = now - reopened < 15000 && reopened > 0; reopened = now;
            if (again) { failed(); return; }
            fallback = false; open(app.getSharedPreferences("ayar", 0).getString("motor", null));
        }
    }
    private long reopened; private volatile boolean quiet;
    /** Program konuşurken ekran okuyucunun sözü kesilir ki iki ses birbirine karışmasın. */
    private final Runnable hush = new Runnable() {
        @Override public void run() {
            android.view.accessibility.AccessibilityManager a = (android.view.accessibility.AccessibilityManager) app.getSystemService(Context.ACCESSIBILITY_SERVICE);
            if (!quiet || a == null || !a.isEnabled()) return;
            try { a.interrupt(); } catch (IllegalStateException e) { return; }
            h.postDelayed(again, 250);
        }
    };
    private final Runnable again = new Runnable() { @Override public void run() { if (!closed && ready && tts.isSpeaking()) hush.run(); } };
    /** Takip sürerken ekran iletilerini de program okur. */
    static synchronized boolean tell(String t) { if (shared == null) return false; shared.say(t, false); return true; }

    private synchronized void close() {
        closed = true; ready = false; h.removeCallbacksAndMessages(null);
        if (tts != null) tts.shutdown();
        am.abandonAudioFocusRequest(focus);
    }
}
