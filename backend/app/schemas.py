"""Pydantic request/response models and the canonical feature contract."""


from pydantic import BaseModel, Field

# Canonical feature order the model was trained on. Both the API contract and
# the inference DataFrame are built from this single source of truth so column
# ordering can never silently drift.
FEATURE_NAMES: list[str] = [
    "mean_red",
    "mean_green",
    "mean_blue",
    "red_blue_ratio",
    "intensity_std",
    "edge_density",
    "smoke_whiteness",
    "haze_index",
    "hot_pixel_fraction",
    "local_contrast",
]


class FireData(BaseModel):
    """A single tile's spatial features (values are ~0-1 normalized).

    Bounds reflect the training-data ranges so out-of-distribution input is
    rejected with a 422 rather than silently yielding a meaningless prediction.
    """

    mean_red: float = Field(..., ge=0, le=1.5, description="Mean red intensity (normalized)")
    mean_green: float = Field(..., ge=0, le=1.5, description="Mean green intensity (normalized)")
    mean_blue: float = Field(..., ge=0, le=1.5, description="Mean blue intensity (normalized)")
    red_blue_ratio: float = Field(..., ge=0, le=15, description="Red to Blue color ratio")
    intensity_std: float = Field(..., ge=-0.5, le=1, description="Intensity standard deviation")
    edge_density: float = Field(..., ge=-0.5, le=1, description="Texture edge density")
    smoke_whiteness: float = Field(..., ge=0, le=1, description="Smoke whiteness level")
    haze_index: float = Field(..., ge=-0.5, le=1, description="Atmospheric haze level")
    hot_pixel_fraction: float = Field(..., ge=0, le=1, description="Fraction of hot pixels")
    local_contrast: float = Field(..., ge=-0.5, le=1.5, description="Local contrast measure")

    model_config = {
        "json_schema_extra": {
            "example": {
                "mean_red": 0.73,
                "mean_green": 0.49,
                "mean_blue": 0.55,
                "red_blue_ratio": 1.32,
                "intensity_std": 0.26,
                "edge_density": 0.33,
                "smoke_whiteness": 0.71,
                "haze_index": 0.63,
                "hot_pixel_fraction": 0.36,
                "local_contrast": 0.7,
            }
        }
    }


class BatchFireData(BaseModel):
    samples: list[FireData] = Field(..., min_length=1, description="One or more feature tiles")


class PredictionResult(BaseModel):
    fire_detected: bool
    fire_probability: float = Field(..., ge=0, le=1)
    confidence: float = Field(..., ge=0, le=1)
    risk_level: str


class PredictionResponse(PredictionResult):
    message: str
    model_version: str


class BatchPredictionResponse(BaseModel):
    total_samples: int
    results: list[PredictionResult]


class FeatureImportance(BaseModel):
    name: str
    importance: float


class ModelInfoResponse(BaseModel):
    algorithm: str
    use_case: str
    input_features: list[str]
    feature_importance: list[FeatureImportance]
    output: str
    version: str


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool


class RootResponse(BaseModel):
    project: str
    status: str
    model: str
    features: int
    version: str
    docs: str
