package app;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/** Notes that belong to the caller. */
@RestController
@RequestMapping("/notes")
class NoteController {
    record Input(@NotBlank @Size(max = 200) String text) {}

    private final NoteRepository notes;

    NoteController(NoteRepository notes) {
        this.notes = notes;
    }

    /** At most 100 rows. Pass the last id as {@code after} to get the next ones. */
    @GetMapping
    List<Note> list(@RequestAttribute String user, @RequestParam(defaultValue = "0") long after) {
        return notes.list(user, after);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    Note create(@RequestAttribute String user, @Valid @RequestBody Input input) {
        return notes.create(user, input.text().strip());
    }

    @GetMapping("/{id}")
    Note get(@RequestAttribute String user, @PathVariable long id) {
        return notes.get(user, id).orElseThrow(NoteController::notFound);
    }

    @PutMapping("/{id}")
    Note update(@RequestAttribute String user, @PathVariable long id, @Valid @RequestBody Input input) {
        return notes.update(user, id, input.text().strip()).orElseThrow(NoteController::notFound);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void delete(@RequestAttribute String user, @PathVariable long id) {
        if (notes.delete(user, id) == 0) {
            throw notFound();
        }
    }

    private static ResponseStatusException notFound() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
}
