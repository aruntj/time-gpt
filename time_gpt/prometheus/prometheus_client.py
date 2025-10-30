import asyncio
import re
import math
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple, Optional

from prometheus_api_client import PrometheusConnect, PrometheusApiClientException
import polars as pl

logger = logging.getLogger(__name__)


class PrometheusClient:
    def __init__(self, url: str, disable_ssl: bool, headers: Optional[Dict] = None):
        self.url = url
        self._prom = PrometheusConnect(
            url=url, headers=headers or {}, disable_ssl=disable_ssl
        )

    async def query_range(
        self, query: str, start: datetime, end: datetime, step: timedelta
    ) -> List[Dict[str, Any]]:
        """Query range with automatic chunking on response size errors."""
        try:
            # Try the full range first
            return await self._execute_single_query(query, start, end, step)
        except PrometheusApiClientException as e:
            # Check if it's a response size error
            response_size = self._parse_response_size_error(str(e))
            if response_size:
                actual_size, max_size = response_size
                # Calculate chunks needed based on size ratio
                chunks_needed = math.ceil(actual_size / max_size) + 1  # Add buffer
                logger.info(f"Chunking required: {chunks_needed} chunks")
                chunks = self._create_time_chunks(start, end, chunks_needed)
                return await self._execute_chunks_parallel(query, chunks, step)
            raise

    def _parse_response_size_error(self, error_msg: str) -> Optional[Tuple[int, int]]:
        """Parse 'response larger than the max (actual vs max)' from error."""
        match = re.search(r"response larger than the max \((\d+) vs (\d+)\)", error_msg)
        if match:
            return int(match.group(1)), int(match.group(2))
        return None

    def _create_time_chunks(
        self, start: datetime, end: datetime, num_chunks: int
    ) -> List[Tuple[datetime, datetime]]:
        """Split time range into equal chunks."""
        total_seconds = (end - start).total_seconds()
        chunk_seconds = total_seconds / num_chunks

        chunks = []
        current = start
        for i in range(num_chunks - 1):
            next_time = current + timedelta(seconds=chunk_seconds)
            chunks.append((current, next_time))
            current = next_time
        chunks.append((current, end))
        logger.info(f"Computed {len(chunks)} chunks")
        return chunks

    async def _execute_single_query(
        self, query: str, start: datetime, end: datetime, step: timedelta
    ) -> List[Dict[str, Any]]:
        """Execute a single range query."""
        logger.info(f"Executing request: {query}")
        loop = asyncio.get_running_loop()
        step_str = f"{int(step.total_seconds())}s"

        return await loop.run_in_executor(
            None,
            lambda: self._prom.custom_query_range(
                query=query, start_time=start, end_time=end, step=step_str
            ),
        )

    async def _execute_chunks_parallel(
        self, query: str, chunks: List[Tuple[datetime, datetime]], step: timedelta
    ) -> List[Dict[str, Any]]:
        """Execute chunks in parallel, with fallback to sequential for failed chunks."""
        semaphore = asyncio.Semaphore(8)  # Limit concurrency

        async def execute_chunk(start: datetime, end: datetime) -> List[Dict[str, Any]]:
            async with semaphore:
                try:
                    return await self._execute_single_query(query, start, end, step)
                except PrometheusApiClientException as e:
                    # If chunk fails with size error, split it and execute sequentially
                    response_size = self._parse_response_size_error(str(e))
                    if response_size:
                        logger.info("Further chunking required")
                        return await self._handle_failed_chunk(query, start, end, step)
                    raise

        # Execute all chunks in parallel
        results = await asyncio.gather(
            *[execute_chunk(start, end) for start, end in chunks]
        )

        return self._merge_results(results)

    async def _handle_failed_chunk(
        self, query: str, start: datetime, end: datetime, step: timedelta
    ) -> List[Dict[str, Any]]:
        """Handle a failed chunk by splitting it further and executing sequentially."""
        # Split failed chunk in half
        mid = start + (end - start) / 2
        chunks = [(start, mid), (mid, end)]

        results = []
        for chunk_start, chunk_end in chunks:
            try:
                result = await self._execute_single_query(
                    query, chunk_start, chunk_end, step
                )
                results.append(result)
            except PrometheusApiClientException as e:
                # If still failing, recursively split further
                response_size = self._parse_response_size_error(str(e))
                if response_size:
                    result = await self._handle_failed_chunk(
                        query, chunk_start, chunk_end, step
                    )
                    results.append(result)
                else:
                    raise

        return self._merge_results(results)

    def _merge_results(
        self, results_list: List[List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """Merge multiple query results by combining values for same metric labels."""
        merged = {}

        for result in results_list:
            for series in result:
                metric = series.get("metric", {})
                # Use sorted metric items as key
                key = tuple(sorted(metric.items()))

                if key not in merged:
                    merged[key] = {"metric": metric.copy(), "values": []}

                merged[key]["values"].extend(series.get("values", []))

        # Sort values by timestamp and remove duplicates
        final_results = []
        for entry in merged.values():
            seen_timestamps = set()
            unique_values = []

            for timestamp, value in entry["values"]:
                if timestamp not in seen_timestamps:
                    unique_values.append([timestamp, value])
                    seen_timestamps.add(timestamp)

            # Sort by timestamp
            unique_values.sort(key=lambda x: x[0])
            entry["values"] = unique_values
            final_results.append(entry)

        return final_results

    async def query_range_df(
        self, query: str, start: datetime, end: datetime, step: timedelta
    ) -> pl.DataFrame:
        """Query range and return results as a Polars DataFrame."""
        matrix = await self.query_range(query, start, end, step)
        return self._matrix_to_polars(matrix)

    def _matrix_to_polars(self, matrix: List[Dict[str, Any]]) -> pl.DataFrame:
        """Convert Prometheus matrix format to Polars DataFrame."""
        if not matrix:
            return pl.DataFrame(
                schema={"timestamp": pl.Datetime("ns", "UTC"), "value": pl.Float64}
            )

        # Collect all unique label keys
        all_label_keys = set()
        for series in matrix:
            all_label_keys.update(series.get("metric", {}).keys())

        # Convert each series to DataFrame and collect
        frames = []
        for series in matrix:
            labels = series.get("metric", {})
            values = series.get("values", [])

            if not values:
                continue

            # Extract timestamps and values
            timestamps = [float(ts) for ts, _ in values]
            vals = [float(v) for _, v in values]

            # Convert to nanoseconds for Polars datetime
            ts_ns = [int(ts * 1_000_000_000) for ts in timestamps]

            # Build DataFrame data
            data = {
                "timestamp": pl.Series(ts_ns).cast(pl.Datetime("ns", "UTC")),
                "value": vals,
            }

            # Add label columns
            for key in all_label_keys:
                data[key] = [labels.get(key)] * len(values)

            frames.append(pl.DataFrame(data))

        if not frames:
            return pl.DataFrame(
                schema={"timestamp": pl.Datetime("ns", "UTC"), "value": pl.Float64}
            )

        return pl.concat(frames).sort("timestamp")
