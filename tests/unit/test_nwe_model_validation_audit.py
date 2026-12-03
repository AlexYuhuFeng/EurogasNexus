"""A negative candidate prediction is scored, not dropped from the out-of-sample folds."""

from datetime import UTC, datetime, timedelta

from eurogas_nexus.application.nwe_model_validation import (
    ValidationRequest,
    validate_weather_model,
)


def _body(call_of_hdd):
    first = datetime(2026, 1, 1, 6, tzinfo=UTC)
    history, features, origins = [], [], {}
    for i in range(100):
        stamp = first + timedelta(days=i)
        day = stamp.date()
        hdd = 5 + i % 9
        call = call_of_hdd(hdd, day)
        history.append(dict(day=day.isoformat(), norway_gwh=1000, lng_gwh=400,
                            storage_net_withdrawal_gwh=call - 1400,
                            available_at=(stamp + timedelta(days=1)).isoformat(),
                            source_reference="fixture:actual"))
        features.append(dict(day=day.isoformat(), hdd=hdd,
                             available_at=(stamp - timedelta(days=1)).isoformat(),
                             source_reference="fixture:forecast"))
        if i >= 60:
            origins[day.isoformat()] = stamp.isoformat()
    return dict(feature_policy_hash="a" * 64, heating_base_c=15.5,
                gas_day_calendar="EU-CAM-UTC-2025",
                validation_as_of=(first + timedelta(days=102)).isoformat(),
                history=history, features=features, fold_origins=origins)


def test_negative_predictions_stay_in_the_folds() -> None:
    """call = 120 x HDD - 700 (weekend -200): HDD 5 on a weekend predicts -300. Those days
    used to be omitted; all 40 origins are now scored and the negatives are listed."""

    body = _body(lambda hdd, day: 120 * hdd - 700 - (200 if day.weekday() >= 5 else 0))
    report = validate_weather_model(ValidationRequest.model_validate(body))
    assert report["negative_predictions"]
    assert set(report["negative_predictions"]) <= {fold["day"] for fold in report["folds"]}
    assert len(report["folds"]) == 40
    assert not report["omitted"]
