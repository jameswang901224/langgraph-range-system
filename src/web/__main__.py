"""Entry point to run the web server: python -m src.web"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.web.server:app", host="0.0.0.0", port=8000, reload=False)
