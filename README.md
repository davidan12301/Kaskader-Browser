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
export KASKADER_FACTOR_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
python -m django test ecosystem
python -m django migrate
KASKADER_LOCAL_HTTP=1 python -m django runserver 127.0.0.1:8000
```

Deschide http://127.0.0.1:8000/register/ și creează două conturi în profiluri separate. Trimite un mesaj în Chat și verifică-l după reîncărcare. În Drive verifică izolarea documentelor. După deconectare, accesarea Hub trebuie să ceară autentificare.

Cheia generată rămâne în mediul shell. Schimbarea ei invalidează sesiunile. SQLite local păstrează conținutul în clar. Listele afișează 50 de intrări pe pagină. Identificatorii sunt publici pentru membrii care caută destinatari. Limita de 10 POST-uri de autentificare sau înregistrare pe minut și IP este locală procesului. Cookie-urile cer HTTPS implicit. Opțiunea HTTP este exclusiv pentru loopback.

### Plan incremental

| Modul | Disponibil local | Etapa următoare și verificarea principală |
| --- | --- | --- |
| ID | Profil, TOTP, recuperare și revocare de sesiuni | Recuperare pentru pierderea telefonului și teste de abuz |
| Browser | Favorite web private | Conectare opțională în Windows și Android prin furnizor OIDC cu PKCE, teste de navigare fără cont și sincronizare |
| Chat | Mesaje directe, grupuri și notificări interne | Moderare și administrarea membrilor |
| Mail | Ciorne, dosare și SMTP opțional | Verificarea livrării cu furnizor de test |
| Drive | Documente, cote și S3 opțional | Scanarea fișierelor și test de restaurare |
| Shorts | Colecții, linkuri și redare WebM privată | Procesare video izolată, moderare înainte de distribuire |
| Marketplace | Prețuri, căutare, editare și moderare | Istoric de moderare și contestații |
| AI | Bibliotecă, rezumate și adaptor opțional Ollama | Validare pe un model local instalat |
| Hub | Aplicații fixate și activitate personală | Filtrare după aplicație și perioadă |

Înainte de orice publicare sunt necesare configurarea TLS, administrarea secretelor, limitare distribuită, politici de retenție și ștergere, teste de restaurare, audit de securitate și teste de integrare pe platformele vizate. Nu partaja cookie-ul de sesiune cu clienții nativi.

### Etapa 2 · Kaskader ID

Comenzile de generare a cheilor sunt pentru prima instalare pe o bază de test nouă. Păstrează ambele valori într-un manager de secrete și reîncarcă aceleași valori la repornire. Pierderea cheii Fernet blochează accesul la conturile cu 2FA. Pentru actualizare instalează dependențele și rulează din nou migrațiile. Sesiunile anterioare migrării nu apar în listă și expiră în maximum o oră.

1. Deschide /id/ din Hub pentru numele afișat și unul dintre cele șase avataruri locale. Identificatorul de autentificare rămâne neschimbat.
2. Confirmă parola și salvează offline codul de recuperare. Serverul păstrează doar hash-ul Argon2. Codul poate fi înlocuit sau consumat o singură dată la /recover/.
3. Generează cheia 2FA și introdu-o manual într-o aplicație TOTP standard. Confirmă cu parola și cele șase cifre în zece minute. Sincronizează ceasul dispozitivului. Activarea și dezactivarea invalidează celelalte sesiuni. Resetarea parolei cere și TOTP când este activ și revocă toate sesiunile. Nu există încă recuperare pentru pierderea autentificatorului.
4. Deconectează individual celelalte sesiuni din /id/. Numele browserului este raportat de client și poate fi inexact. Rulează periodic `python -m django clearsessions` pentru eliminarea sesiunilor expirate.

Funcțiile sunt locale. Înainte de integrarea altor căi de autentificare, aplică aceeași verificare 2FA la fiecare intrare. Testele acoperă fluxurile web Django.

### Etapa 3 · Marcaje între Windows și Android

Sincronizarea este manuală și aditivă. Folosește date fictive, un profil separat pentru fiecare cont și doar dispozitive de test proprii. Browserul funcționează și fără cont.

1. Instalează dependențele, configurează cheile persistente și aplică migrațiile de mai sus. Pentru acest test folosește HTTPS. Configurează `KASKADER_CERT` și `KASKADER_CERT_KEY` cu căile absolute către certificatul TLS pentru localhost și cheia lui, păstrate în afara repository-ului. Certificatul trebuie să fie acceptat de Windows și de sistemul Android de test. Nu dezactiva verificarea TLS.
2. Rulează `python -m ecosystem.local_tls` pe PC. Serverul ascultă exclusiv la 127.0.0.1 pe portul 8443. Pentru emulatorul Android conectat prin ADB rulează `adb reverse tcp:8443 tcp:8443`. O autoritate instalată doar în profilul utilizatorului Android poate fi refuzată de aplicație. Folosește o imagine de test cu autoritatea de test în magazinul de sistem.
3. În meniul fiecărui client deschide **Kaskader ID · Marcaje**. Autentifică-te, apoi deschide Browser din Hub. Generează un cod și copiază-l în **Sincronizează marcajele**. Verifică înainte lista locală, inclusiv parametrii și fragmentele URL care pot conține informații private. Șterge codul din clipboard după utilizare.
4. Pentru verificare adaugă câte un marcaj diferit pe fiecare dispozitiv. Sincronizează în ordinea Windows, Android, Windows cu un cod nou de fiecare dată. Ambele liste trebuie să conțină cele două adrese o singură dată. Testează și fără conexiune. La final rulează `adb reverse --remove tcp:8443` și oprește serverul.

Codul autorizează citirea și adăugarea adreselor din cont timp de două minute. Numai ultimul cod din fiecare sesiune este valabil. POST /sync/merge/ primește un tablou JSON de adrese și codul Bearer. Cookie-urile nu acordă acces. Cererile invalide primesc 400, codurile invalide 403, iar depășirea limitei de 100 de adrese distincte 409. Sunt acceptate adrese HTTPS fără credențiale de cel mult 2000 de caractere. Titlurile existente rămân locale, iar marcajele importate folosesc adresa ca titlu. Ștergerile nu se propagă. Copiile locale rămân după logout și pot fi încărcate în alt cont dacă refolosești profilul. La o eroare de rețea transferul către server poate fi deja salvat. Repetarea transferului deduplică adresele identice.

#### Verificări automate

Cu mediul Python activ și OpenSSL instalat, rulează `python -m qa.https_sync` din rădăcina proiectului, cu portul 8443 liber și fără `KASKADER_LOCAL_HTTP=1`. Testul folosește o bază temporară, certificat local temporar și două sesiuni HTTP independente. Verifică autentificarea cu CSRF, generarea codurilor și trei transferuri HTTPS.

Rulările manuale ale fluxurilor Android și Windows din GitHub Actions verifică separat meniul nativ și deschiderea dialogului. Pe Android se verifică și că anularea lasă lista locală goală pe emulatorul nou. Verificarea integrală cu două dispozitive fizice urmează pașii de mai sus.

### Etapa 4 · Hub personal

Aplică migrația 0004 cu `python -m django migrate`. Deschide pagina principală după autentificare. În „Personalizează ordinea”, selectează aplicațiile care apar primele pe toate dispozitivele conectate la același cont. Debifează toate opțiunile pentru ordinea inițială.

Hub afișează numărul total al înregistrărilor proprii și al mesajelor primite, ultimele șase activități cu ora UTC, starea 2FA și numărul sesiunilor înregistrate active. Conținutul mesajelor și al documentelor rămâne în aplicațiile respective. Anunțurile altor membri apar în Marketplace și sunt excluse din activitatea personală. Datele se actualizează la reîncărcare.

Testele din `python -m django test ecosystem` verifică izolarea activității și a preferințelor, protecția CSRF și limita de afișare.

### Etapele 5–6 · Chat, Mail și Drive

Aplică migrarea 0005 cu `python -m django migrate`. Înregistrările existente se păstrează. Mesajele primite anterior apar inițial necitite.

- **Chat** permite mesaje directe și grupuri fixe cu 2–20 de membri. Verifică lista de membri și numărul grupului înainte de trimitere. Prima pagină verifică mesajele la fiecare trei secunde. Reîncarcă pagina pentru grupurile noi. Notificările apar în aplicație, inclusiv în Hub la reîncărcare. Citirea se marchează individual.
- **Mail** livrează implicit între conturi locale. Salvează ciorna cu subiect opțional, apoi specifică destinatarul și trimite o singură dată. Pentru opțiunea SMTP vezi etapa 13.
- **Drive** păstrează separat documentele text și fișierele binare. Fiecare utilizator poate încărca până la 10 MiB de fișiere, maximum 1 MiB fiecare. Doar proprietarul poate descărca sau șterge fișierul. Ștergerea este definitivă.

Folosește exclusiv date fictive. SQLite stochează conținutul în clar, fără scanare antivirus sau criptare integrală a conversațiilor. Verifică izolarea grupurilor, livrarea și cotele cu `python -m django test ecosystem`.

### Etapele 7–9 · Shorts, Market, Marketplace și AI

Rulează `python -m django migrate` pentru migrarea 0006 și `python -m django test ecosystem` pentru teste. Datele deja salvate rămân disponibile. Cele trei module permit căutare și afișează 12 rezultate pe pagină.

**Shorts** păstrează colecțiile în contul proprietarului. Completează opțional numele colecției și alege un link sau un clip WebM. Clipurile sunt private implicit și pot fi propuse comunității conform etapei 14. Clipurile au o limită de 5 MiB fiecare și 20 MiB cumulat pe cont, separat de cota Drive. Redarea acceptă cereri HTTP Range. Verificarea antetului WebM este preliminară. Folosește doar fișiere proprii de test. Nu există transcodare, scanare antivirus sau acces anonim.

**Marketplace** afișează anunțurile membrilor și prețul opțional în lei. Proprietarul poate edita și șterge. Alți membri pot raporta un anunț o singură dată până la soluționare. Conturile Django cu is_staff pot vedea coada de moderare, ascunde anunțuri, respinge raportări sau restabili anunțuri. Proprietarul vede în continuare propriul anunț ascuns. Editarea nu îl republică. Nu există procesare de plăți.

**AI** permite reutilizarea textelor proprii și rezumarea extractivă offline prin frecvența cuvintelor. Rezumatul păstrează cel mult trei propoziții în ordinea inițială. Pentru generare opțională, configurează pe calculatorul serverului un serviciu Ollama cu un model deja instalat, dezactivează accesul cloud în Ollama și setează variabila KASKADER_OLLAMA_MODEL la numele modelului local înainte de pornirea Django. Fără variabilă, generarea este dezactivată. Aplicația contactează exclusiv 127.0.0.1:11434, doar după bifarea acordului și apăsarea butonului de generare. Verifică politica de confidențialitate a serviciului local înainte de utilizare. Aplicația nu salvează automat rezultatele. Testele adaptorului simulează răspunsul serviciului.

### Etapa 10 · Interfață web și securitatea contului

Selectorul din bara de navigare oferă trei opțiuni. Sistem urmează preferința dispozitivului, iar Luminoasă și Întunecată rămân active în browserul curent. Doar opțiunea vizuală este scrisă în localStorage. Stilurile respectă preferința pentru mișcare redusă. Logo-ul, pictogramele și stilurile sunt incluse local.

În Kaskader ID alege „Schimbă parola”. Sunt necesare parola veche, confirmarea celei noi și codul TOTP dacă 2FA este activ. Operația rotește sesiunea curentă, revocă celelalte sesiuni și invalidează codurile de sincronizare, cheia 2FA în curs de configurare și codul de recuperare. Generează apoi un nou cod de recuperare. Factorul deja activ rămâne configurat.

Nu sunt necesare migrări suplimentare. Rulează `python -m django test ecosystem` pentru verificarea regresiilor. În browser verifică înregistrarea și autentificarea cu protecția CSRF activă, persistența temei între pagini și schimbarea parolei cu două sesiuni deschise. Aceste modificări privesc aplicațiile web locale.

### Etapa 11 · Aplicații Kaskader în Browser

Pe Windows alege „Aplicații” din pagina de start sau „Aplicații Kaskader” din meniu. Pe Android folosește butonul omonim de sub câmpul de căutare sau meniul. Panoul afișează Hub, Kaskader ID, Browser (marcaje), Chat, Mail, Drive, Shorts, Market, Marketplace și AI. Selectarea unei destinații deschide o filă nouă. La limita de 20 de file, închide mai întâi o filă.

Folosește serverul HTTPS de test și configurarea Android din etapa 3. Adresa rămâne fixă la https://localhost:8443. Autentificarea web și 2FA se desfășoară în fila aplicației. După autentificare revii la destinația aleasă inclusiv dacă ai creat între timp un cont. Revenirea acceptă doar cele nouă căi interne exacte. Navigarea obișnuită funcționează în continuare fără cont sau server local. Sincronizarea marcajelor se declanșează separat, manual.

Testele din `python -m django test ecosystem` verifică rutele și revenirea după autentificare. Fluxurile manuale Windows și Android din GitHub Actions verifică deschiderea și închiderea panoului și a dialogului de sincronizare. Pentru verificarea integrală pe dispozitiv, deschide Chat din panou, autentifică-te și confirmă că fila anterioară a rămas deschisă.

### Etapa 12 · Fotografii, mesaje vocale și apeluri web

Reinstalează dependențele cu `pip install -r ecosystem/requirements.txt` pentru Pillow. Nu sunt necesare migrații noi. Deschide Chat în două sesiuni de browser cu conturi diferite, pe HTTPS sau localhost.

- **Atașamente**. Alege un destinatar sau grup. Poți trimite text, o fotografie JPEG/PNG de cel mult 12 megapixeli sau un mesaj vocal WebM Opus. Limita este de 4 MiB la încărcare și 20 MiB per expeditor, separat de Drive. Fotografiile sunt recodificate în JPEG la maximum 1920 px pe latura lungă. Verificarea audio este preliminară. Folosește doar fișiere de test de încredere.
- **Voce**. Apasă „Înregistrează voce”, permite accesul la microfon și oprește înregistrarea în cel mult 60 de secunde. Ascultă previzualizarea și apasă „Trimite”. Înregistrarea nu se trimite automat.
- **Apel direct**. Completează destinatarul și alege audio sau video. Celălalt participant trebuie să aibă Chat deschis și să accepte explicit. Browserul solicită permisiuni pentru microfon și, la video, cameră. Închiderea filei sau navigarea întrerupe apelul. Permisiunile web sunt limitate la pagina Chat. Aplicațiile native pot impune restricții suplimentare.

WebRTC folosește conexiuni directe, fără STUN sau TURN extern. Participanții pot afla adrese IP. Rețelele restrictive pot împiedica apelurile. Semnalizarea funcționează într-un singur proces Django. Ofertele expiră după un minut, apelurile după 30 de minute. Datele de semnalizare expirate se elimină la următoarea cerere. Serverul nu înregistrează fluxurile apelurilor. Atașamentele rămân stocate necriptat în SQLite. Nu există notificări de apel în fundal.

Rulează `python -m django test ecosystem` pentru verificările de acces și izolare. Fluxul „Chat media checks” verifică în Chromium două sesiuni cu dispozitive simulate, inclusiv primirea unei înregistrări, conectarea video, recepția cadrelor, apelul audio și închiderea ambelor apeluri.

### Etapa 13 · Mail și Drive

Reinstalează dependențele cu `pip install -r ecosystem/requirements.txt`, aplică migrarea 0007 cu `python -m django migrate` și rulează `python -m django test ecosystem`. Configurația implicită păstrează poșta internă și fișierele locale. Folosește date fictive. Nu include secrete în repository.

#### Poștă externă opțională

Dosarele Primite, Expedieri și Ciorne filtrează mesajele contului curent. Primirea funcționează între conturi Kaskader. Pentru expediere externă de test, configurează în mediul serverului:

- `KASKADER_SMTP_HOST` pentru serverul SMTP cu STARTTLS obligatoriu pe portul 587.
- `KASKADER_SMTP_USER` și `KASKADER_SMTP_PASSWORD` din managerul de secrete.
- `KASKADER_SMTP_FROM` pentru adresa verificată a expeditorului comun.
- `KASKADER_SMTP_RECIPIENTS` pentru adresele exacte permise, separate prin virgulă.

Doar utilizatorii staff pot confirma explicit o expediere externă. Sunt trimise subiectul și textul. Acceptarea SMTP nu garantează sosirea în inbox. Dacă răspunsul lipsește sau procesul se oprește, verifică jurnalul furnizorului înainte de a crea o nouă ciornă. O ciornă rezervată nu poate fi retrimisă automat sau intern. Importul IMAP nu este implementat.

#### Fișiere criptate în Amazon S3

Folosește un bucket privat de test cu acces public blocat și o identitate AWS autorizată doar pentru PutObject, GetObject și DeleteObject sub prefixul `kaskader/drive/`. SDK-ul folosește configurația de regiune și identitatea standard AWS. Configurează `KASKADER_DRIVE_BUCKET` și o cheie Fernet separată, persistentă, în `KASKADER_DRIVE_KEY`. Păstrează cheia în managerul de secrete cu copie de siguranță. Pierderea cheii sau schimbarea bucketului întrerupe accesul la obiectele vechi.

Alege opțiunea S3 pentru fiecare fișier nou. Serverul criptează conținutul înainte de transfer și îl decriptează numai după verificarea proprietarului. Baza de date păstrează numele, dimensiunea și identificatorii obiectului. Copia criptată din etapa 29 este opțională. Fișierele existente rămân locale. Cota de 10 MiB se aplică împreună ambelor destinații. Nu există migrare automată sau fallback local la eroare.

Ștergerea respectă politica de versiuni și retenție a bucketului. Operațiile S3 și SQLite nu sunt atomice împreună. Verifică eventualele obiecte orfane după întreruperi sau ștergerea conturilor. Testele folosesc transport SMTP simulat și răspunsuri S3 simulate, fără acces la conturi externe.

### Etapa 14 · Comunitatea Shorts și Marketplace

Aplică migrarea 0008 cu `python -m django migrate`. Toate clipurile existente rămân private. Accesul la comunitate necesită autentificare.

- **Profil**. Din Shorts sau Marketplace, deschide „Profilul meu în comunitate”. Membrii pot vedea identificatorul, avatarul, descrierea opțională de maximum 240 de caractere și publicațiile vizibile. Datele de securitate și activitatea privată din Hub rămân separate.
- **Shorts**. Selectează „Distribuie în comunitate” pentru un WebM propriu și confirmă trimiterea la verificare. Linkurile externe rămân private. Un alt cont cu rol staff poate aproba sau respinge clipul în Moderare. După aprobare, membrii pot vedea și descărca materialul, inclusiv numele fișierului și al colecției. Retragerea oprește accesul celorlalți la server, fără a șterge eventualele copii deja descărcate. Comentariile și aprecierile redevin vizibile la republicare.
- **Discuții**. Membrii pot aprecia sau retrage aprecierea, publica un comentariu de maximum 600 de caractere și raporta publicația. Autorii comentariilor și moderatorii le pot șterge. Moderatorii pot ascunde și restabili publicații.
- **Marketplace**. Fiecare membru poate modifica propria notă de la 1 la 5 pentru un anunț al altui membru. Media și numărul de note evaluează anunțul. Nu există verificare a achizițiilor.

Folosește numai materiale de test de încredere. Aprobarea manuală nu validează siguranța tehnică a fișierelor. Verifică fluxul cu trei conturi distincte (autor, moderator, cititor) și rulează `python -m django test ecosystem`.

### Etapa 15 · Kaskader Market și Marketplace

Aplică migrarea 0009 cu `python -m django migrate`. Deschide `/market/` în orice browser conectat la serverul local, inclusiv fără autentificare. Hub, bara de navigare și lansatoarele native au acces direct la catalog.

| Destinație | Rută | Acces |
| --- | --- | --- |
| Market | `/market/` | Catalog web, capturi demonstrative, căutare, platforme și recenzii |
| Browser | `/market/browser/` | Arhive de test Windows x64 și Android, când sunt disponibile |
| Marketplace | `/apps/market/` | Anunțurile comunității, cu autentificare |

Numele intern `market` al anunțurilor și ruta veche rămân pentru compatibilitate. Recenziile aplicațiilor sunt independente de evaluările anunțurilor. Fiecare cont poate publica, modifica sau șterge o recenzie per aplicație. Textul și numele de utilizator sunt vizibile inclusiv fără autentificare.

**Instalare web.** Deschide fișa aplicației pe HTTPS sau localhost. Folosește butonul de instalare când apare sau meniul browserului. Fiecare aplicație are manifest și identificator propriu. Pentru Browser, versiunea web deschide marcajele. Modulele web folosesc versiunea curentă de pe server la reîncărcare și nu funcționează offline. Instalarea depinde de browser și sistemul de operare.

**Pachete native.** Browser are propriile pachete native. Pentru lansatoare vezi etapa 16. Catalogul indică arhivele ZIP temporare din GitHub Actions. Descărcarea necesită autentificare GitHub. Pachetul Windows este portabil și nesemnat. APK-ul este de depanare. Nu sunt versiuni stabile sau instalatoare de producție. Verifică SHA-256 al arhivei ZIP cu `Get-FileHash -Algorithm SHA256` în PowerShell sau `sha256sum` pe Linux. Integritatea arhivei nu înlocuiește semnătura editorului. Actualizarea nativă este manuală.

La schimbarea buildurilor, verifică rezultatul testelor, commitul, ID-urile, dimensiunile, digesturile și expirarea prin API-ul GitHub Actions înainte să modifici `ecosystem/packages.py`. Arhivele expirate sunt ascunse automat. Ștergerea anticipată din GitHub necesită actualizarea catalogului. Nu publica automat artefacte de test ca versiuni stabile.

Rulează `python -m django test ecosystem` pentru verificarea rutelor, izolării, filtrelor, expirării și recenziilor. Capturile din `ecosystem/previews/` provin dintr-o bază temporară cu date fictive.

### Etapa 16 · Lansatoare pentru cele nouă aplicații web

Market prezintă separat Browser, care are propriile pachete native, și lansatoarele pentru Hub, ID, Chat, Mail, Drive, Shorts, Marketplace, AI și Market. Lansatoarele deschid rute fixe la `https://localhost:8443` prin browserul sistemului. Sesiunea depinde de profilul browserului ales. Nu includ serverul Django și nu oferă acces offline.

