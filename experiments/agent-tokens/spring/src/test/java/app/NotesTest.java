package app;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

@SpringBootTest(properties = {"API_TOKENS=ada=secret,bob=other", "spring.datasource.url=jdbc:sqlite::memory:"})
@AutoConfigureMockMvc
class NotesTest {
    @Autowired MockMvc http;
    @Autowired JdbcClient db;

    @BeforeEach
    void empty() {
        db.sql("DELETE FROM notes").update();
    }

    static MockHttpServletRequestBuilder as(String token, MockHttpServletRequestBuilder request) {
        return request.header("Authorization", "Bearer " + token).contentType("application/json");
    }

    @Test
    void notesBelongToTheirOwner() throws Exception {
        http.perform(as("secret", post("/notes")).content("{\"text\":\" milk \"}"))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.text").value("milk"));
        http.perform(as("secret", get("/notes"))).andExpect(jsonPath("$.length()").value(1));
        http.perform(as("other", get("/notes/1"))).andExpect(status().isNotFound());
        http.perform(as("secret", put("/notes/1")).content("{\"text\":\"tea\"}")).andExpect(jsonPath("$.text").value("tea"));
        http.perform(as("secret", delete("/notes/1"))).andExpect(status().isNoContent());
        http.perform(as("secret", get("/notes/1"))).andExpect(status().isNotFound());
    }

    @Test
    void refusesBadRequests() throws Exception {
        http.perform(get("/notes")).andExpect(status().isUnauthorized());
        http.perform(as("secret", post("/notes")).content("{\"text\":\" \"}")).andExpect(status().isUnprocessableContent())
                .andExpect(jsonPath("$.errors[0].pointer").value("#/text"));
    }
}
