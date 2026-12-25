package com.kaskader.browser;

import java.net.IDN;
import java.net.URI;
import java.net.URLEncoder;
import java.util.Locale;

/** Only the browser's address fields interpret text as a search. */
final class Navigation {
    static final String[] ENGINES = {"Google", "DuckDuckGo", "Bing"};
    private Navigation() {}

    static boolean valid(String address) {
        if (address == null || address.length() > 16384 || address.indexOf('\\') >= 0) return false;
        try {
            URI u = new URI(address);
            String host = u.getHost();
            int port = u.getPort();
            return "https".equalsIgnoreCase(u.getScheme()) && host != null && !host.isEmpty()
                && u.getRawUserInfo() == null && port != 0 && port <= 65535;
        } catch (Exception ignored) { return false; }
    }

    static String resolve(String raw, String engine) {
        String s = raw == null ? "" : raw.trim();
        if (s.isEmpty() || s.length() > 16384) return null;
        boolean explicit = s.regionMatches(true,0,"https://",0,8);
        if (s.matches("(?i)^[a-z][a-z0-9+.-]*:.*") && !explicit
                && !s.matches("^[a-zA-Z0-9.-]+\\.[a-zA-Z0-9-]+:[0-9]+([/?#].*)?$")) return null;
        if (explicit || (!s.matches("(?s).*\\s.*") && s.contains("."))) {
            try {
                String rest = explicit ? s.substring(8) : s;
                if (rest.indexOf('\\') >= 0) return null;
                int split = rest.length();
                for (char mark : new char[]{'/','?','#'}) {
                    int pos=rest.indexOf(mark);
                    if (pos >= 0) split=Math.min(split,pos);
                }
                String authority=rest.substring(0,split);
                if (authority.isEmpty() || authority.contains("@")) return null;
                if (!authority.startsWith("[")) {
                    int sep=authority.indexOf(':');
                    String host=sep<0 ? authority : authority.substring(0,sep);
                    authority=IDN.toASCII(host,IDN.USE_STD3_ASCII_RULES).toLowerCase(Locale.ROOT)
                          + (sep<0 ? "" : authority.substring(sep));
                }
                String url="https://"+authority+rest.substring(split).replace(" ","%20");
                return valid(url) ? new URI(url).toASCIIString() : null;
            } catch (Exception ignored) { return null; }
        }
        if (s.contains("://")) return null;
        String base="DuckDuckGo".equals(engine) ? "https://duckduckgo.com/?q=" :
                "Bing".equals(engine) ? "https://www.bing.com/search?q=" : "https://www.google.com/search?q=";
        try { return base + URLEncoder.encode(s,"UTF-8").replace("+","%20"); }
        catch (Exception ignored) { return null; }
    }
}