1. Pregătește serverul local și certificatul conform etapei 3. Android necesită redirecționarea portului și încredere în certificatul de test. Verifică mai întâi că browserul dispozitivului poate deschide pagina HTTPS fără avertismente.
2. Pe Windows, în fișa aplicației din Market, descarcă arhiva individuală fără cont GitHub și extrage fișierul `.url`. Poți muta scurtătura pe desktop. Arhiva comună din GitHub Actions include toate cele nouă scurtături.
3. Pe Android extrage arhiva de test GitHub și instalează numai APK-urile dorite pe emulator. Fiecare are identificator separat, nu solicită permisiuni și ignoră adresele primite din exterior. Semnătura de depanare se poate schimba între rulări. Nu folosi aceste APK-uri pentru distribuție de producție.

Pentru reproducere, din rădăcina proiectului rulează `python -m launchers.build windows /tmp/kaskader-shortcuts`. Pentru Android copiază directorul `launchers/android` într-un director de lucru nou, rulează `python -m launchers.build android DIRECTOR` și apoi `gradle -p DIRECTOR assembleDebug` cu Java 17, Gradle 8.9 și SDK 35. Sursa rutelor este `ecosystem/products.py`.

Fluxul „Kaskader app launchers” verifică scurtăturile cu Windows Script Host, verifică semnăturile APK și pornește lansatoarele într-un emulator temporar. Testul urmărește destinația cererii Android VIEW. Disponibilitatea serverului și autentificarea se verifică separat.

