"""Pydantic schemas for requests, responses, validation, and OpenAPI docs."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

YesNo = Literal["Yes", "No"]


class CustomerFeaturesInput(BaseModel):
    """Input schema representing a single telecom customer for churn prediction."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "CustomerID": "8779-QRDMV",
                "Gender": "Male",
                "Age": 78,
                "Under30": "No",
                "SeniorCitizen": "Yes",
                "Married": "No",
                "Dependents": "No",
                "NumberofDependents": 0,
                "ReferredaFriend": "No",
                "Number_of_Referrals": 0,
                "TenureinMonths": 1,
                "Offer": "No Offer",
                "PhoneService": "No",
                "AvgMonthlyLongDistanceCharges": 0.0,
                "MultipleLines": "No",
                "InternetService": "Yes",
                "InternetType": "DSL",
                "AvgMonthlyGBDownload": 8.0,
                "OnlineSecurity": "No",
                "OnlineBackup": "No",
                "DeviceProtectionPlan": "Yes",
                "PremiumTechSupport": "No",
                "StreamingTV": "No",
                "StreamingMovies": "Yes",
                "StreamingMusic": "No",
                "UnlimitedData": "No",
                "Contract": "Month-to-Month",
                "PaperlessBilling": "Yes",
                "PaymentMethod": "Bank Withdrawal",
                "MonthlyCharge": 39.65,
            }
        },
    )

    CustomerID: Optional[str] = Field(
        default=None,
        description="Unique customer identifier (excluded from ML model features, retained in response).",
    )
    Gender: Literal["Male", "Female"]
    Age: int = Field(..., ge=18, le=120)
    Under30: YesNo
    SeniorCitizen: YesNo
    Married: YesNo
    Dependents: YesNo
    NumberofDependents: int = Field(..., ge=0, le=20)
    ReferredaFriend: YesNo
    Number_of_Referrals: int = Field(..., ge=0, le=50)
    TenureinMonths: int = Field(..., ge=0, le=120)
    Offer: Optional[str] = Field(default="No Offer")
    PhoneService: YesNo
    AvgMonthlyLongDistanceCharges: float = Field(..., ge=0.0, le=500.0)
    MultipleLines: YesNo
    InternetService: YesNo
    InternetType: Optional[str] = Field(default="No Internet")
    AvgMonthlyGBDownload: float = Field(..., ge=0.0, le=1000.0)
    OnlineSecurity: YesNo
    OnlineBackup: YesNo
    DeviceProtectionPlan: YesNo
    PremiumTechSupport: YesNo
    StreamingTV: YesNo
    StreamingMovies: YesNo
    StreamingMusic: YesNo
    UnlimitedData: YesNo
    Contract: Literal["Month-to-Month", "One Year", "Two Year"]
    PaperlessBilling: YesNo
    PaymentMethod: Literal["Bank Withdrawal", "Credit Card", "Mailed Check"]
    MonthlyCharge: float = Field(..., gt=0.0, le=500.0)

    @field_validator("Offer", mode="before")
    @classmethod
    def normalize_offer(cls, value: Any) -> str:
        if value is None:
            return "No Offer"
        text = str(value).strip()
        if not text or text.lower() == "none":
            return "No Offer"
        allowed = {"No Offer", "Offer A", "Offer B", "Offer C", "Offer D", "Offer E"}
        if text not in allowed:
            raise ValueError(f"Offer must be one of {sorted(allowed)}")
        return text

    @field_validator("InternetType", mode="before")
    @classmethod
    def normalize_internet_type(cls, value: Any) -> str:
        if value is None:
            return "No Internet"
        text = str(value).strip()
        if not text or text.lower() == "none":
            return "No Internet"
        allowed = {"No Internet", "DSL", "Fiber Optic", "Cable"}
        if text not in allowed:
            raise ValueError(f"InternetType must be one of {sorted(allowed)}")
        return text


class BulkPredictionRequest(BaseModel):
    """Bulk prediction request containing multiple customer records."""

    customers: List[CustomerFeaturesInput] = Field(..., min_length=1, max_length=5000)


class FeatureContribution(BaseModel):
    """Aggregated original-feature contribution to the customer's churn propensity."""

    feature: str
    feature_value: Optional[Any] = None
    contribution: float
    impact: Literal["Increases Churn", "Reduces Churn", "Neutral"]


class PredictionResult(BaseModel):
    """Prediction output for a single customer."""

    customer_id: Optional[str] = None
    churn_probability: float = Field(..., ge=0.0, le=1.0)
    predicted_churn: int = Field(..., ge=0, le=1)
    churn_label: Literal["Yes", "No"]
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    threshold_used: float
    retention_recommendations: List[str]
    feature_contributions: Optional[List[FeatureContribution]] = None


class BulkPredictionSummary(BaseModel):
    """Aggregated summary metrics for a bulk prediction batch."""

    total_customers: int
    predicted_churn_count: int
    predicted_retained_count: int
    predicted_churn_rate_percent: float
    average_churn_probability: float
    risk_distribution: Dict[str, int]


class BulkPredictionResponse(BaseModel):
    """Response model for JSON and CSV bulk prediction endpoints."""

    summary: BulkPredictionSummary
    predictions: List[PredictionResult]


class HealthResponse(BaseModel):
    """Service readiness and artifact loading status."""

    status: str
    model_loaded: bool
    dataset_loaded: bool
    model_type: str
    threshold: float
    total_dataset_customers: int
    trained_at_utc: str


class ErrorResponse(BaseModel):
    """Standardized error payload."""

    error: str
    detail: Any


class ChurnReportRequest(BaseModel):
    """Request payload for generating a customer churn prediction and audit report."""

    customer: CustomerFeaturesInput
    focus_area: Optional[str] = Field(
        default=None,
        description="Optional focus filter.",
    )


class ChurnReportResponse(BaseModel):
    """Complete diagnostic report containing customer details and prediction results."""

    customer_id: str
    generated_at_utc: str
    model_name: str
    risk_category: str
    churn_probability: float
    predicted_churn: int
    customer_input_details: Dict[str, Any]
    prediction_result: PredictionResult
    report_markdown: str
    report_json: Dict[str, Any]
    report_csv: str
