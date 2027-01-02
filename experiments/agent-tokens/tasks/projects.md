Add projects and tasks to the API, both private to the signed-in user like the notes.

- `/projects`: `name`, 1 to 80 characters, unique per user.
- `/tasks`: `project_id`, a project of the same user; `title`, 1 to 200 characters; `minutes`, a whole number from 1 to 9999; `due`, a whole number that may be missing or null.
- Both have the same five operations as `/notes`, with the same statuses and the same paging with `after`. All fields and the `id` are in each answer.
- Bad input answers 422 and names the wrong field in `errors[].pointer`, such as `#/minutes`. A second project with the same name answers 409. A `project_id` that is missing or belongs to someone else answers 404. Deleting a project that has tasks answers 409.
- `GET /tasks?project_id=1` lists only the tasks of that project.
- Cover the new behavior in the project's tests.
