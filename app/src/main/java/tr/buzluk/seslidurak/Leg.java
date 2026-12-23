package tr.buzluk.seslidurak;

import org.json.*;
import java.text.SimpleDateFormat;
import java.util.*;

/** Yolculuğun bir parçası: yürüme, otobüs ya da raylı sistem. */
final class Leg {
    static final int WALK = 0, BUS = 1, RAIL = 2;
    int type; String hat = "", yon = "", to = ""; double lat, lng, metre; long start, end;
    List<Stop> stops = new ArrayList<>();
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
        if (mode.equals("WALK")) {
            l.metre = o.optDouble("distance", 0); l.to = t.optString("stopId").isEmpty() ? dest : Names.speak(t.optString("name"));
            JSONArray st = o.optJSONArray("steps");
            for (int i = 0; st != null && i < st.length(); i++) {
                JSONObject s = st.getJSONObject(i), p = s.getJSONObject("polyline"); List<double[]> q = WalkGuide.decode(p.getString("points"), p.optInt("precision", 6));
                l.steps.add(new Object[]{Math.max(0, l.path.size() - 1), Names.speak(s.optString("streetName")), "STAIRS".equals(s.optString("relativeDirection"))});
                for (double[] x : q) if (l.path.isEmpty() || TripEngine.dist(l.path.get(l.path.size() - 1)[0], l.path.get(l.path.size() - 1)[1], x[0], x[1]) > 0.5) l.path.add(x);
            }
            if (l.path.isEmpty()) l.path.add(new double[]{f.getDouble("lat"), f.getDouble("lon")});
            double[] e = l.path.get(l.path.size() - 1); if (TripEngine.dist(e[0], e[1], l.lat, l.lng) > 1) l.path.add(new double[]{l.lat, l.lng});
        } else {
            l.type = mode.equals("BUS") || mode.equals("COACH") ? BUS : RAIL;
            l.hat = o.optString("routeShortName", o.optString("displayName")); l.yon = Names.speak(o.optString("headsign"));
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
    String line() { return type == RAIL ? (hat.startsWith("A") ? "Ankaray" : hat.startsWith("B") ? "banliyö treni" : hat.replaceAll("-[DG]$", "") + " metrosu") : hat + (type == BUS ? " otobüsü" : ""); }
    /** Aynı yerde bekleme anlamına gelen çok kısa yürümeler. */
    boolean trivial() { return type == WALK && metre < 12; }

    static String clock(long t) {
        SimpleDateFormat f = new SimpleDateFormat("HH:mm", Locale.US), d = new SimpleDateFormat("yyyyDDD", Locale.US); TimeZone z = TimeZone.getTimeZone("Europe/Istanbul"); f.setTimeZone(z); d.setTimeZone(z);
        return (d.format(new Date(t)).equals(d.format(new Date())) ? "" : "yarın ") + f.format(new Date(t));
    }
    private boolean station() { return to.endsWith("İstasyonu"); }
    String goal() { return station() ? to + "na " : to + (stopLike ? " durağına " : " hedefine "); }
    String place() { return station() ? to : to + " durağı"; }
    String describe() {
        if (type == WALK) return goal() + WalkGuide.m(metre) + " yürüyün, yaklaşık " + Math.max(1, Math.round((end - start) / 60000.0)) + " dakika.";
        return first().ad + (type == RAIL ? " istasyonundan " : " durağından ") + line().replace("otobüsü", "otobüsüne").replace("metrosu", "metrosuna").replace("treni", "trenine") + (hat.startsWith("A") && type == RAIL ? "'a" : "") + " binin. Kalkış " + clock(start) + ". "
                + (stops.size() - 1) + (type == RAIL ? " istasyon" : " durak") + " sonra, " + clock(end).replaceAll("(\\d\\d:\\d\\d)", "saat $1") + " gibi " + to + (type == RAIL ? " istasyonunda" : " durağında") + " inin.";
    }
    boolean stopLike;      // yürüyüşün sonu durak mı
}