## Etapa 17 — Kaskader Suite Test

Pachetele de test includ Python, Django și un server care ascultă doar pe 127.0.0.1. Descarcă arhiva din GitHub Actions după autentificare și extrage fișierele. Artefactele expiră. Folosește date de test.

- **Windows x64** — rulează `Kaskader-Suite-Test-x64.exe` și alege Kaskader Hub din meniul Start → Kaskader Suite Test. Păstrează consola deschisă cât timp lucrezi. Modulele se deschid în browserul implicit pe portul 8765. Kaskader Browser are o scurtătură separată. Oprește serverul cu Ctrl+C înainte de dezinstalare. Datele și cheile rămân în `%LOCALAPPDATA%\Kaskader\SuiteTest`.
- **Android** — instalează `Kaskader-Suite-Test.apk` pe un dispozitiv de test ARM64 sau un emulator x86_64. Deschide Market și intră în Hub. Browser se instalează separat. APK-ul folosește o semnătură de depanare care se poate schimba între compilări. Dezinstalarea șterge datele locale.
- Creează un Kaskader ID în fiecare instalare. Hub, Chat, Mail, Drive, AI, Shorts, Marketplace și Market folosesc același spațiu local pe dispozitiv. Nu există sincronizare între dispozitive. Lansatoarele HTTPS din etapa 16 necesită serverul lor separat. Serviciile externe și apelurile audio/video nu sunt validate în aceste pachete.

