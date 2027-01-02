# Describe the API as OpenAPI

Other languages can generate a client from an OpenAPI document, and API tools can read it. `boot.describe` is not part of the templates:

1. Add `boot.describe` to `app/package.blood` like `boot.data`, with the path `packages/describe`. Run `blood pkg lock`.
2. Write `@derive(http.Api, boot.describe.Typed)` on `service Api` and on each resource, and add `std.JsonSchema` next to `std.Json` on each type in it. The compiler names the types you miss. A query struct needs `std.Json` and `std.JsonSchema` too.
3. In `main`, put this before the check for unknown commands, and add `boot.describe.Unsupported` to what `main` fails with:

   ```blood
   if args == ["openapi"] {
       let document = match try boot.describe.openapi(Api.Http.contract(), Api.types().mounted("/notes", Notes.types()), "1.0.0") {
           .Ok(json) => json,
           .Err(e) => { std.sys.Stdio.eprintln(e.reason); fail e },
       }
       std.sys.Stdio.write_out(document)?
       return
   }
   ```
4. Do the same for each resource that you add: `.mounted("/tasks", Tasks.types())`. To show the rules on the fields too, name the type: `Tasks.types().ruled<Task.Input>("Task.Input")?`.

`server openapi` then prints the document and needs no settings and no database. Write it again after each change of the API. Read what it [leaves out](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/openapi#limits), such as the body of a 422.
