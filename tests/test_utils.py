from unittest.mock import Mock

import pytest
from mcp.types import TextContent
from polarsteps_api import PolarstepsClient
from polarsteps_api.models import TravelTrackerDevice, Trip, User

from polarsteps_mcp.utils import (
    PolarstepsError,
    _get_trip,
    _get_user,
    fuzzy_search_items,
    single_text_content,
)


class TestSingleTextContent:
    """Test cases for the single_text_content utility function."""

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "Test Message",
            "Multi\nLine",
            {"Hello": "World"},
            TravelTrackerDevice(id=-1, uuid="123"),
            None,
        ],
    )
    def test_valid_text(self, text):
        # Act
        result = single_text_content(text)

        # Assert
        assert len(result) == 1
        assert isinstance(result[0], TextContent)
        assert result[0].type == "text"
        assert len(result[0].text) > 0 or text == ""


class TestGetUser:
    """Test cases for the _get_user utility function."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock PolarstepsClient."""
        return Mock(spec=PolarstepsClient)

    @pytest.fixture
    def sample_user(self):
        """Create a sample User object."""
        return User(
            id=12345,
            uuid="550e8400-e29b-41d4-a716-446655440000",
            username="testuser",
            first_name="John",
            last_name="Doe",
        )

    def test_get_user_success(self, mock_client, sample_user):
        """Test successful user retrieval."""
        # Arrange
        mock_response = Mock()
        mock_response.is_error = False
        mock_response.user = sample_user
        mock_client.get_user_by_username.return_value = mock_response

        # Act
        result = _get_user(mock_client, "testuser")

        # Assert
        assert result == sample_user
        mock_client.get_user_by_username.assert_called_once_with("testuser")

    def test_get_user_api_error(self, mock_client):
        """Test user retrieval when API returns error."""
        # Arrange
        mock_response = Mock()
        mock_response.is_error = True
        mock_response.status_code = 404
        mock_response.user = None
        mock_client.get_user_by_username.return_value = mock_response

        # Act
        result = _get_user(mock_client, "nonexistent")

        # Assert
        assert result.id == -1
        assert result.uuid == "00000000-0000-4000-8000-000000000000"
        assert result.username == "unknown"
        mock_client.get_user_by_username.assert_called_once_with("nonexistent")

    @pytest.mark.parametrize(
        "status,message",
        [
            (0, "connect"),
            (200, "API may have changed"),
            (401, "expired"),
            (429, "rate limited"),
            (500, "failed"),
        ],
    )
    def test_get_user_failure_is_not_reported_as_missing(
        self, mock_client, status, message
    ):
        mock_client.get_user_by_username.return_value = Mock(
            status_code=status, user=None
        )
        with pytest.raises(PolarstepsError, match=message):
            _get_user(mock_client, "testuser")


class TestGetTrip:
    """Test cases for the _get_trip utility function."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock PolarstepsClient."""
        return Mock(spec=PolarstepsClient)

    @pytest.fixture
    def sample_trip(self):
        """Create a sample Trip object."""
        return Trip(
            id=1000001,
            uuid="550e8400-e29b-41d4-a716-446655440001",
            name="Europe Adventure",
            display_name="Europe Adventure 2023",
        )

    def test_get_trip_success(self, mock_client, sample_trip):
        """Test successful trip retrieval."""
        # Arrange
        mock_response = Mock()
        mock_response.is_error = False
        mock_response.trip = sample_trip
        mock_client.get_trip.return_value = mock_response

        # Act
        result = _get_trip(mock_client, 1000001)

        # Assert
        assert result == sample_trip
        mock_client.get_trip.assert_called_once_with("1000001")

    def test_get_trip_api_error(self, mock_client):
        """Test trip retrieval when API returns error."""
        # Arrange
        mock_response = Mock()
        mock_response.is_error = True
        mock_response.status_code = 404
        mock_response.trip = None
        mock_client.get_trip.return_value = mock_response

        # Act
        result = _get_trip(mock_client, 999999)

        # Assert
        assert result.id == -1
        assert result.uuid == "00000000-0000-4000-8000-000000000000"
        mock_client.get_trip.assert_called_once_with("999999")

    @pytest.mark.parametrize(
        "status,message",
        [
            (0, "connect"),
            (200, "API may have changed"),
            (401, "expired"),
            (429, "rate limited"),
            (500, "failed"),
        ],
    )
    def test_get_trip_failure_is_not_reported_as_missing(
        self, mock_client, status, message
    ):
        mock_client.get_trip.return_value = Mock(status_code=status, trip=None)
        with pytest.raises(PolarstepsError, match=message):
            _get_trip(mock_client, 1000001)

    def test_get_trip_converts_int_to_string(self, mock_client, sample_trip):
        """Test that trip ID is converted to string for API call."""
        # Arrange
        mock_response = Mock()
        mock_response.is_error = False
        mock_response.trip = sample_trip
        mock_client.get_trip.return_value = mock_response

        # Act
        _get_trip(mock_client, 1234567)

        # Assert
        mock_client.get_trip.assert_called_once_with("1234567")


def test_fuzzy_search_ignores_case_and_missing_fields():
    items = [{"name": "Trip to JAPAN"}, {"name": None}, {"name": "Iceland"}]
    assert [i for i, _ in fuzzy_search_items(items, "japan")] == [items[0]]
