Let users share notes with each other.

- `POST /notes/{id}/shares` with `{"user":"bob"}` shares the note with bob and answers 201 with `{"user":"bob"}`. A second time it answers 409. A name that is empty or longer than 50 characters, or the caller's own name, answers 422 with `#/user` in `errors[].pointer`.
- `GET /notes/{id}/shares` lists the users of a note by name, such as `[{"user":"bob"}]`. `DELETE /notes/{id}/shares/{user}` ends the sharing and answers 204, or 404 if the note is not shared with that user.
- Only the owner can do these three. For a note that is missing or belongs to someone else they answer 404, also if it is shared with the caller, and without a token 401.
- `GET /shared` lists the notes that others share with the caller by `id`, each with `id`, `text` and `owner`.
- Nothing else changes: `/notes` shows and changes only the caller's own notes. When a note is deleted, its shares are gone too.
- Cover the new behavior in the project's tests.
