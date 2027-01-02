CREATE TABLE notes(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, text TEXT NOT NULL);
CREATE INDEX notes_owner ON notes(owner, id);
