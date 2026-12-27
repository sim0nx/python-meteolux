"""A Python client for the MeteoLux API."""

from typing import Any, Literal
from urllib.parse import quote

import httpx2
from pydantic import TypeAdapter

from .exceptions import NotFoundError
from .models import (
  ATCReport,
  Bookmarks,
  InObservation,
  ObservationMetadataResponse,
  ObservationResponse,
  User,
  WeatherResponse,
)


class AsyncMeteoLuxClient:
  """A Python client for the MeteoLux API, built with httpx2 and Pydantic.

  This client is generated from the OpenAPI specification and provides
  methods for all available endpoints, returning structured Pydantic models.
  """

  def __init__(
    self,
    base_url: str = 'https://metapi.ana.lu/api/v1',
    session: httpx2.AsyncClient | None = None,
    timeout: int = 10,
  ) -> None:
    """Initializes the client with the base URL.

    Args:
        base_url (str): The base URL for the API.
        session (httpx2.AsyncClient | None): An optional session to use. The caller stays responsible for closing it.
        timeout (int): The maximum number of seconds to wait before timing out a request, ignored if a session is given.
    """
    if base_url.endswith('/'):
      base_url = base_url[:-1]

    self.base_url = base_url
    self._close_client = session is None

    if session is None:
      self.client = httpx2.AsyncClient(timeout=timeout)
    else:
      self.client = session

  async def _send(self, method: str, endpoint: str, params: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> httpx2.Response:
    """Send a request and handle common errors.

    Args:
        method (str): The HTTP method (e.g., "GET", "POST").
        endpoint (str): The API endpoint path.
        params (dict[str, str] | None): The query parameters.
        json (dict[str, Any] | None): The JSON request body.

    Returns:
        httpx2.Response: The successful response.

    Raises:
        NotFoundError: If the API returns a 404 Not Found status code.
        httpx2.HTTPStatusError: If the response status code is another error.
    """
    response = await self.client.request(method, f'{self.base_url}{endpoint}', params=params, json=json)

    try:
      response.raise_for_status()
    except httpx2.HTTPStatusError as exc:
      if exc.response.status_code == 404:
        raise NotFoundError(detail=exc.response.text) from exc
      raise

    return response

  async def _get[T](self, endpoint: str, response_type: type[T], params: dict[str, str] | None = None) -> T:
    """Get an endpoint and validate the JSON response.

    Args:
        endpoint (str): The API endpoint path.
        response_type (type[T]): The Pydantic model or type of the response.
        params (dict[str, str] | None): The query parameters.

    Returns:
        T: The validated response.
    """
    response = await self._send('GET', endpoint, params=params)
    return TypeAdapter(response_type).validate_json(response.content)

  # --- ATC Endpoints ---

  async def get_atc_report(self) -> ATCReport:
    """Get data for the ATC dashboard.

    Corresponds to GET /atc/report.

    Returns:
        ATCReport: An ATCReport Pydantic model instance.
    """
    endpoint = '/atc/report'
    return await self._get(endpoint, ATCReport)

  # --- HVD Endpoints ---

  async def get_observations_hvd(self) -> ObservationResponse:
    """Return last minute observation data.

    Corresponds to GET /hvd/observations.

    Returns:
        ObservationResponse: An ObservationResponse Pydantic model instance.
    """
    endpoint = '/hvd/observations'
    return await self._get(endpoint, ObservationResponse)

  async def get_observations_metadata_hvd(self) -> ObservationMetadataResponse:
    """Return observations metadata.

    Corresponds to GET /hvd/observations/metadata.

    Returns:
        ObservationMetadataResponse: An ObservationMetadataResponse Pydantic model instance.
    """
    endpoint = '/hvd/observations/metadata'
    return await self._get(endpoint, ObservationMetadataResponse)

  async def get_station_information_hvd(self, station_id: str) -> dict[str, Any]:
    """Return station information, by ID.

    Corresponds to GET /hvd/stations/{station_id}.

    Args:
        station_id (str): The ID of the station to retrieve, e.g. "LUX0000001".

    Returns:
        dict[str, Any]: The response, with the station in `data`.
    """
    endpoint = f'/hvd/stations/{quote(station_id, safe="")}'
    return await self._get(endpoint, dict[str, Any])

  async def get_all_station_information_hvd(self) -> dict[str, Any]:
    """Return all station information.

    Corresponds to GET /hvd/stations.

    Returns:
        dict[str, Any]: The response, with the list of stations in `data`.
    """
    endpoint = '/hvd/stations'
    return await self._get(endpoint, dict[str, Any])

  # --- MetApp Endpoints ---

  async def get_weather(self, langcode: str = 'fr', city: int | None = None, lat: float | None = None, long: float | None = None) -> WeatherResponse:
    """Get weather for a city/language or lat/long.

    Corresponds to GET /metapp/weather.

    Args:
        langcode (str): The language code (fr, de, en, lb).
        city (int | None): The city ID.
        lat (float | None): Latitude.
        long (float | None): Longitude.

    Returns:
        WeatherResponse: A WeatherResponse Pydantic model instance.
    """
    endpoint = '/metapp/weather'
    params: dict[str, str] = {'langcode': langcode}
    if city is not None:
      params['city'] = str(city)
    if lat is not None:
      params['lat'] = str(lat)
    if long is not None:
      params['long'] = str(long)
    return await self._get(endpoint, WeatherResponse, params=params)

  async def update_user(self, user_data: User) -> None:
    """Add or update a user's token and preferences.

    Corresponds to POST /metapp/user.

    Args:
        user_data (User): A Pydantic User model instance.
    """
    endpoint = '/metapp/user'
    await self._send('POST', endpoint, json=user_data.model_dump(by_alias=True))

  async def get_bookmarks(self, langcode: str = 'fr', lat: float | None = None, long: float | None = None) -> Bookmarks:
    """Return all cities and the closest one if lat/long are given.

    Corresponds to GET /metapp/bookmarks.

    Args:
        langcode (str): The language code (fr, de, en, lb).
        lat (float | None): Latitude.
        long (float | None): Longitude.

    Returns:
        Bookmarks: A Bookmarks Pydantic model instance.
    """
    endpoint = '/metapp/bookmarks'
    params: dict[str, str] = {'langcode': langcode}
    if lat is not None:
      params['lat'] = str(lat)
    if long is not None:
      params['long'] = str(long)
    return await self._get(endpoint, Bookmarks, params=params)

  async def get_interface_texts(self, lang: Literal['fr', 'de', 'en', 'lb'] = 'fr') -> dict[str, Any]:
    """Return translated interface texts for the mobile app.

    Note: The spec for this endpoint's response is an un-typed object.

    Corresponds to GET /metapp/text.

    Args:
        lang (Literal['fr', 'de', 'en', 'lb']): The language code (fr, de, en, lb).

    Returns:
        dict[str, Any]: A dictionary with translated strings.
    """
    endpoint = '/metapp/text'
    params = {'lang': lang}
    return await self._get(endpoint, dict[str, Any], params=params)

  async def stream_image(self, filename: str) -> httpx2.Response:
    """Get an image, e.g. of the radar or satellite.

    Corresponds to GET /metapp/image/{filename}.

    Args:
        filename (str): The name of the image file, which is the last part of `ImageOut.url`.

    Returns:
        httpx2.Response: The response, with the image in `content`.
    """
    endpoint = f'/metapp/image/{quote(filename, safe="")}'
    return await self._send('GET', endpoint)

  async def get_observations_metapp(self) -> list[Any]:
    """Return participative observations in the last 30 minutes.

    Note: The spec for this endpoint's response is an array of untyped objects.

    Corresponds to GET /metapp/observations.

    Returns:
        list[Any]: A list of objects.
    """
    endpoint = '/metapp/observations'
    return await self._get(endpoint, list[Any])

  async def add_observation(self, observation_data: InObservation) -> str:
    """Add a new observation.

    Corresponds to POST /metapp/observation.

    Args:
        observation_data (InObservation): An InObservation Pydantic model instance.

    Returns:
        str: The successful response message.
    """
    endpoint = '/metapp/observation'
    response = await self._send('POST', endpoint, json=observation_data.model_dump())
    return TypeAdapter(str).validate_json(response.content)

  async def close(self) -> None:
    """Closes the httpx2 client, unless it was passed in by the caller."""
    if self._close_client:
      await self.client.aclose()
