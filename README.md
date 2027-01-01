# ConsumeSafe

ConsumeSafe is a web application. You type a product, and it tells you if it is on the boycott list.
If it is, the result is shown in red and the app suggests Tunisian products instead.

## Start the application

You need Python 3.11 or newer. In PowerShell, in this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.\.venv\Scripts\python wsgi.py
```

Then open http://127.0.0.1:8000. To stop it, press Ctrl+C.

## What you can do

| Try this | What happens |
| --- | --- |
| `coca` | In red: on the boycott list, with Tunisian alternatives |
| `كوكا كولا` | Same result, in Arabic |
| `carefour` | A typo: the app asks "Did you mean Carrefour?" |
| `boga` | In green: a Tunisian product, with a note about its maker |
| `6194019608273` | A barcode: 619 means the company registered in Tunisia |

Other programs can use `http://127.0.0.1:8000/api/check?q=coca`, which answers in JSON.

## The DevSecOps pipeline

GitHub Actions runs [devsecops.yml](.github/workflows/devsecops.yml) on each push to `main`, each pull request and every Monday.
The four jobs run at the same time. If one finds a problem, the run fails.

| Job | Tool | What it looks for |
| --- | --- | --- |
| Tests | Ruff, Pytest | Bugs and bad style |
| Secrets | Gitleaks | Passwords and keys in the code or the Git history |
| Code security | Semgrep | Dangerous code (OWASP Top 10) |
| Dependencies | pip-audit | Python packages with known vulnerabilities |

To stop a bad pull request from being merged, open the repository on GitHub, go to **Settings → Rules → Rulesets**,
and require these four checks on `main`.

## Security inside the application

| Risk | Protection |
| --- | --- |
| Script injection (XSS) | User text is escaped, and the browser is told to run no JavaScript at all |
| Site shown inside a fake page | `X-Frame-Options` and `frame-ancestors 'none'` |
| SQL injection | There is no database: the list is a read-only JSON file |
| Very long input | Searches are cut at 80 characters |
| Privacy | No account and no cookies |
| Stolen GitHub Action | Each action is pinned to one exact commit |

`python wsgi.py` uses Flask's development server, which is for a demo on your own computer, not for the internet.
It prints each address it receives in the terminal, including the search text.

## Where the data comes from

- **Boycott list:** the [BDS movement guide](https://bdsmovement.net/get-involved/what-to-boycott), read on 1 January 2027.
- **Tunisian products:** each one has its source in the app. If a company has a link with a foreign group, the app says so.

To add or change a product, edit [app/data/catalog.json](app/data/catalog.json) and run `pytest`.
The app refuses to start if two products share the same name or if an alternative does not exist.

## Files

| File | Role |
| --- | --- |
| `app/catalog.py` | Finds products in the list |
| `app/__init__.py` | The web pages and the security headers |
| `app/data/catalog.json` | The products |
| `app/templates`, `app/static` | How the pages look |
| `tests/test_app.py` | The automatic tests |
