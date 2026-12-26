package tr.buzluk.seslidurak;

import java.util.*;
import org.json.*;

/** Yol çevresindeki yaya geçidi, trafik ışığı, alt ve üst geçitleri OpenStreetMap verisinden çıkarır. Android'e bağımlı değildir. */
public final class Crossings {
    private Crossings() {}
    static final int NEAR = 35;
    private static final String BIG = "^(trunk|primary|secondary|tertiary)(_link)?$", CAR = "^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service)(_link)?$";

    /** Overpass sorgusu. */
    public static String query(List<double[]> path) {
        List<double[]> p = Track.simplify(path, 8); int step = p.size() / 60 + 1; StringBuilder b = new StringBuilder("(around:" + NEAR);
        for (int i = 0; i < p.size(); i += step) b.append(point(p.get(i))); if ((p.size() - 1) % step != 0) b.append(point(p.get(p.size() - 1)));
        String a = b.append(")").toString();
        return "[out:json][timeout:15];(node[highway~\"^(crossing|traffic_signals|elevator)$\"]" + a + ";node[railway=subway_entrance]" + a
                + ";way[highway~\"^(footway|steps|path|pedestrian|cycleway)$\"][bridge][bridge!=no]" + a + ";way[highway~\"^(footway|steps|path|pedestrian|corridor)$\"][tunnel][tunnel!=no][tunnel!=building_passage]" + a
                + ";)->.a;way.a->.w;node(w.w)->.n;way(bn.n)[highway=steps]->.s;(.w;.s;)->.c;node(w.c)->.m;way(bn.m)[highway]->.z;way(around.w:4)[highway~\"" + CAR + "\"]->.u;way[highway~\"" + BIG + "\"]" + a.replace("around:" + NEAR, "around:25") + "->.r;(.a;.s;.z;.u;.r;);out body geom qt;";
    }
    private static String point(double[] p) { return String.format(Locale.US, ",%.6f,%.6f", p[0], p[1]); }

    /** Sonuç: {t: tür, y: enlem, x: boylam, n: ek bilgi}. */
    public static JSONArray parse(JSONObject o) throws JSONException {
        JSONArray r = new JSONArray(), e = o.getJSONArray("elements"); List<double[]> lifts = new ArrayList<>(); List<Object[]> metro = new ArrayList<>();
        Map<Long, double[]> at = new HashMap<>(); Set<Long> entrance = new HashSet<>(); List<JSONObject> build = new ArrayList<>(), open = new ArrayList<>(), steps = new ArrayList<>(), cars = new ArrayList<>(), big = new ArrayList<>();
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
                if (h.matches(CAR)) cars.add(x); if (h.matches(BIG)) big.add(x);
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
            // Dere, park ve bahçe köprüleri üst geçit değildir: bir taşıt yolunu aşmalı.
            boolean tunnel = false, stair = false; for (JSONObject w : ways.get(i)) { JSONObject g = w.getJSONObject("tags"); tunnel |= yes(g, "tunnel"); stair |= g.optString("highway").equals("steps"); }
            if (!(tunnel && stair) && !over(ways.get(i), cars)) continue;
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
        for (Object[] j : meet(big)) r.put(item("buyuk", (Double) j[0], (Double) j[1], (String) j[2]));
        for (Object[] q : metro) if (!(Boolean) q[3]) r.put(item("metro", (Double) q[0], (Double) q[1], (String) q[2]));
        return r;
    }
    private static double[][] line(JSONObject w) throws JSONException {
        JSONArray q = w.getJSONArray("geometry"); double[][] r = new double[q.length()][]; for (int i = 0; i < r.length; i++) r[i] = q.isNull(i) ? null : new double[]{q.getJSONObject(i).getDouble("lat"), q.getJSONObject(i).getDouble("lon")}; return r;
    }
    private static boolean over(List<JSONObject> group, List<JSONObject> cars) throws JSONException {
        for (JSONObject w : group) { double[][] a = line(w); for (JSONObject c : cars) { double[][] b = line(c); for (int i = 1; i < a.length; i++) for (int j = 1; j < b.length; j++) if (a[i - 1] != null && a[i] != null && b[j - 1] != null && b[j] != null && cross(a[i - 1], a[i], b[j - 1], b[j])) return true; } }
        return false;
    }
    private static double turn(double[] a, double[] b, double[] c) { return (b[1] - a[1]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[1] - a[1]); }
    private static boolean cross(double[] a, double[] b, double[] c, double[] d) { return turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0; }

