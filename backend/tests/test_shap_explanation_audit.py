"""Comprehensive test suite for Phase F: Frontend & Backend SHAP Explanation Audit & Correction.

Verifies:
1. PaymentMethod SHAP aggregation and customer value preservation.
2. Contract SHAP aggregation and customer value preservation.
3. Numeric feature (TenureinMonths, Age, etc.) exact mapping and preservation.
4. SHAP impact direction logic (Increases Churn vs Reduces Churn).
5. Prediction model consistency and mathematical invariance.
6. PDF / Audit report data consistency.
7. Customer detail consistency across Database and Analytics fallback paths.
"""

from __future__ import annotations

import math
from typing import Dict, Any

import pandas as pd
import pytest
import xgboost as xgb

from app.ml.predictor import ChurnPredictorService
from app.ml.preprocessing import SELECTED_FEATURES, prepare_inference_features
from app.ml.report_generator import generate_churn_report_data
from app.schemas import CustomerFeaturesInput, PredictionResult
from app.services.analytics import DashboardAnalyticsService


@pytest.fixture(scope="module")
def predictor() -> ChurnPredictorService:
    service = ChurnPredictorService()
    service.load()
    return service


@pytest.fixture
def sample_customer_bank_withdrawal() -> Dict[str, Any]:
    return {
        "CustomerID": "TEST-CUST-BW",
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


def compute_raw_treeshap_contributions(
    predictor: ChurnPredictorService,
    features_df: pd.DataFrame,
) -> Dict[str, float]:
    """Helper to extract raw, per-column TreeSHAP contributions from the booster."""
    pipeline = predictor._ensure_loaded()
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]

    transformed = preprocessor.transform(features_df)
    feature_names = preprocessor.get_feature_names_out()

    booster = classifier.get_booster()
    dmatrix = xgb.DMatrix(transformed, feature_names=list(feature_names))
    contribs = booster.predict(dmatrix, pred_contribs=True)
    instance_contribs = contribs[0, :-1]
    return {name: float(val) for name, val in zip(feature_names, instance_contribs)}


