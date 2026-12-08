# Egyetemi Kulcs- és Teremnyilvántartó Rendszer

A Pannon Egyetem Műszaki Informatikai Karának Projekt Labor tantárgya keretében készült webalkalmazás. Célja a papíralapú kulcsnyilvántartás és a teremfoglalások digitalizálása, a kulcsmozgások visszakövethetősége és az egyetemi termek hatékonyabb kihasználása.

## Főbb funkciók

- **Teremfoglalás:** egyszeri és heti ismétlődő foglalások 45 perces blokkokban, ütközésvizsgálat, kapacitás és felszereltség szerinti keresés.
- **Kulcskezelés:** portai kiadás és visszavétel, PIN-ellenőrzés, mobil QR-kódos digitális aláírás, kulcsállapotok és késések követése.
- **Mesterkulcsok:** jogosult felhasználók és nyitható termek hozzárendelése, kiadáskori jogosultság-ellenőrzés.
- **Terem- és eszközkezelés:** teremtípusok, férőhelyek, eszközök és darabszámok nyilvántartása.
- **Karbantartás:** karbantartási időablakok rögzítése, ütköző foglalások kezelése.
- **Hibajegyek:** műszaki problémák bejelentése és állapotuk követése.
- **Felhasználókezelés:** több szerepkör hozzárendelése, bejelentkezéskori szerepkör-választás, fiókdeaktiválás.
- **Automatikus határidő-figyelés:** no-show foglalások, lejárt kulcsok és foglalási állapotok ellenőrzése.
- **Riportok és auditnapló:** kulcsforgalom, teremkihasználtság, lejárt kulcsok, műveletek és adatváltozások visszakeresése.
- **Health API:** a backend és az adatbázis elérhetőségének ellenőrzése.

## Felhasználói szerepkörök

- **Instructor (oktató):** termek keresése, saját foglalások létrehozása és kezelése.
- **Receptionist (portás):** portai foglalási nézet, kulcskiadás és -visszavétel, hibajegyek kezelése.
- **Admin (adminisztrátor):** felhasználók, termek, eszközök, foglalások, kulcsok, mesterkulcs-jogosultságok és karbantartások kezelése.
- **Director (igazgató):** vezetői kimutatások, kulcsállomány és auditnapló megtekintése.

A jogosultságokat a backend is ellenőrzi; a felület szerepkörfüggő megjelenítése önmagában nem hozzáférés-védelem.

## Technológiai stack és architektúra

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Nginx.
- **Backend:** Python 3.11, Flask / APIFlask, Marshmallow, Authlib (RS256 JWT).
- **Adatbázis:** MySQL 8.0, SQLAlchemy, PyMySQL, Flask-Migrate / Alembic.
- **Futtatás:** Docker, Docker Compose.
- **Minőségbiztosítás:** Ruff, Pytest, GitHub Actions.

A három réteg külön szolgáltatásként fut. Az Nginx a statikus felületet szolgálja ki és a `/api/` kéréseket a backendnek továbbítja. Az üzleti logika és az adatbázis-elérés a backendben található. A Compose alapértelmezett hálózata biztosítja a konténerek közötti kommunikációt.

![Konténerizált háromrétegű architektúra](docs/architektura.svg)

### Adatmodell

A relációs adatmodell 15 alkalmazási táblából áll. A több-a-többhöz kapcsolatokat a `user_roles`, `room_tools`, `master_key_permissions` és `master_key_rooms` táblák valósítják meg. A karbantartási időablakok a `reservations` táblában jelennek meg, a kulcsmozgások a `key_logs`, az aláírások a `signatures`, az auditbejegyzések az `audit_logs` táblába kerülnek.

![Relációs adatbázis ER diagram](docs/er_diagram.svg)

## Projektfelépítés

```text
Keys/
├── .github/workflows/ci.yml
├── backend/KulcskezeloApp/
│   ├── app/
│   │   ├── blueprints/     # REST API modulok
│   │   ├── models/         # SQLAlchemy adatmodellek
│   │   ├── __init__.py     # application factory
│   │   ├── extensions.py  # adatbázis és hitelesítés
│   │   └── scheduler.py   # határidő-figyelés
│   ├── migrations/        # Alembic migrációk
│   ├── config.py
│   ├── docker-entrypoint.sh
│   ├── run.py
│   └── seed_data.py
├── frontend/              # HTML, CSS, JS és Nginx konfiguráció
├── tests/                 # automatizált tesztek
├── docs/                  # architektúra- és ER-diagram
├── compose.yml
├── Dockerfile
├── pyproject.toml
├── requirements.txt
└── README.md
```

A backend üzleti moduljai: `auth`, `classrooms`, `issues`, `keys`, `maintenance`, `reports`, `reservations`, `tools`, `users`. A modulok végpontokat, validációs sémákat és üzleti logikát tartalmaznak.

## Telepítés és indítás

### Előfeltételek

Git, Docker és Docker Compose v2 (például Docker Desktop).

```bash
git clone https://github.com/SteigerwaldEszter/Keys.git
cd Keys
docker compose up --build
```

A MySQL healthcheck sikeres lefutása után elindul a backend. Az indítószkript szükség esetén RSA-kulcsot generál, lefuttatja az adatbázis-migrációkat (`flask db upgrade`), ellenőrzi és feltölti a kezdeti adatokat (`seed_data.py`), majd elindítja a Flask szervert. A frontend az Nginx szolgáltatáson keresztül érhető el.

