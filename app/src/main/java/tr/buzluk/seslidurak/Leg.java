package tr.buzluk.seslidurak;

import org.json.*;
import java.text.SimpleDateFormat;
import java.util.*;

/** Yolculuğun bir parçası: yürüme, otobüs ya da raylı sistem. */
final class Leg {
    static final int WALK = 0, BUS = 1, RAIL = 2;
    int type; String hat = "", yon = "", to = ""; double lat, lng, metre; long start, end;
    List<Stop> stops = new ArrayList<>();
    List<Object[]> man = new ArrayList<>();   // varsa hazır yürüyüş manevraları
    List<double[]> path = new ArrayList<>(); List<Object[]> steps = new ArrayList<>();

    static long time(String s) {
        try { SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US); f.setTimeZone(TimeZone.getTimeZone("UTC")); return f.parse(s).getTime(); } catch (Exception e) { return 0; }
    }
    private static Stop stop(JSONObject o, int i, String key) {
        String id = o.optString("stopId"); Stop s = new Stop(i, id.substring(id.lastIndexOf('_') + 1), Names.speak(o.optString("name")), o.optDouble("lat"), o.optDouble("lon"));
        long t = time(o.optString(key));
        if (t > 0) { Calendar c = Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul")); c.setTimeInMillis(t); s.dk = c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE); }
        return s;
    }

    static Leg parse(JSONObject o, String dest) throws JSONException {
        Leg l = new Leg(); String mode = o.getString("mode"); JSONObject f = o.getJSONObject("from"), t = o.getJSONObject("to");
        l.start = time(o.optString("startTime")); l.end = time(o.optString("endTime")); l.lat = t.getDouble("lat"); l.lng = t.getDouble("lon");
        l.spots = o.optJSONArray("gecit"); l.spotFail = o.optBoolean("gecitHata");
        if (mode.equals("WALK") && o.has("kendi")) {
            JSONObject k = o.getJSONObject("kendi"); JSONArray p = k.getJSONArray("pts"); for (int i = 0; i < p.length(); i++) l.path.add(new double[]{p.getJSONArray(i).getDouble(0), p.getJSONArray(i).getDouble(1)});
            l.own = true; l.side = k.optString("yan"); l.metre = Track.length(l.path); l.to = t.optString("stopId").isEmpty() ? dest : Names.speak(t.optString("name")); l.end = l.start + (long) (l.metre / 65 * 60000);
        } else if (mode.equals("WALK") && o.has("yaya")) {
            JSONObject y = o.getJSONObject("yaya"); l.path = WalkGuide.decode(y.getString("shape"), 6); man(y, l.man);
            l.metre = Math.round(y.getDouble("length") * 1000); l.to = t.optString("stopId").isEmpty() ? dest : Names.speak(t.optString("name"));
            l.end = Math.max(l.end, l.start + (long) (l.metre / 70 * 60000)); l.side = Track.side(l.path, l.lat, l.lng);
        } else if (mode.equals("WALK")) {
            l.metre = o.optDouble("distance", 0); l.to = t.optString("stopId").isEmpty() ? dest : Names.speak(t.optString("name"));
            JSONArray st = o.optJSONArray("steps");
            for (int i = 0; st != null && i < st.length(); i++) {
                JSONObject s = st.getJSONObject(i), p = s.getJSONObject("polyline"); List<double[]> q = WalkGuide.decode(p.getString("points"), p.optInt("precision", 6));
                l.steps.add(new Object[]{Math.max(0, l.path.size() - 1), Names.speak(s.optString("streetName")), "STAIRS".equals(s.optString("relativeDirection"))});
                for (double[] x : q) if (l.path.isEmpty() || TripEngine.dist(l.path.get(l.path.size() - 1)[0], l.path.get(l.path.size() - 1)[1], x[0], x[1]) > 0.5) l.path.add(x);
            }
            l.crude = l.path.size() < 2;
            if (l.path.isEmpty()) l.path.add(new double[]{f.getDouble("lat"), f.getDouble("lon")});
            double[] e = l.path.get(l.path.size() - 1); if (TripEngine.dist(e[0], e[1], l.lat, l.lng) > 1) l.path.add(new double[]{l.lat, l.lng});
        } else {
            l.type = mode.equals("BUS") || mode.equals("COACH") ? BUS : RAIL;
            l.hat = o.optString("hatlar", o.optString("routeShortName", o.optString("displayName"))); String hs = o.optString("headsign"); l.yon = Names.speak(l.type == RAIL ? hs.substring(hs.lastIndexOf('-') + 1) : hs);
            l.stops.add(stop(f, 1, "departure")); JSONArray m = o.optJSONArray("intermediateStops");
            for (int i = 0; m != null && i < m.length(); i++) l.stops.add(stop(m.getJSONObject(i), i + 2, "arrival"));
            l.stops.add(stop(t, l.stops.size() + 1, "arrival"));
            if (l.type == RAIL) for (int i = 0; i < l.stops.size(); i++) { Stop s = l.stops.get(i), n = new Stop(s.sira, s.kod, s.ad.replaceAll("(?<=.) İstasyonu( \\d)?$", ""), s.lat, s.lng); n.dk = s.dk; l.stops.set(i, n); }
            l.to = l.last().ad;
        }
        return l;
    }
    static Leg bus(String hat, List<Stop> s) { Leg l = new Leg(); l.type = BUS; l.hat = hat; l.stops = s; l.to = l.last().ad; return l; }
    Stop first() { return stops.get(0); }
    Stop last() { return stops.get(stops.size() - 1); }
    /** "M1-D" gibi yön ekleri okunmaz. */
    String line() { return type == RAIL ? (hat.startsWith("A") ? "Ankaray" : hat.startsWith("B") ? "banliyö treni" : hat.replaceAll("-[DG]$", "") + " metrosu") : hat.replace(",", " ya da ") + (type == BUS ? " otobüsü" : ""); }
    /** Aynı yerde bekleme anlamına gelen çok kısa yürümeler. */
    boolean trivial() { return type == WALK && metre < 12; }
    boolean own; String side = "";       // kendi kaydettiği yol; hedefin kaldığı el
    JSONArray spots; boolean spotFail;   // yol çevresindeki geçitler; null: istenmedi
    boolean crude;                       // sokak yolu alınamadı, yalnızca kuş uçuşu yön bilinir
    private static void man(JSONObject y, List<Object[]> r) throws JSONException {
            JSONArray m = y.getJSONArray("maneuvers");
            for (int i = 0; i < m.length(); i++) {
                JSONObject x = m.getJSONObject(i); JSONArray n = x.optJSONArray("street_names"); int type = x.getInt("type");
                String name = n != null && n.length() > 0 ? n.getString(0) : "";
                // Kavşakta geçilen sokağın adı yalnızca cümlede bulunur.
                if (type == 8) { String s = x.optString("instruction"); int k = s.indexOf(" hizasından geçin"); name = k > 0 ? s.substring(0, k).replace("/", " ve ") : ""; }
                r.add(new Object[]{x.getInt("begin_shape_index"), type, Names.speak(name)});
            }
    }
    static WalkGuide guideOf(JSONObject y) throws JSONException { List<Object[]> m = new ArrayList<>(); man(y, m); return WalkGuide.of(WalkGuide.decode(y.getString("shape"), 6), m, null); }
    WalkGuide guide(WalkGuide.Listener o) { WalkGuide g = man.isEmpty() ? new WalkGuide(path, steps, o) : WalkGuide.of(path, man, o); g.sideText = sideText(); g.crude = crude; if (spots != null) g.setSpots(Crossings.list(spots)); return g; }
    /** Geçit özeti; bilgi istenmediyse boş. */
    String spotText() { return type != WALK || path.size() < 2 || crude ? "" : spotFail ? "Yaya geçidi ve ışık bilgisi alınamadı, söylenmeyecek." : spots == null ? "" : guide(null).spotText(); }
    /** "Köprübaşı durağı sol tarafınızda" */
    String sideText() { return side.isEmpty() ? "" : (stopLike ? place() : to) + " " + (side.equals("karşı") ? "tam karşınızda" : side + " tarafınızda") + (own ? "" : " olmalı"); }
    String outline() { return crude ? (metre < 25 ? "" : "Sokak yolu alınamadı, yalnızca yönü ve uzaklığı söyleyebilirim.") : path.size() < 2 ? "" : guide(null).outline() + (side.isEmpty() ? "" : " " + sideText() + "."); }

    static String clock(long t) {
        SimpleDateFormat f = new SimpleDateFormat("HH:mm", Locale.US), d = new SimpleDateFormat("yyyyDDD", Locale.US); TimeZone z = TimeZone.getTimeZone("Europe/Istanbul"); f.setTimeZone(z); d.setTimeZone(z);
        return (d.format(new Date(t)).equals(d.format(new Date())) ? "" : "yarın ") + f.format(new Date(t));
    }
    private boolean station() { return to.endsWith("İstasyonu"); }
    String goal() { return station() ? to + "na " : to + (stopLike ? " durağına " : " hedefine "); }
    String place() { return station() ? to : to + " durağı"; }
    int minutes() { return (int) Math.max(1, Math.round((end - start) / 60000.0)); }
    /** Listede okunan kısa anlatım: nereden binilir, kaç durak ve dakika gidilir, nerede inilir. */
    String ride() {
        String d = type == RAIL ? " istasyon" : " durak";
        return line() + ": " + first().ad + (type == RAIL ? " istasyonundan " + yon + " yönüne" : " durağından") + " binin, " + (stops.size() - 1) + d + (start > 0 ? ", yaklaşık " + minutes() + " dakika" : "") + " gidin, " + to + (type == RAIL ? " istasyonunda" : " durağında") + " inin";
    }
    String describe() {
        if (type == WALK) return goal() + WalkGuide.m(metre) + " yürüyün, yaklaşık " + Math.max(1, Math.round((end - start) / 60000.0)) + " dakika." + (own ? " Kendi kaydettiğiniz yol. " : " ") + outline() + (spotText().isEmpty() ? "" : " " + spotText());
        return first().ad + (type == RAIL ? " istasyonundan " : " durağından ") + line().replace("otobüsü", "otobüsüne").replace("metrosu", "metrosuna").replace("treni", "trenine") + (hat.startsWith("A") && type == RAIL ? "'a" : "") + (type == RAIL ? " " + yon + " yönüne" : "") + " binin. Kalkış " + clock(start) + ". "
                + (stops.size() - 1) + (type == RAIL ? " istasyon" : " durak") + ", yaklaşık " + minutes() + " dakika sonra, " + clock(end).replaceAll("(\\d\\d:\\d\\d)", "saat $1") + " gibi " + to + (type == RAIL ? " istasyonunda" : " durağında") + " inin.";
    }
    boolean stopLike;      // yürüyüşün sonu durak mı
}