Pentru reproducere, pornește manual workflow-urile `windows-custom.yml` și `mobile-suite.yml`. Pe Windows, `installer/test.ps1` verifică instalarea, scurtăturile, catalogul, accesul protejat și dezinstalarea. Pe Android, `installer/mobile-check.sh` verifică deschiderea catalogului în emulator. Verifică separat fluxurile cu autentificare pe dispozitiv înainte de distribuție.

Pentru testul HTTP local pe Linux, instalează dependențele ecosistemului și `waitress==3.0.2`, apoi rulează `python -m installer.check_local`. Testul folosește o bază temporară și verifică refuzul accesului fără identificatorul dispozitivului, înregistrarea, autentificarea, rutele și deconectarea.

## Etapa 18 — Kaskader ID pe un server comun de test

Profilul opțional `shared_id.settings` rulează toate modulele web pe aceeași origine HTTPS. Intră în același cont din două browsere. În Kaskader ID poți revoca sesiunea celuilalt dispozitiv. Instalatoarele locale folosesc în continuare spații separate. Conturile locale nu sunt migrate automat.

### Configurare pentru un mediu izolat

1. Folosește o mașină Linux dedicată, cu Python 3.12 și `pip install -r shared_id/requirements.txt`. Configurează PostgreSQL pe socketul local `/var/run/postgresql`, cu autentificare peer și o bază dedicată. Setează `PGUSER` și `PGDATABASE`. Utilizează o instanță Redis dedicată, accesibilă exclusiv proceselor de încredere la 127.0.0.1 pe portul 6379, pentru limitarea comună a încercărilor de autentificare.
2. Setează `DJANGO_SETTINGS_MODULE=shared_id.settings` și `KASKADER_HOST` la numele DNS dedicat, fără schemă, cu portul opțional descris în etapa 21. Toate subdomeniile sale trebuie să suporte HTTPS. HSTS se aplică un an și include directiva preload. Aceasta nu înscrie automat domeniul în listele browserelor.
3. Injectează dintr-un gestionar de secrete valori persistente și independente pentru `KASKADER_SECRET_KEY` (minimum 50 de caractere aleatoare) și `KASKADER_FACTOR_KEY` (cheie Fernet). Păstrează copii de siguranță protejate. Lasă `KASKADER_LOCAL_HTTP` nesetat.
4. Rulează `python -m django check --deploy --fail-level WARNING` și `python -m django migrate`. Configurează serverul WSGI pentru `shared_id.wsgi:application`, cu certificat valid, schemă HTTPS și adresa reală a clientului în REMOTE_ADDR. Nu accepta antete de proxy furnizate de clienți. Verifică restaurarea datelor și accesul de pe dispozitive reale înainte de publicare.

