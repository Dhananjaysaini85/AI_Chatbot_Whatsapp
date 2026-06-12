import os, asyncio
from dotenv import load_dotenv
load_dotenv()

TOKEN    = "EAAeYI98ITsIBRroPPzOQC3EYNCTVPqEYm5uJnYtZBjZBdkSYg6eTZC4OlJRvUZCinixv8qpM5jgAwu8lhFnezYjgcDx2zbxERNFjHMsZCJhQCloGreCjZCbLtX7le74sZAT4RZAaLwG6OSqxjoD8W2YRbrj4qmkolvs2oLSZBymuU6N2wWcgGqLYZBjzimLWDG1rl5F6SEICtMYqhnodlYOjvwdwwyZAL7iJadKjWwoyVAeFOloLnhXyS4RA9qZBpIMipMjRakClLZBZCAXeKSUUwCZCWZAi"
PHONE_ID = "1045905425282398"
SECRET   = "1b7c4dd5704d44c89264c9683261735d"
VERIFY   = "ecoplug123"
TEST_NUMBER = "918529778006"

async def main():
    import httpx
    print("=" * 60)
    print("STEP 1 — ENV VARS")
    print("=" * 60)
    for k, v in [("ACCESS_TOKEN", TOKEN), ("PHONE_NUMBER_ID", PHONE_ID),
                 ("APP_SECRET", SECRET), ("VERIFY_TOKEN", VERIFY)]:
        status = f"SET ({len(v)} chars)" if v else "MISSING"
        print(f"  {k}: {status}")

    print()
    print("=" * 60)
    print("STEP 2 — TOKEN VALIDITY")
    print("=" * 60)
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(
            f"https://graph.facebook.com/v25.0/{PHONE_ID}",
            headers={"Authorization": f"Bearer {TOKEN}"}
        )
        print(f"  HTTP Status: {r.status_code}")
        print(f"  Response: {r.text[:300]}")

    print()
    print("=" * 60)
    print("STEP 3 — SEND TEST MESSAGE")
    print("=" * 60)
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(
            f"https://graph.facebook.com/v25.0/{PHONE_ID}/messages",
            json={"messaging_product":"whatsapp","to":TEST_NUMBER,"type":"text","text":{"body":"DIAGNOSTIC TEST - bot is working!"}},
            headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
        )
        print(f"  HTTP Status: {r.status_code}")
        print(f"  Response: {r.text[:300]}")
        if r.status_code == 200:
            print("  SUCCESS - check your WhatsApp!")
        elif r.status_code == 401:
            print("  TOKEN EXPIRED - generate a new one at developers.facebook.com")

asyncio.run(main())