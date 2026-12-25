"""
Base service class for Loterias data collection.
All lottery services should inherit from this class.
"""

import json
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry


class BaseService(ABC):
    """
    Abstract base class for lottery data collection services.

    Subclasses must implement:
        - name: The service name (e.g., "mega-sena")
        - base_url: The API endpoint URL

    Optionally override:
        - unavailable: Draws the API is known not to serve

    The run() method is provided by default and handles:
        - Loading existing draws, which are never dropped
        - Fetching missing draws (supports gaps) and rechecking the latest ones
        - Saving as sorted JSON array
        - Raising if any draw could not be updated
    """

    # Recent draws fetched again on every run, in case the API corrects them
    RECHECK = 5

    # Seconds between requests: the API blocks clients that send bursts
    REQUEST_DELAY = 1

    # Days past the announced next draw before the API is considered stale
    STALE_AFTER = timedelta(days=3)

    unavailable: frozenset[int] = frozenset()

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.data_dir = Path(__file__).parent.parent.parent / "data"
        self.session = requests.Session()
        self.session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=3,
                    backoff_factor=2,
                    status_forcelist=(429, 500, 502, 503, 504),
                )
            ),
        )

    @property
    @abstractmethod
    def name(self) -> str:
        """Service identifier name (used for file naming)."""
        pass

    @property
    @abstractmethod
    def base_url(self) -> str:
        """Base API endpoint URL."""
        pass

    def fetch(self, url: str | None = None, **kwargs) -> requests.Response:
        """
        Make a GET request to the API.

        Args:
            url: Full URL or endpoint path. If None, uses base_url.
            **kwargs: Additional arguments passed to requests.get()

        Returns:
            Response object from the request.
        """
        target_url = url or self.base_url
        self.logger.debug(f"Fetching: {target_url}")

        response = self.session.get(target_url, timeout=30, **kwargs)
        response.raise_for_status()

        return response

    def fetch_json(self, url: str | None = None, **kwargs) -> Any:
        """
        Make a GET request and return JSON data.

        Args:
            url: Full URL or endpoint path. If None, uses base_url.
            **kwargs: Additional arguments passed to requests.get()

        Returns:
            Parsed JSON data.
        """
        response = self.fetch(url, **kwargs)
        return response.json()

    def save_json(self, data: Any, filename: str | None = None) -> Path:
        """
        Save data as a JSON file in the data directory.

        Args:
            data: Data to save (must be JSON serializable).
            filename: Output filename. Defaults to "{service_name}.json".

        Returns:
            Path to the saved file.
        """
        if filename is None:
            filename = f"{self.name}.json"

        output_path = self.data_dir / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"Saved data to {output_path}")
        return output_path

    def transform_draw(self, raw_data: dict) -> dict:
        """
        Transform raw API data to our desired format.
        Override this method in subclasses if needed.
        """
        return {
            "concurso": raw_data["numero"],
            "data": raw_data["dataApuracao"],
            "resultado": raw_data["listaDezenas"],
        }

    def load_draws(self) -> dict[int, dict]:
        """Load the draws already saved, keyed by concurso."""
        path = self.data_dir / f"{self.name}.json"
        if not path.exists():
            return {}
        return {d["concurso"]: d for d in json.loads(path.read_text(encoding="utf-8"))}

    def parse_draw(self, concurso: int, raw_data: dict, sizes: dict | None) -> dict:
        """Transform a raw draw, rejecting responses that are wrong or incomplete."""
        if raw_data["numero"] != concurso:
            raise ValueError(f"API returned draw {raw_data['numero']}")

        draw = self.transform_draw(raw_data)
        datetime.strptime(draw["data"], "%d/%m/%Y")
        if not all(draw.values()) or (sizes and result_sizes(draw) != sizes):
            raise ValueError(f"Incomplete draw: {draw}")
        return draw

    def run(self) -> None:
        """Collect missing and recent lottery results for this service."""
        self.logger.info(f"Starting {self.name} data collection...")

        draws = self.load_draws()
        sizes = result_sizes(draws[max(draws)]) if draws else None

        latest_raw = self.fetch_json()
        latest = latest_raw["numero"]
        self.logger.info(f"Latest concurso is {latest}")

        errors = []
        for concurso in range(1, latest + 1):
            if concurso in self.unavailable or (
                concurso in draws and concurso < latest - self.RECHECK
            ):
                continue
            try:
                if concurso == latest:
                    raw_data = latest_raw
                else:
                    time.sleep(self.REQUEST_DELAY)
                    raw_data = self.fetch_json(f"{self.base_url}/{concurso}")
                draw = self.parse_draw(concurso, raw_data, sizes)
            except Exception as e:
                self.logger.warning(
                    f"Could not fetch draw {concurso} for {self.name}: {e}"
                )
                errors.append(f"draw {concurso}: {e}")
                continue

            if concurso in draws and draws[concurso] != draw:
                self.logger.warning(f"API changed {draws[concurso]} to {draw}")
            draws[concurso] = draw

        self.save_json([draws[concurso] for concurso in sorted(draws)])
        self.logger.info(f"{self.name} data collection finished. Total: {len(draws)}")

        next_date = latest_raw.get("dataProximoConcurso")
        if (
            next_date
            and datetime.strptime(next_date, "%d/%m/%Y") + self.STALE_AFTER
            < datetime.now()
        ):
            errors.append(f"API is stale, next draw was expected on {next_date}")

        if errors:
            raise RuntimeError(f"{len(errors)} problem(s), first: {errors[0]}")


def result_sizes(draw: dict) -> dict:
    """Count the numbers in each result list of a draw."""
    return {key: len(value) for key, value in draw.items() if isinstance(value, list)}
