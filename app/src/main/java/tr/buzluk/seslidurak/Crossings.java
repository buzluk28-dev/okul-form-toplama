package tr.buzluk.seslidurak;

import java.util.*;
import org.json.*;

/** Yol çevresindeki yaya geçidi, trafik ışığı, alt ve üst geçitleri OpenStreetMap verisinden çıkarır. Android'e bağımlı değildir. */
public final class Crossings {
    private Crossings() {}
    static final int NEAR = 35;

    /** Overpass sorgusu. */
    public static String query(List<double[]> path) {
        List<double[]> p = Track.simplify(path, 8); int step = p.size() / 60 + 1; StringBuilder b = new StringBuilder("(around:" + NEAR);
        for (int i = 0; i < p.size(); i += step) b.append(point(p.get(i))); if ((p.size() - 1) % step != 0) b.append(point(p.get(p.size() - 1)));
        String a = b.append(")").toString();
        return "[out:json][timeout:15];(node[highway~\"^(crossing|traffic_signals|elevator)$\"]" + a + ";node[railway=subway_entrance]" + a
                + ";way[highway~\"^(footway|steps|path|pedestrian|cycleway)$\"][bridge][bridge!=no]" + a + ";way[highway~\"^(footway|steps|path|pedestrian|corridor)$\"][tunnel][tunnel!=no][tunnel!=building_passage]" + a
                + ";)->.a;way.a->.w;node(w.w)->.n;way(bn.n)[highway=steps]->.s;(.w;.s;)->.c;node(w.c)->.m;way(bn.m)[highway]->.z;(.a;.s;.z;);out body geom qt;";
    }
    private static String point(double[] p) { return String.format(Locale.US, ",%.6f,%.6f", p[0], p[1]); }

