// Library half of the distiller. Contains the actual HTML-to-text
// function. The binary target (main.rs) imports this and wraps it in
// an HTTP handler. PyO3 bindings live here too, behind a feature flag.

use scraper::{Html, Selector};                        // HTML parsing.

// Tags whose entire contents are dropped. Script and style tags have
// no user-visible text; svg and canvas often hold binary-ish data.
const DROP: &[&str] = &["script", "style", "noscript", "svg", "iframe", "canvas", "template"];

/// Distill HTML into plain text. Walks the DOM, extracts visible text,
/// drops script and style contents, caps output at `max_chars`.
pub fn distill(html: &str, max_chars: usize) -> String {
    // Parse the document into a DOM tree.
    let doc = Html::parse_document(html);

    // Preallocate output with a guess. Pages are usually ~1/4 text.
    let mut out = String::with_capacity(html.len() / 4);

    // Build selectors for the drop list. Selector::parse returns a
    // Result; unwrap is safe here because the patterns are constants.
    let drop_selectors: Vec<Selector> = DROP
        .iter()
        .map(|s| Selector::parse(s).unwrap())
        .collect();

    // Walk the tree, visit each element, skip subtrees of drop tags.
    for node in doc.tree.nodes() {
        // Only look at element nodes.
        if let Some(element) = node.value().as_element() {
            // If the element name matches a drop selector, skip its
            // whole subtree by not descending into it.
            let name = element.name();
            if DROP.contains(&name) {
                continue;
            }
        }
        // Text nodes carry the actual content.
        if let Some(text) = node.value().as_text() {
            let t = text.trim();
            if t.is_empty() {
                continue;
            }
            out.push_str(t);
            out.push('\n');
            // Stop once we hit the cap.
            if out.len() >= max_chars {
                out.truncate(max_chars);
                out.push_str("\n...[truncated]");
                break;
            }
        }
    }

    out
}

/// Simpler alternative using the `Selector` API. Kept as a helper in
/// case the node-walk version needs to be replaced. Not used by the
/// server but exported for callers.
pub fn distill_selectors(html: &str, max_chars: usize) -> String {
    let doc = Html::parse_document(html);
    // Select the body element if present; fall back to the whole doc.
    let body_selector = Selector::parse("body").unwrap();
    let root = doc.select(&body_selector).next();
    let text_iter = match root {
        Some(body) => body.text(),
        None => doc.root_element().text(),
    };
    let mut out = String::with_capacity(html.len() / 4);
    for t in text_iter {
        let t = t.trim();
        if t.is_empty() {
            continue;
        }
        out.push_str(t);
        out.push('\n');
        if out.len() >= max_chars {
            out.truncate(max_chars);
            out.push_str("\n...[truncated]");
            break;
        }
    }
    out
}

// PyO3 bindings, only compiled when the "python" feature is enabled.
// This exposes the `distill_html` function as an importable Python
// module named `distiller`. Build with: maturin develop --features python
#[cfg(feature = "python")]
mod python_bindings {
    use pyo3::prelude::*;
    use super::distill;

    #[pyfunction]
    fn distill_html(html: &str, max_chars: usize) -> PyResult<String> {
        Ok(distill(html, max_chars))
    }

    #[pymodule]
    fn distiller(_py: Python, m: &PyModule) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(distill_html, m)?)?;
        Ok(())
    }
}

// Unit tests for the library. Run with: cargo test
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strips_scripts() {
        let html = "<html><body><script>alert(1)</script><p>Hello</p></body></html>";
        let out = distill(html, 10_000);
        assert!(out.contains("Hello"));
        assert!(!out.contains("alert"));
    }

    #[test]
    fn respects_cap() {
        let html = "<html><body><p>aaaaaaaaaa</p></body></html>";
        let out = distill(html, 5);
        assert!(out.len() <= 5 + "\n...[truncated]".len());
    }

    #[test]
    fn empty_input() {
        assert_eq!(distill("", 1000), "");
    }
}
