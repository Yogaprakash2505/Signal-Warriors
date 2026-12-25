import uvicorn

if __name__ == "__main__":
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=True,
                timeout_graceful_shutdown=2)  # do not wait forever for open live-telemetry streams
