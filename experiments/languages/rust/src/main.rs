//! The API of template-postgres with axum and tokio-postgres: notes that belong to the caller.
use axum::{
    Extension, Json, Router,
    extract::{Path, Request, State, rejection::{JsonRejection, PathRejection}},
    http::{StatusCode, header},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use serde::{Deserialize, Serialize};
use deadpool_postgres::{Config, Pool, PoolConfig, Runtime};
use std::sync::Arc;
use subtle::ConstantTimeEq;
use tower_http::trace::{DefaultMakeSpan, DefaultOnResponse, TraceLayer};
use tracing::Level;

#[derive(Serialize)]
struct Note {
    id: i64,
    text: String,
}

#[derive(Deserialize)]
struct Input {
    text: String,
}

#[derive(Clone)]
struct User(Arc<str>);

type Tokens = Arc<[(Arc<str>, String)]>;

fn failed(error: impl std::fmt::Display) -> StatusCode {
    tracing::error!("{error}");
    StatusCode::INTERNAL_SERVER_ERROR
}

async fn create(
    State(db): State<Pool>,
    Extension(user): Extension<User>,
    input: Result<Json<Input>, JsonRejection>,
) -> Result<(StatusCode, Json<Note>), StatusCode> {
    let Json(input) = input.map_err(|_| StatusCode::UNPROCESSABLE_ENTITY)?;
    let text = input.text.trim();
    if text.is_empty() || text.chars().count() > 200 || text.contains('\0') {
        return Err(StatusCode::UNPROCESSABLE_ENTITY);
    }
    let db = db.get().await.map_err(failed)?;
    let create = db.prepare_cached("INSERT INTO notes(owner, text) VALUES($1, $2) RETURNING id, text").await.map_err(failed)?;
    let row = db.query_one(&create, &[&&*user.0, &text]).await.map_err(failed)?;
    Ok((StatusCode::CREATED, Json(Note { id: row.get(0), text: row.get(1) })))
}

async fn read(
    State(db): State<Pool>,
    Extension(user): Extension<User>,
    id: Result<Path<i64>, PathRejection>,
) -> Result<Json<Note>, StatusCode> {
    let Path(id) = id.map_err(|_| StatusCode::NOT_FOUND)?;
    let db = db.get().await.map_err(failed)?;
    let read = db.prepare_cached("SELECT id, text FROM notes WHERE id = $1 AND owner = $2").await.map_err(failed)?;
    let row = db.query_opt(&read, &[&id, &&*user.0]).await.map_err(failed)?;
    row.map(|row| Json(Note { id: row.get(0), text: row.get(1) })).ok_or(StatusCode::NOT_FOUND)
}

/// Checks the origin and the token before anything reads the body.
async fn guard(State(tokens): State<Tokens>, mut request: Request, next: Next) -> Response {
    if request.headers().contains_key(header::ORIGIN) {
        return StatusCode::FORBIDDEN.into_response();
    }
    if request.uri().path() == "/healthz" {
        return next.run(request).await;
    }
    let sent = request.headers().get(header::AUTHORIZATION).and_then(|value| value.to_str().ok())
        .and_then(|value| value.split_once(' ')).filter(|(scheme, _)| scheme.eq_ignore_ascii_case("bearer"))
        .map_or("", |(_, token)| token.trim());
    let user = tokens.iter().find(|(_, token)| token.as_bytes().ct_eq(sent.as_bytes()).into()).map(|(user, _)| user.clone());
    match user {
        Some(user) => {
            request.extensions_mut().insert(User(user));
            next.run(request).await
        }
        None => (StatusCode::UNAUTHORIZED, [(header::WWW_AUTHENTICATE, "Bearer")]).into_response(),
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt().with_writer(std::io::stderr).init();
    let mut config = Config::new();
    config.url = Some(std::env::var("DATABASE_URL")?);
    config.pool = Some(PoolConfig::new(10));
    let db = config.create_pool(Some(Runtime::Tokio1), tokio_postgres::NoTls)?;
    let tokens: Tokens = std::env::var("API_TOKENS")?.split(',').filter_map(|entry| entry.split_once('='))
        .map(|(user, token)| (user.into(), token.to_owned())).collect();
    let trace = TraceLayer::new_for_http().make_span_with(DefaultMakeSpan::new().level(Level::INFO))
        .on_response(DefaultOnResponse::new().level(Level::INFO));
    let app = Router::new()
        .route("/healthz", get(|| async { "ok" }))
        .route("/notes", post(create))
        .route("/notes/{id}", get(read))
        .with_state(db)
        .layer(middleware::from_fn_with_state(tokens, guard))
        .layer(trace);
    let listener = tokio::net::TcpListener::bind(format!("127.0.0.1:{}", std::env::var("PORT")?)).await?;
    Ok(axum::serve(listener, app).await?)
}
