package com.kaskader.browser;

public final class NavigationTest {
    public static void main(String[] args) {
        String[][] expected = {
            {"example.org","https://example.org"},
            {"EXAMPLE.ORG:8443/a","https://example.org:8443/a"},
            {" https://example.org/a b ","https://example.org/a%20b"},
            {"https://exemplu.md?q=2#page","https://exemplu.md?q=2#page"},
            {"școală & cafea","https://www.google.com/search?q=%C8%99coal%C4%83%20%26%20cafea"},
            {"youtube.com videos","https://www.google.com/search?q=youtube.com%20videos"}
        };
        for (String[] pair : expected) {
            String url=Navigation.resolve(pair[0],"Google");
            if (!pair[1].equals(url) || !Navigation.valid(url)) throw new AssertionError(url);
        }
        for (String input : new String[]{"", "file:///hello", "data:text/html,test", "javascript:alert(1)",
                "content://test", "http://example.org", "https://", "https://me@example.org",
                "https://test.md:65536", "https://foo\\bar.md", "https://bad test.md"}) {
            if (Navigation.resolve(input,"Google") != null || Navigation.valid(input)) throw new AssertionError(input);
        }
        if (!Navigation.resolve("a","Bing").equals("https://www.bing.com/search?q=a")
                || !Navigation.resolve("b","DuckDuckGo").equals("https://duckduckgo.com/?q=b"))
            throw new AssertionError();
        System.out.println("URL and engine checks passed.");
    }
}
