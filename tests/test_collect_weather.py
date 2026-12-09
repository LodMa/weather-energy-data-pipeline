from unittest.mock import patch, Mock

import pandas as pd
import pytest
import requests

from src.collect_weather import (
    request_with_retry,
    fetch_weather_data,
    save_weather_data
)

from src.config import MAX_RETRIES


def create_response(status_code, json_data=None, headers=None):
    """
    Crée une réponse HTTP simulée.
    """

    response = Mock(spec=requests.Response)

    response.status_code = status_code
    response.headers = headers or {}
    response.json.return_value = json_data

    if status_code >= 400:
        response.raise_for_status.side_effect = (
            requests.exceptions.HTTPError(
                f"HTTP {status_code}",
                response=response
            )
        )
    else:
        response.raise_for_status.return_value = None

    return response


# Test 1 : requête réussie
def test_request_success():

    response = create_response(200)

    with patch(
        "src.collect_weather.requests.get",
        return_value=response
    ) as mock_get:

        result = request_with_retry(
            "https://example.com",
            {}
        )

        assert result.status_code == 200
        assert mock_get.call_count == 1


# Test 2 : erreur temporaire puis succès
def test_retry_after_503():

    responses = [
        create_response(503),
        create_response(200)
    ]

    with patch(
        "src.collect_weather.requests.get",
        side_effect=responses
    ) as mock_get:

        with patch("src.collect_weather.time.sleep"):

            result = request_with_retry(
                "https://example.com",
                {}
            )

        assert result.status_code == 200
        assert mock_get.call_count == 2


# Test 3 : erreur permanente sans retry
def test_no_retry_after_400():

    response = create_response(400)

    with patch(
        "src.collect_weather.requests.get",
        return_value=response
    ) as mock_get:

        with pytest.raises(requests.exceptions.HTTPError):

            request_with_retry(
                "https://example.com",
                {}
            )

        assert mock_get.call_count == 1


# Test 4 : épuisement des retries
def test_max_retries():

    with patch(
        "src.collect_weather.requests.get",
        side_effect=requests.exceptions.Timeout(
            "Timeout simulé"
        )
    ) as mock_get:

        with patch("src.collect_weather.time.sleep"):

            with pytest.raises(RuntimeError):

                request_with_retry(
                    "https://example.com",
                    {}
                )

        assert mock_get.call_count == MAX_RETRIES + 1


# Test 5 : respect de Retry-After
def test_retry_after_429():

    responses = [
        create_response(
            429,
            headers={"Retry-After": "10"}
        ),
        create_response(200)
    ]

    with patch(
        "src.collect_weather.requests.get",
        side_effect=responses
    ):

        with patch(
            "src.collect_weather.time.sleep"
        ) as mock_sleep:

            result = request_with_retry(
                "https://example.com",
                {}
            )

        assert result.status_code == 200
        assert mock_sleep.call_count == 1
        assert mock_sleep.call_args.args[0] >= 10


# Test 6 : conversion JSON en DataFrame
def test_fetch_weather_data():

    fake_data = {
        "hourly": {
            "time": ["2025-01-01T00:00"],
            "temperature_2m": [4.6],
            "relative_humidity_2m": [96],
            "precipitation": [0.0],
            "wind_speed_10m": [14.3],
            "shortwave_radiation": [0.0]
        }
    }

    response = create_response(
        200,
        json_data=fake_data
    )

    with patch(
        "src.collect_weather.request_with_retry",
        return_value=response
    ):

        df = fetch_weather_data(
            "Paris",
            "2025-01-01",
            "2025-01-01"
        )

        assert isinstance(df, pd.DataFrame)
        assert df.shape == (1, 8)
        assert df["city"].iloc[0] == "Paris"
        assert df["region"].iloc[0] == "Île-de-France"


# Test 7 : sauvegarde et lecture Parquet
def test_save_weather_data(tmp_path):

    df = pd.DataFrame({
        "city": ["Paris"],
        "temperature_2m": [4.6]
    })

    with patch(
        "src.collect_weather.RAW_DIR",
        tmp_path
    ):

        output_path = save_weather_data(df)

        assert output_path.exists()
        assert output_path.name == "weather.parquet"

        saved_df = pd.read_parquet(output_path)

        pd.testing.assert_frame_equal(df, saved_df)