Workflow-ul Shared ID integration folosește servicii temporare și verifică două sesiuni, revocarea selectivă, HTTPS, CSRF și contorul Redis. Testele folosesc clienții Django, fără trafic public sau certificat real.

## Etapa 19 — lansatoare pentru serverul comun

În GitHub Actions, pornește manual **Kaskader app launchers** și completează câmpul `host` cu valoarea exactă a lui `KASKADER_HOST` de pe serverul administrat de tine. Verifică domeniul înainte de distribuire. Câmpul gol păstrează modul local. Pentru generare manuală setează aceeași variabilă înainte de comenzile din etapa 16.

Pe Windows extrage scurtăturile, iar pe Android instalează APK-urile de test dorite. Cele nouă lansatoare deschid adrese HTTPS fixe în browserul implicit. Autentifică-te pe fiecare dispozitiv cu același Kaskader ID. Folosește același profil pe acel dispozitiv pentru a reutiliza sesiunea. Datele locale rămân separate. Pachetele Android au aceiași identificatori ca lansatoarele locale. Dacă semnătura de test diferă, dezinstalează lansatorul anterior înainte de instalare.

Market pe serverul comun generează scurtăturile Windows pentru domeniul configurat și ascunde pachetele de lansatoare pentru localhost. Compilările automate pe ramura de dezvoltare folosesc id.example.test, un domeniu rezervat pentru verificarea destinațiilor. Aceste artefacte nu se distribuie utilizatorilor.

## Etapa 20 — server privat HTTPS pentru Kaskader ID

După configurarea din etapa 18, setează `KASKADER_TLS_CERT` la calea lanțului de certificate PEM pentru domeniul ales și `KASKADER_TLS_KEY` la calea cheii private PEM. Ține fișierele în afara repository-ului și restricționează accesul la cheie. Pe mașina de test, rezolvă local domeniul dedicat la 127.0.0.1. Din rădăcina proiectului, cu mediul virtual activ, rulează

```sh
python -m django check --deploy --fail-level WARNING
python -m django migrate --noinput
gunicorn -c shared_id/gunicorn.conf.py shared_id.wsgi:application
```

Accesează domeniul prin HTTPS pe portul 8443 la ruta `/id/`. Verifică certificatul fără a dezactiva validarea TLS. Oprește serverul cu Ctrl+C. Gunicorn acceptă doar conexiuni locale, cu TLS 1.2 sau mai nou. Pentru lansatoare pe portul 8443 urmează etapa 21.

În CI, `shared_id.check_https` folosește o bază temporară, un certificat generat la fiecare execuție și numele rezervat `id.example.test`. Testul creează un utilizator temporar, verifică protecția CSRF, autentificarea, accesul la ID, Chat și Drive și blocarea accesului după deconectare. Nu îl rula pe baze cu date reale.

## Etapa 21 — acces privat din lansatoare

Pentru serverul din etapa 20, setează aceeași valoare în `KASKADER_HOST` pe server și în câmpul `host` la compilare, de exemplu `id.example.test:8443`. Înlocuiește domeniul de exemplu cu domeniul dedicat din certificatul tău. Certificatul și înregistrarea DNS folosesc doar numele, fără port. Dacă omiți portul, lansatoarele comune folosesc în continuare HTTPS pe 443.

