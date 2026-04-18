from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def read_root():
    return {"status": "simple test working"}

@app.get("/test")
def test_endpoint():
    return {"test": "working"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)
