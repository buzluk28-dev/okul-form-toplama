package tr.buzluk.seslidurak;

import android.app.*;
import android.widget.EditText;
import org.json.*;

/** Kullanıcının kendi işaretlediği geçitler ve tehlikeler. Haritada olmayan geçitler böyle öğretilir; kayıt telefonda durur. */
final class Marks {
    interface Say { void say(String t); }
    private static final String[] TYPE = {"yaya", "yayaisik", "kavsak", "ust", "alt", "merdiven", "dikkat"},
            NAME = {"Yaya geçidi", "Işıklı yaya geçidi", "Işıklı kavşak", "Üst geçit girişi", "Alt geçit girişi", "Merdiven", "Dikkat edilecek başka bir yer"};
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
    static void show(Activity a, Say s) {
        JSONArray m = Planner.marks(a); if (m.length() == 0) { s.say("İşaretlediğiniz yer yok. Bir geçidin yanındayken Geçit ya da tehlike işaretle düğmesine basın."); return; }
        String[] t = new String[m.length()];
        for (int i = 0; i < t.length; i++) { JSONObject o = m.optJSONObject(i); String n = o.optString("n"), k = "İşaret"; for (int j = 0; j < TYPE.length; j++) if (TYPE[j].equals(o.optString("t"))) k = NAME[j]; t[i] = (i + 1) + ". " + (n.isEmpty() ? k : n); }
        new AlertDialog.Builder(a).setTitle("İşaretlediğim yerler. Silmek için dokunun").setItems(t, (d, i) -> new AlertDialog.Builder(a).setTitle(t[i] + " silinsin mi?").setPositiveButton("Sil", (e, w) -> { m.remove(i); store(a, m); s.say("İşaret silindi."); }).setNegativeButton("Vazgeç", null).show()).setNegativeButton("Kapat", null).show();
    }
}
