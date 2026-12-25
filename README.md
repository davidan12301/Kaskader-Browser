# Kaskader-Browser
Custom Chromium-based browser powered by CEF.

## Kaskader Ecosystem · etapa 1

Prototip local separat de aplicațiile native Windows și Android. Kaskader ID folosește conturi Django, parole Argon2, CSRF și sesiuni în baza de date. Toate modulele web rulează pe aceeași origine. Deconectarea prin POST revocă sesiunea curentă pentru toate. Sesiunea expiră după o oră.

### Testare locală

Din rădăcina proiectului, cu Python 3.12 și Bash, într-un mediu izolat, fără alte servicii pe același host care ar putea primi cookie-uri, folosește doar date fictive.

```bash
python3 -m venv ecosystem/.venv
source ecosystem/.venv/bin/activate
pip install -r ecosystem/requirements.txt
export DJANGO_SETTINGS_MODULE=ecosystem.settings
export KASKADER_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
python -m django test ecosystem
python -m django migrate
KASKADER_LOCAL_HTTP=1 python -m django runserver 127.0.0.1:8000
```

Deschide http://127.0.0.1:8000/register/ și creează două conturi în profiluri separate. Trimite un mesaj în Chat și verifică-l după reîncărcare. În Drive verifică izolarea documentelor. După deconectare, accesarea Hub trebuie să ceară autentificare.

Cheia generată rămâne în mediul shell. Schimbarea ei invalidează sesiunile. SQLite local păstrează conținutul în clar. Lista afișează doar ultimele 50 de intrări. Identificatorii sunt publici pentru membrii care caută destinatari. Limita de 10 POST-uri de autentificare sau înregistrare pe minut și IP este locală procesului. Cookie-urile cer HTTPS implicit. Opțiunea HTTP este exclusiv pentru loopback.

### Plan incremental

| Modul | Disponibil local | Etapa următoare și verificarea principală |
| --- | --- | --- |
| ID | Înregistrare, login, logout | Recuperare verificată, MFA, revocare pe dispozitiv și teste de abuz |
| Browser | Favorite web private | Conectare opțională în Windows și Android prin furnizor OIDC cu PKCE, teste de navigare fără cont și sincronizare |
| Chat | Mesaje directe | Actualizare în timp real și teste de autorizare pe conversație |
| Mail | Ciorne private | Integrare cu furnizor de test, verificarea livrării și a destinatarilor |
| Drive | Documente text private | Fișiere, cote și teste de izolare la descărcare |
| Shorts | Colecție privată de linkuri video | Procesare video izolată, moderare înainte de distribuire |
| Market | Anunțuri comune membrilor | Editare și ștergere de către proprietar, raportări și moderare |
| AI | Bibliotecă privată de instrucțiuni | Inferență opțională după consimțământ, teste fără transfer implicit de date |
| Hub | Lansator pentru toate modulele | Activitate agregată cu verificarea permisiunilor pe fiecare sursă |

Înainte de orice publicare sunt necesare configurarea TLS, administrarea secretelor, limitare distribuită, politici de retenție și ștergere, teste de restaurare, audit de securitate și teste de integrare pe platformele vizate. Nu partaja cookie-ul de sesiune cu clienții nativi.
