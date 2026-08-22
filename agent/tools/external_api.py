from __future__ import annotations

import ipaddress
import json
import logging
import math
import socket
import time
from datetime import datetime
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


JsonObject = dict[str, Any]
Transport = Callable[[str, Mapping[str, Any] | None], JsonObject]


class ExternalAPIError(RuntimeError):
    """外部 API 无法返回可用数据。"""


class ExternalAPIClient:
    """天气、IP 定位和网络时间服务的轻量同步客户端。"""

    _WEATHER_CODES = {
        0: "晴",
        1: "大部晴朗",
        2: "局部多云",
        3: "阴",
        45: "雾",
        48: "雾凇",
        51: "小毛毛雨",
        53: "中等毛毛雨",
        55: "强毛毛雨",
        56: "轻微冻毛毛雨",
        57: "强冻毛毛雨",
        61: "小雨",
        63: "中雨",
        65: "大雨",
        66: "轻微冻雨",
        67: "强冻雨",
        71: "小雪",
        73: "中雪",
        75: "大雪",
        77: "米雪",
        80: "小阵雨",
        81: "中等阵雨",
        82: "强阵雨",
        85: "小阵雪",
        86: "强阵雪",
        95: "雷暴",
        96: "雷暴伴小冰雹",
        99: "雷暴伴大冰雹",
    }

    def __init__(
        self,
        config: Mapping[str, Any] | None = None,
        *,
        transport: Transport | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._config = dict(config or {})
        self._timeout = float(self._config.get("timeout_seconds", 8))
        self._max_retries = max(0, int(self._config.get("max_retries", 1)))
        self._transport = transport or self._request_json
        self._logger = logger or logging.getLogger(__name__)

    def get_weather(self, city: str) -> str:
        """查询城市坐标，并聚合实时天气、AQI 和未来 6 小时降雨概率。"""

        normalized_city = city.strip()
        if not normalized_city:
            raise ExternalAPIError("城市名称不能为空")

        weather_config = self._section("weather")
        geocoding = self._transport(
            str(
                weather_config.get(
                    "geocoding_url",
                    "https://geocoding-api.open-meteo.com/v1/search",
                )
            ),
            {
                "name": normalized_city,
                "count": 1,
                "language": "zh",
                "format": "json",
            },
        )
        results = geocoding.get("results")
        if not isinstance(results, list) or not results:
            raise ExternalAPIError(f"未找到城市“{normalized_city}”")

        location = results[0]
        if not isinstance(location, Mapping):
            raise ExternalAPIError("城市查询接口返回格式不正确")

        latitude = self._required_number(location, "latitude", "城市纬度")
        longitude = self._required_number(location, "longitude", "城市经度")
        display_city = str(location.get("name") or normalized_city)

        forecast = self._transport(
            str(
                weather_config.get(
                    "forecast_url", "https://api.open-meteo.com/v1/forecast"
                )
            ),
            {
                "latitude": latitude,
                "longitude": longitude,
                "current": (
                    "temperature_2m,relative_humidity_2m,weather_code,"
                    "wind_speed_10m,wind_direction_10m"
                ),
                "hourly": "precipitation_probability",
                "forecast_days": 2,
                "timezone": "auto",
            },
        )
        current = forecast.get("current")
        if not isinstance(current, Mapping):
            raise ExternalAPIError("天气接口缺少实时天气数据")

        temperature = self._required_number(current, "temperature_2m", "气温")
        humidity = self._required_number(
            current, "relative_humidity_2m", "空气湿度"
        )
        weather_code_value = self._required_number(current, "weather_code", "天气代码")
        if not weather_code_value.is_integer():
            raise ExternalAPIError("API 返回的天气代码不是整数")
        weather_code = int(weather_code_value)
        wind_speed = self._required_number(current, "wind_speed_10m", "风速")
        wind_direction = self._required_number(
            current, "wind_direction_10m", "风向"
        )
        rain_probability = self._next_six_hour_rain_probability(
            forecast.get("hourly"), current.get("time")
        )

        aqi: float | None = None
        try:
            air_quality = self._transport(
                str(
                    weather_config.get(
                        "air_quality_url",
                        "https://air-quality-api.open-meteo.com/v1/air-quality",
                    )
                ),
                {
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "us_aqi",
                    "timezone": "auto",
                },
            )
            air_current = air_quality.get("current")
            if isinstance(air_current, Mapping) and air_current.get("us_aqi") is not None:
                aqi = float(air_current["us_aqi"])
                if not math.isfinite(aqi):
                    aqi = None
        except (ExternalAPIError, TypeError, ValueError) as exc:
            # AQI 是补充信息，单独失败时仍返回可用天气。
            self._logger.warning("[weather api] AQI 查询失败：%s", exc)

        parts = [
            f"{display_city}当前天气为{self._WEATHER_CODES.get(weather_code, f'天气代码{weather_code}')}",
            f"气温{self._format_number(temperature)}℃",
            f"空气湿度{self._format_number(humidity)}%",
            (
                f"{self._wind_direction_text(wind_direction)}风"
                f"{self._format_number(wind_speed)} km/h"
            ),
        ]
        if aqi is not None:
            parts.append(f"AQI(US){self._format_number(aqi)}")
        if rain_probability is not None:
            parts.append(
                f"未来6小时最高降雨概率{self._format_number(rain_probability)}%"
            )
        return "，".join(parts)

    def get_user_location(self, client_ip: str | None = None) -> str:
        """根据客户端公网 IP 返回近似城市。"""

        payload = self._get_ip_context(client_ip)
        city = payload.get("city")
        if not isinstance(city, str) or not city.strip():
            raise ExternalAPIError("IP 定位接口没有返回城市")
        return city.strip()

    def get_current_month(
        self,
        timezone_name: str = "Asia/Shanghai",
    ) -> str:
        """通过网络时间服务获取指定时区月份；失败时使用本地时钟降级。"""

        try:
            time_config = self._section("time")
            payload = self._transport(
                str(
                    time_config.get(
                        "url", "https://timeapi.io/api/time/current/zone"
                    )
                ),
                {"timeZone": timezone_name},
            )
            year = int(payload.get("year"))
            month = int(payload.get("month"))
            if not 1 <= year <= 9999 or not 1 <= month <= 12:
                raise ExternalAPIError("时间接口返回的年月无效")
            return f"{year:04d}-{month:02d}"
        except (ExternalAPIError, TypeError, ValueError) as exc:
            self._logger.warning("[time api] 网络时间查询失败，使用本地时钟：%s", exc)
            return self._local_current_month(timezone_name)

    def _get_ip_context(self, client_ip: str | None) -> JsonObject:
        location_config = self._section("location")
        base_url = str(location_config.get("url", "https://ipwho.is")).rstrip("/")
        public_ip = self._public_ip_or_none(client_ip)
        url = f"{base_url}/{public_ip}" if public_ip else f"{base_url}/"
        payload = self._transport(
            url,
            {
                "lang": "zh-CN",
                "fields": "success,message,city",
            },
        )
        if payload.get("success") is False:
            message = payload.get("message")
            raise ExternalAPIError(
                f"IP 定位失败：{message}" if message else "IP 定位失败"
            )
        return payload

    def _request_json(
        self, url: str, params: Mapping[str, Any] | None = None
    ) -> JsonObject:
        query = urlencode(params or {})
        request_url = f"{url}{'&' if '?' in url else '?'}{query}" if query else url
        request = Request(
            request_url,
            headers={
                "Accept": "application/json",
                "User-Agent": "robot-customer-service/1.0",
            },
            method="GET",
        )

        for attempt in range(self._max_retries + 1):
            try:
                with urlopen(request, timeout=self._timeout) as response:
                    raw = response.read()
                    charset = response.headers.get_content_charset() or "utf-8"
                payload = json.loads(raw.decode(charset))
                if not isinstance(payload, dict):
                    raise ExternalAPIError("API 返回的 JSON 不是对象")
                return payload
            except HTTPError as exc:
                if exc.code in {429, 500, 502, 503, 504} and attempt < self._max_retries:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                raise ExternalAPIError(f"API 返回 HTTP {exc.code}") from exc
            except (URLError, socket.timeout, TimeoutError) as exc:
                if attempt < self._max_retries:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                raise ExternalAPIError("API 连接超时或网络不可用") from exc
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ExternalAPIError("API 返回的不是有效 JSON") from exc

        raise ExternalAPIError("API 请求失败")

    def _section(self, name: str) -> Mapping[str, Any]:
        value = self._config.get(name, {})
        return value if isinstance(value, Mapping) else {}

    @staticmethod
    def _required_number(data: Mapping[str, Any], key: str, label: str) -> float:
        value = data.get(key)
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ExternalAPIError(f"API 缺少有效的{label}") from exc
        if not math.isfinite(number):
            raise ExternalAPIError(f"API 返回的{label}不是有限数值")
        return number

    @staticmethod
    def _next_six_hour_rain_probability(
        hourly: Any, current_time: Any
    ) -> float | None:
        if not isinstance(hourly, Mapping):
            return None
        times = hourly.get("time")
        probabilities = hourly.get("precipitation_probability")
        if not isinstance(times, list) or not isinstance(probabilities, list):
            return None

        start_index = 0
        if isinstance(current_time, str):
            try:
                current = datetime.fromisoformat(current_time)
                parsed_times = [datetime.fromisoformat(str(value)) for value in times]
                start_index = next(
                    (index for index, value in enumerate(parsed_times) if value >= current),
                    0,
                )
            except ValueError:
                start_index = 0

        values: list[float] = []
        for value in probabilities[start_index : start_index + 6]:
            try:
                if value is not None:
                    probability = float(value)
                    if math.isfinite(probability) and 0 <= probability <= 100:
                        values.append(probability)
            except (TypeError, ValueError):
                continue
        return max(values) if values else None

    @staticmethod
    def _wind_direction_text(degrees: float) -> str:
        directions = ("北", "东北", "东", "东南", "南", "西南", "西", "西北")
        return directions[int((degrees % 360 + 22.5) // 45) % 8]

    @staticmethod
    def _format_number(value: float) -> str:
        return str(int(value)) if value.is_integer() else f"{value:.1f}"

    @staticmethod
    def _public_ip_or_none(value: str | None) -> str | None:
        if not value:
            return None
        try:
            address = ipaddress.ip_address(value.strip())
        except ValueError:
            return None
        return str(address) if address.is_global else None

    @staticmethod
    def _local_current_month(timezone_name: str) -> str:
        try:
            timezone = ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError:
            timezone = ZoneInfo("Asia/Shanghai")
        return datetime.now(timezone).strftime("%Y-%m")
