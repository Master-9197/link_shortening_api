import requests as r

HOST = "http://localhost:8000"

ans = r.post(f"{HOST}/api/register", json={"login": "demo", "password": "test-password", "username": "Demo"})
print(ans.status_code)
