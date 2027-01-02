Let users archive notes.

- Every note in an answer has the field `archived`, true or false. New notes and the ones that already exist in the database start with false.
- `POST /notes/{id}/archive` takes no body, archives the note and answers 200 with it. If it is already archived, it answers 409. A note that is missing or belongs to someone else answers 404, and a request without a token 401.
- `GET /notes` leaves out archived notes. `GET /notes?archived=true` lists only the archived ones. `after` keeps working with both.
- `PUT` on an archived note answers 409 and changes nothing. `GET /notes/{id}` and `DELETE` still work on it.
- Cover the new behavior in the project's tests.