Pentru un PC Windows de test separat, cu acces SSH autorizat la gazda Linux, mapează numele din certificat la 127.0.0.1 pe PC și deschide un tunel local în PowerShell. Înlocuiește utilizatorul și gazda SSH cu datele infrastructurii tale.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8443:127.0.0.1:8443 utilizator@gazda-linux
```

Verifică identitatea serverului SSH. Deschide scurtătura ID, autentifică-te și verifică Chat în același profil. Închide tunelul cu Ctrl+C. Serverul rămâne accesibil doar local. Un telefon separat necesită propria conexiune privată și rezolvarea corectă a numelui. Emulatorul din CI verifică destinațiile Android, iar testul HTTPS verifică cele nouă arhive Windows generate de Market și accesul la rutele lor.

## Etapa 22 — serviciu Linux privat

Pe o gazdă dedicată Ubuntu 24.04 cu systemd, unitatea `shared_id/kaskader-id.service` pornește serverul pe 127.0.0.1:8443 și îl repornește după o eroare. Restricțiile de rețea permit doar traficul local. Integrările care necesită internet nu sunt disponibile în acest profil.

1. Creează contul de sistem și grupul `kaskader`, fără acces interactiv. Configurează autentificarea PostgreSQL peer pentru rolul omonim, proprietar al unei baze dedicate, și Redis local conform etapei 18.
2. Instalează directoarele `ecosystem`, `launchers` și `shared_id` în `/opt/kaskader` dintr-o copie curată. Creează acolo mediul Python 3.12 `venv` și instalează `shared_id/requirements.txt`. Codul și mediul trebuie să fie citibile, dar fără drept de modificare pentru contul serviciului.
3. În `/etc/kaskader`, creează trei fișiere deținute de root cu permisiuni 0600. Folosește `tls.pem` și `tls.key` din etapa 20. În `id.env` pune câte o atribuire pe linie pentru PGUSER, PGDATABASE, KASKADER_HOST cu portul 8443, KASKADER_SECRET_KEY și KASKADER_FACTOR_KEY. Nu include aceste fișiere în Git.
4. Fă o copie de siguranță înainte de actualizare. Aplică migrările sub contul serviciului, apoi verifică și activează unitatea din rădăcina proiectului.

```sh
sudo systemd-run --wait --pipe --collect -p User=kaskader -p WorkingDirectory=/opt/kaskader \
  -p EnvironmentFile=/etc/kaskader/id.env /opt/kaskader/venv/bin/python -m django migrate --settings=shared_id.settings --noinput
