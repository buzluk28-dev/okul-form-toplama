package tr.buzluk.seslidurak;

import java.util.Locale;

/** EGO'nun büyük harfli, kısaltmalı durak adlarını sesli okumaya uygun hale getirir. */
public final class Names {
    private static final Locale TR = new Locale("tr", "TR");
    private static final String[] KEEP = {"EGO", "TOKİ", "ÖSYM", "ASBÜ", "APC", "AVM", "ODTÜ", "TRT", "PTT", "DSİ", "TBMM", "MEB", "OSB", "AKM", "YHT", "GOP", "AŞTİ", "MTA"};

    private Names() {}

    public static String speak(String raw) {
        if (raw == null) return "";
        String s = " " + raw.trim().replaceAll("\\s+", " ") + " ";
        s = s.replaceAll("(\\d)\\.(?=\\p{L})", "$1. ");
        s = s.replaceAll("(?i)(?<=\\s)BEL\\.\\s?EK(?=\\s)", "Belediyesi Ek");
        s = s.replaceAll("(?<=[\\s.])(CD|CAD)\\.?(?=\\s)", "Caddesi");
        s = s.replaceAll("(?<=[\\s.])(SK|SOK)\\.?(?=\\s)", "Sokak");
        s = s.replaceAll("(?<=[\\s.])MH\\.?(?=\\s)", "Mahallesi");
        s = s.replaceAll("(?<=[\\s.])(BLV|BULV)\\.?(?=\\s)", "Bulvarı");
        StringBuilder out = new StringBuilder();
        for (String w : s.trim().split(" ")) {
            if (w.isEmpty()) continue;
            if (out.length() > 0) out.append(' ');
            out.append(word(w));
        }
        // Cümlede zaten "durağı" dendiği için addaki tekrar atılır.
        return out.toString().replaceAll("(?<=.) Durağı$", "");
    }

    /** Hat satırı: "487-3, Çubuk, Ulus, Sıhhiye, özel toplu taşıma". Tireler virgüle çevrilir ki ekran okuyucu ayrı ayrı okusun. */
    public static String line(String kod, String ad, String tur) {
        StringBuilder b = new StringBuilder(kod);
        for (String p : ad.replaceAll("^\\s*\\([^)]*\\)\\s*", "").split("\\s*-\\s*")) if (!p.trim().isEmpty()) b.append(", ").append(speak(p));
        String t = tur.contains("ÖTA") ? "özel toplu taşıma" : tur.contains("ÖHO") ? "özel halk otobüsü" : tur.contains("METRO") ? "metro" : tur.contains("ANKARAY") ? "Ankaray" : tur.contains("BANL") ? "banliyö treni" : "";
        return t.isEmpty() ? b.toString() : b + ", " + t;
    }

    private static String word(String w) {
        for (String k : KEEP) if (w.equals(k)) return w;
        if (w.equals("VE") || w.equals("ve")) return "ve";
        StringBuilder b = new StringBuilder();
        boolean start = true;
        for (int i = 0; i < w.length(); i++) {
            String c = w.substring(i, i + 1);
            if (Character.isLetter(c.charAt(0))) {
                b.append(start ? c.toUpperCase(TR) : c.toLowerCase(TR));
                start = false;
            } else { b.append(c); start = true; }
        }
        return b.toString();
    }

    /** "ÇUBUK LİSESİ" ile "çubuk lisesi" ve "cubuk lisesi" aynı sayılsın. */
    public static String fold(String s) {
        return s.toLowerCase(TR).replace('ı', 'i').replace('ş', 's').replace('ç', 'c')
                .replace('ğ', 'g').replace('ü', 'u').replace('ö', 'o').replace('â', 'a').replace('î', 'i').replace('û', 'u');
    }
}
