# צמתים חכמים

מערכת MVP לניהול צמתים חכמים: סטטוס ועומס תנועה לכל צומת, והתראה כשהעומס עולה לגבוה.

- רשימת צמתים עם סטטוס (ONLINE / OFFLINE) ורמת עומס (LOW / MED / HIGH)
- הודעה קופצת כשצומת עובר לעומס HIGH
- רשימת התראות פעילות ואישור התראה (acknowledge)

הטכנולוגיות: Python, ‏FastAPI, ‏Pydantic, ‏SQLite ו-pytest. המסך כתוב ב-HTML ו-JavaScript בלי ספריות.

## התקנה והרצה

נדרש Python 3.13 ומעלה. ב-PowerShell, מתיקיית הפרויקט:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn smart_junctions.main:app --reload --port 8001 --timeout-graceful-shutdown 1
```

האפשרות `--timeout-graceful-shutdown 1` נחוצה כי כל מסך פתוח מחזיק חיבור קבוע לשרת. בלעדיה, עצירה וטעינה מחדש ממתינות עד שהמסכים ייסגרו.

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
| הודעות על שינויים (SSE) | `GET /events` | |
| בדיקת תקינות | `GET /health` | |

שגיאות: 404 כשהצומת או ההתראה לא קיימים, 409 בעדכון עומס לצומת מנותק, ו-422 כשהקלט לא חוקי.

## כללי ההתראות

- התראה נוצרת רק במעבר ל-HIGH, ולא בכל דיווח HIGH חוזר.
- לכל צומת יש לכל היותר התראה אחת שממתינה לאישור.
- התראה נשארת ברשימת הפעילות עד שהיא אושרה וגם העומס ירד מ-HIGH. התראה שאושרה בזמן שהעומס גבוה מסומנת כמאושרת ונשארת ברשימה.
- אחרי אישור, התראה חדשה תיווצר רק אם העומס יורד ועולה שוב ל-HIGH.
- אישור חוזר מצליח ושומר את זמן האישור הראשון.
- צומת מנותק שומר את העומס האחרון הידוע ולא מקבל עדכוני עומס. אם העומס היה HIGH לפני הניתוק, דיווח HIGH אחרי החיבור לא ייצור התראה חדשה.

## ארכיטקטורה

מונוליט מודולרי במבנה Ports & Adapters:

```text
src/smart_junctions/
├── main.py          # create the FastAPI app
├── bootstrap.py     # connect ports to adapters
├── intersections/   # junctions, status, traffic level
│   ├── domain/      # business rules, plain Python
│   ├── application/ # use cases and ports
│   └── adapters/    # FastAPI, Pydantic, SQLite, demo data
├── alerts/          # same structure
├── shared/          # events, transactions, common ports
├── simulator/       # simulated sensors, a separate process
└── web/             # the Hebrew page
```

המודולים `intersections` ו-`alerts` לא מייבאים זה את זה. כשצומת עובר ל-HIGH מתפרסם האירוע `TrafficBecameHigh`, ו-`alerts` פותח התראה באותה טרנזקציה. אם יצירת ההתראה נכשלת, גם עדכון העומס מתבטל. האירוע `TrafficLeftHigh` מודיע שהעומס ירד.

אחרי שמירת שינוי, השרת שולח למסכים הפתוחים הודעה ב-`/events`, והמסך טוען את הנתונים מה-API. ההודעה לא כוללת נתונים, ולכן הודעה שאבדה לא יוצרת מידע שגוי. לגיבוי, המסך מתרענן גם כל 30 שניות.

## מגבלות

- אין משתמשים או הרשאות. המערכת מיועדת להרצה מקומית בלבד.
- אין חיבור לחיישנים. העומס והסטטוס מתעדכנים דרך המסך, ה-API או הסימולטור.
- צומת שהפסיק לדווח לא מסומן אוטומטית כמנותק.
- עדכון המסך בזמן אמת עובד עם תהליך שרת אחד בלבד. כמה תהליכים ידרשו רכיב משותף, כמו Redis.
- דפדפנים מגבילים את מספר החיבורים הפתוחים לשרת (בדרך כלל 6), ולכן הרבה לשוניות פתוחות יחד עלולות להיתקע.
