// Go fetcher sidecar. An HTTP service that accepts fetch requests over
// JSON and performs them using fasthttp, which handles concurrency
// better than Python's httpx at the cost of raw simplicity.
//
// Endpoint: POST /fetch
// Request:  {"method":"GET","url":"...","headers":{...},"body":"...","timeout_ms":20000}
// Response: {"status":200,"headers":{...},"body":"...","url":"...","error":""}

package main

import (
	"encoding/json"        // JSON encoding and decoding.
	"log"                  // Simple logging.
	"time"                 // Timeouts.

	"github.com/valyala/fasthttp" // High-performance HTTP client.
)

// FetchReq is the JSON request body. Fields tagged with `json:` map to
// the JSON keys the client sends.
type FetchReq struct {
	Method    string            `json:"method"`
	URL       string            `json:"url"`
	Headers   map[string]string `json:"headers,omitempty"`
	Body      string            `json:"body,omitempty"`
	TimeoutMs int               `json:"timeout_ms,omitempty"`
}

// FetchResp is the JSON response body.
type FetchResp struct {
	Status  int               `json:"status"`
	Headers map[string]string `json:"headers"`
	Body    string            `json:"body"`
	URL     string            `json:"url"`
	Err     string            `json:"error,omitempty"`
}

// client is a single fasthttp client shared by all requests. The
// tunables below are what make this faster than Python for concurrency:
// thousands of connections per host, connection reuse for 90 seconds.
var client = &fasthttp.Client{
	MaxConnsPerHost:               2048,               // Per-host connection cap.
	ReadTimeout:                   30 * time.Second,    // Response read timeout.
	WriteTimeout:                  30 * time.Second,    // Request write timeout.
	MaxIdleConnDuration:           90 * time.Second,    // Keep idle connections.
	NoDefaultUserAgentHeader:      true,                // We set our own UA.
	DisableHeaderNamesNormalizing: false,               // Normalize header case.
}

// fetchHandler is the single HTTP handler. It runs for every POST /fetch.
func fetchHandler(ctx *fasthttp.RequestCtx) {
	// Parse the incoming JSON body into FetchReq.
	var req FetchReq
	if err := json.Unmarshal(ctx.PostBody(), &req); err != nil {
		// Malformed input. 400 with a fixed error body.
		ctx.SetStatusCode(400)
		ctx.SetBodyString(`{"error":"bad request"}`)
		return
	}

	// Default method is GET.
	if req.Method == "" {
		req.Method = "GET"
	}
	// Default timeout is 20 seconds.
	if req.TimeoutMs == 0 {
		req.TimeoutMs = 20000
	}

	// Acquire pooled request and response objects. Release them when done.
	freq := fasthttp.AcquireRequest()
	fresp := fasthttp.AcquireResponse()
	defer fasthttp.ReleaseRequest(freq)
	defer fasthttp.ReleaseResponse(fresp)

	// Build the outbound request.
	freq.Header.SetMethod(req.Method)
	freq.SetRequestURI(req.URL)
	for k, v := range req.Headers {
		freq.Header.Set(k, v)
	}
	if req.Body != "" {
		freq.SetBodyString(req.Body)
	}

	// Compute the deadline for this request.
	deadline := time.Now().Add(time.Duration(req.TimeoutMs) * time.Millisecond)

	// Fire the request. DoDeadline enforces the timeout.
	if err := client.DoDeadline(freq, fresp, deadline); err != nil {
		// Network failure. 502 with the error message in the body.
		out, _ := json.Marshal(FetchResp{Err: err.Error(), URL: req.URL})
		ctx.SetStatusCode(502)
		ctx.SetBody(out)
		return
	}

	// Convert response headers to a map.
	hdrs := map[string]string{}
	fresp.Header.VisitAll(func(k, v []byte) {
		hdrs[string(k)] = string(v)
	})

	// Build and return the JSON response.
	out, _ := json.Marshal(FetchResp{
		Status:  fresp.StatusCode(),
		Headers: hdrs,
		Body:    string(fresp.Body()),
		URL:     req.URL,
	})
	ctx.SetContentType("application/json")
	ctx.SetBody(out)
}

func main() {
	// Listen on all interfaces, port 7090.
	addr := ":7090"
	log.Printf("fetcher listening on %s", addr)

	// fasthttp.ListenAndServe blocks forever. Fatal on bind failure.
	if err := fasthttp.ListenAndServe(addr, fetchHandler); err != nil {
		log.Fatal(err)
	}
}
