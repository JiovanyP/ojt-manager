# JSON API

All endpoints require a session cookie. Every non-GET request needs header `X-CSRFToken`.
Errors: `{"ok": false, "error": "...", "fields": {"name": ["msg"]}}`. Anonymous → 401, wrong role → 403.

## Student (`/api/student/…`)
| Method | Path | Body | Purpose |
|---|---|---|---|
| GET | `/summary/` | – | Hours, progress %, risk, today's log, recent logs, 14-day chart data |
| POST | `/clock-in/` | – | Start today's log (409 if one exists) |
| POST | `/clock-out/` | `{"tasks": "10–2000 chars"}` | Finish today's log → status `pending` |
| POST | `/logs/<id>/resubmit/` | `{"tasks": "..."}` | Fix a *rejected* log |
| GET/POST | `/reports/` | multipart: `week_number`, `title`, `file` (PDF ≤ 5 MB) | List / upload weekly report |

## Advisor (`/api/advisor/…`)
| Method | Path | Body / query | Purpose |
|---|---|---|---|
| GET | `/students/?q=&risk=` | `risk` = on_track, behind, at_risk, completed | Filterable student table + chart data |
| GET | `/logs/` | – | Pending logs of *your* students |
| POST | `/logs/<id>/review/` | `{"action": "approve\|reject", "comment": "..."}` | Review log (comment required on reject) |
| GET | `/reports/` | – | Submissions of your students |
| POST | `/reports/<id>/grade/` | `{"grade": 0-100, "feedback": "..."}` | Grade a report |

## Other
`GET /files/<id>/` – authorised PDF download (owner student or their advisor only).

## Risk rule
`expected = required_hours × elapsed_days / total_days`; `ratio = approved / expected`;
≥ 0.9 **on_track**, ≥ 0.6 **behind**, otherwise **at_risk**; `approved ≥ required` → **completed**.