Háttérben történő futtatás:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

### Elérhetőségek

- Frontend: <http://localhost:8080/>
- Swagger / OpenAPI: <http://localhost:5000/swagger>
- REST API (közvetlenül): <http://localhost:5000/api/>
- Health API: <http://localhost:5000/api/health>
- Health API a reverse proxyn keresztül: <http://localhost:8080/api/health>
- MySQL: `localhost:3306`, adatbázis: `kulcskezelo`.

A Compose-konfiguráció a frontend 80-as konténerportját a gazdagép 8080-as portjára képezi le. A backend 5000-es és a MySQL 3306-os portja szintén publikálva van a fejlesztői környezetben.

### Kezdeti adatok

A `backend/KulcskezeloApp/seed_data.py` létrehozza a hiányzó szerepköröket, teremtípusokat, eszközöket, termeket, terem-eszköz kapcsolatokat, kulcsokat és tesztfelhasználókat. Ismételt futtatáskor ellenőrzi a meglévő rekordokat. A kezdeti adminisztrátori fiók e-mail-címe és jelszava a `compose.yml` `INITIAL_ADMIN_EMAIL` és `INITIAL_ADMIN_PASSWORD` változóival állítható be; a többi demófiók a seed szkriptben található. Ezek fejlesztői adatok, éles használatra nem alkalmasak.

Szükség esetén a seed újból futtatható:

```bash
docker compose exec backend python seed_data.py
```

### Adatmegőrzés és leállítás

A `db_data` névvel ellátott Docker-kötet tárolja az adatbázist, a `jwt_keys` pedig az RSA-kulcsot. Ezek normál leállítás és újraindítás után megmaradnak.

```bash
docker compose down
```

**Figyelem:** a `docker compose down -v` törli a Compose névvel ellátott köteteit, így a tárolt adatbázis és a JWT-kulcs is elveszhet. Csak szándékos, mentést követő teljes visszaállításkor használandó.

### Adatbázis-migrációk

A migrációk indításkor automatikusan lefutnak. A jelenlegi és a legfrissebb migráció ellenőrzése:

```bash
docker compose exec backend flask db current
docker compose exec backend flask db heads
```

Kézi migrációfrissítés, ha szükséges:

```bash
docker compose exec backend flask db upgrade
```

## Health API

A `GET /api/health` végpont SQL `SELECT 1` lekérdezéssel ellenőrzi az adatbázis-kapcsolatot. Nem azonos a Compose MySQL healthcheckjével, amely a konténer indulási készültségét ellenőrzi.

```bash
curl http://localhost:5000/api/health
```

Sikeres válasz (`200 OK`):

```json
{"status": "ok", "database": "up"}
```

Sikertelen adatbázis-kapcsolat (`503 Service Unavailable`):

```json
{"status": "error", "database": "down"}
```

## Biztonság és auditnaplózás

A JWT-hitelesítés RS256 aláírást használ; a jelszavak és portási PIN-kódok hash formájában tárolódnak. A backend a bejelentkezett felhasználó aktív állapotát és jogosultságait is ellenőrzi. Az auditnapló adatbázis-változásokat és üzleti eseményeket rögzít, többek között a bejelentkezést, hozzáférés-megtagadást és kulcsmozgásokat. Az auditrekord az eseményt, időpontot, érintett entitást, felhasználót (ha ismert) és a rendelkezésre álló régi/új értékeket tartalmazza.

Éles telepítés előtt a fejlesztői jelszavakat és titkokat cserélni kell, HTTPS-t és megfelelő hálózati hozzáférés-védelmet kell kialakítani, valamint a fejlesztői Flask szervert éles futtatásra alkalmas WSGI szerverrel kell helyettesíteni. A MySQL és a backend közvetlen portpublikálása éles környezetben korlátozandó.

## Tesztelés és kódminőség

A tesztek futtatása a repozitórium gyökeréből, Python 3.11 környezetben történik. A Docker Compose nem szükséges a mockolt egységtesztekhez; az élő adatbázist igénylő integrációs ellenőrzésekhez működő környezet kell.

```bash
python -m pip install -r requirements.txt
python -m pytest tests --collect-only -q
python -m pytest tests -q
```

Részletes tesztkimenet:

```bash
python -m pytest tests -v
```

Kódellenőrzés és formázás ellenőrzése:

```bash
python -m ruff check .
python -m ruff format --check .
```

A `.github/workflows/ci.yml` a `main` ágra történő push és az oda irányuló pull request esetén Python 3.11 környezetben futtatja a Ruff 0.16.9 ellenőrzéseit és a Pytest 7.4.3 egységtesztjeit. Az eredmények a [GitHub Actions](https://github.com/SteigerwaldEszter/Keys/actions) felületén követhetők.

## Fejlesztői csapat

- **Balla Zsófia:** backend, adatbázis, hitelesítés és háttérfolyamatok.
- **Steigerwald Eszter:** backend, auditnaplózás, adatmodell, Docker és dokumentáció.
- **Szőke Tamás:** frontend, felhasználói felületek és UX.

Pannon Egyetem – Műszaki Informatikai Kar, Projekt Labor, 2026/27/1. félév.
