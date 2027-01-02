package app;

import java.util.List;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/** Answers bad input with 422 and every wrong field. */
@RestControllerAdvice
@Order(Ordered.HIGHEST_PRECEDENCE)
class Problems {
    record Wrong(String detail, String pointer) {}

    @ExceptionHandler
    ProblemDetail unreadable(HttpMessageNotReadableException error) {
        return ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_CONTENT);
    }

    @ExceptionHandler
    ProblemDetail invalid(MethodArgumentNotValidException error) {
        var problem = ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_CONTENT);
        List<Wrong> errors = error.getFieldErrors().stream()
                .map(field -> new Wrong(field.getDefaultMessage(), "#/" + field.getField())).toList();
        problem.setProperty("errors", errors);
        return problem;
    }
}
