# צמתים חכמים

מערכת לניטור צמתים בזמן אמת. היא מציגה את הסטטוס ואת עומס התנועה בכל צומת, מתריעה כשהעומס עולה לגבוה או כשצומת מתנתק, ושומרת יומן של כל האירועים.

![המסך הראשי: באנר אדום על עומס גבוה, רשימת הצמתים וההתראות הפעילות](docs/images/dashboard.png)

**תוכן:** [איך זה עובד](#איך-זה-עובד) | [צילומי מסך](#צילומי-מסך) | [טכנולוגיות](#טכנולוגיות) | [ארכיטקטורה](#ארכיטקטורה) | [התקנה והרצה](#התקנה-והרצה) | [API](#api) | [מגבלות](#מגבלות)

## איך זה עובד

1. **דיווח:** כל צומת מדווח על עומס נמוך, בינוני או גבוה. בגרסה הזו הדיווחים מגיעים מסימולטור, מהמסך או מה-API, ולא מחיישנים אמיתיים.
2. **התראה:** כשהעומס עולה לגבוה, קופץ באנר אדום ונפתחת התראה. גם צומת שמתנתק מקבל התראה ברשימה.
3. **טיפול:** המפעיל מאשר את ההתראה. היא נשארת ברשימה עד שגם הבעיה עצמה מסתיימת.
4. **תיעוד:** כל שינוי עומס, ניתוק וחיבור נשמר ביומן, ואפשר לסנן אותו לפי צומת, תאריך ושעה.

כל המסכים הפתוחים מתעדכנים מיד, בלי לרענן את הדף.

## צילומי מסך

### יומן האירועים

![יומן האירועים עם סינון לפי צומת, תאריך וטווח שעות](docs/images/event-log.png)

### בטלפון

<img src="docs/images/mobile.png" width="300" alt="המסך בטלפון, עם באנר התראה בראש הדף">

## טכנולוגיות

<div dir="rtl">

| טכנולוגיה | תפקיד במערכת | למה נבחרה |
|---|---|---|
| Python 3.13 | שפת השרת והסימולטור | |
| FastAPI | ה-API והגשת המסך | תיעוד אינטראקטיבי של ה-API נוצר אוטומטית |
| Pydantic | בדיקת הקלט ומבנה התשובות | קלט לא חוקי נדחה לפני שהוא מגיע ללוגיקה |
| SQLite | שמירת הצמתים, ההתראות והיומן | קובץ אחד, בלי שרת נפרד |
| Server-Sent Events | עדכון המסכים בזמן אמת | העדכונים זורמים רק מהשרת לדפדפן, ולכן אין צורך ב-WebSocket |
| HTML, CSS ו-JavaScript | המסך | בלי ספריות ובלי שלב בנייה |
| pytest | בדיקות אוטומטיות | |

</div>

הגישה ל-SQLite היא ב-SQL ישיר דרך הספרייה הסטנדרטית של Python, בלי ORM.

## ארכיטקטורה

המערכת היא מונוליט מודולרי: תהליך אחד ומסד נתונים אחד, עם שלושה מודולים נפרדים שלא מייבאים זה את זה.

```mermaid
flowchart TB
    Page["Web page<br/>HTML + JavaScript"]
    Simulator["Traffic simulator<br/>separate process"]

    subgraph Server["FastAPI server"]
        API["HTTP API<br/>validation with Pydantic"]
        SSE["Change stream<br/>GET /events"]
        Intersections["intersections<br/>status and traffic level"]
        Bus(["Event bus"])
        Alerts["alerts<br/>open and acknowledge"]
        Log["event_log<br/>history"]
    end

    DB[("SQLite")]

    Page -->|"read and update"| API
    Simulator -->|"traffic reports"| API
    API --> Intersections
    API --> Alerts
    API --> Log
    Intersections -->|"domain events"| Bus
    Bus --> Alerts
    Bus --> Log
    Intersections --> DB
    Alerts --> DB
    Log --> DB
    SSE -.->|"something changed"| Page
```

### מה קורה כשהעומס עולה לגבוה

```mermaid
sequenceDiagram
    participant S as Simulator
    participant I as intersections
    participant A as alerts
    participant L as event_log
    participant D as SQLite
    participant P as Web page

    S->>I: PATCH traffic = HIGH
    rect rgba(11, 78, 162, 0.12)
        Note over I,D: One transaction
        I->>D: Save traffic level
        I->>L: TrafficChanged
        L->>D: Save log entry
        I->>A: TrafficBecameHigh
        A->>D: Open alert
    end
    I-->>P: Something changed (SSE)
    P->>I: Reload data from the API
    Note over P: Red banner appears
```

- **הכול או כלום:** העומס, ההתראה והיומן נשמרים בטרנזקציה אחת. אם אחד מהם נכשל, כולם מתבטלים.
- **ההודעה למסך נשלחת רק אחרי השמירה, ובלי נתונים.** המסך טוען את המצב מה-API, ולכן הודעה שאבדה לא יוצרת מידע שגוי. לגיבוי, המסך מתרענן גם כל 30 שניות.

### Ports & Adapters

כל מודול בנוי מאותן שכבות. כללי הדומיין כתובים בפייתון טהור, ולא תלויים ב-FastAPI או ב-SQLite.

```mermaid
flowchart LR
    Web["API adapter<br/>FastAPI, Pydantic"] --> App["Application<br/>use cases"]
    App --> Domain["Domain<br/>business rules"]
    App --> Port["Port<br/>repository interface"]
    Storage["SQLite adapter"] -.->|implements| Port
```

### מבנה התיקיות

```text
src/smart_junctions/
├── main.py          # create the FastAPI app
├── bootstrap.py     # connect ports to adapters
├── intersections/   # junctions, status, traffic level
│   ├── domain/      # business rules, plain Python
│   ├── application/ # use cases and ports
│   └── adapters/    # FastAPI, Pydantic, SQLite, demo data
├── alerts/          # same structure
├── event_log/       # history of intersection events, same structure
├── shared/          # events, transactions, common ports
├── simulator/       # simulated sensors, a separate process
└── web/             # the Hebrew page
```

## התקנה והרצה

נדרש Python 3.13 ומעלה. ב-PowerShell, מתיקיית הפרויקט:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn smart_junctions.main:app --reload --port 8001 --timeout-graceful-shutdown 1
```

האפשרות האחרונה בפקודת השרת מגבילה את זמן העצירה לשנייה אחת. היא נחוצה כי כל מסך פתוח מחזיק חיבור קבוע לשרת. בלעדיה, עצירה וטעינה מחדש ממתינות עד שהמסכים ייסגרו.

- המסך: http://127.0.0.1:8001
- תיעוד ה-API: http://127.0.0.1:8001/docs

בהפעלה הראשונה נוצר הקובץ `smart_junctions.db` בתיקייה שממנה הופעל השרת, עם חמישה צמתים לדוגמה. כדי להתחיל מחדש, עצרו את השרת ומחקו את הקובץ. כל הנתונים יימחקו.

## סימולטור תנועה

הסימולטור מדווח עומסים לשרת דרך ה-API, כמו חיישנים. כשהשרת רץ, פתחו טרמינל נוסף:

```powershell
.\.venv\Scripts\python -m smart_junctions.simulator
```

| אפשרות | ברירת מחדל | משמעות |
|---|---|---|
| `--url` | `http://127.0.0.1:8001` | כתובת השרת |
| `--interval` | `5` | שניות בין סבבי דיווח |
| `--seed` | אקראי | מספר שמפיק שוב את אותו רצף אקראי |

העומס משתנה לכל היותר בדרגה אחת בכל סבב. צמתים מנותקים לא מדווחים, והסימולטור לא משנה סטטוס. עוצרים עם `Ctrl+C`.

## בדיקות

```powershell
.\.venv\Scripts\python -m pytest
```

הבדיקות מכסות את הדומיין, את SQLite ואת ה-API. ההתנהגות של `app.js` בדפדפן לא מכוסה.

## API

| פעולה | נתיב | גוף הבקשה |
|---|---|---|
| רשימת צמתים | `GET /intersections` | |
| עדכון סטטוס | `PATCH /intersections/{id}/status` | `{"status": "OFFLINE"}` |
| עדכון עומס | `PATCH /intersections/{id}/traffic` | `{"traffic_level": "HIGH"}` |
| התראות פעילות | `GET /alerts/active` | |
| אישור התראה | `POST /alerts/{id}/acknowledge` | |
| יומן אירועים | `GET /log?intersection_id=1&start=...&end=...&limit=50` | |
| הודעות על שינויים (SSE) | `GET /events` | |
| בדיקת תקינות | `GET /health` | |

שגיאות: 404 כשהצומת או ההתראה לא קיימים, 409 בעדכון עומס לצומת מנותק, 422 כשהקלט לא חוקי, ו-503 כשה-DB נעול (אפשר לנסות שוב).

## כללי ההתראות

יש שני סוגי התראות: `HIGH_TRAFFIC` (עומס גבוה) ו-`OFFLINE` (צומת מנותק).

- התראה נוצרת רק במעבר ל-HIGH או בניתוק, ולא בכל דיווח חוזר.
- לכל צומת יש לכל היותר התראה אחת מכל סוג שממתינה לאישור.
- התראה נשארת ברשימת הפעילות עד שהיא אושרה וגם הבעיה הסתיימה (העומס ירד, או שהצומת חובר מחדש).
- אחרי אישור, התראה חדשה תיווצר רק אם העומס יורד ועולה שוב ל-HIGH, או אם הצומת מתחבר ומתנתק שוב.
- אישור חוזר מצליח ושומר את זמן האישור הראשון.
- צומת מנותק שומר את העומס האחרון הידוע ולא מקבל עדכוני עומס. אם העומס היה HIGH לפני הניתוק, דיווח HIGH אחרי החיבור לא ייצור התראה חדשה.

## מה נרשם ביומן

היומן שומר כל שינוי עומס, ניתוק וחיבור. דיווח שלא שינה דבר לא נרשם. ב-API, הזמנים `start` (כולל) ו-`end` (לא כולל) חייבים לכלול אזור זמן, למשל `2026-01-31T13:00:00Z`.

## מגבלות

- אין משתמשים או הרשאות. המערכת מיועדת להרצה מקומית בלבד.
- אין חיבור לחיישנים. העומס והסטטוס מתעדכנים דרך המסך, ה-API או הסימולטור.
- יומן האירועים לא נמחק אוטומטית, ולכן ה-DB גדל עם הזמן.
- צומת שהפסיק לדווח לא מסומן אוטומטית כמנותק.
- עדכון המסך בזמן אמת עובד עם תהליך שרת אחד בלבד. כמה תהליכים ידרשו רכיב משותף, כמו Redis.
- דפדפנים מגבילים את מספר החיבורים הפתוחים לשרת (בדרך כלל 6), ולכן הרבה לשוניות פתוחות יחד עלולות להיתקע.
