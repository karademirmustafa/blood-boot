package app;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** Checks the token of each request and names its user in the attribute {@code user}. */
@Component
class TokenFilter extends OncePerRequestFilter {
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
        var sent = header != null && header.startsWith("Bearer ") ? header.substring(7).getBytes() : new byte[0];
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
