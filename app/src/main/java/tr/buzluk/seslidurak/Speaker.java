package tr.buzluk.seslidurak;

import android.content.Context;
import android.media.*;
import android.os.Bundle;
import android.speech.tts.*;
import java.util.*;

/** Seçilen ses motoruyla konuşur; konuşurken müziği kısar. */
final class Speaker {
    private final AudioManager am;
    private final AudioFocusRequest focus;
    private final AudioAttributes attr = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    private final List<String> waiting = new ArrayList<>();
    private TextToSpeech tts;
    private boolean ready;
    private int n;

    Speaker(Context c) {
        am = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE);
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK).setAudioAttributes(attr).build();
        String engine = c.getSharedPreferences("ayar", 0).getString("motor", null);
        tts = new TextToSpeech(c.getApplicationContext(), this::init, engine);
    }

    private synchronized void init(int st) {
        if (st != TextToSpeech.SUCCESS || tts == null) return;
        tts.setLanguage(new Locale("tr", "TR"));
        tts.setAudioAttributes(attr);
        tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) {}
            @Override public void onDone(String id) { end(); }
            @Override public void onError(String id) { end(); }
            private void end() { if (!tts.isSpeaking()) am.abandonAudioFocusRequest(focus); }
        });
        ready = true;
        for (String s : waiting) say(s, false);
        waiting.clear();
    }

    synchronized void say(String text, boolean urgent) {
        if (!ready) { waiting.add(text); return; }
        am.requestAudioFocus(focus);
        tts.speak(text, urgent ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD, new Bundle(), "d" + (n++));
    }

    synchronized void close() {
        if (tts != null) { tts.shutdown(); }
        ready = false;
        am.abandonAudioFocusRequest(focus);
    }
}
