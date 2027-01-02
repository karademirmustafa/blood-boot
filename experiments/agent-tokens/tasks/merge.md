Let users search and merge notes.

- `GET /notes?q=milk` lists only the notes whose text contains `milk`. Upper and lower case of the letters a to z count as equal, and `%` and `_` in `q` mean themselves. `after` keeps working, and without `q` the list stays as it is.
- `POST /notes/merge` with `{"first":1,"second":2}` appends a space and the text of the second note to the first one, deletes the second and answers 200 with the first. Either both happen or nothing.
- If one of the notes is missing or belongs to someone else, it answers 404. If both are the same note, it answers 422 with `#/second` in `errors[].pointer`. If the new text has more than 200 characters, it answers 409. In all these cases nothing changes. Without a token it answers 401.
- Cover the new behavior in the project's tests.
