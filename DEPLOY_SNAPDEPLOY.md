# United Voices / United Visions — SnapDeploy deployment

## Important findings
The uploaded ZIP is a Flask application (`app.py` + Jinja templates + SQLite), not the React/Vite + FastAPI structure previously described. This deployment package preserves the uploaded Flask application rather than rewriting it into Streamlit.

## Deploy
1. Push the contents of this folder to your GitHub repository's `main` branch.
2. In SnapDeploy, connect/select that repository and choose the repository root as the build context.
3. Choose Dockerfile deployment.
4. Set the exposed/application port to **1024** (the same as `PORT` below).
5. Add environment variables:
   - `PORT` = `1024`
   - `SECRET_KEY` = a long random secret value (do not share it publicly)
   - `DATA_DIR` = `/app/data`
6. Build and deploy. The container command starts Gunicorn on `0.0.0.0:$PORT`.

## Demo accounts
All demo accounts use the fixed demo OTP `123456`:
- Government: `9000000001`
- Industry: `9000000002`
- DemoUniversity: `9000000009`
- BIT Mesra: `9000000010`
- NIT Jamshedpur: `9000000011`
- Birsa Agricultural University: `9000000012`
- IIT (ISM) Dhanbad: `9000000013`
- Central University of Jharkhand: `9000000014`
- Citizen: `9000000015`

## Important limitations
- This is a hackathon demonstration build. The fixed OTP is not real SMS authentication and is not production-safe.
- SQLite and uploaded files are stored inside the container by default. If SnapDeploy does not provide persistent storage for `/app/data` and `/app/static/uploads`, data/uploads may be lost when the container is replaced or restarted.
- Do not use real personal or sensitive citizen data in this demo.
- Set a strong `SECRET_KEY` in SnapDeploy environment variables.
