// The API of template-postgres with Gin and pgx: notes that belong to the caller.
package main

import (
	"context"
	"crypto/subtle"
	"errors"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/gin-gonic/gin"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type note struct {
	ID   int64  `json:"id"`
	Text string `json:"text"`
}

type input struct {
	Text string `json:"text"`
}

func main() {
	config, err := pgxpool.ParseConfig(os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal(err)
	}
	config.MaxConns = 10
	db, err := pgxpool.NewWithConfig(context.Background(), config)
	if err != nil {
		log.Fatal(err)
	}

	gin.SetMode(gin.ReleaseMode)
	app := gin.New()
	app.Use(gin.LoggerWithWriter(os.Stderr), gin.Recovery(), guard(tokens(os.Getenv("API_TOKENS"))))

	app.GET("/healthz", func(c *gin.Context) { c.String(http.StatusOK, "ok") })

	app.POST("/notes", func(c *gin.Context) {
		var in input
		if c.ShouldBindJSON(&in) != nil {
			c.AbortWithStatus(http.StatusUnprocessableEntity)
			return
		}
		text := strings.TrimSpace(in.Text)
		if text == "" || utf8.RuneCountInString(text) > 200 || strings.ContainsRune(text, 0) {
			c.AbortWithStatus(http.StatusUnprocessableEntity)
			return
		}
		one(c, db, http.StatusCreated, "INSERT INTO notes(owner, text) VALUES($1, $2) RETURNING id, text", c.GetString("user"), text)
	})

	app.GET("/notes/:id", func(c *gin.Context) {
		id, err := strconv.ParseInt(c.Param("id"), 10, 64)
		if err != nil {
			c.AbortWithStatus(http.StatusNotFound)
			return
		}
		one(c, db, http.StatusOK, "SELECT id, text FROM notes WHERE id = $1 AND owner = $2", id, c.GetString("user"))
	})

	log.Fatal(app.Run("127.0.0.1:" + os.Getenv("PORT")))
}

// one answers with the single row that the statement returns.
func one(c *gin.Context, db *pgxpool.Pool, status int, sql string, arguments ...any) {
	var n note
	err := db.QueryRow(c.Request.Context(), sql, arguments...).Scan(&n.ID, &n.Text)
	switch {
	case errors.Is(err, pgx.ErrNoRows):
		c.AbortWithStatus(http.StatusNotFound)
	case err != nil:
		_ = c.AbortWithError(http.StatusInternalServerError, err)
	default:
		c.JSON(status, n)
	}
}

func tokens(setting string) map[string][]byte {
	users := map[string][]byte{}
	for _, entry := range strings.Split(setting, ",") {
		user, token, _ := strings.Cut(entry, "=")
		users[user] = []byte(token)
	}
	return users
}

// guard checks the origin and the token before anything reads the body.
func guard(users map[string][]byte) gin.HandlerFunc {
	return func(c *gin.Context) {
		if c.GetHeader("Origin") != "" {
			c.AbortWithStatus(http.StatusForbidden)
			return
		}
		if c.Request.URL.Path == "/healthz" {
			return
		}
		scheme, token, _ := strings.Cut(c.GetHeader("Authorization"), " ")
		if strings.EqualFold(scheme, "bearer") {
			for user, known := range users {
				if subtle.ConstantTimeCompare([]byte(token), known) == 1 {
					c.Set("user", user)
					return
				}
			}
		}
		c.Header("WWW-Authenticate", "Bearer")
		c.AbortWithStatus(http.StatusUnauthorized)
	}
}
