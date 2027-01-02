package app;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jackson.autoconfigure.JsonMapperBuilderCustomizer;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.core.Ordered;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.cfg.CoercionAction;
import tools.jackson.databind.cfg.CoercionInputShape;
import tools.jackson.databind.type.LogicalType;

/** Creates and reads notes like template-postgres. They belong to the caller. */
@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }

    /** Otherwise the number 5 would be accepted as the text "5". */
    @Bean
    JsonMapperBuilderCustomizer strictText() {
        return mapper -> mapper.withCoercionConfig(LogicalType.Textual, text -> {
            for (var shape : List.of(CoercionInputShape.Integer, CoercionInputShape.Float, CoercionInputShape.Boolean)) {
                text.setCoercion(shape, CoercionAction.Fail);
            }
        });
    }

    /** No origin is allowed, like in the template when WEB_ORIGINS is not set. */
    @Bean
    FilterRegistrationBean<CorsFilter> otherOrigins() {
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/notes/**", new CorsConfiguration());
        var filter = new FilterRegistrationBean<>(new CorsFilter(source));
        filter.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return filter;
    }

    record Note(long id, String text) {}

    record Input(String text) {}

    @RestController
    static class Api {
        private final JdbcClient db;

        Api(JdbcClient db) {
            this.db = db;
        }

        @GetMapping("/healthz")
        String health() {
            return "ok";
        }

        @PostMapping("/notes")
        @ResponseStatus(HttpStatus.CREATED)
        Note create(@RequestAttribute String user, @RequestBody Input input) {
            var text = input.text() == null ? "" : input.text().strip();
            if (text.isEmpty() || text.codePointCount(0, text.length()) > 200 || text.contains("\0")) {
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_CONTENT, "text needs 1 to 200 characters");
            }
            return db.sql("INSERT INTO notes(owner, text) VALUES(?, ?) RETURNING id, text").params(user, text)
                    .query(Note.class).single();
        }

        @GetMapping("/notes/{id}")
        Note get(@RequestAttribute String user, @PathVariable long id) {
            return db.sql("SELECT id, text FROM notes WHERE id = ? AND owner = ?").params(id, user)
                    .query(Note.class).optional().orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        }

        @ExceptionHandler(HttpMessageNotReadableException.class)
        ProblemDetail unreadable() {
            return ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_CONTENT);
        }

        @ExceptionHandler(MethodArgumentTypeMismatchException.class)
        ProblemDetail notANumber() {
            return ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        }
    }

    /** Checks the token before anything reads the body. */
    @Component
    static class TokenFilter extends OncePerRequestFilter {
        private final Map<String, byte[]> tokens;

        TokenFilter(@Value("${API_TOKENS}") String tokens) {
            this.tokens = Arrays.stream(tokens.split(",")).map(entry -> entry.split("=", 2))
                    .collect(Collectors.toMap(entry -> entry[0], entry -> entry[1].getBytes()));
        }

        @Override
        protected boolean shouldNotFilter(HttpServletRequest request) {
            return request.getRequestURI().equals("/healthz");
        }

        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                throws ServletException, IOException {
            var header = request.getHeader("Authorization");
            var bearer = header != null && header.regionMatches(true, 0, "Bearer ", 0, 7);
            var sent = bearer ? header.substring(7).strip().getBytes() : new byte[0];
            for (var entry : tokens.entrySet()) {
                if (MessageDigest.isEqual(entry.getValue(), sent)) {
                    request.setAttribute("user", entry.getKey());
                    chain.doFilter(request, response);
                    return;
                }
            }
            response.setHeader("WWW-Authenticate", "Bearer");
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
        }
    }
}