sudo install -m 644 shared_id/kaskader-id.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemd-analyze verify kaskader-id.service
sudo systemctl enable --now kaskader-id
sudo systemctl status kaskader-id
```

La pornire se verifică setările Django, migrările restante, perechea certificat–cheie și Redis. Verifică separat domeniul, lanțul și expirarea certificatului. După actualizarea codului sau reînnoirea certificatului folosește `sudo systemctl restart kaskader-id`. Pentru diagnostic folosește `sudo journalctl -u kaskader-id -n 50`. Pentru oprire și dezactivare folosește `sudo systemctl disable --now kaskader-id`. Datele rămân în PostgreSQL.

## Etapa 23 — copii PostgreSQL criptate și restaurare izolată

Pe Ubuntu instalează `age` și utilitarele PostgreSQL compatibile cu serverul. Generează cheia cu `age-keygen -o recovery.key` pe o mașină de recuperare izolată. Păstrează cheia privată în siguranță în afara serverului. Transferă numai cheia publică produsă de `age-keygen -y recovery.key` în `/etc/kaskader/recipients.txt` pe server. Fișierul trebuie să fie deținut de root și citibil de kaskader. În `/etc/kaskader/backup.env` setează doar PGDATABASE la numele bazei din etapa 22.

Instalează scriptul backup.sh în /opt/kaskader/shared_id și rulează din proiect

```sh
sudo install -m 644 shared_id/kaskader-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start kaskader-backup.service
sudo systemctl enable --now kaskader-backup.timer
sudo systemctl list-timers kaskader-backup.timer
```

Programarea zilnică este la 03:00 UTC. Verifică jurnalul cu `sudo journalctl -u kaskader-backup.service`. Copiază fișierele .dump.age din /var/lib/kaskader-backups într-un depozit separat cu acces restricționat și istoric protejat. Monitorizează spațiul și stabilește retenția. Nu se șterg automat arhive. Copia include datele din PostgreSQL, cu excepția sesiunilor și dispozitivelor. Salvează separat obiectele externe Drive, configurația și cheile persistente, inclusiv cheia pentru 2FA.

### Exercițiu de recuperare

Folosește o gazdă izolată cu utilizatorul Linux și rolul PostgreSQL kaskader, spațiu temporar criptat suficient pentru copia decriptată și o arhivă dintr-o sursă verificată. Criptarea pentru o cheie publică nu certifică expeditorul. Nu restaura arhive necunoscute.

```sh
sudo bash shared_id/restore.sh kaskader_restore_exercitiu /cale/recovery.key /cale/copie.dump.age
```

Scriptul cere o bază nouă cu prefixul kaskader_restore_ și nu modifică baza activă. Dacă importul eșuează după creare, baza goală poate rămâne pentru diagnostic. Verifică migrările, conturile, 2FA și conținutul Drive înainte de orice schimbare a bazei active. Revizuiește modificările de securitate ulterioare copiei, inclusiv parolele și codurile de recuperare schimbate. Utilizatorii trebuie să se autentifice din nou.

## Etapa 24 — monitorizare locală

Pe gazda din etapele 22–23, actualizează directorul shared_id din /opt/kaskader. În /etc/kaskader/monitor.env, deținut de root, setează pe linii separate PGDATABASE și KASKADER_HOST la aceleași valori ca în id.env. Pentru o autoritate de certificare privată, setează și MONITOR_CA la calea certificatului public PEM al autorității, citibil de kaskader. Monitorul folosește portul local 8443. Nu are nevoie de cheia privată sau de secretele aplicației.

```sh
sudo install -m 644 shared_id/kaskader-monitor.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start kaskader-monitor.service
sudo systemctl enable --now kaskader-monitor.timer
sudo systemctl list-timers kaskader-monitor.timer
sudo journalctl -u kaskader-monitor.service -p err -n 30
```

Verificările rulează aproximativ la fiecare cinci minute și înregistrează local componentele cu probleme. Nu se trimit notificări externe. Un rezultat negativ produce codul de ieșire 1. După remediere, rulează din nou serviciul și verifică starea cu systemctl status.

- HTTPS verifică certificatul, numele serverului și formularul de autentificare. Verifică jurnalul kaskader-id și valabilitatea certificatului dacă testul eșuează.
- PostgreSQL citește tabela migrărilor. Verifică rolul local și baza configurată.
- Redis verifică răspunsul PING pe 127.0.0.1 la portul 6379.
- backup caută în /var/lib/kaskader-backups cel puțin o arhivă locală nevidă pentru baza configurată, cu vechime de maximum 30 de ore, fără acces pentru grup sau alți utilizatori. Verifică jurnalul kaskader-backup și spațiul disponibil. Verificarea nu garantează integritatea datelor. Păstrează testele de restaurare și monitorizarea separată a copiilor externe.

Un monitor local nu poate raporta oprirea completă a gazdei. Pentru dezactivare folosește `sudo systemctl disable --now kaskader-monitor.timer`.

## Etapa 26 — actualizări în timp real în Chat

Pe serverul comun, prima pagină Chat deschide un flux HTTPS de evenimente (SSE). După salvarea unui mesaj direct sau de grup, Redis semnalează schimbarea expeditorului și participanților. Fluxul transmite doar instrucțiunea de actualizare. Browserul solicită din nou mesajele prin ruta autentificată, care verifică accesul. Ciorna și comenzile de apel rămân pe pagină.

Instalează împreună modificările din ecosystem și shared_id, apoi repornește kaskader-id. Gunicorn rulează cu doi lucrători a câte 12 fire și permite cel mult opt fluxuri simultane pe lucrător. Fluxurile se reconectează după aproximativ 25 de secunde. Dacă folosești un proxy, dezactivează tamponarea pentru /chat/events/. Verifică funcționarea din două sesiuni autentificate, trimițând mesaje directe și de grup. Un al treilea cont din afara grupului nu trebuie să primească actualizările sale.

Browserul reverifică lista la 15 secunde pentru a recupera eventuale semnale pierdute. La atingerea limitei de fluxuri sau în lipsa suportului SSE folosește actualizarea la trei secunde. Instalările locale păstrează acest interval și nu necesită Redis. Mesageria în timp real necesită pagina deschisă. Nu include notificări pe telefon cu aplicația închisă.

## Etapa 27 — apeluri audio și video în Chat

În Chat, introdu numele destinatarului și deschide „Apel direct”. În timpul apelului, folosește butoanele pentru a opri sau reporni transmiterea sunetului și a imaginii. Acestea comută pistele WebRTC. Pentru eliberarea dispozitivelor, închide apelul. Butonul camerei apare numai la apelurile video.

Pe serverul comun, procesele Gunicorn folosesc aceeași instanță Redis pentru semnalizare. Fiecare apel rezervă ambii participanți printr-o tranzacție Redis. Invitația expiră după 60 de secunde, iar după acceptare starea expiră după 30 de minute. Citirea stării nu prelungește durata. Protejează accesul la Redis deoarece descrierile SDP pot conține adrese de rețea. Verifică politica de persistență Redis, inclusiv copiile sale. Fluxurile audio și video circulă direct între participanți.

Actualizează împreună directoarele ecosystem și shared_id și repornește serviciul după încheierea apelurilor active. Instalările locale păstrează semnalizarea în memoria procesului. Testele automate folosesc dispozitive media simulate în Chromium și testează separat semnalizarea prin Redis. Nu este configurat un releu TURN. Rețelele restrictive pot împiedica stabilirea apelului.

## Etapa 28 — Kaskader Mail, dosarul Primite extern

Funcția opțională importă INBOX dintr-o căsuță dedicată pentru un singur cont Kaskader ID activ cu rol staff. Destinatarul este configurat de administrator. Antetele From și To nu stabilesc drepturi de acces. Mesajele sunt disponibile în Mail → Primite extern. Poșta internă și expedierea SMTP cu confirmare și destinatari aprobați rămân separate.

1. Fă o copie de siguranță, actualizează aplicația și aplică migrarea 0010 conform etapei 22. Repornește serviciul web.
2. Pe o gazdă autorizată pentru acces la furnizor, creează /etc/kaskader/imap.env, deținut de root cu permisiuni 0600. Definește KASKADER_IMAP_HOST (nume DNS), KASKADER_IMAP_USER, KASKADER_IMAP_PASSWORD (parolă de aplicație) și KASKADER_IMAP_OWNER_ID (ID numeric al contului staff). Verifică asocierea căsuței cu persoana autorizată înainte de activare. Nu introduce aceste date în Git.
3. Instalează unitățile din proiect. Testează prima dată cu o căsuță dedicată testelor. Activarea conectează serviciul de import la furnizor prin IMAP cu TLS pe portul 993. Acesta rulează separat de serverul web restricționat la rețeaua locală.

```sh
sudo install -m 644 shared_id/kaskader-mail.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start kaskader-mail.service
sudo journalctl -u kaskader-mail.service -n 20
sudo systemctl enable --now kaskader-mail.timer
```

Fiecare rulare importă cel mult 50 de mesaje în ordine crescătoare după UID, fără să le marcheze citite sau să le șteargă la furnizor. Următoarea rulare are loc după aproximativ cinci minute. Dacă furnizorul schimbă UIDVALIDITY, mesajele pot fi importate din nou. Schimbarea contului destinatar reia importul pentru noul proprietar. Copiile anterioare rămân în PostgreSQL și în arhivele de siguranță. Stabilește o politică de retenție și monitorizează spațiul.

Se afișează până la 16.000 de caractere de text simplu. Pentru mesaje mai mari de 512 KiB sau fără text simplu, consultă originalul la furnizor. Atașamentele și conținutul HTML nu sunt afișate. Furnizorii care acceptă exclusiv OAuth nu sunt compatibili. Pentru oprire rulează `sudo systemctl disable --now kaskader-mail.timer` și oprește serviciul dacă rulează deja.

## Etapa 29 — recuperarea fișierelor Drive în timpul întreruperilor S3

Pentru fișiere noi, alege **S3 și copie criptată pe serverul Kaskader**. Opțiunea apare când S3 este configurat. Dacă încărcarea în S3 eșuează, operația nu se transformă automat într-o încărcare locală. Pentru un fișier deja în S3, apasă **Păstrează o copie criptată pe server** cât timp obiectul este disponibil. Serverul verifică autenticitatea, identificatorul obiectului și dimensiunea înainte de salvare.

În timpul unei întreruperi, folosește **Descarcă din copia criptată**. Această acțiune nu contactează S3. Necesită acces la serverul Kaskader, la baza de date și la cheia Fernet originală. Descărcarea standard continuă să folosească S3. Numai proprietarul are acces la copie. Eliminarea copiei locale lasă obiectul S3 intact. Ștergerea întregului fișier elimină și copia din baza activă după confirmarea operației S3.

Cota logică se aplică o singură dată pentru un fișier. Copiile ocupă spațiu suplimentar în baza de date și în arhive. Retenția arhivelor se gestionează separat. Stocarea folosește câmpul binar existent și nu necesită migrare. Nu există sincronizare automată sau restaurare automată către S3.

Profilul systemd privat din etapa 22 blochează conexiunile externe. Pentru operațiile S3 este necesar un mediu autorizat cu acces la serviciul AWS. Testele folosesc un client simulat, inclusiv pentru întreruperi, răspunsuri corupte și izolare între conturi.

## Etapa 30 — playerul Kaskader Shorts

În Colecția mea sau Comunitate, apasă **Deschide în player** sub un clip WebM. Folosește Anterior și Următorul, glisează vertical pe imagine sau apasă săgețile sus și jos când comenzile video native nu au focalizarea. Închide playerul cu Escape sau Închide. Redarea se oprește la ascunderea paginii.

Opțiunea **Continuă automat pe această pagină** este dezactivată inițial. Când o bifezi, playerul trece la următorul clip încărcat din pagina curentă, în ordinea rezultatelor. Nu deschide linkuri externe și se oprește la finalul listei. Dacă browserul blochează redarea automată, pornește clipul din comenzile native. Redarea direct în listă rămâne disponibilă și fără JavaScript.

Serverul verifică accesul la fiecare cerere video și acceptă un singur interval de octeți, inclusiv ultimii octeți ai fișierului. Testele Django acoperă accesul privat și intervalele invalide. În CI, qa/shorts.py redă două clipuri WebM sintetice într-o fereastră Chromium de 390 × 844 pixeli.

## Etapa 31 — dialoguri Kaskader AI

Configurează `KASKADER_OLLAMA_MODEL` cu numele unui model instalat local pe server. Verifică dacă Ollama acceptă cereri la `http://127.0.0.1:11434/api/chat` și dacă modelul rulează local. Păstrează serviciul inaccesibil din exterior. În profilul systemd, după actualizarea configurației și a directorului ecosystem, repornește kaskader-id. În lipsa configurării, biblioteca și rezumatul local rămân disponibile.

