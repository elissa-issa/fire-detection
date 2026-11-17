from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from app import strings
from app.config import Settings
from app.models.loader import ModelBundle
from app.pipeline import AnalysisPipeline
from app.presenter import build_analyze_response, model_status
from app.schemas import AnalyzeParams, AnalyzeResponse, ErrorResponse, HealthResponse
from app.utils.image_io import ALLOWED_CONTENT_TYPES, InvalidImageError, decode_image

router = APIRouter()


def get_settings_state(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_bundle(request: Request) -> ModelBundle:
    bundle: ModelBundle = request.app.state.models
    return bundle


def get_pipeline(request: Request) -> AnalysisPipeline:
    pipeline: AnalysisPipeline = request.app.state.pipeline
    return pipeline


def read_upload(file: UploadFile, settings: Settings) -> bytes:
    if (file.content_type or "").lower() not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, strings.ERROR_UNSUPPORTED_TYPE)
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            strings.ERROR_FILE_TOO_LARGE.format(max_mb=settings.max_upload_mb),
        )
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, strings.ERROR_EMPTY_FILE)
    return data


@router.get("/health", response_model=HealthResponse)
def health(bundle: Annotated[ModelBundle, Depends(get_bundle)]) -> HealthResponse:
    return HealthResponse(status="ok", models=model_status(bundle))


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
        501: {"model": ErrorResponse},
    },
)
def analyze(
    file: Annotated[UploadFile, File()],
    params: Annotated[AnalyzeParams, Form()],
    settings: Annotated[Settings, Depends(get_settings_state)],
    bundle: Annotated[ModelBundle, Depends(get_bundle)],
    pipeline: Annotated[AnalysisPipeline, Depends(get_pipeline)],
) -> AnalyzeResponse:
    data = read_upload(file, settings)
    try:
        image = decode_image(data)
    except InvalidImageError as error:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, strings.ERROR_INVALID_IMAGE) from error
    try:
        result = pipeline.run(image, params.drone_height_m)
    except NotImplementedError as error:
        raise HTTPException(
            status.HTTP_501_NOT_IMPLEMENTED,
            strings.ERROR_MODEL_NOT_IMPLEMENTED.format(detail=error),
        ) from error
    return build_analyze_response(result, image, params.drone_height_m, bundle)
