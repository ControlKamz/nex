from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request, Depends, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.analysis.file_processor import FileProcessingError, inspect_file
from app.analysis.data_quality import analyse_dataset
from app.auth.security import (
    SESSION_COOKIE,
    SESSION_DURATION,
    COOKIE_SECURE,
    create_user,
    authenticate_user,
    create_session,
    get_user_from_session,
    delete_session,
)

MAX_UPLOAD_SIZE = 100 * 1024 * 1024

app = FastAPI(
    title="Dev Forge Nex",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
)


class AuthRequest(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


def require_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    user = get_user_from_session(token)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="You must log in to access this feature.",
        )

    return user


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "application": "Dev Forge Nex",
        "version": "0.3.0",
    }


@app.post("/api/auth/register")
async def register(data: AuthRequest, response: Response):
    try:
        user = create_user(data.username, data.password)
        token, expires = create_session(user["id"])

        response.set_cookie(
            key=SESSION_COOKIE,
            value=token,
            max_age=SESSION_DURATION,
            httponly=True,
            secure=COOKIE_SECURE,
            samesite="lax",
            path="/",
        )

        return {"success": True, "user": user}

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/auth/login")
async def login(data: AuthRequest, response: Response):
    user = authenticate_user(data.username, data.password)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password.",
        )

    token, expires = create_session(user["id"])

    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_DURATION,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return {"success": True, "user": user}


@app.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    delete_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {"success": True}


@app.get("/api/auth/me")
async def current_user(user=Depends(require_user)):
    return {"authenticated": True, "user": user}


@app.post("/api/analyse")
async def analyse_file(
    file: UploadFile = File(...),
    user=Depends(require_user),
):
    content = await file.read(MAX_UPLOAD_SIZE + 1)

    try:
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds the 100 MB upload limit.",
            )

        return inspect_file(file.filename or "upload", content)

    except FileProcessingError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    finally:
        await file.close()


@app.post("/api/analyse/data-quality")
async def analyse_data_quality(
    file: UploadFile = File(...),
    user=Depends(require_user),
):
    filename = file.filename or "uploaded.csv"

    try:
        content = await file.read(MAX_UPLOAD_SIZE + 1)

        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds the 100 MB upload limit.",
            )

        return analyse_dataset(content, filename)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during dataset analysis.",
        )

    finally:
        await file.close()


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
ASSETS_DIR = FRONTEND_DIR / "assets"

if ASSETS_DIR.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(ASSETS_DIR)),
        name="assets",
    )


@app.get("/", include_in_schema=False)
async def frontend_home():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    filename: str = Field(min_length=1, max_length=255)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    content: str | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


@app.get("/api/projects")
async def projects_list(user=Depends(require_user)):
    return {"projects": list_projects(user["id"])}


@app.post("/api/projects")
async def projects_create(data: ProjectCreateRequest, user=Depends(require_user)):
    try:
        project = create_project(
            user["id"], data.name, data.filename, b""
        )
        return {"success": True, "project": project}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/projects/upload")
async def projects_upload(
    file: UploadFile = File(...),
    name: str = Form(default=""),
    user=Depends(require_user),
):
    try:
        content = await file.read(MAX_UPLOAD_SIZE + 1)
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(status_code=413, detail="File exceeds the 100 MB upload limit.")
        project = create_project(
            user["id"], name, file.filename or "upload.txt", content
        )
        return {"success": True, "project": project}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    finally:
        await file.close()


@app.get("/api/projects/{project_id}")
async def projects_open(project_id: str, user=Depends(require_user)):
    project = get_project(user["id"], project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"project": project}


@app.patch("/api/projects/{project_id}")
async def projects_update(
    project_id: str,
    data: ProjectUpdateRequest,
    user=Depends(require_user),
):
    try:
        project = update_project(
            user["id"], project_id, data.name, data.content
        )
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")
        return {"success": True, "project": project}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/auth/change-password")
async def auth_change_password(
    data: PasswordChangeRequest,
    request: Request,
    user=Depends(require_user),
):
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="The new passwords do not match.")
    try:
        change_user_password(
            user["id"],
            data.current_password,
            data.new_password,
            request.cookies.get(SESSION_COOKIE),
        )
        return {"success": True, "message": "Password updated successfully."}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
