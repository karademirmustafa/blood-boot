package app;

import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class NoteRepository {
    private final JdbcClient db;

    NoteRepository(JdbcClient db) {
        this.db = db;
    }

    List<Note> list(String owner, long after) {
        return db.sql("SELECT id, text FROM notes WHERE owner = ? AND id > ? ORDER BY id LIMIT 100")
                .params(owner, after).query(Note.class).list();
    }

    Note create(String owner, String text) {
        return db.sql("INSERT INTO notes(owner, text) VALUES(?, ?) RETURNING id, text")
                .params(owner, text).query(Note.class).single();
    }

    Optional<Note> get(String owner, long id) {
        return db.sql("SELECT id, text FROM notes WHERE id = ? AND owner = ?")
                .params(id, owner).query(Note.class).optional();
    }

    Optional<Note> update(String owner, long id, String text) {
        return db.sql("UPDATE notes SET text = ? WHERE id = ? AND owner = ? RETURNING id, text")
                .params(text, id, owner).query(Note.class).optional();
    }

    int delete(String owner, long id) {
        return db.sql("DELETE FROM notes WHERE id = ? AND owner = ?").params(id, owner).update();
    }
}
