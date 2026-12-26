"""Reviewed GitHub Actions archives from tested native and launcher builds. No user-supplied URLs."""
BUILDS = [
    {
        "platform": "windows", "label": "Windows x64 · 2.1",
        "run": 51849964813, "artifact": 17873418432, "size": 271299988,
        "digest": "9ca1351df1bb73805406fa4d81542d9692000a751ff26bc3e03b9a36eeb0c963",
        "expires": "2027-03-25T21:22:58Z",
        "note": "Versiune portabilă nesemnată. Extrage arhiva completă înainte de pornire.",
    },
    {
        "platform": "android", "label": "Android · 2.1",
        "run": 51849969466, "artifact": 17874005820, "size": 32507,
        "digest": "2baeae1faf0446d71f9b31935bb8b01f3ad0e5e299bb68f316701bd68c949c8f",
        "expires": "2027-03-25T21:23:00Z",
        "note": "APK de depanare în arhivă. Folosește un emulator sau un dispozitiv de test.",
    },
]

LAUNCHERS = ("hub", "id", "chat", "mail", "drive", "shorts", "marketplace", "ai", "market")
BUILDS.extend([
    {
        "apps": LAUNCHERS, "platform": "windows", "label": "Windows · 9 scurtături",
        "run": 51851197083, "artifact": 17874246928, "size": 1700,
        "digest": "90cee6231086291c8caa195125f20bdb5db8cab40d099963c26d2375c8deb53a",
        "expires": "2027-03-25T21:33:30Z",
        "note": "Extrage scurtăturile pentru desktop. Ai nevoie de serverul local HTTPS.",
    },
    {
        "apps": LAUNCHERS, "platform": "android", "label": "Android · 9 lansatoare",
        "run": 51851197083, "artifact": 17873769367, "size": 44300,
        "digest": "d8b1f6595bd662df8f6c7883427eb22073bb2d5cd570612497d1f74fdf3fef37",
        "expires": "2027-03-25T21:33:30Z",
        "note": "APK-uri de test pentru Android 7 sau ulterior. Deschid browserul implicit.",
    },
])
