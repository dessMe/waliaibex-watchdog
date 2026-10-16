# Tiny local server for testing. Not part of the agent; only used so the
# smoke test has something to call.

from fastapi import FastAPI                            # Web framework.

app = FastAPI()                                        # Create the app.

@app.get("/status")
def status():
    # Trivial 200 for smoke tests.
    return {"status": "ok", "service": "mock"}

@app.post("/echo")
def echo(payload: dict):
    # Echo back whatever was posted. Useful for debugging JSON handling.
    return {"received": payload}
