// Binary target. Runs the HTTP server that wraps the distill function.

use axum::{routing::post, Json, Router};              // Web framework.
use serde::{Deserialize, Serialize};                  // JSON serialization.
use std::net::SocketAddr;                             // Listening address.
use distiller::distill;                               // From lib.rs.

// Request body shape. Expects HTML and an optional max_chars cap.
#[derive(Deserialize)]
struct Req {
    html: String,
    // Default applied when the client omits the field.
    #[serde(default = "default_max")]
    max_chars: usize,
}

fn default_max() -> usize {
    60_000
}

// Response body. Includes the distilled text and byte counts for
// observability (so callers can compute the compression ratio).
#[derive(Serialize)]
struct Resp {
    text: String,
    bytes_in: usize,
    bytes_out: usize,
}

// The single request handler. Axum extracts the JSON body via the
// Json<Req> extractor, calls distill, and returns JSON.
async fn handle(Json(req): Json<Req>) -> Json<Resp> {
    let bytes_in = req.html.len();
    let text = distill(&req.html, req.max_chars);
    let bytes_out = text.len();
    Json(Resp { text, bytes_in, bytes_out })
}

#[tokio::main]
async fn main() {
    // One route: POST /distill.
    let app = Router::new().route("/distill", post(handle));

    // Listen on all interfaces, port 7080.
    let addr = SocketAddr::from(([0, 0, 0, 0], 7080));
    println!("distiller listening on {}", addr);

    // Bind and serve. Panics on bind failure, which is the right
    // behavior for a sidecar: if the port is taken, exit loudly.
    let listener = tokio::net::TcpListener::bind(addr).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}
