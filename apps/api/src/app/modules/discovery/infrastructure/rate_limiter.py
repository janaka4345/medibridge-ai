"""Redis sliding-window rate limiter for Guest Sessions and signed-in Patients (ADR-0005)."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from uuid import uuid4

from redis.asyncio import Redis

from app.modules.discovery.domain.models import RateLimitResult, UserModeStr
from app.shared.config import Settings


@dataclass(frozen=True, slots=True)
class RateLimitConfig:
    guest_turns_per_hour: int = 10
    guest_turns_per_24h: int = 20
    guest_ip_requests_per_hour: int = 30
    patient_turns_per_hour: int = 30
    patient_turns_per_24h: int = 100

    @classmethod
    def from_settings(cls, settings: Settings) -> RateLimitConfig:
        return cls(
            guest_turns_per_hour=settings.discovery_guest_turns_per_hour,
            guest_turns_per_24h=settings.discovery_guest_turns_per_24h,
            guest_ip_requests_per_hour=settings.discovery_guest_ip_requests_per_hour,
            patient_turns_per_hour=settings.discovery_patient_turns_per_hour,
            patient_turns_per_24h=settings.discovery_patient_turns_per_24h,
        )


# Atomic sliding-window check-and-consume across 2 or 3 sorted-set keys.
# KEYS = [key1, key2, (optional key3)]
# ARGV = [now_ms, member_id, window1_ms, limit1, window2_ms, limit2, (window3_ms, limit3)]
# Returns: {allowed (1|0), rejected_index (0..N), retry_after_sec, rem1, rem2}
_SLIDING_WINDOW_LUA = """
local now_ms = tonumber(ARGV[1])
local member = ARGV[2]
local num_keys = #KEYS

local counts = {}
for i = 1, num_keys do
    local key = KEYS[i]
    local window_ms = tonumber(ARGV[2 + (i - 1) * 2 + 1])
    local limit = tonumber(ARGV[2 + (i - 1) * 2 + 2])
    local cutoff = now_ms - window_ms
    redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
    local count = redis.call('ZCARD', key)
    counts[i] = count
    if count >= limit then
        local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
        local retry_ms = window_ms
        if oldest[2] then
            retry_ms = math.max(1000, (tonumber(oldest[2]) + window_ms) - now_ms)
        end
        return {0, i, math.ceil(retry_ms / 1000), 0, 0}
    end
end

local rem = {}
for i = 1, num_keys do
    local key = KEYS[i]
    local window_ms = tonumber(ARGV[2 + (i - 1) * 2 + 1])
    local limit = tonumber(ARGV[2 + (i - 1) * 2 + 2])
    redis.call('ZADD', key, now_ms, member)
    redis.call('PEXPIRE', key, window_ms + 60000)
    rem[i] = math.max(0, limit - (counts[i] + 1))
end

return {1, 0, 0, rem[1] or 0, rem[2] or 0}
"""


class RedisSlidingWindowRateLimiter:
    """Atomic Redis ZSET sliding-window rate limiter with separate guest/patient budgets."""

    def __init__(
        self,
        redis_client: Redis,
        *,
        config: RateLimitConfig | None = None,
        key_prefix: str = "mb:rl:discovery",
    ) -> None:
        self._redis = redis_client
        self._config = config or RateLimitConfig()
        self._key_prefix = key_prefix

    async def check_and_consume(
        self,
        *,
        user_mode: UserModeStr,
        subject_id: str,
        client_ip: str | None = None,
        now_ms: int | None = None,
    ) -> RateLimitResult:
        current_ms = now_ms if now_ms is not None else int(time.time() * 1000)
        member = f"{current_ms}:{uuid4().hex}"

        hour_ms = 3600 * 1000
        day_ms = 86400 * 1000

        if user_mode == "guest":
            keys = [
                f"{self._key_prefix}:guest:{subject_id}:1h",
                f"{self._key_prefix}:guest:{subject_id}:24h",
            ]
            limit_names = ["guest_turns_per_hour", "guest_turns_per_24h"]
            args: list[str | int] = [
                current_ms,
                member,
                hour_ms,
                self._config.guest_turns_per_hour,
                day_ms,
                self._config.guest_turns_per_24h,
            ]
            if client_ip:
                keys.append(f"{self._key_prefix}:guest_ip:{client_ip}:1h")
                limit_names.append("guest_ip_requests_per_hour")
                args.extend([hour_ms, self._config.guest_ip_requests_per_hour])
        else:
            keys = [
                f"{self._key_prefix}:patient:{subject_id}:1h",
                f"{self._key_prefix}:patient:{subject_id}:24h",
            ]
            limit_names = ["patient_turns_per_hour", "patient_turns_per_24h"]
            args = [
                current_ms,
                member,
                hour_ms,
                self._config.patient_turns_per_hour,
                day_ms,
                self._config.patient_turns_per_24h,
            ]

        raw_result = await self._redis.eval(  # type: ignore[misc]
            _SLIDING_WINDOW_LUA,
            len(keys),
            *keys,
            *args,
        )
        allowed = int(raw_result[0]) == 1
        rejected_idx = int(raw_result[1])
        retry_after = int(math.ceil(float(raw_result[2])))
        rem_hour = int(raw_result[3])
        rem_day = int(raw_result[4])

        if not allowed:
            limit_name = (
                limit_names[rejected_idx - 1]
                if 1 <= rejected_idx <= len(limit_names)
                else "rate_limit"
            )
            return RateLimitResult(
                allowed=False,
                limit_name=limit_name,
                retry_after_seconds=max(1, retry_after),
                remaining_hour=0,
                remaining_day=0,
            )

        return RateLimitResult(
            allowed=True,
            limit_name=None,
            retry_after_seconds=0,
            remaining_hour=rem_hour,
            remaining_day=rem_day,
        )
