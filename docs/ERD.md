# Entity-Relationship Diagram (3NF)

```mermaid
erDiagram
    USER ||--o| PLACEMENT : "student has one"
    USER ||--o{ PLACEMENT : "advisor supervises"
    COMPANY ||--o{ PLACEMENT : hosts
    PLACEMENT ||--o{ TIMELOG : records
    PLACEMENT ||--o{ SUBMISSION : submits
    USER ||--o{ TIMELOG : "reviewed_by"
    USER ||--o{ SUBMISSION : "graded_by"

    USER { int id PK
           string username UK
           string password "PBKDF2 hash"
           string role "student|advisor" }
    COMPANY { int id PK
              string name UK }
    PLACEMENT { int id PK
                int student_id FK,UK
                int advisor_id FK
                int company_id FK
                int required_hours
                date start_date
                date end_date }
    TIMELOG { int id PK
              int placement_id FK
              date date
              datetime clock_in
              datetime clock_out
              text tasks
              string status "pending|approved|rejected"
              int reviewed_by_id FK }
    SUBMISSION { int id PK
                 int placement_id FK
                 int week_number
                 string file "random uuid name"
                 string status
                 decimal grade
                 int graded_by_id FK }
```

**Why 3NF:** company data lives only in `COMPANY`; advisor/student/company links live only in `PLACEMENT`;
hours are *never stored* – they are computed by ORM aggregation (`clock_out - clock_in`), so there are no derived columns.

**Constraints/indexes:** `UNIQUE(placement, date)` (one log per day), `UNIQUE(placement, week_number)` (one report per week),
`INDEX(placement, status)`, `INDEX(role)`, `INDEX(date)`, all FKs enforced.