# =====================================================================
# Test 1: Payment Method
# =====================================================================
def test_payment_method_shap_aggregation(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Input PaymentMethod = Bank Withdrawal.
    Verify:
    - Report displays Bank Withdrawal.
    - SHAP output contains one original PaymentMethod feature.
    - It does not claim that the customer uses Credit Card.
    - Grouped contribution equals the sum of corresponding encoded-column contributions.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    features_df = prepare_inference_features(pd.DataFrame([customer_input.model_dump()]))

    # Raw contributions directly from booster
    raw_contribs = compute_raw_treeshap_contributions(predictor, features_df)
    expected_sum = (
        raw_contribs["cat__PaymentMethod_Bank Withdrawal"]
        + raw_contribs["cat__PaymentMethod_Credit Card"]
        + raw_contribs["cat__PaymentMethod_Mailed Check"]
    )

    # Aggregated explanation (all features)
    explanations = predictor.explain_instance(
        features_df, top_k=None, raw_instance=customer_input.model_dump()
    )

    pm_exps = [e for e in explanations if e.feature == "PaymentMethod"]
    assert len(pm_exps) == 1, "There must be exactly one original PaymentMethod explanation"

    pm_exp = pm_exps[0]
    assert pm_exp.feature_value == "Bank Withdrawal", "Actual customer value must be Bank Withdrawal"
    assert math.isclose(pm_exp.contribution, round(expected_sum, 4), abs_tol=1e-4), (
        f"Grouped contribution {pm_exp.contribution} must equal sum of encoded columns {expected_sum}"
    )

    # Ensure no separate encoded categories appear as features
    feature_names = [e.feature for e in explanations]
    assert "PaymentMethod Credit Card" not in feature_names
    assert "Credit Card" not in feature_names
    assert "cat__PaymentMethod_Credit Card" not in feature_names


# =====================================================================
# Test 2: Contract
# =====================================================================
def test_contract_shap_aggregation(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Input Contract = Month-to-Month.
    Verify:
    - Report displays Month-to-Month.
    - SHAP output contains one original Contract feature.
    - It does not claim that the customer has a Two Year contract.
    - Grouped contribution equals the sum of corresponding encoded-column contributions.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    features_df = prepare_inference_features(pd.DataFrame([customer_input.model_dump()]))

    raw_contribs = compute_raw_treeshap_contributions(predictor, features_df)
    expected_sum = (
        raw_contribs["cat__Contract_Month-to-Month"]
        + raw_contribs["cat__Contract_One Year"]
        + raw_contribs["cat__Contract_Two Year"]
    )

    explanations = predictor.explain_instance(
        features_df, top_k=None, raw_instance=customer_input.model_dump()
    )

    contract_exps = [e for e in explanations if e.feature == "Contract"]
    assert len(contract_exps) == 1, "There must be exactly one original Contract explanation"

    c_exp = contract_exps[0]
    assert c_exp.feature_value == "Month-to-Month", "Actual customer value must be Month-to-Month"
    assert math.isclose(c_exp.contribution, round(expected_sum, 4), abs_tol=1e-4), (
        f"Grouped contribution {c_exp.contribution} must equal sum of encoded columns {expected_sum}"
    )

    # Ensure no separate inactive categories appear as features
    feature_names = [e.feature for e in explanations]
    assert "Contract Two Year" not in feature_names
    assert "Two Year" not in feature_names
    assert "cat__Contract_Two Year" not in feature_names


# =====================================================================
# Test 3: Numeric Feature
# =====================================================================
def test_numeric_feature_shap_mapping(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Verify:
    - TenureinMonths contribution remains correctly mapped.
    - Numeric contributions are not incorrectly grouped or modified.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    features_df = prepare_inference_features(pd.DataFrame([customer_input.model_dump()]))

    raw_contribs = compute_raw_treeshap_contributions(predictor, features_df)
    expected_tenure = raw_contribs["num__TenureinMonths"]
    expected_charge = raw_contribs["num__MonthlyCharge"]

    explanations = predictor.explain_instance(
        features_df, top_k=None, raw_instance=customer_input.model_dump()
    )

    tenure_exp = next(e for e in explanations if e.feature == "TenureinMonths")
    charge_exp = next(e for e in explanations if e.feature == "MonthlyCharge")

    assert tenure_exp.feature_value == 1
    assert math.isclose(tenure_exp.contribution, round(expected_tenure, 4), abs_tol=1e-4)

    assert charge_exp.feature_value == 39.65
    assert math.isclose(charge_exp.contribution, round(expected_charge, 4), abs_tol=1e-4)


# =====================================================================
# Test 4: SHAP Impact Direction
# =====================================================================
def test_shap_impact_direction_and_zero(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Verify:
    - Positive grouped contribution means Increases Churn.
    - Negative grouped contribution means Reduces Churn.
    - Zero contribution is handled consistently.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    features_df = prepare_inference_features(pd.DataFrame([customer_input.model_dump()]))
    explanations = predictor.explain_instance(
        features_df, top_k=None, raw_instance=customer_input.model_dump()
    )

    for exp in explanations:
        if exp.contribution > 0:
            assert exp.impact == "Increases Churn"
        elif exp.contribution < 0:
            assert exp.impact == "Reduces Churn"
        else:
            assert exp.impact == "Neutral"


def test_shap_impact_direction_explicit_mock(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Explicitly verify positive, negative, and exact zero contributions
    map to Increases Churn, Reduces Churn, and Neutral respectively."""
    from unittest.mock import MagicMock
    import numpy as np

    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    features_df = prepare_inference_features(pd.DataFrame([customer_input.model_dump()]))

    # Mock the underlying booster.predict call to return controlled contributions
    classifier = predictor.pipeline.named_steps["classifier"]
    booster = classifier.get_booster()
    orig_predict = booster.predict

    try:
        # Number of transformed columns + 1 (bias)
        preprocessor = predictor.pipeline.named_steps["preprocessor"]
        num_features = len(preprocessor.get_feature_names_out())
        fake_contribs = np.zeros((1, num_features + 1), dtype=float)
        # Find column indices for specific features:
        # Set first col positive, second col negative, and others 0.0
        fake_contribs[0, 0] = 1.25   # positive -> Increases Churn
        fake_contribs[0, 1] = -0.75  # negative -> Reduces Churn
        # all other columns remain 0.0 -> Neutral

        mock_predict = MagicMock(return_value=fake_contribs)
        booster.predict = mock_predict

        exps = predictor.explain_instance(
            features_df, top_k=None, raw_instance=customer_input.model_dump()
        )

        impacts = {e.impact for e in exps}
        assert "Increases Churn" in impacts
        assert "Reduces Churn" in impacts
        assert "Neutral" in impacts

        for exp in exps:
            if exp.contribution > 0:
                assert exp.impact == "Increases Churn"
            elif exp.contribution < 0:
                assert exp.impact == "Reduces Churn"
            else:
                assert exp.impact == "Neutral"
    finally:
        booster.predict = orig_predict


# =====================================================================
# Test 5: Prediction Consistency & Mathematical Invariance
# =====================================================================
def test_prediction_consistency(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """For the same customer input:
    - Prediction probability must remain unchanged.
    - Predicted churn must remain unchanged.
    - Risk category must remain unchanged.
    - Threshold must remain unchanged.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)

    # 1. Pipeline predict_proba directly
    df = pd.DataFrame([customer_input.model_dump()])
    feat_df = prepare_inference_features(df)
    pipeline = predictor._ensure_loaded()
    expected_prob = round(float(pipeline.predict_proba(feat_df)[0, 1]), 6)
    expected_decision = int(expected_prob >= predictor.threshold)

    # 2. Predictor service result
    result = predictor.predict_single(customer_input)

    assert result.churn_probability == expected_prob
    assert result.predicted_churn == expected_decision
    assert result.threshold_used == 0.60
    assert result.risk_category == ("High Risk" if expected_prob >= 0.70 else "Medium Risk" if expected_prob >= 0.40 else "Low Risk")


# =====================================================================
# Test 6: PDF / Report Consistency
# =====================================================================
def test_pdf_report_consistency(
    predictor: ChurnPredictorService,
    sample_customer_bank_withdrawal: Dict[str, Any],
) -> None:
    """Verify:
    - PDF/report customer values match original input.
    - PDF/report SHAP explanations match backend prediction response.
    - Consistent feature names and values across outputs.
    """
    customer_input = CustomerFeaturesInput(**sample_customer_bank_withdrawal)
    pred_result = predictor.predict_single(customer_input)
    report = generate_churn_report_data(customer_input, pred_result)

    assert report.customer_input_details["PaymentMethod"] == "Bank Withdrawal"
    assert report.customer_input_details["Contract"] == "Month-to-Month"

    # Verify markdown table contains original features and actual values
    assert "| Contract | Month-to-Month |" in report.report_markdown
    assert "Credit Card" not in [fc.feature for fc in pred_result.feature_contributions or []]

    # Verify JSON export
    shap_json = report.report_json["prediction_results"]["feature_contributions"]
    assert any(fc["feature"] == "Contract" and fc["feature_value"] == "Month-to-Month" for fc in shap_json)


# =====================================================================
# Test 7: Customer Detail (Database & Fallback) Consistency
# =====================================================================
def test_customer_detail_database_and_fallback(
    predictor: ChurnPredictorService,
) -> None:
    """Verify:
    - Analytics fallback returns correct values and original-feature SHAP mapping.
    """
    analytics = DashboardAnalyticsService()
    analytics.load()

    detail = analytics.get_customer_detail("8779-QRDMV", predictor=predictor)
    assert detail is not None
    assert "prediction" in detail
    assert "feature_contributions" in detail["prediction"]

    fcs = detail["prediction"]["feature_contributions"]
    assert len(fcs) > 0
    for fc in fcs:
        assert "feature" in fc
        assert "feature_value" in fc
        assert "contribution" in fc
        assert "impact" in fc
        # No encoded underscores or raw prefixes
        assert not fc["feature"].startswith("cat__")
        assert not fc["feature"].startswith("num__")
