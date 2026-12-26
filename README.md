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
.\.venv\Scripts\python -m uvicorn smart_junctions.main:app --reload --port 8001
```

- המסך: http://127.0.0.1:8001
- תיעוד ה-API: http://127.0.0.1:8001/docs

בהפעלה הראשונה נוצר הקובץ `smart_junctions.db` בתיקייה שממנה הופעל השרת, עם חמישה צמתים לדוגמה. כדי להתחיל מחדש, עצרו את השרת ומחקו את הקובץ. כל הנתונים יימחקו.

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
| בדיקת תקינות | `GET /health` | |

שגיאות: 404 כשהצומת או ההתראה לא קיימים, 409 בעדכון עומס לצומת מנותק, ו-422 כשהקלט לא חוקי.

## כללי ההתראות

- התראה נוצרת רק במעבר ל-HIGH, ולא בכל דיווח HIGH חוזר.
- לכל צומת יש לכל היותר התראה פעילה אחת.
- התראה נשארת פעילה עד לאישור, גם אם העומס ירד.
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
└── web/             # the Hebrew page
```

המודולים `intersections` ו-`alerts` לא מייבאים זה את זה. כשצומת עובר ל-HIGH מתפרסם האירוע `TrafficBecameHigh`, ו-`alerts` פותח התראה באותה טרנזקציה. אם יצירת ההתראה נכשלת, גם עדכון העומס מתבטל.

## מגבלות

- אין משתמשים או הרשאות. המערכת מיועדת להרצה מקומית בלבד.
- אין חיבור לחיישנים. העומס והסטטוס מתעדכנים דרך המסך או ה-API.
- צומת שהפסיק לדווח לא מסומן אוטומטית כמנותק.
- המסך מתרענן כל 3 שניות, ולכן התראה יכולה להופיע באיחור קל.
