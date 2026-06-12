from fastapi import FastAPI, Request
import asyncio

from lambda_handler import lambda_handler

from fastapi.responses import PlainTextResponse

app = FastAPI()

@app.get("/")
async def home():
    return {"status": "running"}

@app.get("/webhook")
async def verify(request: Request):

    event = {
        "httpMethod": "GET",
        "queryStringParameters": dict(request.query_params)
    }

    response = lambda_handler(event, None)

    return PlainTextResponse(
        content=response["body"],
        status_code=response["statusCode"]
    )

@app.post("/webhook")
async def webhook(request: Request):
    body = await request.body()

    event = {
        "httpMethod": "POST",
        "body": body.decode(),
        "headers": dict(request.headers),
        "isBase64Encoded": False
    }

    response = lambda_handler(event, None)

    return {"result": response}