În AI alege **Începe un dialog cu Kaskader AI**. Confirmă trimiterea la fiecare întrebare. Se transmite dialogul afișat împreună cu întrebarea curentă. Biblioteca, Drive și celelalte aplicații nu sunt incluse în context. Un dialog acceptă patru întrebări de maximum 2.000 de caractere fiecare. Selectează **Dialog nou** pentru a începe fără context.

Formularul conține istoricul semnat pentru sesiunea și modelul curent. Semnătura expiră după 15 minute de la ultimul răspuns. Istoricul este lizibil în pagină, iar expirarea nu șterge textul deja afișat. Folosește HTTPS și evită informațiile sensibile. Verifică separat setările de jurnalizare Ollama. Kaskader adaugă în bibliotecă numai răspunsul ales prin **Salvează răspunsul în bibliotecă**. Salvarea te întoarce la bibliotecă.

Testele din ecosystem/test_dialog.py folosesc răspunsuri simulate. Înainte de activare pentru utilizatori, verifică timpul de răspuns și calitatea rezultatelor cu modelul ales. Adaptorul limitează generarea la 300 de tokenuri și așteaptă cel mult 20 de secunde pentru fiecare operație de rețea.

## Etapa 32 — Instalări și actualizări în Market

În Market, deschide **Instalări și actualizări** la `/market/install/`. Aici găsești pachetele de test disponibile pentru Browser și, în catalogul local actualizat, pentru Suite. Lansatoarele separate rămân pe paginile aplicațiilor. Profilul de server comun ascunde suitele locale pentru a evita confundarea bazelor de date.

1. Autentifică-te în GitHub și descarcă ZIP-ul pentru platforma dorită. Verifică arhiva originală înainte de extragere. Selectează fișierul în cardul pachetului. Dacă dimensiunea sau SHA-256 diferă, oprește instalarea.
2. Browserul citește fișierul local în memorie. Pe dispozitive cu memorie redusă sau fără Web Crypto, compară manual SHA-256 cu valoarea afișată. Pe Windows poți folosi `Get-FileHash -Algorithm SHA256 .\pachet.zip`. Verificarea identifică arhiva catalogată, fără a înlocui semnarea executabilului.
3. Extrage și instalează manual conform etapei 17. Închide serverul Windows înainte de actualizare. Pachetele Android de depanare pot avea semnături diferite. Dezinstalarea șterge datele locale. Nu folosi date importante pentru teste.
4. După verificarea reușită în browser, poți marca instalarea manual. Marcajul reține numai amprenta arhivei în localStorage, pentru platforma și tipul de pachet selectate. Este comun utilizatorilor aceluiași profil și aceleiași origini. O schimbare de port, inclusiv la repornirea suitei Android, poate face marcajul inaccesibil.

Market semnalează o diferență când catalogul curent conține altă amprentă. Nu detectează versiunea din sistemul de operare și nu instalează automat actualizări. Catalogul este inclus în cod. Pachetele deja compilate nu primesc automat linkurile adăugate ulterior. Datele de expirare se verifică la afișare, iar ștergerea anticipată a unei arhive în GitHub nu este detectată automat.

Pentru testarea izolată rulează `python -m qa.market` cu dependențele ecosistemului, Playwright și Chromium instalate. Variabila opțională CHROMIUM_PATH selectează executabilul. Testul folosește o arhivă în memorie și o bază temporară.
