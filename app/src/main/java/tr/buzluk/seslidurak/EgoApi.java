package tr.buzluk.seslidurak;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.util.*;

/** Durakları EGO'nun sunucusundan alır ve telefona kaydeder. Resmi bir geliştirici hizmeti değildir. */
final class EgoApi {
    interface Progress { void at(int done, int total); }
    private static final String BASE = "https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=";

    private static File file(Context c, String hat) {
        return new File(c.getFilesDir(), "hat_" + hat.replaceAll("[^0-9A-Za-z-]", "_") + ".json");
    }

    static List<Stop> cached(Context c, String hat) {
        try (InputStream in = new FileInputStream(file(c, hat))) {
            JSONArray a = new JSONArray(new String(all(in), StandardCharsets.UTF_8));
            List<Stop> r = new ArrayList<>();
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.getJSONObject(i);
                r.add(new Stop(o.getInt("s"), o.getString("k"), o.getString("a"), o.optDouble("y", Double.NaN), o.optDouble("x", Double.NaN)));
            }
            return r.isEmpty() ? null : r;
        } catch (Exception e) { return null; }
    }

    static List<Stop> download(Context c, String hat, Progress p) throws Exception {
        JSONArray t = table("DuraklardanGecisSaatleri&HAT=" + URLEncoder.encode(hat, "UTF-8"));
        TreeMap<Integer, Stop> map = new TreeMap<>();
        for (int i = 0; i < t.length(); i++) {
            JSONObject o = t.getJSONObject(i);
            int sira = Integer.parseInt(o.getString("sira").trim());
            if (!map.containsKey(sira))
                map.put(sira, new Stop(sira, o.getString("kod").trim(), Names.speak(o.getString("ad")), Double.NaN, Double.NaN));
        }
        if (map.isEmpty()) throw new IOException("Bu numarayla bir hat bulunamadı: " + hat);
        List<Stop> list = new ArrayList<>(map.values());

        // Bir durağın konumu alınır, çevresindeki duraklar tek istekte doldurulur: sunucuya az yük biner.
        Map<String, double[]> pos = new HashMap<>();
        for (int i = 0; i < list.size(); i++) {
            Stop s = list.get(i);
            if (!pos.containsKey(s.kod)) {
                JSONArray one = table("Durak&KOD=" + s.kod);
                if (one.length() > 0) put(pos, one.getJSONObject(0));
                double[] q = pos.get(s.kod);
                if (q != null) {
                    try {
                        JSONArray near = table("YakinDuraklar&LAT=" + q[0] + "&LNG=" + q[1] + "&MSF=1000");
                        for (int j = 0; j < near.length(); j++) put(pos, near.getJSONObject(j));
                    } catch (IOException ignored) { /* duraklar tek tek alınmaya devam eder */ }
                }
            }
            double[] q = pos.get(s.kod);
            if (q != null) { s.lat = q[0]; s.lng = q[1]; }
            p.at(i + 1, list.size());
        }

        JSONArray a = new JSONArray();
        for (Stop s : list) {
            JSONObject o = new JSONObject().put("s", s.sira).put("k", s.kod).put("a", s.ad);
            if (s.hasPos()) o.put("y", s.lat).put("x", s.lng);
            a.put(o);
        }
        File tmp = new File(c.getFilesDir(), "indirilen.tmp");
        try (OutputStream o = new FileOutputStream(tmp)) { o.write(a.toString().getBytes(StandardCharsets.UTF_8)); }
        if (!tmp.renameTo(file(c, hat))) throw new IOException("Duraklar telefona kaydedilemedi.");
        return list;
    }

    private static void put(Map<String, double[]> m, JSONObject o) {
        try { m.put(o.getString("kod").trim(), new double[]{Double.parseDouble(o.getString("lat").trim()), Double.parseDouble(o.getString("lng").trim())}); }
        catch (Exception ignored) { /* konumu boş durak */ }
    }

    private static JSONArray table(String q) throws Exception {
        IOException last = null;
        for (int i = 0; i < 3; i++) {
            try {
                HttpURLConnection h = (HttpURLConnection) new URL(BASE + q).openConnection();
                h.setConnectTimeout(15000); h.setReadTimeout(20000);
                h.setRequestProperty("User-Agent", "EgoSesliDurak/1.0 (Android)");
                try {
                    int code = h.getResponseCode();
                    if (code != 200) throw new IOException("EGO sunucusu yanıt vermedi, kod " + code);
                    byte[] b; try (InputStream in = h.getInputStream()) { b = all(in); }
                    String s = decode(b).trim();
                    if (s.isEmpty()) return new JSONArray();
                    JSONArray t = new JSONObject(s).optJSONArray("table");
                    return t == null ? new JSONArray() : t;
                } finally { h.disconnect(); }
            } catch (IOException e) { last = e; Thread.sleep(800L * (i + 1)); }
        }
        throw last;
    }

    private static String decode(byte[] b) {
        try {
            String s = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b)).toString();
            return s.startsWith("\uFEFF") ? s.substring(1) : s;
        } catch (CharacterCodingException e) { return new String(b, Charset.forName("windows-1254")); }
    }

    private static byte[] all(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[8192]; int n;
        while ((n = in.read(b)) > 0) o.write(b, 0, n);
        return o.toByteArray();
    }
}