    /** Adları farklı büyük caddelerin birleştiği yerler: {enlem, boylam, ad}. Aynı kavşağın köşeleri tek sayılır. */
    private static List<Object[]> meet(List<JSONObject> roads) throws JSONException {
        Map<Long, Set<String>> n = new LinkedHashMap<>(); Map<Long, double[]> at = new HashMap<>(); Set<Object> seen = new HashSet<>();
        for (JSONObject w : roads) {
            String ad = w.getJSONObject("tags").optString("name").trim(); if (ad.isEmpty() || !seen.add(w.optLong("id"))) continue; JSONArray k = w.getJSONArray("nodes"); double[][] g = line(w);
            for (int i = 0; i < k.length() && i < g.length; i++) if (g[i] != null) { long id = k.getLong(i); if (!n.containsKey(id)) n.put(id, new LinkedHashSet<>()); n.get(id).add(ad); at.put(id, g[i]); }
        }
        List<Set<String>> names = new ArrayList<>(); List<double[]> c = new ArrayList<>();   // {enlem toplamı, boylam toplamı, sayı}
        for (Map.Entry<Long, Set<String>> e : n.entrySet()) {
            if (e.getValue().size() < 2) continue; double[] p = at.get(e.getKey()); int k = -1;
            for (int i = 0; i < c.size() && k < 0; i++) if (!Collections.disjoint(names.get(i), e.getValue()) && TripEngine.dist(c.get(i)[0] / c.get(i)[2], c.get(i)[1] / c.get(i)[2], p[0], p[1]) < 45) k = i;
            if (k < 0) { names.add(new LinkedHashSet<>(e.getValue())); c.add(new double[]{p[0], p[1], 1}); } else { names.get(k).addAll(e.getValue()); double[] z = c.get(k); z[0] += p[0]; z[1] += p[1]; z[2]++; }
        }
        List<Object[]> r = new ArrayList<>();
        for (int i = 0; i < c.size(); i++) {
            String own = ""; List<String> l = new ArrayList<>(); for (String x : names.get(i)) if (Names.fold(x).contains("kavsa")) own = x; else l.add(Names.speak(x));
            int z = Math.min(3, l.size()); String t = z < 2 ? String.join("", l) : String.join(", ", l.subList(0, z - 1)) + " ile " + l.get(z - 1); r.add(new Object[]{c.get(i)[0] / c.get(i)[2], c.get(i)[1] / c.get(i)[2], own.isEmpty() ? t : own + (t.isEmpty() ? "" : ", " + t)});
        }
        return r;
    }
    /** Bir noktanın çevresindeki büyük kavşaklar, yakından uzağa: {enlem, boylam, ad, uzaklık}. */
    public static String around(double lat, double lng, int m) { return "[out:json][timeout:20];way[highway~\"" + BIG + "\"][name](around:" + m + String.format(Locale.US, ",%.6f,%.6f", lat, lng) + ");out body geom qt;"; }
    public static List<Object[]> junctions(JSONObject o, double lat, double lng) throws JSONException {
        List<JSONObject> w = new ArrayList<>(); JSONArray e = o.getJSONArray("elements"); for (int i = 0; i < e.length(); i++) if (e.getJSONObject(i).has("geometry")) w.add(e.getJSONObject(i));
        List<Object[]> r = new ArrayList<>(); for (Object[] j : meet(w)) r.add(new Object[]{j[0], j[1], j[2], TripEngine.dist(lat, lng, (Double) j[0], (Double) j[1])});
        r.sort(Comparator.comparingDouble(j -> (Double) j[3])); return r;
    }
    /** Haritada olmayan, resmî kayıtta ya da haberde ışıklı geçen kavşaklar (UKOME 2012/39 ve 2013/16; Çubuk Belediyesi, Ağustos 2016). */
    public static JSONArray known() {
        try { return new JSONArray().put(item("kayit", 40.238760, 33.032660, "")).put(item("kayit", 40.206200, 33.032600, "")).put(item("kayit", 40.211260, 33.033560, "")).put(item("kayit", 40.225414, 33.034181, "Ankara Bulvarı ile Şehit Ali Çakır Caddesi")); } catch (JSONException e) { return new JSONArray(); }
    }
    private static boolean yes(JSONObject g, String k) { return g.has(k) && !g.optString(k).equals("no"); }
    private static Set<Long> nodes(JSONObject w) throws JSONException { Set<Long> r = new HashSet<>(); JSONArray n = w.getJSONArray("nodes"); for (int i = 0; i < n.length(); i++) r.add(n.getLong(i)); return r; }
    public static JSONObject item(String t, double y, double x, String n) throws JSONException { return new JSONObject().put("t", t).put("y", y).put("x", x).put("n", n); }
    /** WalkGuide'ın beklediği biçim. */
    public static List<Object[]> list(JSONArray a) { List<Object[]> r = new ArrayList<>(); for (int i = 0; a != null && i < a.length(); i++) { JSONObject o = a.optJSONObject(i); if (o != null) r.add(new Object[]{o.optString("t"), o.optDouble("y"), o.optDouble("x"), o.optString("n")}); } return r; }
}