    /** Sonuç: {t: tür, y: enlem, x: boylam, n: ek bilgi}. */
    public static JSONArray parse(JSONObject o) throws JSONException {
        JSONArray r = new JSONArray(), e = o.getJSONArray("elements"); List<double[]> lifts = new ArrayList<>(); List<Object[]> metro = new ArrayList<>();
        Map<Long, double[]> at = new HashMap<>(); Set<Long> entrance = new HashSet<>(); List<JSONObject> build = new ArrayList<>(), open = new ArrayList<>(), steps = new ArrayList<>();
        for (int i = 0; i < e.length(); i++) {
            JSONObject x = e.getJSONObject(i), g = x.optJSONObject("tags"); if (g == null) g = new JSONObject(); String h = g.optString("highway");
            if (x.optString("type").equals("node")) {
                double y = x.getDouble("lat"), z = x.getDouble("lon");
                if (h.equals("elevator")) lifts.add(new double[]{y, z});
                else if (h.equals("traffic_signals")) r.put(item("isik", y, z, ""));
                else if (h.equals("crossing") && !g.optString("crossing").matches("no|informal")) {
                    boolean sig = g.optString("crossing").equals("traffic_signals") || g.optString("crossing:signals").equals("yes"); String s = g.optString("traffic_signals:sound");
                    List<String> n = new ArrayList<>(); if (!s.isEmpty() && !s.equals("no")) n.add("Sesli ışık var"); if (g.optString("crossing:island").equals("yes")) n.add("Ortada refüj var"); if (g.optString("tactile_paving").equals("yes")) n.add("Hissedilebilir yüzey var");
                    r.put(item(sig ? "yayaisik" : "yaya", y, z, String.join(". ", n)));
                }
                if (g.optString("railway").equals("subway_entrance")) { entrance.add(x.getLong("id")); metro.add(new Object[]{y, z, Names.speak(g.optString("name")), false}); }
            } else if (x.has("nodes") && x.has("geometry")) {
                JSONArray n = x.getJSONArray("nodes"), q = x.getJSONArray("geometry"); for (int k = 0; k < n.length() && k < q.length(); k++) if (!q.isNull(k)) at.put(n.getLong(k), new double[]{q.getJSONObject(k).getDouble("lat"), q.getJSONObject(k).getDouble("lon")});
                boolean foot = h.matches("footway|steps|path|pedestrian|cycleway|corridor");
                if (foot && (yes(g, "bridge") || yes(g, "tunnel") && !g.optString("tunnel").equals("building_passage"))) build.add(x); else if (h.equals("steps")) steps.add(x); else open.add(x);
            }
        }
        // Birbirine bağlı köprü, tünel ve merdiven parçaları tek geçittir.
        List<Set<Long>> group = new ArrayList<>(); List<List<JSONObject>> ways = new ArrayList<>();
        for (List<JSONObject> src : Arrays.asList(build, steps)) for (JSONObject w : src) {
            Set<Long> n = nodes(w); List<JSONObject> l = new ArrayList<>(); l.add(w); boolean joined = false;
            for (int i = group.size() - 1; i >= 0; i--) if (!Collections.disjoint(group.get(i), n)) { n.addAll(group.remove(i)); l.addAll(ways.remove(i)); joined = true; }
            if (joined || src == build) { group.add(n); ways.add(l); }
        }
        Set<Long> street = new HashSet<>(); for (JSONObject w : open) street.addAll(nodes(w)); street.addAll(entrance);
        for (int i = 0; i < group.size(); i++) {
            boolean under = false; Map<Long, Integer> ends = new LinkedHashMap<>(); Map<Long, String> kind = new HashMap<>();
            for (JSONObject w : ways.get(i)) {
                JSONObject g = w.getJSONObject("tags"); if (yes(g, "tunnel")) under = true; JSONArray n = w.getJSONArray("nodes"); String k = g.has("conveying") && !g.optString("conveying").equals("no") ? "Yürüyen merdivenli" : g.optString("highway").equals("steps") ? "Merdivenli" : "Rampalı ya da düz";
                for (int j : new int[]{0, n.length() - 1}) { ends.merge(n.getLong(j), 1, Integer::sum); if (!kind.containsKey(n.getLong(j)) || k.startsWith("Yürüyen")) kind.put(n.getLong(j), k); }
            }
            List<Long> doors = new ArrayList<>(); for (long n : ends.keySet()) if (street.contains(n)) doors.add(n);
            if (doors.isEmpty() && !under) for (long n : ends.keySet()) if (ends.get(n) == 1) doors.add(n);
            for (long n : doors) {
                double[] p = at.get(n); if (p == null) continue; double far = 0; for (long m : doors) { double[] q = at.get(m); if (q != null) far = Math.max(far, TripEngine.dist(p[0], p[1], q[0], q[1])); }
                String t = kind.get(n); for (double[] q : lifts) if (TripEngine.dist(p[0], p[1], q[0], q[1]) < 30) { t += ". Yakınında asansör var"; break; }
                if (far >= 10) t += ". " + (doors.size() == 2 ? "Öbür ucu " : "En uzak çıkışı ") + WalkGuide.m(far) + " ileride";
                for (Object[] q : metro) if (TripEngine.dist(p[0], p[1], (Double) q[0], (Double) q[1]) < 12) { q[3] = true; t += ". Metroya da buradan girilir" + (((String) q[2]).isEmpty() ? "" : ", " + q[2]); break; }
                r.put(item(under ? "alt" : "ust", p[0], p[1], t));
            }
        }
        for (Object[] q : metro) if (!(Boolean) q[3]) r.put(item("metro", (Double) q[0], (Double) q[1], (String) q[2]));
        return r;
    }
    private static boolean yes(JSONObject g, String k) { return g.has(k) && !g.optString(k).equals("no"); }
    private static Set<Long> nodes(JSONObject w) throws JSONException { Set<Long> r = new HashSet<>(); JSONArray n = w.getJSONArray("nodes"); for (int i = 0; i < n.length(); i++) r.add(n.getLong(i)); return r; }
    public static JSONObject item(String t, double y, double x, String n) throws JSONException { return new JSONObject().put("t", t).put("y", y).put("x", x).put("n", n); }
    /** WalkGuide'ın beklediği biçim. */
    public static List<Object[]> list(JSONArray a) { List<Object[]> r = new ArrayList<>(); for (int i = 0; a != null && i < a.length(); i++) { JSONObject o = a.optJSONObject(i); if (o != null) r.add(new Object[]{o.optString("t"), o.optDouble("y"), o.optDouble("x"), o.optString("n")}); } return r; }
}
