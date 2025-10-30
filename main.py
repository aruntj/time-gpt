import asyncio
from datetime import datetime, timedelta, timezone

from time_gpt.prometheus.prometheus_client import PrometheusClient


async def main():
    prometheus_client = PrometheusClient(
        "http://127.0.0.1:9009/api/prom",
        disable_ssl=True,
        headers={"X-Scope-OrgID": "cognizant"},
    )
    start_time = datetime.fromtimestamp(1715385600000 / 1000, tz=timezone.utc)
    end_time = datetime.fromtimestamp(1715774400000 / 1000, tz=timezone.utc)
    result = await prometheus_client.query_range_df(
        "cpu", start=start_time, end=end_time, step=timedelta(minutes=5)
    )
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
