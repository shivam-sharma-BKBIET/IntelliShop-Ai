# IntelliShop AI — Start Scripts (Windows PowerShell)

## ⚠️ PowerShell does NOT support `&&` — use separate commands

---

## Start Backend (Terminal 1)

```powershell
cd "C:\Users\shiva\OneDrive\Desktop\Shoping\backend"
uvicorn app.main:app --reload --port 8000
```

→ API running at: http://localhost:8000
→ Swagger docs:   http://localhost:8000/docs

---

## Start Frontend (Terminal 2)

```powershell
cd "C:\Users\shiva\OneDrive\Desktop\Shoping\frontend"
node node_modules\next\dist\bin\next dev
```

→ App running at: http://localhost:3000

---

## Run Tests

```powershell
cd "C:\Users\shiva\OneDrive\Desktop\Shoping\backend"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"
python -m pytest tests/ -v
```

---

## Common PowerShell mistakes to avoid

| ❌ Wrong (bash syntax) | ✅ Correct (PowerShell) |
|----------------------|----------------------|
| `npm install && npm run dev` | Run as two separate commands |
| `cd frontend && node ...` | `cd frontend` then `node ...` |

---

## Quick check — is everything running?

```powershell
# Check backend
Invoke-WebRequest http://localhost:8000/health -UseBasicParsing | Select-Object -ExpandProperty Content

# Check frontend
Invoke-WebRequest http://localhost:3000 -UseBasicParsing | Select-Object -ExpandProperty StatusCode
```
