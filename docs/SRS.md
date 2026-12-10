# Software Requirements Specification – OJT Manager (Option C)

## 1. Purpose
Centralised portal for tracking student OJT hours, daily logs, weekly PDF reports and advisor evaluation.

## 2. Roles
| Role | Capabilities |
|---|---|
| Student Trainee | Register, clock in/out, submit daily task log, edit rejected logs, upload weekly PDF, see live completion % |
| Faculty Advisor / Industry Mentor | Review/approve/reject logs, grade submissions, filter students by risk via AJAX |

## 3. Functional requirements
- FR1 Multi-role authentication with RBAC middleware (redirect anonymous, 403 wrong role).
- FR2 Clock-in/clock-out with one log per day; hours computed by ORM aggregation.
- FR3 Advisor approval workflow; only approved hours count toward completion.
- FR4 Secure upload: extension + MIME + `%PDF-` magic bytes + 5 MB cap; random on-disk filename; authorised download.
- FR5 Risk status (on track / behind / at risk / completed) and AJAX filter.
- FR6 Dashboards with Chart.js fed by JSON endpoints.

## 4. Non-functional requirements
Responsive 375 / 768 / 1200 px (Bootstrap 5); PBKDF2 hashing; CSRF on every POST; output escaping; secrets only in `.env`;
3NF schema; no raw SQL.

## 5. Out of scope
E-mail notifications, multi-company supervisors, real-time push (possible extra-credit extension).
