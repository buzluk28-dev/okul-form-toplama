package tr.buzluk.seslidurak;

import android.app.*;
import android.widget.EditText;
import org.json.*;

/** Kullanıcının kendi işaretlediği geçitler ve tehlikeler. Haritada olmayan geçitler böyle öğretilir; kayıt telefonda durur. */
final class Marks {
    interface Say { void say(String t); }
    private static final String[] TYPE = {"yaya", "yayaisik", "kavsak", "isiksiz", "ust", "alt", "merdiven", "dikkat"},
            NAME = {"Yaya geçidi", "Işıklı yaya geçidi", "Işıklı kavşak", "Işıksız kavşak", "Üst geçit girişi", "Alt geçit girişi", "Merdiven", "Dikkat edilecek başka bir yer"};
    private static void store(Activity a, JSONArray m) { a.getSharedPreferences("ayar", 0).edit().putString("isaretler", m.toString()).apply(); }

    static void ask(Activity a, double lat, double lng, Say s) {
        new AlertDialog.Builder(a).setTitle("Burada ne var?").setItems(NAME, (d, i) -> {
            if (i < NAME.length - 1) { save(a, i, lat, lng, "", s); return; }
            EditText q = new EditText(a); q.setHint("Örneğin kaldırımda direk var"); q.setSingleLine();
            new AlertDialog.Builder(a).setTitle("Ne söylensin?").setView(q).setPositiveButton("Kaydet", (e, w) -> save(a, i, lat, lng, q.getText().toString().trim(), s)).setNegativeButton("Vazgeç", null).show();
        }).setNegativeButton("Vazgeç", null).show();
    }
    private static void save(Activity a, int i, double lat, double lng, String note, Say s) {
        try { store(a, Planner.marks(a).put(Crossings.item(TYPE[i], lat, lng, note))); s.say((note.isEmpty() ? NAME[i] : note) + " işaretlendi. Sonraki yürüyüşlerde söylenecek."); } catch (JSONException e) { s.say("İşaretlenemedi."); }
    }
    /** Oraya gitmeden: çevredeki büyük kavşaklar listelenir, ışıklı olanlar işaretlenir. */
    static void pick(Activity a, double lat, double lng, Say s) {
        s.say("Çevredeki kavşaklar aranıyor.");
        new Thread(() -> {
            java.util.List<Object[]> r = null; try { r = Crossings.junctions(Planner.overpass(Crossings.around(lat, lng, 2500)), lat, lng); } catch (Exception ignored) { }
            java.util.List<Object[]> q = r;
            a.runOnUiThread(() -> { if (a.isFinishing() || a.isDestroyed()) return; if (q == null) { s.say("Kavşak listesi alınamadı. Biraz sonra yeniden deneyin."); return; } if (q.isEmpty()) { s.say("Yakında büyük kavşak bulunamadı."); return; } s.say(q.size() + " kavşak bulundu."); list(a, q, "", s); });
        }).start();
    }
    private static int state(Activity a, Object[] j) {
        JSONArray m = Planner.marks(a); for (int i = 0; i < m.length(); i++) { JSONObject o = m.optJSONObject(i); if (o.optString("t").matches("kavsak|isiksiz") && TripEngine.dist(o.optDouble("y"), o.optDouble("x"), (Double) j[0], (Double) j[1]) < 40) return i; } return -1;
    }
    private static void list(Activity a, java.util.List<Object[]> all, String find, Say s) {
        java.util.List<Object[]> l = new java.util.ArrayList<>(); for (Object[] j : all) if (Names.fold((String) j[2]).contains(Names.fold(find))) l.add(j);
        if (l.isEmpty()) { s.say(find + " adında kavşak bulunamadı."); return; }
        String[] t = new String[l.size()]; for (int i = 0; i < t.length; i++) { Object[] j = l.get(i); int k = state(a, j); t[i] = (k < 0 ? "" : Planner.marks(a).optJSONObject(k).optString("t").equals("kavsak") ? "Işıklı işaretli: " : "Işıksız işaretli: ") + j[2] + ", " + WalkGuide.m((Double) j[3]); }
        new AlertDialog.Builder(a).setTitle("Kavşaklar, " + t.length + " tane. İşaretlemek için dokunun").setItems(t, (d, i) -> {
            Object[] j = l.get(i);
            new AlertDialog.Builder(a).setTitle((String) j[2]).setItems(new String[]{"Işıklı", "Işık yok", "İşareti kaldır"}, (e, w) -> {
                try {
                    JSONArray m = Planner.marks(a); int k = state(a, j); if (k >= 0) m.remove(k); if (w < 2) m.put(Crossings.item(w == 0 ? "kavsak" : "isiksiz", (Double) j[0], (Double) j[1], (String) j[2])); store(a, m);
                    s.say(j[2] + (w == 0 ? " ışıklı olarak işaretlendi." : w == 1 ? " ışıksız olarak işaretlendi." : " işareti kaldırıldı."));
                } catch (JSONException x) { s.say("İşaretlenemedi."); }
                list(a, all, find, s);
            }).setNegativeButton("Geri", (e, w) -> list(a, all, find, s)).show();
        }).setNeutralButton("Cadde adıyla bul", (d, w) -> { EditText q = new EditText(a); q.setHint("Cadde adı"); q.setSingleLine(); new AlertDialog.Builder(a).setTitle("Cadde adıyla bul").setView(q).setPositiveButton("Bul", (e, z) -> list(a, all, q.getText().toString().trim(), s)).setNegativeButton("Vazgeç", null).show(); }).setNegativeButton("Bitti", null).show();
    }
    static void show(Activity a, Say s) {
        JSONArray m = Planner.marks(a); if (m.length() == 0) { s.say("İşaretlediğiniz yer yok. Bir geçidin yanındayken Yürüyüş sekmesinde Geçit ya da tehlike işaretle düğmesine basın."); return; }
        String[] t = new String[m.length()];
        for (int i = 0; i < t.length; i++) { JSONObject o = m.optJSONObject(i); String n = o.optString("n"), k = "İşaret"; for (int j = 0; j < TYPE.length; j++) if (TYPE[j].equals(o.optString("t"))) k = NAME[j]; t[i] = (i + 1) + ". " + (n.isEmpty() ? k : n); }
        new AlertDialog.Builder(a).setTitle("İşaretlediğim yerler. Silmek için dokunun").setItems(t, (d, i) -> new AlertDialog.Builder(a).setTitle(t[i] + " silinsin mi?").setPositiveButton("Sil", (e, w) -> { m.remove(i); store(a, m); s.say("İşaret silindi."); }).setNegativeButton("Vazgeç", null).show()).setNegativeButton("Kapat", null).show();
    }
}
