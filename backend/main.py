from fastapi import fastAPI
app = fastAPI


@app.get("/")
def home():
    return {"message": "PocketChat backend is running"}
